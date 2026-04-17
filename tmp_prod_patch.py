from pathlib import Path
import shutil, time
base = Path('/srv/dna-erp')
files = [
    base/'app/static/production-shell.js',
    base/'app/static/styles.css',
    base/'app/templates/production_dashboard.html',
    base/'app/static/fabric-rolls.html',
    base/'app/static/fabric-roll-detail.html',
    base/'app/static/purchase-orders.html',
    base/'app/static/purchase-order-detail.html',
    base/'app/static/settings.html',
]
stamp = time.strftime('%Y%m%d-%H%M%S')
for f in files:
    shutil.copy2(f, f.with_name(f.name + f'.bak-lisa-production-theme-{stamp}'))

p = base/'app/static/production-shell.js'
text = p.read_text()
text = text.replace(
"function currentChildHref(mod){ const exact = (mod.children || []).find(child => (child.match || []).includes(path)); return exact ? exact.href.split('?')[0] : ''; }\n  function renderSidebar(){",
"function currentChildHref(mod){ const exact = (mod.children || []).find(child => (child.match || []).includes(path)); return exact ? exact.href.split('?')[0] : ''; }\n  function currentChild(mod){ return (mod.children || []).find(child => (child.match || []).includes(path)) || null; }\n  function renderSidebar(){")
text = text.replace(
"return `<li class=\"${openClass.trim()}\" data-module=\"${mod.key}\"><a href=\"${mod.href}\" title=\"${mod.label}\">${iconSvg(mod.key, 'shell-icon')}<span class=\"nav-label\">${mod.label}</span>${hasChildren ? iconSvg('chevron', 'shell-chevron') : ''}</a>${childHtml}</li>`;",
"return `<li class=\"${openClass.trim()}\" data-module=\"${mod.key}\"><a href=\"${mod.href}\">${iconSvg(mod.key, 'shell-icon')}<span class=\"nav-label\">${mod.label}</span>${hasChildren ? iconSvg('chevron', 'shell-chevron') : ''}</a>${childHtml}</li>`;")
old_sidebar_tail = " anchor.addEventListener('click', (ev) => { if (window.innerWidth <= 768) return; if (document.body.classList.contains('shell-rail')) { ev.preventDefault(); sideMenu.querySelectorAll('li.has-submenu').forEach(node => { if (node !== li) node.classList.remove('menu-open', 'menu-hover-open'); }); li.classList.toggle('menu-open'); return; } if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return; ev.preventDefault(); const open = li.classList.contains('menu-open'); sideMenu.querySelectorAll('li.has-submenu').forEach(node => node.classList.remove('menu-open')); if (!open) li.classList.add('menu-open'); }); li.addEventListener('mouseenter', () => { if (window.innerWidth > 768 && document.body.classList.contains('shell-rail')) li.classList.add('menu-hover-open'); }); li.addEventListener('mouseleave', () => { if (document.body.classList.contains('shell-rail')) li.classList.remove('menu-hover-open'); }); }); }"
new_sidebar_tail = " anchor.addEventListener('click', (ev) => { if (window.innerWidth <= 768) return; if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return; ev.preventDefault(); const open = li.classList.contains('menu-open'); sideMenu.querySelectorAll('li.has-submenu').forEach(node => node.classList.remove('menu-open')); if (!open) li.classList.add('menu-open'); }); }); }"
text = text.replace(old_sidebar_tail, new_sidebar_tail)
old_topbar = "function injectGlobalBar(){ const nav = document.querySelector('.navbar.navbar-fixed-top'); if (!nav || nav.dataset.shellReady === '1') return; nav.dataset.shellReady = '1'; nav.classList.add('shell-global-bar'); nav.innerHTML = `<div class=\"shell-topbar\"><div class=\"shell-topbar-left\"><a class=\"navbar-minimalize btn btn-primary shell-nav-toggle\" href=\"#\" title=\"Toggle shell\">${iconSvg('menu', 'shell-mini-icon')}</a><div class=\"shell-utility-icons\"><a href=\"${route('fabric-rolls.html')}\" title=\"Fabric\">${iconSvg('fabric', 'shell-mini-icon')}</a><a href=\"${route('purchase-orders.html')}\" title=\"Purchase Orders\">${iconSvg('purchase-orders', 'shell-mini-icon')}</a></div></div><div class=\"shell-global-search\" style=\"grid-template-columns:1fr;\"><div class=\"form-control\" style=\"display:flex;align-items:center;border-radius:12px;background:#121821;color:#94a3b8;\">Production ERP shell</div></div><ul class=\"nav navbar-top-links navbar-right shell-topbar-right\"><li><span class=\"m-r-sm text-muted welcome-message\">Production</span></li><li><a href=\"${route('settings.html')}\" id=\"shellSettingsLink\">Settings</a></li><li><a href=\"${logoutRoute()}\" id=\"shellLogoffLink\">Sign Out</a></li></ul></div>`; }"
new_topbar = "function injectGlobalBar(){ const nav = document.querySelector('.navbar.navbar-fixed-top'); if (!nav || nav.dataset.shellReady === '1') return; nav.dataset.shellReady = '1'; nav.classList.add('shell-global-bar','shell-global-bar-minimal'); const activeModule = currentModule(); const activeChild = currentChild(activeModule); const sectionTitle = document.body?.dataset?.shellSection || activeModule.label || 'Production'; const pageTitle = document.body?.dataset?.shellTitle || (activeChild ? activeChild.label : sectionTitle); const quickLinks = [[route('fabric-rolls.html'),'Fabric', activeModule.key === 'fabric'], [route('purchase-orders.html'),'Purchase Orders', activeModule.key === 'purchase-orders'], [route('settings.html'),'Settings', activeModule.key === 'settings']].map(([href,label,active]) => `<a href=\"${href}\" class=\"${active ? 'active' : ''}\">${label}</a>`).join(''); nav.innerHTML = `<div class=\"shell-topbar shell-topbar-minimal shell-topbar-compact\"><div class=\"shell-topbar-left\"><a class=\"navbar-minimalize btn btn-primary shell-nav-toggle\" href=\"#\" title=\"Toggle shell\">${iconSvg('menu', 'shell-mini-icon')}</a><div class=\"shell-context-block\"><div class=\"shell-context-kicker\">Production ERP</div><div class=\"shell-context-title\">${sectionTitle}</div><div class=\"shell-context-subtitle\">${pageTitle}</div></div></div><div class=\"shell-quicklinks\">${quickLinks}</div><ul class=\"nav navbar-top-links navbar-right shell-topbar-right\"><li><span class=\"m-r-sm text-muted welcome-message\">Production</span></li><li><a href=\"${route('settings.html')}\" id=\"shellSettingsLink\">Settings</a></li><li><a href=\"${logoutRoute()}\" id=\"shellLogoffLink\">Sign Out</a></li></ul></div>`; }"
text = text.replace(old_topbar, new_topbar)
p.write_text(text)

