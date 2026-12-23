# ДЗ урока VPc07 — кейс «мини-система бронирования»

Домашнее задание урока VPc07 (<https://university.zerocoder.ru/pl/teach/control/lesson/view?id=349871441>)
выполнено по **среднему уровню**, он включает требования базового. В проекте три сущности —
`User`, `Table` и `Booking`, драйвер Postgres с автосозданием таблиц по моделям, полный CRUD,
проверка доступности столика с запретом пересекающихся броней и интерфейс на tkinter
с кнопкой «Проверить доступность». Сверх задания в базу добавлено ограничение
`bookings_no_overlap`, поэтому пересечение отклоняет не только бэкенд, но и сам PostgreSQL.

## Что сделано

- три сущности кейса описаны классами в `models/` — `user.py`, `tables.py`, `booking.py`;
- драйвер из урока VPc06 доработан методом `create_table_from_model`, который собирает
  `CREATE TABLE IF NOT EXISTS` по аннотациям модели, плюс обёртки `select`, `insert`,
  `update`, `delete`, чтобы бэкенд не писал SQL руками;
- подключение к облачной базе идёт по `DATABASE_URL` из `.env`, база `booking` и таблицы
  `users`, `tables`, `bookings` созданы на сервере, имена и типы колонок совпадают с полями
  моделей;
- бэкенд `backend.py` закрывает полный CRUD по трём моделям и содержит
  `check_table_availability` с запретом пересечений по одному столику;
- ограничение `bookings_no_overlap` (`EXCLUDE USING gist` и `btree_gist`) работает вторым
  рубежом защиты на стороне базы;
- интерфейс `app.py` на tkinter даёт три вкладки, формы, списки и кнопку
  «Проверить доступность»;
- три обязательных скриншота сняты человеком вручную в веб-консоли Neon и окне
  приложения; генератор скриншотов в проект не входит;
- база наполнена демо-данными (3 пользователя, 3 столика, 2 брони), самопроверка проходит
  12 из 12 пунктов.

## Стек по факту прогона

- Python 3.12.10
- PostgreSQL 18.7, облачная база Neon, сервер `aarch64-unknown-linux-gnu`
- `psycopg2-binary` 2.9.13 — драйвер PostgreSQL
- `python-dotenv` — параметры подключения из `.env`
- `tkinter` 8.6 — графический интерфейс, входит в Python
- `Pillow` 13 — построение ER-диаграммы скриптом `generate_erd.py`

## Структура проекта

```
.
├── main.py                  # прогон пунктов кейса в консоли
├── backend.py               # CRUD по трём моделям и проверка доступности
├── postgres_driver.py       # соединение, DDL по моделям, обёртки CRUD
├── models/
│   ├── __init__.py          # экспорт User, Table, Booking
│   ├── user.py              # модель пользователя
│   ├── tables.py            # модель столика
│   └── booking.py           # модель бронирования с внешними ключами
├── app.py                   # интерфейс tkinter, три вкладки и проверка доступности
├── build_db.py              # база booking, таблицы и демо-данные, флаг --reset
├── checks.py                # самопроверка по критериям зачёта
├── schema.sql               # DDL для ручного варианта в pgAdmin / DBeaver
├── seed.sql                 # демо-данные для ручной вставки
├── sql/
│   ├── 01_create_tables.sql # таблицы и ограничение пересечений
│   ├── 02_seed.sql          # 3 пользователя, 3 столика, 2 брони
│   ├── 03_crud.sql          # CRUD чистыми запросами
│   ├── 04_check_availability.sql # проверка занятости и отказ базы
│   └── 05_reports.sql       # JOIN-отчёты и свободные столики
├── generate_erd.py          # ER-диаграмма по моделям
├── docs/
│   ├── console_output.txt   # вывод прогона main.py
│   ├── console_output_repeat.txt # повторный прогон без дублей
│   └── checks_output.txt    # вывод checks.py
├── screenshots/             # три скриншота, снятые человеком вручную
├── erd.png                  # ER-диаграмма базы booking
├── requirements.txt
├── .env.example             # образец параметров подключения без секретов
├── .env                     # рабочие параметры, файл в .gitignore
└── .gitignore
```

## Порядок запуска

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # в .env записана строка DATABASE_URL

python build_db.py               # база booking, таблицы по моделям, демо-данные
python main.py                   # прогон всех пунктов кейса
python checks.py                 # самопроверка по критериям
python app.py                    # графический интерфейс

python build_db.py --reset       # очистить данные и наполнить заново
python generate_erd.py           # перестроить ER-диаграмму
```

## Подключение к базе

Локального сервера Postgres на машине нет, поэтому вместо pgAdmin из урока я взял
бесплатную облачную базу Neon. Регистрация прошла через GitHub, проект создан в регионе
`eu-central-1`, готовая строка подключения скопирована в `.env`.

```
DATABASE_URL=postgresql://neondb_owner:****@ep-empty-sun-bhwck364-pooler.c-10.eu-central-1.aws.neon.tech/neondb?sslmode=require
BOOKING_DB_NAME=booking
```

Параметр `BOOKING_DB_NAME` нужен потому, что сервис выдаёт строку на служебную базу
`neondb`, а кейс требует отдельную базу `booking`. Драйвер подменяет имя базы в строке
подключения, остальные параметры остаются сервисными. Саму базу `booking` создаёт
`build_db.py` запросом `CREATE DATABASE`, если её ещё нет. Файл `.env` лежит в
`.gitignore`, в репозитории остаётся только `.env.example` без значений.

## Чем закрыт каждый пункт задания

| Требование задания | Что сделано | Что получено |
| --- | --- | --- |
| Базовый уровень, подключение через `.env` и автосоздание таблиц для `User`, `Table`, `Booking` | `PostgresSQLDriver.create_table_from_model` вместе с `_generate_create_table_sql` и `_python_type_to_postgres` в `postgres_driver.py`, вызов из `backend.create_tables()` | в первом прогоне таблицы `users`, `tables`, `bookings` созданы, во втором — «уже была» |
| Базовый уровень, минимум `create_user`, `create_table`, `create_booking`, `get_all_bookings` | `backend.py` | записи создаются, брони читаются JOIN-ом с именами гостей и номерами столов |
| Базовый уровень, ≥3 пользователей, ≥3 столов, ≥2 броней и видимость в pgAdmin | `backend.seed_demo_data()`, `screenshots/01_schema.png`, `screenshots/02_bookings.png` | `users=3, tables=3, bookings=2` |
| Средний уровень, полный CRUD по трём моделям | функции `create_*`, `get_*`, `get_*_by_id`, `update_*`, `delete_*` для `users`, `tables`, `bookings` | каждая операция проверена в `main.py` и `checks.py` |
| Средний уровень, `check_table_availability` с запретом пересечений по столу | SQL с условием `start_time < новый_конец AND end_time > новое_начало` и статусом `<> 'cancelled'` | 18:00–20:00 занято, 19:00–21:00 свободно (стык), 12:00–14:00 свободно |
| Средний уровень, GUI на tkinter с кнопкой «Проверить доступность» | `app.py` с вкладками «Пользователи», «Столики», «Бронирования» | `screenshots/03_gui_check_availability.png`, окно с результатом проверки |
| Формат сдачи, файлы `postgres_driver.py`, `backend.py`, `models/*.py`, `app.py`, `requirements.txt`, `.env.example`, `README.md` | всё перечисленное в репозитории | файлы на месте, `.env` в репозиторий не попал |
| Формат сдачи, 3 скриншота (таблицы, брони, GUI с проверкой доступности) | все три кадра сняты человеком вручную: схема и брони — в веб-консоли Neon, окно приложения — в GUI; генератор скриншотов из проекта удалён | ровно три файла: `01_schema.png`, `02_bookings.png`, `03_gui_check_availability.png` |
| Сверх задания, защита от пересечений на уровне базы | `ensure_no_overlap_constraint` с `btree_gist` и `EXCLUDE USING gist` | прямой `INSERT` в обход бэкенда отклонён ограничением `bookings_no_overlap` |

## Результаты прогона

Дата прогона — 22.12.2026, команда `python main.py`. Полный вывод я сохранил в
`docs/console_output.txt`.

```
Подключение установлено: postgresql://***:***@ep-empty-sun-bhwck364-pooler.c-10.eu-central-1.aws.neon.tech/booking?sslmode=require&channel_binding=require
Сервер: PostgreSQL 18.7 (70668ff2) on aarch64-unknown-linux-gnu
База: booking

Автосоздание таблиц по моделям:
  users      уже была
  tables     уже была
  bookings   уже была
  защита от пересечений: ограничение bookings_no_overlap уже стоит

Данные уже есть — наполнение пропущено (users=3, tables=3, bookings=2).
```

| Факт | Значение |
| --- | --- |
| База кейса | `booking` на PostgreSQL 18.7, Neon, `aarch64-unknown-linux-gnu` |
| Таблицы | `users`, `tables`, `bookings`, созданы по моделям, 21 колонка |
| Ограничения | `users.email UNIQUE`, `tables.number UNIQUE`, 2 внешних ключа, 3 `CHECK`, `bookings_no_overlap` |
| Демо-данные | 3 пользователя, 3 столика, 2 брони |
| Занятое время 18:00–20:00 | отказ — `столик №1 занят: бронь #1 23.12.2026 17:00–19:00` |
| Стык интервалов 19:00–21:00 | `свободно`, интервал 17:00–19:00 не считается пересечением |
| Пересечение через бэкенд | `BookingConflict` |
| Прямой `INSERT` пересечения | `база отклонила вставку` с именем ограничения `bookings_no_overlap` |
| Повторный прогон `main.py` | `Данные уже есть — наполнение пропущено`, строки 3/3/2, дублей нет |
| Самопроверка `checks.py` | `Итог: успешно 12 из 12, провалов 0` |

## Выводы по PostgreSQL и psycopg2

1. **DDL по аннотациям моделей.** Файлы моделей начинаются с `from __future__ import annotations`,
   поэтому `__annotations__` отдаёт строки (`'str'`, `'Optional[int]'`), а не типы. Перевести
   их в реальные типы получилось через `typing.get_type_hints`, иначе драйвер не может
   выбрать тип колонки.
2. **Границы интервалов.** `tsrange` по умолчанию даёт полуинтервал `[)`, поэтому брони
   `17:00–19:00` и `19:00–21:00` не пересекаются, а условие проверки доступности выглядит
   как `start_time < новый_конец AND end_time > новое_начало`. Обычное `BETWEEN` дало бы
   ложное пересечение на стыке.
3. **`INSERT ... RETURNING` и транзакции.** Если читать `RETURNING *` обычным курсором без
   `with conn:`, строка не коммитится и откатывается при закрытии соединения. Коммит нужен
   в том же блоке, где выполняется вставка.
4. **Идемпотентность.** Повторный запуск не ломает данные благодаря `CREATE TABLE IF NOT EXISTS`,
   проверке `to_regclass('public.users')` перед созданием и `SELECT COUNT(*)` перед
   наполнением. Второй прогон печатает «Данные уже есть».
5. **`EXCLUDE USING gist` требует `btree_gist`.** Ограничение
   `EXCLUDE USING gist (table_id WITH =, tsrange(start_time, end_time) WITH &&)` ловит
   пересечения даже при прямом `INSERT` из pgAdmin, то есть работает независимо от кода.
6. **Имя `tables`.** Таблица называется `tables`, как в уроке, поэтому все идентификаторы
   в запросах собираются через `psycopg2.sql.Identifier` и подставляются в кавычках.
   Так имя не конфликтует со служебными представлениями `information_schema`.

## Что сдаётся

Кроме кода в репозиторий я положил доказательства прогона. Все скриншоты в
`screenshots/` сняты человеком вручную; автоматическая генерация, дорисовка и
подмена скриншотов не допускаются, лишних снимков в проекте нет.

| Артефакт | Зачем |
| --- | --- |
| `main.py`, `backend.py`, `postgres_driver.py`, `models/*.py`, `app.py` | код кейса, то есть драйвер, бэкенд, модели и интерфейс |
| `build_db.py` | база и таблицы воспроизводятся одной командой, `--reset` очищает данные |
| `checks.py` | самопроверка по критериям зачёта, 12 проверок |
| `sql/*.sql`, `schema.sql`, `seed.sql` | каждый пункт задания отдельным чистым SQL для pgAdmin и DBeaver |
| `docs/console_output.txt`, `docs/console_output_repeat.txt`, `docs/checks_output.txt` | фактический вывод прогонов без запуска кода |
| `screenshots/01_schema.png` | схема базы booking: список таблиц и структура `bookings`, снято вручную в Neon |
| `screenshots/02_bookings.png` | две брони из `bookings` на вкладке Data, снято вручную в Neon |
| `screenshots/03_gui_check_availability.png` | окно tkinter с результатом проверки доступности «занято», снято вручную |
| `erd.png` | ER-диаграмма, построенная скриптом `generate_erd.py` |

## Публикация

Проект лежит в репозитории <https://github.com/DenSev-ai/PostgreSQL_Booking>, ветка `main`.

```powershell
git init -b main
git add .
git commit -m "DZ VPc07: booking mini-system on PostgreSQL"
git remote add origin https://github.com/DenSev-ai/PostgreSQL_Booking.git
git push -u origin main
```

Файла `.env` в репозитории нет, в `.gitignore` перечислены `.env`, `venv/` и `__pycache__/`.
