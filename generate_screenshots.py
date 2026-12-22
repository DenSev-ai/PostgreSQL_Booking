"""Генерация скриншотов для сдачи кейса VPc07.

Что создаётся в папке screenshots:
    01_schema.png              — таблицы и колонки из information_schema;
    02_bookings.png            — список бронирований с именами гостей;
    03_gui_check_availability  — снимок окна tkinter с результатом проверки;
    04_db_guard.png            — текст ошибки базы при попытке пересечения.

Скриншоты делаются из живых данных базы, а не рисуются вручную.
Нужен пакет Pillow: pip install Pillow
"""

from __future__ import annotations

import datetime as dt
import os

from PIL import Image, ImageDraw, ImageFont

import backend

SHOT_DIR = "screenshots"
FONT_PATHS = (
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
HIDE_COLUMNS = {"column_default", "is_nullable"}


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_table(
    path: str,
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[str]],
    widths: list[int],
    footer: str = "",
) -> str:
    """Нарисовать таблицу результатов в стиле окна pgAdmin."""
    font = load_font(15)
    title_font = load_font(18)
    pad, row_height, header_height = 18, 26, 34
    width = pad * 2 + sum(widths)
    top_offset = 46 + 24
    height = (
        pad * 2 + top_offset + header_height + row_height * len(rows)
        + (36 if footer else 0)
    )
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, 46], fill="#1f3864")
    draw.text((pad, 12), title, font=title_font, fill="#ffffff")
    draw.text((pad, 54), subtitle, font=font, fill="#444444")

    top = pad + top_offset

    x = pad
    draw.rectangle([pad, top, width - pad, top + header_height], fill="#dbe5f1")
    for index, header in enumerate(headers):
        draw.text((x + 6, top + 8), header, font=font, fill="#1f3864")
        x += widths[index]
    y = top + header_height
    for row_index, row in enumerate(rows):
        if row_index % 2:
            draw.rectangle([pad, y, width - pad, y + row_height], fill="#f4f7fb")
        x = pad
        for index, value in enumerate(row):
            draw.text((x + 6, y + 5), str(value), font=font, fill="#222222")
            x += widths[index]
        y += row_height
    draw.line([pad, top, pad, y], fill="#9fb2cc")
    draw.line([width - pad, top, width - pad, y], fill="#9fb2cc")
    draw.line([pad, y, width - pad, y], fill="#9fb2cc")
    if footer:
        draw.text((pad, y + 10), footer, font=font, fill="#555555")
    image.save(path)
    return path


def shot_schema() -> str:
    rows: list[list[str]] = []
    short_types = {
        "timestamp without time zone": "timestamp",
        "character varying": "varchar",
        "double precision": "double",
    }
    with backend.PostgresSQLDriver() as db:
        for table in ("users", "tables", "bookings"):
            for column in db.table_columns(table):
                default = str(column["column_default"] or "")
                if default.startswith("nextval("):
                    default = "nextval(serial)"
                default = default.replace("::text", "")[:24]
                rows.append(
                    [
                        table,
                        column["column_name"],
                        short_types.get(column["data_type"], column["data_type"]),
                        "NULL" if column["is_nullable"] == "YES" else "NOT NULL",
                        default,
                    ]
                )
    return render_table(
        os.path.join(SHOT_DIR, "01_schema.png"),
        "Схема базы booking — таблицы users, tables, bookings",
        "information_schema.columns, база booking на PostgreSQL 18.7 (Neon)",
        ["таблица", "колонка", "тип", "NULL", "по умолчанию"],
        rows,
        [90, 150, 190, 90, 180],
        "Таблицы созданы драйвером create_table_from_model по моделям models/*.py",
    )



def shot_bookings() -> str:
    rows = []
    for row in backend.get_all_bookings():
        rows.append(
            [
                row["id"],
                row["user_name"],
                row["table_number"],
                row["start_time"].strftime("%d.%m.%Y %H:%M"),
                row["end_time"].strftime("%H:%M"),
                row["guests"],
                row["status"],
            ]
        )
    return render_table(
        os.path.join(SHOT_DIR, "02_bookings.png"),
        "Список бронирований — bookings JOIN users JOIN tables",
        f"backend.get_all_bookings(), строк: {len(rows)}",
        ["id", "гость", "стол", "начало", "конец", "гостей", "статус"],
        rows,
        [60, 220, 70, 160, 90, 80, 120],
        "Связи видны по user_id и table_id, имена и номера столов подтянуты JOIN-ом",
    )


