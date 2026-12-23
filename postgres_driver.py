"""Мой драйвер PostgreSQL для кейса VPc07.

Я взял драйвер из урока VPc06 и доработал его:
    * добавил create_table_from_model — таблица создаётся по объявленным полям
      Python-модели (типы Python переводятся в типы Postgres);
    * добавил обёртки select / insert / update / delete, чтобы бэкенд не писал
      SQL вручную;
    * добавил ensure_no_overlap_constraint — защита от пересекающихся броней
      на уровне самой базы (EXCLUDE USING gist + btree_gist).

Параметры подключения берутся из .env: сначала DATABASE_URL (одна строка
облачного сервиса), иначе отдельные поля DB_HOST / DB_PORT / DB_NAME /
DB_USER / DB_PASSWORD / DB_SSLMODE. Если задана BOOKING_DB_NAME, имя базы
в строке подключения заменяется на неё (по умолчанию booking).

Пример:

    from postgres_driver import PostgresSQLDriver
    from models import User

    with PostgresSQLDriver() as db:
        db.create_table_from_model(User)
        print(db.select("users"))
"""

from __future__ import annotations

import os
import re
import typing
from datetime import date, datetime, time
from typing import Any, Optional
from urllib.parse import urlsplit, urlunsplit

import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql
from psycopg2.extensions import connection as PgConnection

load_dotenv()

PY_TO_PG: dict[Any, str] = {
    int: "INTEGER",
    str: "TEXT",
    float: "DOUBLE PRECISION",
    bool: "BOOLEAN",
    datetime: "TIMESTAMP",
    date: "DATE",
    time: "TIME",
}

PASSWORD_IN_URL = re.compile(r"://[^:/@]+:[^@]*@")


def mask_dsn(value: str) -> str:
    """Спрятать логин и пароль в строке подключения."""
    return PASSWORD_IN_URL.sub("://***:***@", value)


def replace_dbname(url: str, dbname: str) -> str:
    """Заменить имя базы в строке подключения, остальное оставить как есть."""
    parts = urlsplit(url)
    if not parts.path or parts.path == "/":
        return url
    return urlunsplit(parts._replace(path="/" + dbname))


