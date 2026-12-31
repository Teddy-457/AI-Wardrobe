"""Filter and rank wardrobe items into weather-appropriate outfit candidates."""

import colorsys
import heapq
import itertools
import math
import re
import unicodedata
from typing import Any, Iterator, Mapping, Optional, Sequence, Union

from pydantic import ValidationError

from backend.schemas.clothing_schema import ClothingItemSchema
from backend.schemas.outfit_request_schema import OutfitRequest

MAX_CANDIDATES = 5
MAX_WARMTH_DIFFERENCE = 1
RAIN_PROBABILITY_THRESHOLD = 50
RAIN_AMOUNT_THRESHOLD_MM = 1.0
HIGH_WIND_THRESHOLD_KMH = 30.0

_NEGATION_PREFIXES = (
    "do not want",
    "don t want",
    "dont want",
    "cannot wear",
    "can t wear",
    "cant wear",
    "не искам",
    "не мога",
    "without",
    "избягвам",
    "avoid",
    "без",
    "not",
    "no",
)
_THERMAL_LABELS = {"warm", "mild", "cool", "cold"}
_RAIN_LABELS = {
    "rain",
    "rainy",
    "wet",
    "waterproof",
    "water resistant",
    "water-resistant",
}
_WIND_LABELS = {"windy", "windproof", "wind resistant", "wind-resistant"}


class OutfitRecommendationError(ValueError):
    """Raised when request, forecast, or wardrobe data cannot be processed."""


def _value(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    return " ".join(normalized.split())


def _constraint_term(constraint: str) -> str:
    normalized = _normalize_text(constraint)
    for prefix in _NEGATION_PREFIXES:
        if normalized.startswith(prefix + " "):
            return normalized[len(prefix):].strip()
    return normalized


def _prepare_item(item: Any) -> dict[str, Any]:
    item_id = _value(item, "id")
    if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id < 1:
        raise OutfitRecommendationError(
            "Every wardrobe item must have a persisted positive integer id."
        )

    fields = (
        "image_hash",
        "image_path",
        "category",
        "colors",
        "warmth",
        "style",
        "formality",
        "patterns",
        "seasons",
        "weather_suitability",
    )
    raw_fields = {field: _value(item, field) for field in fields}
    for enum_field in ("category", "style", "formality"):
        if not isinstance(raw_fields[enum_field], str):
            raise OutfitRecommendationError(
                f"Wardrobe item {item_id} has invalid {enum_field!r}."
            )
    try:
        attributes = ClothingItemSchema.model_validate(raw_fields)
    except ValidationError as error:
        raise OutfitRecommendationError(
            f"Wardrobe item {item_id} has invalid attributes: {error}"
        ) from error

    output = {
        "id": item_id,
        "category": attributes.category,
        "colors": [color.model_dump() for color in attributes.colors],
        "warmth": attributes.warmth,
        "style": attributes.style,
        "formality": attributes.formality,
        "patterns": attributes.patterns,
        "weather_suitability": attributes.weather_suitability,
    }
    search_fields = [
        attributes.category,
        *(color.name for color in attributes.colors),
        *attributes.patterns,
        *attributes.weather_suitability,
    ]
    return {
        "output": output,
        "search_fields": tuple(_normalize_text(field) for field in search_fields),
        "colors": tuple(_color_data(color.hex) for color in attributes.colors),
        "warmth": attributes.warmth,
        "category": attributes.category,
        "style": attributes.style,
        "formality": attributes.formality,
        "weather_suitability": tuple(
            _normalize_text(label) for label in attributes.weather_suitability
        ),
    }


def _linearize_srgb(channel: float) -> float:
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def _lab_component(channel: float) -> float:
    delta = 6 / 29
    if channel > delta ** 3:
        return channel ** (1 / 3)
    return channel / (3 * delta ** 2) + 4 / 29


def _rgb_to_lab(red: float, green: float, blue: float) -> tuple[float, float, float]:
    red, green, blue = (
        _linearize_srgb(channel) for channel in (red, green, blue)
    )
    x = (0.4124564 * red + 0.3575761 * green + 0.1804375 * blue) / 0.95047
    y = 0.2126729 * red + 0.7151522 * green + 0.0721750 * blue
    z = (0.0193339 * red + 0.1191920 * green + 0.9503041 * blue) / 1.08883
    x, y, z = (_lab_component(channel) for channel in (x, y, z))
    return (
        116 * y - 16,
        500 * (x - y),
        200 * (y - z),
    )


def _color_data(hex_color: str) -> tuple[float, float, float, float, float, bool]:
    rgb = tuple(int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5))
    hue, lightness, saturation = colorsys.rgb_to_hls(*rgb)
    neutral = saturation < 0.12 or lightness < 0.08 or lightness > 0.92
    return hue * 360, *_rgb_to_lab(*rgb), saturation, neutral


