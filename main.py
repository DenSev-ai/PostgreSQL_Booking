"""Мой неинтерактивный прогон кейса VPc07 «мини-система бронирования».

Что делает скрипт:
1. подключается к Postgres по параметрам из .env;
2. создаёт таблицы users, tables, bookings по моделям (create_table_from_model)
   и включает защиту от пересекающихся броней на уровне базы;
3. наполняет пустую базу: 3 пользователя, 3 столика, 2 брони;
4. печатает всех пользователей, столики и бронирования;
5. показывает CRUD: чтение по id, изменение, создание и удаление;
6. проверяет check_table_availability: занято / свободно / стык интервалов;
7. ловит попытку пересечения и прямой INSERT в обход бэкенда;
8. печатает сводку по столикам и количество строк.

Интерфейс вынесен в app.py (tkinter), база создаётся скриптом build_db.py.
"""

from __future__ import annotations

import sys

import psycopg2
from psycopg2 import errors as pg_errors

import backend
from postgres_driver import PostgresSQLDriver

LINE = "-" * 78


def fmt_dt(value: object) -> str:
    return value.strftime("%d.%m.%Y %H:%M") if hasattr(value, "strftime") else str(value)


def show_users(rows: list[dict]) -> None:
    print("\nПользователи (users):")
    print(f"  {'id':>3}  {'email':<22} {'имя':<16} {'роль':<6} {'статус':<9} регистрация")
    for row in rows:
        name = f"{row['first_name']} {row['last_name']}"
        print(
            f"  {row['id']:>3}  {row['email']:<22} {name:<16} {row['role']:<6} "
            f"{row['status']:<9} {fmt_dt(row['created_at'])}"
        )


def show_tables(rows: list[dict]) -> None:
    print("\nСтолики (tables):")
    print(f"  {'id':>3}  {'номер':>5}  {'мест':>4}  {'расположение':<13} статус")
    for row in rows:
        print(
            f"  {row['id']:>3}  {row['number']:>5}  {row['capacity']:>4}  "
            f"{row['location']:<13} {row['status']}"
        )


def show_bookings(rows: list[dict]) -> None:
    print("\nБронирования (bookings + JOIN users, tables):")
    print(
        f"  {'id':>3}  {'гость':<16} {'стол':>4}  {'начало':<16} {'конец':<6} "
        f"{'гостей':>6}  статус"
    )
    for row in rows:
        print(
            f"  {row['id']:>3}  {row['user_name']:<16} {row['table_number']:>4}  "
            f"{fmt_dt(row['start_time']):<16} {row['end_time']:%H:%M} "
            f"{row['guests']:>6}  {row['status']}"
        )


def demo_crud(seed: dict) -> None:
    print(f"\n{LINE}\nCRUD: чтение, изменение, создание и удаление")
    user_id = seed["user_ids"][0]
    print("  get_user_by_id:", backend.get_user_by_id(user_id)["email"])
    changed = backend.update_user(user_id, role="manager")
    print(f"  update_user(#{user_id}, role=manager): изменено строк — {changed}")
    print("  роль после update:", backend.get_user_by_id(user_id)["role"])
    backend.update_user(user_id, role="user")
    print("  роль возвращена:", backend.get_user_by_id(user_id)["role"])

    temp_user = backend.create_user("temp@example.com", "Тест", "Временный")
    temp_table = backend.create_table(99, 2, "зал")
    temp_booking = backend.create_booking(
        temp_user, temp_table, seed["first_start"], seed["first_start"].replace(hour=19)
    )
    print(f"  create_user/create_table/create_booking: #{temp_user}, #{temp_table},"
          f" #{temp_booking}")
    changed = backend.update_booking(temp_booking, guests=3)
    print(f"  update_booking(#{temp_booking}, guests=3): изменено строк — {changed}")
    print("  delete_booking/delete_table/delete_user:",
          backend.delete_booking(temp_booking),
          backend.delete_table(temp_table),
          backend.delete_user(temp_user))
    print("  после удаления броней в базе:", len(backend.get_all_bookings()))



