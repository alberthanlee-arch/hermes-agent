import unittest
from unittest.mock import patch
from types import SimpleNamespace


class PurchaseOrderGatewayTests(unittest.TestCase):
    @patch('app.gsa.web_session.save_purchase_order_status')
    def test_update_purchase_order_status_in_gsa(self, mock_save):
        mock_save.return_value = {'ok': True}
        from app.gsa.gateway import update_purchase_order_status_in_gsa
        po = SimpleNamespace(external_gsa_po_id=123, status='open', last_synced_at=None, to_detail_dict=lambda: {'id': 'po1'})
        out = update_purchase_order_status_in_gsa(po, 'closed', now_factory=lambda: 'NOW', commit_fn=lambda: None)
        self.assertEqual(out['status'], 'closed')
        self.assertEqual(po.status, 'closed')
        self.assertEqual(po.last_synced_at, 'NOW')
        mock_save.assert_called_once_with(123, 'close')


if __name__ == '__main__':
    unittest.main()
