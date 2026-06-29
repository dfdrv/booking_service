"""Эндпоинты управления переговорными комнатами и временными слотами"""

import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin
from app.db.base import get_db
from app.models.user import User
from app.schemas.booking import RoomAvailabilityResponse
from app.schemas.room import (
    RoomCreateRequest,
    RoomResponse,
    RoomUpdateRequest,
    TimeSlotCreateRequest,
    TimeSlotResponse,
)
from app.services.booking_service import BookingService
from app.services.room_service import RoomService
from app.services.exceptions import ConflictError, NotFoundError

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get(
    "",
    response_model=list[RoomResponse],
    summary="Список всех переговорных комнат",
)
def list_rooms(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Возвращает все комнаты со списками их временных слотов"""
    return RoomService(db).get_all_rooms()


@router.post(
    "",
    response_model=RoomResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать переговорную комнату (только администратор)",
)
def create_room(
    room_data: RoomCreateRequest,
    db: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
):
    """Создаёт новую переговорную комнату. Требует роли администратора"""
    try:
        return RoomService(db).create_room(room_data)
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get(
    "/availability",
    response_model=list[RoomAvailabilityResponse],
    summary="Проверить доступность всех комнат на дату",
)
def check_all_rooms_availability(
    date: datetime.date = Query(..., description="Дата в формате YYYY-MM-DD"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Возвращает доступность всех временных слотов всех переговорных комнат"""
    return BookingService(db).get_all_rooms_availability(date)


@router.get(
    "/{room_id}",
    response_model=RoomResponse,
    summary="Получить переговорную комнату по идентификатору",
)
def get_room(
    room_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Возвращает данные конкретной переговорной комнаты вместе с её слотами"""
    try:
        return RoomService(db).get_room_by_id(room_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.patch(
    "/{room_id}",
    response_model=RoomResponse,
    summary="Обновить переговорную комнату (только администратор)",
)
def update_room(
    room_id: int,
    update_data: RoomUpdateRequest,
    db: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
):
    """Изменяет название или описание переговорной комнаты. Требует роли администратора"""
    try:
        return RoomService(db).update_room(room_id, update_data)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.delete(
    "/{room_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить переговорную комнату (только администратор)",
)
def delete_room(
    room_id: int,
    db: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
):
    """Удаляет переговорную комнату вместе со всеми её слотами. Требует роли администратора"""
    try:
        RoomService(db).delete_room(room_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))



@router.post(
    "/{room_id}/slots",
    response_model=TimeSlotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить временной слот к комнате (только администратор)",
)
def add_time_slot(
    room_id: int,
    slot_data: TimeSlotCreateRequest,
    db: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
):
    """Добавляет новый временной слот к переговорной комнате. Требует роли администратора"""
    try:
        return RoomService(db).add_slot_to_room(room_id, slot_data)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.delete(
    "/{room_id}/slots/{slot_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить временной слот (только администратор)",
)
def delete_time_slot(
    room_id: int,
    slot_id: int,
    db: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
):
    """Удаляет временной слот из переговорной комнаты. Требует роли администратора"""
    try:
        RoomService(db).delete_slot_from_room(room_id, slot_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