def demo_availability(seed: dict) -> None:
    print(f"\n{LINE}\nПроверка доступности столика (check_table_availability)")
    table_id = seed["table_ids"][0]
    day = seed["first_start"].date()
    busy_start = seed["first_start"].replace(hour=18)
    cases = [
        ("занятое время 18:00–20:00", busy_start, busy_start.replace(hour=20)),
        ("стык интервалов 19:00–21:00", busy_start.replace(hour=19),
         busy_start.replace(hour=21)),
        ("свободное время 12:00–14:00", busy_start.replace(hour=12),
         busy_start.replace(hour=14)),
    ]
    print(f"  дата проверки: {day:%d.%m.%Y}")
    for title, start, end in cases:
        free, reason = backend.check_table_availability(table_id, start, end)
        print(f"  {title}: {'свободно' if free else 'занято'} — {reason}")

    print("\nПопытка создать пересекающуюся бронь через бэкенд:")
    try:
        backend.create_booking(seed["user_ids"][2], table_id, busy_start,
                               busy_start.replace(hour=20))
        print("  ОШИБКА: пересечение прошло")
    except backend.BookingConflict as exc:
        print("  отказ BookingConflict:", exc)

    print("\nПрямой INSERT в обход бэкенда (проверка ограничения базы):")
    with PostgresSQLDriver() as db:
        try:
            db.execute(
                "INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)"
                " VALUES (%s, %s, %s, %s, %s);",
                (seed["user_ids"][2], table_id, busy_start,
                 busy_start.replace(hour=20), 2),
            )
            print("  ОШИБКА: база пропустила пересечение")
        except pg_errors.ExclusionViolation as exc:
            print("  база отклонила вставку:", exc.diag.constraint_name)


def main(argv: list[str]) -> int:
    driver = PostgresSQLDriver()
    try:
        driver.connect()
        print("Подключение установлено:", driver.dsn)
        print("Сервер:", driver.server_info().split(",")[0])
        print("База:", driver.target_dbname())

        report = backend.create_tables()
        print("\nАвтосоздание таблиц по моделям:")
        for name, status in report["created"].items():
            print(f"  {name:<10} {status}")
        print("  защита от пересечений:", report["guard"])

        seed = backend.seed_demo_data()
        if seed["skipped"]:
            print(f"\nДанные уже есть — наполнение пропущено (users={seed['users']}, "
                  f"tables={seed['tables']}, bookings={seed['bookings']}).")
            seed = _seed_ids()
        else:
            print(f"\nДобавлено: пользователей {seed['users']}, столиков "
                  f"{seed['tables']}, броней {seed['bookings']}.")

        show_users(backend.get_all_users())
        show_tables(backend.get_all_tables())
        show_bookings(backend.get_all_bookings())
        demo_crud(seed)
        demo_availability(seed)

        print(f"\n{LINE}\nСводка по столикам (LEFT JOIN + COUNT + GROUP BY):")
        for row in backend.booking_report():
            print(f"  стол №{row['number']:<3} {row['capacity']} мест, "
                  f"{row['location']:<9} броней: {row['bookings_count']}, "
                  f"гостей всего: {row['guests_total']}")
        snapshot = backend.database_snapshot()
        print("\nСтрок в таблицах:", ", ".join(f"{k}={v}" for k, v in snapshot.items()))
        print("\nГотово: все пункты прогона выполнены.")
        return 0
    except psycopg2.OperationalError as exc:
        print("Не удалось подключиться к PostgreSQL:", str(exc).strip())
        print("Возможные причины: неверные параметры в .env, база booking ещё не создана")
        print("(её создаёт python build_db.py), сервер недоступен или нужен sslmode=require.")
        return 1
    except psycopg2.Error as exc:
        message = str(exc).strip()
        print("Ошибка PostgreSQL:", message)
        if "does not exist" in message:
            print("Причина: база или таблица ещё не созданы — запустить python build_db.py.")
        return 1
    except ValueError as exc:
        print("Ошибка данных:", exc)
        return 1
    finally:
        driver.close()
        print("Соединение закрыто.")


def _seed_ids() -> dict:
    """Идентификаторы и время уже существующих демо-данных."""
    users = backend.get_all_users()
    tables = backend.get_all_tables()
    bookings = backend.get_all_bookings()
    return {
        "skipped": True,
        "user_ids": [row["id"] for row in users],
        "table_ids": [row["id"] for row in tables],
        "booking_ids": [row["id"] for row in bookings],
        "first_start": bookings[0]["start_time"] if bookings else None,
    }


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
