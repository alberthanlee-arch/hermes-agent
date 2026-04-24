from pathlib import Path

Path('/srv/dna-erp/tests/test_sync_control_plane_timer_parser.py').write_text(Path('/tmp/tmp_sync_control_plane_timer_test.py').read_text())
Path('/srv/dna-erp/app/assemblers/sync_control_plane.py').write_text(Path('/tmp/tmp_sync_control_plane_assembler.py').read_text())

route = Path('/srv/dna-erp/app/routes/ajapp_proxy_dashboard.py')
text = route.read_text()
old = "from app.assemblers.sync_control_plane import build_sync_control_plane_contract, build_sync_domain_row\n"
new = "from app.assemblers.sync_control_plane import build_sync_control_plane_contract, build_sync_domain_row, parse_systemd_timer_lines\n"
text = text.replace(old, new)
old_actions = """    actions = [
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
"""
new_actions = """    actions = [
        {'key': 'force_resync', 'label': 'Force resync', 'route': '/api/ajapp/gsa-sync/force-resync', 'method': 'POST'},
        {'key': 'queue_view', 'label': 'Open queue', 'route': '/static/system-health.html#/gsa-sync', 'method': 'NAVIGATE'},
        {'key': 'activity_log', 'label': 'Open activity log', 'route': '/static/system-health.html#/activity-log', 'method': 'NAVIGATE'},
    ]

    lane_units = {
        'fast': 'fast-sync.timer',
        'ops': 'ops-sync.timer',
        'catalog': 'catalog-sync.timer',
        'reconcile': 'reconcile-sync.timer',
    }
    lane_schedules = {
        'fast': 'every 15 minutes',
        'ops': 'every 30 minutes',
        'catalog': 'every 3 hours',
        'reconcile': 'every 6 hours',
    }
    lanes = []
    try:
        import subprocess
        proc = subprocess.run(
            ['systemctl', '--user', 'list-timers', '--all', '--no-pager', '--plain'],
            capture_output=True, text=True, check=False, timeout=10
        )
        parsed = parse_systemd_timer_lines(proc.stdout.splitlines(), lane_units)
    except Exception:
        parsed = {}
    for key in ['fast', 'ops', 'catalog', 'reconcile']:
        row = parsed.get(key, {})
        lanes.append({
            'key': key,
            'label': key.title(),
            'schedule': lane_schedules[key],
            'timer_unit': lane_units[key],
            'next_run': row.get('next_run'),
            'left': row.get('left'),
            'last_run': row.get('last_run'),
            'raw': row.get('raw'),
        })

    payload = build_sync_control_plane_contract(
        generated_at=now,
        posture=worst,
        queue_counts=queue_counts,
        domains=domains,
        actions=actions,
        notes={'source': 'dashboard-sync-control-plane', 'queue_table': 'gsa_sync_jobs'},
    )
    payload['lanes'] = lanes
    return jsonify(payload)
"""
text = text.replace(old_actions, new_actions)
route.write_text(text)

html = Path('/srv/dna-erp/app/static/sync-control-plane.html')
body = html.read_text()
body = body.replace('</div><div class="card" style="margin-top:16px"><table><thead><tr><th>Domain</th><th>Status</th><th>Last success</th><th>Lag</th><th>Recent 60m</th><th>Queue</th></tr></thead><tbody id="rows"><tr><td colspan="6">Loading…</td></tr></tbody></table></div></div><script>', '</div><div class="card" style="margin-top:16px"><h3 style="margin:0 0 12px">Scheduler Lanes</h3><table><thead><tr><th>Lane</th><th>Schedule</th><th>Next run</th><th>ETA</th><th>Last run</th></tr></thead><tbody id="lanes"><tr><td colspan="5">Loading…</td></tr></tbody></table></div><div class="card" style="margin-top:16px"><table><thead><tr><th>Domain</th><th>Status</th><th>Last success</th><th>Lag</th><th>Recent 60m</th><th>Queue</th></tr></thead><tbody id="rows"><tr><td colspan="6">Loading…</td></tr></tbody></table></div></div><script>')
body = body.replace("document.getElementById('actions').innerHTML=(d.actions||[]).map(a=>'<a class=\"btn\" href=\"'+a.route+'\">'+a.label+'</a>').join('');\n document.getElementById('rows').innerHTML=(d.domains||[]).map(x=>'<tr><td>'+x.label+'</td><td class=\"'+x.status+'\">'+x.status+'</td><td class=\"mono\">'+(x.last_success_at||'—')+'</td><td class=\"mono\">'+(x.lag_seconds==null?'—':x.lag_seconds+'s')+'</td><td class=\"mono\">'+x.recent_count+'</td><td class=\"mono\">q='+x.queue.queued+' r='+x.queue.retrying+' f='+x.queue.failed+'</td></tr>').join('');",
"document.getElementById('actions').innerHTML=(d.actions||[]).map(a=>'<a class=\\\"btn\\\" href=\\\"'+a.route+'\\\">'+a.label+'</a>').join('');\n document.getElementById('lanes').innerHTML=(d.lanes||[]).map(x=>'<tr><td>'+x.label+'</td><td>'+x.schedule+'</td><td class=\\\"mono\\\">'+(x.next_run||'—')+'</td><td class=\\\"mono\\\">'+(x.left||'—')+'</td><td class=\\\"mono\\\">'+(x.last_run||'—')+'</td></tr>').join('');\n document.getElementById('rows').innerHTML=(d.domains||[]).map(x=>'<tr><td>'+x.label+'</td><td class=\\\"'+x.status+'\\\">'+x.status+'</td><td class=\\\"mono\\\">'+(x.last_success_at||'—')+'</td><td class=\\\"mono\\\">'+(x.lag_seconds==null?'—':x.lag_seconds+'s')+'</td><td class=\\\"mono\\\">'+x.recent_count+'</td><td class=\\\"mono\\\">q='+x.queue.queued+' r='+x.queue.retrying+' f='+x.queue.failed+'</td></tr>').join('');")
html.write_text(body)
