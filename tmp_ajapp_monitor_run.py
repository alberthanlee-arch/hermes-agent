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
HELPER = os.path.expanduser('~/.hermes/scripts/lisa-secret')
OUTDIR = Path(os.path.expanduser('~/.hermes/incidents'))
OUTDIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def fetch_json(session, path):
    url = BASE + path
    r = session.get(url, timeout=20)
    try:
        body = r.json()
    except Exception:
        body = r.text[:4000]
    return {
        'status': r.status_code,
        'content_type': r.headers.get('content-type', ''),
        'final_url': r.url,
        'body': body,
    }


def get_secret(name):
    raw = subprocess.check_output([HELPER, 'get', name], text=True)
    return json.loads(raw)


def login(secret_name):
    secret = get_secret(secret_name)
    s = requests.Session()
    pre = s.get(LOGIN_URL, timeout=20)
    post = s.post(LOGIN_URL, json={'username': secret['username'], 'password': secret['password']}, timeout=20)
    try:
        body = post.json()
    except Exception:
        body = {'raw': post.text[:2000]}
    ok = post.status_code == 200 and ('aj_token' in s.cookies.get_dict() or ('token' in body) or ('user' in body))
    return ok, s, {
        'secret_name': secret_name,
        'username': secret.get('username'),
        'pre_status': pre.status_code,
        'post_status': post.status_code,
        'body_keys': sorted(body.keys()) if isinstance(body, dict) else None,
        'cookie_names': sorted(list(s.cookies.get_dict().keys())),
        'user': body.get('user') if isinstance(body, dict) else None,
    }


def metric_map(sub):
    out = {}
    for m in (sub.get('metrics') or []):
        if isinstance(m, dict) and 'label' in m:
            out[m['label']] = m.get('value')
    return out


def normalize_overview(body):
    subsystems = body.get('subsystems') or []
    subs = {item.get('key'): item for item in subsystems if isinstance(item, dict) and item.get('key')}
    gsa = subs.get('gsa_sync') or {}
    placeholders = {}
    for key in ('email', 'public_api', 'backups'):
        sub = subs.get(key) or {}
        placeholders[key] = {
            'status': sub.get('status'),
            'placeholder': sub.get('placeholder'),
            'metrics': metric_map(sub),
            'summary': sub.get('summary'),
            'notes': sub.get('notes'),
        }
    return {
        'posture': body.get('posture'),
        'incidents_len': len(body.get('incidents') or []),
        'incident_ids': [i.get('id') for i in (body.get('incidents') or []) if isinstance(i, dict)],
        'source_notes': body.get('source_notes') or {},
        'gsa_sync': {
            'status': gsa.get('status'),
            'summary': gsa.get('summary'),
            'metrics': metric_map(gsa),
            'notes': gsa.get('notes'),
            'stall_signals': gsa.get('stall_signals'),
        },
        'placeholders': placeholders,
    }


def normalize_gsa(body):
    keys = ['last_success_at','lag_seconds','throughput_per_min','active_last_60m','active_last_5m','queued','retrying','failed','completed','domain_freshness','source_note']
    return {k: body.get(k) for k in keys}


def normalize_activity(body):
    items = body.get('items') or body.get('activity') or []
    first = items[:10] if isinstance(items, list) else []
    return {
        'count': len(items) if isinstance(items, list) else None,
        'source': body.get('source'),
        'latest_timestamp': first[0].get('timestamp') if first and isinstance(first[0], dict) else None,
        'first_items': first,
    }


evidence = {
    'timestamp_utc': datetime.now(timezone.utc).isoformat(),
    'base': BASE,
    'canonical_browser_path': CANONICAL_BROWSER_PATH,
    'unauth': {},
    'html_probe': {},
    'auth_attempts': [],
    'selected_auth': None,
    'samples': [],
}

u = requests.Session()
for path in ROUTES:
    evidence['unauth'][path] = fetch_json(u, path)
html = u.get(f'{BASE}/static/system-health.html', timeout=20, allow_redirects=True)
evidence['html_probe'] = {
    'status': html.status_code,
    'final_url': html.url,
    'content_type': html.headers.get('content-type',''),
    'title_hint': 'AJ App — Login' if 'AJ App — Login' in html.text else None,
    'text_snippet': html.text[:500],
}

session = None
for secret_name in SECRET_NAMES:
    ok, s, meta = login(secret_name)
    evidence['auth_attempts'].append(meta)
    if ok:
        session = s
        evidence['selected_auth'] = {'secret_name': secret_name, 'username': meta['username'], 'cookie_names': meta['cookie_names'], 'user': meta['user']}
        break

if session is None:
    out = OUTDIR / f'{TS}-ajapp-system-health-monitor-raw.json'
    out.write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    print(json.dumps({'ok': False, 'path': str(out)}))
    raise SystemExit(2)

for i in range(5):
    sample = {'sample_index': i+1, 'observed_at_utc': datetime.now(timezone.utc).isoformat()}
    ov = fetch_json(session, '/api/ajapp/system-health/overview')
    gsa = fetch_json(session, '/api/ajapp/gsa-sync/overview')
    act = fetch_json(session, '/api/ajapp/activity')
    sample['overview_raw'] = ov
    sample['gsa_raw'] = gsa
    sample['activity_raw'] = act
    if isinstance(ov['body'], dict):
        sample['overview_norm'] = normalize_overview(ov['body'])
    if isinstance(gsa['body'], dict):
        sample['gsa_norm'] = normalize_gsa(gsa['body'])
    if isinstance(act['body'], dict):
        sample['activity_norm'] = normalize_activity(act['body'])
    evidence['samples'].append(sample)
    time.sleep(2)

evidence['browser_cookie'] = {'name': 'aj_token', 'value': session.cookies.get('aj_token')}
raw_path = OUTDIR / f'{TS}-ajapp-system-health-monitor-raw.json'
raw_path.write_text(json.dumps(evidence, indent=2), encoding='utf-8')
print(json.dumps({'ok': True, 'raw_path': str(raw_path)}))
