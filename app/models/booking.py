"""ORM-модель бронирования и перечисление его статусов"""

import datetime
import enum

from sqlalchemy import Date, Enum, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class BookingStatus(str, enum.Enum):
    """Статус бронирования переговорной комнаты"""

    ACTIVE = "active"
    CANCELLED = "cancelled"


class Booking(Base):
    """Запись о бронировании конкретного слота в комнате на определённую дату

    Частичный уникальный индекс гарантирует, что один слот нельзя забронировать
    дважды в один день, пока бронирование активно.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        Index(
            "uq_active_room_slot_date",
            "room_id",
            "slot_id",
            "date",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), nullable=False)
    slot_id: Mapped[int] = mapped_column(ForeignKey("time_slots.id"), nullable=False)
    date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, name="bookingstatus"),
        default=BookingStatus.ACTIVE,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="bookings")  # noqa: F821
    room: Mapped["Room"] = relationship(back_populates="bookings")  # noqa: F821
    slot: Mapped["TimeSlot"] = relationship(back_populates="bookings")  # noqa: F821
