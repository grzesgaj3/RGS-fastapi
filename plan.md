# RainGaugeServer API (FastAPI) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Odtworzyć wyłącznie API oryginalnego RainGaugeServer w FastAPI, zapisujące odczyty do zewnętrznej bazy MariaDB w ustalonym schemacie rozszerzonym o `sensorid`.

**Architecture:** FastAPI z routerem `/api/device`, SQLAlchemy 2.x w trybie sync przez PyMySQL do zewnętrznej MariaDB. Aplikacja nie tworzy schematu (robi to `schema.sql`); testy używają SQLite w pamięci przez ten sam model ORM. Stan kolejki czyszczenia pozostaje w pamięci procesu, tak jak w oryginale.

**Tech Stack:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x, PyMySQL, MariaDB 10.11, pytest, httpx.

**Spec:** ten plik — sekcje `Kontekst i decyzje` oraz `Global Constraints`. Osobny dokument designu nie istnieje.

## Kontekst i decyzje

- Odtwarzamy **tylko API**. Nie odtwarzamy `wwwroot/index.html`, dashboardu ani formularza ręcznego z README oryginału.
- Wybrana opcja: **FastAPI + SQLAlchemy sync + MariaDB** (zewnętrzna baza, dane logowania użytkownika).
- Schemat bazy **można zmienić**: dodajemy kolumnę `sensorid` z wartościami typu `sensor1`, `sensor2`, itd. Wymagane przy każdym odczycie. Nie dodajemy tabeli `sensors`, `ENUM`, `CHECK`.
- Strefa czasowa (`Europe/Warsaw`) i dziwactwa czasowe są **świadomie pominięte**: `DATETIME(6)` bez tz; `CreatedAt` zapisywany jako UTC-now z usuniętym `tzinfo`; `DeviceTimestamp` zapisywany tak jak przyszedł, bez konwersji strefy (jeśli Pydantic zwróci datetime z `tzinfo`, usuwamy `tzinfo` tylko po to, by wartość pasowała do `DATETIME(6)`).
- `millimeters` to zwykły `float`, **bez walidacji zakresu**. Ujemne lub duże wartości są akceptowane.
- Błędy nie są istotne: nie odtwarzamy komunikatów ani kodów błędów .NET. Używamy domyślnych zachowań FastAPI/Pydantic. Minimalna walidacja tylko dla pól `NOT NULL`.
- `GET /api/device/chart` odtwarza oryginalną logikę agregacji, **ale bez filtra po `sensorid`** — agreguje wszystkie sensory.
- Kolejka czyszczenia jest w pamięci procesu (`threading.Lock`), nie w bazie; `GET /api/device/commands` ma efekt uboczny (reset flagi).
- Brak auth, brak `deviceId`, brak `create_all`/`EnsureCreated` w aplikacji produkcyjnej. JSON używa `camelCase`.

## Global Constraints

