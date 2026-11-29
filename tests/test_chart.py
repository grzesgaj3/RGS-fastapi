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