def _color_pair_score(
    first: tuple[float, float, float, float, float, bool],
    second: tuple[float, float, float, float, float, bool],
) -> float:
    if first[5] or second[5]:
        return 1.0

    hue_distance = abs(first[0] - second[0])
    hue_distance = min(hue_distance, 360 - hue_distance)
    if hue_distance <= 30:
        harmony = 0.9
    elif 110 <= hue_distance <= 140:
        harmony = 0.8
    elif hue_distance >= 150:
        harmony = 1.0
    elif hue_distance <= 60:
        harmony = 0.65
    else:
        harmony = 0.5

    delta_e = math.sqrt(
        (first[1] - second[1]) ** 2
        + (first[2] - second[2]) ** 2
        + (first[3] - second[3]) ** 2
    )
    distance_score = max(0.0, 1 - delta_e / 100)
    return 0.7 * harmony + 0.3 * distance_score


def _color_harmony(outfit: Sequence[dict[str, Any]]) -> float:
    pair_scores = []
    for first, second in itertools.combinations(outfit, 2):
        pair_scores.extend(
            _color_pair_score(first_color, second_color)
            for first_color in first["colors"]
            for second_color in second["colors"]
        )
    if not pair_scores:
        return 0.0
    return sum(pair_scores) / len(pair_scores)


def _number(
    forecast: Mapping[str, Any], key: str, *, required: bool = False
) -> Optional[float]:
    value = forecast.get(key)
    if value is None and not required:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise OutfitRecommendationError(
            f"Forecast field {key!r} must be a number."
        )
    if not math.isfinite(value):
        raise OutfitRecommendationError(
            f"Forecast field {key!r} must be finite."
        )
    return float(value)


def _target_warmth(high_temperature: float) -> tuple[int, str]:
    if high_temperature >= 25:
        return 1, "warm"
    if high_temperature >= 18:
        return 2, "mild"
    if high_temperature >= 10:
        return 3, "cool"
    if high_temperature >= 3:
        return 4, "cold"
    return 5, "cold"


def _weather_fit(
    outfit: Sequence[dict[str, Any]],
    target_warmth: int,
    expected_thermal_label: str,
    rain_expected: bool,
    high_wind_expected: bool,
) -> float:
    scores = []
    has_outerwear = any(item["category"] == "outerwear" for item in outfit)
    for item in outfit:
        labels = set(item["weather_suitability"])
        if not labels:
            scores.append(0.75)
            continue

        score = 1.0
        thermal_labels = labels & _THERMAL_LABELS
        if thermal_labels and expected_thermal_label not in thermal_labels:
            score = 0.5

        rain_labels = labels & _RAIN_LABELS
        if rain_expected:
            if "dry" in labels and not rain_labels:
                score = min(score, 0.25)
            elif not rain_labels:
                score = min(score, 0.7)

        wind_labels = labels & _WIND_LABELS
        if high_wind_expected and "calm" in labels and not wind_labels:
            score = min(score, 0.5)
        scores.append(score)

    fit = sum(scores) / len(scores)
    if (rain_expected or target_warmth >= 4) and not has_outerwear:
        fit = min(fit, 0.6)
    return fit


def _candidate(
    outfit: Sequence[dict[str, Any]],
    target_warmth: int,
    expected_thermal_label: str,
    rain_expected: bool,
    high_wind_expected: bool,
) -> dict[str, Any]:
    color_fit = _color_harmony(outfit)
    warmth_fit = sum(
        max(0.0, 1 - abs(item["warmth"] - target_warmth) / 2)
        for item in outfit
    ) / len(outfit)
    weather_fit = _weather_fit(
        outfit,
        target_warmth,
        expected_thermal_label,
        rain_expected,
        high_wind_expected,
    )

    breakdown = {
        "color_harmony": round(color_fit * 35, 2),
        "style_match": 15.0,
        "formality_match": 15.0,
        "warmth_match": round(warmth_fit * 30, 2),
        "weather_suitability": round(weather_fit * 5, 2),
    }
    score = round(sum(breakdown.values()), 2)
    return {
        "item_ids": [item["output"]["id"] for item in outfit],
        "items": [item["output"] for item in outfit],
        "score": score,
        "score_breakdown": breakdown,
    }


