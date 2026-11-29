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
    assert datetime.fromisoformat(str(row.DeviceTimestamp)) == datetime(2026, 11, 29, 10, 0)
    assert datetime.fromisoformat(str(row.CreatedAt)) == datetime(2026, 11, 29, 11, 0)
