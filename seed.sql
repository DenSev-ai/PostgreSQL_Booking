-- Тестовые данные кейса: 3 пользователя, 3 столика, 2 брони.
-- Даты брони берутся на завтра, чтобы интервалы были в будущем.

INSERT INTO users (email, first_name, last_name, role, status) VALUES
    ('anna@example.com',  'Анна',  'Иванова',  'user',  'active'),
    ('boris@example.com', 'Борис', 'Петров',   'user',  'active'),
    ('vera@example.com',  'Вера',  'Соколова', 'admin', 'active');

INSERT INTO tables (number, capacity, location, status) VALUES
    (1, 2, 'зал',     'available'),
    (2, 4, 'зал',     'available'),
    (3, 6, 'терраса', 'available');

INSERT INTO bookings (user_id, table_id, start_time, end_time, guests) VALUES
    (1, 1, CURRENT_DATE + INTERVAL '1 day 17 hours', CURRENT_DATE + INTERVAL '1 day 19 hours', 2),
    (2, 2, CURRENT_DATE + INTERVAL '1 day 18 hours', CURRENT_DATE + INTERVAL '1 day 20 hours', 4);
