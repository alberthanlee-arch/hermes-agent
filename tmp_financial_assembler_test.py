import unittest
from datetime import date
from types import SimpleNamespace

from app.assemblers.financial import (
    build_credit_memo_detail,
    build_deposit_detail,
    build_payment_detail,
    derive_deposit_status,
)


class FinancialAssemblerTests(unittest.TestCase):
    def test_build_payment_detail(self):
        obj = SimpleNamespace(
            external_gsa_customer_id=40615,
            payment_date=date(2099, 1, 1),
            to_dict=lambda: {"last_synced_at": "2026-04-23T00:00:00", "id": "p1"},
            applications=[SimpleNamespace(to_dict=lambda: {"a": 1})],
            credit_memo_applications=[SimpleNamespace(to_dict=lambda: {"c": 1})],
        )
        out = build_payment_detail(obj)
        self.assertEqual(out["external_gsa_customer_id"], 40615)
        self.assertEqual(out["applications"], [{"a": 1}])
        self.assertFalse(out["freshness"]["stale_likely"])

    def test_build_credit_memo_detail(self):
        obj = SimpleNamespace(
            issue_date=date(2099, 1, 1),
            to_dict=lambda: {"last_synced_at": "2026-04-23T00:00:00", "id": "m1"},
            applications=[SimpleNamespace(to_dict=lambda: {"a": 1})],
        )
        out = build_credit_memo_detail(obj)
        self.assertEqual(out["applications"], [{"a": 1}])
        self.assertFalse(out["freshness"]["stale_likely"])

    def test_build_deposit_detail_and_status(self):
        obj = SimpleNamespace(
            deposit_date=date(2099, 1, 1),
            status=None,
            deposit_amount=10,
            applied_amount=3,
            balance=7,
            last_synced_at=None,
            created_at=None,
            id='d1',
            external_gsa_deposit_id=1,
            customer_name='DNA',
            payment_type='CHECK',
            applied_to_order='SO1',
            memo='ref',
        )
        self.assertEqual(derive_deposit_status(obj), 'partially_applied')
        out = build_deposit_detail(obj)
        self.assertEqual(out['status'], 'partially_applied')
        self.assertFalse(out['freshness']['stale_likely'])


if __name__ == '__main__':
    unittest.main()
