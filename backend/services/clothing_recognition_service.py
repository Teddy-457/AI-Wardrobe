import logging
from pathlib import Path
from typing import Any

from ollama import RequestError, ResponseError, chat
from pydantic import ValidationError

from clothing_attributes import ClothingAttributes


LOGGER = logging.getLogger(__name__)
MODEL_NAME = "qwen2.5vl:7b"
NUM_PREDICT = 1024
MAX_ATTEMPTS = 2

SYSTEM_PROMPT = """
Analyze the clothing item in the image and return only the requested structured
attributes. Describe the garment, not the person wearing it. Use concise
lowercase values. Return a colors array with a color name and a valid six-digit
HEX value for each color, and estimate warmth from 1 to 5.
Evaluate seasons independently. Include every season for which the garment is
reasonably suitable, including plausible layering use, but avoid claiming all
seasons without evidence. Select only spring, summer, autumn, or winter.
List weather conditions conservatively. Use only values accepted by the schema.
"""


class ClothingRecognitionError(RuntimeError):
    """Raised when the model cannot return valid clothing attributes."""


def analyze_clothing_image(image_path: Path) -> ClothingAttributes:
    """Analyze one prepared clothing image using Ollama structured output."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Analyze this clothing item and return its attributes.",
            "images": [str(image_path)],
        },
    ]

    for attempt in range(MAX_ATTEMPTS):
        try:
            response = chat(
                model=MODEL_NAME,
                messages=messages,
                format=ClothingAttributes.model_json_schema(),
                think=False,
                options={"temperature": 0, "num_predict": NUM_PREDICT},
            )
        except (RequestError, ResponseError) as error:
            raise ClothingRecognitionError(
                f"Ollama could not analyze the image with {MODEL_NAME!r}: {error}"
            ) from error

        content = response.message.content
        if content:
            try:
                attributes = ClothingAttributes.model_validate_json(content)
            except ValidationError as error:
                validation_error = error
            else:
                return attributes
        else:
            validation_error = None

        if attempt + 1 < MAX_ATTEMPTS:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "The previous output was empty or failed schema validation. "
                        "Return a complete response that exactly matches the "
                        "provided JSON schema."
                    ),
                }
            )
            LOGGER.warning(
                "Clothing recognition output was invalid on attempt %s/%s%s",
                attempt + 1,
                MAX_ATTEMPTS,
                f": {validation_error}" if validation_error else "",
            )

    raise ClothingRecognitionError(
        "Clothing recognition failed after one retry. "
        "Please enter the clothing attributes manually."
    )
