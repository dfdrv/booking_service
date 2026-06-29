"""схемы для регистрации, аутентификации и отображения пользователей"""

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.user import UserRole


class UserRegisterRequest(BaseModel):
    """Данные для регистрации нового пользователя"""

    model_config = ConfigDict(extra="forbid")

    username: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username_not_blank(cls, value: str) -> str:
        """Имя пользователя не может быть пустым или состоять только из пробелов"""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Имя пользователя не может быть пустым")
        return stripped

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value: str) -> str:
        """Пароль должен содержать не менее 6 символов."""
        if len(value) < 6:
            raise ValueError("Пароль должен содержать не менее 6 символов")
        return value


class UserResponse(BaseModel):
    """Публичные данные пользователя, возвращаемые в ответах API"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: UserRole


class TokenResponse(BaseModel):
    """JWT-токен доступа, возвращаемый после успешной аутентификации"""

    access_token: str
    token_type: str = "bearer"
