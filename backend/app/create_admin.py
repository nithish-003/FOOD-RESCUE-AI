"""Interactive command for creating the initial administrator account."""

from getpass import getpass

from pydantic import ValidationError

from backend.app.database import SessionLocal, initialize_database
from backend.app.schemas.auth import AdminCreateRequest
from backend.app.services.auth_service import create_initial_admin


def main() -> None:
    initialize_database()

    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip()
    password = getpass("Admin password (input hidden): ")
    password_confirmation = getpass("Confirm admin password: ")

    if password != password_confirmation:
        raise SystemExit("Passwords do not match.")

    try:
        request = AdminCreateRequest(
            full_name=full_name,
            email=email,
            password=password,
        )
    except ValidationError:
        raise SystemExit(
            "Invalid admin details. Check the email and password requirements."
        ) from None

    with SessionLocal() as db:
        try:
            create_initial_admin(db, request)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc

    print("Initial admin account created.")


if __name__ == "__main__":
    main()
