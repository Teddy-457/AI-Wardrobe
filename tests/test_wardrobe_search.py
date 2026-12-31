import sys
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from backend.database.models import ClothingItem
from backend.services.wardrobe_service import search_wardrobe


class WardrobeSearchTests(unittest.TestCase):
    def test_search_wardrobe_filters_and_orders_matches(self):
        item = ClothingItem(id=7, category="top", warmth=3, style="casual")
        session = MagicMock()
        query = session.query.return_value
        query.filter.return_value.order_by.return_value.all.return_value = [item]

        with patch(
            "backend.services.wardrobe_service.SessionLocal",
            return_value=session,
        ):
            results = search_wardrobe(" TOP ", 3, "casual")

        self.assertEqual(results, [item])
        filters = query.filter.call_args.args
        self.assertEqual(
            [(condition.left.name, condition.right.value) for condition in filters],
            [("category", "top"), ("warmth", 3), ("style", "casual")],
        )
        query.filter.return_value.order_by.assert_called_once_with(ClothingItem.id)
        session.close.assert_called_once_with()

    def test_search_wardrobe_rejects_invalid_tool_arguments(self):
        with patch("backend.services.wardrobe_service.SessionLocal") as session_factory:
            for arguments in (
                ("not-a-category", 3, "casual"),
                ("top", 6, "casual"),
                ("top", 3, "not-a-style"),
                ("top", "3", "casual"),
                (None, 3, "casual"),
            ):
                with self.subTest(arguments=arguments):
                    with self.assertRaises(ValidationError):
                        search_wardrobe(*arguments)

            session_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
