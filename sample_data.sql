-- Przykładowe odczyty do lokalnego testowania API.
-- Uruchom po schema.sql (schema.sql czyści tabelę; ten plik tylko dodaje wiersze).
-- Każde uruchomienie doda kolejne wiersze — do czystego stanu wróć przez schema.sql.

INSERT INTO `RainReadings` (`sensorid`, `Millimeters`, `DeviceTimestamp`, `CreatedAt`) VALUES
    ('sensor1', 0.4,  '2026-11-29 08:00:00', '2026-11-29 08:00:05'),
    ('sensor1', 1.2,  '2026-11-29 09:00:00', '2026-11-29 09:00:05'),
    ('sensor1', 2.5,  '2026-11-29 10:00:00', '2026-11-29 10:00:05'),
    ('sensor2', 1.0,  '2026-11-29 10:00:00', '2026-11-29 10:00:06'),
    ('sensor2', 3.3,  '2026-11-29 11:00:00', '2026-11-29 11:00:05'),
    ('sensor1', 0.8,  '2026-11-29 14:00:00', '2026-11-29 14:00:05'),
    ('sensor2', 0.2,  '2026-11-29 16:00:00', '2026-11-29 16:00:05'),
    ('sensor1', 5.0,  '2026-11-28 23:00:00', '2026-11-28 23:00:05'),
    ('sensor2', 12.4, '2026-10-15 12:00:00', '2026-10-15 12:00:05'),
    ('sensor1', 7.1,  '2026-01-05 06:00:00', '2026-01-05 06:00:05');
