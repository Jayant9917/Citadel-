from sqlalchemy import select
from sqlalchemy.orm import Session


def test_admin_can_register_inspect_and_disable_application(auth_api, registered_user):
    from app.models.user import User

    client, engine = auth_api
    path = "/api/v1/applications"
    payload = {"name": "Demo", "entity_id": "urn:citadel:demo", "acs_url": "https://demo.example.test/acs"}
    assert client.get(path).status_code == 401
    assert client.post("/auth/login", json=registered_user).status_code == 200
    assert client.post(path, json=payload).status_code == 403
    with Session(engine) as db:
        db.scalars(select(User)).one().is_admin = True
        db.commit()
    assert client.post(path, json={**payload, "acs_url": "http://demo.example.test/acs"}).status_code == 422
    created = client.post(path, json=payload)
    assert created.status_code == 201, created.text
    assert client.post(path, json=payload).status_code == 409
    detail = path + "/" + created.json()["id"]
    assert client.get(detail).json() == created.json()
    assert client.get(path).json() == [created.json()]
    assert client.patch(detail, json={"is_active": False}).status_code == 200
    assert client.get(path + "/registered").json() == []
