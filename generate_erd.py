"""ER-диаграмма базы booking: users, tables, bookings.

Диаграмма строится по моделям проекта и сохраняется в erd.png.
Нужен пакет Pillow: pip install Pillow
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

from models import Booking, Table, User

FONT_PATHS = (
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
BOX_WIDTH = 300
ROW_HEIGHT = 24
TITLE_HEIGHT = 34


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def model_rows(model: type) -> list[str]:
    primary = getattr(model, "__primary_key__", "id")
    uniques = set(getattr(model, "__unique__", set()))
    foreign = getattr(model, "__foreign_keys__", {})
    rows = []
    for name in model.__dict__.get("__annotations__", {}):
        marks = []
        if name == primary:
            marks.append("PK")
        if name in uniques:
            marks.append("UQ")
        if name in foreign:
            marks.append("FK")
        suffix = f"  [{', '.join(marks)}]" if marks else ""
        rows.append(f"{name}{suffix}")
    return rows


def draw_box(draw: ImageDraw.ImageDraw, x: int, y: int, model: type) -> tuple[int, int]:
    font = load_font(15)
    title_font = load_font(17)
    rows = model_rows(model)
    height = TITLE_HEIGHT + ROW_HEIGHT * len(rows) + 8
    draw.rectangle([x, y, x + BOX_WIDTH, y + height], fill="#ffffff", outline="#1f3864", width=2)
    draw.rectangle([x, y, x + BOX_WIDTH, y + TITLE_HEIGHT], fill="#1f3864")
    draw.text((x + 10, y + 8), model.__table_name__, font=title_font, fill="#ffffff")
    for index, row in enumerate(rows):
        top = y + TITLE_HEIGHT + 6 + index * ROW_HEIGHT
        draw.text((x + 12, top), row, font=font, fill="#222222")
    return x + BOX_WIDTH, y + height // 2


def main() -> int:
    width, height = 1180, 780
    image = Image.new("RGB", (width, height), "#f7f9fc")
    draw = ImageDraw.Draw(image)
    title_font = load_font(20)
    font = load_font(15)
    draw.text((30, 18), "ER-диаграмма базы booking — кейс VPc07", font=title_font, fill="#1f3864")

    users_pos = (40, 90)
    tables_pos = (840, 90)
    bookings_pos = (430, 400)
    draw_box(draw, *users_pos, User)
    draw_box(draw, *tables_pos, Table)
    draw_box(draw, *bookings_pos, Booking)

    users_right = users_pos[0] + BOX_WIDTH
    users_bottom = users_pos[1] + TITLE_HEIGHT + ROW_HEIGHT * len(model_rows(User)) + 8
    tables_left = tables_pos[0]
    tables_bottom = tables_pos[1] + TITLE_HEIGHT + ROW_HEIGHT * len(model_rows(Table)) + 8
    bookings_top = bookings_pos[1]

    draw.line([users_right, users_bottom - 30, bookings_pos[0] + 60, bookings_top],
              fill="#7a1f1f", width=2)
    draw.text((users_right + 14, users_bottom - 8), "1 : N  user_id", font=font, fill="#7a1f1f")

    draw.line([tables_left, tables_bottom - 30, bookings_pos[0] + BOX_WIDTH - 40, bookings_top],
              fill="#1f6f3f", width=2)
    draw.text((bookings_pos[0] + BOX_WIDTH + 12, bookings_top - 40), "1 : N  table_id",
              font=font, fill="#1f6f3f")

    legend_top = height - 118
    draw.text(
        (40, legend_top),
        "users 1—N bookings N—1 tables: одна бронь принадлежит одному гостю и одному столику.",
        font=font,
        fill="#333333",
    )
    draw.text(
        (40, legend_top + 26),
        "Бронь хранит интервал start_time — end_time, на bookings действует ограничение",
        font=font,
        fill="#333333",
    )
    draw.text(
        (40, legend_top + 52),
        "EXCLUDE USING gist (table_id WITH =, tsrange(start_time, end_time) WITH &&).",
        font=font,
        fill="#333333",
    )
    draw.text(
        (40, legend_top + 84),
        "Диаграмма построена скриптом generate_erd.py по атрибутам моделей models/*.py.",
        font=font,
        fill="#555555",
    )
    image.save("erd.png")
    print("erd.png сохранён")
    return 0



if __name__ == "__main__":
    raise SystemExit(main())
