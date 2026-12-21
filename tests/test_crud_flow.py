import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.wardrobe_service import (
    add_clothing_item,
    delete_clothing_item,
    get_all_clothing_items,
    get_clothing_item_by_hash,
    get_clothing_item_by_id,
    update_clothing_item,
)

TEST_HASH = "c" * 64

# Чистим следи от предишно прекъснато пускане
old_item = get_clothing_item_by_hash(TEST_HASH)
if old_item:
    delete_clothing_item(old_item.id)

item = add_clothing_item(
    image_hash=TEST_HASH,
    image_path="storage/clothing_images/test_crud.jpg",
    category="bottom",
    colors=[{"name": "blue", "hex": "#0000FF"}],
    warmth=3,
    style="casual",
    formality="casual",
    patterns=["plain"],
    seasons=["autumn", "winter"],
    weather_suitability=["cold"],
)
item_id = item.id
print("Create: OK (id =", item_id, ")")

try:
    found = get_clothing_item_by_id(item_id)
    assert found is not None and found.image_hash == TEST_HASH
    print("Get by id: OK")

    assert any(clothing.id == item_id for clothing in get_all_clothing_items())
    print("Get all: OK")

    updated = update_clothing_item(item_id, warmth=4, style="sport")
    assert updated.warmth == 4 and updated.style == "sport"
    assert updated.category == "bottom"
    assert get_clothing_item_by_id(item_id).warmth == 4
    print("Update: OK")
finally:
    deleted = delete_clothing_item(item_id)

assert deleted
assert get_clothing_item_by_id(item_id) is None
assert not delete_clothing_item(item_id)
print("Delete: OK")

print("CRUD flow works!")