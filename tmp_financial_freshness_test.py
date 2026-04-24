import unittest
from datetime import date, datetime

from app.assemblers.financial import build_deposit_list_freshness, build_payment_list_freshness


class FinancialFreshnessAssemblerTests(unittest.TestCase):
    def test_build_payment_list_freshness(self):
        out = build_payment_list_freshness(total_count=5, max_payment_date=date(2099,1,1), max_last_synced_at=None, max_created_at=None)
        self.assertEqual(out['local_total_payments'], 5)
        self.assertFalse(out['stale_likely'])

    def test_build_deposit_list_freshness_audit_override(self):
        out = build_deposit_list_freshness(total_count=0, max_deposit_date=None, max_last_synced_at=None, max_created_at=None, last_sync_run_at='2026-04-23T00:00:00', last_sync_detail={'source_rows': 0})
        self.assertIn('0 held deposits', out['note'])


if __name__ == '__main__':
    unittest.main()
