#!/usr/bin/env python3
import json, os, subprocess, sys, time, re
from datetime import datetime, timezone
from pathlib import Path

import requests

BASES = [
    'https://ajapp.dnacouture.net',
    'https://production.dnacouture.net',
]
LOGIN_PATHS = [
    '/auth/login',
    '/auth/login?next=%2F',
    '/auth/login?next=%2Fstatic%2Fsystem-health.html',
]
ROUTES = [
    '/api/ajapp/system-health/overview',
    '/api/ajapp/gsa-sync/overview',
    '/api/ajapp/activity',
]
SECRET_CANDIDATES = [
    'production-dna-erp-admin',
    'production-dnacouture-jason',
]
SECRET_HELPER = os.path.expanduser('~/.hermes/scripts/lisa-secret')
OUTDIR = Path(os.path.expanduser('~/.hermes/incidents'))
OUTDIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
JSON_PATH = OUTDIR / f'{TS}-ajapp-system-health-monitor.json'
LATEST_PATH = OUTDIR / 'latest-ajapp-system-health-probe.json'


def sh(args):
    return subprocess.run(args, capture_output=True, text=True, check=False)


def get_secret(name):
    p = sh([SECRET_HELPER, 'get', name])
    if p.returncode != 0:
        return None
    txt = p.stdout.strip()
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        return {'value': txt}


def response_meta(resp):
    info = {
        'status': resp.status_code,
        'content_type': resp.headers.get('content-type'),
        'url': resp.url,
    }
    text = resp.text[:4000]
    try:
        info['json'] = resp.json()
    except Exception:
        info['text_preview'] = text
        m = re.search(r'<title>(.*?)</title>', text, re.I | re.S)
        if m:
            info['title'] = re.sub(r'\s+', ' ', m.group(1)).strip()
    return info


def extract_gsa_summary(payload):
    out = {
        'status': None,
        'metrics': {},
        'incident_ids': [],
        'incidents_len': None,
        'posture': payload.get('posture') if isinstance(payload, dict) else None,
        'source_notes': payload.get('source_notes') if isinstance(payload, dict) else None,
    }
    if not isinstance(payload, dict):
        return out
    incidents = payload.get('incidents') or []
    out['incidents_len'] = len(incidents)
    for inc in incidents:
        if isinstance(inc, dict):
            out['incident_ids'].append(inc.get('id'))
    for subsystem in payload.get('subsystems') or []:
        if isinstance(subsystem, dict) and subsystem.get('key') == 'gsa_sync':
            out['status'] = subsystem.get('status')
            metrics = {}
            for m in subsystem.get('metrics') or []:
                if isinstance(m, dict) and 'label' in m:
                    metrics[m['label']] = m.get('value')
            out['metrics'] = metrics
            out['placeholder'] = subsystem.get('placeholder')
            out['label'] = subsystem.get('label')
    return out


def extract_placeholder(payload):
    res = {}
    if not isinstance(payload, dict):
        return res
    for subsystem in payload.get('subsystems') or []:
        if not isinstance(subsystem, dict):
            continue
        key = subsystem.get('key')
        if key in ('email', 'public_api', 'backups'):
            res[key] = {
                'status': subsystem.get('status'),
                'placeholder': subsystem.get('placeholder'),
                'metrics': {m.get('label'): m.get('value') for m in (subsystem.get('metrics') or []) if isinstance(m, dict)},
                'notes': subsystem.get('notes'),
            }
    return res


def auth_attempt(base, login_path, secret_name, secret):
    s = requests.Session()
    login_url = base + login_path
    try:
        pre = s.get(login_url, timeout=20, allow_redirects=True)
    except Exception as e:
        return {'ok': False, 'error': f'pre_get:{e}', 'base': base, 'login_path': login_path, 'secret_name': secret_name}
    body = {'username': secret.get('username'), 'password': secret.get('password')}
    try:
        post = s.post(login_url, json=body, timeout=20, allow_redirects=True)
    except Exception as e:
        return {'ok': False, 'error': f'post:{e}', 'base': base, 'login_path': login_path, 'secret_name': secret_name, 'pre_status': pre.status_code}
    try:
        post_json = post.json()
    except Exception:
        post_json = None
    ok = post.status_code == 200 and (
        ('aj_token' in s.cookies) or
        (isinstance(post_json, dict) and (post_json.get('token') or post_json.get('user')))
    )
    return {
        'ok': ok,
        'base': base,
        'login_path': login_path,
        'secret_name': secret_name,
        'pre_status': pre.status_code,
        'post_status': post.status_code,
        'has_cookie': 'aj_token' in s.cookies,
        'body_keys': sorted(list(post_json.keys())) if isinstance(post_json, dict) else None,
        'user': post_json.get('user') if isinstance(post_json, dict) else None,
        'session': s if ok else None,
        'error_body': post_json if not ok else None,
    }


