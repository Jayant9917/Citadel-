from argon2 import PasswordHasher
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture
def registration(auth_api):
    from app.models.user import User

    return (*auth_api, User)


def test_registration_saves_argon2id_hash(registration):
    client, engine, User = registration
    password = "sample-only-password"
    response = client.post(
        "/auth/register", json={"name": "  Jay  ", "email": "Jay@example.com", "password": password}
    )

    assert response.status_code == 201
    assert response.json() == {"message": "Account created successfully.", "email": "jay@example.com"}
    with Session(engine) as db:
        user = db.scalars(select(User)).one()
        assert user.name == "Jay"
        assert user.is_active
        assert user.password_hash.startswith("$argon2id$")
        assert PasswordHasher().verify(user.password_hash, password)


def test_duplicate_email_does_not_create_another_user(registration):
    client, engine, User = registration
    data = {"name": "Jay", "email": "Jay@example.com", "password": "sample-only-password"}
    assert client.post("/auth/register", json=data).status_code == 201
    data["email"] = "jay@EXAMPLE.com"
    assert client.post("/auth/register", json=data).status_code == 409
    with Session(engine) as db:
        assert len(db.scalars(select(User)).all()) == 1


@pytest.mark.parametrize("invalid_fields", [{"password": "secret"}, {"email": "invalid-email"}])
def test_validation_does_not_echo_password(registration, invalid_fields):
    client, engine, User = registration
    data = {"name": "Jay", "email": "jay@example.com", "password": "sample-only-password"}
    data.update(invalid_fields)
    response = client.post("/auth/register", json=data)

    assert response.status_code == 422
    assert data["password"] not in response.text
    with Session(engine) as db:
        assert db.scalars(select(User)).first() is None
