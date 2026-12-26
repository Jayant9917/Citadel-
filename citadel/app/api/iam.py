from datetime import datetime, timezone
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.session import SESSION_COOKIE, hash_session_token
from app.database.connection import PROJECT_ROOT, get_db, settings
from app.models.saml_request import ConsumedSamlRequest
from app.repositories.applications import find_application_by_entity_id
from app.repositories.sessions import find_active_session
from app.saml.authn_request import InvalidAuthnRequest, parse_authn_request
from app.saml.authn_response import build_post_form, create_signed_response
from app.saml.metadata import build_idp_metadata
from app.services.global_logout import start_global_logout
from app.services.logout_delivery import deliver_demo_logout


router = APIRouter(prefix="/api/iam", tags=["SAML"])


class XMLResponse(Response):
    media_type = "application/xml"


class GlobalLogoutResponse(BaseModel):
    operation_id: UUID
    pending_app_sessions: int
    signed_out_app_sessions: int
    failed_app_sessions: int


@router.post("/logout", status_code=status.HTTP_202_ACCEPTED, response_model=GlobalLogoutResponse)
def global_logout(
    db: Annotated[Session, Depends(get_db)],
    response: Response,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    content_type: Annotated[str, Header()] = "",
) -> GlobalLogoutResponse:
    # JSON is required so ordinary cross-origin HTML forms cannot trigger logout.
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Content-Type must be application/json.")
    result = start_global_logout(db, hash_session_token(token)) if token else None
    if result is None:
        raise HTTPException(401, "An active Citadel session is required.")

    operation_id, _ = result
    counts = deliver_demo_logout(db, operation_id)
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(key=SESSION_COOKIE, path="/", httponly=True, secure=True, samesite="lax")
    return GlobalLogoutResponse(
        operation_id=operation_id, pending_app_sessions=counts["pending"],
        signed_out_app_sessions=counts["succeeded"], failed_app_sessions=counts["failed"],
    )


@router.get("/metadata", response_class=XMLResponse)
def metadata() -> XMLResponse:
    certificate_path = PROJECT_ROOT / settings.CITADEL_SAML_CERTIFICATE_PATH
    try:
        xml = build_idp_metadata(
            entity_id=settings.CITADEL_SAML_ENTITY_ID,
            sso_url=str(settings.CITADEL_SAML_SSO_URL),
            certificate_pem=certificate_path.read_bytes(),
        )
    except (OSError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SAML signing certificate is unavailable.",
        ) from None
    return XMLResponse(content=xml)


@router.get("/login", response_class=HTMLResponse)
def saml_login(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    saml_request: Annotated[str, Query(alias="SAMLRequest", max_length=16_384)],
    relay_state: Annotated[str | None, Query(alias="RelayState", max_length=80)] = None,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> Response:
    # This initial profile accepts unsigned Redirect requests and a registered POST callback.
    query_names = [name for name, _ in request.query_params.multi_items()]
    if (
        len(set(query_names)) != len(query_names)
        or set(query_names) - {"SAMLRequest", "RelayState"}
        or (relay_state is not None and len(relay_state.encode()) > 80)
    ):
        raise HTTPException(status_code=400, detail="Unsupported SAML request parameters.")
    try:
        authn_request, expires_at = parse_authn_request(saml_request, str(settings.CITADEL_SAML_SSO_URL))
    except InvalidAuthnRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from None

    app = find_application_by_entity_id(db, authn_request.issuer.text)
    if app is None or not app.is_active:
        raise HTTPException(status_code=403, detail="Service Provider is not registered or active.")
    if authn_request.assertion_consumer_service_url not in (None, app.acs_url):
        raise HTTPException(status_code=400, detail="SAML callback does not match the registered URL.")
    request_key = (app.id, authn_request.id)
    if db.get(ConsumedSamlRequest, request_key) is not None:
        raise HTTPException(status_code=409, detail="SAML request has already been used.")

    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    identity = find_active_session(db, hash_session_token(token)) if token else None
    if identity is None:
        continuation = {"SAMLRequest": saml_request}
        if relay_state is not None:
            continuation["RelayState"] = relay_state
        login_page = str(settings.CITADEL_LOGIN_PAGE_URL).split("#", 1)[0]
        return RedirectResponse(f"{login_page}#{urlencode(continuation)}", headers=headers)

    passphrase = settings.CITADEL_SAML_PRIVATE_KEY_PASSPHRASE
    if passphrase is None:
        raise HTTPException(status_code=503, detail="SAML signing is not configured.")
    user, session = identity
    try:
        signed_response = create_signed_response(
            request=authn_request,
            app=app,
            user=user,
            session=session,
            entity_id=settings.CITADEL_SAML_ENTITY_ID,
            key_pem=(PROJECT_ROOT / settings.CITADEL_SAML_PRIVATE_KEY_PATH).read_bytes(),
            certificate_pem=(PROJECT_ROOT / settings.CITADEL_SAML_CERTIFICATE_PATH).read_bytes(),
            passphrase=passphrase.get_secret_value().encode(),
        )
    except (OSError, ValueError, TypeError):
        raise HTTPException(status_code=503, detail="SAML signing is unavailable.") from None

    now = datetime.now(timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=400, detail="SAML authentication request has expired.")
    html, nonce = build_post_form(app.acs_url, signed_response, relay_state)
    db.execute(delete(ConsumedSamlRequest).where(ConsumedSamlRequest.expires_at <= now))
    db.add(ConsumedSamlRequest(
        application_id=app.id, request_id=authn_request.id, user_id=user.id,
        idp_session_id=session.id, expires_at=expires_at,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(ConsumedSamlRequest, request_key) is not None:
            raise HTTPException(status_code=409, detail="SAML request has already been used.") from None
        raise

    headers["Content-Security-Policy"] = f"default-src 'none'; script-src 'nonce-{nonce}'; frame-ancestors 'none'"
    return HTMLResponse(html, headers=headers)
