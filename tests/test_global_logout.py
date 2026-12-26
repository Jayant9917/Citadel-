from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session


def test_global_logout_records_only_the_current_sessions_open_app_logins(auth_api, registered_user, monkeypatch):
    from app.database.connection import settings
    from app.models.application import Application
    from app.models.application_login import ApplicationLogin
    from app.models.global_logout import GlobalLogout, LogoutDelivery
    from app.models.idp_session import IdpSession

    monkeypatch.setattr(settings, "CITADEL_APP_EVENT_TOKENS", {})
    client, engine = auth_api
    first = client.post("/auth/login", json=registered_user)
    second = client.post("/auth/login", json=registered_user)
    assert first.status_code == second.status_code == 200
    first_token = first.cookies["citadel_session"]
    second_token = second.cookies["citadel_session"]
    now = datetime.now(timezone.utc)

    with Session(engine) as db:
        first_session = db.scalars(select(IdpSession).where(
            IdpSession.token_hash == sha256(first_token.encode()).hexdigest()
        )).one()
        current = db.scalars(select(IdpSession).where(
            IdpSession.token_hash == sha256(second_token.encode()).hexdigest()
        )).one()
        current_id = current.id
        app_c = Application(name="App C", entity_id="urn:citadel:app-c", acs_url="http://localhost:4000/api/iam/callback")
        app_d = Application(name="App D", entity_id="urn:citadel:app-d", acs_url="http://localhost:4001/api/iam/callback")
        db.add_all([app_c, app_d])
        db.flush()
        db.add_all([
            ApplicationLogin(application_id=app_c.id, request_id="_current_c", user_id=current.user_id,
                             idp_session_id=current.id, received_at=now),
            ApplicationLogin(application_id=app_d.id, request_id="_current_d", user_id=current.user_id,
                             idp_session_id=current.id, received_at=now),
            ApplicationLogin(application_id=app_c.id, request_id="_already_out", user_id=current.user_id,
                             idp_session_id=current.id, received_at=now, logged_out_at=now),
            ApplicationLogin(application_id=app_d.id, request_id="_other_device", user_id=current.user_id,
                             idp_session_id=first_session.id, received_at=now),
            ApplicationLogin(application_id=app_c.id, request_id="_legacy", user_id=current.user_id, received_at=now),
        ])
        db.commit()

    assert client.post("/api/iam/logout", data={"confirm": "yes"}).status_code == 415
    assert client.get("/auth/me").status_code == 200
    headers = {"Content-Type": "application/json"}
    response = client.post("/api/iam/logout", headers=headers)
    assert response.status_code == 202
    assert response.json()["pending_app_sessions"] == 2
    assert "citadel_session" not in client.cookies
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Cookie": f"citadel_session={first_token}"}).status_code == 200
    assert client.post("/api/iam/logout", headers={**headers, "Cookie": f"citadel_session={second_token}"}).status_code == 401

    with Session(engine) as db:
        operation = db.scalars(select(GlobalLogout)).one()
        assert operation.idp_session_id == current_id
        assert str(operation.id) == response.json()["operation_id"]
        deliveries = db.scalars(select(LogoutDelivery)).all()
        assert {(delivery.request_id, delivery.status) for delivery in deliveries} == {
            ("_current_c", "pending"),
            ("_current_d", "pending"),
        }
        assert all(db.get(ApplicationLogin, (delivery.application_id, delivery.request_id)).logged_out_at is None
                   for delivery in deliveries)
