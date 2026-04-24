import unittest
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.assemblers.product_admin import build_product_admin_row


class ProductAdminAssemblerTests(unittest.TestCase):
    def test_build_product_admin_row(self):
        style = SimpleNamespace(
            id="style-1",
            item_code="7485XB18217",
            item_name="Dress",
            is_active=True,
            web_category="DRESSES",
            basic_price=Decimal("10.50"),
            pack_group="S-M-L",
            sum_of_pack=6,
            last_gsa_sync_at=None,
            updated_at=datetime(2026, 4, 1, 0, 0, 0),
            colors=[
                SimpleNamespace(sizes=[SimpleNamespace(inventory=SimpleNamespace(qty_available=4, qty_on_hand=5))])
            ],
        )
        out = build_product_admin_row(style)
        self.assertEqual(out["inventory"]["qty_available"], 4)
        self.assertEqual(out["inventory"]["qty_on_hand"], 5)
        self.assertTrue(out["inventory"]["in_stock"])


if __name__ == "__main__":
    unittest.main()
