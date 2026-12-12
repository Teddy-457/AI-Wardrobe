import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import add_clothing_item
from pydantic import ValidationError


new_item = add_clothing_item(
    image_hash="a" * 64,
    image_path="storage/clothing_images/test_tshirt.jpg",
    category="top",
    colors=[{"name": "black", "hex": "#000000"}, {"name": "white", "hex": "#FFFFFF"}],
    warmth=2,
    style="casual",
    formality="casual",
    patterns=["plain"],
    seasons=["spring", "summer", "autumn"],
    weather_suitability=["warm", "dry"]
)

print("Clothing item added successfully!")
print("ID:", new_item.id)
print("Category:", new_item.category)
print("Image hash:", new_item.image_hash)
print("Colors:", new_item.colors)
print("Warmth:", new_item.warmth)
print("Formality:", new_item.formality)
print("Seasons:", new_item.seasons)
print("Weather suitability:", new_item.weather_suitability)

try:
    add_clothing_item(
        image_hash="b" * 64,
        image_path="storage/clothing_images/test.jpg",
        category="",
        colors=[{"name": "black", "hex": "#000000"}],
        warmth=2,
        style="casual",
        formality="casual"
    )

except ValidationError as error:
    print("\nInvalid clothing item rejected!")
    print(error)
