import unittest
from datetime import datetime, timezone

from app.assemblers.sync_control_plane import (
    build_sync_control_plane_contract,
    build_sync_domain_row,
    classify_domain_sync_status,
)


class SyncControlPlaneAssemblerTests(unittest.TestCase):
    def test_classify_domain_sync_status(self):
        self.assertEqual(classify_domain_sync_status(10), 'green')
        self.assertEqual(classify_domain_sync_status(600), 'amber')
        self.assertEqual(classify_domain_sync_status(7200), 'red')
        self.assertEqual(classify_domain_sync_status(None), 'red')

    def test_build_sync_domain_row(self):
        row = build_sync_domain_row(
            key='invoices',
            label='Invoices',
            last_success_at=datetime(2026, 4, 23, tzinfo=timezone.utc),
            lag_seconds=12,
            recent_count=55,
            queue={'queued': 1, 'retrying': 0, 'failed': 0},
            note='live',
        )
        self.assertEqual(row['status'], 'green')
        self.assertEqual(row['recent_count'], 55)
        self.assertEqual(row['queue']['queued'], 1)

    def test_build_sync_control_plane_contract(self):
        out = build_sync_control_plane_contract(
            generated_at=datetime(2026, 4, 23, tzinfo=timezone.utc),
            posture='amber',
            queue_counts={'queued': 1, 'retrying': 2, 'failed': 3, 'completed': 4, 'dismissed': 5},
            domains=[{'key': 'invoices'}],
            actions=[{'key': 'force_resync'}],
            notes={'source': 'test'},
        )
        self.assertEqual(out['posture'], 'amber')
        self.assertEqual(out['queue']['failed'], 3)
        self.assertEqual(out['domains'][0]['key'], 'invoices')


if __name__ == '__main__':
    unittest.main()
