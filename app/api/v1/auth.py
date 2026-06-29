"""Эндпоинты аутентификации"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.base import get_db
from app.schemas.user import TokenResponse, UserRegisterRequest, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового пользователя",
)
def register_user(
    registration_data: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    """Создаёт нового пользователя с указанной ролью"""
    auth_service = AuthService(db)
    try:
        created_user = auth_service.register(registration_data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return created_user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Получение JWT-токена",
)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Аутентифицирует пользователя по логину и паролю"""
    auth_service = AuthService(db)
    authenticated_user = auth_service.authenticate(form_data.username, form_data.password)
    if authenticated_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(subject=authenticated_user.id)
    return TokenResponse(access_token=access_token)