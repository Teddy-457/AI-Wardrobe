import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from backend.schemas.outfit_request_schema import OutfitRequest


def expect_invalid(**data):
    try:
        OutfitRequest(**data)
    except ValidationError:
        return
    raise AssertionError(f"Should have been rejected: {data}")


valid = OutfitRequest(
    occasion="Business Meeting",
    style="Smart-Casual",
    formality="business",
    constraints=["  без пола  "],
)
assert valid.occasion == "business_meeting"
assert valid.style == "smart_casual"
assert valid.constraints == ["без пола"]
print("Valid request and normalization: OK")

assert OutfitRequest(occasion="date", style="casual", formality="casual").constraints == []
print("Constraints are optional: OK")

expect_invalid(occasion="wedding", style="casual", formality="casual")
expect_invalid(occasion="date", style="casual", formality="casual", constraints=["a"] * 6)
expect_invalid(occasion="date", style="casual", formality="casual", constraints=["x" * 61])
expect_invalid(occasion="date", style="casual", formality="casual", extra="no")
print("Invalid requests rejected: OK")

print("Outfit request schema works!")