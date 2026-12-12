import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError
from backend.schemas.clothing_schema import ClothingItemSchema


clothing_data = {
    "image_hash": "a" * 64,
    "image_path": "storage/clothing_images/test_tshirt.jpg",
    "category": "top",
    "colors": [{"name": "black", "hex": "#000000"}, {"name": "white", "hex": "#FFFFFF"}],
    "warmth": 2,
    "style": "casual",
    "formality": "casual",
    "patterns": ["plain"],
    "seasons": ["spring", "summer", "autumn"],
    "weather_suitability": ["warm", "dry"]
}


clothing_item = ClothingItemSchema(**clothing_data)

print("Validation successful!")
print(clothing_item.model_dump())


from pydantic import ValidationError


invalid_data = {
    "image_hash": "a" * 64,
    "image_path": "storage/clothing_images/test.jpg",
    "category": "top",
    "colors": "White",
    "warmth": 2,
    "style": "casual",
    "formality": "casual",
    "seasons": ["summer"]
}

try:
    ClothingItemSchema(**invalid_data)

except ValidationError as error:
    print("\nInvalid data rejected successfully!")
    print(error)

# Test: празна категория трябва да бъде отхвърлена

empty_category_data = {
    "image_hash": "a" * 64,
    "image_path": "storage/clothing_images/test.jpg",
    "category": "",
    "colors": [{"name": "black", "hex": "#000000"}],
    "warmth": 2,
    "style": "casual",
    "formality": "casual"
}

try:
    ClothingItemSchema(**empty_category_data)

except ValidationError as error:
    print("\nEmpty category rejected successfully!")
    print(error)


whitespace_data = {
    "image_hash": "a" * 64,
    "image_path": " storage/clothing_images/test.jpg ",
    "category": " top ",
    "colors": [{"name": " black ", "hex": "#000000"}],
    "warmth": 2,
    "style": " casual ",
    "formality": " casual "
}

item = ClothingItemSchema(**whitespace_data)

print("\nWhitespace test:")
print(f"Category: '{item.category}'")
print(f"Colors: {item.colors}")

extra_field_data = {
    "image_hash": "a" * 64,
    "image_path": "storage/clothing_images/test.jpg",
    "category": "top",
    "colors": [{"name": "black", "hex": "#000000"}],
    "warmth": 2,
    "style": "casual",
    "formality": "casual",
    "material": "cotton"
}

try:
    ClothingItemSchema(**extra_field_data)

except ValidationError as error:
    print("\nExtra field rejected successfully!")
    print(error)

