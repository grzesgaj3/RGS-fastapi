# RainGauge API

API w FastAPI odtwarzające **wyłącznie warstwę API** oryginalnego RainGaugeServer. Przyjmuje odczyty deszczu z czujników, zapisuje je w zewnętrznej MariaDB, udostępnia logi i agregaty do wykresu oraz zarządza poleceniem czyszczenia czujnika. **Nie zawiera dashboardu ani formularza www.**

## Co daje

- Zapis odczytu z identyfikatorem czujnika (`sensorid`, np. `sensor1`, `sensor2`).
- Odczyt 20 ostatnich pomiarów.
- Agregacja deszczu widokiem `day` / `month` / `year`.
- Kolejka polecenia czyszczenia: wyzwolenie, anulowanie, status i pobranie przez urządzenie.
- Swagger i OpenAPI wbudowane w FastAPI.
- Testy kontraktowe na SQLite w pamięci — nie potrzebują zewnętrznej bazy.

## Szybki start

Wymagania: Python 3.12+, MariaDB 10.11 i dostęp do zewnętrznej bazy.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export DATABASE_URL='mysql+pymysql://user:password@host:3306/RainDB'
mariadb -h host -u user -p RainDB < schema.sql
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Sprawdzenie:

```bash
curl http://localhost:8080/docs
```

Powinieneś zobaczyć Swagger UI. Dokument OpenAPI: `http://localhost:8080/openapi.json`.

**Uwaga:** `schema.sql` zaczyna się od `DROP TABLE IF EXISTS RainReadings` i bezpowrotnie kasuje wszystkie odczyty. Uruchamiaj go tylko na bazie przeznaczonej do tego celu.

## Konfiguracja

| Zmienna | Wymagana | Domyślna | Opis |
| --- | --- | --- | --- |
| `DATABASE_URL` | tak | brak | SQLAlchemy URL zewnętrznej bazy, np. `mysql+pymysql://user:password@host:3306/RainDB`. Szablon w `.env.example`. |

Aplikacja **nie tworzy schematu przy starcie**. `DATABASE_URL` jest czytany przy imporcie; bez niego start zakończy się błędem. Hasła nie są zapisane w kodzie.

Port i host ustawia się w wywołaniu `uvicorn` (`--host`, `--port`).

## Model bazy

Tabela `RainReadings` tworzona przez `schema.sql`:

| Kolumna | Typ | Opis |
| --- | --- | --- |
| `Id` | `INT AUTO_INCREMENT` | Klucz główny, nadawany przez bazę. |
| `sensorid` | `VARCHAR(64) NOT NULL` | Identyfikator czujnika, np. `sensor1`. |
| `Millimeters` | `DOUBLE NOT NULL` | Opad w milimetrach. Bez walidacji zakresu. |
| `DeviceTimestamp` | `DATETIME(6) NOT NULL` | Czas odczytu dostarczony przez czujnik; zapisywany bez konwersji strefy. |
| `CreatedAt` | `DATETIME(6) NOT NULL` | Czas zapisu po stronie serwera (UTC, bez `tzinfo`). |

Indeksy: `(sensorid, DeviceTimestamp)`, `(DeviceTimestamp)`, `(CreatedAt)`. W bazie nie ma tabeli czujników, `CHECK`, `deviceId` ani migracji.

## Przykładowe dane

Plik `sample_data.sql` dodaje kilkanaście odczytów z `sensor1` i `sensor2` — tego samego dnia, poprzedniego dnia, w innym miesiącu i w styczniu. Dzięki temu widać działanie wszystkich trzech widoków wykresu.

```bash
mariadb -h host -u user -p RainDB < sample_data.sql
```

Skrypt tylko dodaje wiersze. Uruchomiony ponownie doda duplikaty; żeby zacząć od czystej bazy, najpierw uruchom `schema.sql`.

Po załadowaniu danych:

