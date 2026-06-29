"""Юнит-тесты сервиса бронирований"""

import datetime

import pytest
from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.bookings import (
    cancel_booking as cancel_booking_endpoint,
    create_booking as create_booking_endpoint,
)
from app.core.security import hash_password
from app.db.base import Base
from app.models.booking import BookingStatus
from app.models.room import Room, TimeSlot
from app.models.user import User, UserRole
from app.schemas.booking import BookingCreateRequest
from app.services.booking_service import BookingService

# Дата, гарантированно находящаяся в будущем 
BOOKING_DATE_FUTURE = datetime.date.today() + datetime.timedelta(days=30)


@pytest.fixture(scope="module")
def db_session():
    """Создаёт изолированную SQLite БД в памяти и наполняет тестовыми данными"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine)
    session = SessionFactory()

    employee_user = User(
        username="employee_test",
        hashed_password=hash_password("testpass"),
        role=UserRole.EMPLOYEE,
    )
    admin_user = User(
        username="admin_test",
        hashed_password=hash_password("testpass"),
        role=UserRole.ADMIN,
    )
    session.add_all([employee_user, admin_user])
    session.flush()

    meeting_room = Room(name="Тестовая переговорная", description="")
    session.add(meeting_room)
    session.flush()

    morning_slot = TimeSlot(
        room_id=meeting_room.id,
        start_time=datetime.time(9, 0),
        end_time=datetime.time(11, 0),
    )
    session.add(morning_slot)
    session.commit()

    session._employee = employee_user
    session._admin = admin_user
    session._room = meeting_room
    session._slot = morning_slot

    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def booking_service(db_session):
    """Возвращает экземпляр BookingService с тестовой сессией"""
    return BookingService(db_session)


@pytest.fixture
def employee_user(db_session):
    """Возвращает тестового пользователя с ролью EMPLOYEE"""
    return db_session._employee


@pytest.fixture
def admin_user(db_session):
    """Возвращает тестового пользователя с ролью ADMIN"""
    return db_session._admin


@pytest.fixture
def meeting_room(db_session):
    """Возвращает тестовую переговорную комнату"""
    return db_session._room


@pytest.fixture
def morning_slot(db_session):
    """Возвращает утренний временной слот тестовой комнаты"""
    return db_session._slot


class TestBookingCreation:
    """Проверяет создание бронирований"""

    def test_create_booking_returns_active_booking(
        self, booking_service, employee_user, meeting_room, morning_slot
    ):
        """Успешно созданное бронирование имеет статус ACTIVE"""
        booking_data = BookingCreateRequest(
            room_id=meeting_room.id,
            slot_id=morning_slot.id,
            date=BOOKING_DATE_FUTURE,
        )
        created_booking = booking_service.create_booking(booking_data, employee_user)

        assert created_booking.id is not None
        assert created_booking.status == BookingStatus.ACTIVE

    def test_create_booking_on_already_booked_slot_raises_value_error(
        self, booking_service, admin_user, meeting_room, morning_slot
    ):
        """Повторное бронирование того же слота на ту же дату вызывает ValueError"""
        booking_data = BookingCreateRequest(
            room_id=meeting_room.id,
            slot_id=morning_slot.id,
            date=BOOKING_DATE_FUTURE,
        )
        with pytest.raises(ValueError, match="уже забронирован"):
            booking_service.create_booking(booking_data, admin_user)

    def test_create_booking_for_nonexistent_room_raises_value_error(
        self, booking_service, employee_user
    ):
        """Бронирование несуществующей комнаты вызывает ValueError"""
        booking_data = BookingCreateRequest(
            room_id=99999,
            slot_id=1,
            date=BOOKING_DATE_FUTURE + datetime.timedelta(days=1),
        )
        with pytest.raises(ValueError, match="не найдена"):
            booking_service.create_booking(booking_data, employee_user)

    def test_create_booking_with_slot_from_other_room_raises_value_error(
        self, booking_service, employee_user, meeting_room, db_session
    ):
        """Бронирование слота, не принадлежащего указанной комнате, вызывает ValueError"""
        other_room = Room(name="Другая переговорная для бронирования", description="")
        db_session.add(other_room)
        db_session.flush()
        other_slot = TimeSlot(
            room_id=other_room.id,
            start_time=datetime.time(15, 0),
            end_time=datetime.time(17, 0),
        )
        db_session.add(other_slot)
        db_session.commit()

        booking_data = BookingCreateRequest(
            room_id=meeting_room.id,
            slot_id=other_slot.id,
            date=BOOKING_DATE_FUTURE + datetime.timedelta(days=2),
        )
        with pytest.raises(ValueError, match="не принадлежит"):
            booking_service.create_booking(booking_data, employee_user)

    def test_cancelled_booking_releases_slot_for_new_booking(
        self, booking_service, employee_user, admin_user, meeting_room, morning_slot
    ):
        """После отмены слот снова доступен и может быть забронирован заново"""
        booking_date = BOOKING_DATE_FUTURE + datetime.timedelta(days=60)
        first_booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=booking_date,
            ),
            employee_user,
        )

        booking_service.cancel_booking(first_booking.id, admin_user)
        availability = booking_service.get_room_availability(meeting_room.id, booking_date)
        target_slot = next(
            slot_info for slot_info in availability if slot_info.slot.id == morning_slot.id
        )

        assert target_slot.is_available is True

        second_booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=booking_date,
            ),
            admin_user,
        )

        assert second_booking.id != first_booking.id
        assert second_booking.status == BookingStatus.ACTIVE


class TestBookingRetrieval:
    """Проверяет получение бронирований пользователя"""

    def test_get_user_bookings_returns_only_own_bookings(
        self, booking_service, employee_user
    ):
        """Метод возвращает только бронирования запрашивающего пользователя."""
        user_bookings = booking_service.get_user_bookings(employee_user)
        assert all(booking.user_id == employee_user.id for booking in user_bookings)


class TestBookingCancellation:
    """Проверяет отмену бронирований с учётом ролей пользователей"""

    def test_employee_cannot_cancel_another_users_booking(
        self, booking_service, admin_user, employee_user, meeting_room, morning_slot
    ):
        """Сотрудник не может отменить бронирование, принадлежащее другому пользователю"""
        admin_booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=BOOKING_DATE_FUTURE + datetime.timedelta(days=10),
            ),
            admin_user,
        )
        with pytest.raises(PermissionError):
            booking_service.cancel_booking(admin_booking.id, employee_user)

    def test_admin_can_cancel_any_users_booking(
        self, booking_service, employee_user, admin_user, meeting_room, morning_slot
    ):
        """Администратор может отменить бронирование любого пользователя"""
        employee_booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=BOOKING_DATE_FUTURE + datetime.timedelta(days=20),
            ),
            employee_user,
        )
        cancelled_booking = booking_service.cancel_booking(employee_booking.id, admin_user)

        assert cancelled_booking.status == BookingStatus.CANCELLED

    def test_cancel_already_cancelled_booking_raises_value_error(
        self, booking_service, employee_user, admin_user, meeting_room, morning_slot
    ):
        """Попытка повторно отменить уже отменённое бронирование вызывает ValueError"""
        booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=BOOKING_DATE_FUTURE + datetime.timedelta(days=5),
            ),
            employee_user,
        )
        booking_service.cancel_booking(booking.id, admin_user)

        with pytest.raises(ValueError, match="уже отменено"):
            booking_service.cancel_booking(booking.id, admin_user)

    def test_cancel_nonexistent_booking_raises_value_error(
        self, booking_service, admin_user
    ):
        """Попытка отменить несуществующее бронирование вызывает ValueError"""
        with pytest.raises(ValueError, match="не найдено"):
            booking_service.cancel_booking(99999, admin_user)


class TestSlotAvailability:
    """Проверяет проверку доступности слотов переговорной комнаты"""

    def test_all_slots_available_on_date_without_bookings(
        self, booking_service, meeting_room
    ):
        """Все слоты отображаются как доступные на дату без бронирований"""
        far_future_date = BOOKING_DATE_FUTURE + datetime.timedelta(days=50)
        availability = booking_service.get_room_availability(meeting_room.id, far_future_date)

        assert len(availability) > 0
        assert all(slot_info.is_available for slot_info in availability)

    def test_availability_for_nonexistent_room_raises_value_error(self, booking_service):
        """Проверка доступности для несуществующей комнаты вызывает ValueError"""
        with pytest.raises(ValueError, match="не найдена"):
            booking_service.get_room_availability(99999, datetime.date.today())


class TestBookingDateValidation:
    """Проверяет валидацию даты бронирования"""

    def test_past_booking_date_raises_validation_error(self):
        """Дата бронирования в прошлом не проходит валидацию"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError, match="прошлом"):
            BookingCreateRequest(
                room_id=1,
                slot_id=1,
                date=datetime.date.today() - datetime.timedelta(days=1),
            )


