
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


Category = Literal["top", "bottom", "outerwear", "shoes", "accessory", "dress"]
Style = Literal["casual", "sport", "smart_casual", "formal", "business", "classic"]
Formality = Literal["very_casual", "casual", "smart_casual", "business", "formal"]
Season = Literal["spring", "summer", "autumn", "winter"]


class ClothingColorSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=32)
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class ClothingItemSchema(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    image_hash: str = Field(pattern=r"^[0-9A-Fa-f]{64}$")
    image_path: str = Field(min_length=1, max_length=500)
    category: Category
    colors: list[ClothingColorSchema] = Field(min_length=1, max_length=6)
    warmth: int = Field(ge=1, le=5)
    style: Style
    formality: Formality
    patterns: list[str] = Field(default_factory=list, max_length=8)
    seasons: list[Season] = Field(default_factory=list, max_length=4)
    weather_suitability: list[str] = Field(default_factory=list, max_length=6)

    @field_validator("category", "style", "formality", mode="before")
    @classmethod
    def normalize_enum(cls, value: str) -> str:
        return value.strip().lower().replace("-", "_").replace(" ", "_")

    @field_validator("colors")
    @classmethod
    def normalize_hex(cls, colors: list[ClothingColorSchema]) -> list[ClothingColorSchema]:
        for color in colors:
            color.hex = color.hex.upper()
        return colors


class WardrobeSearchSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    category: Category
    warmth: int = Field(ge=1, le=5, strict=True)
    style: Style

    @field_validator("category", "style", mode="before")
    @classmethod
    def normalize_enum(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().lower().replace("-", "_").replace(" ", "_")
        return value
