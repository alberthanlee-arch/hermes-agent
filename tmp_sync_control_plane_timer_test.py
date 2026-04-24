import unittest

from app.assemblers.sync_control_plane import parse_systemd_timer_lines


class SyncControlPlaneTimerParserTests(unittest.TestCase):
    def test_parse_systemd_timer_lines(self):
        lines = [
            'Thu 2026-04-23 17:05:00 UTC     5min -                                      - fast-sync.timer              fast-sync.service',
            'Thu 2026-04-23 17:10:00 UTC    10min Thu 2026-04-23 16:40:00 UTC  2min ago ops-sync.timer               ops-sync.service',
        ]
        out = parse_systemd_timer_lines(lines, {'fast':'fast-sync.timer','ops':'ops-sync.timer'})
        self.assertEqual(out['fast']['next_run'], 'Thu 2026-04-23 17:05:00 UTC')
        self.assertEqual(out['fast']['left'], '5min')
        self.assertIsNone(out['fast']['last_run'])
        self.assertEqual(out['ops']['last_run'], 'Thu 2026-04-23 16:40:00 UTC')


if __name__ == '__main__':
    unittest.main()
