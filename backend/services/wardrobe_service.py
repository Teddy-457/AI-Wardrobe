from backend.schemas.clothing_schema import ClothingItemSchema, WardrobeSearchSchema
from backend.database.db import SessionLocal
from backend.database.models import ClothingItem


def add_clothing_item(
    image_hash,
    image_path,
    category,
    colors,
    warmth,
    style,
    formality,
    patterns=None,
    seasons=None,
    weather_suitability=None
):

    clothing_data = ClothingItemSchema(
        image_hash=image_hash,
        image_path=image_path,
        category=category,
        colors=colors,
        warmth=warmth,
        style=style,
        formality=formality,
        patterns=patterns or [],
        seasons=seasons or [],
        weather_suitability=weather_suitability or []
    )
    db = SessionLocal()

    try:
        new_item = ClothingItem(
            **clothing_data.model_dump()
        )

        db.add(new_item)
        db.commit()
        db.refresh(new_item)

        return new_item


    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def get_all_clothing_items():
    db = SessionLocal()

    try:
        return db.query(ClothingItem).all()

    finally:
        db.close()


def search_wardrobe(category: str, warmth: int, style: str) -> list[ClothingItem]:
    """Return items matching a validated category, warmth, and style."""
    search = WardrobeSearchSchema(
        category=category,
        warmth=warmth,
        style=style,
    )
    db = SessionLocal()

    try:
        return (
            db.query(ClothingItem)
            .filter(
                ClothingItem.category == search.category,
                ClothingItem.warmth == search.warmth,
                ClothingItem.style == search.style,
            )
            .order_by(ClothingItem.id)
            .all()
        )

    finally:
        db.close()


def get_clothing_item_by_id(item_id):
    db = SessionLocal()

    try:
        return db.query(ClothingItem).filter(
            ClothingItem.id == item_id
        ).first()

    finally:
        db.close()

def get_clothing_item_by_hash(image_hash):
    db = SessionLocal()

    try:
        return db.query(ClothingItem).filter(
            ClothingItem.image_hash == image_hash
        ).first()

    finally:
        db.close()

def update_clothing_item(item_id, **updated_fields):
    db = SessionLocal()

    try:
        item = db.query(ClothingItem).filter(
            ClothingItem.id == item_id
        ).first()

        if item is None:
            return None

        allowed_fields = {
            "image_hash", "image_path", "category", "colors", "warmth",
            "style", "formality", "patterns", "seasons", "weather_suitability",
        }
        if not set(updated_fields).issubset(allowed_fields):
            raise ValueError("Unknown clothing item field")

        for field, value in updated_fields.items():
            setattr(item, field, value)

        ClothingItemSchema.model_validate({
            "image_hash": item.image_hash,
            "image_path": item.image_path,
            "category": item.category,
            "colors": item.colors,
            "warmth": item.warmth,
            "style": item.style,
            "formality": item.formality,
            "patterns": item.patterns,
            "seasons": item.seasons,
            "weather_suitability": item.weather_suitability,
        })

        db.commit()
        db.refresh(item)

        return item

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def delete_clothing_item(item_id):
    db = SessionLocal()

    try:
        item = db.query(ClothingItem).filter(
            ClothingItem.id == item_id
        ).first()

        if item is None:
            return False

        db.delete(item)
        db.commit()

        return True

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
