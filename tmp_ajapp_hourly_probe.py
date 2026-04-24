import json, os, subprocess, sys, time
from datetime import datetime, timezone

import requests

BASE = 'https://ajapp.dnacouture.net'
LOGIN = f'{BASE}/auth/login?next=%2F'
ROUTES = [
    '/api/ajapp/system-health/overview',
    '/api/ajapp/gsa-sync/overview',
    '/api/ajapp/activity',
]


def now_utc():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def secret_field(name, field):
    cmd = [os.path.expanduser('~/.hermes/scripts/lisa-secret'), 'get', name, '--field', field]
    return subprocess.check_output(cmd, text=True).strip()


def try_json(resp):
    try:
        return resp.json()
    except Exception:
        return {'_non_json_preview': resp.text[:500]}


def get(session, path, authed=False):
    url = BASE + path
    resp = session.get(url, timeout=20)
    return {
        'observed_at_utc': now_utc(),
        'url': url,
        'status': resp.status_code,
        'headers': {'content-type': resp.headers.get('content-type')},
        'body': try_json(resp) if 'json' in (resp.headers.get('content-type') or '') else {'_text_preview': resp.text[:500]},
        'authed': authed,
    }


def normalize_subsystems(overview_body):
    out = {}
    subs = overview_body.get('subsystems') if isinstance(overview_body, dict) else None
    if isinstance(subs, list):
        for s in subs:
            if not isinstance(s, dict):
                continue
            key = s.get('key') or s.get('label')
            if key:
                out[key] = s
    elif isinstance(subs, dict):
        out = subs
    return out


def metric_map(subsystem):
    metrics = subsystem.get('metrics') if isinstance(subsystem, dict) else None
    out = {}
    if isinstance(metrics, list):
        for m in metrics:
            if isinstance(m, dict) and m.get('label') is not None:
                out[m.get('label')] = m.get('value')
    elif isinstance(metrics, dict):
        out = metrics
    return out


if __name__ == '__main__':
    ts = sys.argv[1]
    outdir = os.path.expanduser('~/.hermes/incidents')
    raw_path = os.path.join(outdir, f'{ts}-ajapp-system-health-monitor-raw.json')
    compact_path = os.path.join(outdir, f'{ts}-ajapp-system-health-monitor.json')

    raw = {
        'timestamp_utc': now_utc(),
        'base': BASE,
        'login': LOGIN,
        'selected_auth': 'production-dna-erp-admin',
        'unauth': {},
        'authed': {'routes': {}, 'samples': []},
    }

    s = requests.Session()
    for path in ROUTES:
        raw['unauth'][path] = get(s, path, authed=False)

    username = secret_field('production-dna-erp-admin', 'username')
    password = secret_field('production-dna-erp-admin', 'password')

    login_get = s.get(LOGIN, timeout=20)
    login_post = s.post(LOGIN, json={'username': username, 'password': password}, timeout=20)
    raw['auth'] = {
        'login_get_status': login_get.status_code,
        'login_post_status': login_post.status_code,
        'login_post_body': try_json(login_post),
        'cookies_after_login': sorted(s.cookies.get_dict().keys()),
    }

    for i in range(5):
        sample = {'sample': i + 1, 'observed_at_utc': now_utc()}
        for path in ROUTES:
            sample[path] = get(s, path, authed=True)
        raw['authed']['samples'].append(sample)
        time.sleep(1)

    latest = raw['authed']['samples'][-1]
    overview_body = latest['/api/ajapp/system-health/overview']['body']
    gsa_body = latest['/api/ajapp/gsa-sync/overview']['body']
    activity_body = latest['/api/ajapp/activity']['body']
    subs = normalize_subsystems(overview_body)
    gsa_sub = subs.get('gsa_sync') or subs.get('GSA Sync') or {}
    gsa_metrics = metric_map(gsa_sub)
    incidents = overview_body.get('incidents') if isinstance(overview_body, dict) else []
    if not isinstance(incidents, list):
        incidents = []
    activity_items = []
    if isinstance(activity_body, dict):
        activity_items = activity_body.get('items') or activity_body.get('activity') or []
        if not isinstance(activity_items, list):
            activity_items = []

    compact = {
        'timestamp_utc': raw['timestamp_utc'],
        'selected_auth': raw['selected_auth'],
        'unauth': {k: {'status': v['status'], 'body': v['body']} for k, v in raw['unauth'].items()},
        'overview': {
            'status': latest['/api/ajapp/system-health/overview']['status'],
            'posture': overview_body.get('posture') if isinstance(overview_body, dict) else None,
            'incident_ids': [i.get('id') for i in incidents if isinstance(i, dict)],
            'incident_count': len(incidents),
            'gsa_status': gsa_sub.get('status'),
            'gsa_label': gsa_sub.get('label'),
            'gsa_metrics': gsa_metrics,
            'gsa_source_note': (overview_body.get('source_notes') or {}).get('gsa_sync') if isinstance(overview_body, dict) else None,
            'placeholder_subsystems': [
                {
                    'key': s.get('key'),
                    'label': s.get('label'),
                    'status': s.get('status'),
                    'placeholder': s.get('placeholder'),
                    'metrics': metric_map(s),
                }
                for s in subs.values()
                if isinstance(s, dict) and s.get('placeholder')
            ],
            'gsa_stall_signals': gsa_sub.get('stall_signals') if isinstance(gsa_sub, dict) else None,
        },
        'gsa_truth_latest': {
            'status': latest['/api/ajapp/gsa-sync/overview']['status'],
            'body': gsa_body,
        },
        'gsa_truth_repeated': [
            {
                'sample': s['sample'],
                'observed_at_utc': s['observed_at_utc'],
                'status': s['/api/ajapp/gsa-sync/overview']['status'],
                'body': s['/api/ajapp/gsa-sync/overview']['body'],
            }
            for s in raw['authed']['samples']
        ],
        'activity_latest': {
            'status': latest['/api/ajapp/activity']['status'],
            'item_count': len(activity_items),
            'items_head': activity_items[:10],
        },
        'auth': raw['auth'],
    }

    with open(raw_path, 'w') as f:
        json.dump(raw, f, indent=2)
    with open(compact_path, 'w') as f:
        json.dump(compact, f, indent=2)
    print(json.dumps({'raw_path': raw_path, 'compact_path': compact_path, 'timestamp_utc': raw['timestamp_utc']}, indent=2))
