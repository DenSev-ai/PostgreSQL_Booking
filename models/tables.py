"""Модель столика ресторана.

Класс описывает один конкретный столик: номер, вместимость,
расположение (зал, терраса, веранда) и статус.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional


class Table:
    """Столик, который можно забронировать."""

    __table_name__ = "tables"
    __primary_key__ = "id"
    __unique__ = {"number"}
    __defaults__ = {"created_at": "NOW()"}
    __checks__ = {"capacity": "capacity > 0"}

    id: Optional[int] = None
    number: int
    capacity: int
    location: str = "зал"
    status: str = "available"
    created_at: datetime

    def __init__(
        self,
        number: int,
        capacity: int,
        location: str = "зал",
        status: str = "available",
        id: Optional[int] = None,
        created_at: Optional[datetime] = None,
    ) -> None:
        self.id = id
        self.number = number
        self.capacity = capacity
        self.location = location
        self.status = status
        self.created_at = created_at

    def __repr__(self) -> str:
        return (
            f"Table(id={self.id}, number={self.number}, capacity={self.capacity}, "
            f"location={self.location!r}, status={self.status!r})"
        )
