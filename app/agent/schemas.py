# app/agent/schemas.py
from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


def parse_date_flexible(v) -> date:
    """
    Accepts:
      - YYYY-MM-DD
      - DD-MM-YYYY
      - DD/MM/YYYY
    """
    if isinstance(v, date):
        return v
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, str):
        s = v.strip()
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
    raise ValueError("Invalid date. Use YYYY-MM-DD or DD-MM-YYYY or DD/MM/YYYY.")


# ---------------- Outputs ----------------
class HotelOut(BaseModel):
    hotel_id: int
    name: str
    city: str
    country: str


class RoomOut(BaseModel):
    room_id: int
    hotel_id: int
    room_type: str
    capacity: int
    nightly_price_eur: float
    inventory: int


class AvailableRoomOut(BaseModel):
    room_id: int
    hotel_id: int
    room_type: str
    capacity: int
    nightly_price_eur: float
    available_units: int


class CheapestOptionOut(BaseModel):
    hotel_id: int
    hotel_name: str
    room_id: int
    room_type: str
    capacity: int
    nightly_price_eur: float
    available_units: int


# ---------------- User-friendly tool args ----------------
class ListHotelsArgs(BaseModel):
    city: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, max_length=120)


class FindHotelArgs(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)
    city: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, max_length=120)


class GetHotelRoomsByNameArgs(BaseModel):
    hotel_name: str = Field(..., min_length=2, max_length=200)
    city: Optional[str] = Field(default=None, max_length=120)


class ListRoomTypesInCityArgs(BaseModel):
    city: str = Field(..., min_length=2, max_length=120)
    country: Optional[str] = Field(default=None, max_length=120)


class AvailabilityByHotelNameArgs(BaseModel):
    hotel_name: str = Field(..., min_length=2, max_length=200)
    check_in: date
    check_out: date
    guests: int = Field(default=2, ge=1, le=10)
    city: Optional[str] = Field(default=None, max_length=120)
    room_type: Optional[str] = Field(default=None, max_length=64)

    @field_validator("check_in", "check_out", mode="before")
    @classmethod
    def _parse_dates(cls, v):
        return parse_date_flexible(v)


class CheapestOptionsArgs(BaseModel):
    city: str = Field(..., min_length=2, max_length=120)
    check_in: date
    check_out: date
    guests: int = Field(default=2, ge=1, le=10)
    country: Optional[str] = Field(default=None, max_length=120)

    @field_validator("check_in", "check_out", mode="before")
    @classmethod
    def _parse_dates(cls, v):
        return parse_date_flexible(v)


# ---------------- Reservation tool args/outputs ----------------
class ListReservationsArgs(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=120)


class ReservationOut(BaseModel):
    reservation_id: int
    hotel_id: int
    hotel_name: str
    room_id: int
    check_in: date
    check_out: date
    guests: int
    status: str
    created_at: datetime


class CreateReservationArgs(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=120)
    hotel_id: int = Field(..., ge=1)
    room_id: int = Field(..., ge=1)
    check_in: date
    check_out: date
    guests: int = Field(default=2, ge=1, le=10)

    # IMPORTANT: enforced approval for DB write actions
    approved: bool = False

    @field_validator("check_in", "check_out", mode="before")
    @classmethod
    def _parse_dates(cls, v):
        return parse_date_flexible(v)


class CreateReservationOut(BaseModel):
    reservation_id: int
    status: str


class CancelReservationArgs(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=120)
    reservation_id: int = Field(..., ge=1)

    # IMPORTANT: enforced approval for DB write actions
    approved: bool = False


class CancelReservationOut(BaseModel):
    reservation_id: int
    status: str
