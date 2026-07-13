"""Seed script: populates models and model_colors for iPhone 12–17 lineup."""

import asyncio
import uuid

from sqlalchemy import select

from src.db.base import async_session, engine, Base
from src.db.models import Model, ModelColor


IPHONES: list[dict] = [
    # iPhone 12 family
    {"name": "iPhone 12 mini", "short_name": "12 mini", "sort_order": 1,
     "colors": [("Black", "#1F2020"), ("White", "#F5F5F0"), ("Red", "#BF0013"),
                ("Green", "#D5EDDC"), ("Blue", "#023B63")]},
    {"name": "iPhone 12", "short_name": "12", "sort_order": 2,
     "colors": [("Black", "#1F2020"), ("White", "#F5F5F0"), ("Red", "#BF0013"),
                ("Green", "#D5EDDC"), ("Blue", "#023B63"), ("Purple", "#B4A7C7")]},
    {"name": "iPhone 12 Pro", "short_name": "12 Pro", "sort_order": 3,
     "colors": [("Graphite", "#54524F"), ("Silver", "#E3E4DF"), ("Gold", "#FCEBD3"),
                ("Pacific Blue", "#2D4E5C")]},
    {"name": "iPhone 12 Pro Max", "short_name": "12 Pro Max", "sort_order": 4,
     "colors": [("Graphite", "#54524F"), ("Silver", "#E3E4DF"), ("Gold", "#FCEBD3"),
                ("Pacific Blue", "#2D4E5C")]},
    # iPhone 13 family
    {"name": "iPhone 13 mini", "short_name": "13 mini", "sort_order": 10,
     "colors": [("Midnight", "#3E4042"), ("Starlight", "#FAF6F2"), ("Red", "#BF0013"),
                ("Blue", "#276787"), ("Pink", "#FADDD7"), ("Green", "#394C38")]},
    {"name": "iPhone 13", "short_name": "13", "sort_order": 11,
     "colors": [("Midnight", "#3E4042"), ("Starlight", "#FAF6F2"), ("Red", "#BF0013"),
                ("Blue", "#276787"), ("Pink", "#FADDD7"), ("Green", "#394C38")]},
    {"name": "iPhone 13 Pro", "short_name": "13 Pro", "sort_order": 12,
     "colors": [("Graphite", "#54524F"), ("Silver", "#E3E4DF"), ("Gold", "#FCEBD3"),
                ("Sierra Blue", "#A7C1D2"), ("Alpine Green", "#576856")]},
    {"name": "iPhone 13 Pro Max", "short_name": "13 Pro Max", "sort_order": 13,
     "colors": [("Graphite", "#54524F"), ("Silver", "#E3E4DF"), ("Gold", "#FCEBD3"),
                ("Sierra Blue", "#A7C1D2"), ("Alpine Green", "#576856")]},
    # iPhone 14 family
    {"name": "iPhone 14", "short_name": "14", "sort_order": 20,
     "colors": [("Midnight", "#3E4042"), ("Starlight", "#FAF6F2"), ("Red", "#BF0013"),
                ("Blue", "#A0B4C8"), ("Purple", "#E5DDEA"), ("Yellow", "#F9E479")]},
    {"name": "iPhone 14 Plus", "short_name": "14 Plus", "sort_order": 21,
     "colors": [("Midnight", "#3E4042"), ("Starlight", "#FAF6F2"), ("Red", "#BF0013"),
                ("Blue", "#A0B4C8"), ("Purple", "#E5DDEA"), ("Yellow", "#F9E479")]},
    {"name": "iPhone 14 Pro", "short_name": "14 Pro", "sort_order": 22,
     "colors": [("Space Black", "#403E3C"), ("Silver", "#E3E4DF"),
                ("Gold", "#FCEBD3"), ("Deep Purple", "#594D5E")]},
    {"name": "iPhone 14 Pro Max", "short_name": "14 Pro Max", "sort_order": 23,
     "colors": [("Space Black", "#403E3C"), ("Silver", "#E3E4DF"),
                ("Gold", "#FCEBD3"), ("Deep Purple", "#594D5E")]},
    # iPhone 15 family
    {"name": "iPhone 15", "short_name": "15", "sort_order": 30,
     "colors": [("Black", "#3C3C3D"), ("Blue", "#D4E4F0"), ("Green", "#D0DEC8"),
                ("Yellow", "#F4E99F"), ("Pink", "#F4CEC6")]},
    {"name": "iPhone 15 Plus", "short_name": "15 Plus", "sort_order": 31,
     "colors": [("Black", "#3C3C3D"), ("Blue", "#D4E4F0"), ("Green", "#D0DEC8"),
                ("Yellow", "#F4E99F"), ("Pink", "#F4CEC6")]},
    {"name": "iPhone 15 Pro", "short_name": "15 Pro", "sort_order": 32,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Blue Titanium", "#3D4550")]},
    {"name": "iPhone 15 Pro Max", "short_name": "15 Pro Max", "sort_order": 33,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Blue Titanium", "#3D4550")]},
    # iPhone 16 family
    {"name": "iPhone 16", "short_name": "16", "sort_order": 40,
     "colors": [("Black", "#222223"), ("White", "#F2F2F7"), ("Pink", "#EFBCCC"),
                ("Teal", "#B0D4D1"), ("Ultramarine", "#7A88CF")]},
    {"name": "iPhone 16 Plus", "short_name": "16 Plus", "sort_order": 41,
     "colors": [("Black", "#222223"), ("White", "#F2F2F7"), ("Pink", "#EFBCCC"),
                ("Teal", "#B0D4D1"), ("Ultramarine", "#7A88CF")]},
    {"name": "iPhone 16 Pro", "short_name": "16 Pro", "sort_order": 42,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Desert Titanium", "#C2A570")]},
    {"name": "iPhone 16 Pro Max", "short_name": "16 Pro Max", "sort_order": 43,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Desert Titanium", "#C2A570")]},
    # iPhone 17 family (anticipated)
    {"name": "iPhone 17", "short_name": "17", "sort_order": 50,
     "colors": [("Black", "#1C1C1E"), ("White", "#F5F5F7"), ("Green", "#4A6B4A"),
                ("Blue", "#5B7FA6")]},
    {"name": "iPhone 17 Air", "short_name": "17 Air", "sort_order": 51,
     "colors": [("Black", "#1C1C1E"), ("Starlight", "#FAF6F2"),
                ("Green", "#4A6B4A"), ("Blue", "#5B7FA6")]},
    {"name": "iPhone 17 Pro", "short_name": "17 Pro", "sort_order": 52,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Green Titanium", "#4A5C4A")]},
    {"name": "iPhone 17 Pro Max", "short_name": "17 Pro Max", "sort_order": 53,
     "colors": [("Black Titanium", "#2E2C2D"), ("White Titanium", "#E3E4DF"),
                ("Natural Titanium", "#928A81"), ("Green Titanium", "#4A5C4A")]},
]


def make_slug(name: str) -> str:
    return name.lower().replace(" ", "-")


async def seed() -> None:
    async with async_session() as session:
        # Check if already seeded
        result = await session.execute(select(Model).limit(1))
        if result.scalar_one_or_none():
            print("Models already seeded, skipping.")
            return

        for item in IPHONES:
            model_id = uuid.uuid4()
            model = Model(
                id=model_id,
                brand="Apple",
                name=item["name"],
                short_name=item["short_name"],
                slug=make_slug(item["name"]),
                sort_order=item["sort_order"],
                is_active=True,
            )
            session.add(model)

            for color_name, color_hex in item["colors"]:
                color = ModelColor(
                    id=uuid.uuid4(),
                    model_id=model_id,
                    color_name=color_name,
                    color_hex=color_hex,
                )
                session.add(color)

        await session.commit()
        print(f"Seeded {len(IPHONES)} models with colors.")


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
