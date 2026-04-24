from pathlib import Path

Path('/srv/dna-erp/tests/test_sync_control_plane_assembler.py').write_text(Path('/tmp/tmp_sync_control_plane_test.py').read_text())
Path('/srv/dna-erp/app/assemblers/sync_control_plane.py').write_text(Path('/tmp/tmp_sync_control_plane_assembler.py').read_text())

route = Path('/srv/dna-erp/app/routes/ajapp_proxy_dashboard.py')
text = route.read_text()
marker = '''@ajapp_proxy_dashboard_bp.route("/dashboard/inventory-pulse", methods=["GET"])
'''
if '/dashboard/sync-control-plane' not in text:
    insert = '''@ajapp_proxy_dashboard_bp.route("/dashboard/sync-control-plane", methods=["GET"])
def dashboard_sync_control_plane():
    auth, err = _authenticate_aj_request()
    if err:
        return err

    from app import db
    from app.assemblers.sync_control_plane import build_sync_control_plane_contract, build_sync_domain_row

    now = datetime.now(timezone.utc)
    table_exists = db.session.execute(text("SELECT to_regclass('public.gsa_sync_jobs')")).scalar()
    queue_counts = dict(
        db.session.execute(text("SELECT status, count(*) FROM gsa_sync_jobs GROUP BY status")).fetchall()
    ) if table_exists else {}

    row = db.session.execute(text(
        "SELECT "
        " (SELECT max(last_synced_at) FROM invoices) AS inv_ts, "
        " (SELECT count(*) FROM invoices WHERE last_synced_at >= now() - interval '60 minutes') AS inv_60m, "
        " (SELECT max(last_gsa_sync_at) FROM sales_orders) AS so_ts, "
        " (SELECT count(*) FROM sales_orders WHERE last_gsa_sync_at >= now() - interval '60 minutes') AS so_60m, "
        " (SELECT max(last_gsa_sync_at) FROM styles) AS style_ts, "
        " (SELECT count(*) FROM styles WHERE last_gsa_sync_at >= now() - interval '60 minutes') AS style_60m, "
        " (SELECT max(last_synced_at) FROM payments) AS pay_ts, "
        " (SELECT count(*) FROM payments WHERE last_synced_at >= now() - interval '60 minutes') AS pay_60m, "
        " (SELECT max(last_synced_at) FROM credit_memos) AS cm_ts, "
        " (SELECT count(*) FROM credit_memos WHERE last_synced_at >= now() - interval '60 minutes') AS cm_60m, "
        " (SELECT max(last_synced_at) FROM customer_deposits) AS dep_ts, "
        " (SELECT count(*) FROM customer_deposits WHERE last_synced_at >= now() - interval '60 minutes') AS dep_60m, "
        " (SELECT max(last_synced_at) FROM purchase_orders) AS po_ts, "
        " (SELECT count(*) FROM purchase_orders WHERE last_synced_at >= now() - interval '60 minutes') AS po_60m"
    )).fetchone()

    labels = [
        ('invoices', 'Invoices', row[0], row[1]),
        ('sales_orders', 'Sales Orders', row[2], row[3]),
        ('styles', 'Products', row[4], row[5]),
        ('payments', 'Payments', row[6], row[7]),
        ('credit_memos', 'Credit Memos', row[8], row[9]),
        ('deposits', 'Deposits', row[10], row[11]),
        ('purchase_orders', 'Purchase Orders', row[12], row[13]),
    ]
    domains = []
    worst = 'green'
    rank = {'green': 0, 'amber': 1, 'red': 2}
    shared_queue = {k: int(queue_counts.get(k, 0)) for k in ['queued', 'retrying', 'failed']}
    for key, label, ts, recent in labels:
        if ts and getattr(ts, 'tzinfo', None) is None:
            ts = ts.replace(tzinfo=timezone.utc)
        lag = int((now - ts).total_seconds()) if ts else None
        domain = build_sync_domain_row(key=key, label=label, last_success_at=ts, lag_seconds=lag, recent_count=recent or 0, queue=shared_queue)
        domains.append(domain)
        if rank[domain['status']] > rank[worst]:
            worst = domain['status']

    actions = [
        {'key': 'force_resync', 'label': 'Force resync', 'route': '/api/ajapp/gsa-sync/force-resync', 'method': 'POST'},
        {'key': 'queue_view', 'label': 'Open queue', 'route': '/static/system-health.html#/gsa-sync', 'method': 'NAVIGATE'},
        {'key': 'activity_log', 'label': 'Open activity log', 'route': '/static/system-health.html#/activity-log', 'method': 'NAVIGATE'},
    ]

    return jsonify(build_sync_control_plane_contract(
        generated_at=now,
        posture=worst,
        queue_counts=queue_counts,
        domains=domains,
        actions=actions,
        notes={'source': 'dashboard-sync-control-plane', 'queue_table': 'gsa_sync_jobs'},
    ))


''' + marker
    text = text.replace(marker, insert)
