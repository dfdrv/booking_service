"""Интеграционные тесты HTTP API"""

import datetime
from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1 import api_router
from app.core.security import hash_password
from app.db.base import Base, get_db
from app.models.room import Room, TimeSlot
from app.models.user import User, UserRole


@pytest.fixture
def api_client() -> Generator[TestClient, None, None]:
    """Создаёт тестовое приложение с реальными роутами и изолированной БД"""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(engine)

    with SessionFactory() as seed_session:
        _seed_integration_data(seed_session)

    test_app = FastAPI()
    test_app.include_router(api_router)

    def override_get_db() -> Generator[Session, None, None]:
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as client:
        yield client

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def test_employee_can_view_all_rooms_availability(api_client: TestClient):
    """Сотрудник видит доступность всех комнат на конкретную дату"""
    token = _login(api_client, "employee", "emp123")
    target_date = _future_date(1)

    response = api_client.get(
        "/api/v1/rooms/availability",
        params={"date": target_date},
        headers=_auth_header(token),
    )

    assert response.status_code == 200
    rooms = response.json()
    assert {room["room_name"] for room in rooms} == {
        "Интеграционная А",
        "Интеграционная Б",
    }
    assert all("slots" in room for room in rooms)
    assert all(slot["is_available"] for room in rooms for slot in room["slots"])


def test_booking_lifecycle_through_api(api_client: TestClient):
    """Пользователь может создать, увидеть, отменить и заново занять слот"""
    token = _login(api_client, "employee", "emp123")
    target_date = _future_date(2)
    room_id, slot_id = _first_available_slot(api_client, token, target_date)

    create_response = api_client.post(
        "/api/v1/bookings",
        json={"room_id": room_id, "slot_id": slot_id, "date": target_date},
        headers=_auth_header(token),
    )
    assert create_response.status_code == 201
    booking_id = create_response.json()["id"]

    duplicate_response = api_client.post(
        "/api/v1/bookings",
        json={"room_id": room_id, "slot_id": slot_id, "date": target_date},
        headers=_auth_header(token),
    )
    assert duplicate_response.status_code == 409

    my_bookings_response = api_client.get(
        "/api/v1/bookings/my",
        headers=_auth_header(token),
    )
    assert my_bookings_response.status_code == 200
    assert any(booking["id"] == booking_id for booking in my_bookings_response.json())

    cancel_response = api_client.delete(
        f"/api/v1/bookings/{booking_id}",
        headers=_auth_header(token),
    )
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"

    recreate_response = api_client.post(
        "/api/v1/bookings",
        json={"room_id": room_id, "slot_id": slot_id, "date": target_date},
        headers=_auth_header(token),
    )
    assert recreate_response.status_code == 201


def test_employee_cannot_cancel_other_users_booking_but_admin_can(
    api_client: TestClient,
):
    """Сотрудник не отменяет чужую бронь, администратор отменяет любую"""
    employee_token = _login(api_client, "employee", "emp123")
    admin_token = _login(api_client, "admin", "admin123")
    target_date = _future_date(3)
    room_id, slot_id = _first_available_slot(api_client, admin_token, target_date)

    create_response = api_client.post(
        "/api/v1/bookings",
        json={"room_id": room_id, "slot_id": slot_id, "date": target_date},
        headers=_auth_header(admin_token),
    )
    assert create_response.status_code == 201
    booking_id = create_response.json()["id"]

    forbidden_response = api_client.delete(
        f"/api/v1/bookings/{booking_id}",
        headers=_auth_header(employee_token),
    )
    assert forbidden_response.status_code == 403

    admin_cancel_response = api_client.delete(
        f"/api/v1/bookings/{booking_id}",
        headers=_auth_header(admin_token),
    )
    assert admin_cancel_response.status_code == 200
    assert admin_cancel_response.json()["status"] == "cancelled"


def test_only_admin_can_manage_rooms(api_client: TestClient):
    """Административные эндпоинты комнат закрыты от обычного сотрудника"""
    employee_token = _login(api_client, "employee", "emp123")
    admin_token = _login(api_client, "admin", "admin123")
    room_payload = {
        "name": "Интеграционная В",
        "description": "Комната для API-теста",
        "slots": [{"start_time": "10:00:00", "end_time": "12:00:00"}],
    }

    employee_response = api_client.post(
        "/api/v1/rooms",
        json=room_payload,
        headers=_auth_header(employee_token),
    )
    assert employee_response.status_code == 403

    admin_response = api_client.post(
        "/api/v1/rooms",
        json=room_payload,
        headers=_auth_header(admin_token),
    )
    assert admin_response.status_code == 201
    assert admin_response.json()["name"] == "Интеграционная В"


def test_public_registration_does_not_accept_admin_role(api_client: TestClient):
    """Публичная регистрация не позволяет повысить себе роль"""
    response = api_client.post(
        "/api/v1/auth/register",
        json={"username": "new_admin", "password": "secret123", "role": "admin"},
    )

    assert response.status_code == 422


def _seed_integration_data(session: Session) -> None:
    """Наполняет тестовую БД пользователями, комнатами и слотами"""
    admin = User(
        username="admin",
        hashed_password=hash_password("admin123"),
        role=UserRole.ADMIN,
    )
    employee = User(
        username="employee",
        hashed_password=hash_password("emp123"),
        role=UserRole.EMPLOYEE,
    )
    session.add_all([admin, employee])
    session.flush()

    room_a = Room(name="Интеграционная А", description="Комната на 6 человек")
    room_b = Room(name="Интеграционная Б", description="Комната на 12 человек")
    session.add_all([room_a, room_b])
    session.flush()

    session.add_all(
        [
            TimeSlot(
                room_id=room_a.id,
                start_time=datetime.time(9, 0),
                end_time=datetime.time(11, 0),
            ),
            TimeSlot(
                room_id=room_a.id,
                start_time=datetime.time(13, 0),
                end_time=datetime.time(15, 0),
            ),
            TimeSlot(
                room_id=room_b.id,
                start_time=datetime.time(10, 0),
                end_time=datetime.time(12, 0),
            ),
        ]
    )
    session.commit()


def _login(client: TestClient, username: str, password: str) -> str:
    """Возвращает JWT-токен для пользователя"""
    response = client.post(
        "/api/v1/auth/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _auth_header(token: str) -> dict[str, str]:
    """Возвращает HTTP-заголовок авторизации"""
    return {"Authorization": f"Bearer {token}"}


def _future_date(days_delta: int) -> str:
    """Возвращает будущую дату в ISO-формате"""
    return (datetime.date.today() + datetime.timedelta(days=days_delta)).isoformat()


def _first_available_slot(
    client: TestClient,
    token: str,
    target_date: str,
) -> tuple[int, int]:
    """Возвращает первую доступную пару room_id/slot_id"""
    response = client.get(
        "/api/v1/rooms/availability",
        params={"date": target_date},
        headers=_auth_header(token),
    )
    assert response.status_code == 200

    for room in response.json():
        for slot_info in room["slots"]:
            if slot_info["is_available"]:
                return room["room_id"], slot_info["slot"]["id"]

    raise AssertionError("В тестовых данных должен быть хотя бы один свободный слот")