p = base/'app/static/styles.css'
text = p.read_text()
append = """

/* lisa production theme + user settings 20260417 */
body.production-shell-page,
body.production-shell-page #page-wrapper,
body.production-shell-page .gray-bg,
body.production-shell-page .wrapper-content,
body.production-shell-page .wrapper.wrapper-content{background:#0b0f14 !important;color:#e5e7eb !important;}
body.production-shell-page .navbar.navbar-fixed-top,
body.production-shell-page .border-bottom,
body.production-shell-page .white-bg,
body.production-shell-page .page-heading{background:#121821 !important;border-color:#273244 !important;color:#e5e7eb !important;}
body.production-shell-page .page-heading h2,
body.production-shell-page .breadcrumb,
body.production-shell-page .breadcrumb a,
body.production-shell-page .welcome-message,
body.production-shell-page .panelnote,
body.production-shell-page .mini-kv,
body.production-shell-page .po-field .lbl,
body.production-shell-page .po-field .val,
body.production-shell-page .po-card,
body.production-shell-page .po-card h4,
body.production-shell-page .resultmeta,
body.production-shell-page .setting-card p,
body.production-shell-page .note-list,
body.production-shell-page .notes-box{color:#cbd5e1 !important;}
body.production-shell-page .panel.panel-default,
body.production-shell-page .panel-body,
body.production-shell-page .po-card,
body.production-shell-page .item-table,
body.production-shell-page .po-table,
body.production-shell-page .recv-card,
body.production-shell-page .setting-card,
body.production-shell-page .hero-panel,
body.production-shell-page .totals .ibox,
body.production-shell-page .totals .ibox-content,
body.production-shell-page .po-stats .stat-box,
body.production-shell-page .po-totals .total-box,
body.production-shell-page .notes-box{background:#121821 !important;border-color:#273244 !important;box-shadow:none !important;}
body.production-shell-page .panel-heading,
body.production-shell-page .item-table th,
body.production-shell-page .po-table th,
body.production-shell-page .recv-item-table th{background:#0f141d !important;color:#94a3b8 !important;border-bottom-color:#273244 !important;}
body.production-shell-page .item-table td,
body.production-shell-page .po-table td,
body.production-shell-page .recv-item-table td{background:#121821 !important;color:#e5e7eb !important;border-bottom-color:#273244 !important;}
body.production-shell-page .item-table tr:hover td,
body.production-shell-page .po-table tr:hover td{background:#18222e !important;}
body.production-shell-page .metric-value,
body.production-shell-page .total-value,
body.production-shell-page .stat-value,
body.production-shell-page .hero-panel h2,
body.production-shell-page .setting-card h3{color:#f8fafc !important;}
body.production-shell-page .metric-label,
body.production-shell-page .stat-label,
body.production-shell-page .total-label,
body.production-shell-page .shell-context-kicker,
body.production-shell-page .shell-context-subtitle,
body.production-shell-page .shell-section-label{color:#94a3b8 !important;}
body.production-shell-page .btn.btn-white,
body.production-shell-page .btn.btn-default{background:#121821 !important;border-color:#334155 !important;color:#e5e7eb !important;}
body.production-shell-page .btn.btn-white:hover,
body.production-shell-page .btn.btn-default:hover{background:#18222e !important;border-color:#475569 !important;color:#f8fafc !important;}
body.production-shell-page.theme-light,
body.production-shell-page.theme-light #page-wrapper,
body.production-shell-page.theme-light .gray-bg,
body.production-shell-page.theme-light .wrapper-content,
body.production-shell-page.theme-light .wrapper.wrapper-content{background:#f5f7fb !important;color:#111827 !important;}
body.production-shell-page.theme-light .navbar.navbar-fixed-top,
body.production-shell-page.theme-light .border-bottom,
body.production-shell-page.theme-light .white-bg,
body.production-shell-page.theme-light .page-heading{background:#ffffff !important;border-color:#dbe3ef !important;color:#111827 !important;}
body.production-shell-page.theme-light .page-heading h2,
body.production-shell-page.theme-light .breadcrumb,
body.production-shell-page.theme-light .breadcrumb a,
body.production-shell-page.theme-light .welcome-message,
body.production-shell-page.theme-light .panelnote,
body.production-shell-page.theme-light .mini-kv,
body.production-shell-page.theme-light .po-field .lbl,
body.production-shell-page.theme-light .po-field .val,
body.production-shell-page.theme-light .po-card,
body.production-shell-page.theme-light .po-card h4,
body.production-shell-page.theme-light .resultmeta,
body.production-shell-page.theme-light .setting-card p,
body.production-shell-page.theme-light .note-list,
body.production-shell-page.theme-light .notes-box{color:#475467 !important;}
body.production-shell-page.theme-light .panel.panel-default,
body.production-shell-page.theme-light .panel-body,
body.production-shell-page.theme-light .po-card,
body.production-shell-page.theme-light .item-table,
body.production-shell-page.theme-light .po-table,
body.production-shell-page.theme-light .recv-card,
body.production-shell-page.theme-light .setting-card,
body.production-shell-page.theme-light .hero-panel,
body.production-shell-page.theme-light .totals .ibox,
body.production-shell-page.theme-light .totals .ibox-content,
body.production-shell-page.theme-light .po-stats .stat-box,
body.production-shell-page.theme-light .po-totals .total-box,
body.production-shell-page.theme-light .notes-box{background:#ffffff !important;border-color:#dbe3ef !important;box-shadow:0 1px 2px rgba(15,23,42,.05) !important;}
body.production-shell-page.theme-light .panel-heading,
body.production-shell-page.theme-light .item-table th,
body.production-shell-page.theme-light .po-table th,
body.production-shell-page.theme-light .recv-item-table th{background:#f8fafc !important;color:#667085 !important;border-bottom-color:#dbe3ef !important;}
body.production-shell-page.theme-light .item-table td,
body.production-shell-page.theme-light .po-table td,
body.production-shell-page.theme-light .recv-item-table td{background:#ffffff !important;color:#111827 !important;border-bottom-color:#e5e7eb !important;}
body.production-shell-page.theme-light .item-table tr:hover td,
body.production-shell-page.theme-light .po-table tr:hover td{background:#f8fafc !important;}
body.production-shell-page.theme-light .metric-value,
body.production-shell-page.theme-light .total-value,
body.production-shell-page.theme-light .stat-value,
body.production-shell-page.theme-light .hero-panel h2,
body.production-shell-page.theme-light .setting-card h3{color:#111827 !important;}
body.production-shell-page.theme-light .metric-label,
body.production-shell-page.theme-light .stat-label,
body.production-shell-page.theme-light .total-label,
body.production-shell-page.theme-light .shell-context-kicker,
body.production-shell-page.theme-light .shell-context-subtitle,
body.production-shell-page.theme-light .shell-section-label{color:#667085 !important;}
.theme-choice-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;}
.theme-choice{display:inline-flex;align-items:center;justify-content:center;padding:8px 12px;border-radius:10px;border:1px solid #334155;background:#121821;color:#e5e7eb;font-size:11px;font-weight:700;cursor:pointer;}
.theme-choice.active{border-color:#4338ca;background:#1e1b4b;color:#e9e7ff;}
body.production-shell-page.theme-light .theme-choice{background:#ffffff !important;border-color:#dbe3ef !important;color:#344054 !important;}
body.production-shell-page.theme-light .theme-choice.active{background:#eef2ff !important;border-color:#4338ca !important;color:#312e81 !important;}
"""
if 'lisa production theme + user settings 20260417' not in text:
    text += append