- Tabela: `RainReadings`.
- Kolumny: `Id INT NOT NULL AUTO_INCREMENT`, `sensorid VARCHAR(64) NOT NULL`, `Millimeters DOUBLE NOT NULL`, `DeviceTimestamp DATETIME(6) NOT NULL`, `CreatedAt DATETIME(6) NOT NULL`. Klucz główny: `Id`.
- `sensorid`: dowolny tekst do 64 znaków, np. `sensor1`, `sensor2`. Bez `CHECK`, bez `ENUM`, bez tabeli słownikowej.
- Aplikacja **nie wywołuje** `Base.metadata.create_all()` ani `EnsureCreated()` poza testami.
- `DATABASE_URL` jest wymagany, np. `mysql+pymysql://user:password@host:3306/RainDB`. Hasła nie mogą być w kodzie. Plik `.env.example` zawiera tylko szablon.
- Prefiks routera: `/api/device`. Swagger wbudowany FastAPI pozostaje włączony.
- `POST /api/device/upload` przyjmuje body: `millimeters: float`, `deviceTimestamp: datetime`, `sensorid: str`. Zwraca `{"message":"Data recorded.","recordedMillimeters":...,"deviceTimestamp":...,"createdAt":...}`.
- `GET /api/device/logs` zwraca maks. 20 rekordów `ORDER BY CreatedAt DESC`, z polami `id`, `sensorid`, `millimeters`, `deviceTimestamp`, `createdAt`.
- `GET /api/device/chart` przyjmuje `view`, `year`, `month`, `day`. Domyślnie `view="day"`, `year/month/day` z `datetime.now(timezone.utc)`. Nieznany `view` → `day` (case-insensitive). `month` clamp 1–12; `day` clamp 1–`calendar.monthrange(y, m)[1]`.
- `chart` filtruje wyłącznie `DeviceTimestamp` w zakresie UTC `[rangeStart, rangeEnd)`: dzień = `y-m-d 00:00` + 1 dzień; miesiąc = `y-m-01 00:00` + 1 miesiąc; rok = `y-01-01 00:00` + 1 rok.
- `chart` bucketuje w pamięci: dzień → 24 godziny (`"00:00"`…`"23:00"`); miesiąc → dni (`"1"`…); rok → 12 miesięcy (`Jan`…`Dec`). Puste kubełki = `0`.
- `chart` zwraca dokładnie: `view`, `year`, `month`, `day`, `title`, `subtitle`, `parentView`, `labels`, `values`, `totalMm`, `peakMm`, `drillable`, `drillTarget`. Wartości kubełków zaokrąglone do 2 miejsc; `totalMm = round(sum(values), 2)`; `peakMm = round(max(values), 2)` gdy `values` niepuste, inaczej `0`.
- `chart`: `drillable = view != "day"`; `drillTarget = "month"` dla year, `"day"` dla month, `null` dla day; `parentView = null` dla year, `"year"` dla month, `"month"` dla day. `sensorid` nie wpływa na wynik.
- `POST /api/device/trigger-clean`, `POST /api/device/cancel-clean`, `GET /api/device/clean-status`, `GET /api/device/commands`: in-memory `bool _pending_clean` i `threading.Lock`. `commands` zwraca `cleanNow` i resetuje flagę. Oryginał nie kasuje odczytów z bazy.
- Odpowiedzi JSON `camelCase`: `deviceTimestamp`, `createdAt`, `recordedMillimeters`, `totalMm`, `peakMm`, `parentView`, `drillable`, `drillTarget`, `isPending`, `cleanNow`.

## Review Focus

- Brak `sensorid` w `POST /upload` → `422` i żaden wiersz w bazie. Test w Zadaniu 2.
- `deviceTimestamp` z offsetem (+02:00 / Z) → insert do `DATETIME(6)` musi się udać, bez konwersji strefy, po usunięciu `tzinfo`. Test w Zadaniu 2.
- Nieznany `view` → `day`; `month=13` → grudzień; `day=99` → ostatni dzień miesiąca. Test w Zadaniu 3.
- Brak odczytów w zakresie → pełna lista `labels`, same zera w `values`, `totalMm=0`, `peakMm=0`; sumy zaokrąglone do 2 miejsc. Test w Zadaniu 3.
- `GET /commands` konsumuje flagę: pierwsze wywołanie `cleanNow=true`, następne `false`; drugi `trigger-clean` gdy flaga jest ustawiona → `409`. Test w Zadaniu 4.

## File Structure

