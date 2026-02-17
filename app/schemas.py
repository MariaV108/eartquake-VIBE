from datetime import datetime

from pydantic import BaseModel, Field


class EarthquakeOut(BaseModel):
    event_id: str
    place: str | None
    time: datetime
    magnitude: float | None
    longitude: float
    latitude: float
    depth_km: float | None
    source_url: str | None

    class Config:
        from_attributes = True


class SyncResult(BaseModel):
    inserted: int = Field(default=0)
    updated: int = Field(default=0)
