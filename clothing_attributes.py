from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator


Category = Literal["top", "bottom", "outerwear", "shoes", "accessory", "dress"]
Style = Literal["casual", "sport", "smart_casual", "formal", "business", "classic"]
Formality = Literal["very_casual", "casual", "smart_casual", "business", "formal"]
Season = Literal["spring", "summer", "autumn", "winter"]
HexColor = Annotated[
    str,
    Field(pattern=r"^#[0-9A-Fa-f]{6}$"),
]


class ClothingColor(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    hex: HexColor


class ClothingAttributes(BaseModel):
    category: Category
    colors: list[ClothingColor] = Field(min_length=1, max_length=6)
    warmth: Annotated[int, Field(ge=1, le=5)]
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
    def normalize_hex(cls, colors: list[ClothingColor]) -> list[ClothingColor]:
        for color in colors:
            color.hex = color.hex.upper()
        return colors
