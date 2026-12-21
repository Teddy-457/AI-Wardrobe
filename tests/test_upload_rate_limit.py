import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from clothing_attributes import ClothingAttributes
from image_processor import compute_sha256, resize_image
from backend.services.guardrails import RateLimiter, RateLimitExceeded
from backend.services.upload_service import STORAGE_DIR, upload_clothing_image
from backend.services.wardrobe_service import (
    delete_clothing_item,
    get_clothing_item_by_hash,
)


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


def hash_of(path):
    check_path = STORAGE_DIR / "tmp_check.jpg"
    resize_image(path, check_path)
    image_hash = compute_sha256(check_path)
    check_path.unlink()
    return image_hash


def clean_up(image_hash):
    old_item = get_clothing_item_by_hash(image_hash)
    if old_item:
        delete_clothing_item(old_item.id)
    (STORAGE_DIR / f"{image_hash}.jpg").unlink(missing_ok=True)


with tempfile.TemporaryDirectory() as temp_dir:
    paths = []
    for index, color in enumerate([(200, 30, 30), (30, 200, 30), (30, 30, 200)]):
        path = Path(temp_dir) / f"photo_{index}.jpg"
        Image.new("RGB", (300, 300), color).save(path)
        paths.append(path)

    hashes = [hash_of(path) for path in paths]
    for image_hash in hashes:
        clean_up(image_hash)

    limiter = RateLimiter(max_requests=2, window_seconds=60)

    try:
        with patch("backend.services.upload_service.upload_limiter", limiter), patch(
            "backend.services.upload_service.analyze_clothing_image",
            return_value=FAKE_ATTRIBUTES,
        ) as model_mock:
            upload_clothing_image(paths[0], user_id="anna")
            upload_clothing_image(paths[1], user_id="anna")
            print("2 new uploads: OK")

            try:
                upload_clothing_image(paths[2], user_id="anna")
                raise AssertionError("RateLimitExceeded was not raised")
            except RateLimitExceeded as error:
                print("3rd new upload blocked:", error)

            assert get_clothing_item_by_hash(hashes[2]) is None
            assert not (STORAGE_DIR / f"{hashes[2]}.jpg").exists()
            assert not list(STORAGE_DIR.glob("tmp_*.jpg"))
            print("Blocked upload left nothing behind: OK")

            item, from_cache = upload_clothing_image(paths[0], user_id="anna")
            assert from_cache is True
            print("Cached photo still works when limit is used up: OK")

            upload_clothing_image(paths[2], user_id="boris")
            print("Other user is not affected: OK")

            assert model_mock.call_count == 3
    finally:
        for image_hash in hashes:
            clean_up(image_hash)

print("Rate limit in upload works!")