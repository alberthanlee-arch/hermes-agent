import unittest

from app.assemblers.sales_order import (
    augment_sales_order_detail_state,
    build_sales_order_list_item,
    derive_fulfillment,
    derive_invoice_truth,
    derive_status,
)


class SalesOrderAssemblerTests(unittest.TestCase):
    def test_invoice_truth_and_status_derivation(self):
        self.assertEqual(derive_invoice_truth(0, 0), ("unknown", 0.0))
        self.assertEqual(derive_invoice_truth(12, 10), ("overbilled", 2.0))
        self.assertEqual(derive_invoice_truth(10, 10), ("invoiced", 0.0))
        self.assertEqual(derive_invoice_truth(5, 10), ("partial", 0.0))
        self.assertEqual(derive_invoice_truth(0, 10), ("pending", 0.0))
        self.assertEqual(derive_fulfillment("voided", 0, 10), ("voided", "Voided"))
        self.assertEqual(derive_fulfillment("open", 12, 10), ("mismatch", "Invoice Mismatch"))
        self.assertEqual(derive_status("pending", 0, 10), "draft")
        self.assertEqual(derive_status("open", 10, 10), "invoiced")

    def test_build_sales_order_list_item_applies_address_fallback_and_truth_fields(self):
        row = {
            "id": "1",
            "so_number": "SO-1",
            "external_gsa_order_id": 99,
            "order_date": "2026-04-01",
            "ship_date": "2026-04-10",
            "cancel_date": None,
            "company_name": "DNA",
            "ship_to_address1": None,
            "ship_to_city": None,
            "ship_to_state": None,
            "ship_to_postal_code": None,
            "customer_po": ".",
            "status": "Wholesale",
            "total_units": 7,
            "inv_total": 12,
            "total_amount": 10,
            "workflow_status": "open",
        }
        item = build_sales_order_list_item(
            row,
            default_addr={"address1": "123 Main", "city": "LA", "state": "CA", "postal_code": "90001"},
            contact={"name": "Albert", "phone": "111"},
            fmt_date=lambda v: f"fmt:{v}" if v else None,
            assemble_addr=lambda parts: ", ".join([p for p in parts if p]) or None,
        )
        self.assertEqual(item["address"]["line1"], "123 Main")
        self.assertEqual(item["address"]["line2"], "LA, CA 90001")
        self.assertIsNone(item["poNumber"])
        self.assertEqual(item["status"], "invoice_mismatch")
        self.assertEqual(item["fulfillment"], "mismatch")
        self.assertEqual(item["statusLabel"], "Invoice Mismatch")
        self.assertEqual(item["invoiceTruthState"], "overbilled")
        self.assertEqual(item["invoiceOverageAmount"], 2.0)

    def test_augment_sales_order_detail_state_builds_canonical_fields(self):
        detail = {
            "linked_invoices": [{"matched_amount": "4.5"}, {"grand_total": 3}],
            "lines": [{"line_total": "10"}, {"line_total": 2}],
        }
        result = augment_sales_order_detail_state(detail, workflow_status="open", total_amount=8)
        self.assertEqual(result["invoice_total"], 7.5)
        self.assertEqual(result["effective_total"], 12.0)
        self.assertEqual(result["invoice_truth_state"], "partial")
        self.assertEqual(result["invoice_overage_amount"], 0.0)
        self.assertEqual(result["state"], "partial")


if __name__ == "__main__":
    unittest.main()
