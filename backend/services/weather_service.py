"""Open-Meteo geocoding and daily forecast client with an in-memory cache."""

import copy
import json
import math
import time
from collections import OrderedDict
from datetime import date as Date, time as Time
from threading import RLock
from typing import Any, Optional, Union
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend.schemas.weather_schema import WeatherRequestSchema

GEOCODING_API_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
CACHE_TTL_SECONDS = 30 * 60
CACHE_MAX_ENTRIES = 256
REQUEST_TIMEOUT_SECONDS = 10
DAILY_VARIABLES = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "weather_code",
)
HOURLY_VARIABLES = (
    "temperature_2m",
    "precipitation",
    "precipitation_probability",
    "wind_speed_10m",
    "weather_code",
)
ATTRIBUTION = "Weather data by Open-Meteo (CC BY 4.0)."

_FORECAST_CACHE: OrderedDict[
    tuple[str, str], tuple[float, dict[str, Any]]
] = OrderedDict()
_CACHE_LOCK = RLock()


class WeatherAPIError(RuntimeError):
    """Raised when a location or forecast cannot be retrieved or validated."""


def _request_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    request_url = f"{url}?{urlencode(params)}"
    request = Request(
        request_url,
        headers={
            "Accept": "application/json",
            "User-Agent": "AI-Wardrobe/1.0",
        },
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise WeatherAPIError(
            f"Open-Meteo returned HTTP {error.code}."
        ) from error
    except (URLError, TimeoutError) as error:
        raise WeatherAPIError(f"Could not reach Open-Meteo: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WeatherAPIError("Open-Meteo returned invalid JSON.") from error

    if not isinstance(payload, dict):
        raise WeatherAPIError("Open-Meteo returned an unexpected response.")
    if payload.get("error"):
        reason = payload.get("reason", "request rejected")
        raise WeatherAPIError(f"Open-Meteo rejected the request: {reason}")
    return payload


def _cache_key(location: str, target_date: Date) -> tuple[str, str]:
    return " ".join(location.casefold().split()), target_date.isoformat()


def _get_cached_forecast(
    key: tuple[str, str],
) -> Optional[dict[str, Any]]:
    with _CACHE_LOCK:
        entry = _FORECAST_CACHE.get(key)
        if entry is None:
            return None

        expires_at, forecast = entry
        if time.monotonic() >= expires_at:
            del _FORECAST_CACHE[key]
            return None

        _FORECAST_CACHE.move_to_end(key)
        return copy.deepcopy(forecast)


def _cache_forecast(key: tuple[str, str], forecast: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _FORECAST_CACHE[key] = (
            time.monotonic() + CACHE_TTL_SECONDS,
            copy.deepcopy(forecast),
        )
        _FORECAST_CACHE.move_to_end(key)
        while len(_FORECAST_CACHE) > CACHE_MAX_ENTRIES:
            _FORECAST_CACHE.popitem(last=False)


def _resolve_location(query: str) -> dict[str, Any]:
    payload = _request_json(
        GEOCODING_API_URL,
        {
            "name": query,
            "count": 1,
            "language": "en",
            "format": "json",
        },
    )
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise WeatherAPIError(f"Open-Meteo could not find location {query!r}.")

    result = results[0]
    try:
        name = result["name"]
        latitude = float(result["latitude"])
        longitude = float(result["longitude"])
    except (KeyError, TypeError, ValueError) as error:
        raise WeatherAPIError(
            "Open-Meteo returned incomplete location data."
        ) from error

    if not isinstance(name, str) or not name.strip():
        raise WeatherAPIError("Open-Meteo returned an invalid location name.")
    if (
        not math.isfinite(latitude)
        or not math.isfinite(longitude)
        or not -90 <= latitude <= 90
        or not -180 <= longitude <= 180
    ):
        raise WeatherAPIError("Open-Meteo returned invalid coordinates.")

    timezone = result.get("timezone")
    if not isinstance(timezone, str) or not timezone:
        timezone = "auto"

    label_parts = [name, result.get("admin1"), result.get("country")]
    label = ", ".join(
        part.strip()
        for part in label_parts
        if isinstance(part, str) and part.strip()
    )
    return {
        "name": label,
        "latitude": latitude,
        "longitude": longitude,
        "timezone": timezone,
    }


def _daily_value(
    daily: dict[str, Any], field: str, index: int
) -> Optional[Union[float, int]]:
    values = daily.get(field)
    if not isinstance(values, list) or index >= len(values):
        raise WeatherAPIError(
            f"Open-Meteo forecast is missing daily field {field!r}."
        )

    value = values[index]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise WeatherAPIError(
            f"Open-Meteo returned invalid data for daily field {field!r}."
        )
    return value


def _hourly_value(
    hourly: dict[str, Any], field: str, index: int
) -> Optional[Union[float, int]]:
    values = hourly.get(field)
    if not isinstance(values, list) or index >= len(values):
        raise WeatherAPIError(
            f"Open-Meteo forecast is missing hourly field {field!r}."
        )

    value = values[index]
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise WeatherAPIError(
            f"Open-Meteo returned invalid data for hourly field {field!r}."
        )
    return value


def _fetch_forecast(location: str, target_date: Date) -> dict[str, Any]:
    resolved = _resolve_location(location)
    payload = _request_json(
        FORECAST_API_URL,
        {
            "latitude": resolved["latitude"],
            "longitude": resolved["longitude"],
            "daily": ",".join(DAILY_VARIABLES),
            "hourly": ",".join(HOURLY_VARIABLES),
            "timezone": resolved["timezone"],
            "forecast_days": FORECAST_DAYS,
        },
    )

    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise WeatherAPIError("Open-Meteo returned no daily forecast.")

    forecast_dates = daily.get("time")
    if not isinstance(forecast_dates, list):
        raise WeatherAPIError("Open-Meteo returned invalid forecast dates.")
    try:
        daily_index = forecast_dates.index(target_date.isoformat())
    except ValueError as error:
        available = (
            f"{forecast_dates[0]} through {forecast_dates[-1]}"
            if forecast_dates
            else "no dates"
        )
        raise WeatherAPIError(
            "Date is outside the available forecast window "
            f"({available}); choose a date within that range."
        ) from error

    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise WeatherAPIError("Open-Meteo returned no hourly forecast.")
    hourly_times = hourly.get("time")
    if not isinstance(hourly_times, list):
        raise WeatherAPIError("Open-Meteo returned invalid hourly forecast times.")
    hourly_forecast = []
    date_prefix = target_date.isoformat() + "T"
    for hour_index, timestamp in enumerate(hourly_times):
        if not isinstance(timestamp, str) or not timestamp.startswith(date_prefix):
            continue
        hourly_forecast.append(
            {
                "time": timestamp,
                "temperature_c": _hourly_value(
                    hourly, "temperature_2m", hour_index
                ),
                "precipitation_mm": _hourly_value(
                    hourly, "precipitation", hour_index
                ),
                "precipitation_probability_percent": _hourly_value(
                    hourly, "precipitation_probability", hour_index
                ),
                "wind_speed_kmh": _hourly_value(
                    hourly, "wind_speed_10m", hour_index
                ),
                "weather_code": _hourly_value(
                    hourly, "weather_code", hour_index
                ),
            }
        )
    if not hourly_forecast:
        raise WeatherAPIError("Open-Meteo returned no hourly data for the date.")

    return {
        "location": resolved["name"],
        "date": target_date.isoformat(),
        "timezone": resolved["timezone"],
        "temperature_min_c": _daily_value(
            daily, "temperature_2m_min", daily_index
        ),
        "temperature_max_c": _daily_value(
            daily, "temperature_2m_max", daily_index
        ),
        "precipitation_mm": _daily_value(
            daily, "precipitation_sum", daily_index
        ),
        "precipitation_probability_max_percent": _daily_value(
            daily, "precipitation_probability_max", daily_index
        ),
        "wind_speed_max_kmh": _daily_value(
            daily, "wind_speed_10m_max", daily_index
        ),
        "weather_code": _daily_value(daily, "weather_code", daily_index),
        "hourly_forecast": hourly_forecast,
        "attribution": ATTRIBUTION,
    }


def get_weather(
    location: str, date: Union[str, Date], hour: Optional[Union[str, Time]] = None
) -> dict[str, Any]:
    """Return a daily forecast or a specific local-hour forecast.

    The daily result includes hourly data for the requested date. Requests for
    another hour on that date reuse the same in-process cache entry.
    """
    request = WeatherRequestSchema(location=location, date=date, hour=hour)
    key = _cache_key(request.location, request.date)
    cached = _get_cached_forecast(key)
    if cached is None:
        cached = _fetch_forecast(request.location, request.date)
        _cache_forecast(key, cached)

    if request.hour is None:
        return copy.deepcopy(cached)

    requested_time = (
        f"{request.date.isoformat()}T{request.hour.strftime('%H:%M')}"
    )
    for hourly in cached["hourly_forecast"]:
        if hourly["time"] == requested_time:
            return {
                "location": cached["location"],
                "date": cached["date"],
                "timezone": cached["timezone"],
                **copy.deepcopy(hourly),
                "attribution": cached["attribution"],
            }
    raise WeatherAPIError(
        f"Open-Meteo has no hourly forecast for {requested_time}."
    )
