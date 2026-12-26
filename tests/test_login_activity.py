from datetime import datetime, timedelta, timezone

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session


def test_login_activity_requires_app_credentials_and_is_account_scoped(auth_api, registered_user, monkeypatch):
    from app.database.connection import settings
    from app.models.application import Application
    from app.models.saml_request import ConsumedSamlRequest
    from app.models.user import User

    client, engine = auth_api
    entity_id = "urn:citadel:test-app"
    monkeypatch.setattr(settings, "CITADEL_APP_EVENT_TOKENS", {entity_id: SecretStr("fixture-app-token")})
    with Session(engine) as db:
        user = db.scalar(select(User))
        app = Application(name="Test App", entity_id=entity_id, acs_url="http://localhost:4000/api/iam/callback")
        db.add(app)
        db.flush()
        db.add(ConsumedSamlRequest(
            application_id=app.id, request_id="_test", user_id=user.id,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        ))
        report = {"entity_id": entity_id, "request_id": "_test", "user_id": str(user.id)}
        db.commit()

    headers = {"Authorization": "Bearer fixture-app-token"}
    assert client.post("/api/v1/events/login", json=report).status_code == 401
    assert client.post("/api/v1/events/login", json={**report, "request_id": "_unknown"}, headers=headers).status_code == 409
    assert client.post("/api/v1/events/login", json=report, headers=headers).status_code == 204
    assert client.post("/api/v1/events/login", json=report, headers=headers).status_code == 204
    assert client.get("/api/v1/events/me").status_code == 401
    assert client.post("/auth/login", json=registered_user).status_code == 200
    activity = client.get("/api/v1/events/me").json()
    assert len(activity) == 1 and activity[0]["application"] == "Test App"
    assert activity[0]["logged_out_at"] is None
    logout_path = "/api/v1/events/logout"
    assert client.post(logout_path, json=report).status_code == 401
    assert client.post(logout_path, json={**report, "request_id": "_unknown"}, headers=headers).status_code == 409
    assert client.post(logout_path, json=report, headers=headers).status_code == 204
    updated = client.get("/api/v1/events/me").json()
    assert updated[0]["logged_out_at"] is not None
    assert client.post(logout_path, json=report, headers=headers).status_code == 204
    assert client.get("/api/v1/events/me").json() == updated
    assert client.get("/auth/me").status_code == 200
    other = {"email": "another@example.com", "password": "sample-other-password"}
    assert client.post("/auth/register", json={"name": "Other", **other}).status_code == 201
    assert client.post("/auth/login", json=other).status_code == 200
    assert client.get("/api/v1/events/me").json() == []
