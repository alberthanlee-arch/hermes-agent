from pathlib import Path
from datetime import datetime
p = Path('/srv/dna-erp/app/gsa/web_session.py')
text = p.read_text()
stamp = datetime.now().strftime('%Y%m%d%H%M%S')
p.with_name(f'{p.name}.bak-ajl351-routefix-{stamp}').write_text(text)
old1 = '        f"/Accounting/PaymentReport"\n'
new1 = '        f"/report/PaymentReport"\n'
old2 = '        f"/CreditMemo/List"\n'
new2 = '        f"/report/CreditMemoReport"\n'
if old1 not in text:
    raise SystemExit('old payment route not found')
if old2 not in text:
    raise SystemExit('old credit route not found')
text = text.replace(old1, new1, 1)
text = text.replace(old2, new2, 1)
p.write_text(text)
print('patched', p)
