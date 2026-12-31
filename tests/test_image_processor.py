import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from image_processor import compute_sha256, resize_image


source = "storage/clothing_images/test_tshirt.jpg"
resized = "storage/clothing_images/test_resized.jpg"

resize_image(source, resized)

with Image.open(source) as original:
    print("Original size:", original.size)

with Image.open(resized) as result:
    print("Resized size:", result.size)
    assert max(result.size) <= 1024

first_hash = compute_sha256(resized)
second_hash = compute_sha256(resized)

print("SHA-256:", first_hash)
print("Hash length:", len(first_hash))
assert len(first_hash) == 64
assert first_hash == second_hash

print("Image processor works!")