"""Input schema for weather forecast requests."""

from datetime import date, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WeatherRequestSchema(BaseModel):
    """Validated location, date, and optional whole-hour forecast request."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    location: str = Field(min_length=2, max_length=120)
    date: date
    hour: Optional[time] = None

    @field_validator("hour")
    @classmethod
    def require_whole_hour(cls, value):
        """Accept only whole hours supported by the forecast service."""
        if value is not None and (
            value.minute != 0 or value.second != 0 or value.microsecond != 0
        ):
            raise ValueError("hour must be an exact hour, such as 19:00")
        return value
