"""Тесты безопасной инициализации БД"""

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db import init_db as init_db_module
from app.db.base import Base
from app.db.init_db import init_db
from app.models.room import Room, TimeSlot
from app.models.user import User


@pytest.fixture
def isolated_startup_db(monkeypatch):
    """Подменяет engine и настройки init_db изолированнойБД."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    SessionFactory = sessionmaker(bind=engine)
    session = SessionFactory()

    monkeypatch.setattr(init_db_module, "db_engine", engine)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "SECRET_KEY", "dev-secret-key-change-in-production")
    monkeypatch.setattr(settings, "AUTO_CREATE_TABLES", False)
    monkeypatch.setattr(settings, "SEED_DEMO_DATA", False)
    monkeypatch.setattr(settings, "INITIAL_ADMIN_USERNAME", None)
    monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", None)

    yield engine, session

    session.close()
    Base.metadata.drop_all(engine)


def test_init_db_does_not_create_tables_without_explicit_flag(isolated_startup_db):
    """Без AUTO_CREATE_TABLES startup не создаёт схему сам"""
    engine, session = isolated_startup_db

    init_db(session)

    assert inspect(engine).get_table_names() == []


def test_init_db_creates_schema_without_demo_data_when_enabled(isolated_startup_db, monkeypatch):
    """AUTO_CREATE_TABLES создаёт схему, но не заводит демо-аккаунты"""
    engine, session = isolated_startup_db
    monkeypatch.setattr(settings, "AUTO_CREATE_TABLES", True)

    init_db(session)

    assert "users" in inspect(engine).get_table_names()
    assert session.query(User).count() == 0


def test_init_db_seeds_demo_data_only_when_enabled(isolated_startup_db, monkeypatch):
    """Демо-данные только по явному флагу и без дублей при повторном запуске"""
    _, session = isolated_startup_db
    monkeypatch.setattr(settings, "AUTO_CREATE_TABLES", True)
    monkeypatch.setattr(settings, "SEED_DEMO_DATA", True)

    init_db(session)
    init_db(session)

    assert session.query(User).count() == 2
    assert session.query(Room).count() == 2
    assert session.query(TimeSlot).count() == 5


def test_init_db_rejects_demo_seed_in_production(isolated_startup_db, monkeypatch):
    """Продакшн-окружение не может стартовать с демо-данными"""
    _, session = isolated_startup_db
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 32)
    monkeypatch.setattr(settings, "SEED_DEMO_DATA", True)

    with pytest.raises(RuntimeError, match="SEED_DEMO_DATA"):
        init_db(session)


def test_init_db_rejects_short_secret_in_production(isolated_startup_db, monkeypatch):
    """Продакшн-окружение требует сильный SECRET_KEY"""
    _, session = isolated_startup_db
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SECRET_KEY", "short-secret")

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        init_db(session)
