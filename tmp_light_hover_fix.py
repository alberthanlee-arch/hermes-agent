from pathlib import Path
import shutil, time
base = Path('/srv/dna-erp')
files = [
    base/'app/static/styles.css',
    base/'app/static/fabric-rolls.html',
    base/'app/static/fabric-roll-detail.html',
    base/'app/static/purchase-orders.html',
    base/'app/static/purchase-order-detail.html',
]
stamp = time.strftime('%Y%m%d-%H%M%S')
for f in files:
    shutil.copy2(f, f.with_name(f.name + f'.bak-lisa-hover-lightfix-{stamp}'))

# shared shell hover neutralization for AJ App + production
p = base/'app/static/styles.css'
text = p.read_text()
append = """

/* lisa shell hover neutralization 20260417 */
#side-menu > li > a,
#side-menu .nav-second-level li a,
.shell-quicklinks a,
.shell-topbar-right a,
.shell-utility-icons a{
  transition:none !important;
}
body.theme-light #side-menu > li:not(.active):not(.menu-open) > a:hover,
body.theme-dark #side-menu > li:not(.active):not(.menu-open) > a:hover,
body.theme-light #side-menu .nav-second-level li:not(.active) > a:hover,
body.theme-dark #side-menu .nav-second-level li:not(.active) > a:hover{
  background:transparent !important;
  background-image:none !important;
  box-shadow:none !important;
  border-color:transparent !important;
}
body.theme-light #side-menu > li:not(.active):not(.menu-open) > a:hover,
body.theme-light #side-menu > li:not(.active):not(.menu-open) > a:hover .nav-label,
body.theme-light #side-menu > li:not(.active):not(.menu-open) > a:hover i{
  color:#243447 !important;
}
body.theme-dark #side-menu > li:not(.active):not(.menu-open) > a:hover,
body.theme-dark #side-menu > li:not(.active):not(.menu-open) > a:hover .nav-label,
body.theme-dark #side-menu > li:not(.active):not(.menu-open) > a:hover i{
  color:#cbd5e1 !important;
}
body.theme-light #side-menu .nav-second-level li:not(.active) > a:hover{
  color:#344054 !important;
}
body.theme-dark #side-menu .nav-second-level li:not(.active) > a:hover{
  color:#c8d3df !important;
}
body.theme-light .shell-quicklinks a:hover{color:#667085 !important;border-bottom-color:transparent !important;}
body.theme-dark .shell-quicklinks a:hover{color:#94a3b8 !important;border-bottom-color:transparent !important;}
body.theme-light .shell-topbar-right a:hover,
body.theme-light .shell-utility-icons a:hover{color:#475467 !important;background:transparent !important;border-color:transparent !important;box-shadow:none !important;}
body.theme-dark .shell-topbar-right a:hover,
body.theme-dark .shell-utility-icons a:hover{color:#cbd5e1 !important;background:transparent !important;border-color:transparent !important;box-shadow:none !important;}
"""
if 'lisa shell hover neutralization 20260417' not in text:
    text += append
p.write_text(text)

# production fabric list light overrides
p = base/'app/static/fabric-rolls.html'
text = p.read_text()
if 'body.theme-light .totals .ibox' not in text:
    text = text.replace('</style>', '\n    body.theme-light,#page-wrapper.body.theme-light,.theme-light .gray-bg{background:#f5f7fb !important;color:#111827 !important;}\n    body.theme-light .totals .ibox,body.theme-light .totals .ibox-content,body.theme-light .ibox,body.theme-light .ibox-title,body.theme-light .ibox-content,body.theme-light .notice,body.theme-light .empty-state{background:#ffffff !important;border-color:#dbe3ef !important;box-shadow:0 1px 2px rgba(15,23,42,.05) !important;color:#111827 !important;}\n    body.theme-light .metric-value,body.theme-light .ibox-title h5{color:#111827 !important;}\n    body.theme-light .metric-label,body.theme-light .resultmeta,body.theme-light .notice,body.theme-light .empty-state{color:#475467 !important;}\n    body.theme-light .form-control,body.theme-light input,body.theme-light select{background:#ffffff !important;border-color:#dbe3ef !important;color:#111827 !important;}\n    body.theme-light .form-control::placeholder,body.theme-light input::placeholder{color:#667085 !important;}\n</style>')
p.write_text(text)

