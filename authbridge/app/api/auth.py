from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.session import SESSION_COOKIE, SESSION_LIFETIME, hash_session_token
from app.database.connection import get_db
from app.models.user import User
from app.repositories.sessions import revoke_session
from app.schemas.auth import CurrentUserResponse, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse
from app.services.login import InvalidCredentialsError, sign_in
from app.services.registration import DuplicateEmailError, register_user

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(user: RegisterRequest, db: Annotated[Session, Depends(get_db)]):
    try:
        register_user(db, user)
    except DuplicateEmailError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from None

    return RegisterResponse(
        message="Account created successfully.",
        email=user.email,
    )


@router.post("/login", response_model=LoginResponse)
def login(
    credentials: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    response: Response,
) -> LoginResponse:
    try:
        user, token = sign_in(db, credentials)
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"Cache-Control": "no-store"},
        ) from None

    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return user


@router.get("/me", response_model=CurrentUserResponse)
def me(user: Annotated[User, Depends(get_current_user)], response: Response) -> CurrentUserResponse:
    response.headers["Cache-Control"] = "no-store"
    return CurrentUserResponse(id=user.id, name=user.name, email=user.email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    content_type: Annotated[str, Header()] = "",
) -> Response:
    # A cross-origin HTML form cannot send this media type.
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Content-Type must be application/json.",
        )

    if token:
        revoke_session(db, hash_session_token(token))
        db.commit()

    response = Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return response
