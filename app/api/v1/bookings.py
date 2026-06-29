"""Эндпоинты бронирований: проверка доступности, создание и отмена броней"""

import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.booking import (
    BookingCreateRequest,
    BookingResponse,
    SlotAvailabilityResponse,
)
from app.services.booking_service import BookingService
from app.services.exceptions import BadRequestError, ConflictError, NotFoundError

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.get(
    "/availability",
    response_model=list[SlotAvailabilityResponse],
    summary="Проверить доступность слотов комнаты на дату",
)
def check_room_availability(
    room_id: int = Query(..., description="Идентификатор переговорной комнаты"),
    date: datetime.date = Query(..., description="Дата в формате YYYY-MM-DD"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Возвращает список слотов комнаты с признаком их доступности на указанную дату"""
    try:
        return BookingService(db).get_room_availability(room_id, date)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать бронирование",
)
def create_booking(
    booking_data: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Создаёт бронирование выбранного слота от имени текущего пользователя"""
    try:
        return BookingService(db).create_booking(booking_data, current_user)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get(
    "/my",
    response_model=list[BookingResponse],
    summary="Мои бронирования",
)
def get_my_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Возвращает все бронирования текущего пользователя"""
    return BookingService(db).get_user_bookings(current_user)


@router.delete(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="Отменить бронирование",
)
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Отменяет бронирование"""
    try:
        return BookingService(db).cancel_booking(booking_id, current_user)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