- `schema.sql` — destrukcyjne wyczyszczenie i utworzenie `RainReadings`.
- `requirements.txt` — zależności produkcyjne i testowe.
- `.env.example` — szablon `DATABASE_URL`.
- `README.md` — jak uruchomić SQL, jak ustawić env, jak odpalić API i testy.
- `app/__init__.py` — pusty.
- `app/db.py` — `Base`, `engine`, `SessionLocal`, `get_db()`.
- `app/models.py` — `RainReading` mapujący do kolumn `RainReadings`.
- `app/schemas.py` — `RainPayload`, `ReadingOut`.
- `app/api/__init__.py` — pusty.
- `app/api/device.py` — router ze wszystkimi endpointami i stanem czyszczenia.
- `app/main.py` — `FastAPI`, include routera.
- `tests/__init__.py` — pusty.
- `tests/conftest.py` — env dla SQLite, create/drop schematu, reset flagi czyszczenia, `TestClient`.
- `tests/test_db.py`, `tests/test_device.py`, `tests/test_chart.py`, `tests/test_cleaning.py`, `tests/test_app.py`.

---

### Task 1: Fundament — SQL, DB, model, szkielet aplikacji

**Files:**
- Create: `schema.sql`, `requirements.txt`, `.env.example`, `app/__init__.py`, `app/db.py`, `app/models.py`, `app/main.py`, `tests/__init__.py`, `tests/conftest.py`, `tests/test_db.py`

**Interfaces:**
- Consumes: brak.
- Produces: `app.db.Base`, `app.db.engine`, `app.db.SessionLocal`, `app.db.get_db() -> Iterator[Session]`; `app.models.RainReading` z atrybutami `id`, `sensorid`, `millimeters`, `device_timestamp`, `created_at` zmapowanymi na kolumny `Id`, `sensorid`, `Millimeters`, `DeviceTimestamp`, `CreatedAt`; `app.main.app`.

`schema.sql` — dokładna treść:

```sql
SET NAMES utf8mb4;

DROP TABLE IF EXISTS `RainReadings`;

CREATE TABLE `RainReadings` (
    `Id` INT NOT NULL AUTO_INCREMENT,
    `sensorid` VARCHAR(64) NOT NULL,
    `Millimeters` DOUBLE NOT NULL,
    `DeviceTimestamp` DATETIME(6) NOT NULL,
    `CreatedAt` DATETIME(6) NOT NULL,
    PRIMARY KEY (`Id`),
    INDEX `IX_RainReadings_sensorid_DeviceTimestamp` (`sensorid`, `DeviceTimestamp`),
    INDEX `IX_RainReadings_DeviceTimestamp` (`DeviceTimestamp`),
    INDEX `IX_RainReadings_CreatedAt` (`CreatedAt`)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;
```

`requirements.txt`: `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30,<1`, `sqlalchemy>=2.0,<3`, `pymysql>=1.1,<2`, `pytest>=8,<10`, `httpx>=0.27,<1`.

`.env.example`: `DATABASE_URL=mysql+pymysql://user:password@host:3306/RainDB`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_db.py
from datetime import datetime

from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models import RainReading


