import unittest
from decimal import Decimal
from types import SimpleNamespace

from app.assemblers.invoice import (
    build_ajapp_invoice_detail,
    build_staff_invoice_detail,
    build_staff_invoice_summary,
)


class InvoiceAssemblerTests(unittest.TestCase):
    def _invoice(self):
        return SimpleNamespace(
            id="inv-1",
            invoice_number="AJ191326",
            customer_name="DNA",
            external_gsa_customer_id=40615,
            customer_account_id="cust-1",
            invoice_date=None,
            due_date=None,
            po_number="PO-1",
            so_reference="SO-1",
            grand_total=Decimal("12.50"),
            paid_amount=Decimal("5.00"),
            balance=Decimal("7.50"),
            payment_status="partial",
            workflow_status="active",
            last_seen_in_gsa_at=None,
            missing_upstream_count=0,
            last_synced_at=None,
            ship_date=None,
            discount_amount=Decimal("1.00"),
            ship_amount=Decimal("2.00"),
            ship_method="UPS",
            ship_address1="123 Main",
            ship_address2="Suite A",
            ship_city="LA",
            ship_state="CA",
            ship_zipcode="90001",
            ship_country="USA",
            ship_account="ACCT",
            tracking_no="1Z",
            terms="Net 30",
            payment_type="Card",
            sales_type="Wholesale",
            tier_level=3,
            private_memo="priv",
            open_memo="open",
            ship_boxes=2,
            ship_weight=5,
            line_items=[
                SimpleNamespace(id="li-1", item_code="SKU1", color="BLACK", description="Dress", breakdown="S-M", quantity=2, unit_price=Decimal("3.25"), line_amount=Decimal("6.50"), so_reference="SO-1")
            ],
        )

    def test_build_staff_invoice_summary(self):
        result = build_staff_invoice_summary(self._invoice())
        self.assertEqual(result["grand_total"], "12.50")
        self.assertEqual(result["balance"], "7.50")
        self.assertEqual(result["invoice_number"], "AJ191326")

    def test_build_staff_invoice_detail(self):
        result = build_staff_invoice_detail(self._invoice())
        self.assertEqual(result["ship_amount"], "2.00")
        self.assertEqual(result["line_items"][0]["unit_price"], "3.25")
        self.assertEqual(result["line_items"][0]["line_amount"], "6.50")

    def test_build_ajapp_invoice_detail(self):
        result = build_ajapp_invoice_detail(self._invoice(), ship_qty=4)
        self.assertEqual(result["grand_total"], 12.5)
        self.assertEqual(result["ship_qty"], 4)
        self.assertEqual(result["line_item_count"], 1)
        self.assertEqual(result["line_items"][0]["unit_price"], 3.25)
