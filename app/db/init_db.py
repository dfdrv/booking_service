"""Инициализация базы данных"""

import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import db_engine
from app.models import Booking, BookingStatus, Room, TimeSlot, User, UserRole  # noqa: F401


def init_db(session: Session) -> None:
    """Выполняет инициализацию БД

    В продакшн приложение не создаёт схему и не заводит демо-пользователей
    автоматически. 
    Для локальной разработки это поведение включается явно через
    переменные окружения.
    """
    from app.db.base import Base

    _validate_startup_settings()

    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=db_engine)

    should_commit = False

    if settings.SEED_DEMO_DATA:
        _seed_demo_users(session)
        _seed_rooms_with_slots(session)
        should_commit = True

    if settings.INITIAL_ADMIN_USERNAME or settings.INITIAL_ADMIN_PASSWORD:
        _ensure_initial_admin(session)
        should_commit = True

    if should_commit:
        session.commit()


def _validate_startup_settings() -> None:
    """Запрещает небезопасные стартовые"""
    unsafe_secret_keys = {
        "dev-secret-key-change-in-production",
        "change-me-in-production",
        "replace-with-a-long-random-secret",
    }
    if settings.is_production and (
        settings.SECRET_KEY in unsafe_secret_keys or len(settings.SECRET_KEY) < 32
    ):
        raise RuntimeError(
            "В продакшене задайте SECRET_KEY длиной минимум 32 символа"
        )
    if settings.is_production and settings.AUTO_CREATE_TABLES:
        raise RuntimeError(
            "AUTO_CREATE_TABLES нельзя включать в продакшн; используйте миграции"
        )
    if settings.is_production and settings.SEED_DEMO_DATA:
        raise RuntimeError("SEED_DEMO_DATA нельзя включать в production")
    if bool(settings.INITIAL_ADMIN_USERNAME) != bool(settings.INITIAL_ADMIN_PASSWORD):
        raise RuntimeError(
            "INITIAL_ADMIN_USERNAME и INITIAL_ADMIN_PASSWORD должны быть заданы вместе"
        )
    if (
        settings.is_production
        and settings.INITIAL_ADMIN_PASSWORD
        and len(settings.INITIAL_ADMIN_PASSWORD) < 12
    ):
        raise RuntimeError(
            "INITIAL_ADMIN_PASSWORD в production должен содержать минимум 12 символов"
        )


def _seed_demo_users(session: Session) -> None:
    """Создаёт демо-пользователей для локальной разработки"""
    _ensure_user(
        session=session,
        username="admin",
        plain_password="admin123",
        role=UserRole.ADMIN,
    )
    _ensure_user(
        session=session,
        username="employee",
        plain_password="emp123",
        role=UserRole.EMPLOYEE,
    )


def _ensure_initial_admin(session: Session) -> None:
    """Создаёт администратора из переменных окружения, если его ещё нет"""
    assert settings.INITIAL_ADMIN_USERNAME is not None
    assert settings.INITIAL_ADMIN_PASSWORD is not None

    existing_user = (
        session.query(User)
        .filter(User.username == settings.INITIAL_ADMIN_USERNAME)
        .first()
    )
    if existing_user is None:
        _ensure_user(
            session=session,
            username=settings.INITIAL_ADMIN_USERNAME,
            plain_password=settings.INITIAL_ADMIN_PASSWORD,
            role=UserRole.ADMIN,
        )
        return

    if existing_user.role != UserRole.ADMIN:
        raise RuntimeError(
            f"Пользователь '{settings.INITIAL_ADMIN_USERNAME}' уже существует "
            "и не является администратором"
        )


def _ensure_user(
    session: Session,
    username: str,
    plain_password: str,
    role: UserRole,
) -> None:
    """Создаёт пользователя, если пользователя с таким именем ещё нет"""
    if session.query(User).filter(User.username == username).first() is not None:
        return

    session.add(
        User(
            username=username,
            hashed_password=hash_password(plain_password),
            role=role,
        )
    )
    session.flush()


def _seed_rooms_with_slots(session: Session) -> None:
    """Создаёт демо-комнаты с предустановленными слотами"""
    _ensure_room_with_slots(
        session=session,
        name="Переговорная А",
        description="Комната на 6 человек",
        slots=[
            (datetime.time(9, 0), datetime.time(11, 0)),
            (datetime.time(11, 0), datetime.time(13, 0)),
            (datetime.time(13, 0), datetime.time(16, 0)),
        ],
    )
    _ensure_room_with_slots(
        session=session,
        name="Переговорная Б",
        description="Комната на 12 человек",
        slots=[
            (datetime.time(9, 0), datetime.time(12, 0)),
            (datetime.time(14, 0), datetime.time(18, 0)),
        ],
    )


def _ensure_room_with_slots(
    session: Session,
    name: str,
    description: str,
    slots: list[tuple[datetime.time, datetime.time]],
) -> None:
    """Создаёт комнату и недостающие слоты без перезаписи пользовательских данных"""
    room = session.query(Room).filter(Room.name == name).first()
    if room is None:
        room = Room(name=name, description=description)
        session.add(room)
        session.flush()

    existing_slots = {(slot.start_time, slot.end_time) for slot in room.slots}
    for start_time, end_time in slots:
        if (start_time, end_time) in existing_slots:
            continue
        session.add(
            TimeSlot(room_id=room.id, start_time=start_time, end_time=end_time)
        )
