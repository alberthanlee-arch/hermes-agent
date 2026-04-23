import json, os, subprocess, time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = 'https://ajapp.dnacouture.net'
LOGIN_URL = f'{BASE}/auth/login?next=%2F'
CANONICAL_BROWSER_PATH = f'{BASE}/auth/login?next=%2Fstatic%2Fsystem-health.html'
ROUTES = [
    '/api/ajapp/system-health/overview',
    '/api/ajapp/gsa-sync/overview',
    '/api/ajapp/activity',
]
SECRET_NAMES = ['production-dna-erp-admin', 'production-dnacouture-jason']
helper = os.path.expanduser('~/.hermes/scripts/lisa-secret')


def nowz():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def get_secret(name):
    raw = subprocess.check_output([helper, 'get', name], text=True)
    return json.loads(raw)


def fetch_json(session, path):
    url = BASE + path
    r = session.get(url, timeout=20)
    ct = r.headers.get('content-type', '')
    try:
        body = r.json()
    except Exception:
        body = r.text[:2000]
    return {
        'status': r.status_code,
        'content_type': ct,
        'body': body,
    }


def normalize_overview(body):
    subsystems = body.get('subsystems') or []
    subs = {item.get('key'): item for item in subsystems if isinstance(item, dict) and item.get('key')}
    gsa = subs.get('gsa_sync') or {}
    db = subs.get('database') or {}
    def metric_map(sub):
        out = {}
        for m in (sub.get('metrics') or []):
            if isinstance(m, dict) and 'label' in m:
                out[m['label']] = m.get('value')
        return out
    return {
        'posture': body.get('posture'),
        'incident_ids': [i.get('id') for i in (body.get('incidents') or []) if isinstance(i, dict)],
        'gsa_status': gsa.get('status'),
        'gsa_label': gsa.get('label'),
        'gsa_metrics': metric_map(gsa),
        'db_status': db.get('status'),
        'db_metrics': metric_map(db),
        'source_notes': body.get('source_notes') or {},
    }


def normalize_gsa(body):
    return {
        'last_success_at': body.get('last_success_at'),
        'lag_seconds': body.get('lag_seconds'),
        'throughput_per_min': body.get('throughput_per_min'),
        'active_last_60m': body.get('active_last_60m'),
        'active_last_5m': body.get('active_last_5m'),
        'queued': body.get('queued'),
        'retrying': body.get('retrying'),
        'failed': body.get('failed'),
        'domain_freshness': body.get('domain_freshness'),
        'source_note': body.get('source_note'),
    }


def normalize_activity(body):
    items = body.get('items') or body.get('activity') or []
    latest = None
    if items and isinstance(items[0], dict):
        latest = items[0].get('timestamp') or items[0].get('created_at')
    return {
        'count': len(items),
        'latest_timestamp': latest,
        'first_items': items[:5],
        'source': body.get('source'),
    }


def login_with_secret(secret_name):
    secret = get_secret(secret_name)
    s = requests.Session()
    pre = s.get(LOGIN_URL, timeout=20)
    r = s.post(LOGIN_URL, json={'username': secret['username'], 'password': secret['password']}, timeout=20)
    body = None
    try:
        body = r.json()
    except Exception:
        body = {'raw': r.text[:2000]}
    ok = r.status_code == 200 and (
        'aj_token' in s.cookies.get_dict() or isinstance(body, dict) and ('token' in body or 'user' in body)
    )
    return ok, {
        'secret_name': secret_name,
        'pre_status': pre.status_code,
        'status': r.status_code,
        'body': body,
        'cookies': list(s.cookies.get_dict().keys()),
        'username': secret.get('username'),
    }, s


def main():
    observed_at = datetime.now(timezone.utc).isoformat()
    evidence = {
        'observed_at': observed_at,
        'base': BASE,
        'canonical_browser_path': CANONICAL_BROWSER_PATH,
        'unauthenticated': {},
        'login_attempts': [],
        'authenticated_samples': [],
        'html_probe': {},
    }

    u = requests.Session()
    for path in ROUTES:
        evidence['unauthenticated'][path] = fetch_json(u, path)
    html = u.get(f'{BASE}/static/system-health.html', timeout=20)
    evidence['html_probe'] = {
        'status': html.status_code,
        'content_type': html.headers.get('content-type', ''),
        'text_snippet': html.text[:500],
    }

    session = None
    chosen_secret = None
    for name in SECRET_NAMES:
        ok, attempt, s = login_with_secret(name)
        evidence['login_attempts'].append(attempt)
        if ok:
            session = s
            chosen_secret = name
            break
    evidence['chosen_secret'] = chosen_secret
    if session is None:
        print(json.dumps(evidence, indent=2))
        raise SystemExit(2)

    for i in range(5):
        stamp = datetime.now(timezone.utc).isoformat()
        overview_raw = fetch_json(session, '/api/ajapp/system-health/overview')
        gsa_raw = fetch_json(session, '/api/ajapp/gsa-sync/overview')
        activity_raw = fetch_json(session, '/api/ajapp/activity')
        sample = {
            'sample_index': i + 1,
            'observed_at': stamp,
            'overview': overview_raw,
            'gsa': gsa_raw,
            'activity': activity_raw,
            'overview_norm': normalize_overview(overview_raw['body']) if isinstance(overview_raw['body'], dict) else None,
            'gsa_norm': normalize_gsa(gsa_raw['body']) if isinstance(gsa_raw['body'], dict) else None,
            'activity_norm': normalize_activity(activity_raw['body']) if isinstance(activity_raw['body'], dict) else None,
        }
        evidence['authenticated_samples'].append(sample)
        time.sleep(2)

    token = session.cookies.get('aj_token') or None
    evidence['session_cookie_names'] = list(session.cookies.get_dict().keys())
    evidence['aj_token'] = token

    outdir = Path(os.path.expanduser('~/.hermes/incidents'))
    outdir.mkdir(parents=True, exist_ok=True)
    ts = nowz()
    outpath = outdir / f'{ts}-ajapp-system-health-hourly-audit-evidence.json'
    outpath.write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    print(json.dumps({'evidence_path': str(outpath), 'chosen_secret': chosen_secret, 'aj_token': token, 'observed_at': observed_at}, indent=2))

if __name__ == '__main__':
    main()