class PostgresSQLDriver:
    """Соединение с Postgres, конструктор таблиц по моделям и обёртки CRUD."""

    def __init__(
        self,
        database_url: Optional[str] = None,
        dbname: Optional[str] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        url = (database_url if database_url is not None else os.getenv("DATABASE_URL")) or ""
        self._database_url: Optional[str] = url.strip() or None
        self._dbname = dbname
        self._params: dict[str, Any] = {
            "host": host or os.getenv("DB_HOST", "localhost"),
            "port": int(port or os.getenv("DB_PORT", "5432")),
            "dbname": dbname or os.getenv("DB_NAME", "booking"),
            "user": user or os.getenv("DB_USER", "postgres"),
            "password": password if password is not None else os.getenv("DB_PASSWORD", ""),
        }
        sslmode = (os.getenv("DB_SSLMODE") or "").strip()
        if sslmode:
            self._params["sslmode"] = sslmode
        self._conn: Optional[PgConnection] = None

    # ------------------------------------------------------- подключение
    def target_dbname(self) -> Optional[str]:
        """Имя базы, к которой идёт работа в этом проекте."""
        if self._dbname:
            return self._dbname
        if self._database_url:
            return (os.getenv("BOOKING_DB_NAME") or "booking").strip()
        return self._params["dbname"]

    @property
    def dsn(self) -> str:
        """Параметры подключения без пароля — можно печатать в консоль."""
        if self._database_url:
            return mask_dsn(replace_dbname(self._database_url, self.target_dbname() or ""))
        params = self._params
        return (
            f"host={params['host']} port={params['port']} dbname={params['dbname']} "
            f"user={params['user']} sslmode={params.get('sslmode', 'default')}"
        )

    def connect(self) -> PgConnection:
        """Открыть соединение (повторный вызов переиспользует открытое)."""
        if self._conn is None or self._conn.closed:
            if self._database_url:
                url = self._database_url
                name = self.target_dbname()
                if name:
                    url = replace_dbname(url, name)
                self._conn = psycopg2.connect(url, connect_timeout=15)
            else:
                params = dict(self._params)
                if self._dbname:
                    params["dbname"] = self._dbname
                self._conn = psycopg2.connect(connect_timeout=15, **params)
        return self._conn

    def close(self) -> None:
        if self._conn is not None and not self._conn.closed:
            self._conn.close()
        self._conn = None

    def __enter__(self) -> "PostgresSQLDriver":
        self.connect()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        self.close()
        return False

    def server_info(self) -> str:
        with self.connect().cursor() as cur:
            cur.execute("SELECT version();")
            return cur.fetchone()[0]

    # ------------------------------------------- построение таблиц по модели
    def _python_type_to_postgres(self, py_type: Any) -> str:
        """Перевести тип Python в тип Postgres."""
        origin = typing.get_origin(py_type)
        if origin is typing.Union:
            args = [arg for arg in typing.get_args(py_type) if arg is not type(None)]
            if args:
                return self._python_type_to_postgres(args[0])
        if py_type in PY_TO_PG:
            return PY_TO_PG[py_type]
        name = getattr(py_type, "__name__", str(py_type))
        raise TypeError(f"тип {name} не сопоставлен типу Postgres")

    @staticmethod
    def _model_fields(model: type) -> dict[str, Any]:
        """Собственные аннотации класса-модели (без унаследованных).

        В моделях стоит `from __future__ import annotations`, поэтому аннотации
        приходят строками; typing.get_type_hints разворачивает их в реальные типы,
        а строковые имена из маленького словаря подставляются как запасной путь.
        """
        own = dict(model.__dict__.get("__annotations__", {}))
        try:
            hints = typing.get_type_hints(model)
        except Exception:  # noqa: BLE001 - модель может ссылаться на внешний тип
            hints = {}
        by_name = {
            "int": int, "str": str, "float": float, "bool": bool,
            "datetime": datetime, "date": date, "time": time,
        }
        resolved: dict[str, Any] = {}
        for name, annotation in own.items():
            if name in hints:
                resolved[name] = hints[name]
            elif isinstance(annotation, str):
                text = annotation.replace("Optional[", "").replace("]", "").strip()
                resolved[name] = by_name.get(text, annotation)
            else:
                resolved[name] = annotation
        return resolved


    @staticmethod
    def _is_optional(py_type: Any) -> bool:
        origin = typing.get_origin(py_type)
        return origin is typing.Union and type(None) in typing.get_args(py_type)

    def _generate_create_table_sql(
        self, model: type, table_name: Optional[str] = None
    ) -> sql.Composed:
        """Собрать CREATE TABLE IF NOT EXISTS по полям модели."""
        table = table_name or getattr(model, "__table_name__", model.__name__.lower())
        primary_key = getattr(model, "__primary_key__", "id")
        foreign_keys: dict[str, tuple[str, str]] = getattr(model, "__foreign_keys__", {})
        defaults: dict[str, str] = getattr(model, "__defaults__", {})
        uniques: set[str] = set(getattr(model, "__unique__", set()))
        checks: dict[str, str] = getattr(model, "__checks__", {})

        columns: list[sql.Composable] = []
        for name, py_type in self._model_fields(model).items():
            if name == primary_key:
                columns.append(
                    sql.SQL("{} SERIAL PRIMARY KEY").format(sql.Identifier(name))
                )
                continue
            parts: list[sql.Composable] = [
                sql.Identifier(name),
                sql.SQL(self._python_type_to_postgres(py_type)),
            ]
            if name in defaults:
                parts.append(sql.SQL("DEFAULT {}").format(sql.SQL(defaults[name])))
            if not self._is_optional(py_type):
                parts.append(sql.SQL("NOT NULL"))
            if name in uniques:
                parts.append(sql.SQL("UNIQUE"))
            if name in foreign_keys:
                ref_table, ref_column = foreign_keys[name]
                parts.append(
                    sql.SQL("REFERENCES {}({})").format(
                        sql.Identifier(ref_table), sql.Identifier(ref_column)
                    )
                )
            columns.append(sql.SQL(" ").join(parts))

        for check_name, expression in checks.items():
            columns.append(
                sql.SQL("CONSTRAINT {} CHECK ({})").format(
                    sql.Identifier(f"{table}_{check_name}_check"), sql.SQL(expression)
                )
            )

        return sql.SQL("CREATE TABLE IF NOT EXISTS {} (\n    {}\n);").format(
            sql.Identifier(table), sql.SQL(",\n    ").join(columns)
        )

    def _check_table_exists(self, table: str) -> bool:
        with self.connect().cursor() as cur:
            cur.execute("SELECT to_regclass(%s) IS NOT NULL;", (f"public.{table}",))
            return bool(cur.fetchone()[0])

    def create_table_from_model(self, model: type, table_name: Optional[str] = None) -> bool:
        """Создать таблицу по модели. False — таблица уже была."""
        table = table_name or getattr(model, "__table_name__", model.__name__.lower())
        if self._check_table_exists(table):
            return False
        query = self._generate_create_table_sql(model, table)
        conn = self.connect()
        with conn, conn.cursor() as cur:
            cur.execute(query)
        return True

    def ensure_no_overlap_constraint(
        self,
        table: str = "bookings",
        column: str = "table_id",
        start_column: str = "start_time",
        end_column: str = "end_time",
        constraint: str = "bookings_no_overlap",
    ) -> str:
        """Запретить пересечения броней по одному столику на уровне базы."""
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_constraint WHERE conname = %s;", (constraint,))
            if cur.fetchone():
                return f"ограничение {constraint} уже стоит"
        try:
            with conn, conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
                cur.execute(
                    sql.SQL(
                        "ALTER TABLE {} ADD CONSTRAINT {} EXCLUDE USING gist "
                        "({} WITH =, tsrange({}, {}) WITH &&);"
                    ).format(
                        sql.Identifier(table),
                        sql.Identifier(constraint),
                        sql.Identifier(column),
                        sql.Identifier(start_column),
                        sql.Identifier(end_column),
                    )
                )
            return f"ограничение {constraint} добавлено"
        except psycopg2.Error as exc:
            first_line = str(exc).strip().splitlines()[0]
            return f"ограничение {constraint} не добавлено: {first_line}"

    # ------------------------------------------------------------- выборка
    @staticmethod
    def _rows(cur: Any) -> list[dict[str, Any]]:
        names = [col[0] for col in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def fetch_all(self, query: Any, params: Any = None) -> list[dict[str, Any]]:
        with self.connect().cursor() as cur:
            cur.execute(query, params)
            return self._rows(cur)

    def fetch_one(self, query: Any, params: Any = None) -> Optional[dict[str, Any]]:
        rows = self.fetch_all(query, params)
        return rows[0] if rows else None

    def execute(self, query: Any, params: Any = None) -> int:
        conn = self.connect()
        with conn, conn.cursor() as cur:
            cur.execute(query, params)
            return cur.rowcount

    def select(
        self, table: str, limit: int = 100, offset: int = 0, order_by: str = "id"
    ) -> list[dict[str, Any]]:
        """SELECT * FROM table ORDER BY ... LIMIT ? OFFSET ?."""
        query = sql.SQL("SELECT * FROM {} ORDER BY {} LIMIT %s OFFSET %s;").format(
            sql.Identifier(table), sql.Identifier(order_by)
        )
        return self.fetch_all(query, (limit, offset))

    def select_one(self, table: str, row_id: int, key: str = "id") -> Optional[dict[str, Any]]:
        query = sql.SQL("SELECT * FROM {} WHERE {} = %s;").format(
            sql.Identifier(table), sql.Identifier(key)
        )
        return self.fetch_one(query, (row_id,))

    # ------------------------------------------------------------- запись
    def insert(self, table: str, values: dict[str, Any]) -> dict[str, Any]:
        """INSERT ... RETURNING * — возвращает созданную строку (с коммитом)."""
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *;").format(
            sql.Identifier(table),
            sql.SQL(", ").join(sql.Identifier(name) for name in values),
            sql.SQL(", ").join(sql.Placeholder() for _ in values),
        )
        conn = self.connect()
        with conn, conn.cursor() as cur:
            cur.execute(query, tuple(values.values()))
            names = [col[0] for col in cur.description]
            row = cur.fetchone()
        return dict(zip(names, row)) if row else {}


    def update(self, table: str, row_id: int, values: dict[str, Any], key: str = "id") -> int:
        """UPDATE переданных колонок. Возвращает число изменённых строк."""
        if not values:
            return 0
        query = sql.SQL("UPDATE {} SET {} WHERE {} = %s;").format(
            sql.Identifier(table),
            sql.SQL(", ").join(
                sql.SQL("{} = %s").format(sql.Identifier(name)) for name in values
            ),
            sql.Identifier(key),
        )
        params = list(values.values()) + [row_id]
        return self.execute(query, params)

    def delete(self, table: str, row_id: int, key: str = "id") -> int:
        query = sql.SQL("DELETE FROM {} WHERE {} = %s;").format(
            sql.Identifier(table), sql.Identifier(key)
        )
        return self.execute(query, (row_id,))

    # ------------------------------------------------------------ служебное
    def table_columns(self, table: str) -> list[dict[str, Any]]:
        """Колонки таблицы из information_schema — метаданные для самопроверки."""
        return self.fetch_all(
            """
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            ORDER BY ordinal_position;
            """,
            (table,),
        )

    def count(self, table: str) -> int:
        query = sql.SQL("SELECT COUNT(*) AS total FROM {};").format(sql.Identifier(table))
        row = self.fetch_one(query) or {"total": 0}
        return int(row["total"])