# production fabric detail light overrides
p = base/'app/static/fabric-roll-detail.html'
text = p.read_text()
if 'body.theme-light .actionbar .btn.btn-white' not in text:
    text = text.replace('</style>', '\n    body.theme-light,#page-wrapper.body.theme-light,.theme-light .gray-bg{background:#f5f7fb !important;color:#111827 !important;}\n    body.theme-light .totals .ibox,body.theme-light .totals .ibox-content,body.theme-light .panel.panel-default,body.theme-light .panel-body{background:#ffffff !important;border-color:#dbe3ef !important;box-shadow:0 1px 2px rgba(15,23,42,.05) !important;}\n    body.theme-light .panel-heading{background:#f8fafc !important;color:#667085 !important;border-bottom-color:#dbe3ef !important;}\n    body.theme-light .metric-value,body.theme-light .mini-kv strong{color:#111827 !important;}\n    body.theme-light .metric-label,body.theme-light .panelnote{color:#475467 !important;}\n    body.theme-light .table td,body.theme-light .table th{background:#ffffff !important;color:#111827 !important;border-color:#e5e7eb !important;}\n    body.theme-light .actionbar .btn.btn-white{background:#ffffff !important;border-color:#dbe3ef !important;color:#344054 !important;}\n    body.theme-light .actionbar .btn.btn-white:hover{background:#f8fafc !important;border-color:#cbd5e1 !important;color:#111827 !important;}\n</style>')
p.write_text(text)

# production purchase orders list light overrides
p = base/'app/static/purchase-orders.html'
text = p.read_text()
if 'body.theme-light .po-stats .stat-box' not in text:
    text = text.replace('</style>', '\n    body.theme-light,#page-wrapper.body.theme-light,.theme-light .gray-bg{background:#f5f7fb !important;color:#111827 !important;}\n    body.theme-light .po-stats .stat-box,body.theme-light .ibox,body.theme-light .ibox-title,body.theme-light .ibox-content,body.theme-light .po-table{background:#ffffff !important;border-color:#dbe3ef !important;box-shadow:0 1px 2px rgba(15,23,42,.05) !important;}\n    body.theme-light .po-stats .stat-label,body.theme-light .resultmeta{color:#667085 !important;}\n    body.theme-light .po-stats .stat-value,body.theme-light .ibox-title h5,body.theme-light .po-table td{color:#111827 !important;}\n    body.theme-light .po-table th{background:#f8fafc !important;color:#667085 !important;border-bottom-color:#dbe3ef !important;}\n    body.theme-light .po-table tr:hover td{background:#f8fafc !important;}\n    body.theme-light .btn.btn-white{background:#ffffff !important;border-color:#dbe3ef !important;color:#344054 !important;}\n    body.theme-light .btn.btn-white:hover{background:#f8fafc !important;border-color:#cbd5e1 !important;color:#111827 !important;}\n    body.theme-light .searchrow input,body.theme-light .searchrow select{background:#ffffff !important;border-color:#dbe3ef !important;color:#111827 !important;}\n    body.theme-light .searchrow input::placeholder{color:#667085 !important;}\n</style>')
p.write_text(text)

# production purchase order detail light overrides
p = base/'app/static/purchase-order-detail.html'
text = p.read_text()
if 'body.theme-light .po-card' not in text:
    text = text.replace('</style>', '\n    body.theme-light,#page-wrapper.body.theme-light,.theme-light .gray-bg{background:#f5f7fb !important;color:#111827 !important;}\n    body.theme-light .po-card,body.theme-light .po-totals .total-box,body.theme-light .item-table,body.theme-light .recv-card,body.theme-light .notes-box{background:#ffffff !important;border-color:#dbe3ef !important;box-shadow:0 1px 2px rgba(15,23,42,.05) !important;}\n    body.theme-light .po-card h4,body.theme-light .total-value,body.theme-light .item-table td,body.theme-light .recv-item-table td{color:#111827 !important;}\n    body.theme-light .po-field .lbl,body.theme-light .po-field .val,body.theme-light .total-label,body.theme-light .notes-box{color:#475467 !important;}\n    body.theme-light .item-table th,body.theme-light .recv-item-table th{background:#f8fafc !important;color:#667085 !important;border-bottom-color:#dbe3ef !important;}\n    body.theme-light .item-table tr:hover td{background:#f8fafc !important;}\n    body.theme-light .btn.btn-white{background:#ffffff !important;border-color:#dbe3ef !important;color:#344054 !important;}\n    body.theme-light .btn.btn-white:hover{background:#f8fafc !important;border-color:#cbd5e1 !important;color:#111827 !important;}\n</style>')
p.write_text(text)

print('patched hover/light production pages')
