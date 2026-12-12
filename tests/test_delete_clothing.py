import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import delete_clothing_item


deleted = delete_clothing_item(2)

if deleted:
    print("Clothing item deleted successfully!")
else:
    print("Clothing item not found.")
