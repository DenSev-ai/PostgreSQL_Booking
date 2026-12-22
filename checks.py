"""Мой чек-скрипт по критериям зачёта кейса VPc07.

Запуск: python checks.py
Печатает PASS/FAIL по каждому пункту, в конце — итог; код возврата 1,
если хотя бы одна проверка не прошла. Данные не портит: временные записи
создаются и удаляются внутри проверки.
"""

from __future__ import annotations

import datetime as dt
import sys
from typing import Any, Callable

import psycopg2
from psycopg2 import errors as pg_errors

import backend
from models import Booking, Table, User
from postgres_driver import PostgresSQLDriver

CHECKS: list[tuple[str, bool, str]] = []


def run(title: str, func: Callable[[], Any]) -> None:
    try:
        detail = func()
        CHECKS.append((title, True, str(detail or "ок")))
        print(f"PASS  {title}: {detail}")
    except AssertionError as exc:
        CHECKS.append((title, False, str(exc)))
        print(f"FAIL  {title}: {exc}")
    except Exception as exc:  # noqa: BLE001 - любая ошибка = провал проверки
        CHECKS.append((title, False, f"{type(exc).__name__}: {exc}"))
        print(f"FAIL  {title}: {type(exc).__name__}: {exc}")


def need(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


# ------------------------------------------------------------- проверки
def check_tables() -> str:
    with PostgresSQLDriver() as db:
        names = {"users", "tables", "bookings"}
        rows = db.fetch_all(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = ANY(%s);",
            (list(names),),
        )
        found = {row["table_name"] for row in rows}
        need(found == names, f"нет таблиц: {', '.join(sorted(names - found))}")
        return f"найдены таблицы: {', '.join(sorted(found))}"


def check_columns() -> str:
    expected = {
        "bookings": {"id", "user_id", "table_id", "start_time", "end_time", "guests", "status"},
        "users": {"id", "email", "first_name", "last_name", "role", "status", "created_at"},
        "tables": {"id", "number", "capacity", "location", "status", "created_at"},
    }
    with PostgresSQLDriver() as db:
        for table, columns in expected.items():
            actual = {row["column_name"] for row in db.table_columns(table)}
            missing = columns - actual
            need(not missing, f"{table}: нет колонок {', '.join(sorted(missing))}")
    return "колонки совпадают с полями моделей"


def check_foreign_keys() -> str:
    query = """
        SELECT c.conname, t.relname AS table_name, f.relname AS ref_table
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_class f ON f.oid = c.confrelid
        WHERE c.contype = 'f' AND t.relname = 'bookings';
    """
    with PostgresSQLDriver() as db:
        rows = db.fetch_all(query)
    refs = {row["ref_table"] for row in rows}
    need(refs == {"users", "tables"}, f"внешние ключи ведут в {refs or 'ничего'}")
    return f"внешние ключи: {', '.join(sorted(refs))}"


def check_unique() -> str:
    query = """
        SELECT t.relname AS table_name, a.attname AS column_name
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN unnest(c.conkey) AS k(attnum) ON TRUE
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
        WHERE c.contype = 'u' AND t.relname IN ('users', 'tables');
    """
    with PostgresSQLDriver() as db:
        rows = db.fetch_all(query)
    found = {(row["table_name"], row["column_name"]) for row in rows}
    need(("users", "email") in found, "у users.email нет UNIQUE")
    need(("tables", "number") in found, "у tables.number нет UNIQUE")
    return "UNIQUE: users.email, tables.number"


def check_seed_counts() -> str:
    snapshot = backend.database_snapshot()
    need(snapshot["users"] >= 3, f"пользователей {snapshot['users']} < 3")
    need(snapshot["tables"] >= 3, f"столиков {snapshot['tables']} < 3")
    need(snapshot["bookings"] >= 2, f"броней {snapshot['bookings']} < 2")
    return f"users={snapshot['users']}, tables={snapshot['tables']}, bookings={snapshot['bookings']}"


def check_seed_idempotent() -> str:
    before = backend.database_snapshot()
    result = backend.seed_demo_data()
    after = backend.database_snapshot()
    need(result["skipped"], "seed_demo_data не увидел существующие данные")
    need(before == after, f"данные изменились: {before} -> {after}")
    return "повторный seed ничего не добавил"


def check_crud() -> str:
    day = dt.date.today() + dt.timedelta(days=3)
    start = dt.datetime.combine(day, dt.time(10, 0))
    user_id = backend.create_user("check@example.com", "Чек", "Проверочный")
    table_id = backend.create_table(777, 3, "зал")
    booking_id = backend.create_booking(user_id, table_id, start, start + dt.timedelta(hours=2))
    try:
        need(backend.get_user_by_id(user_id)["email"] == "check@example.com", "пользователь не читается")
        changed = backend.update_user(user_id, status="blocked")
        need(changed == 1, f"update_user изменил {changed} строк")
        need(backend.get_user_by_id(user_id)["status"] == "blocked", "статус не изменился")
        need(backend.get_table_by_id(table_id)["number"] == 777, "столик не читается")
        need(backend.update_table(table_id, capacity=4) == 1, "update_table не сработал")
        booking = backend.get_booking_by_id(booking_id)
        need(booking["guests"] == 1, "бронь не читается")
        need(backend.update_booking(booking_id, guests=3) == 1, "update_booking не сработал")
        need(backend.get_booking_by_id(booking_id)["guests"] == 3, "гости не изменились")
        return "создание, чтение, изменение по трём моделям работают"
    finally:
        backend.delete_booking(booking_id)
        backend.delete_table(table_id)
        backend.delete_user(user_id)
        need(backend.get_user_by_id(user_id) is None, "временный пользователь не удалён")


def check_availability_logic() -> str:
    tables = backend.get_all_tables()
    need(bool(tables), "нет столиков для проверки")
    table_id = tables[0]["id"]
    day = dt.date.today() + dt.timedelta(days=5)
    base = dt.datetime.combine(day, dt.time(17, 0))
    user_id = backend.get_all_users()[0]["id"]
    booking_id = backend.create_booking(user_id, table_id, base, base + dt.timedelta(hours=2))
    try:
        busy, busy_reason = backend.check_table_availability(
            table_id, base, base + dt.timedelta(hours=2)
        )
        need(not busy, "занятое время считается свободным")
        join_start = base + dt.timedelta(hours=2)
        free, free_reason = backend.check_table_availability(
            table_id, join_start, join_start + dt.timedelta(hours=2)
        )
        need(free, "интервал стык-в-стык не должен считаться пересечением")
        gap, _ = backend.check_table_availability(
            table_id, base - dt.timedelta(hours=2), base - dt.timedelta(hours=1)
        )
        need(gap, "свободный интервал до брони считается занятым")
        return f"занято: {busy_reason}; стык: {free_reason}"
    finally:
        backend.delete_booking(booking_id)


def check_overlap_rejected_by_backend() -> str:
    tables = backend.get_all_tables()
    users = backend.get_all_users()
    table_id = tables[0]["id"]
    day = dt.date.today() + dt.timedelta(days=6)
    base = dt.datetime.combine(day, dt.time(12, 0))
    first = backend.create_booking(users[0]["id"], table_id, base, base + dt.timedelta(hours=2))
    try:
        try:
            backend.create_booking(users[1]["id"], table_id, base + dt.timedelta(hours=1),
                                   base + dt.timedelta(hours=3))
        except backend.BookingConflict:
            return "пересечение отклонено BookingConflict"
        raise AssertionError("пересечение прошло через бэкенд")
    finally:
        backend.delete_booking(first)


def check_overlap_rejected_by_database() -> str:
    tables = backend.get_all_tables()
    users = backend.get_all_users()
    table_id = tables[0]["id"]
    day = dt.date.today() + dt.timedelta(days=7)
    base = dt.datetime.combine(day, dt.time(12, 0))
    first = backend.create_booking(users[0]["id"], table_id, base, base + dt.timedelta(hours=2))
    try:
        with PostgresSQLDriver() as db:
            try:
                db.execute(
                    "INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)"
                    " VALUES (%s, %s, %s, %s, 2);",
                    (users[2]["id"], table_id, base + dt.timedelta(hours=1),
                     base + dt.timedelta(hours=3)),
                )
            except pg_errors.ExclusionViolation as exc:
                return f"база отклонила вставку: {exc.diag.constraint_name}"
        raise AssertionError("база пропустила пересечение")
    finally:
        backend.delete_booking(first)


def check_json_free_view() -> str:
    rows = backend.get_all_bookings()
    need(bool(rows), "список броней пустой")
    need({"user_name", "table_number"} <= set(rows[0]), "в списке нет имён и номеров столов")
    return f"get_all_bookings отдаёт {len(rows)} строк с именами и столами"


def check_errors_batch() -> str:
    failures = 0
    for title, broken in (
        ("неизвестная колонка", {"unknown": "x"}),
        ("время окончания раньше начала", None),
    ):
        try:
            if broken is None:
                backend.check_table_availability(1, "2026-12-23 20:00", "2026-12-23 18:00")
            else:
                backend.update_user(1, **broken)
        except ValueError:
            continue
        failures += 1
        print(f"      {title}: ошибка не поймана")
    need(failures == 0, f"не поймано ошибок: {failures}")
    return "неверные данные дают ValueError"


def main() -> int:
    print("Проверки по критериям зачёта VPc07\n" + "-" * 60)
    run("Таблицы users, tables, bookings созданы", check_tables)
    run("Колонки совпадают с полями моделей", check_columns)
    run("Внешние ключи bookings -> users, tables", check_foreign_keys)
    run("Ограничения UNIQUE", check_unique)
    run("Количество данных (3/3/2)", check_seed_counts)
    run("Повторный seed не дублирует", check_seed_idempotent)
    run("Полный CRUD по трём моделям", check_crud)
    run("check_table_availability", check_availability_logic)
    run("Пересечение отклоняет бэкенд", check_overlap_rejected_by_backend)
    run("Пересечение отклоняет база (EXCLUDE)", check_overlap_rejected_by_database)
    run("Список броней с JOIN", check_json_free_view)
    run("Некорректные данные -> ValueError", check_errors_batch)
    failed = [item for item in CHECKS if not item[1]]
    print("-" * 60)
    print(f"Итог: успешно {len(CHECKS) - len(failed)} из {len(CHECKS)}, провалов {len(failed)}")
    if failed:
        for title, _, detail in failed:
            print(f"  провал: {title} — {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