def fetch_json(sess, url):
    try:
        r = sess.get(url, timeout=25)
        info = response_meta(r)
        return info
    except Exception as e:
        return {'error': str(e)}


def main():
    artifact = {
        'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'bases': BASES,
        'unauth': {},
        'auth_attempts': [],
        'selected_auth': None,
        'samples': [],
        'html_checks': {},
    }

    for base in BASES:
        artifact['unauth'][base] = {}
        for route in ROUTES + ['/static/system-health.html']:
            try:
                r = requests.get(base + route, timeout=20, allow_redirects=True)
                artifact['unauth'][base][route] = response_meta(r)
            except Exception as e:
                artifact['unauth'][base][route] = {'error': str(e)}

    selected = None
    for secret_name in SECRET_CANDIDATES:
        secret = get_secret(secret_name)
        if not isinstance(secret, dict):
            continue
        if not secret.get('username') or not secret.get('password'):
            continue
        for base in BASES:
            for login_path in LOGIN_PATHS:
                attempt = auth_attempt(base, login_path, secret_name, secret)
                artifact['auth_attempts'].append({k: v for k, v in attempt.items() if k != 'session'})
                if attempt.get('ok') and selected is None:
                    selected = attempt
    if selected:
        artifact['selected_auth'] = {k: v for k, v in selected.items() if k != 'session'}
        sess = selected['session']
        base = selected['base']
        for i in range(5):
            sample = {'index': i + 1, 'at_utc': datetime.now(timezone.utc).isoformat(), 'base': base, 'routes': {}}
            for route in ROUTES:
                sample['routes'][route] = fetch_json(sess, base + route)
            sample['overview_gsa'] = extract_gsa_summary(sample['routes']['/api/ajapp/system-health/overview'].get('json'))
            gsa = sample['routes']['/api/ajapp/gsa-sync/overview'].get('json')
            if isinstance(gsa, dict):
                sample['gsa_truth'] = {
                    'last_success_at': gsa.get('last_success_at'),
                    'lag_seconds': gsa.get('lag_seconds'),
                    'throughput_per_min': gsa.get('throughput_per_min'),
                    'active_last_60m': gsa.get('active_last_60m'),
                    'queued': gsa.get('queued'),
                    'retrying': gsa.get('retrying'),
                    'failed': gsa.get('failed'),
                    'newest_domain': gsa.get('newest_domain'),
                    'source_note': gsa.get('source_note'),
                    'domain_freshness': gsa.get('domain_freshness'),
                }
            act = sample['routes']['/api/ajapp/activity'].get('json')
            if isinstance(act, dict):
                items = act.get('items') or act.get('activity') or []
                sample['activity_summary'] = {
                    'total': act.get('total'),
                    'items_len': len(items) if isinstance(items, list) else None,
                    'first_actions': [x.get('action') for x in items[:10] if isinstance(x, dict)],
                    'first_timestamps': [x.get('timestamp') or x.get('created_at') for x in items[:5] if isinstance(x, dict)],
                }
            artifact['samples'].append(sample)
            time.sleep(2)
        try:
            rh = sess.get(base + '/static/system-health.html', timeout=20, allow_redirects=True)
            html_text = rh.text[:120000]
            artifact['html_checks']['authenticated'] = {
                **response_meta(rh),
                'contains_not_wired': 'Not wired' in html_text,
                'contains_gsa_operational': 'GSA Sync Operational' in html_text,
                'contains_gsa_degraded': 'GSA Sync Degraded' in html_text,
                'contains_incidents_active': 'Incidents 1 active' in html_text or 'Incidents 2 active' in html_text or 'Active incident' in html_text,
                'contains_some_subsystems_degraded': 'Some subsystems degraded' in html_text,
            }
        except Exception as e:
            artifact['html_checks']['authenticated'] = {'error': str(e)}

    if artifact['samples']:
        artifact['latest_overview_posture'] = artifact['samples'][-1]['overview_gsa'].get('posture')
        artifact['placeholder_subsystems'] = extract_placeholder(artifact['samples'][-1]['routes']['/api/ajapp/system-health/overview'].get('json'))

    JSON_PATH.write_text(json.dumps(artifact, indent=2), encoding='utf-8')
    LATEST_PATH.write_text(json.dumps(artifact, indent=2), encoding='utf-8')
    print(json.dumps({'json_path': str(JSON_PATH), 'latest_path': str(LATEST_PATH), 'selected_auth': artifact['selected_auth']}, indent=2))

if __name__ == '__main__':
    main()