p.write_text(text)

version='20260417a'
for rel, section, title in [
    ('app/templates/production_dashboard.html','Production Home','Dashboard'),
    ('app/static/fabric-rolls.html','Fabric','Fabric List'),
    ('app/static/fabric-roll-detail.html','Fabric','Fabric Detail'),
    ('app/static/purchase-orders.html','Purchase Orders','PO List'),
    ('app/static/purchase-order-detail.html','Purchase Orders','PO Detail'),
]:
    p = base/rel
    t = p.read_text()
    t = t.replace('styles.css?v=erp-shell-20260414b', f'styles.css?v=erp-shell-{version}')
    t = t.replace('styles.css?v=fabric-number-detail-1', f'styles.css?v=erp-shell-{version}')
    t = t.replace('<body class="fixed-nav body-small gray-bg theme-dark">', f'<body class="fixed-nav body-small gray-bg theme-dark production-shell-page" data-shell-section="{section}" data-shell-title="{title}">')
    t = t.replace('<body class="fixed-nav body-small theme-dark">', f'<body class="fixed-nav body-small theme-dark production-shell-page" data-shell-section="{section}" data-shell-title="{title}">')
    t = t.replace('<body class="fixed-nav body-small">', f'<body class="fixed-nav body-small theme-dark production-shell-page" data-shell-section="{section}" data-shell-title="{title}">')
    t = t.replace('/static/production-shell.js?v=20260414a', f'/static/production-shell.js?v={version}')
    if rel.endswith('purchase-orders.html') and f'/static/production-shell.js?v={version}' not in t:
        t = t.replace('</body>', f'<script src="/static/production-shell.js?v={version}"></script>\n</body>')
    if rel.endswith('purchase-order-detail.html') and f'/static/production-shell.js?v={version}' not in t:
        t = t.replace('</body>', f'<script src="/static/production-shell.js?v={version}"></script>\n</body>')
    p.write_text(t)

