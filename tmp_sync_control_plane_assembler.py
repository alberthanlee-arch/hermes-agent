from __future__ import annotations


def classify_domain_sync_status(lag_seconds, *, stale_after=3600, warn_after=300):
    lag_seconds = 10**9 if lag_seconds is None else int(lag_seconds)
    if lag_seconds > stale_after:
        return 'red'
    if lag_seconds > warn_after:
        return 'amber'
    return 'green'


def build_sync_domain_row(*, key, label, last_success_at, lag_seconds, recent_count, queue=None, note=None):
    return {
        'key': key,
        'label': label,
        'status': classify_domain_sync_status(lag_seconds),
        'last_success_at': last_success_at.isoformat() if last_success_at else None,
        'lag_seconds': lag_seconds,
        'recent_count': int(recent_count or 0),
        'queue': queue or {'queued': 0, 'retrying': 0, 'failed': 0},
        'note': note,
    }


def build_sync_control_plane_contract(*, generated_at, posture, queue_counts, domains, actions, notes=None):
    return {
        'ok': True,
        'generated_at': generated_at.isoformat() if generated_at else None,
        'posture': posture,
        'queue': {
            'queued': int(queue_counts.get('queued', 0)),
            'retrying': int(queue_counts.get('retrying', 0)),
            'failed': int(queue_counts.get('failed', 0)),
            'completed': int(queue_counts.get('completed', 0)),
            'dismissed': int(queue_counts.get('dismissed', 0)),
        },
        'domains': domains,
        'actions': actions,
        'notes': notes or {},
    }


def parse_systemd_timer_lines(lines: list[str], lane_units: dict[str, str]):
    rows = {}
    for line in lines:
        line = line.rstrip()
        if not line or line.startswith('NEXT') or ('listed.' in line):
            continue
        for key, unit in lane_units.items():
            if unit in line:
                before, _, _ = line.partition(unit)
                toks = before.split()
                next_run = ' '.join(toks[0:4]) if len(toks) >= 4 else None
                left = toks[4] if len(toks) >= 5 else None
                last_run = None
                if len(toks) >= 9 and toks[5] != '-':
                    last_run = ' '.join(toks[5:9])
                rows[key] = {
                    'unit': unit,
                    'next_run': next_run,
                    'left': left,
                    'last_run': last_run,
                    'raw': line,
                }
    return rows