```bash
curl http://localhost:8080/api/device/logs
curl 'http://localhost:8080/api/device/chart?view=day&year=2026&month=11&day=29'
curl 'http://localhost:8080/api/device/chart?view=month&year=2026&month=11'
curl 'http://localhost:8080/api/device/chart?view=year&year=2026'
```

Dla widoku `day` na 2026-11-29 suma to `9.4 mm`, a najwyższy słupek godzinny (`10:00`, oba sensory) to `3.5 mm`. Dla `month=11` suma to `14.4 mm`, a dla `year=2026` — `33.9 mm`. Wyniki agregują oba sensory, bo `chart` nie filtruje po `sensorid`.

## Hooki i punkty wyzwalania

W tym projekcie **nie ma webhooków wychodzących ani hooków cyklu życia FastAPI** (`startup`/`shutdown`, middleware). „Hooki” to punkty, w które zewnętrzny świat wyzwala akcję w API:

| Punkt wyzwalania | Wywołanie | Efekt |
| --- | --- | --- |
| Przesłanie odczytu przez czujnik | `POST /api/device/upload` | Dodaje wiersz do `RainReadings`. Każde wywołanie zapisuje nowy wiersz; brak idempotencji. |
| Żądanie czyszczenia od operatora | `POST /api/device/trigger-clean` | Ustawia flagę `pending` w pamięci procesu. |
| Anulowanie przez operatora | `POST /api/device/cancel-clean` | Zdejmuje flagę `pending`. |
| odpytanie przez urządzenie | `GET /api/device/commands` | **Konsumuje** flagę i zwraca `cleanNow`. To jedyny moment, w którym sprzęt dowiaduje się, że ma czyścić. |
| odpytanie statusu przez UI | `GET /api/device/clean-status` | Tylko odczyt stanu, bez efektu ubocznego. |

Stan czyszczenia:

```text
idle --POST /trigger-clean--> pending --GET /commands--> idle
                                  \--POST /cancel-clean--> idle
```

Flaga jest chroniona `threading.Lock`, ale **nie jest zapisywana w bazie**. Ginie po restarcie procesu i nie jest współdzielona między workerami/replikami.

## API — dokumentacja endpointów

Wszystkie ścieżki mają prefiks `/api/device`.

### `POST /api/device/upload`

Zapisuje jeden odczyt.

Body:

```json
{
  "millimeters": 2.5,
  "deviceTimestamp": "2026-11-29T10:00:00Z",
  "sensorid": "sensor1"
}
```

| Pole | Typ | Wymagane | Uwagi |
| --- | --- | --- | --- |
| `millimeters` | `float` | tak | Bez ograniczenia zakresu; ujemne wartości są zapisywane. |
| `deviceTimestamp` | `datetime` (ISO-8601) | tak | Jeśli ma offset (`Z`, `+02:00`), offset jest usuwany **bez przeliczenia czasu**. |
| `sensorid` | `string` | tak | Np. `sensor1`, `sensor2`. Baza przyjmuje do 64 znaków. |

Odpowiedź `200`:

```json
{
  "message": "Data recorded.",
  "recordedMillimeters": 2.5,
  "deviceTimestamp": "2026-11-29T10:00:00",
  "createdAt": "2026-11-29T11:00:00"
}
```

`createdAt` to `UTC now` zapisane jako naive `DATETIME(6)`. Brak któregoś pola lub zła data daje `422` FastAPI i żaden wiersz nie jest zapisywany.

### `GET /api/device/logs`

Zwraca 20 ostatnich odczytów, posortowanych po `CreatedAt` malejąco.

```bash
curl http://localhost:8080/api/device/logs
```

Odpowiedź `200` (skrócona):

```json
[
  {
    "id": 1,
    "sensorid": "sensor1",
    "millimeters": 2.5,
    "deviceTimestamp": "2026-11-29T10:00:00",
    "createdAt": "2026-11-29T11:00:00"
  }
]
```

Pola JSON są `camelCase`, niezależnie od nazw kolumn w bazie.

### `GET /api/device/chart`

