"""схемы для переговорных комнат и временных слотов"""

import datetime

from pydantic import BaseModel, ConfigDict, model_validator


class TimeSlotCreateRequest(BaseModel):
    """Данные для создания нового временного слота"""

    start_time: datetime.time
    end_time: datetime.time

    @model_validator(mode="after")
    def validate_end_after_start(self) -> "TimeSlotCreateRequest":
        """Время окончания слота должно быть позже времени начала"""
        if self.end_time <= self.start_time:
            raise ValueError("Время окончания должно быть позже времени начала")
        return self


class TimeSlotResponse(BaseModel):
    """Данные временного слота, возвращаемые в ответах API"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    start_time: datetime.time
    end_time: datetime.time


class RoomCreateRequest(BaseModel):
    """Данные для создания новой переговорной комнаты"""

    name: str
    description: str | None = None
    slots: list[TimeSlotCreateRequest] = []


class RoomUpdateRequest(BaseModel):
    """Поля переговорной комнаты, допустимые к обновлению"""

    name: str | None = None
    description: str | None = None


class RoomResponse(BaseModel):
    """Полные данные переговорной комнаты со списком её слотов"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    slots: list[TimeSlotResponse]