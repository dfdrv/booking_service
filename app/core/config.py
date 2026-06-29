"""Настройки приложения, загружаемые из переменных окружения или файла"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Конфигурация приложения.

    """

    DATABASE_URL: str = "postgresql://postgres:postgres@db:5432/booking_db"
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ENVIRONMENT: str = "production"
    AUTO_CREATE_TABLES: bool = False
    SEED_DEMO_DATA: bool = False
    INITIAL_ADMIN_USERNAME: str | None = None
    INITIAL_ADMIN_PASSWORD: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def is_production(self) -> bool:
        """Возвращает True, если приложение запущено в продакшн окружении."""
        return self.ENVIRONMENT.lower() == "production"


settings = AppSettings()