Zwraca dane zagregowane do wykresu słupkowego. Nie zwraca surowych odczytów.

| Parametr | Domyślna | Opis |
| --- | --- | --- |
| `view` | `day` | `day`, `month` lub `year`. Nieznana wartość (case-insensitive) → `day`. |
| `year` | bieżący rok UTC | Rok zakresu. |
| `month` | bieżący miesiąc UTC | Clampowany do `1..12`. |
| `day` | bieżący dzień UTC | Clampowany do `1..liczba dni w miesiącu`. |

Zakres filtruje wyłącznie po `DeviceTimestamp`, w interwale UTC `[start, end)`:

- `day`: `[y-m-d 00:00, +1 dzień)` → 24 kubełki godzinne, `labels = ["00:00", ..., "23:00"]`.
- `month`: `[y-m-01 00:00, +1 miesiąc)` → kubełki dzienne, `labels = ["1", ..., "ostatni dzień"]`.
- `year`: `[y-01-01 00:00, +1 rok)` → 12 kubełków, `labels = ["Jan", ..., "Dec"]`.

Puste kubełki dostają `0`. Sumy w kubełkach są zaokrąglane do 2 miejsc. `totalMm` to suma **już zaokrąglonych** kubełków; `peakMm` to maksymalny kubełek (lub `0` gdy brak danych). `sensorid` **nie filtruje** tego endpointu — agregowane są wszystkie czujniki.

Przykład:

```bash
curl 'http://localhost:8080/api/device/chart?view=day&year=2026&month=11&day=29'
```

Odpowiedź `200` (skrócona, `labels` i `values` mają po 24 elementy):

```json
{
  "view": "day",
  "year": 2026,
  "month": 11,
  "day": 29,
  "title": "2026-11-29",
  "subtitle": "Hourly rainfall on November 29, 2026",
  "parentView": "month",
  "labels": ["00:00", "10:00"],
  "values": [0.0, 2.5],
  "totalMm": 2.5,
  "peakMm": 2.5,
  "drillable": false,
  "drillTarget": null
}
```

Znaczenie pól pomocniczych:

| Pole | Znaczenie |
| --- | --- |
| `view` | Zastosowany widok po normalizacji. |
| `title`, `subtitle` | Teksty nagłówka wykresu. |
| `parentView` | Widok nadrzędny: `year` dla `month`, `month` dla `day`, `null` dla `year`. |
| `drillable` | `true` dla `month` i `year` — można zejść głębiej. |
| `drillTarget` | `month` dla `year`, `day` dla `month`, `null` dla `day`. |

Dla widoku `month` tytuł to np. `November 2026`, a `subtitle` = `Daily rainfall in November 2026`. Dla `year` tytuł to np. `2026`, a `subtitle` = `Rainfall per month in 2026`.

### `POST /api/device/trigger-clean`

Ustawia oczekujące polecenie czyszczenia.

```bash
curl -X POST http://localhost:8080/api/device/trigger-clean
```

Odpowiedź `200`:

```json
{"message": "Cleaning request sent."}
```

Gdy polecenie już oczekuje, odpowiedź to `409`:

```json
{"message": "Cleaning request is already pending."}
```

### `POST /api/device/cancel-clean`

Anuluje oczekujące polecenie.

```bash
curl -X POST http://localhost:8080/api/device/cancel-clean
```

Odpowiedź, gdy było co anulować:

```json
{"success": true, "message": "Cleaning request cancelled."}
```

Gdy nie było oczekującego polecenia:

```json
{"success": false, "message": "No pending request to cancel."}
```

### `GET /api/device/clean-status`

Tylko odczyt stanu; nie zmienia flagi.

```bash
curl http://localhost:8080/api/device/clean-status
```

Odpowiedź:

```json
{"isPending": false}
```

### `GET /api/device/commands`

Pobiera polecenie dla sprzętu i **natychmiast zeruje flagę**. Kolejne wywołanie zwróci `false`, dopóki nie przyjdzie nowe `trigger-clean`.

