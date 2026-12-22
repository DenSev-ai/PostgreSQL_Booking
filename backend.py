"""Мой бэкенд: CRUD-функции для users, tables и bookings.

Здесь я собрал слой между интерфейсом (app.py / main.py) и драйвером:
    * create_tables — автосоздание таблиц по моделям User, Table, Booking
      плюс включение защиты от пересекающихся броней;
    * полный CRUD по трём моделям;
    * check_table_availability — проверка, свободен ли столик на интервал;
    * seed_demo_data — тестовые данные (3 пользователя, 3 столика, 2 брони);
    * booking_report — сводка по столикам.

Все запросы параметризованные, изменения выполняются внутри with conn:.

Пример:

    import backend

    backend.create_tables()
    backend.seed_demo_data()
    free, reason = backend.check_table_availability(1, "2026-12-23 19:00", "2026-12-23 21:00")
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Optional

import psycopg2
from psycopg2 import errors as pg_errors

from models import Booking, Table, User
from postgres_driver import PostgresSQLDriver

TABLES_ORDER = (User, Table, Booking)
USER_FIELDS = {"email", "first_name", "last_name", "role", "status"}
TABLE_FIELDS = {"number", "capacity", "location", "status"}
BOOKING_FIELDS = {"user_id", "table_id", "start_time", "end_time", "guests", "status"}

DATETIME_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M")


class BookingConflict(ValueError):
    """Новое бронирование пересекается с уже существующим по тому же столику."""


def _as_datetime(value: Any) -> dt.datetime:
    """Привести строку, дату или datetime к datetime (без часового пояса)."""
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, dt.date):
        return dt.datetime.combine(value, dt.time())
    if isinstance(value, str):
        text = value.strip()
        for fmt in DATETIME_FORMATS:
            try:
                return dt.datetime.strptime(text, fmt)
            except ValueError:
                continue
        raise ValueError(f"не разобрал дату и время: {value!r}")
    raise TypeError(f"дата и время заданы неверным типом: {type(value).__name__}")


def _only_known(fields: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    """Оставить разрешённые колонки, лишние — ошибка."""
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"неизвестные поля: {', '.join(sorted(unknown))}")
    return {name: value for name, value in fields.items() if value is not None}


# --------------------------------------------------------------- таблицы БД
def create_tables() -> dict[str, Any]:
    """Создать таблицы по моделям и включить защиту от пересечений."""
    report: dict[str, Any] = {"created": {}, "guard": ""}
    with PostgresSQLDriver() as db:
        for model in TABLES_ORDER:
            name = model.__table_name__
            made = db.create_table_from_model(model)
            report["created"][name] = "создана" if made else "уже была"
        report["guard"] = db.ensure_no_overlap_constraint()
    return report


# ------------------------------------------------------------------ users
def create_user(
    email: str,
    first_name: str,
    last_name: str,
    role: str = "user",
    status: str = "active",
) -> int:
    """Создать пользователя, вернуть id."""
    with PostgresSQLDriver() as db:
        row = db.insert(
            "users",
            {
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "status": status,
            },
        )
        return int(row["id"])


def get_all_users(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with PostgresSQLDriver() as db:
        return db.select("users", limit=limit, offset=offset)


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    with PostgresSQLDriver() as db:
        return db.select_one("users", int(user_id))


def update_user(user_id: int, **fields: Any) -> int:
    values = _only_known(fields, USER_FIELDS)
    with PostgresSQLDriver() as db:
        return db.update("users", int(user_id), values)


def delete_user(user_id: int) -> int:
    with PostgresSQLDriver() as db:
        return db.delete("users", int(user_id))


# ----------------------------------------------------------------- tables
def create_table(
    number: int,
    capacity: int,
    location: str = "зал",
    status: str = "available",
) -> int:
    """Создать столик, вернуть id."""
    with PostgresSQLDriver() as db:
        row = db.insert(
            "tables",
            {
                "number": int(number),
                "capacity": int(capacity),
                "location": location,
                "status": status,
            },
        )
        return int(row["id"])


def get_all_tables(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with PostgresSQLDriver() as db:
        return db.select("tables", limit=limit, offset=offset)


def get_table_by_id(table_id: int) -> Optional[dict[str, Any]]:
    with PostgresSQLDriver() as db:
        return db.select_one("tables", int(table_id))


def update_table(table_id: int, **fields: Any) -> int:
    values = _only_known(fields, TABLE_FIELDS)
    with PostgresSQLDriver() as db:
        return db.update("tables", int(table_id), values)


def delete_table(table_id: int) -> int:
    with PostgresSQLDriver() as db:
        return db.delete("tables", int(table_id))


# --------------------------------------------------------------- bookings
SQL_BOOKINGS = """
SELECT b.id,
       b.user_id,
       u.first_name || ' ' || u.last_name AS user_name,
       b.table_id,
       t.number AS table_number,
       b.start_time,
       b.end_time,
       b.guests,
       b.status
