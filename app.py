"""Мой графический интерфейс мини-системы бронирования на tkinter.

Три вкладки — «Пользователи», «Столики», «Бронирования». Интерфейс вызывает
только функции backend.py, никаких SQL-запросов внутри окна нет.
На вкладке бронирований есть кнопка «Проверить доступность»: она спрашивает
бэкенд, свободен ли столик на выбранный интервал.

Запуск: python app.py
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Iterable, Optional

import psycopg2

import backend

DATE_FORMAT = "%d.%m.%Y %H:%M"


def default_start() -> str:
    day = dt.date.today() + dt.timedelta(days=1)
    return dt.datetime.combine(day, dt.time(19, 0)).strftime(DATE_FORMAT)


def default_end() -> str:
    day = dt.date.today() + dt.timedelta(days=1)
    return dt.datetime.combine(day, dt.time(21, 0)).strftime(DATE_FORMAT)


def fmt_value(value: Any) -> str:
    if isinstance(value, dt.datetime):
        return value.strftime(DATE_FORMAT)
    return "" if value is None else str(value)


class FieldPanel(ttk.LabelFrame):
    """Панель полей: подпись + Entry или Combobox."""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        fields: Iterable[tuple[str, str, Optional[list[str]]]],
    ) -> None:
        super().__init__(master, text=title, padding=6)
        self.vars: dict[str, tk.StringVar] = {}
        self.widgets: dict[str, tk.Widget] = {}
        for row, (key, label, values) in enumerate(fields):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", pady=2)
            var = tk.StringVar()
            if values is not None:
                widget: tk.Widget = ttk.Combobox(
                    self, textvariable=var, values=values, width=24, state="normal"
                )
            else:
                widget = ttk.Entry(self, textvariable=var, width=27)
            widget.grid(row=row, column=1, sticky="we", padx=4, pady=2)
            self.vars[key] = var
            self.widgets[key] = widget
        self.columnconfigure(1, weight=1)

    def get(self) -> dict[str, str]:
        return {key: var.get().strip() for key, var in self.vars.items()}

    def set(self, data: dict[str, Any]) -> None:
        for key, var in self.vars.items():
            var.set(fmt_value(data.get(key)))

    def clear(self) -> None:
        for var in self.vars.values():
            var.set("")


def make_tree(
    parent: tk.Misc, columns: list[tuple[str, str, int]]
) -> tuple[ttk.Frame, ttk.Treeview]:
    """Таблица со скроллом: columns = (ключ, заголовок, ширина)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(
        frame, columns=[col[0] for col in columns], show="headings", height=12
    )
    for key, title, width in columns:
        tree.heading(key, text=title)
        tree.column(key, width=width, anchor="w", stretch=(key == title))
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return frame, tree


def fill_tree(
    tree: ttk.Treeview, rows: list[dict[str, Any]], keys: list[str]
) -> None:
    tree.delete(*tree.get_children())
    for row in rows:
        tree.insert("", "end", iid=str(row["id"]),
                    values=tuple(fmt_value(row[key]) for key in keys))


USER_COLUMNS = [
    ("id", "id", 50),
    ("email", "email", 200),
    ("first_name", "имя", 110),
    ("last_name", "фамилия", 120),
    ("role", "роль", 80),
    ("status", "статус", 90),
    ("created_at", "регистрация", 130),
]
USER_KEYS = [col[0] for col in USER_COLUMNS]


