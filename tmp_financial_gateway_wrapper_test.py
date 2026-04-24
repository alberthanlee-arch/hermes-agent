import unittest
from unittest.mock import patch

from app.gsa.gateway import GatewayError


class FinancialGatewayWrapperTests(unittest.TestCase):
    @patch('app.sync.payment_sync.reconcile_payments')
    def test_run_payment_reconcile_wrapper(self, mock_reconcile):
        mock_reconcile.return_value = {'ok': True}
        from app.gsa.gateway import run_payment_reconcile
        out = run_payment_reconcile(date_start='a', date_end='b', max_missing_before_tombstone=7)
        self.assertEqual(out, {'ok': True})
        mock_reconcile.assert_called_once_with(date_start='a', date_end='b', max_missing_before_tombstone=7)

    @patch('app.sync.payment_sync.reconcile_credit_memos')
    def test_run_credit_memo_reconcile_wrapper(self, mock_reconcile):
        mock_reconcile.return_value = {'ok': True}
        from app.gsa.gateway import run_credit_memo_reconcile
        out = run_credit_memo_reconcile(date_start='a', date_end='b', max_missing_before_tombstone=5)
        self.assertEqual(out, {'ok': True})
        mock_reconcile.assert_called_once_with(date_start='a', date_end='b', max_missing_before_tombstone=5)

    @patch('app.sync.payment_sync.reconcile_deposits')
    def test_run_deposit_reconcile_wrapper(self, mock_reconcile):
        mock_reconcile.return_value = {'ok': True}
        from app.gsa.gateway import run_deposit_reconcile
        out = run_deposit_reconcile(date_start='a', date_end='b', max_missing_before_tombstone=3)
        self.assertEqual(out, {'ok': True})
        mock_reconcile.assert_called_once_with(date_start='a', date_end='b', max_missing_before_tombstone=3)


if __name__ == '__main__':
    unittest.main()
