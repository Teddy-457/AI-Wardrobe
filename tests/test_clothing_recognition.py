import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.services.clothing_recognition_service import (
    ClothingRecognitionError,
    analyze_clothing_image,
)


VALID_ATTRIBUTES = {
    "category": "bottom",
    "colors": [{"name": "black", "hex": "#000000"}],
    "warmth": 3,
    "style": "casual",
    "formality": "casual",
    "patterns": [],
    "seasons": ["spring", "autumn", "winter"],
    "weather_suitability": ["cool", "mild"],
}


def model_response(content: str) -> SimpleNamespace:
    return SimpleNamespace(message=SimpleNamespace(content=content))


class ClothingRecognitionTests(unittest.TestCase):
    @patch("backend.services.clothing_recognition_service.chat")
    def test_valid_structured_output_is_parsed(self, chat_mock) -> None:
        chat_mock.return_value = model_response(json.dumps(VALID_ATTRIBUTES))

        result = analyze_clothing_image(Path("prepared-image.jpg"))

        self.assertEqual(result.category, "bottom")
        self.assertEqual(result.colors[0].hex, "#000000")
        self.assertEqual(chat_mock.call_count, 1)
        self.assertIn("format", chat_mock.call_args.kwargs)

    @patch("backend.services.clothing_recognition_service.chat")
    def test_invalid_structured_output_is_retried_once(self, chat_mock) -> None:
        chat_mock.side_effect = [
            model_response("{invalid json"),
            model_response(json.dumps(VALID_ATTRIBUTES)),
        ]

        result = analyze_clothing_image(Path("prepared-image.jpg"))

        self.assertEqual(result.category, "bottom")
        self.assertEqual(chat_mock.call_count, 2)

    @patch("backend.services.clothing_recognition_service.chat")
    def test_second_invalid_response_requests_manual_entry(self, chat_mock) -> None:
        chat_mock.return_value = model_response("{invalid json")

        with self.assertRaisesRegex(ClothingRecognitionError, "manually"):
            analyze_clothing_image(Path("prepared-image.jpg"))

        self.assertEqual(chat_mock.call_count, 2)


if __name__ == "__main__":
    unittest.main()
