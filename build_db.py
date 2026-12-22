"""Создать базу booking, таблицы по моделям и демо-данные одной командой.

Скрипт делает три шага:
1. если задана DATABASE_URL, проверяет базу booking на сервере и создаёт её,
   когда её ещё нет (подключение идёт к базе из строки, работа — к booking);
2. создаёт таблицы users, tables, bookings по моделям и включает ограничение
   bookings_no_overlap;
3. наполняет пустую базу демо-данными.

Запуск: python build_db.py
"""

from __future__ import annotations

import os
import sys

import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql

import backend
from postgres_driver import PostgresSQLDriver, mask_dsn

load_dotenv()


def ensure_database() -> str:
    """Создать базу booking на сервере, если её ещё нет."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    target = (os.getenv("BOOKING_DB_NAME") or "booking").strip()
    if not url:
        return f"локальный режим: работаю с базой из DB_NAME ({target})"
    admin = psycopg2.connect(url, connect_timeout=15)
    admin.set_isolation_level(psycopg2.extensions.ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (target,))
            exists = cur.fetchone() is not None
            if not exists:
                cur.execute(sql.SQL("CREATE DATABASE {};").format(sql.Identifier(target)))
    finally:
        admin.close()
    state = "уже была" if exists else "создана"
    return f"база {target}: {state} (сервер {mask_dsn(url).split('@')[-1].split('/')[0]})"


def main() -> int:
    reset = "--reset" in sys.argv[1:]
    try:
        print(ensure_database())
        report = backend.create_tables()
        for name, status in report["created"].items():
            print(f"  таблица {name:<10} {status}")
        print("  защита от пересечений:", report["guard"])
        if reset:
            backend.reset_data()
            print("  данные очищены: TRUNCATE ... RESTART IDENTITY")
        seed = backend.seed_demo_data()

        if seed["skipped"]:
            print(f"  данные уже есть: users={seed['users']}, tables={seed['tables']},"
                  f" bookings={seed['bookings']}")
        else:
            print(f"  добавлено: пользователей {seed['users']}, столиков"
                  f" {seed['tables']}, броней {seed['bookings']}")
        with PostgresSQLDriver() as db:
            print("  сервер:", db.server_info().split(",")[0])
            print("  база:", db.target_dbname())
        print("Готово: база и таблицы подготовлены.")
        return 0
    except psycopg2.OperationalError as exc:
        print("Не удалось подключиться к PostgreSQL:", str(exc).strip())
        print("Возможные причины: неверные параметры в .env, сервер недоступен,")
        print("для облачной базы нужен sslmode=require.")
        return 1
    except psycopg2.Error as exc:
        print("Ошибка PostgreSQL:", str(exc).strip())
        return 1


if __name__ == "__main__":
    sys.exit(main())
