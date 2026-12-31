"""Подготовка на снимки: намаляване и изчисляване на хеш."""

import hashlib

from PIL import Image, ImageOps

MAX_SIDE = 1024


def resize_image(image_path, output_path, max_side=MAX_SIDE):
    """Намалява снимката до max_side px по най-дългата страна, записва я като JPEG."""
    with Image.open(image_path) as image:
        # Оправя снимките, които са завъртени (често при снимки от телефон)
        image = ImageOps.exif_transpose(image)

        # JPEG няма прозрачност, затова прозрачните части стават бели
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            background = Image.new("RGB", image.size, (255, 255, 255))
            background.paste(image, mask=image.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")

        # Запазва пропорциите и само намалява, никога не уголемява
        image.thumbnail((max_side, max_side))
        image.save(output_path, format="JPEG", quality=90)

    return output_path


def compute_sha256(file_path):
    """Връща SHA-256 хеша на файла като 64-символен hex низ."""
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(8192), b""):
            sha256.update(chunk)

    return sha256.hexdigest()