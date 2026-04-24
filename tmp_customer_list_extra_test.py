import unittest
from datetime import datetime, timezone

from app.assemblers.customer_list import (
    build_cached_customer_summary,
    build_customer_search_row,
)


class CustomerListExtraAssemblerTests(unittest.TestCase):
    def test_build_cached_customer_summary(self):
        row = {
            "id": "40615",
            "n": "DNA",
            "cn": "Albert",
            "ph": "111",
            "ph2": "222",
            "em": "a@example.com",
            "ad": "123 Main",
            "city": "LA",
            "state": "CA",
            "url": "http://gsa/detail/40615",
        }
        out = build_cached_customer_summary(row)
        self.assertEqual(out["id"], "40615")
        self.assertEqual(out["cn"], "Albert")

    def test_build_customer_search_row(self):
        row = {
            "id": "40615",
            "n": "DNA",
            "cn": "Albert",
            "ph": "111",
            "em": "a@example.com",
            "ad": "123 Main",
            "city": "LA",
            "state": "CA",
            "url": "http://gsa/detail/40615",
        }
        out = build_customer_search_row(row, duplicate_count=2)
        self.assertTrue(out["is_duplicate_contact"])
        self.assertEqual(out["duplicate_count"], 2)


if __name__ == "__main__":
    unittest.main()
