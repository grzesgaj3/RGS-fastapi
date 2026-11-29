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
    assert datetime.fromisoformat(str(stored.DeviceTimestamp)) == datetime(2026, 11, 29, 10, 0)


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
