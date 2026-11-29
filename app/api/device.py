from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import RainReading
from app.schemas import RainPayload, ReadingOut

router = APIRouter(prefix="/api/device")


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
