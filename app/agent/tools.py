from __future__ import annotations

from langchain_core.tools import tool

from app.db import crud
from app.db.session import AsyncSessionLocal
from app.agent.schemas import (
    HotelOut,
    RoomOut,
    AvailableRoomOut,
    CheapestOptionOut,
    ListHotelsArgs,
    FindHotelArgs,
    GetHotelRoomsByNameArgs,
    ListRoomTypesInCityArgs,
    AvailabilityByHotelNameArgs,
    CheapestOptionsArgs,
    ListReservationsArgs, ReservationOut,
    CreateReservationArgs, CreateReservationOut,
    CancelReservationArgs, CancelReservationOut,
)

# ---------------- Hotels ----------------
@tool(args_schema=ListHotelsArgs)
async def tool_list_hotels(city: str | None = None, country: str | None = None) -> list[dict]:
    """List hotels; optionally filter by city/country."""
    async with AsyncSessionLocal() as session:
        hotels = await crud.list_hotels(session, city=city, country=country)
        return [HotelOut(hotel_id=h.id, name=h.name, city=h.city, country=h.country).model_dump() for h in hotels]


@tool(args_schema=FindHotelArgs)
async def tool_find_hotel(query: str, city: str | None = None, country: str | None = None) -> list[dict]:
    """Fuzzy-search hotels by name; optionally filter by city/country."""
    async with AsyncSessionLocal() as session:
        hotels = await crud.find_hotels(session, query=query, city=city, country=country)
        return [HotelOut(hotel_id=h.id, name=h.name, city=h.city, country=h.country).model_dump() for h in hotels]


# ---------------- Rooms & prices ----------------
@tool(args_schema=GetHotelRoomsByNameArgs)
async def tool_get_hotel_rooms_by_name(hotel_name: str, city: str | None = None) -> dict:
    """Resolve a hotel by name (and optional city) and return its room types + prices (no dates required)."""
    async with AsyncSessionLocal() as session:
        matches = await crud.find_hotels(session, query=hotel_name, city=city)
        if not matches:
            return {"error": f"No hotel found matching '{hotel_name}'."}

        hotel = matches[0]
        rooms = await crud.list_rooms_by_hotel(session, hotel.id)
        return {
            "hotel": HotelOut(hotel_id=hotel.id, name=hotel.name, city=hotel.city, country=hotel.country).model_dump(),
            "rooms": [
                RoomOut(
                    room_id=r.id,
                    hotel_id=r.hotel_id,
                    room_type=r.room_type,
                    capacity=int(r.capacity),
                    nightly_price_eur=float(r.nightly_price_eur),
                    inventory=int(r.inventory),
                ).model_dump()
                for r in rooms
            ],
        }


@tool(args_schema=ListRoomTypesInCityArgs)
async def tool_list_room_types_in_city(city: str, country: str | None = None) -> list[dict]:
    """List room options (hotel + room type + price + inventory) across a city."""
    async with AsyncSessionLocal() as session:
        return await crud.list_room_types_in_city(session, city=city, country=country)


# ---------------- Availability ----------------
@tool(args_schema=AvailabilityByHotelNameArgs)
async def tool_availability_by_hotel_name(
    hotel_name: str,
    check_in,
    check_out,
    guests: int = 2,
    city: str | None = None,
    room_type: str | None = None,
) -> dict:
    """Resolve hotel name then check availability in the date range; returns available room_ids and prices."""
    async with AsyncSessionLocal() as session:
        matches = await crud.find_hotels(session, query=hotel_name, city=city)
        if not matches:
            return {"error": f"No hotel found matching '{hotel_name}'."}

        hotel = matches[0]
        avail = await crud.available_rooms(session, hotel.id, check_in, check_out, guests, room_type=room_type)
        return {
            "hotel": HotelOut(hotel_id=hotel.id, name=hotel.name, city=hotel.city, country=hotel.country).model_dump(),
            "availability": [AvailableRoomOut(**a).model_dump() for a in avail],
        }


@tool(args_schema=CheapestOptionsArgs)
async def tool_cheapest_options(
    city: str,
    check_in,
    check_out,
    guests: int = 2,
    country: str | None = None
) -> list[dict]:
    """Return the cheapest available room options in a city for a date range."""
    async with AsyncSessionLocal() as session:
        rows = await crud.cheapest_options(
            session, city=city, check_in=check_in, check_out=check_out, guests=guests, country=country, limit=5
        )
        return [CheapestOptionOut(**r).model_dump() for r in rows]


# ---------------- Reservations ----------------
@tool(args_schema=ListReservationsArgs)
async def tool_list_reservations(user_id: str) -> list[dict]:
    """List reservations for the current user."""
    async with AsyncSessionLocal() as session:
        rows = await crud.list_user_reservations(session, user_id=user_id)
        return [ReservationOut(**r).model_dump() for r in rows]


@tool(args_schema=CreateReservationArgs)
async def tool_create_reservation(
    user_id: str,
    hotel_id: int,
    room_id: int,
    check_in,
    check_out,
    guests: int = 2,
    approved: bool = False,
) -> dict:
    """Create a reservation (DB write). Requires approved=True to proceed."""
    if not approved:
        return {
            "error": "CONFIRMATION_REQUIRED",
            "message": "Booking requires explicit approval. Reply 'approve' to proceed."
        }

    async with AsyncSessionLocal() as session:
        r = await crud.create_reservation(session, user_id, hotel_id, room_id, check_in, check_out, guests)
        return CreateReservationOut(reservation_id=r.id, status=r.status).model_dump()


@tool(args_schema=CancelReservationArgs)
async def tool_cancel_reservation(
    user_id: str,
    reservation_id: int,
    approved: bool = False,
) -> dict:
    """Cancel a reservation (DB write). Requires approved=True to proceed."""
    if not approved:
        return {
            "error": "CONFIRMATION_REQUIRED",
            "message": "Cancellation requires explicit approval. Reply 'approve' to proceed."
        }

    async with AsyncSessionLocal() as session:
        await crud.cancel_reservation(session, user_id=user_id, reservation_id=reservation_id)
        return CancelReservationOut(reservation_id=reservation_id, status="CANCELLED").model_dump()
