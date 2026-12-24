from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session


def test_me_reads_identity_from_the_login_cookie(auth_api, registered_user):
    from app.models.user import User

    client, engine = auth_api
    assert client.post("/auth/login", json=registered_user).status_code == 200

    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    with Session(engine) as db:
        user = db.scalars(select(User)).one()
        assert response.json() == {"id": str(user.id), "name": "Jay", "email": "jay@example.com"}


@pytest.mark.parametrize("scenario", ["missing", "unknown", "expired", "revoked", "inactive"])
def test_me_rejects_unusable_sessions(auth_api, registered_user, scenario):
    from app.models.idp_session import IdpSession
    from app.models.user import User

    client, engine = auth_api
    if scenario in {"expired", "revoked", "inactive"}:
        assert client.post("/auth/login", json=registered_user).status_code == 200
        with Session(engine) as db:
            login_session = db.scalars(select(IdpSession)).one()
            if scenario == "expired":
                login_session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            elif scenario == "revoked":
                login_session.revoked_at = datetime.now(timezone.utc)
            else:
                db.scalars(select(User)).one().is_active = False
            db.commit()
    elif scenario == "unknown":
        client.cookies.set("authbridge_session", "unknown-token")

    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Sign in required."}
    assert response.headers["cache-control"] == "no-store"
