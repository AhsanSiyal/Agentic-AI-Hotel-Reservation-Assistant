from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Hotel, Room, Reservation


# ---------- Hotels ----------
async def list_hotels(session: AsyncSession, city: str | None = None, country: str | None = None) -> list[Hotel]:
    stmt = select(Hotel)
    if city:
        stmt = stmt.where(func.lower(Hotel.city) == city.lower())
    if country:
        stmt = stmt.where(func.lower(Hotel.country) == country.lower())
    stmt = stmt.order_by(Hotel.city.asc(), Hotel.name.asc())
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def find_hotels(session: AsyncSession, query: str, city: str | None = None, country: str | None = None) -> list[Hotel]:
    q = f"%{query.strip().lower()}%"
    stmt = select(Hotel).where(func.lower(Hotel.name).like(q))
    if city:
        stmt = stmt.where(func.lower(Hotel.city) == city.lower())
    if country:
        stmt = stmt.where(func.lower(Hotel.country) == country.lower())
    stmt = stmt.order_by(Hotel.name.asc()).limit(10)
    res = await session.execute(stmt)
    return list(res.scalars().all())


# ---------- Rooms ----------
async def list_rooms_by_hotel(session: AsyncSession, hotel_id: int) -> list[Room]:
    stmt = select(Room).where(Room.hotel_id == hotel_id).order_by(Room.nightly_price_eur.asc())
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def list_room_types_in_city(session: AsyncSession, city: str, country: str | None = None) -> list[dict]:
    stmt = (
        select(Hotel.id, Hotel.name, Room.id, Room.room_type, Room.capacity, Room.nightly_price_eur, Room.inventory)
        .join(Room, Room.hotel_id == Hotel.id)
        .where(func.lower(Hotel.city) == city.lower())
        .order_by(Hotel.name.asc(), Room.nightly_price_eur.asc())
    )
    if country:
        stmt = stmt.where(func.lower(Hotel.country) == country.lower())

    res = await session.execute(stmt)
    rows = res.all()
    out: list[dict] = []
    for hotel_id, hotel_name, room_id, room_type, capacity, price, inventory in rows:
        out.append(
            dict(
                hotel_id=int(hotel_id),
                hotel_name=str(hotel_name),
                room_id=int(room_id),
                room_type=str(room_type),
                capacity=int(capacity),
                nightly_price_eur=float(price),
                inventory=int(inventory),
            )
        )
    return out


# ---------- Availability ----------
async def available_rooms(
    session: AsyncSession,
    hotel_id: int,
    check_in: date,
    check_out: date,
    guests: int,
    room_type: str | None = None,
) -> list[dict]:
    # rooms that can fit guests
    room_stmt = select(Room).where(Room.hotel_id == hotel_id, Room.capacity >= guests)
    if room_type:
        room_stmt = room_stmt.where(func.lower(Room.room_type) == room_type.lower())
    room_stmt = room_stmt.order_by(Room.nightly_price_eur.asc())
    room_res = await session.execute(room_stmt)
    rooms = list(room_res.scalars().all())
    if not rooms:
        return []

    # Count overlapping CONFIRMED reservations per room
    overlap_stmt = (
        select(Reservation.room_id, func.count(Reservation.id).label("booked"))
        .where(
            Reservation.hotel_id == hotel_id,
            Reservation.status == "CONFIRMED",
            Reservation.check_in < check_out,
            Reservation.check_out > check_in,
        )
        .group_by(Reservation.room_id)
    )
    overlap_res = await session.execute(overlap_stmt)
    booked_map = {rid: int(cnt) for rid, cnt in overlap_res.all()}

    out: list[dict] = []
    for r in rooms:
        booked = booked_map.get(r.id, 0)
        avail = max(int(r.inventory) - booked, 0)
        if avail <= 0:
            continue
        out.append(
            dict(
                room_id=r.id,
                hotel_id=r.hotel_id,
                room_type=r.room_type,
                capacity=int(r.capacity),
                nightly_price_eur=float(r.nightly_price_eur),
                available_units=int(avail),
            )
        )
    return out


async def cheapest_options(
    session: AsyncSession,
    city: str,
    check_in: date,
    check_out: date,
    guests: int,
    country: str | None = None,
    limit: int = 5,
) -> list[dict]:
    hotels = await list_hotels(session, city=city, country=country)
    out: list[dict] = []
    for h in hotels:
        avail = await available_rooms(session, h.id, check_in, check_out, guests)
        for a in avail:
            out.append(
                dict(
                    hotel_id=h.id,
                    hotel_name=h.name,
                    room_id=a["room_id"],
                    room_type=a["room_type"],
                    capacity=a["capacity"],
                    nightly_price_eur=a["nightly_price_eur"],
                    available_units=a["available_units"],
                )
            )
    out.sort(key=lambda x: x["nightly_price_eur"])
    return out[:limit]


# ---------- Reservations ----------
async def list_user_reservations(session: AsyncSession, user_id: str) -> list[dict]:
    stmt = (
        select(
            Reservation.id,
            Reservation.hotel_id,
            Hotel.name.label("hotel_name"),
            Reservation.room_id,
            Reservation.check_in,
            Reservation.check_out,
            Reservation.guests,
            Reservation.status,
            Reservation.created_at,
        )
        .join(Hotel, Hotel.id == Reservation.hotel_id)
        .where(Reservation.user_id == user_id)
        .order_by(Reservation.created_at.desc())
        .limit(50)
    )
    res = await session.execute(stmt)
    rows = res.all()
    out: list[dict] = []
    for rid, hotel_id, hotel_name, room_id, ci, co, guests, status, created_at in rows:
        out.append(
            dict(
                reservation_id=int(rid),
                hotel_id=int(hotel_id),
                hotel_name=str(hotel_name),
                room_id=int(room_id),
                check_in=ci,
                check_out=co,
                guests=int(guests),
                status=str(status),
                created_at=created_at,
            )
        )
    return out


async def create_reservation(
    session: AsyncSession,
    user_id: str,
    hotel_id: int,
    room_id: int,
    check_in: date,
    check_out: date,
    guests: int,
) -> Reservation:
    # Validate room
    room_stmt = select(Room).where(Room.id == room_id, Room.hotel_id == hotel_id)
    room_res = await session.execute(room_stmt)
    room = room_res.scalar_one_or_none()
    if room is None:
        raise ValueError("Room not found for given hotel/room.")
    if int(room.capacity) < guests:
        raise ValueError("Room capacity is insufficient.")

    # Availability for that room
    overlap_stmt = (
        select(func.count(Reservation.id))
        .where(
            Reservation.hotel_id == hotel_id,
            Reservation.room_id == room_id,
            Reservation.status == "CONFIRMED",
            Reservation.check_in < check_out,
            Reservation.check_out > check_in,
        )
    )
    booked = int((await session.execute(overlap_stmt)).scalar_one() or 0)
    if booked >= int(room.inventory):
        raise ValueError("No availability for this room in the date range.")

    r = Reservation(
        user_id=user_id,
        hotel_id=hotel_id,
        room_id=room_id,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        status="CONFIRMED",
    )
    session.add(r)
    await session.commit()
    await session.refresh(r)
    return r


async def cancel_reservation(session: AsyncSession, user_id: str, reservation_id: int) -> None:
    stmt = select(Reservation).where(Reservation.id == reservation_id, Reservation.user_id == user_id)
    res = await session.execute(stmt)
    r = res.scalar_one_or_none()
    if r is None:
        raise ValueError("Reservation not found.")
    if r.status == "CANCELLED":
        return
    r.status = "CANCELLED"
    await session.commit()
