-- Пункт 5 ДЗ: отчёты и сводки по данным кейса.

-- Список броней с именем гостя и номером столика
SELECT b.id,
       u.first_name || ' ' || u.last_name AS guest,
       u.email,
       t.number AS table_number,
       t.location,
       b.start_time,
       b.end_time,
       b.guests,
       b.status
FROM bookings b
JOIN users u ON u.id = b.user_id
JOIN tables t ON t.id = b.table_id
ORDER BY b.start_time, b.id;

-- Сводка по столикам: сколько броней и сколько гостей всего
SELECT t.number,
       t.capacity,
       t.location,
       COUNT(b.id) AS bookings_count,
       COALESCE(SUM(b.guests), 0) AS guests_total
FROM tables t
LEFT JOIN bookings b ON b.table_id = t.id
GROUP BY t.id, t.number, t.capacity, t.location
ORDER BY t.number;

-- Свободные столики на завтра в 19:00–21:00
SELECT t.number, t.capacity, t.location
FROM tables t
WHERE t.status = 'available'
  AND NOT EXISTS (
      SELECT 1
      FROM bookings b
      WHERE b.table_id = t.id
        AND b.status <> 'cancelled'
        AND b.start_time < CURRENT_DATE + INTERVAL '1 day 21 hours'
        AND b.end_time   > CURRENT_DATE + INTERVAL '1 day 19 hours'
  )
ORDER BY t.number;

-- Загрузка пользователей: сколько броней сделал каждый
SELECT u.id,
       u.first_name || ' ' || u.last_name AS guest,
       COUNT(b.id) AS bookings_count
FROM users u
LEFT JOIN bookings b ON b.user_id = u.id
GROUP BY u.id, guest
ORDER BY bookings_count DESC, u.id;
