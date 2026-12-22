-- Пункт 1 ДЗ: таблицы кейса VPc07 в том виде, в котором их создаёт
-- PostgresSQLDriver.create_table_from_model по моделям models/*.py.
-- Выполняется в pgAdmin (Query Tool) или через DBeaver.

CREATE TABLE IF NOT EXISTS users (
    id         SERIAL PRIMARY KEY,
    email      TEXT NOT NULL UNIQUE,
    first_name TEXT NOT NULL,
    last_name  TEXT NOT NULL,
    role       TEXT NOT NULL DEFAULT 'user',
    status     TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tables (
    id         SERIAL PRIMARY KEY,
    number     INTEGER NOT NULL UNIQUE,
    capacity   INTEGER NOT NULL,
    location   TEXT NOT NULL DEFAULT 'зал',
    status     TEXT NOT NULL DEFAULT 'available',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT tables_capacity_check CHECK (capacity > 0)
);

CREATE TABLE IF NOT EXISTS bookings (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id),
    table_id   INTEGER NOT NULL REFERENCES tables (id),
    start_time TIMESTAMP NOT NULL,
    end_time   TIMESTAMP NOT NULL,
    guests     INTEGER NOT NULL DEFAULT 1,
    status     TEXT NOT NULL DEFAULT 'confirmed',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT bookings_guests_check CHECK (guests > 0),
    CONSTRAINT bookings_interval_check CHECK (end_time > start_time)
);

-- Защита от пересекающихся броней по одному столику на уровне базы.
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE bookings
    ADD CONSTRAINT bookings_no_overlap
    EXCLUDE USING gist (table_id WITH =, tsrange(start_time, end_time) WITH &&);
