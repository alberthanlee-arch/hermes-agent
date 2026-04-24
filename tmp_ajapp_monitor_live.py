import json, os, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import requests

BASES = ['https://ajapp.dnacouture.net', 'https://production.dnacouture.net']
LOGIN_PATHS = ['/auth/login', '/auth/login?next=%2F']
CANONICAL_BROWSER_PATH = 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html'
ROUTES = ['/api/ajapp/system-health/overview', '/api/ajapp/gsa-sync/overview', '/api/ajapp/activity']
SECRET_NAMES = ['production-dna-erp-admin', 'production-dnacouture-jason']
HELPER = os.path.expanduser('~/.hermes/scripts/lisa-secret')
OUTDIR = Path(os.path.expanduser('~/.hermes/incidents'))
OUTDIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def jdump(x):
    return json.dumps(x, indent=2, ensure_ascii=False)


def fetch(session, url):
    r = session.get(url, timeout=20, allow_redirects=True)
    body = None
    try:
        body = r.json()
    except Exception:
        pass
    return {
        'status': r.status_code,
        'final_url': r.url,
        'content_type': r.headers.get('content-type', ''),
        'body': body,
        'title_login': ('AJ App — Login' in r.text) if 'text/html' in r.headers.get('content-type', '') else False,
        'text_snippet': (r.text[:300] if body is None else None),
    }


def get_secret(name):
    raw = subprocess.check_output([HELPER, 'get', name], text=True)
    return json.loads(raw)


def try_login(base, login_path, secret_name):
    secret = get_secret(secret_name)
    s = requests.Session()
    login_url = f'{base}{login_path}'
    pre = s.get(login_url, timeout=20)
    post = s.post(login_url, json={'username': secret['username'], 'password': secret['password']}, timeout=20)
    try:
        body = post.json()
    except Exception:
        body = {'raw': post.text[:400]}
    cookies = s.cookies.get_dict()
    ok = post.status_code == 200 and ('aj_token' in cookies or ('token' in body) or ('user' in body))
    return ok, s, {
        'secret_name': secret_name,
        'base': base,
        'login_path': login_path,
        'pre_status': pre.status_code,
        'post_status': post.status_code,
        'body_keys': sorted(body.keys()) if isinstance(body, dict) else None,
        'cookie_names': sorted(cookies.keys()),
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
        'incident_count': len(body.get('incidents') or []),
        'incident_ids': [i.get('id') for i in (body.get('incidents') or []) if isinstance(i, dict)],
        'source_notes': body.get('source_notes') or {},
        'gsa_status': gsa.get('status'),
        'gsa_summary': gsa.get('summary'),
        'gsa_metrics': metric_map(gsa),
        'gsa_notes': gsa.get('notes'),
        'gsa_stall_signals': gsa.get('stall_signals'),
        'placeholder_subsystems': placeholders,
    }


def normalize_gsa(body):
    out = {k: body.get(k) for k in [
        'last_success_at','lag_seconds','throughput_per_min','active_last_60m','active_last_5m',
        'queued','retrying','failed','completed','domain_freshness','source_note','stalest_domain','stalest_lag_seconds'
    ]}
    if out.get('stalest_domain') is None and isinstance(out.get('domain_freshness'), dict) and out['domain_freshness']:
        pairs = sorted(out['domain_freshness'].items(), key=lambda kv: kv[1])
        out['stalest_domain'] = pairs[0][0]
    return out


def normalize_activity(body):
    items = body.get('items') or body.get('activity') or []
    if not isinstance(items, list):
        items = []
    return {
        'total': body.get('total', len(items)),
        'page': body.get('page'),
        'per_page': body.get('per_page'),
        'source': body.get('source'),
        'items_preview': items[:6],
    }


artifact = {
    'timestamp_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    'canonical_browser_path': CANONICAL_BROWSER_PATH,
    'unauth': {},
    'auth_attempts': [],
    'selected_auth': None,
}

for base in BASES:
    s = requests.Session()
    artifact['unauth'][base] = {}
    for route in ROUTES + ['/static/system-health.html']:
        artifact['unauth'][base][route] = fetch(s, f'{base}{route}')

session = None
for secret_name in SECRET_NAMES:
    for base in BASES:
        for login_path in LOGIN_PATHS:
            ok, s, meta = try_login(base, login_path, secret_name)
            artifact['auth_attempts'].append(meta)
            if ok:
                session = s
                artifact['selected_auth'] = {'secret_name': secret_name, 'base': base, 'login_path': login_path}
                break
        if session:
            break
    if session:
        break

if not session:
    out = OUTDIR / f'{TS}-ajapp-system-health-monitor-raw.json'
    out.write_text(jdump(artifact), encoding='utf-8')
    print(json.dumps({'ok': False, 'artifact': str(out)}))
    raise SystemExit(2)

overview = None
activity = None
gsa_repeated = []
for i in range(5):
    ov = fetch(session, f"{artifact['selected_auth']['base']}/api/ajapp/system-health/overview")
    if overview is None:
        overview = ov
    gsa = fetch(session, f"{artifact['selected_auth']['base']}/api/ajapp/gsa-sync/overview")
    gsa['observed_at_utc'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    gsa_repeated.append(gsa)
    act = fetch(session, f"{artifact['selected_auth']['base']}/api/ajapp/activity")
    if activity is None:
        activity = act
    time.sleep(2)

summary = {
    'timestamp_utc': artifact['timestamp_utc'],
    'selected_auth': artifact['selected_auth'],
    'unauth': artifact['unauth'],
    'overview': normalize_overview(overview['body']) if isinstance(overview.get('body'), dict) else {'status': overview['status'], 'body_type': type(overview.get('body')).__name__},
    'gsa_truth_repeated': [dict({'status': item['status']}, **(normalize_gsa(item['body']) if isinstance(item.get('body'), dict) else {'body_type': type(item.get('body')).__name__}), observed_at_utc=item['observed_at_utc']) for item in gsa_repeated],
    'gsa_truth_latest': None,
    'activity_latest': normalize_activity(activity['body']) if isinstance(activity.get('body'), dict) else {'status': activity['status'], 'body_type': type(activity.get('body')).__name__},
}
summary['gsa_truth_latest'] = summary['gsa_truth_repeated'][-1] if summary['gsa_truth_repeated'] else None
raw = dict(artifact)
raw['overview_raw'] = overview
raw['gsa_truth_raw_repeated'] = gsa_repeated
raw['activity_raw'] = activity
json_path = OUTDIR / f'{TS}-ajapp-system-health-monitor.json'
raw_path = OUTDIR / f'{TS}-ajapp-system-health-monitor-raw.json'
latest_json = OUTDIR / 'ajapp-system-health-monitor-latest.json'
json_path.write_text(jdump(summary), encoding='utf-8')
raw_path.write_text(jdump(raw), encoding='utf-8')
latest_json.write_text(jdump(summary), encoding='utf-8')
print(json.dumps({'ok': True, 'json_path': str(json_path), 'raw_path': str(raw_path)}))
