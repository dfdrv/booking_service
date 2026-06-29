"""ORM-модель пользователя и перечисление его ролей"""

import enum

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserRole(str, enum.Enum):
    """Роли пользователей в системе бронирования"""

    EMPLOYEE = "employee"
    ADMIN = "admin"


class User(Base):
    """Пользователь системы"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="userrole"),
        default=UserRole.EMPLOYEE,
        nullable=False,
    )

    bookings: Mapped[list["Booking"]] = relationship(back_populates="user")  # noqa: F821