class UsersTab(ttk.Frame):
    """Вкладка пользователей: полный CRUD."""

    def __init__(self, master: tk.Misc, app: "BookingApp") -> None:
        super().__init__(master, padding=8)
        self.app = app
        self.form = FieldPanel(
            self,
            "Данные пользователя",
            [
                ("email", "Email", None),
                ("first_name", "Имя", None),
                ("last_name", "Фамилия", None),
                ("role", "Роль", ["user", "admin", "manager"]),
                ("status", "Статус", ["active", "blocked"]),
            ],
        )
        self.form.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        buttons = ttk.Frame(self)
        buttons.grid(row=1, column=0, sticky="w", pady=6)
        for label, handler in (
            ("Создать", self.on_create),
            ("Изменить", self.on_update),
            ("Удалить", self.on_delete),
            ("Очистить", self.form.clear),
            ("Обновить", self.refresh),
        ):
            ttk.Button(buttons, text=label, command=handler, width=12).pack(
                side="left", padx=3
            )
        container, self.tree = make_tree(self, USER_COLUMNS)
        container.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.columnconfigure(1, weight=1)
        self.refresh()

    def refresh(self) -> None:
        fill_tree(self.tree, backend.get_all_users(), USER_KEYS)

    def on_select(self, _event: object = None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        row = backend.get_user_by_id(int(selected[0]))
        if row:
            self.form.set(row)

    def on_create(self) -> None:
        data = self.form.get()
        if not data["email"] or not data["first_name"] or not data["last_name"]:
            self.app.warn("Заполнить поля", "Нужны email, имя и фамилия.")
            return
        try:
            user_id = backend.create_user(
                data["email"],
                data["first_name"],
                data["last_name"],
                data["role"] or "user",
                data["status"] or "active",
            )
        except psycopg2.Error as exc:
            self.app.error("База отклонила запись", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Создан пользователь #{user_id}")
        self.form.clear()

    def on_update(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать пользователя в таблице.")
            return
        data = self.form.get()
        changed = backend.update_user(
            int(selected[0]),
            email=data["email"] or None,
            first_name=data["first_name"] or None,
            last_name=data["last_name"] or None,
            role=data["role"] or None,
            status=data["status"] or None,
        )
        self.refresh()
        self.app.set_status(f"Изменено строк: {changed}")

    def on_delete(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать пользователя в таблице.")
            return
        user_id = int(selected[0])
        if not messagebox.askyesno("Удаление", f"Удалить пользователя #{user_id}?"):
            return
        try:
            deleted = backend.delete_user(user_id)
        except psycopg2.Error as exc:
            self.app.error("Не удалось удалить", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Удалено строк: {deleted}")


TABLE_COLUMNS = [
    ("id", "id", 50),
    ("number", "номер", 70),
    ("capacity", "мест", 60),
    ("location", "расположение", 140),
    ("status", "статус", 110),
    ("created_at", "создан", 130),
]
TABLE_KEYS = [col[0] for col in TABLE_COLUMNS]


class TablesTab(ttk.Frame):
    """Вкладка столиков: полный CRUD."""

    def __init__(self, master: tk.Misc, app: "BookingApp") -> None:
        super().__init__(master, padding=8)
        self.app = app
        self.form = FieldPanel(
            self,
            "Данные столика",
            [
                ("number", "Номер", None),
                ("capacity", "Мест", None),
                ("location", "Расположение", ["зал", "терраса", "веранда", "бар"]),
                ("status", "Статус", ["available", "busy", "closed"]),
            ],
        )
        self.form.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        buttons = ttk.Frame(self)
        buttons.grid(row=1, column=0, sticky="w", pady=6)
        for label, handler in (
            ("Создать", self.on_create),
            ("Изменить", self.on_update),
            ("Удалить", self.on_delete),
            ("Очистить", self.form.clear),
            ("Обновить", self.refresh),
        ):
            ttk.Button(buttons, text=label, command=handler, width=12).pack(
                side="left", padx=3
            )
        container, self.tree = make_tree(self, TABLE_COLUMNS)
        container.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.columnconfigure(1, weight=1)
        self.refresh()

    def refresh(self) -> None:
        fill_tree(self.tree, backend.get_all_tables(), TABLE_KEYS)

    def on_select(self, _event: object = None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        row = backend.get_table_by_id(int(selected[0]))
        if row:
            self.form.set(row)

    def on_create(self) -> None:
        data = self.form.get()
        try:
            table_id = backend.create_table(
                int(data["number"]),
                int(data["capacity"] or 1),
                data["location"] or "зал",
                data["status"] or "available",
            )
        except ValueError:
            self.app.warn("Проверить числа", "Номер и количество мест — целые числа.")
            return
        except psycopg2.Error as exc:
            self.app.error("База отклонила запись", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Создан столик #{table_id}")
        self.form.clear()

    def on_update(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать столик в таблице.")
            return
        data = self.form.get()
        changed = backend.update_table(
            int(selected[0]),
            number=int(data["number"]) if data["number"] else None,
            capacity=int(data["capacity"]) if data["capacity"] else None,
            location=data["location"] or None,
            status=data["status"] or None,
        )
        self.refresh()
        self.app.set_status(f"Изменено строк: {changed}")

    def on_delete(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать столик в таблице.")
            return
        table_id = int(selected[0])
        if not messagebox.askyesno("Удаление", f"Удалить столик #{table_id}?"):
            return
        try:
            deleted = backend.delete_table(table_id)
        except psycopg2.Error as exc:
            self.app.error("Не удалось удалить", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Удалено строк: {deleted}")


BOOKING_COLUMNS = [
    ("id", "id", 40),
    ("user_name", "гость", 130),
    ("table_number", "стол", 48),
    ("start_time", "начало", 120),
    ("end_time", "конец", 120),
    ("guests", "гостей", 60),
    ("status", "статус", 85),
]
BOOKING_KEYS = [col[0] for col in BOOKING_COLUMNS]


class BookingsTab(ttk.Frame):
    """Вкладка бронирований с кнопкой проверки доступности."""

    def __init__(self, master: tk.Misc, app: "BookingApp") -> None:
        super().__init__(master, padding=8)
        self.app = app
        self.user_map: dict[str, int] = {}
        self.table_map: dict[str, int] = {}
        self.form = FieldPanel(
            self,
            "Данные бронирования",
            [
                ("user", "Пользователь", []),
                ("table", "Столик", []),
                ("start_time", "Начало ДД.ММ.ГГГГ ЧЧ:ММ", None),
                ("end_time", "Конец ДД.ММ.ГГГГ ЧЧ:ММ", None),
                ("guests", "Гостей", ["1", "2", "3", "4", "5", "6"]),
                ("status", "Статус", ["confirmed", "cancelled"]),
            ],
        )
        self.form.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        buttons = ttk.Frame(self)
        buttons.grid(row=1, column=0, sticky="w", pady=6)
        for label, handler, width in (
            ("Проверить доступность", self.on_check, 22),
            ("Создать бронь", self.on_create, 16),
            ("Изменить", self.on_update, 12),
            ("Удалить", self.on_delete, 12),
            ("Обновить", self.refresh, 12),
        ):
            ttk.Button(buttons, text=label, command=handler, width=width).pack(
                side="left", padx=3
            )
        self.result_var = tk.StringVar(value="Доступность: не проверялась")
        ttk.Label(
            self, textvariable=self.result_var, relief="groove", anchor="w", padding=4
        ).grid(row=2, column=0, sticky="we", pady=(4, 0))
        container, self.tree = make_tree(self, BOOKING_COLUMNS)
        container.grid(row=0, column=1, rowspan=3, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.columnconfigure(1, weight=1)
        self.form.set(
            {
                "start_time": default_start(),
                "end_time": default_end(),
                "guests": "2",
                "status": "confirmed",
            }
        )
        self.refresh()

    # -------------------------------------------------------------- данные
    def refresh_choices(self) -> None:
        self.user_map = {
            f"{row['id']} — {row['first_name']} {row['last_name']}": row["id"]
            for row in backend.get_all_users()
        }
        self.table_map = {
            f"№{row['number']} · {row['capacity']} мест · {row['location']}": row["id"]
            for row in backend.get_all_tables()
        }
        self.form.widgets["user"].configure(values=list(self.user_map))
        self.form.widgets["table"].configure(values=list(self.table_map))

    def refresh(self) -> None:
        self.refresh_choices()
        fill_tree(self.tree, backend.get_all_bookings(), BOOKING_KEYS)

    def on_select(self, _event: object = None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        row = backend.get_booking_by_id(int(selected[0]))
        if not row:
            return
        user_label = next(
            (label for label, value in self.user_map.items() if value == row["user_id"]),
            "",
        )
        table_label = next(
            (label for label, value in self.table_map.items() if value == row["table_id"]),
            "",
        )
        self.form.set(
            {
                "user": user_label,
                "table": table_label,
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "guests": row["guests"],
                "status": row["status"],
            }
        )


    # ----------------------------------------------------------- действия
    def _ids(self) -> tuple[Optional[int], Optional[int]]:
        data = self.form.get()
        return self.user_map.get(data["user"]), self.table_map.get(data["table"])

    def on_check(self) -> tuple[bool, str]:
        """Кнопка «Проверить доступность»: спрашивает бэкенд о пересечении."""
        user_id, table_id = self._ids()
        if table_id is None:
            self.result_var.set("Доступность: сначала выбрать столик")
            return False, "выбрать столик"
        data = self.form.get()
        try:
            free, reason = backend.check_table_availability(
                table_id, data["start_time"], data["end_time"]
            )
        except ValueError as exc:
            self.result_var.set(f"Доступность: {exc}")
            return False, str(exc)
        prefix = "свободно" if free else "занято"
        self.result_var.set(f"Доступность: {prefix} — {reason}")
        self.app.set_status(f"Проверка доступности: {reason}")
        return free, reason

    def on_create(self) -> None:
        data = self.form.get()
        user_id, table_id = self._ids()
        if user_id is None or table_id is None:
            self.app.warn("Не выбраны связи", "Выбрать пользователя и столик.")
            return
        try:
            booking_id = backend.create_booking(
                user_id,
                table_id,
                data["start_time"],
                data["end_time"],
                int(data["guests"] or 1),
                data["status"] or "confirmed",
            )
        except backend.BookingConflict as exc:
            self.result_var.set(f"Доступность: занято — {exc}")
            self.app.warn("Пересечение броней", str(exc))
            return
        except (ValueError, psycopg2.Error) as exc:
            self.app.error("Не удалось создать бронь", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Создана бронь #{booking_id}")

    def on_update(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать бронь в таблице.")
            return
        data = self.form.get()
        user_id, table_id = self._ids()
        try:
            changed = backend.update_booking(
                int(selected[0]),
                user_id=user_id,
                table_id=table_id,
                start_time=data["start_time"] or None,
                end_time=data["end_time"] or None,
                guests=int(data["guests"]) if data["guests"] else None,
                status=data["status"] or None,
            )
        except backend.BookingConflict as exc:
            self.app.warn("Пересечение броней", str(exc))
            return
        except (ValueError, psycopg2.Error) as exc:
            self.app.error("Не удалось изменить бронь", str(exc).strip())
            return
        self.refresh()
        self.app.set_status(f"Изменено строк: {changed}")

    def on_delete(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.app.warn("Не выбрана запись", "Выбрать бронь в таблице.")
            return
        booking_id = int(selected[0])
        if not messagebox.askyesno("Удаление", f"Удалить бронь #{booking_id}?"):
            return
        deleted = backend.delete_booking(booking_id)
        self.refresh()
        self.app.set_status(f"Удалено строк: {deleted}")


class BookingApp(tk.Tk):
    """Главное окно: три вкладки и строка состояния."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Мини-система бронирования — кейс VPc07")
        self.geometry("1340x640")
        self.minsize(1120, 600)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        self.users_tab = UsersTab(notebook, self)
        self.tables_tab = TablesTab(notebook, self)
        self.bookings_tab = BookingsTab(notebook, self)
        notebook.add(self.users_tab, text="Пользователи")
        notebook.add(self.tables_tab, text="Столики")
        notebook.add(self.bookings_tab, text="Бронирования")
        self.notebook = notebook
        self.status_var = tk.StringVar(value="Подключение к базе booking установлено")
        ttk.Label(
            self, textvariable=self.status_var, relief="sunken", anchor="w", padding=4
        ).pack(fill="x", padx=8, pady=(0, 8))

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def warn(self, title: str, text: str) -> None:
        self.status_var.set(f"{title}: {text}")
        messagebox.showwarning(title, text)

    def error(self, title: str, text: str) -> None:
        self.status_var.set(f"{title}: {text}")
        messagebox.showerror(title, text)

    def refresh_all(self) -> None:
        for tab in (self.users_tab, self.tables_tab, self.bookings_tab):
            tab.refresh()


def main() -> int:
    try:
        app = BookingApp()
    except psycopg2.Error as exc:
        print("Не удалось открыть интерфейс: база недоступна.")
        print("Причина:", str(exc).strip())
        print("Возможные причины: неверные параметры в .env или база booking не создана")
        print("(её создаёт python build_db.py).")
        return 1
    except ValueError as exc:
        print("Ошибка данных при запуске:", exc)
        return 1
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
