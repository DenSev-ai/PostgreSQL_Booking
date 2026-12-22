-- Пункт 2 ДЗ: полный CRUD по трём моделям теми же запросами,
-- которые выполняет backend.py (только здесь — руками, для pgAdmin).

-- Create: пользователь, столик, бронь
INSERT INTO users (email, first_name, last_name, role, status)
VALUES ('manual@example.com', 'Ручной', 'Тест', 'user', 'active')
RETURNING id, created_at;

INSERT INTO tables (number, capacity, location, status)
VALUES (99, 2, 'зал', 'available')
RETURNING id;

INSERT INTO bookings (user_id, table_id, start_time, end_time, guests)
VALUES ((SELECT id FROM users WHERE email = 'manual@example.com'),
        (SELECT id FROM tables WHERE number = 99),
        CURRENT_DATE + INTERVAL '2 days 12 hours',
        CURRENT_DATE + INTERVAL '2 days 14 hours',
        2)
RETURNING id;

-- Read
SELECT * FROM users ORDER BY id;
SELECT * FROM tables ORDER BY id;
SELECT * FROM bookings ORDER BY id;

-- Update
UPDATE users SET role = 'manager' WHERE email = 'manual@example.com';
UPDATE tables SET capacity = 3 WHERE number = 99;
UPDATE bookings SET guests = 3
WHERE table_id = (SELECT id FROM tables WHERE number = 99);

-- Delete (сначала бронь, потом столик и пользователь)
DELETE FROM bookings WHERE table_id = (SELECT id FROM tables WHERE number = 99);
DELETE FROM tables WHERE number = 99;
DELETE FROM users WHERE email = 'manual@example.com';
