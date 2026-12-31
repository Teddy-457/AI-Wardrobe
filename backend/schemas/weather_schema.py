"""Input schema for weather forecast requests."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class WeatherRequestSchema(BaseModel):
    """Validated location and date arguments for a forecast lookup."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    location: str = Field(min_length=2, max_length=120)
    date: date
