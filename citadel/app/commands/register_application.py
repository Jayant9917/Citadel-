"""Register a Service Provider from an operator's local terminal."""

from argparse import ArgumentParser
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.application import Application
from app.repositories.applications import find_application_by_entity_id


def validate_acs_url(value: str) -> str:
    if len(value) > 2048 or any(char.isspace() or ord(char) < 32 for char in value) or "\\" in value:
        raise ValueError("ACS URL must be a valid absolute URL.")
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        raise ValueError("ACS URL must have a valid host and port.") from None
    if not url.hostname or url.username is not None or url.fragment or port == 0:
        raise ValueError("ACS URL requires a host and cannot contain credentials or a fragment.")
    if url.scheme == "https" or (
        url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        return value
    raise ValueError("ACS URL must use HTTPS, except for a local loopback test app.")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--entity-id", required=True)
    parser.add_argument("--acs-url", required=True)
    args = parser.parse_args()
    name = args.name.strip()
    entity_id = args.entity_id.strip()
    if not 1 <= len(name) <= 100:
        parser.error("Application name must be 1–100 characters.")
    if not 1 <= len(entity_id) <= 1024 or any(char.isspace() for char in entity_id) or ":" not in entity_id:
        parser.error("Entity ID must be a stable URI, up to 1024 characters.")
    try:
        acs_url = validate_acs_url(args.acs_url)
    except ValueError as error:
        parser.error(str(error))

    with SessionLocal() as db:
        existing = find_application_by_entity_id(db, entity_id)
        if existing is not None:
            if existing.name != name or existing.acs_url != acs_url or not existing.is_active:
                parser.exit(1, "Entity ID already exists with a different configuration or is disabled.\n")
            print(f"Application already registered: {existing.name} ({existing.entity_id})")
            return
        db.add(Application(name=name, entity_id=entity_id, acs_url=acs_url))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            parser.exit(1, "Application registration conflicted with an existing record.\n")
    print(f"Registered {name} ({entity_id})")


if __name__ == "__main__":
    main()
