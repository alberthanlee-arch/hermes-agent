import unittest
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.assemblers.product_list import build_product_list_item


class ProductListAssemblerTests(unittest.TestCase):
    def test_build_product_list_item(self):
        style = SimpleNamespace(
            id="style-1",
            item_code="7485XB18217",
            item_name="Dress",
            description="Desc",
            basic_price=Decimal("10.50"),
            pack_group="S-M-L",
            sum_of_pack=6,
            is_active=True,
            is_new_arrival=False,
            image_path="https://img/primary.jpg",
            external_gsa_item_id=321,
            created_at=datetime(2026, 4, 1, 0, 0, 0),
            updated_at=None,
        )
        media = {
            "primary_image": "p1",
            "primary_image_url": "p1",
            "color_preview_url": "c1",
            "asset_count": 2,
            "img_api": {"contract": "/v1/img/products"},
            "color_image": "c1",
            "swatch_image": "s1",
            "color_items": [{"color_code": "BLACK"}],
            "has_real_media": True,
        }
        out = build_product_list_item(style, category_name="DRESSES", rack_qty=5, available_qty=4, committed_qty=3, purchase_qty=2, media=media)
        self.assertEqual(out["item_code"], "7485XB18217")
        self.assertEqual(out["basic_price"], 10.5)
        self.assertEqual(out["rack_qty"], 5)
        self.assertEqual(out["purchase_qty"], 2)
        self.assertTrue(out["has_real_media"])


if __name__ == "__main__":
    unittest.main()
