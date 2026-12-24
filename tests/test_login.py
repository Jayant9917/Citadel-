from datetime import timedelta
from hashlib import sha256

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session


def test_login_sets_cookie_and_stores_session_digest(auth_api, registered_user):
    from app.models.idp_session import IdpSession
    from app.models.user import User

    client, engine = auth_api
    response = client.post("/auth/login", json=registered_user)

    assert response.status_code == 200
    assert response.json() == {"name": "Jay", "email": "jay@example.com"}
    token = response.cookies["authbridge_session"]
    assert token not in response.text
    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/", "max-age=28800"):
        assert attribute in cookie
    assert response.headers["cache-control"] == "no-store"

    with Session(engine) as db:
        user = db.scalars(select(User)).one()
        login_session = db.scalars(select(IdpSession)).one()
        assert login_session.user_id == user.id
        assert login_session.token_hash == sha256(token.encode()).hexdigest()
        assert login_session.expires_at - login_session.created_at == timedelta(hours=8)
        assert login_session.revoked_at is None

    next_login = client.post("/auth/login", json=registered_user)
    assert next_login.status_code == 200
    assert next_login.cookies["authbridge_session"] != token


@pytest.mark.parametrize("scenario", ["wrong_password", "unknown_email", "inactive_account"])
def test_failed_login_sets_no_cookie_or_session(auth_api, registered_user, scenario):
    from app.models.idp_session import IdpSession
    from app.models.user import User

    client, engine = auth_api
    if scenario == "wrong_password":
        registered_user["password"] = "different-password"
    elif scenario == "unknown_email":
        registered_user["email"] = "unknown@example.com"
    else:
        with Session(engine) as db:
            db.scalars(select(User)).one().is_active = False
            db.commit()

    response = client.post("/auth/login", json=registered_user)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password."}
    assert "set-cookie" not in response.headers
    with Session(engine) as db:
        assert db.scalars(select(IdpSession)).first() is None


def test_login_requires_json_content_type(auth_api, registered_user):
    import json

    client, _ = auth_api
    response = client.post("/auth/login", content=json.dumps(registered_user))

    assert response.status_code == 422
    assert registered_user["password"] not in response.text
    assert "set-cookie" not in response.headers
