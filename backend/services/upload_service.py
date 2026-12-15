"""Поток за качване на дреха: валидация, намаляване, хеш, кеш и разпознаване."""

import os
import uuid
from pathlib import Path

from backend.services.clothing_recognition_service import analyze_clothing_image
from backend.services.guardrails import RateLimiter
from backend.services.image_service import validate_image
from backend.services.wardrobe_service import (
    add_clothing_item,
    get_clothing_item_by_hash,
)
from image_processor import compute_sha256, resize_image

PROJECT_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = PROJECT_DIR / "storage" / "clothing_images"

# Лимитът важи само за качвания, които стигат до модела (кешът е безплатен)
upload_limiter = RateLimiter()

def upload_clothing_image(image_path, user_id="local"):
    """Качва снимка на дреха.

    Връща двойка (дреха, от_кеша). Ако разпознаването се провали два пъти,
    хвърля ClothingRecognitionError и потребителят въвежда данните ръчно.
    """
    validate_image(image_path)
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    temp_path = STORAGE_DIR / f"tmp_{uuid.uuid4().hex}.jpg"

    try:
        resize_image(image_path, temp_path)
        image_hash = compute_sha256(temp_path)

        # Кеш: ако снимката вече е разпознавана, не викаме модела
        existing = get_clothing_item_by_hash(image_hash)
        if existing is not None:
            return existing, True

        # Само скъпата стъпка (моделът) се брои към лимита
        upload_limiter.check(user_id)
        
        attributes = analyze_clothing_image(temp_path)

        # Пазим намалената снимка с име хеша, така една снимка не се пази два пъти
        final_path = STORAGE_DIR / f"{image_hash}.jpg"
        os.replace(temp_path, final_path)

        item = add_clothing_item(
            image_hash=image_hash,
            image_path=final_path.relative_to(PROJECT_DIR).as_posix(),
            **attributes.model_dump(),
        )
        return item, False

    finally:
        # Временният файл се трие при всеки изход (успех, кеш или грешка)
        if temp_path.exists():
            temp_path.unlink()