FROM bookings b
JOIN users u ON u.id = b.user_id
JOIN tables t ON t.id = b.table_id
ORDER BY b.start_time, b.id
LIMIT %s OFFSET %s;
"""


def check_table_availability(
    table_id: int,
    start_time: Any,
    end_time: Any,
    exclude_booking_id: Optional[int] = None,
) -> tuple[bool, str]:
    """Свободен ли столик на интервал. Интервалы стык-в-стык не пересекаются."""
    start = _as_datetime(start_time)
    end = _as_datetime(end_time)
    if end <= start:
        raise ValueError("время окончания должно быть позже времени начала")
    with PostgresSQLDriver() as db:
        table = db.select_one("tables", int(table_id))
        if table is None:
            return False, f"столика #{table_id} нет в базе"
        if table["status"] != "available":
            return False, f"столик №{table['number']} в статусе {table['status']}"
        busy = db.fetch_one(
            """
            SELECT b.id, b.start_time, b.end_time
            FROM bookings b
            WHERE b.table_id = %s
              AND b.status <> 'cancelled'
              AND b.start_time < %s
              AND b.end_time > %s
              AND (%s::int IS NULL OR b.id <> %s::int)
            ORDER BY b.start_time
            LIMIT 1;
            """,
            (int(table_id), end, start, exclude_booking_id, exclude_booking_id),
        )
    if busy is not None:
        reason = (
            f"столик №{table['number']} занят: бронь #{busy['id']} "
            f"{busy['start_time']:%d.%m.%Y %H:%M}–{busy['end_time']:%H:%M}"
        )
        return False, reason
    return True, (
        f"столик №{table['number']} свободен на "
        f"{start:%d.%m.%Y %H:%M}–{end:%H:%M}"
    )


def create_booking(
    user_id: int,
    table_id: int,
    start_time: Any,
    end_time: Any,
    guests: int = 1,
    status: str = "confirmed",
) -> int:
    """Создать бронирование. Пересечение по столику — BookingConflict."""
    start = _as_datetime(start_time)
    end = _as_datetime(end_time)
    free, reason = check_table_availability(table_id, start, end)
    if not free:
        raise BookingConflict(reason)
    try:
        with PostgresSQLDriver() as db:
            row = db.insert(
                "bookings",
                {
                    "user_id": int(user_id),
                    "table_id": int(table_id),
                    "start_time": start,
                    "end_time": end,
                    "guests": int(guests),
                    "status": status,
                },
            )
            return int(row["id"])
    except pg_errors.ExclusionViolation as exc:
        # сработало ограничение базы bookings_no_overlap
        raise BookingConflict(
            f"пересечение запрещено базой: {exc.diag.constraint_name}"
        ) from exc


def get_all_bookings(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    """Список броней с именами пользователей и номерами столиков."""
    with PostgresSQLDriver() as db:
        return db.fetch_all(SQL_BOOKINGS, (limit, offset))


def get_booking_by_id(booking_id: int) -> Optional[dict[str, Any]]:
    with PostgresSQLDriver() as db:
        return db.fetch_one(
            """
            SELECT b.*, u.first_name || ' ' || u.last_name AS user_name,
                   t.number AS table_number
            FROM bookings b
            JOIN users u ON u.id = b.user_id
            JOIN tables t ON t.id = b.table_id
            WHERE b.id = %s;
            """,
            (int(booking_id),),
        )


def update_booking(booking_id: int, **fields: Any) -> int:
    """Обновить бронь. Если меняются столик или время — проверка пересечений."""
    values = _only_known(fields, BOOKING_FIELDS)
    for name in ("start_time", "end_time"):
        if name in values:
            values[name] = _as_datetime(values[name])
    if {"start_time", "end_time", "table_id"} & set(values):
        current = get_booking_by_id(booking_id)
        if current is None:
            raise ValueError(f"брони #{booking_id} нет в базе")
        start = values.get("start_time", current["start_time"])
        end = values.get("end_time", current["end_time"])
        table_id = int(values.get("table_id", current["table_id"]))
        free, reason = check_table_availability(
            table_id, start, end, exclude_booking_id=int(booking_id)
        )
        if not free:
            raise BookingConflict(reason)
    with PostgresSQLDriver() as db:
        return db.update("bookings", int(booking_id), values)


def delete_booking(booking_id: int) -> int:
    with PostgresSQLDriver() as db:
        return db.delete("bookings", int(booking_id))


# -------------------------------------------------- тестовые данные и сводка
SEED_USERS = (
    ("anna@example.com", "Анна", "Иванова", "user", "active"),
    ("boris@example.com", "Борис", "Петров", "user", "active"),
    ("vera@example.com", "Вера", "Соколова", "admin", "active"),
)
SEED_TABLES = (
    (1, 2, "зал", "available"),
    (2, 4, "зал", "available"),
    (3, 6, "терраса", "available"),
)


def seed_demo_data() -> dict[str, Any]:
    """Наполнить пустую базу демо-данными. Повторный вызов ничего не дублирует."""
    with PostgresSQLDriver() as db:
        if db.count("users") > 0:
            return {
                "skipped": True,
                "users": db.count("users"),
                "tables": db.count("tables"),
                "bookings": db.count("bookings"),
            }
    user_ids = [create_user(*row) for row in SEED_USERS]
    table_ids = [create_table(*row) for row in SEED_TABLES]
    day = dt.date.today() + dt.timedelta(days=1)
    first_start = dt.datetime.combine(day, dt.time(17, 0))
    second_start = dt.datetime.combine(day, dt.time(18, 0))
    booking_ids = [
        create_booking(user_ids[0], table_ids[0], first_start,
                       first_start + dt.timedelta(hours=2), guests=2),
        create_booking(user_ids[1], table_ids[1], second_start,
                       second_start + dt.timedelta(hours=2), guests=4),
    ]
    return {
        "skipped": False,
        "users": len(user_ids),
        "tables": len(table_ids),
        "bookings": len(booking_ids),
        "user_ids": user_ids,
        "table_ids": table_ids,
        "booking_ids": booking_ids,
        "first_start": first_start,
        "second_start": second_start,
    }


def booking_report() -> list[dict[str, Any]]:
    """Сколько броней у каждого столика (LEFT JOIN + COUNT + GROUP BY)."""
    with PostgresSQLDriver() as db:
        return db.fetch_all(
            """
            SELECT t.number,
                   t.capacity,
                   t.location,
                   COUNT(b.id) AS bookings_count,
                   COALESCE(SUM(b.guests), 0) AS guests_total
            FROM tables t
            LEFT JOIN bookings b ON b.table_id = t.id
            GROUP BY t.id, t.number, t.capacity, t.location
            ORDER BY t.number;
            """
        )


def database_snapshot() -> dict[str, int]:
    """Количество строк в трёх таблицах — для отчёта и проверок."""
    with PostgresSQLDriver() as db:
        return {
            "users": db.count("users"),
            "tables": db.count("tables"),
            "bookings": db.count("bookings"),
        }


def reset_data() -> None:
    """Очистить три таблицы и начать нумерацию id заново."""
    with PostgresSQLDriver() as db:
        db.execute(
            'TRUNCATE TABLE "bookings", "tables", "users" RESTART IDENTITY CASCADE;'
        )

