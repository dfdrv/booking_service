"""Юнит-тесты сервиса переговорных комнат"""

import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.booking import Booking, BookingStatus
from app.models.user import User, UserRole
from app.schemas.room import RoomCreateRequest, RoomUpdateRequest, TimeSlotCreateRequest
from app.services.room_service import RoomService


@pytest.fixture(scope="module")
def db_session():
    """Создаёт изолированную SQLite БД в памяти для всего модуля тестов"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine)
    session = SessionFactory()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def room_service(db_session):
    """Возвращает экземпляр RoomService с тестовой сессией"""
    return RoomService(db_session)


@pytest.fixture
def existing_room(room_service):
    """Создаёт комнату с одним слотом и удаляет её после теста"""
    room_data = RoomCreateRequest(
        name="Test Room",
        description="Тестовая переговорная",
        slots=[
            TimeSlotCreateRequest(
                start_time=datetime.time(9, 0),
                end_time=datetime.time(11, 0),
            )
        ],
    )
    room = room_service.create_room(room_data)
    yield room
    try:
        room_service.delete_room(room.id)
    except Exception:
        pass


class TestRoomCreation:
    """Проверяет создание переговорных комнат"""

    def test_create_room_with_slot_returns_room_with_one_slot(self, room_service):
        """Созданная комната содержит ровно один переданный слот"""
        room_data = RoomCreateRequest(
            name="Room A",
            slots=[
                TimeSlotCreateRequest(
                    start_time=datetime.time(9, 0),
                    end_time=datetime.time(11, 0),
                )
            ],
        )
        created_room = room_service.create_room(room_data)

        assert created_room.id is not None
        assert created_room.name == "Room A"
        assert len(created_room.slots) == 1

    def test_create_room_with_duplicate_name_raises_value_error(self, room_service):
        """Создание комнаты с уже существующим именем вызывает ValueError"""
        room_service.create_room(RoomCreateRequest(name="Unique Room"))

        with pytest.raises(ValueError, match="уже существует"):
            room_service.create_room(RoomCreateRequest(name="Unique Room"))


class TestRoomRetrieval:
    """Проверяет получение переговорных комнат."""

    def test_get_existing_room_by_id_returns_correct_room(self, room_service, existing_room):
        """Поиск по существующему идентификатору возвращает нужную комнату"""
        fetched_room = room_service.get_room_by_id(existing_room.id)
        assert fetched_room.id == existing_room.id

    def test_get_room_by_nonexistent_id_raises_value_error(self, room_service):
        """Поиск по несуществующему идентификатору вызывает ValueError"""
        with pytest.raises(ValueError, match="не найдена"):
            room_service.get_room_by_id(99999)

    def test_get_all_rooms_returns_list(self, room_service):
        """Метод получения всех комнат возвращает список"""
        rooms = room_service.get_all_rooms()
        assert isinstance(rooms, list)


class TestRoomUpdate:
    """Проверяет обновление данных переговорных комнат"""

    def test_update_room_name_persists_new_value(self, room_service):
        """Новое название комнаты сохраняется после обновления"""
        room = room_service.create_room(RoomCreateRequest(name="Old Name"))
        updated_room = room_service.update_room(room.id, RoomUpdateRequest(name="New Name"))

        assert updated_room.name == "New Name"

    def test_update_room_to_duplicate_name_raises_value_error(self, room_service):
        """Нельзя переименовать комнату в уже занятое название"""
        first_room = room_service.create_room(RoomCreateRequest(name="Duplicate Source"))
        second_room = room_service.create_room(RoomCreateRequest(name="Duplicate Target"))

        with pytest.raises(ValueError, match="уже существует"):
            room_service.update_room(
                second_room.id,
                RoomUpdateRequest(name=first_room.name),
            )


class TestTimeSlotManagement:
    """Проверяет добавление и удаление временных слотов комнаты"""

    def test_add_slot_to_room_returns_slot_with_correct_room_id(
        self, room_service, existing_room
    ):
        """Добавленный слот принадлежит указанной комнате"""
        new_slot = room_service.add_slot_to_room(
            existing_room.id,
            TimeSlotCreateRequest(
                start_time=datetime.time(13, 0),
                end_time=datetime.time(15, 0),
            ),
        )

        assert new_slot.id is not None
        assert new_slot.room_id == existing_room.id

    def test_delete_slot_removes_it_from_room(self, room_service, existing_room):
        """Удалённый слот больше не существует и при повторном удалении вызывает ошибку"""
        slot_to_delete = room_service.add_slot_to_room(
            existing_room.id,
            TimeSlotCreateRequest(
                start_time=datetime.time(16, 0),
                end_time=datetime.time(18, 0),
            ),
        )
        room_service.delete_slot_from_room(existing_room.id, slot_to_delete.id)

        with pytest.raises(ValueError):
            room_service.delete_slot_from_room(existing_room.id, slot_to_delete.id)

    def test_delete_slot_from_wrong_room_raises_value_error(self, room_service):
        """Попытка удалить слот, принадлежащий другой комнате, вызывает ValueError"""
        room_one = room_service.create_room(RoomCreateRequest(name="Room One"))
        room_two = room_service.create_room(RoomCreateRequest(name="Room Two"))
        slot_in_room_one = room_service.add_slot_to_room(
            room_one.id,
            TimeSlotCreateRequest(
                start_time=datetime.time(8, 0),
                end_time=datetime.time(10, 0),
            ),
        )

        with pytest.raises(ValueError):
            room_service.delete_slot_from_room(room_two.id, slot_in_room_one.id)

    def test_delete_room_with_booking_raises_value_error(self, room_service, db_session):
        """Комнату с историей бронирований нельзя удалить"""
        room = room_service.create_room(
            RoomCreateRequest(
                name="Room With Booking",
                slots=[
                    TimeSlotCreateRequest(
                        start_time=datetime.time(9, 0),
                        end_time=datetime.time(10, 0),
                    )
                ],
            )
        )
        _create_booking_for_slot(db_session, room.id, room.slots[0].id)

        with pytest.raises(ValueError, match="Нельзя удалить комнату"):
            room_service.delete_room(room.id)

        assert room_service.get_room_by_id(room.id).id == room.id

    def test_delete_slot_with_booking_raises_value_error(self, room_service, db_session):
        """Слот с историей бронирований нельзя удалить"""
        room = room_service.create_room(
            RoomCreateRequest(
                name="Room With Booked Slot",
                slots=[
                    TimeSlotCreateRequest(
                        start_time=datetime.time(11, 0),
                        end_time=datetime.time(12, 0),
                    )
                ],
            )
        )
        slot_id = room.slots[0].id
        _create_booking_for_slot(db_session, room.id, slot_id)

        with pytest.raises(ValueError, match="Нельзя удалить слот"):
            room_service.delete_slot_from_room(room.id, slot_id)

        assert db_session.get(type(room.slots[0]), slot_id) is not None


class TestTimeSlotValidation:
    """Проверяет валидацию временных слотов"""

    def test_end_time_before_start_time_raises_validation_error(self):
        """Время окончания раньше начала не проходит валидацию"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            TimeSlotCreateRequest(
                start_time=datetime.time(12, 0),
                end_time=datetime.time(10, 0),
            )

    def test_equal_start_and_end_time_raises_validation_error(self):
        """Одинаковое время начала и окончания не проходит валидацию"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            TimeSlotCreateRequest(
                start_time=datetime.time(10, 0),
                end_time=datetime.time(10, 0),
            )


def _create_booking_for_slot(db_session, room_id: int, slot_id: int) -> Booking:
    """Создаёт пользователя и бронь для конфликтных тестов удаления"""
    suffix = f"{room_id}_{slot_id}"
    user = User(
        username=f"booking_user_{suffix}",
        hashed_password="test-hash",
        role=UserRole.EMPLOYEE,
    )
    db_session.add(user)
    db_session.flush()

    booking = Booking(
        user_id=user.id,
        room_id=room_id,
        slot_id=slot_id,
        date=datetime.date.today() + datetime.timedelta(days=120 + slot_id),
        status=BookingStatus.ACTIVE,
    )
    db_session.add(booking)
    db_session.commit()
    return booking
