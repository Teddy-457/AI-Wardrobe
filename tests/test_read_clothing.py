import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import get_all_clothing_items


clothing_items = get_all_clothing_items()

if clothing_items:
    for item in clothing_items:
        print("----------------------")
        print("ID:", item.id)
        print("Category:", item.category)
        print("Image hash:", item.image_hash)
        print("Colors:", item.colors)
        print("Warmth:", item.warmth)
        print("Style:", item.style)
        print("Formality:", item.formality)
        print("Patterns:", item.patterns)
        print("Seasons:", item.seasons)
        print("Weather suitability:", item.weather_suitability)
else:
    print("The wardrobe is empty.")
