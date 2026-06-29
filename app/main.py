"""Точка входа приложения: настройка и запуск сервиса бронирования"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import api_router
from app.db.base import SessionLocal
from app.db.init_db import init_db


@asynccontextmanager
async def application_lifespan(app: FastAPI):
    """Управляет жизненным циклом приложения

    При старте создаёт таблицы и наполняет БД начальными данными
    """
    with SessionLocal() as startup_session:
        init_db(startup_session)
    yield


app = FastAPI(
    title="Booking Service",
    description="API сервиса бронирования переговорных комнат в коворкинге",
    version="0.1.0",
    lifespan=application_lifespan,
)

app.include_router(api_router)


@app.get("/health", tags=["health"], summary="Проверка работоспособности сервиса")
def health_check():
    """Возвращает статус сервиса"""
    return {"status": "ok"}