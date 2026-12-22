-- Пункт 4 ДЗ: check_table_availability — запрет пересекающихся броней
-- по одному столику. Здесь та же логика, что в backend.py, но чистым SQL.

-- 1. Занятые интервалы по конкретному столику
SELECT b.id, b.start_time, b.end_time, b.guests, b.status
FROM bookings b
WHERE b.table_id = 1
  AND b.status <> 'cancelled'
ORDER BY b.start_time;

-- 2. Проверка интервала 18:00–20:00 (пересечение с 17:00–19:00) -> строка найдётся
SELECT b.id AS busy_booking,
       b.start_time,
       b.end_time
FROM bookings b
WHERE b.table_id = 1
  AND b.status <> 'cancelled'
  AND b.start_time < TIMESTAMP '2026-12-23 20:00'
  AND b.end_time   > TIMESTAMP '2026-12-23 18:00';

-- 3. Проверка интервала 19:00–21:00 (стык, пересечения нет) -> пусто
SELECT b.id AS busy_booking
FROM bookings b
WHERE b.table_id = 1
  AND b.status <> 'cancelled'
  AND b.start_time < TIMESTAMP '2026-12-23 21:00'
  AND b.end_time   > TIMESTAMP '2026-12-23 19:00';

-- 4. Пересечение, вставленное в обход бэкенда, отклоняет сама база:
--    ERROR: conflicting key value violates exclusion constraint "bookings_no_overlap"
INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)
VALUES (1, 1, TIMESTAMP '2026-12-23 18:00', TIMESTAMP '2026-12-23 20:00', 2);

-- 5. Ограничение в каталоге
SELECT conname, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conname = 'bookings_no_overlap';
