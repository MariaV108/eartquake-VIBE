from sqlalchemy import Column, DateTime, Float, Integer, String

from .database import Base


class Earthquake(Base):
    __tablename__ = "earthquakes"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, index=True, nullable=False)
    place = Column(String, nullable=True)
    time = Column(DateTime, index=True, nullable=False)
    magnitude = Column(Float, index=True, nullable=True)
    longitude = Column(Float, nullable=False)
    latitude = Column(Float, nullable=False)
    depth_km = Column(Float, nullable=True)
    source_url = Column(String, nullable=True)