class TestBookingApiErrorMapping:
    """Проверяет, что API возвращает точные HTTP-коды для разных ошибок."""

    def test_create_booking_for_missing_room_returns_404(
        self, db_session, employee_user
    ):
        booking_data = BookingCreateRequest(
            room_id=99999,
            slot_id=1,
            date=BOOKING_DATE_FUTURE + datetime.timedelta(days=70),
        )

        with pytest.raises(HTTPException) as exc_info:
            create_booking_endpoint(booking_data, db_session, employee_user)

        assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND

    def test_create_booking_with_slot_from_other_room_returns_400(
        self, db_session, employee_user, meeting_room
    ):
        other_room = Room(name="API другая переговорная", description="")
        db_session.add(other_room)
        db_session.flush()
        other_slot = TimeSlot(
            room_id=other_room.id,
            start_time=datetime.time(18, 0),
            end_time=datetime.time(19, 0),
        )
        db_session.add(other_slot)
        db_session.commit()

        booking_data = BookingCreateRequest(
            room_id=meeting_room.id,
            slot_id=other_slot.id,
            date=BOOKING_DATE_FUTURE + datetime.timedelta(days=71),
        )

        with pytest.raises(HTTPException) as exc_info:
            create_booking_endpoint(booking_data, db_session, employee_user)

        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_booking_for_busy_slot_returns_409(
        self, db_session, booking_service, employee_user, admin_user, meeting_room, morning_slot
    ):
        booking_date = BOOKING_DATE_FUTURE + datetime.timedelta(days=72)
        booking_data = BookingCreateRequest(
            room_id=meeting_room.id,
            slot_id=morning_slot.id,
            date=booking_date,
        )
        booking_service.create_booking(booking_data, employee_user)

        with pytest.raises(HTTPException) as exc_info:
            create_booking_endpoint(booking_data, db_session, admin_user)

        assert exc_info.value.status_code == status.HTTP_409_CONFLICT

    def test_cancel_already_cancelled_booking_returns_409(
        self, db_session, booking_service, employee_user, admin_user, meeting_room, morning_slot
    ):
        booking = booking_service.create_booking(
            BookingCreateRequest(
                room_id=meeting_room.id,
                slot_id=morning_slot.id,
                date=BOOKING_DATE_FUTURE + datetime.timedelta(days=73),
            ),
            employee_user,
        )
        booking_service.cancel_booking(booking.id, admin_user)

        with pytest.raises(HTTPException) as exc_info:
            cancel_booking_endpoint(booking.id, db_session, admin_user)

        assert exc_info.value.status_code == status.HTTP_409_CONFLICT
