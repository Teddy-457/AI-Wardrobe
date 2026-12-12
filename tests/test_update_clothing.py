import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import update_clothing_item


updated_item = update_clothing_item(
    2,
    colors=[{"name": "blue", "hex": "#0000FF"}],
    warmth=3,
    style="sport",
    patterns=["plain"]
)
if updated_item:
    print("Clothing item updated successfully!")
    print("ID:", updated_item.id)
    print("Category:", updated_item.category)
    print("Colors:", updated_item.colors)
    print("Warmth:", updated_item.warmth)
    print("Style:", updated_item.style)
    print("Patterns:", updated_item.patterns)
else:
    print("Clothing item not found.")
