"""Подключение к базе данных"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

db_engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей приложения"""


def get_db():
    """Открывает сессию БД и закрывает её после запроса"""
    session: Session = SessionLocal()
    try:
        yield session
    finally:
        session.close()