from sqlalchemy.orm import Session


def test_registered_apps_requires_login_and_lists_active_cards(auth_api, registered_user):
    from app.models.application import Application

    client, engine = auth_api
    path = "/api/v1/applications/registered"
    assert client.get(path).status_code == 401
    with Session(engine) as db:
        db.add_all([
            Application(name="App C", entity_id="urn:citadel:app-c", acs_url="http://localhost:4000/api/iam/callback"),
            Application(name="App D", entity_id="urn:citadel:app-d", acs_url="http://localhost:4001/api/iam/callback", is_active=False),
            Application(name="External", entity_id="urn:external", acs_url="https://sp.example.test/api/iam/callback"),
        ])
        db.commit()
    assert client.post("/auth/login", json=registered_user).status_code == 200
    response = client.get(path)
    assert response.json() == [
        {"name": "App C", "entity_id": "urn:citadel:app-c", "sign_in_url": "http://localhost:4000/api/iam/login"},
        {"name": "External", "entity_id": "urn:external", "sign_in_url": None},
    ]
    assert response.headers["cache-control"] == "no-store"