route.write_text(text)

html = Path('/srv/dna-erp/app/static/sync-control-plane.html')
html.write_text('''<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AJ App — Sync Control Plane</title>
  <link rel="stylesheet" href="/static/shell-v576.css?v=sync-control-1">
  <script defer src="/static/shell-v576.js?v=sync-control-1"></script>
  <style>
    body{background:#0f1115;color:#e8eaed;font:14px/1.4 Inter,system-ui,sans-serif} .wrap{max-width:1200px;margin:0 auto;padding:24px}
    .head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:20px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
    .card{background:#171a21;border:1px solid #2a2f3a;border-radius:14px;padding:14px}.k{font-size:12px;color:#9aa0aa;text-transform:uppercase;letter-spacing:.06em}.v{font-size:24px;font-weight:700}
    .green{color:#4ad295}.amber{color:#ffbf47}.red{color:#ff6b6b}.actions{display:flex;gap:8px;flex-wrap:wrap}.btn{padding:8px 12px;border:1px solid #394150;border-radius:10px;background:#222733;color:#fff;text-decoration:none}
    table{width:100%;border-collapse:collapse;margin-top:16px} th,td{padding:10px;border-bottom:1px solid #2a2f3a;text-align:left}.mono{font-family:ui-monospace,SFMono-Regular,monospace}
  </style>
</head>
<body><div class="wrap"><div class="head"><div><h1>Sync Control Plane</h1><div id="sub">Loading…</div></div><div class="actions" id="actions"></div></div><div class="grid"><div class="card"><div class="k">Posture</div><div class="v" id="posture">—</div></div><div class="card"><div class="k">Queued</div><div class="v mono" id="queued">—</div></div><div class="card"><div class="k">Retrying</div><div class="v mono" id="retrying">—</div></div><div class="card"><div class="k">Failed</div><div class="v mono" id="failed">—</div></div></div><div class="card" style="margin-top:16px"><table><thead><tr><th>Domain</th><th>Status</th><th>Last success</th><th>Lag</th><th>Recent 60m</th><th>Queue</th></tr></thead><tbody id="rows"><tr><td colspan="6">Loading…</td></tr></tbody></table></div></div><script>
fetch('/api/ajapp/dashboard/sync-control-plane',{credentials:'same-origin'}).then(r=>r.json()).then(d=>{
 document.getElementById('sub').textContent='Generated '+(d.generated_at||'—');
 document.getElementById('posture').textContent=d.posture||'—'; document.getElementById('posture').className='v '+(d.posture||'');
 document.getElementById('queued').textContent=d.queue.queued; document.getElementById('retrying').textContent=d.queue.retrying; document.getElementById('failed').textContent=d.queue.failed;
 document.getElementById('actions').innerHTML=(d.actions||[]).map(a=>'<a class="btn" href="'+a.route+'">'+a.label+'</a>').join('');
 document.getElementById('rows').innerHTML=(d.domains||[]).map(x=>'<tr><td>'+x.label+'</td><td class="'+x.status+'">'+x.status+'</td><td class="mono">'+(x.last_success_at||'—')+'</td><td class="mono">'+(x.lag_seconds==null?'—':x.lag_seconds+'s')+'</td><td class="mono">'+x.recent_count+'</td><td class="mono">q='+x.queue.queued+' r='+x.queue.retrying+' f='+x.queue.failed+'</td></tr>').join('');
}).catch(e=>{document.getElementById('sub').textContent='Load failed: '+e})
</script></body></html>''')
