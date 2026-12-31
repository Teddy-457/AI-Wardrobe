"""Tests for deterministic outfit filtering and ranking."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.schemas.outfit_request_schema import OutfitRequest
from backend.services.outfit_recommendation_service import (
    OutfitRecommendationError,
    generate_outfit_candidates,
    rescore_outfit_candidate,
)


def clothing_item(item_id, category, **attributes):
    """Create an ORM-like item with schema-valid fields for tests."""
    color_name = attributes.pop("color_name", "gray")
    hex_color = attributes.pop("hex_color", "#808080")
    item_attributes = {
        "warmth": 2,
        "style": "casual",
        "formality": "casual",
        "patterns": [],
        "seasons": [],
        "weather_suitability": [],
    }
    item_attributes.update(attributes)
    return SimpleNamespace(
        id=item_id,
        image_hash=f"{item_id:064x}",
        image_path=f"storage/{item_id}.jpg",
        category=category,
        colors=[{"name": color_name, "hex": hex_color}],
        **item_attributes,
    )


def outfit_request(style="casual", formality="casual", constraints=None):
    """Create a valid outing request."""
    return OutfitRequest(
        occasion="everyday",
        style=style,
        formality=formality,
        constraints=constraints or [],
    )


def forecast(high=20, precipitation=0, precipitation_probability=0, wind=10):
    """Create a forecast response using the weather-service field names."""
    return {
        "temperature_max_c": high,
        "precipitation_mm": precipitation,
        "precipitation_probability_max_percent": precipitation_probability,
        "wind_speed_max_kmh": wind,
    }


class OutfitRecommendationTests(unittest.TestCase):
    """Verify outfit composition, compatibility filters, and ranking."""

    def test_builds_separates_and_dress_outfits_with_optional_outerwear(self):
        """Generate both supported outfit structures and optional layers."""
        items = [
            clothing_item(1, "top"),
            clothing_item(2, "bottom"),
            clothing_item(3, "shoes"),
            clothing_item(4, "dress"),
            clothing_item(5, "outerwear"),
        ]

        result = generate_outfit_candidates(
            outfit_request(),
            forecast(),
            items,
        )

        self.assertEqual(len(result["candidates"]), 4)
        combinations = {
            tuple(candidate["item_ids"]) for candidate in result["candidates"]
        }
        self.assertEqual(
            combinations,
            {
                (1, 2, 3),
                (1, 2, 3, 5),
                (4, 3),
                (4, 3, 5),
            },
        )

    def test_filters_by_exact_style_and_formality_and_nearby_warmth(self):
        """Drop incompatible styles and items outside the warmth band."""
        items = [
            clothing_item(1, "top", warmth=1),
            clothing_item(2, "top", warmth=2),
            clothing_item(3, "top", warmth=3),
            clothing_item(4, "top", style="sport"),
            clothing_item(5, "top", formality="formal"),
            clothing_item(6, "bottom", warmth=1),
            clothing_item(7, "shoes", warmth=1),
        ]

        result = generate_outfit_candidates(
            outfit_request(),
            forecast(high=26),
            items,
        )

        self.assertEqual(result["target_warmth"], 1)
        self.assertEqual(
            {candidate["item_ids"][0] for candidate in result["candidates"]},
            {1, 2},
        )

    def test_excludes_supported_constraints_and_reports_unresolved_ones(self):
        """Exclude known constraint matches and report unknown garment types."""
        items = [
            clothing_item(1, "top", color_name="white", hex_color="#FFFFFF"),
            clothing_item(2, "top", color_name="black", hex_color="#000000"),
            clothing_item(3, "bottom"),
            clothing_item(4, "shoes"),
        ]

        result = generate_outfit_candidates(
            outfit_request(constraints=["without black", "без пола"]),
            forecast(),
            items,
        )

        self.assertTrue(result["candidates"])
        self.assertTrue(
            all(2 not in candidate["item_ids"] for candidate in result["candidates"])
        )
        self.assertEqual(result["unresolved_constraints"], ["без пола"])

    def test_prefers_neutral_color_harmony_and_returns_at_most_five(self):
        """Rank compatible colors and cap the model-facing candidate count."""
        items = [
            clothing_item(1, "top", color_name="black", hex_color="#000000"),
            clothing_item(2, "top", color_name="red", hex_color="#FF0000"),
            clothing_item(3, "bottom", color_name="red", hex_color="#FF0000"),
            clothing_item(4, "bottom", color_name="red", hex_color="#FF0000"),
            clothing_item(5, "shoes", color_name="red", hex_color="#FF0000"),
            clothing_item(6, "bottom", color_name="red", hex_color="#FF0000"),
        ]

        result = generate_outfit_candidates(
            outfit_request(),
            forecast(),
            items,
        )

        self.assertEqual(len(result["candidates"]), 5)
        self.assertEqual(result["candidates"][0]["item_ids"][0], 1)
        self.assertEqual(
            set(result["candidates"][0]["score_breakdown"]),
            {
                "color_harmony",
                "style_match",
                "formality_match",
                "warmth_match",
                "weather_suitability",
            },
        )

    def test_rain_penalty_prefers_a_rain_suitable_outer_layer(self):
        """Favor weather-suitable outerwear in cold, wet conditions."""
        items = [
            clothing_item(
                1, "top", warmth=5, weather_suitability=["cold", "dry"]
            ),
            clothing_item(
                2, "bottom", warmth=5, weather_suitability=["cold", "dry"]
            ),
            clothing_item(
                3, "shoes", warmth=5, weather_suitability=["cold", "dry"]
            ),
            clothing_item(
                4,
                "outerwear",
                warmth=5,
                weather_suitability=["cold", "waterproof"],
            ),
        ]

        result = generate_outfit_candidates(
            outfit_request(),
            forecast(high=0, precipitation=2, precipitation_probability=80),
            items,
        )

        self.assertEqual(result["candidates"][0]["item_ids"], [1, 2, 3, 4])
        self.assertGreater(
            result["candidates"][0]["score"],
            result["candidates"][1]["score"],
        )

    def test_replacement_is_rescored_and_incompatible_replacements_are_rejected(self):
        """Re-score replacements and enforce the original outfit filters."""
        items = [
            clothing_item(1, "top", color_name="blue", hex_color="#0000FF"),
            clothing_item(2, "bottom", color_name="blue", hex_color="#0000FF"),
            clothing_item(3, "shoes", color_name="blue", hex_color="#0000FF"),
            clothing_item(4, "top", color_name="red", hex_color="#FF0000"),
            clothing_item(5, "top", style="sport"),
            clothing_item(6, "top", warmth=5),
        ]
        request = outfit_request()
        weather = forecast()
        original = generate_outfit_candidates(
            request, weather, items
        )["candidates"][0]

        rescored_original = rescore_outfit_candidate(
            request, weather, original["item_ids"], items
        )
        replacement = rescore_outfit_candidate(
            request, weather, [4, 2, 3], items
        )

        self.assertEqual(rescored_original, original)
        self.assertEqual(replacement["item_ids"], [4, 2, 3])
        self.assertLess(replacement["score"], original["score"])
        for invalid_ids in (
            [5, 2, 3],
            [6, 2, 3],
            [1, 2, 1],
            [1, 2, 999],
            [1, 4, 3],
        ):
            with self.subTest(item_ids=invalid_ids):
                with self.assertRaises(OutfitRecommendationError):
                    rescore_outfit_candidate(
                        request, weather, invalid_ids, items
                    )

    def test_rejects_missing_or_invalid_forecast_temperature(self):
        """Reject missing and non-finite forecast temperatures."""
        items = [
            clothing_item(1, "top"),
            clothing_item(2, "bottom"),
            clothing_item(3, "shoes"),
        ]

        with self.assertRaises(OutfitRecommendationError):
            generate_outfit_candidates(
                outfit_request(),
                {"precipitation_mm": 0},
                items,
            )

        with self.assertRaises(OutfitRecommendationError):
            generate_outfit_candidates(
                outfit_request(),
                forecast(high=float("nan")),
                items,
            )


if __name__ == "__main__":
    unittest.main()
