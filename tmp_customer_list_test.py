import unittest
from datetime import datetime, timezone

from app.assemblers.customer_list import (
    assemble_customer_addr,
    build_customer_gateway_truth,
    build_customer_list_row,
)


class CustomerListAssemblerTests(unittest.TestCase):
    def test_assemble_customer_addr(self):
        self.assertEqual(
            assemble_customer_addr({"address1": "123 Main", "city": "LA", "state": "CA", "postal_code": "90001"}),
            "123 Main, LA, CA 90001",
        )

    def test_build_customer_list_row(self):
        row = {
            "id": "erp-1",
            "external_gsa_customer_id": 40615,
            "company_name": "DNA",
            "dba_name": None,
            "customer_tier_level": 1241,
            "created_at": datetime.now(timezone.utc),
        }
        out = build_customer_list_row(
            row,
            contact={"name": "Albert", "phone": "111"},
            addr_row={"address1": "123 Main", "city": "LA", "state": "CA", "postal_code": "90001"},
            agg={"lifetime": 12.345, "ytd": 7.891},
            last={"id": "AJ191", "date": None},
            now_ts=datetime.now(timezone.utc),
        )
        self.assertEqual(out["id"], 40615)
        self.assertEqual(out["addr"], "123 Main, LA, CA 90001")
        self.assertEqual(out["tier"], "T1")
        self.assertEqual(out["lifetime"], 12.35)
        self.assertEqual(out["flag"], "new")

    def test_gateway_truth_uses_results_fallback(self):
        out = build_customer_gateway_truth({"results": [{"id": 1}]}, "ASHLEY")
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"], [{"id": 1}])


if __name__ == "__main__":
    unittest.main()
