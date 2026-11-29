from sqlalchemy import Column, DateTime, Float, Integer, String

from app.db import Base


class RainReading(Base):
    __tablename__ = "RainReadings"

    id = Column("Id", Integer, primary_key=True, autoincrement=True)
    sensorid = Column("sensorid", String(64), nullable=False)
    millimeters = Column("Millimeters", Float, nullable=False)
    device_timestamp = Column("DeviceTimestamp", DateTime, nullable=False)
    created_at = Column("CreatedAt", DateTime, nullable=False)
