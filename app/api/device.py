import calendar
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import RainReading
from app.schemas import RainPayload, ReadingOut

router = APIRouter(prefix="/api/device")

_pending_clean = False
_clean_lock = threading.Lock()


@router.post("/upload")
def upload(payload: RainPayload, db: Session = Depends(get_db)):
    device_timestamp = payload.deviceTimestamp
    if device_timestamp.tzinfo is not None:
        device_timestamp = device_timestamp.replace(tzinfo=None)

    reading = RainReading(
        sensorid=payload.sensorid,
        millimeters=payload.millimeters,
        device_timestamp=device_timestamp,
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)

    return {
        "message": "Data recorded.",
        "recordedMillimeters": reading.millimeters,
        "deviceTimestamp": reading.device_timestamp,
        "createdAt": reading.created_at,
    }


@router.get("/logs", response_model=list[ReadingOut])
def logs(db: Session = Depends(get_db)):
    stmt = select(RainReading).order_by(RainReading.created_at.desc()).limit(20)
    return db.scalars(stmt).all()


@router.get("/chart")
def chart_data(
    view: str = "day",
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    y = year if year is not None else now.year
    m = month if month is not None else now.month
    d = day if day is not None else now.day
    m = max(1, min(12, m))
    d = max(1, min(d, calendar.monthrange(y, m)[1]))

    current_view = (view or "").lower()
    if current_view not in {"day", "month", "year"}:
        current_view = "day"

    if current_view == "year":
        range_start = datetime(y, 1, 1)
        range_end = datetime(y + 1, 1, 1)
    elif current_view == "month":
        range_start = datetime(y, m, 1)
        range_end = datetime(y + m // 12, m % 12 + 1, 1)
    else:
        range_start = datetime(y, m, d)
        range_end = range_start + timedelta(days=1)

    rows = db.execute(
        select(RainReading.device_timestamp, RainReading.millimeters).where(
            RainReading.device_timestamp >= range_start,
            RainReading.device_timestamp < range_end,
        )
    ).all()

    labels: list[str] = []
    values: list[float] = []

    if current_view == "year":
        labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        values = [
            round(sum(mm for ts, mm in rows if ts.month == i), 2)
            for i in range(1, 13)
        ]
        title = str(y)
        subtitle = f"Rainfall per month in {y}"
        parent_view = None
        drill_target = "month"
    elif current_view == "month":
        days_in_month = calendar.monthrange(y, m)[1]
        labels = [str(i) for i in range(1, days_in_month + 1)]
        values = [
            round(sum(mm for ts, mm in rows if ts.day == i), 2)
            for i in range(1, days_in_month + 1)
        ]
        title = f"{calendar.month_name[m]} {y}"
        subtitle = f"Daily rainfall in {title}"
        parent_view = "year"
        drill_target = "day"
    else:
        labels = [f"{hour:02d}:00" for hour in range(24)]
        values = [
            round(sum(mm for ts, mm in rows if ts.hour == hour), 2)
            for hour in range(24)
        ]
        title = f"{y:04d}-{m:02d}-{d:02d}"
        subtitle = f"Hourly rainfall on {calendar.month_name[m]} {d}, {y}"
        parent_view = "month"
        drill_target = None

    return {
        "view": current_view,
        "year": y,
        "month": m,
        "day": d,
        "title": title,
        "subtitle": subtitle,
        "parentView": parent_view,
        "labels": labels,
        "values": values,
        "totalMm": round(sum(values), 2),
        "peakMm": round(max(values), 2) if values else 0,
        "drillable": current_view != "day",
        "drillTarget": drill_target,
    }


@router.post("/trigger-clean")
def trigger_clean():
    global _pending_clean
    with _clean_lock:
        if _pending_clean:
            return JSONResponse(
                status_code=409,
                content={"message": "Cleaning request is already pending."},
            )
        _pending_clean = True
    return {"message": "Cleaning request sent."}


@router.post("/cancel-clean")
def cancel_clean():
    global _pending_clean
    with _clean_lock:
        was_pending = _pending_clean
        _pending_clean = False
    if not was_pending:
        return {"success": False, "message": "No pending request to cancel."}
    return {"success": True, "message": "Cleaning request cancelled."}


@router.get("/clean-status")
def clean_status():
    with _clean_lock:
        return {"isPending": _pending_clean}


@router.get("/commands")
def commands():
    global _pending_clean
    with _clean_lock:
        should_clean = _pending_clean
        _pending_clean = False
    return {"cleanNow": should_clean}