def shot_text(path: str, title: str, subtitle: str, lines: list[str]) -> str:
    """Изображение с текстом (например, сообщением об ошибке базы)."""
    font = load_font(15)
    title_font = load_font(18)
    pad = 18
    line_height = 24
    width = 900
    height = pad * 2 + 66 + line_height * len(lines)
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, 46], fill="#7a1f1f")
    draw.text((pad, 12), title, font=title_font, fill="#ffffff")
    draw.text((pad, 54), subtitle, font=font, fill="#444444")
    y = pad + 46
    for line in lines:
        draw.text((pad, y), line, font=font, fill="#222222")
        y += line_height
    image.save(path)
    return path


def shot_gui() -> str:
    """Снимок окна tkinter с нажатой кнопкой «Проверить доступность»."""
    import ctypes
    import time

    from PIL import ImageGrab

    # Без этого при масштабе экрана 125 % координаты окна и ImageGrab расходятся.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001 - на старых системах вызов недоступен
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass

    import app as gui


    window = gui.BookingApp()
    window.update()
    window.notebook.select(window.bookings_tab)
    tab = window.bookings_tab
    bookings = backend.get_all_bookings()
    if not bookings:
        window.destroy()
        raise RuntimeError("нет броней для демонстрации проверки")
    booking = bookings[0]
    user_label = next(
        label for label, value in tab.user_map.items() if value == booking["user_id"]
    )
    table_label = next(
        label for label, value in tab.table_map.items() if value == booking["table_id"]
    )
    tab.form.vars["user"].set(user_label)
    tab.form.vars["table"].set(table_label)
    tab.form.vars["start_time"].set(
        (booking["start_time"] + dt.timedelta(minutes=30)).strftime(gui.DATE_FORMAT)
    )
    tab.form.vars["end_time"].set(
        (booking["end_time"] + dt.timedelta(hours=1)).strftime(gui.DATE_FORMAT)
    )
    window.update()
    tab.on_check()
    window.update()
    window.deiconify()
    window.lift()
    window.attributes("-topmost", True)
    window.update()
    time.sleep(1.0)
    left, top = window.winfo_rootx(), window.winfo_rooty()
    right = left + window.winfo_width()
    bottom = top + window.winfo_height()
    path = os.path.join(SHOT_DIR, "03_gui_check_availability.png")
    image = ImageGrab.grab(bbox=(left, top, right, bottom))
    image.save(path)
    window.destroy()
    return path


def shot_db_guard() -> str:
    """Показать, что прямой INSERT пересечения отклоняет сама база."""
    from psycopg2 import errors as pg_errors

    from postgres_driver import PostgresSQLDriver

    bookings = backend.get_all_bookings()
    users = backend.get_all_users()
    tables = backend.get_all_tables()
    booking = bookings[0]
    start = booking["start_time"] + dt.timedelta(minutes=30)
    end = booking["end_time"] + dt.timedelta(hours=1)
    query = (
        "INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)\n"
        f"VALUES ({users[2]['id']}, {tables[0]['id']}, "
        f"TIMESTAMP '{start:%Y-%m-%d %H:%M}', TIMESTAMP '{end:%Y-%m-%d %H:%M}', 2);"
    )
    lines = ["Прямой INSERT в обход бэкенда:", query, ""]
    with PostgresSQLDriver() as db:
        try:
            db.execute(
                "INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)"
                " VALUES (%s, %s, %s, %s, 2);",
                (users[2]["id"], tables[0]["id"], start, end),
            )
            lines.append("Вставка прошла — ограничение не сработало")
        except pg_errors.ExclusionViolation as exc:
            lines.append("Ответ базы:")
            lines.extend(str(exc).strip().splitlines())
            lines.append("")
            lines.append(f"Ограничение: {exc.diag.constraint_name}")
    return shot_text(
        os.path.join(SHOT_DIR, "04_db_guard.png"),
        "Защита от пересечений на уровне базы",
        "EXCLUDE USING gist (table_id WITH =, tsrange(start_time, end_time) WITH &&)",
        lines,
    )


def main() -> int:
    os.makedirs(SHOT_DIR, exist_ok=True)
    print("схема:", shot_schema())
    print("брони:", shot_bookings())
    print("ограничение базы:", shot_db_guard())
    try:
        print("GUI:", shot_gui())
    except Exception as exc:  # noqa: BLE001 - снимок окна может не получиться
        print("GUI-скриншот не сделан:", type(exc).__name__, exc)
        print("Причина: окно tkinter должно быть на экране, ImageGrab работает")
        print("только в интерактивной сессии Windows.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