```bash
curl http://localhost:8080/api/device/commands
```

Odpowiedź:

```json
{"cleanNow": true}
```

To celowy efekt uboczny metody `GET`: polecenie jest „konsumowane”. Przy retry/cachowaniu HTTP może zostać skonsumowane dwukrotnie przez dwóch klientów.

## Struktura projektu

| Ścieżka | Opis |
| --- | --- |
| `schema.sql` | Destrukcyjne wyczyszczenie i utworzenie tabeli `RainReadings`. |
| `sample_data.sql` | Przykładowe odczyty z dwóch czujników do testów wykresu i logów. |
| `app/main.py` | Aplikacja FastAPI i montaż routera `/api/device`. |
| `app/api/device.py` | Wszystkie endpointy, agregacja `chart` i stan kolejki czyszczenia. |
| `app/db.py` | Engine SQLAlchemy, `SessionLocal` i zależność `get_db`. |
| `app/models.py` | Model ORM `RainReading`. |
| `app/schemas.py` | Modele Pydantic request/response. |
| `tests/` | Testy kontraktowe API na SQLite w pamięci. |
| `.env.example` | Szablon `DATABASE_URL`. |
| `plan.md` | Plan wdrożenia i podjęte decyzje. |

## Rozwój i testy

```bash
.venv/bin/python -m pytest -v
```

Oczekiwany wynik: `10 passed`. Testy używają SQLite w pamięci i nie wymagają `DATABASE_URL` ani zewnętrznej bazy; fixture czyści schemat i flagę czyszczenia przed każdym testem.

Do pracy z przeładowywaniem kodu:

```bash
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

## Rozwiązywanie problemów

| Objaw | Przyczyna i rozwiązanie |
| --- | --- |
| `KeyError: 'DATABASE_URL'` przy starcie | Ustaw zmienną `DATABASE_URL` przed uruchomieniem `uvicorn`. |
| `ERROR 2026 (HY000): SSL is required, but the server does not support it` | Klient próbuje TLS, którego baza nie obsługuje. `app/db.py` ustawia `connect_args={"ssl_disabled": True}` dla PyMySQL; usuń też z `DATABASE_URL` parametry `?ssl-mode=REQUIRED` / `ssl_ca` / `ssl` itd. Jeśli używasz innego dialektu, dostosuj opcję (`ssl_disabled=True` dla mysql-connector, `ssl_mode=DISABLED` dla mysqlclient). |
| Błąd połączenia z bazą | Sprawdź host, port, użytkownika i czy tabela istnieje (`schema.sql`). |
| `422` na `/upload` | Wymagane są `millimeters`, `deviceTimestamp` i `sensorid`; data musi być poprawnym ISO-8601. |
| `409` na `/trigger-clean` | Polecenie już oczekuje — pobierz je przez `/commands` albo anuluj przez `/cancel-clean`. |
| Pusty wykres | `chart` filtruje po `DeviceTimestamp`, nie po `CreatedAt`; sprawdź zakres `year/month/day`. Strefy czasowej nie są przeliczane. |
| Flaga czyszczenia zniknęła po restarcie | Jest przechowywana tylko w pamięci procesu. |
| `ModuleNotFoundError: No module named 'app'` | Uruchom `pytest`/`uvicorn` z katalogu głównego repo i w aktywnym `.venv`. |
| Utracone dane po `schema.sql` | To oczekiwane: plik zawiera `DROP TABLE IF EXISTS`. |

## Zakres świadomie pominięty

- Brak autoryzacji i `deviceId` — API zakłada jeden globalny zestaw czujników.
- Brak konwersji stref czasowych; `Europe/Warsaw` nie jest stosowana.
- Brak walidacji zakresu `millimeters`.
- Brak filtra `sensorid` w `/chart`.
- Brak trwałości kolejki czyszczenia i współdzielenia jej między workerami.
- Brak webhooków wychodzących i hooków cyklu życia aplikacji.
