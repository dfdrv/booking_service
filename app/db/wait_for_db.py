"""Ожидание готовности базы данных перед стартом контейнера"""

import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.base import db_engine


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 1.0) -> None:
    """Дожидается, пока БД начнёт принимать подключения"""
    last_error: OperationalError | None = None

    for _attempt in range(max_attempts):
        try:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return
        except OperationalError as exc:
            last_error = exc
            time.sleep(delay_seconds)

    raise RuntimeError("База данных не стала доступна за отведённое время") from last_error


if __name__ == "__main__":
    wait_for_database()
