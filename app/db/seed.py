from __future__ import annotations

import random
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Hotel, Room, User
from app.auth import hash_password


ROOM_CATALOG = [
    # room_type, capacity, (min_price, max_price), inventory_range
    ("single", 1, (70, 130), (4, 10)),
    ("double", 2, (100, 190), (4, 12)),
    ("twin", 2, (105, 200), (3, 10)),
    ("family", 4, (140, 260), (2, 8)),
    ("suite", 3, (200, 420), (1, 5)),
    ("deluxe", 2, (160, 320), (1, 6)),
    ("apartment", 4, (180, 380), (1, 4)),
]

# (city, country, hotel_names)
HOTELS_BY_CITY = [
    ("Vienna", "Austria", [
        "Danube View Hotel",
        "Old Town Boutique",
        "Ringstraße Grand",
        "Prater Park Stay",
    ]),
    ("Graz", "Austria", [
        "Mur Riverside Stay",
        "Graz Central Suites",
        "Schlossberg Lodge",
    ]),
    ("Salzburg", "Austria", [
        "Mozart Plaza Hotel",
        "Old Town Salzburg Inn",
        "Mirabell Gardens Stay",
    ]),
    ("Linz", "Austria", [
        "Danube Linz Hotel",
        "Ars Electronica Stay",
    ]),
    ("Innsbruck", "Austria", [
        "Alpine Peak Hotel",
        "Golden Roof Boutique",
    ]),
    ("Munich", "Germany", [
        "Isar River Hotel",
        "Bavarian Central Inn",
        "Marienplatz Boutique",
    ]),
    ("Prague", "Czech Republic", [
        "Charles Bridge Hotel",
        "Old Town Prague Suites",
        "Vltava View Boutique",
    ]),
    ("Budapest", "Hungary", [
        "Danube Budapest Hotel",
        "Thermal Spa Stay",
        "Buda Castle Boutique",
    ]),
    ("Zurich", "Switzerland", [
        "Lake Zurich Hotel",
        "Bahnhofstrasse Suites",
    ]),
    ("Milan", "Italy", [
        "Duomo Grand Hotel",
        "Navigli Boutique Stay",
    ]),
]


def _pick_rooms_for_hotel(hotel_name: str) -> list[Room]:
    """
    Choose a realistic mix of room types for each hotel.
    """
    rng = random.Random(hotel_name)  # stable per hotel across runs

    # pick 4-6 room types
    k = rng.randint(4, 6)
    selected = rng.sample(ROOM_CATALOG, k=k)

    rooms: list[Room] = []
    for room_type, cap, (pmin, pmax), (imin, imax) in selected:
        price = round(rng.uniform(pmin, pmax), 2)
        inv = rng.randint(imin, imax)
        rooms.append(
            Room(
                room_type=room_type,
                capacity=cap,
                nightly_price_eur=price,
                inventory=inv,
            )
        )
    # Sort by price for nicer outputs
    rooms.sort(key=lambda r: float(r.nightly_price_eur))
    return rooms


async def seed_demo(session: AsyncSession) -> None:
    """
    Idempotent seed:
    - Adds hotels/rooms if they don't exist yet.
    - Resets demo user credentials.
    """
    # Ensure demo user exists (reset password)
    await session.execute(delete(User).where(User.username == "demo"))
    session.add(User(username="demo", password_hash=hash_password("demo1234"), is_active=True))

    # Existing hotel names for idempotency
    existing = await session.execute(select(Hotel.name))
    existing_names = set(existing.scalars().all())

    to_add: list[Hotel] = []
    for city, country, hotel_names in HOTELS_BY_CITY:
        for name in hotel_names:
            if name in existing_names:
                continue
            h = Hotel(name=name, city=city, country=country)
            h.rooms = _pick_rooms_for_hotel(name)
            to_add.append(h)

    if to_add:
        session.add_all(to_add)

    await session.commit()
