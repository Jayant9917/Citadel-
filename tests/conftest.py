from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


@pytest.fixture
def auth_api(monkeypatch):
    # Share an isolated SQLite database across FastAPI's test threads.
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    from app.database.connection import Base, get_db
    from app.main import app

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)

    def test_db():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    try:
        with TestClient(app, base_url="https://testserver") as client:
            yield client, engine
    finally:
        engine.dispose()


@pytest.fixture
def registered_user(auth_api):
    client, _ = auth_api
    credentials = {"email": "Jay@example.com", "password": "sample-only-password"}
    assert client.post("/auth/register", json={"name": "Jay", **credentials}).status_code == 201
    return credentials
