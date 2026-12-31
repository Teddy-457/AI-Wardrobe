import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import get_clothing_item_by_hash


found = get_clothing_item_by_hash("a" * 64)
missing = get_clothing_item_by_hash("b" * 64)

print("Existing hash:", "found" if found else "not found")
print("Unknown hash:", "found" if missing else "not found")

assert missing is None