"""Модель бронирования — главная сущность кейса.

Бронирование связывает пользователя (users.id) и столик (tables.id)
и хранит интервал времени: от start_time до end_time.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional


class Booking:
    """Бронь столика пользователем на интервал времени."""

    __table_name__ = "bookings"
    __primary_key__ = "id"
    # внешние ключи: колонка -> (таблица, колонка)
    __foreign_keys__ = {
        "user_id": ("users", "id"),
        "table_id": ("tables", "id"),
    }
    __defaults__ = {"status": "'confirmed'", "created_at": "NOW()"}
    __checks__ = {"guests": "guests > 0", "interval": "end_time > start_time"}

    id: Optional[int] = None
    user_id: int
    table_id: int
    start_time: datetime
    end_time: datetime
    guests: int = 1
    status: str = "confirmed"
    created_at: datetime

    def __init__(
        self,
        user_id: int,
        table_id: int,
        start_time: datetime,
        end_time: datetime,
        guests: int = 1,
        status: str = "confirmed",
        id: Optional[int] = None,
        created_at: Optional[datetime] = None,
    ) -> None:
        self.id = id
        self.user_id = user_id
        self.table_id = table_id
        self.start_time = start_time
        self.end_time = end_time
        self.guests = guests
        self.status = status
        self.created_at = created_at

    def __repr__(self) -> str:
        return (
            f"Booking(id={self.id}, user_id={self.user_id}, table_id={self.table_id}, "
            f"{self.start_time} — {self.end_time})"
        )
