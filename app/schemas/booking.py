"""схемы для бронирований и проверки доступности слотов"""

import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.booking import BookingStatus
from app.schemas.room import TimeSlotResponse


class BookingCreateRequest(BaseModel):
    """Данные для создания нового бронирования"""

    room_id: int
    slot_id: int
    date: datetime.date

    @field_validator("date")
    @classmethod
    def validate_date_not_in_past(cls, value: datetime.date) -> datetime.date:
        """Дата бронирования не может быть в прошлом"""
        if value < datetime.date.today():
            raise ValueError("Дата бронирования не может быть в прошлом")
        return value


class BookingResponse(BaseModel):
    """Полные данные бронирования, возвращаемые в ответах API"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    slot_id: int
    date: datetime.date
    status: BookingStatus
    user_id: int
    slot: TimeSlotResponse


class SlotAvailabilityResponse(BaseModel):
    """Доступность конкретного временного слота на запрошенную дату"""

    slot: TimeSlotResponse
    is_available: bool


class RoomAvailabilityResponse(BaseModel):
    """Доступность всех временных слотов конкретной комнаты на дату."""

    room_id: int
    room_name: str
    room_description: str | None
    slots: list[SlotAvailabilityResponse]
