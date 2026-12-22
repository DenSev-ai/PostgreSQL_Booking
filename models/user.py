"""Модель пользователя мини-системы бронирования.

Поля класса описывают колонки таблицы users: по ним драйвер
PostgresSQLDriver.create_table_from_model собирает CREATE TABLE.
Служебные атрибуты:
    __table_name__   — имя таблицы;
    __primary_key__  — колонка первичного ключа (SERIAL);
    __unique__       — колонки с ограничением UNIQUE;
    __defaults__     — SQL-выражения DEFAULT для колонок.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional


class User:
    """Пользователь: гость, который бронирует столик."""

    __table_name__ = "users"
    __primary_key__ = "id"
    __unique__ = {"email"}
    __defaults__ = {"created_at": "NOW()"}

    id: Optional[int] = None
    email: str
    first_name: str
    last_name: str
    role: str = "user"
    status: str = "active"
    created_at: datetime

    def __init__(
        self,
        email: str,
        first_name: str,
        last_name: str,
        role: str = "user",
        status: str = "active",
        id: Optional[int] = None,
        created_at: Optional[datetime] = None,
    ) -> None:
        self.id = id
        self.email = email
        self.first_name = first_name
        self.last_name = last_name
        self.role = role
        self.status = status
        self.created_at = created_at

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __repr__(self) -> str:
        return f"User(id={self.id}, email={self.email!r}, name={self.full_name!r})"
