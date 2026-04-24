import unittest
from datetime import date

from app.assemblers.invoice_list import (
    assemble_invoice_ship_addr,
    build_invoice_list_row,
    classify_invoice_status,
)


class InvoiceListAssemblerTests(unittest.TestCase):
    def test_classify_invoice_status(self):
        self.assertEqual(classify_invoice_status({"workflow_status": "declined"}), "declined")
        self.assertEqual(classify_invoice_status({"workflow_status": "active", "balance": 0, "payment_status": "paid"}), "paid")
        self.assertEqual(classify_invoice_status({"workflow_status": "active", "balance": 2, "paid_amount": 1, "payment_status": "partial", "due_date": date.today()}), "partial")

    def test_assemble_invoice_ship_addr(self):
        self.assertEqual(
            assemble_invoice_ship_addr({"ship_address1": "123 Main", "ship_city": "LA", "ship_state": "CA", "ship_zipcode": "90001"}),
            "123 Main, LA, CA 90001",
        )

    def test_build_invoice_list_row(self):
        row = {
            "id": "inv-id",
            "invoice_number": "AJ191326",
            "customer_name": "DNA",
            "so_reference": "SO-1",
            "invoice_date": date(2026, 4, 1),
            "due_date": date(2099, 4, 10),
            "ship_date": None,
            "grand_total": 12.5,
            "paid_amount": 5,
            "balance": 7.5,
            "terms": "Net 30",
            "payment_type": "cc",
            "workflow_status": "active",
            "payment_status": "partial",
            "ship_address1": "123 Main",
            "ship_city": "LA",
            "ship_state": "CA",
            "ship_zipcode": "90001",
        }
        out = build_invoice_list_row(row, qty_by_inv={"inv-id": 4})
        self.assertEqual(out["id"], "AJ191326")
        self.assertEqual(out["qty"], 4)
        self.assertEqual(out["paymentType"], "CC")
        self.assertEqual(out["status"], "partial")


if __name__ == "__main__":
    unittest.main()
