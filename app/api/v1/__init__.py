"""Маршрутизатор API """

from fastapi import APIRouter

from app.api.v1 import auth, bookings, rooms

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(rooms.router)
api_router.include_router(bookings.router)