p = base/'app/static/settings.html'
t = p.read_text()
t = t.replace('<title>AJ App — Settings</title>', '<title>DNA Production ERP — User Settings</title>')
t = t.replace('styles.css?v=erp-shell-20260415a', f'styles.css?v=erp-shell-{version}')
t = t.replace('<body class="fixed-nav body-small gray-bg theme-dark production-shell-page" data-shell-section="Settings" data-shell-title="Settings">', '<body class="fixed-nav body-small gray-bg theme-dark production-shell-page" data-shell-section="Settings" data-shell-title="User Settings">')
t = t.replace('<h2>Settings</h2>', '<h2>User Settings</h2>', 1)
t = t.replace('<li><a href="/">AJ App</a></li>', '<li><a href="/">Production</a></li>')
t = t.replace('<h2>Settings</h2>', '<h2>User Settings</h2>', 1)
t = t.replace('Settings hub for shared AJ App operator surfaces. This keeps the live settings lanes visible without falling back to older standalone admin chrome.', 'User Settings is the production ERP home for personal preferences, including light and dark mode.')
t = t.replace('<div class="settings-grid">', '<div class="settings-grid">\n          <section class="setting-card" id="user-settings">\n            <h3>User Settings <span class="meta-chip meta-ready">Live</span></h3>\n            <div class="meta-row">\n              <span class="meta-chip meta-owned">User Preference</span>\n              <span class="meta-chip meta-ready">Theme Toggle</span>\n            </div>\n            <p>Choose the production ERP theme here. This preference is stored in your browser and applied across the production shell pages.</p>\n            <div class="theme-choice-row" id="themeChoiceRow">\n              <button class="theme-choice" data-theme="dark" type="button">Dark</button>\n              <button class="theme-choice" data-theme="light" type="button">Light</button>\n            </div>\n          </section>', 1)
t = t.replace('<script src="shell.js?v=20260417b"></script>', f'<script src="/static/production-shell.js?v={version}"></script>')
old = "initSettingsPage();\n</script>\n<script src=\"/static/production-shell.js?v=20260417a\"></script>"
new = "function applyUserTheme(theme) {\n  var resolved = theme === 'light' ? 'light' : 'dark';\n  try { localStorage.setItem('ajapp_theme', resolved); } catch (err) {}\n  document.body.classList.toggle('theme-light', resolved === 'light');\n  document.body.classList.toggle('theme-dark', resolved !== 'light');\n  document.documentElement.setAttribute('data-theme', resolved);\n  document.querySelectorAll('#themeChoiceRow .theme-choice').forEach(function(btn){\n    btn.classList.toggle('active', btn.dataset.theme === resolved);\n  });\n}\nfunction initUserSettingsThemeControls() {\n  var row = document.getElementById('themeChoiceRow');\n  if (!row) return;\n  var initial = 'dark';\n  try { initial = localStorage.getItem('ajapp_theme') === 'light' ? 'light' : 'dark'; } catch (err) {}\n  applyUserTheme(initial);\n  row.querySelectorAll('.theme-choice').forEach(function(btn){\n    btn.addEventListener('click', function(){ applyUserTheme(btn.dataset.theme); });\n  });\n}\ninitSettingsPage();\ninitUserSettingsThemeControls();\n</script>\n<script src=\"/static/production-shell.js?v=20260417a\"></script>"
t = t.replace(old, new)
p.write_text(t)
print('patched production theme')
