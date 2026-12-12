from sqlalchemy import JSON, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from backend.database.db import Base


class ClothingItem(Base):
    __tablename__ = "ClothingItems"

    id = Column(Integer, primary_key=True, index=True)
    image_hash = Column(String(64), nullable=False, unique=True, index=True)
    image_path = Column(String(500), nullable=False)
    category = Column(String(32), nullable=False)
    colors = Column(JSON, nullable=False)
    warmth = Column(Integer, nullable=False)
    style = Column(String(32), nullable=False)
    formality = Column(String(32), nullable=False)
    patterns = Column(JSON, nullable=False, default=list)
    seasons = Column(JSON, nullable=False, default=list)
    weather_suitability = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, server_default=func.now())