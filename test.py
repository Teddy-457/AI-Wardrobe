import argparse
from pathlib import Path

from backend.services.clothing_recognition_service import (
    analyze_clothing_image,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze a clothing image and print its structured attributes."
    )
    parser.add_argument("image_path", type=Path, help="Path to a JPG, PNG, or WEBP image")
    args = parser.parse_args()

    attributes = analyze_clothing_image(args.image_path)
    print(attributes.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
