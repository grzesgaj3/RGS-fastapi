from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RainPayload(BaseModel):
    millimeters: float
    deviceTimestamp: datetime
    sensorid: str


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sensorid: str
    millimeters: float
    deviceTimestamp: datetime = Field(
        validation_alias="device_timestamp",
        serialization_alias="deviceTimestamp",
    )
    createdAt: datetime = Field(
        validation_alias="created_at",
        serialization_alias="createdAt",
    )
