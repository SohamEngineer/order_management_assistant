"""Development seed data. Run with: `python -m app.db.seed`. Safe to run more than once."""

import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import Database
from app.models import Category, MenuItem, User

# Not a password hash, so nobody can log in as these users. Phase 3 adds real hashing.
NO_LOGIN = "!"

CUSTOMERS = [("Asha Example", "asha@example.com"), ("Ravi Example", "ravi@example.com")]

# category name, slug, items as (name, slug, price, is_vegetarian)
MENU = [
    (
        "Starters",
        "starters",
        [
            ("Tomato Soup", "tomato-soup", "4.50", True),
            ("Chicken Wings", "chicken-wings", "7.00", False),
        ],
    ),
    (
        "Mains",
        "mains",
        [
            ("Margherita Pizza", "margherita-pizza", "9.50", True),
            ("Grilled Chicken", "grilled-chicken", "12.00", False),
        ],
    ),
    ("Desserts", "desserts", [("Chocolate Brownie", "chocolate-brownie", "5.00", True)]),
    ("Beverages", "beverages", [("Fresh Lime Soda", "fresh-lime-soda", "2.50", True)]),
]


async def seed(session: AsyncSession) -> None:
    for full_name, email in CUSTOMERS:
        if await session.scalar(select(User.id).where(User.email == email)) is None:
            session.add(User(full_name=full_name, email=email, password_hash=NO_LOGIN))

    for position, (category_name, category_slug, items) in enumerate(MENU):
        category = await session.scalar(select(Category).where(Category.slug == category_slug))
        if category is None:
            category = Category(name=category_name, slug=category_slug, display_order=position)
            session.add(category)
            await session.flush()  # assigns category.id
        for name, slug, price, vegetarian in items:
            if await session.scalar(select(MenuItem.id).where(MenuItem.slug == slug)) is None:
                session.add(
                    MenuItem(
                        category_id=category.id,
                        name=name,
                        slug=slug,
                        price=Decimal(price),
                        is_vegetarian=vegetarian,
                    )
                )
    await session.commit()


async def main() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise SystemExit("Seed data is for development only.")
    database = Database(settings.database_url)
    try:
        async with database.session_factory() as session:
            await seed(session)
    finally:
        await database.dispose()
    print("Seed data loaded.")


if __name__ == "__main__":
    asyncio.run(main())
