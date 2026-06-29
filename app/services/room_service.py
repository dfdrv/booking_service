"""Сервис управления переговорными комнатами и их временными слотами"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.room import Room, TimeSlot
from app.schemas.room import RoomCreateRequest, RoomUpdateRequest, TimeSlotCreateRequest
from app.services.exceptions import ConflictError, NotFoundError


class RoomService:
    """CRUD-операции над переговорными комнатами и временными слотами"""

    def __init__(self, db_session: Session) -> None:
        self.db = db_session

    # ── Комнаты ───────────────────────────────────────────────────────────────

    def get_all_rooms(self) -> list[Room]:
        """Возвращает список всех переговорных комнат"""
        return self.db.query(Room).all()

    def get_room_by_id(self, room_id: int) -> Room:
        """Возвращает комнату по идентификатору

        """
        room = self.db.get(Room, room_id)
        if room is None:
            raise NotFoundError(f"Переговорная комната с id={room_id} не найдена")
        return room

    def create_room(self, room_data: RoomCreateRequest) -> Room:
        """Создаёт новую переговорную комнату с начальным набором слотов

        """
        if self.db.query(Room).filter(Room.name == room_data.name).first():
            raise ConflictError(f"Комната с названием '{room_data.name}' уже существует")

        new_room = Room(name=room_data.name, description=room_data.description)
        self.db.add(new_room)
        self.db.flush()

        for slot_data in room_data.slots:
            self._create_slot_for_room(new_room, slot_data)

        self.db.commit()
        self.db.refresh(new_room)
        return new_room

    def update_room(self, room_id: int, update_data: RoomUpdateRequest) -> Room:
        """Обновляет название или описание переговорной комнаты

        """
        room = self.get_room_by_id(room_id)
        if update_data.name is not None:
            existing_room = (
                self.db.query(Room)
                .filter(Room.name == update_data.name, Room.id != room_id)
                .first()
            )
            if existing_room is not None:
                raise ConflictError(
                    f"Комната с названием '{update_data.name}' уже существует"
                )
            room.name = update_data.name
        if update_data.description is not None:
            room.description = update_data.description
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Не удалось обновить комнату из-за конфликта данных")
        self.db.refresh(room)
        return room

    def delete_room(self, room_id: int) -> None:
        """Удаляет переговорную комнату вместе со всеми её слотами

        """
        room = self.get_room_by_id(room_id)
        if self._room_has_bookings(room_id):
            raise ConflictError(
                "Нельзя удалить комнату, по которой уже есть бронирования"
            )
        self.db.delete(room)
        self.db.commit()

    # ── Слоты ────────────────────────────────────────────────────────────────

    def add_slot_to_room(self, room_id: int, slot_data: TimeSlotCreateRequest) -> TimeSlot:
        """Добавляет новый временной слот к указанной комнате

        """
        room = self.get_room_by_id(room_id)
        new_slot = self._create_slot_for_room(room, slot_data)
        self.db.commit()
        self.db.refresh(new_slot)
        return new_slot

    def delete_slot_from_room(self, room_id: int, slot_id: int) -> None:
        """Удаляет временной слот из переговорной комнаты

        """
        slot = self.db.get(TimeSlot, slot_id)
        if slot is None or slot.room_id != room_id:
            raise NotFoundError(f"Слот с id={slot_id} не найден в комнате id={room_id}")
        if self._slot_has_bookings(slot_id):
            raise ConflictError("Нельзя удалить слот, по которому уже есть бронирования")
        self.db.delete(slot)
        self.db.commit()

    def _room_has_bookings(self, room_id: int) -> bool:
        """Проверяет, есть ли бронирования для комнаты"""
        return (
            self.db.query(Booking.id).filter(Booking.room_id == room_id).first()
            is not None
        )

    def _slot_has_bookings(self, slot_id: int) -> bool:
        """Проверяет, есть ли бронирования для слота."""
        return (
            self.db.query(Booking.id).filter(Booking.slot_id == slot_id).first()
            is not None
        )

    def _create_slot_for_room(
        self, room: Room, slot_data: TimeSlotCreateRequest
    ) -> TimeSlot:
        """Создаёт объект TimeSlot и добавляет его в сессию"""
        new_slot = TimeSlot(
            room_id=room.id,
            start_time=slot_data.start_time,
            end_time=slot_data.end_time,
        )
        self.db.add(new_slot)
        return new_slot
