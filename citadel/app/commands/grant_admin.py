"""Grant administrator access to an existing active account."""

from argparse import ArgumentParser

from app.database.connection import SessionLocal
from app.repositories.users import find_by_email


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    with SessionLocal() as db:
        user = find_by_email(db, args.email.strip().casefold())
        if user is None or not user.is_active:
            parser.error("No active account found for that email.")
        user.is_admin = True
        db.commit()
    print("Administrator access enabled.")


if __name__ == "__main__":
    main()
