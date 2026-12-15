import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from unittest.mock import patch

from clothing_attributes import ClothingAttributes
from image_processor import compute_sha256, resize_image
from backend.services.upload_service import STORAGE_DIR, upload_clothing_image
from backend.services.wardrobe_service import (
    delete_clothing_item,
    get_clothing_item_by_hash,
)


source = "storage/clothing_images/test_tshirt.jpg"

FAKE_ATTRIBUTES = ClothingAttributes(
    category="top",
    colors=[{"name": "white", "hex": "#FFFFFF"}],
    warmth=2,
    style="casual",
    formality="casual",
    patterns=["plain"],
    seasons=["spring", "summer"],
    weather_suitability=["warm"],
)


def clean_up(image_hash):
    old_item = get_clothing_item_by_hash(image_hash)
    if old_item:
        delete_clothing_item(old_item.id)
    (STORAGE_DIR / f"{image_hash}.jpg").unlink(missing_ok=True)


# Намираме хеша, който ще получи тестовата снимка, и чистим следи от стари пускания
check_path = STORAGE_DIR / "tmp_check.jpg"
resize_image(source, check_path)
image_hash = compute_sha256(check_path)
check_path.unlink()
clean_up(image_hash)

with patch(
    "backend.services.upload_service.analyze_clothing_image",
    return_value=FAKE_ATTRIBUTES,
) as model_mock:
    first_item, first_cached = upload_clothing_image(source)
    second_item, second_cached = upload_clothing_image(source)

print("First upload:  id =", first_item.id, "| from cache:", first_cached)
print("Second upload: id =", second_item.id, "| from cache:", second_cached)
print("Model calls:", model_mock.call_count)
print("Saved path:", first_item.image_path)

assert first_cached is False
assert second_cached is True
assert first_item.id == second_item.id
assert model_mock.call_count == 1
assert first_item.image_path == f"storage/clothing_images/{image_hash}.jpg"
assert (STORAGE_DIR / f"{image_hash}.jpg").is_file()
assert not list(STORAGE_DIR.glob("tmp_*.jpg"))

clean_up(image_hash)

print("Upload flow works!")