def test_reading_maps_to_expected_columns():
    with SessionLocal() as db:
        db.add(RainReading(
            sensorid="sensor1",
            millimeters=2.5,
            device_timestamp=datetime(2026, 11, 29, 10, 0),
            created_at=datetime(2026, 11, 29, 11, 0),
        ))
        db.commit()

    with engine.connect() as conn:
        row = conn.execute(text(
            'SELECT "Id", sensorid, "Millimeters", "DeviceTimestamp", "CreatedAt" '
            'FROM RainReadings'
        )).one()

    assert row.sensorid == "sensor1"
    assert row.Millimeters == 2.5
    assert row.DeviceTimestamp == datetime(2026, 11, 29, 10, 0)
    assert row.CreatedAt == datetime(2026, 11, 29, 11, 0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_db.py -v`  
Expected: FAIL — moduły `app.db` / `app.models` nie istnieją.

- [ ] **Step 3: Implement foundation**

`app/db.py`: czyta `DATABASE_URL` z `os.environ`; dla URL zaczynającego się od `sqlite://` używa `StaticPool` i `check_same_thread=False`, w przeciwnym razie zwykły `create_engine(..., pool_pre_ping=True)`. `SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)`. `get_db()` yielduje sesję i zawsze ją zamyka.

`app/models.py`: deklaratywny model `RainReading` jak w `Interfaces`. Użyj `Column("Id", Integer, primary_key=True, autoincrement=True)` itd.

`app/main.py`: `app = FastAPI(title="RainGauge API")`. Nie montuj jeszcze routera.

`tests/conftest.py`: przed importem `app` ustaw `os.environ["DATABASE_URL"] = "sqlite://"`; po imporcie `Base.metadata.create_all(engine)` przed każdym testem i `drop_all` po teście; fixture `db_session` yieldujący sesję z `SessionLocal`; fixture `client` zwracający `TestClient(app)`. Resetuj `app.api.device._pending_clean = False` przed każdym testem, gdy moduł już istnieje.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_db.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add schema.sql requirements.txt .env.example app tests
git commit -m "feat: add database schema, engine and reading model"
```

---

### Task 2: Upload i logs

**Files:**
- Create: `app/schemas.py`, `app/api/__init__.py`, `app/api/device.py`, `tests/test_device.py`
- Modify: `app/main.py`

**Interfaces:**
- Consumes: `get_db`, `RainReading`, `app`.
- Produces: `RainPayload`, `ReadingOut`; `router = APIRouter(prefix="/api/device")`; `POST /upload`, `GET /logs`.

`RainPayload`: `millimeters: float`, `deviceTimestamp: datetime`, `sensorid: str`. Bez ograniczeń zakresu.  
`ReadingOut`: `id`, `sensorid`, `millimeters`, `deviceTimestamp` (alias `device_timestamp`), `createdAt` (alias `created_at`), `model_config = ConfigDict(from_attributes=True)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_device.py
from datetime import datetime

from sqlalchemy import text


def test_upload_stores_reading_and_returns_expected_body(client):
    response = client.post("/api/device/upload", json={
        "millimeters": 2.5,
        "deviceTimestamp": "2026-11-29T10:00:00Z",
        "sensorid": "sensor1",
    })
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Data recorded."
    assert body["recordedMillimeters"] == 2.5
    assert body["deviceTimestamp"] == "2026-11-29T10:00:00"
    assert "createdAt" in body


def test_upload_requires_sensorid(client):
    response = client.post("/api/device/upload", json={
        "millimeters": 2.5,
        "deviceTimestamp": "2026-11-29T10:00:00Z",
    })
    assert response.status_code == 422


def test_upload_accepts_aware_timestamp_without_conversion(client, db_session):
    client.post("/api/device/upload", json={
        "millimeters": 1.0,
        "deviceTimestamp": "2026-11-29T10:00:00+02:00",
        "sensorid": "sensor2",
    })
    stored = db_session.execute(text('SELECT "DeviceTimestamp" FROM RainReadings')).one()
    assert stored.DeviceTimestamp == datetime(2026, 11, 29, 10, 0)


def test_logs_returns_newest_20_with_sensorid(client):
    for i in range(21):
        client.post("/api/device/upload", json={
            "millimeters": float(i),
            "deviceTimestamp": "2026-11-29T10:00:00",
            "sensorid": "sensor1",
        })
    body = client.get("/api/device/logs").json()
    assert len(body) == 20
    assert set(body[0]) == {"id", "sensorid", "millimeters", "deviceTimestamp", "createdAt"}
    assert body[0]["millimeters"] == 20.0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_device.py -v`  
Expected: FAIL — `POST /api/device/upload` zwraca `404`.

- [ ] **Step 3: Implement upload and logs**

`app/api/device.py`: `router = APIRouter(prefix="/api/device")`. W `upload`: `payload.deviceTimestamp.replace(tzinfo=None)` jeśli `tzinfo` jest ustawione; `created_at = datetime.now(timezone.utc).replace(tzinfo=None)`; dodaj `RainReading`, `commit`, `refresh`. W `logs`: `select(RainReading).order_by(RainReading.created_at.desc()).limit(20)`. `app/main.py`: `app.include_router(router)`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_device.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat: add upload and logs endpoints"
```

---

### Task 3: Chart endpoint

**Files:**
- Modify: `app/api/device.py`
- Create: `tests/test_chart.py`

**Interfaces:**
- Consumes: `router`, `get_db`, `RainReading`.
- Produces: `GET /api/device/chart`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_chart.py
from datetime import datetime

from app.models import RainReading


def seed(db_session, rows):
    for mm, ts in rows:
        db_session.add(RainReading(
            sensorid="sensor1", millimeters=mm,
            device_timestamp=ts, created_at=ts,
        ))
    db_session.commit()


def test_chart_day_zero_fill_totals_and_unknown_view(client, db_session):
    seed(db_session, [(2.0, datetime(2026, 11, 29, 10, 0))])
    body = client.get(
        "/api/device/chart",
        params={"view": "nonsense", "year": 2026, "month": 11, "day": 29},
    ).json()
    assert body["view"] == "day"
    assert len(body["labels"]) == 24
    assert body["labels"][10] == "10:00"
    assert body["values"][10] == 2.0
    assert body["values"][11] == 0.0
    assert body["totalMm"] == 2.0
    assert body["peakMm"] == 2.0
    assert body["parentView"] == "month"
    assert body["drillable"] is False
    assert body["drillTarget"] is None
    assert body["title"] == "2026-11-29"


def test_chart_month_clamps_and_year_labels(client):
    body = client.get(
        "/api/device/chart",
        params={"view": "month", "year": 2026, "month": 13, "day": 99},
    ).json()
    assert body["month"] == 12
    assert body["day"] == 31
    assert len(body["labels"]) == 31
    assert body["labels"][0] == "1"
    assert body["parentView"] == "year"

    body = client.get(
        "/api/device/chart",
        params={"view": "year", "year": 2026},
    ).json()
    assert body["labels"] == ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    assert body["parentView"] is None
    assert body["drillTarget"] == "month"


def test_chart_empty_range_has_zeros(client, db_session):
    seed(db_session, [(5.0, datetime(2025, 1, 1, 10, 0))])
    body = client.get(
        "/api/device/chart",
        params={"view": "day", "year": 2026, "month": 11, "day": 29},
    ).json()
    assert body["values"] == [0.0] * 24
    assert body["totalMm"] == 0.0
    assert body["peakMm"] == 0.0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_chart.py -v`  
Expected: FAIL — `404`.

- [ ] **Step 3: Implement chart**

`chart_data(view: str = "day", year: int | None = None, month: int | None = None, day: int | None = None, db: Session = Depends(get_db))`.

Użyj `now = datetime.now(timezone.utc)` dla domyślnych `year/month/day`. `view = view.lower()`; nieznany → `day`. `month = max(1, min(12, month))`; `day = max(1, min(day, calendar.monthrange(year, month)[1]))`. Zbuduj `range_start`/`range_end` jako naive UTC zgodnie z `Global Constraints`. Pobierz `select(RainReading.device_timestamp, RainReading.millimeters).where(DeviceTimestamp >= range_start, < range_end)`. Agreguj w pamięci zgodnie z tymi samymi regułami; label/year/month/day zwracaj po clampie. `sensorid` ignoruj. Zwróć słownik z polami w dokładnej kolejności z `Global Constraints`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_chart.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/api/device.py tests/test_chart.py
git commit -m "feat: add chart aggregation endpoint"
```

---

### Task 4: Cleaning command queue

**Files:**
- Modify: `app/api/device.py`
- Create: `tests/test_cleaning.py`

**Interfaces:**
- Consumes: `router`.
- Produces: `_pending_clean: bool`, `_clean_lock: threading.Lock`, endpointy `trigger-clean`, `cancel-clean`, `clean-status`, `commands`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_cleaning.py
def test_cleaning_lifecycle(client):
    assert client.get("/api/device/clean-status").json() == {"isPending": False}

    r = client.post("/api/device/trigger-clean")
    assert r.status_code == 200
    assert r.json() == {"message": "Cleaning request sent."}

    assert client.post("/api/device/trigger-clean").status_code == 409
    assert client.get("/api/device/clean-status").json() == {"isPending": True}

    assert client.get("/api/device/commands").json() == {"cleanNow": True}
    assert client.get("/api/device/commands").json() == {"cleanNow": False}

    assert client.post("/api/device/cancel-clean").json() == {
        "success": False, "message": "No pending request to cancel."
    }

    client.post("/api/device/trigger-clean")
    assert client.post("/api/device/cancel-clean").json() == {
        "success": True, "message": "Cleaning request cancelled."
    }
    assert client.get("/api/device/clean-status").json() == {"isPending": False}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cleaning.py -v`  
Expected: FAIL — `404`.

- [ ] **Step 3: Implement cleaning endpoints**

Dodaj modułowe `_pending_clean = False` i `_clean_lock = threading.Lock()`. Wszystkie zmiany/odczyty flagi w `with _clean_lock`. `trigger-clean` zwraca `409` z `{"message":"Cleaning request is already pending."}` gdy flaga jest `true`. `commands` czyta flagę i ją zeruje. Endpointy sync (`def`), nie `async def`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_cleaning.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/api/device.py tests/test_cleaning.py
git commit -m "feat: add in-memory cleaning command queue"
```

---

### Task 5: Docs i smoke test

**Files:**
- Create: `README.md`, `tests/test_app.py`

**Interfaces:**
- Consumes: `app`, `router`.
- Produces: brak nowych interfejsów.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_app.py
def test_openapi_exposes_all_api_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/device/upload" in paths
    assert "/api/device/logs" in paths
    assert "/api/device/chart" in paths
    assert "/api/device/trigger-clean" in paths
    assert "/api/device/cancel-clean" in paths
    assert "/api/device/clean-status" in paths
    assert "/api/device/commands" in paths
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_app.py -v`  
Expected: FAIL — brak pliku testu.

- [ ] **Step 3: Write README**

`README.md` po polsku: opis, że to tylko API; `DATABASE_URL`; uruchomienie `mariadb -h <host> -u <user> -p <database> < schema.sql` z ostrzeżeniem, że `DROP TABLE` kasuje dane; `pip install -r requirements.txt`; `uvicorn app.main:app --host 0.0.0.0 --port 8080`; `pytest`; lista endpointów. Nie dodawać tutoriali dashboardu.

- [ ] **Step 4: Run full suite**

Run: `pytest -v`  
Expected: PASS — wszystkie testy z Zadań 1–5.

- [ ] **Step 5: Commit**

```bash
git add README.md tests/test_app.py
git commit -m "docs: document API setup and verify OpenAPI routes"
```

## Self-review

- Spec coverage: API-only ✓; MariaDB schema + `sensorid` ✓; upload/logs/chart/cleaning ✓; no auth ✓; timezone/errors intentionally simplified ✓; tests for review-focus inputs ✓.
- Types: `RainReading` → `ReadingOut` → response aliases zgodne; `get_db()` używany we wszystkich endpointach.
- Proportion: plan trzyma decyzje i interfejsy, nie przepisuje implementacji; algorytm chartu pozostaje opisany regułami, nie kodem.

Plan complete and saved to `plan.md`. Please review it. Which execution approach would you prefer: **subagent-driven** or **native**? For this plan I recommend **native** — tasks są małe, współdzielą jeden moduł `device.py`, a diagonalny review na końcu wystarczy. Jeśli chcesz, mogę od razu zacząć od Zadania 1.