def _combinations(
    items_by_category: Mapping[str, Sequence[dict[str, Any]]],
) -> Iterator[tuple[dict[str, Any], ...]]:
    shoes = items_by_category["shoes"]
    outerwear_options = [None, *items_by_category["outerwear"]]

    for top, bottom, shoe in itertools.product(
        items_by_category["top"],
        items_by_category["bottom"],
        shoes,
    ):
        for outerwear in outerwear_options:
            outfit = (top, bottom, shoe)
            if outerwear is not None:
                outfit += (outerwear,)
            yield outfit

    for dress, shoe in itertools.product(items_by_category["dress"], shoes):
        for outerwear in outerwear_options:
            outfit = (dress, shoe)
            if outerwear is not None:
                outfit += (outerwear,)
            yield outfit


def _forecast_profile(
    forecast: Mapping[str, Any],
) -> tuple[int, str, bool, bool]:
    if not isinstance(forecast, Mapping):
        raise OutfitRecommendationError("Forecast must be a mapping.")
    high_temperature = _number(
        forecast, "temperature_max_c", required=True
    )
    if high_temperature is None:
        raise OutfitRecommendationError(
            "Forecast field 'temperature_max_c' is required."
        )
    precipitation = _number(forecast, "precipitation_mm")
    rain_probability = _number(
        forecast, "precipitation_probability_max_percent"
    )
    wind_speed = _number(forecast, "wind_speed_max_kmh")
    if precipitation is not None and precipitation < 0:
        raise OutfitRecommendationError("Precipitation cannot be negative.")
    if rain_probability is not None and not 0 <= rain_probability <= 100:
        raise OutfitRecommendationError(
            "Precipitation probability must be between 0 and 100."
        )
    if wind_speed is not None and wind_speed < 0:
        raise OutfitRecommendationError("Wind speed cannot be negative.")

    target_warmth, thermal_label = _target_warmth(high_temperature)
    rain_expected = (
        (rain_probability is not None
         and rain_probability >= RAIN_PROBABILITY_THRESHOLD)
        or (precipitation is not None
            and precipitation >= RAIN_AMOUNT_THRESHOLD_MM)
    )
    high_wind_expected = (
        wind_speed is not None and wind_speed >= HIGH_WIND_THRESHOLD_KMH
    )
    return target_warmth, thermal_label, rain_expected, high_wind_expected


