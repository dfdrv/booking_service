"""Сервис бронирований"""

import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.models.room import Room, TimeSlot
from app.models.user import User, UserRole
from app.schemas.booking import (
    BookingCreateRequest,
    RoomAvailabilityResponse,
    SlotAvailabilityResponse,
)
from app.schemas.room import TimeSlotResponse
from app.services.exceptions import BadRequestError, ConflictError, NotFoundError


class BookingService:
    """Управляет созданием, отменой бронирований и проверкой занятости слотов"""

    def __init__(self, db_session: Session) -> None:
        self.db = db_session

    def get_room_availability(
        self, room_id: int, target_date: datetime.date
    ) -> list[SlotAvailabilityResponse]:
        """Возвращает все слоты комнаты с признаком их доступности на указанную дату

        """
        room = self.db.get(Room, room_id)
        if room is None:
            raise NotFoundError(f"Переговорная комната с id={room_id} не найдена")

        booked_slot_ids = self._get_booked_slot_ids(target_date, room_id=room_id)
        return self._build_slot_availability(room, booked_slot_ids)

    def get_all_rooms_availability(
        self, target_date: datetime.date
    ) -> list[RoomAvailabilityResponse]:
        """Возвращает доступность слотов всех комнат на указанную дату."""
        booked_slot_ids = self._get_booked_slot_ids(target_date)

        return [
            RoomAvailabilityResponse(
                room_id=room.id,
                room_name=room.name,
                room_description=room.description,
                slots=self._build_slot_availability(room, booked_slot_ids),
            )
            for room in self.db.query(Room).all()
        ]

    def create_booking(
        self, booking_data: BookingCreateRequest, requester: User
    ) -> Booking:
        """Создаёт бронирование слота от имени указанного пользователя

        """
        room = self.db.get(Room, booking_data.room_id)
        if room is None:
            raise NotFoundError(
                f"Переговорная комната с id={booking_data.room_id} не найдена"
            )

        requested_slot = self.db.get(TimeSlot, booking_data.slot_id)
        if requested_slot is None:
            raise NotFoundError(f"Слот с id={booking_data.slot_id} не найден")
        if requested_slot.room_id != booking_data.room_id:
            raise BadRequestError(
                f"Слот с id={booking_data.slot_id} не принадлежит "
                f"комнате id={booking_data.room_id}"
            )

        existing_active_booking = (
            self.db.query(Booking)
            .filter(
                Booking.room_id == booking_data.room_id,
                Booking.slot_id == booking_data.slot_id,
                Booking.date == booking_data.date,
                Booking.status == BookingStatus.ACTIVE,
            )
            .first()
        )
        if existing_active_booking is not None:
            raise ConflictError("Этот слот уже забронирован на выбранную дату")

        new_booking = Booking(
            user_id=requester.id,
            room_id=booking_data.room_id,
            slot_id=booking_data.slot_id,
            date=booking_data.date,
            status=BookingStatus.ACTIVE,
        )
        self.db.add(new_booking)

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Этот слот уже забронирован на выбранную дату")

        self.db.refresh(new_booking)
        return new_booking

    def get_user_bookings(self, user: User) -> list[Booking]:
        """Возвращает все бронирования указанного пользователя"""
        return self.db.query(Booking).filter(Booking.user_id == user.id).all()

    def cancel_booking(self, booking_id: int, requester: User) -> Booking:
        """Отменяет бронирование по идентификатору

        Сотрудник может отменить только своё бронирование
        Администратор вправе отменить любое бронирование

        """
        booking = self.db.get(Booking, booking_id)

        if booking is None:
            raise NotFoundError(f"Бронирование с id={booking_id} не найдено")

        if requester.role != UserRole.ADMIN and booking.user_id != requester.id:
            raise PermissionError("Вы можете отменять только свои бронирования")

        if booking.status == BookingStatus.CANCELLED:
            raise ConflictError("Бронирование уже отменено")

        booking.status = BookingStatus.CANCELLED
        self.db.commit()
        self.db.refresh(booking)
        return booking

    def _get_booked_slot_ids(
        self,
        target_date: datetime.date,
        room_id: int | None = None,
    ) -> set[int]:
        """Возвращает id активных забронированных слотов на дату"""
        query = self.db.query(Booking.slot_id).filter(
            Booking.date == target_date,
            Booking.status == BookingStatus.ACTIVE,
        )
        if room_id is not None:
            query = query.filter(Booking.room_id == room_id)

        return {slot_id for (slot_id,) in query}

    def _build_slot_availability(
        self,
        room: Room,
        booked_slot_ids: set[int],
    ) -> list[SlotAvailabilityResponse]:
        """Собирает ответ доступности для слотов комнаты"""
        return [
            SlotAvailabilityResponse(
                slot=TimeSlotResponse.model_validate(slot),
                is_available=slot.id not in booked_slot_ids,
            )
            for slot in room.slots
        ]
