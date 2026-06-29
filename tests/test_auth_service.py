"""Юнит-тесты сервиса аутентификации"""

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.user import UserRole
from app.schemas.user import UserRegisterRequest
from app.services.auth_service import AuthService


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
def auth_service(db_session):
    """Возвращает экземпляр AuthService с тестовой сессией"""
    return AuthService(db_session)


class TestUserRegistration:
    """Проверяет корректность регистрации новых пользователей"""

    def test_register_employee_creates_user_with_correct_role(self, auth_service):
        """Зарегистрированный сотрудник получает роль EMPLOYEE по умолчанию"""
        registration_data = UserRegisterRequest(username="alice", password="pass123")
        created_user = auth_service.register(registration_data)

        assert created_user.id is not None
        assert created_user.username == "alice"
        assert created_user.role == UserRole.EMPLOYEE

    def test_register_request_rejects_role_escalation(self):
        """Публичная регистрация не принимает роль из тела запроса"""
        with pytest.raises(ValidationError):
            UserRegisterRequest(
                username="superadmin",
                password="adminpass",
                role=UserRole.ADMIN,
            )

    def test_register_with_duplicate_username_raises_value_error(self, auth_service):
        """Попытка зарегистрировать второго пользователя с уже занятым именем вызывает ошибку"""
        auth_service.register(UserRegisterRequest(username="bob", password="pass123"))

        with pytest.raises(ValueError, match="уже занято"):
            auth_service.register(UserRegisterRequest(username="bob", password="other123"))


class TestUserAuthentication:
    """Проверяет аутентификацию пользователей по логину и паролю"""

    def test_correct_credentials_return_user(self, auth_service):
        """Верные учётные данные возвращают объект пользователя"""
        auth_service.register(UserRegisterRequest(username="carol", password="mypassword"))
        authenticated_user = auth_service.authenticate("carol", "mypassword")

        assert authenticated_user is not None
        assert authenticated_user.username == "carol"

    def test_wrong_password_returns_none(self, auth_service):
        """Неверный пароль при аутентификации возвращает None"""
        auth_service.register(UserRegisterRequest(username="dave", password="rightpass"))

        result = auth_service.authenticate("dave", "wrongpass")
        assert result is None

    def test_nonexistent_user_returns_none(self, auth_service):
        """Попытка аутентифицировать несуществующего пользователя возвращает None"""
        result = auth_service.authenticate("nobody", "whatever")
        assert result is None


class TestFindByUsername:
    """Проверяет поиск пользователя по имени"""

    def test_existing_user_is_found(self, auth_service):
        """Зарегистрированный пользователь находится по своему имени"""
        auth_service.register(UserRegisterRequest(username="eve", password="pass123"))
        found_user = auth_service.find_by_username("eve")

        assert found_user is not None
        assert found_user.username == "eve"

    def test_missing_user_returns_none(self, auth_service):
        """Поиск пользователя с несуществующим именем возвращает None"""
        result = auth_service.find_by_username("ghost")
        assert result is None