def _eligible_groups(
    prepared: Sequence[dict[str, Any]],
    request: OutfitRequest,
    target_warmth: int,
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    constraints = [
        (constraint, _constraint_term(constraint))
        for constraint in request.constraints
    ]
    unresolved_constraints = [
        original
        for original, term in constraints
        if not any(
            f" {term} " in f" {field} "
            for item in prepared
            for field in item["search_fields"]
        )
    ]
    constrained_items = [
        item
        for item in prepared
        if not any(
            term
            and any(f" {term} " in f" {field} " for field in item["search_fields"])
            for _, term in constraints
        )
    ]
    eligible = [
        item
        for item in constrained_items
        if item["style"] == request.style
        and item["formality"] == request.formality
        and abs(item["warmth"] - target_warmth) <= MAX_WARMTH_DIFFERENCE
    ]
    items_by_category = {
        category: sorted(
            (item for item in eligible if item["category"] == category),
            key=lambda item: item["output"]["id"],
        )
        for category in ("top", "bottom", "shoes", "dress", "outerwear")
    }
    return items_by_category, unresolved_constraints


def _rank_candidates(
    items_by_category: Mapping[str, Sequence[dict[str, Any]]],
    target_warmth: int,
    thermal_label: str,
    rain_expected: bool,
    high_wind_expected: bool,
) -> list[dict[str, Any]]:
    candidates = heapq.nsmallest(
        MAX_CANDIDATES,
        (
            _candidate(
                outfit,
                target_warmth,
                thermal_label,
                rain_expected,
                high_wind_expected,
            )
            for outfit in _combinations(items_by_category)
        ),
        key=lambda result: (-result["score"], result["item_ids"]),
    )
    return candidates


def generate_outfit_candidates(
    request: Union[OutfitRequest, Mapping[str, Any]],
    forecast: Mapping[str, Any],
    items: Optional[Sequence[Any]] = None,
) -> dict[str, Any]:
    """Return up to five scored outfits and constraints the data cannot resolve.

    Pass items explicitly for a pure lookup; when omitted, all wardrobe records
    are loaded through the existing wardrobe service.
    """
    if not isinstance(request, OutfitRequest):
        request = OutfitRequest.model_validate(request)
    if items is None:
        # pylint: disable-next=import-outside-toplevel
        from backend.services.wardrobe_service import get_all_clothing_items

        items = get_all_clothing_items()

    target_warmth, thermal_label, rain_expected, high_wind_expected = (
        _forecast_profile(forecast)
    )
    prepared = [_prepare_item(item) for item in items]
    items_by_category, unresolved_constraints = _eligible_groups(
        prepared, request, target_warmth
    )
    candidates = _rank_candidates(
        items_by_category,
        target_warmth,
        thermal_label,
        rain_expected,
        high_wind_expected,
    )
    return {
        "candidates": candidates,
        "unresolved_constraints": unresolved_constraints,
        "target_warmth": target_warmth,
    }


def _validated_outfit_items(
    request: OutfitRequest,
    item_ids: Sequence[int],
    prepared: Sequence[dict[str, Any]],
    target_warmth: int,
) -> list[dict[str, Any]]:
    if not isinstance(item_ids, Sequence) or isinstance(item_ids, (str, bytes)):
        raise OutfitRecommendationError("Outfit item_ids must be a sequence.")
    if not 2 <= len(item_ids) <= 4:
        raise OutfitRecommendationError(
            "An outfit must contain between two and four item IDs."
        )
    if any(
        isinstance(item_id, bool) or not isinstance(item_id, int) or item_id < 1
        for item_id in item_ids
    ):
        raise OutfitRecommendationError(
            "Every outfit item ID must be a positive integer."
        )
    if len(set(item_ids)) != len(item_ids):
        raise OutfitRecommendationError("An outfit cannot repeat an item.")

    by_id = {item["output"]["id"]: item for item in prepared}
    if any(item_id not in by_id for item_id in item_ids):
        raise OutfitRecommendationError(
            "Every proposed outfit item must exist in the wardrobe."
        )

    eligible_groups, _ = _eligible_groups(prepared, request, target_warmth)
    eligible_ids = {
        item["output"]["id"]
        for group in eligible_groups.values()
        for item in group
    }
    if any(item_id not in eligible_ids for item_id in item_ids):
        raise OutfitRecommendationError(
            "Every proposed item must match the request, constraints, and warmth."
        )

    selected = [by_id[item_id] for item_id in item_ids]
    categories = [item["category"] for item in selected]
    core_categories = [
        category
        for category in ("top", "bottom", "dress", "shoes")
        if category in categories
    ]
    if (
        categories.count("outerwear") > 1
        or len(categories) != len(core_categories) + categories.count("outerwear")
        or core_categories not in (
            ["top", "bottom", "shoes"],
            ["dress", "shoes"],
        )
    ):
        raise OutfitRecommendationError(
            "Outfit must contain top, bottom, and shoes or dress and shoes, "
            "with at most one outerwear item."
        )

    return selected


def rescore_outfit_candidate(
    request: Union[OutfitRequest, Mapping[str, Any]],
    forecast: Mapping[str, Any],
    item_ids: Sequence[int],
    items: Optional[Sequence[Any]] = None,
) -> dict[str, Any]:
    """Revalidate and rescore a proposed outfit using the normal candidate rules."""
    if not isinstance(request, OutfitRequest):
        request = OutfitRequest.model_validate(request)
    if items is None:
        # pylint: disable-next=import-outside-toplevel
        from backend.services.wardrobe_service import get_all_clothing_items

        items = get_all_clothing_items()

    target_warmth, thermal_label, rain_expected, high_wind_expected = (
        _forecast_profile(forecast)
    )
    prepared = [_prepare_item(item) for item in items]
    selected = _validated_outfit_items(
        request, item_ids, prepared, target_warmth
    )
    category_order = {
        "top": 0,
        "bottom": 1,
        "dress": 0,
        "shoes": 2,
        "outerwear": 3,
    }
    selected.sort(key=lambda item: category_order[item["category"]])
    return _candidate(
        selected,
        target_warmth,
        thermal_label,
        rain_expected,
        high_wind_expected,
    )
