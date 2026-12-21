"""Схема на заявката за тоалет, извлечена от свободния текст на потребителя."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from clothing_attributes import Formality, Style

Occasion = Literal[
    "everyday",
    "university",
    "work",
    "business_meeting",
    "date",
    "party",
    "formal_event",
    "sport",
    "travel",
]

Constraint = Annotated[str, Field(min_length=1, max_length=60)]


class OutfitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occasion: Occasion
    style: Style
    formality: Formality
    constraints: list[Constraint] = Field(default_factory=list, max_length=5)

    @field_validator("occasion", "style", "formality", mode="before")
    @classmethod
    def normalize_enum(cls, value):
        if isinstance(value, str):
            return value.strip().lower().replace("-", "_").replace(" ", "_")
        return value

    @field_validator("constraints", mode="before")
    @classmethod
    def clean_constraints(cls, value):
        if isinstance(value, list):
            return [item.strip() for item in value if isinstance(item, str)]
        return value