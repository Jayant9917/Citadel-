from base64 import b64encode
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlencode, urlsplit
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.serialization import load_pem_private_key
from defusedxml.ElementTree import fromstring as safe_xml
from defusedxml.common import DefusedXmlException
from lxml import etree
from saml2 import saml, samlp
from signxml import XMLSigner
from sqlalchemy import select
from sqlalchemy.orm import Session
from xml.etree.ElementTree import ParseError

from app.api.applications import demo_sign_in_url
from app.database.connection import PROJECT_ROOT, settings
from app.models.application import Application
from app.models.application_login import ApplicationLogin
from app.models.global_logout import GlobalLogout, LogoutDelivery
from app.saml.authn_response import saml_timestamp


def deliver_demo_logout(db: Session, operation_id: UUID) -> dict[str, int]:
    operation = db.get(GlobalLogout, operation_id)
    pending = db.execute(
        select(LogoutDelivery, ApplicationLogin, Application)
        .join(ApplicationLogin, (ApplicationLogin.application_id == LogoutDelivery.application_id)
              & (ApplicationLogin.request_id == LogoutDelivery.request_id))
        .join(Application, Application.id == LogoutDelivery.application_id)
        .where(LogoutDelivery.logout_id == operation_id, LogoutDelivery.status == "pending")
    ).all()
    counts = {"pending": 0, "succeeded": 0, "failed": 0}
    if operation is None:
        return counts
    for delivery, login, application in pending:
        token = settings.CITADEL_APP_EVENT_TOKENS.get(application.entity_id)
        launch = demo_sign_in_url(application.entity_id, application.acs_url)
        if launch is None or token is None or settings.CITADEL_SAML_PRIVATE_KEY_PASSPHRASE is None:
            counts["pending"] += 1
            continue
        port = urlsplit(launch).port
        try:
            send_logout(port, application.entity_id, login.user_id, operation.idp_session_id, token.get_secret_value())
        except (OSError, HTTPException, ValueError, TypeError, ParseError, DefusedXmlException, etree.XMLSyntaxError):
            delivery.status = "failed"
        else:
            delivery.status = "succeeded"
            if login.logged_out_at is None:
                login.logged_out_at = datetime.now(timezone.utc)
        counts[delivery.status] += 1
        db.commit()
    return counts


def send_logout(port: int, entity_id: str, user_id: UUID, session_id: UUID, token: str) -> None:
    now = datetime.now(timezone.utc)
    request_id = f"_{uuid4().hex}"
    request = samlp.LogoutRequest(
        id=request_id, version="2.0", issue_instant=saml_timestamp(now),
        not_on_or_after=saml_timestamp(now + timedelta(seconds=45)),
        destination=f"http://localhost:{port}/api/iam/slo",
        issuer=saml.Issuer(text=settings.CITADEL_SAML_ENTITY_ID),
        name_id=saml.NameID(text=str(user_id), format=saml.NAMEID_FORMAT_UNSPECIFIED),
        session_index=[samlp.SessionIndex(text=str(session_id))],
    )
    password = settings.CITADEL_SAML_PRIVATE_KEY_PASSPHRASE
    key = load_pem_private_key(
        (PROJECT_ROOT / settings.CITADEL_SAML_PRIVATE_KEY_PATH).read_bytes(),
        password=password.get_secret_value().encode(),
    )
    cert = (PROJECT_ROOT / settings.CITADEL_SAML_CERTIFICATE_PATH).read_bytes()
    root = etree.fromstring(request.to_string())
    root.insert(1, etree.Element("{http://www.w3.org/2000/09/xmldsig#}Signature", Id="placeholder"))
    signed = XMLSigner(
        c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
    ).sign(root, key=key, cert=cert, reference_uri=f"#{request_id}", id_attribute="ID")
    body = urlencode({"SAMLRequest": b64encode(etree.tostring(signed)).decode("ascii")})
    for attempt in range(2):
        connection = HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("POST", "/api/iam/slo", body, {
                "Authorization": f"Bearer {token}", "Content-Type": "application/x-www-form-urlencoded",
            })
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("Logout response was rejected.")
            payload = response.read(32_769)
        except (OSError, HTTPException):
            if attempt:
                raise
            continue
        finally:
            connection.close()
        if len(payload) > 32_768:
            raise ValueError("Logout response exceeds size limit.")
        reply = safe_xml(payload, forbid_dtd=True)
        protocol = f"{{{samlp.NAMESPACE}}}"
        status = reply.find(f"{protocol}Status/{protocol}StatusCode")
        if (
            reply.tag != f"{protocol}LogoutResponse"
            or reply.get("Version") != "2.0"
            or reply.get("InResponseTo") != request_id
            or reply.findtext(f"{{{saml.NAMESPACE}}}Issuer") != entity_id
            or status is None or status.get("Value") != samlp.STATUS_SUCCESS
        ):
            raise ValueError("Logout response does not match the request.")
        return
