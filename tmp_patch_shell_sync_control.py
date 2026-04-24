from pathlib import Path

path = Path('/srv/dna-erp/app/static/shell-v576.js')
text = path.read_text()
text = text.replace("""      { id: 'system-health', label: 'System Health', icon: 'health', children: [
        { id: 'system-overview', label: 'Overview' },
        { id: 'gsa-sync', label: 'GSA Sync' },
        { id: 'activity-log', label: 'Activity Log' }
      ]},
""", """      { id: 'system-health', label: 'System Health', icon: 'health', children: [
        { id: 'system-overview', label: 'Overview' },
        { id: 'gsa-sync', label: 'GSA Sync' },
        { id: 'activity-log', label: 'Activity Log' },
        { id: 'sync-control-plane', label: 'Sync Control Plane' }
      ]},
""")
text = text.replace("""    'system-overview': 'system-health', 'gsa-sync': 'system-health', 'activity-log': 'system-health',
""", """    'system-overview': 'system-health', 'gsa-sync': 'system-health', 'activity-log': 'system-health', 'sync-control-plane': 'system-health',
""")
text = text.replace("""    'system-overview': 'system-overview', 'gsa-sync': 'gsa-sync', 'activity-log': 'activity-log',
""", """    'system-overview': 'system-overview', 'gsa-sync': 'gsa-sync', 'activity-log': 'activity-log', 'sync-control-plane': 'sync-control-plane',
""")
text = text.replace("""    'system-overview': 'system-health', 'gsa-sync': 'system-health', 'activity-log': 'system-health',
""", """    'system-overview': 'system-health', 'gsa-sync': 'system-health', 'activity-log': 'system-health', 'sync-control-plane': 'system-health',
""", 1)
text = text.replace("""    'activity-log':      '/static/system-health.html#activity',
""", """    'activity-log':      '/static/system-health.html#activity',
    'sync-control-plane': '/static/sync-control-plane.html',
""")
text = text.replace("""      case 'system-health': return 'system-overview';
""", """      case 'system-health': return 'system-overview';
""")
text = text.replace("""      'activity-log': ['System Health', 'Activity Log'],
""", """      'activity-log': ['System Health', 'Activity Log'],
      'sync-control-plane': ['System Health', 'Sync Control Plane'],
""")
text = text.replace("""      'activity-log': 'activity-log',
""", """      'activity-log': 'activity-log',
      'sync-control-plane': 'sync-control-plane',
""")
text = text.replace("""    return map[last] || 'dashboard';
""", """    return map[last] || 'dashboard';
""")
path.write_text(text)
