# RainGauge API

API odtwarzające endpointy oryginalnego RainGaugeServer, napisane w FastAPI. **Nie zawiera dashboardu** — tylko `POST /api/device/upload`, `GET /api/device/logs`, `GET /api/device/chart` i kolejka komend czyszczenia.

## Konfiguracja

Ustaw `DATABASE_URL` na zewnętrzną bazę MariaDB (przykład w `.env.example`):

```
DATABASE_URL=mysql+pymysql://user:password@host:3306/RainDB
```

Aplikacja nie tworzy schematu przy starcie. Najpierw przygotuj bazę, uruchamiając `schema.sql`:

```bash
mariadb -h <host> -u <user> -p <database> < schema.sql
```

**Uwaga:** `schema.sql` zawiera `DROP TABLE IF EXISTS RainReadings` i bezpowrotnie kasuje istniejące odczyty. Uruchom go tylko na intencjonalnej bazie.

## Uruchomienie

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Swagger: `http://localhost:8080/docs`, OpenAPI: `http://localhost:8080/openapi.json`.

## Endpointy

| Metoda | Ścieżka | Opis |
| --- | --- | --- |
| `POST` | `/api/device/upload` | Zapis odczytu: `millimeters`, `deviceTimestamp`, `sensorid` (np. `sensor1`). |
| `GET` | `/api/device/logs` | 20 ostatnich odczytów, wraz z `sensorid`. |
| `GET` | `/api/device/chart` | Agregacja `day`/`month`/`year` z `year`, `month`, `day`. |
| `POST` | `/api/device/trigger-clean` | Ustawia oczekujące polecenie czyszczenia (`409` jeśli już oczekuje). |
| `POST` | `/api/device/cancel-clean` | Anuluje oczekujące polecenie. |
| `GET` | `/api/device/clean-status` | Status polecenia (`isPending`). |
| `GET` | `/api/device/commands` | Zwraca `cleanNow` i **resetuje** flagę. |

Flaga czyszczenia jest w pamięci procesu — nie jest zapisywana w bazie i znika po restarcie.

## Testy

```bash
.venv/bin/python -m pytest -v
```

Testy używają SQLite w pamięci, więc nie wymagają zewnętrznej bazy.
