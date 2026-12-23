"""Create the first administrator. Run with: `python -m app.scripts.create_admin`."""

import asyncio
import getpass

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import Database
from app.models.enums import UserRole
from app.schemas.auth import RegisterRequest
from app.services.auth import AuthService


async def create_admin(data: RegisterRequest) -> None:
    database = Database(get_settings().database_url)
    try:
        async with database.session_factory() as session:
            await AuthService(session).register(data, role=UserRole.ADMIN)
    finally:
        await database.dispose()


def main() -> None:
    full_name = input("Full name: ")
    email = input("Email: ")
    password = getpass.getpass("Password (8 or more characters, hidden while typing): ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("The passwords do not match.")
    try:
        data = RegisterRequest(full_name=full_name, email=email, password=password)
    except ValidationError as exc:
        # Print only field names and messages, never the typed values.
        problems = "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors())
        raise SystemExit(problems) from None
    try:
        asyncio.run(create_admin(data))
    except AppError as exc:
        raise SystemExit(exc.message) from None
    print("Administrator created.")


if __name__ == "__main__":
    main()
