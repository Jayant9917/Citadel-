from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session


def test_logout_revokes_only_the_current_session(auth_api, registered_user):
    from app.models.idp_session import IdpSession

    client, engine = auth_api
    first_login = client.post("/auth/login", json=registered_user)
    assert first_login.status_code == 200
    other_token = first_login.cookies["authbridge_session"]
    current_login = client.post("/auth/login", json=registered_user)
    assert current_login.status_code == 200
    current_token = current_login.cookies["authbridge_session"]

    response = client.post("/auth/logout", headers={"Content-Type": "application/json"})

    assert response.status_code == 204
    assert not response.content
    expired_cookie = response.headers["set-cookie"].lower()
    assert "authbridge_session=" in expired_cookie
    for attribute in ("max-age=0", "path=/", "secure", "httponly", "samesite=lax"):
        assert attribute in expired_cookie
    assert "authbridge_session" not in client.cookies
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Cookie": f"authbridge_session={current_token}"}).status_code == 401
    assert client.get("/auth/me", headers={"Cookie": f"authbridge_session={other_token}"}).status_code == 200
    with Session(engine) as db:
        revoked_session = db.scalar(
            select(IdpSession).where(IdpSession.token_hash == sha256(current_token.encode()).hexdigest())
        )
        assert revoked_session is not None and revoked_session.revoked_at is not None

    retry = client.post("/auth/logout", headers={
        "Content-Type": "application/json",
        "Cookie": f"authbridge_session={current_token}",
    })
    assert retry.status_code == 204


def test_logout_without_a_cookie_succeeds(auth_api):
    client, _ = auth_api
    assert client.post("/auth/logout", headers={"Content-Type": "application/json"}).status_code == 204


def test_logout_rejects_a_plain_form_submission(auth_api, registered_user):
    client, _ = auth_api
    assert client.post("/auth/login", json=registered_user).status_code == 200

    response = client.post("/auth/logout", data={"logout": "1"})

    assert response.status_code == 415
    assert "set-cookie" not in response.headers
    assert client.get("/auth/me").status_code == 200
