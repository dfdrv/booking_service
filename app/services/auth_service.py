"""Сервис аутентификации"""

from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User, UserRole
from app.schemas.user import UserRegisterRequest


class AuthService:
    """Управляет регистрацией и аутентификацией пользователей"""

    def __init__(self, db_session: Session) -> None:
        self.db = db_session

    def find_by_username(self, username: str) -> User | None:
        """Возвращает пользователя по имени или None, если он не найден"""
        return self.db.query(User).filter(User.username == username).first()

    def register(self, registration_data: UserRegisterRequest) -> User:
        """Регистрирует нового пользователя

        """
        if self.find_by_username(registration_data.username):
            raise ValueError(
                f"Имя пользователя '{registration_data.username}' уже занято"
            )

        new_user = User(
            username=registration_data.username,
            hashed_password=hash_password(registration_data.password),
            role=UserRole.EMPLOYEE,
        )
        self.db.add(new_user)
        self.db.commit()
        self.db.refresh(new_user)
        return new_user

    def authenticate(self, username: str, plain_password: str) -> User | None:
        """Проверяет имя и пароль пользователя

        """
        user = self.find_by_username(username)
        if user is None or not verify_password(plain_password, user.hashed_password):
            return None
        return user
