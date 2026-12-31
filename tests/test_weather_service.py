"""Tests for the Open-Meteo client and forecast cache."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from backend.services import weather_service
from backend.services.weather_service import WeatherAPIError, get_weather


class WeatherServiceTests(unittest.TestCase):
    """Exercise response handling, validation, and cache behavior."""

    def setUp(self):
        self.location_query = f"Sofia-{self.id()}"
        self.target_date = (date.today() + timedelta(days=2)).isoformat()
        self.location_response = {
            "results": [
                {
                    "name": "Sofia",
                    "admin1": "Sofia City",
                    "country": "Bulgaria",
                    "latitude": 42.6977,
                    "longitude": 23.3219,
                    "timezone": "Europe/Sofia",
                }
            ]
        }
        self.forecast_response = {
            "daily": {
                "time": [self.target_date],
                "temperature_2m_max": [22.5],
                "temperature_2m_min": [11.0],
                "precipitation_sum": [1.2],
                "precipitation_probability_max": [35],
                "wind_speed_10m_max": [18.0],
                "weather_code": [2],
            },
            "hourly": {
                "time": [
                    f"{self.target_date}T18:00",
                    f"{self.target_date}T19:00",
                ],
                "temperature_2m": [16.0, 12.5],
                "precipitation": [0.0, 0.2],
                "precipitation_probability": [10, 25],
                "wind_speed_10m": [12.0, 15.0],
                "weather_code": [2, 3],
            },
        }

    def mock_api(self):
        """Return mocked geocoding and forecast responses."""
        return patch(
            "backend.services.weather_service._request_json",
            side_effect=[
                self.location_response,
                self.forecast_response,
                self.location_response,
                self.forecast_response,
            ],
        )

    def test_returns_daily_forecast_and_reuses_cached_value(self):
        """Return forecast fields and avoid repeat API calls while cached."""
        with self.mock_api() as request_mock:
            forecast = get_weather(f" {self.location_query} ", self.target_date)
            cached = get_weather(self.location_query.lower(), self.target_date)

        self.assertEqual(forecast["location"], "Sofia, Sofia City, Bulgaria")
        self.assertEqual(forecast["temperature_max_c"], 22.5)
        self.assertEqual(forecast["precipitation_mm"], 1.2)
        self.assertEqual(forecast["wind_speed_max_kmh"], 18.0)
        self.assertEqual(
            forecast["attribution"],
            "Weather data by Open-Meteo (CC BY 4.0).",
        )
        self.assertEqual(cached, forecast)
        self.assertEqual(request_mock.call_count, 2)

    def test_hourly_lookup_reuses_daily_forecast_and_returns_requested_hour(self):
        """Serve a later hour from the cached daily response without API calls."""
        with self.mock_api() as request_mock:
            get_weather(self.location_query, self.target_date)
            hourly = get_weather(
                self.location_query.lower(), self.target_date, "19:00"
            )

        self.assertEqual(hourly["time"], f"{self.target_date}T19:00")
        self.assertEqual(hourly["temperature_c"], 12.5)
        self.assertEqual(hourly["precipitation_probability_percent"], 25)
        self.assertEqual(request_mock.call_count, 2)

    def test_rejects_invalid_request_without_calling_api(self):
        """Reject malformed inputs before any outbound request."""
        with patch(
            "backend.services.weather_service._request_json"
        ) as request_mock:
            for location, target_date, hour in (
                (" ", self.target_date, None),
                ("Sofia", "not-a-date", None),
                ("Sofia", self.target_date, "19:30"),
            ):
                with self.subTest(
                    location=location, date=target_date, hour=hour
                ):
                    with self.assertRaises(ValidationError):
                        get_weather(location, target_date, hour)

        request_mock.assert_not_called()

    def test_reports_dates_outside_the_available_forecast(self):
        """Report when the requested date is absent from the returned horizon."""
        old_date = (date.today() - timedelta(days=1)).isoformat()
        self.forecast_response["daily"]["time"] = [self.target_date]

        with patch(
            "backend.services.weather_service._request_json",
            side_effect=[
                self.location_response,
                self.forecast_response,
            ],
        ):
            with self.assertRaisesRegex(WeatherAPIError, "outside the available"):
                get_weather(self.location_query, old_date)

    def test_expired_forecast_is_fetched_again(self):
        """Fetch again after the cache TTL elapses."""
        clock = [1000.0]
        with patch.object(
            weather_service.time, "monotonic", side_effect=lambda: clock[0]
        ), self.mock_api() as request_mock:
            get_weather(self.location_query, self.target_date)
            clock[0] += weather_service.CACHE_TTL_SECONDS + 1
            get_weather(self.location_query, self.target_date)

        self.assertEqual(request_mock.call_count, 4)


if __name__ == "__main__":
    unittest.main()
