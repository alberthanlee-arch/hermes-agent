"""GSA admin web session client for scraping data not available via Mobile API.

Authenticates via the GSA admin login form and scrapes HTML pages for
invoice data, report tables, and other admin-only data.

Auth: form-based login with GSA_WEB_USERNAME / GSA_WEB_PASSWORD env vars.
Base URL: http://gsa.dnacouturela.com
"""
import logging
import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from flask import current_app

logger = logging.getLogger(__name__)

_WEB_SESSION = None


def _parse_money(text):
    """Extract a numeric dollar amount from text like '$1,234.50' or '1234.50'."""
    if not text:
        return Decimal("0")
    m = re.search(r'-?[\d,]+(?:\.\d+)?', str(text).replace(",", "").strip())
    if not m:
        return Decimal("0")
    try:
        return Decimal(m.group(0))
    except InvalidOperation:
        return Decimal("0")


def _parse_date(text):
    """Parse a date string from GSA (M/D/YYYY or YYYY-MM-DD)."""
    text = str(text or "").strip()
    if not text:
        return None
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _base_url():
    return current_app.config.get("GSA_WEB_BASE_URL", "http://gsa.dnacouturela.com").rstrip("/")


def _extract_form_fields(form):
    """Extract all input field name/value pairs from an HTML form."""
    data = {}
    if not form:
        return data
    for inp in form.select("input[name]"):
        input_type = (inp.get("type") or "text").lower()
        if input_type in ("checkbox", "radio") and not inp.has_attr("checked"):
            continue
        if input_type in ("submit", "button"):
            continue
        data[inp.get("name")] = inp.get("value", "")
    return data


def _get_web_session():
    """Get or create an authenticated GSA admin web session."""
    global _WEB_SESSION
    if _WEB_SESSION is not None:
        return _WEB_SESSION

    username = current_app.config.get("GSA_WEB_USERNAME", "")
    password = current_app.config.get("GSA_WEB_PASSWORD", "")
    if not username or not password:
        raise RuntimeError(
            "GSA web auth required: set GSA_WEB_USERNAME/GSA_WEB_PASSWORD in .env"
        )

    base = _base_url()
    session = requests.Session()
    login_page = session.get(urljoin(base, "/Account/Login"), timeout=20)
    login_page.raise_for_status()

    soup = BeautifulSoup(login_page.text, "html.parser")
    form = soup.find("form")
    if not form:
        raise RuntimeError("GSA login form not found")

    data = _extract_form_fields(form)
    data["UserName"] = username
    data["Password"] = password
    action = form.get("action") or "/Account/Login"

    resp = session.post(urljoin(base, action), data=data, timeout=20, allow_redirects=True)
    resp.raise_for_status()
    if "/Account/Login" in resp.url:
        raise RuntimeError("GSA web login failed — check credentials")

    _WEB_SESSION = session
    logger.info("GSA web session authenticated")
    return session


def reset_web_session():
    """Force re-login on next call."""
    global _WEB_SESSION
    _WEB_SESSION = None


def _web_get(path, timeout=30):
    """Authenticated GET request to GSA admin."""
    session = _get_web_session()
    url = urljoin(_base_url(), path)
    resp = session.get(url, timeout=timeout)
    resp.raise_for_status()
    # Check for login redirect
    if "/Account/Login" in resp.url:
        reset_web_session()
        session = _get_web_session()
        resp = session.get(url, timeout=timeout)
        resp.raise_for_status()
    return resp


# ---------------------------------------------------------------------------
# Invoice list scraping
# ---------------------------------------------------------------------------

def _extract_invoice_total_pages(html):
    """Read the Invoice/List jQuery pagination widget config from HTML."""
    if not html:
        return None
    m = re.search(r"\.pagination\(\{[^}]*pages:\s*(\d+)", html, re.I | re.S)
    return int(m.group(1)) if m else None


def _parse_invoice_list_rows(html):
    """Parse one Invoice/List HTML page into invoice summary rows."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return [], _extract_invoice_total_pages(html)

    rows = table.find_all("tr")
    invoices = []
    for row in rows:  # no header row in Invoice/List
        cells = row.find_all("td")
        if len(cells) < 8:
            continue

        # Invoice number from detail link
        link = cells[1].find("a", href=lambda h: h and "/Invoice/Detail/" in h)
        if not link:
            continue
        inv_num = link.get("href", "").split("/Invoice/Detail/")[-1]
        if not inv_num:
            continue

        # Customer name (text after the bold invoice number)
        bold = cells[1].find("b")
        cust_name = ""
        if link and bold:
            full_text = link.get_text(strip=True)
            inv_text = bold.get_text(strip=True)
            cust_name = full_text.replace(inv_text, "", 1).strip()

        # Customer ID from summary link
        gsa_customer_id = None
        if len(cells) > 8:
            summary_link = cells[8].find("a", onclick=True)
            if summary_link:
                m = re.search(
                    r"ShowSummary\('customer',\s*'(\d+)'\)",
                    summary_link.get("onclick", ""),
                )
                if m:
                    gsa_customer_id = int(m.group(1))

        # SO reference
        so_ref_el = cells[2].find("b")
        so_ref = so_ref_el.get_text(strip=True) if so_ref_el else ""

        # Dates — extract from separated elements
        inv_date = None
        due_date = None
        date_cell = cells[3]
        date_texts = [t.strip() for t in date_cell.stripped_strings]
        date_matches = []
        for dt in date_texts:
            parsed = _parse_date(dt)
            if parsed:
                date_matches.append(parsed)
        if date_matches:
            inv_date = date_matches[0]
        if len(date_matches) > 1:
            due_date = date_matches[1]

        # Grand total — first dollar amount in column 6
        amounts_text = cells[5].get_text(strip=True)
        dollar_amounts = re.findall(r'\$([\d,]+(?:\.\d+)?)', amounts_text)
        grand_total = Decimal(dollar_amounts[0].replace(",", "")) if dollar_amounts else Decimal("0")

        # Paid / balance from column 8
        balance = Decimal("0")
        paid_amount = Decimal("0")
        balance_span = cells[7].find("span", class_="remainbalance")
        if balance_span:
            balance = _parse_money(balance_span.get_text(strip=True))
        pie_span = cells[7].find("span", class_="pie")
        if pie_span:
            pie_text = pie_span.get_text(strip=True)
            pie_parts = pie_text.split("/")
            if len(pie_parts) == 2:
                paid_amount = _parse_money(pie_parts[0])

        invoices.append({
            "invoice_number": inv_num,
            "customer_name": cust_name,
            "gsa_customer_id": gsa_customer_id,
            "so_reference": so_ref,
            "invoice_date": inv_date,
            "due_date": due_date,
            "grand_total": grand_total,
            "paid_amount": paid_amount,
            "balance": balance,
        })

    return invoices, _extract_invoice_total_pages(html)


def get_invoice_list(page_size=500, timeout=120, start_page=1, max_pages=None):
    """Scrape Invoice/List across paginated pages.

    `page_size` is the target number of invoice rows to return. The upstream
    GSA UI is paginated server-side, so this walks `page=N` until the requested
    row budget is satisfied or the discovered page ceiling is reached.
    """
    target_rows = int(page_size) if page_size else 0
    if target_rows <= 0:
        return []

    invoices = []
    seen = set()
    page = max(int(start_page or 1), 1)
    pages_scanned = 0
    total_pages = None

    while True:
        if max_pages is not None and pages_scanned >= int(max_pages):
            break

        resp = _web_get(f"/Invoice/List?page={page}&pagesize=25", timeout=timeout)
        page_rows, discovered_total_pages = _parse_invoice_list_rows(resp.text)
        pages_scanned += 1
        if total_pages is None and discovered_total_pages:
            total_pages = discovered_total_pages

        if not page_rows:
            break

        page_new = 0
        for row in page_rows:
            inv_num = row.get("invoice_number")
            if not inv_num or inv_num in seen:
                continue
            seen.add(inv_num)
            invoices.append(row)
            page_new += 1
            if len(invoices) >= target_rows:
                break

        if page % 50 == 0 or len(invoices) >= target_rows:
            logger.info(
                "Invoice pages scanned: %s/%s, invoices discovered: %s",
                page,
                total_pages or "?",
                len(invoices),
            )

        if len(invoices) >= target_rows:
            break
        if page_new == 0:
            break
        if total_pages is not None and page >= total_pages:
            break

        page += 1

    return invoices


# ---------------------------------------------------------------------------
# Invoice detail scraping
# ---------------------------------------------------------------------------

def get_invoice_detail(invoice_number):
    """Scrape /Invoice/Detail/{number} for full invoice header fields.

    Returns dict with all form fields from the invoice detail/edit page.
    """
    resp = _web_get(f"/Invoice/Detail/{invoice_number}")
    soup = BeautifulSoup(resp.text, "html.parser")
    # Find the invoice data form (action=/Common/Save), not the search form
    form = soup.find("form", action="/Common/Save")
    if not form:
        form = soup.find("form", {"id": "dataform"})
    if not form:
        # Fallback: find form containing SavingController input
        for f in soup.find_all("form"):
            if f.find("input", {"name": "SavingController"}):
                form = f
                break
    if not form:
        return None

    fields = {}
    for inp in form.find_all("input"):
        name = inp.get("name", "")
        val = inp.get("value", "")
        itype = (inp.get("type") or "text").lower()
        if name and itype not in ("submit", "button", "hidden"):
            fields[name] = val
        elif name == "CustomerVendorId":
            fields[name] = val
        elif name == "SalesInvoiceNumber":
            fields[name] = val

    for sel in form.find_all("select"):
        name = sel.get("name", "")
        if not name:
            continue
        selected = sel.find("option", selected=True)
        if selected:
            fields[name] = selected.get("value", "")
            fields[f"{name}_text"] = selected.get_text(strip=True)

    for ta in form.find_all("textarea"):
        name = ta.get("name", "")
        if name:
            fields[name] = ta.get_text(strip=True)

    return fields


def get_invoice_line_items(invoice_number):
    """Scrape /Invoice/OrderDetail/{number} for invoice line items.

    Returns list of dicts: item_code, color, description, breakdown, quantity,
    unit_price, line_amount, so_reference
    """
    resp = _web_get(f"/Invoice/OrderDetail/{invoice_number}")
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    items = []
    for i, row in enumerate(rows[1:]):  # skip header
        cells = row.find_all(["th", "td"])  # item_code is in <th>, rest in <td>
        if len(cells) < 8:
            continue

        item_code = cells[1].get_text(strip=True) if len(cells) > 1 else ""
        description = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        color = cells[3].get_text(strip=True) if len(cells) > 3 else ""
        breakdown = cells[4].get_text(strip=True) if len(cells) > 4 else ""
        qty_text = cells[5].get_text(strip=True) if len(cells) > 5 else "0"
        price_text = cells[6].get_text(strip=True) if len(cells) > 6 else ""
        amount_text = cells[7].get_text(strip=True) if len(cells) > 7 else ""
        so_ref = cells[8].get_text(strip=True) if len(cells) > 8 else ""

        quantity = 0
        try:
            quantity = int(re.sub(r'[^\d]', '', qty_text))
        except (ValueError, TypeError):
            pass

        unit_price = _parse_money(price_text)
        line_amount = _parse_money(amount_text)

        if item_code:
            items.append({
                "item_code": item_code,
                "color": color,
                "description": description,
                "breakdown": breakdown,
                "quantity": quantity,
                "unit_price": unit_price,
                "line_amount": line_amount,
                "so_reference": so_ref,
                "sort_order": i,
            })

    return items


# ---------------------------------------------------------------------------
# Purchase order list scraping
# ---------------------------------------------------------------------------

def get_po_list(page_size=500):
    """Scrape /PurchaseOrder/List for all purchase orders.

    Returns list of dicts with:
      po_number, vendor_name, gsa_vendor_id, gsa_po_id,
      order_date, expected_date, status, total_amount
    """
    resp = _web_get(f"/PurchaseOrder/List?pagesize={page_size}")
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    purchase_orders = []
    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 5:
            continue

        # PO number from detail link
        link = cells[1].find("a", href=lambda h: h and "/PurchaseOrder/Detail/" in h)
        if not link:
            # Try alternate link patterns
            link = cells[0].find("a", href=lambda h: h and "/PurchaseOrder/Detail/" in h)
        if not link:
            continue

        href = link.get("href", "")
        gsa_po_id = href.split("/PurchaseOrder/Detail/")[-1].split("?")[0]
        if not gsa_po_id:
            continue

        # PO number text
        bold = link.find("b") or link
        po_number = bold.get_text(strip=True)
        if not po_number:
            po_number = gsa_po_id

        # Vendor name (may be in link text after PO number, or separate column)
        vendor_name = ""
        full_text = link.get_text(strip=True)
        if po_number and full_text != po_number:
            vendor_name = full_text.replace(po_number, "", 1).strip()

        # Try to get vendor from a separate column if not in link
        if not vendor_name and len(cells) > 2:
            vendor_name = cells[2].get_text(strip=True)

        # GSA vendor ID from summary link
        gsa_vendor_id = None
        for cell in cells:
            summary_link = cell.find("a", onclick=True)
            if summary_link:
                m = re.search(
                    r"ShowSummary\('(?:vendor|customer)',\s*'(\d+)'\)",
                    summary_link.get("onclick", ""),
                )
                if m:
                    gsa_vendor_id = int(m.group(1))
                    break

        # Dates
        dates_found = []
        for cell in cells[3:6]:
            for text in cell.stripped_strings:
                parsed = _parse_date(text)
                if parsed:
                    dates_found.append(parsed)

        order_date = dates_found[0] if dates_found else None
        expected_date = dates_found[1] if len(dates_found) > 1 else None

        # Status
        status = ""
        for cell in cells:
            status_span = cell.find("span", class_=lambda c: c and "status" in str(c).lower())
            if status_span:
                status = status_span.get_text(strip=True)
                break
        if not status and len(cells) > 4:
            # Try to find status text in a known column
            status_text = cells[4].get_text(strip=True)
            if status_text.lower() in ("open", "partial", "received", "closed", "cancelled"):
                status = status_text

        # Total amount
        total_amount = Decimal("0")
        for cell in cells:
            text = cell.get_text(strip=True)
            if "$" in text:
                total_amount = _parse_money(text)
                break

        purchase_orders.append({
            "gsa_po_id": int(gsa_po_id) if gsa_po_id.isdigit() else gsa_po_id,
            "po_number": po_number,
            "vendor_name": vendor_name,
            "gsa_vendor_id": gsa_vendor_id,
            "order_date": order_date,
            "expected_date": expected_date,
            "status": status,
            "total_amount": total_amount,
        })

    return purchase_orders


# ---------------------------------------------------------------------------
# Purchase order detail scraping
# ---------------------------------------------------------------------------

def get_po_detail(po_id):
    """Scrape /PurchaseOrder/Detail/{id} for full PO header fields.

    Returns dict with all form fields from the PO detail/edit page,
    or None if the page cannot be parsed.
    """
    resp = _web_get(f"/PurchaseOrder/Detail/{po_id}")
    soup = BeautifulSoup(resp.text, "html.parser")

    # Find the PO data form
    form = soup.find("form", action="/Common/Save")
    if not form:
        form = soup.find("form", {"id": "dataform"})
    if not form:
        for f in soup.find_all("form"):
            if f.find("input", {"name": "SavingController"}):
                form = f
                break
    if not form:
        # Last resort: largest form on the page
        forms = soup.find_all("form")
        if forms:
            form = max(forms, key=lambda f: len(f.find_all("input")))
    if not form:
        return None

    fields = {}

    # Extract all input fields
    for inp in form.find_all("input"):
        name = inp.get("name", "")
        val = inp.get("value", "")
        itype = (inp.get("type") or "text").lower()
        if not name:
            continue
        if itype in ("submit", "button"):
            continue
        # Include hidden fields for IDs
        fields[name] = val

    # Extract select fields
    for sel in form.find_all("select"):
        name = sel.get("name", "")
        if not name:
            continue
        selected = sel.find("option", selected=True)
        if selected:
            fields[name] = selected.get("value", "")
            fields[f"{name}_text"] = selected.get_text(strip=True)

    # Extract textarea fields
    for ta in form.find_all("textarea"):
        name = ta.get("name", "")
        if name:
            fields[name] = ta.get_text(strip=True)

    return fields


# ---------------------------------------------------------------------------
# Purchase order line items scraping
# ---------------------------------------------------------------------------

def get_po_line_items(po_id):
    """Scrape /PurchaseOrder/OrderDetail/{id} for PO line items.

    Returns list of dicts: item_code, color, description, size_breakdown,
    qty_ordered, qty_received, unit_cost, line_total, sort_order
    """
    resp = _web_get(f"/PurchaseOrder/OrderDetail/{po_id}")
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    items = []
    for i, row in enumerate(rows[1:]):  # skip header row
        cells = row.find_all(["th", "td"])
        if len(cells) < 5:
            continue

        # Defensive: extract fields by position, matching invoice pattern
        item_code = cells[1].get_text(strip=True) if len(cells) > 1 else ""
        description = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        color = cells[3].get_text(strip=True) if len(cells) > 3 else ""
        size_breakdown = cells[4].get_text(strip=True) if len(cells) > 4 else ""

        qty_ordered = 0
        qty_received = 0
        if len(cells) > 5:
            try:
                qty_ordered = int(re.sub(r'[^\d]', '', cells[5].get_text(strip=True) or "0"))
            except (ValueError, TypeError):
                pass
        if len(cells) > 6:
            try:
                qty_received = int(re.sub(r'[^\d]', '', cells[6].get_text(strip=True) or "0"))
            except (ValueError, TypeError):
                pass

        unit_cost = _parse_money(cells[7].get_text(strip=True)) if len(cells) > 7 else Decimal("0")
        line_total = _parse_money(cells[8].get_text(strip=True)) if len(cells) > 8 else Decimal("0")

        if item_code:
            items.append({
                "item_code": item_code,
                "color": color,
                "description": description,
                "size_breakdown": size_breakdown,
                "qty_ordered": qty_ordered,
                "qty_received": qty_received,
                "unit_cost": unit_cost,
                "line_total": line_total,
                "sort_order": i,
            })

    return items


# ---------------------------------------------------------------------------
# Payment report scraping
# ---------------------------------------------------------------------------

def get_payment_report(date_start, date_end, page_size=500):
    """Scrape GSA accounting/payment report for payment records.

    Args:
        date_start: Start date (M/D/YYYY format string or date object)
        date_end: End date (M/D/YYYY format string or date object)
        page_size: Max results per page

    Returns list of dicts with:
      payment_id, payment_date, payment_type, customer_name,
      invoice_number, invoice_date, invoice_amount, payment_amount,
      credit, actual_paid, difference
    """
    if isinstance(date_start, date):
        date_start = date_start.strftime("%-m/%-d/%Y")
    if isinstance(date_end, date):
        date_end = date_end.strftime("%-m/%-d/%Y")

    resp = _web_get(
        f"/Accounting/PaymentReport"
        f"?datestart={date_start}&dateend={date_end}&pagesize={page_size}"
    )
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    payments = []
    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 8:
            continue

        # Payment ID from detail link
        link = cells[0].find("a", href=lambda h: h and "/accounting/detail/" in str(h).lower())
        if not link:
            link = cells[0].find("a", href=lambda h: h and "/Accounting/" in str(h))
        if not link:
            continue

        href = link.get("href", "")
        payment_id = None
        parts = href.rstrip("/").split("/")
        for idx, p in enumerate(parts):
            if p.lower() in ("detail", "accounting") and idx + 1 < len(parts):
                try:
                    payment_id = int(parts[idx + 1])
                except (ValueError, IndexError):
                    pass
        if not payment_id:
            try:
                payment_id = int(parts[-1])
            except (ValueError, IndexError):
                continue

        payment_date = _parse_date(cells[1].get_text(strip=True)) if len(cells) > 1 else None
        payment_type = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        customer_name = cells[3].get_text(strip=True) if len(cells) > 3 else ""

        invoice_number = cells[4].get_text(strip=True) if len(cells) > 4 else ""
        invoice_date = _parse_date(cells[5].get_text(strip=True)) if len(cells) > 5 else None

        invoice_amount = _parse_money(cells[6].get_text(strip=True)) if len(cells) > 6 else Decimal("0")
        payment_amount = _parse_money(cells[7].get_text(strip=True)) if len(cells) > 7 else Decimal("0")
        credit = _parse_money(cells[8].get_text(strip=True)) if len(cells) > 8 else Decimal("0")
        actual_paid = _parse_money(cells[9].get_text(strip=True)) if len(cells) > 9 else Decimal("0")
        difference = _parse_money(cells[10].get_text(strip=True)) if len(cells) > 10 else Decimal("0")

        payments.append({
            "payment_id": payment_id,
            "payment_date": payment_date,
            "payment_type": payment_type,
            "customer_name": customer_name,
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "invoice_amount": invoice_amount,
            "payment_amount": payment_amount,
            "credit": credit,
            "actual_paid": actual_paid,
            "difference": difference,
        })

    return payments


# ---------------------------------------------------------------------------
# Credit memo report scraping
# ---------------------------------------------------------------------------

def get_credit_memo_list(date_start, date_end, page_size=500):
    """Scrape GSA credit memo report.

    Args:
        date_start: Start date (M/D/YYYY format string or date object)
        date_end: End date (M/D/YYYY format string or date object)
        page_size: Max results per page

    Returns list of dicts with:
      credit_memo_number, issue_date, credit_type, vendor_name,
      customer_name, status, amount, quantity
    """
    if isinstance(date_start, date):
        date_start = date_start.strftime("%-m/%-d/%Y")
    if isinstance(date_end, date):
        date_end = date_end.strftime("%-m/%-d/%Y")

    resp = _web_get(
        f"/CreditMemo/List"
        f"?datestart={date_start}&dateend={date_end}&pagesize={page_size}"
    )
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    memos = []
    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 5:
            continue

        link = cells[0].find("a", href=lambda h: h and "CreditMemo" in str(h))
        if not link:
            link = cells[1].find("a") if len(cells) > 1 else None
        if not link:
            continue

        memo_number = link.get_text(strip=True)
        if not memo_number:
            continue

        issue_date = _parse_date(cells[1].get_text(strip=True)) if len(cells) > 1 else None
        credit_type = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        vendor_name = cells[3].get_text(strip=True) if len(cells) > 3 else ""
        customer_name = cells[4].get_text(strip=True) if len(cells) > 4 else ""
        status = cells[5].get_text(strip=True) if len(cells) > 5 else ""
        amount = _parse_money(cells[6].get_text(strip=True)) if len(cells) > 6 else Decimal("0")

        qty = 0
        if len(cells) > 7:
            try:
                qty = int(re.sub(r'[^\d]', '', cells[7].get_text(strip=True) or "0"))
            except (ValueError, TypeError):
                pass

        memos.append({
            "credit_memo_number": memo_number,
            "issue_date": issue_date,
            "credit_type": credit_type,
            "vendor_name": vendor_name,
            "customer_name": customer_name,
            "status": status,
            "amount": amount,
            "quantity": qty,
        })

    return memos


# ---------------------------------------------------------------------------
# Shipment report scraping
# ---------------------------------------------------------------------------

def get_shipment_list(date_start, date_end, page_size=500):
    """Scrape GSA shipment report.

    Args:
        date_start: Start date (M/D/YYYY format string or date object)
        date_end: End date (M/D/YYYY format string or date object)
        page_size: Max results per page

    Returns list of dicts with:
      ship_date, print_date, tracking_number, ship_account,
      invoice_number, customer_name, ship_amount, ship_qty,
      ship_fee, shipping_address
    """
    if isinstance(date_start, date):
        date_start = date_start.strftime("%-m/%-d/%Y")
    if isinstance(date_end, date):
        date_end = date_end.strftime("%-m/%-d/%Y")

    resp = _web_get(
        f"/Shipment/List"
        f"?datestart={date_start}&dateend={date_end}&pagesize={page_size}"
    )
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    shipments = []
    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 6:
            continue

        ship_date = _parse_date(cells[0].get_text(strip=True))
        if not ship_date:
            continue

        print_date = _parse_date(cells[1].get_text(strip=True)) if len(cells) > 1 else None
        tracking_number = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        ship_account = cells[3].get_text(strip=True) if len(cells) > 3 else ""
        invoice_number = cells[4].get_text(strip=True) if len(cells) > 4 else ""
        customer_name = cells[5].get_text(strip=True) if len(cells) > 5 else ""
        ship_amount = _parse_money(cells[6].get_text(strip=True)) if len(cells) > 6 else Decimal("0")

        ship_qty = 0
        if len(cells) > 7:
            try:
                ship_qty = int(re.sub(r'[^\d]', '', cells[7].get_text(strip=True) or "0"))
            except (ValueError, TypeError):
                pass

        ship_fee = _parse_money(cells[8].get_text(strip=True)) if len(cells) > 8 else Decimal("0")
        shipping_address = cells[9].get_text(strip=True) if len(cells) > 9 else ""

        shipments.append({
            "ship_date": ship_date,
            "print_date": print_date,
            "tracking_number": tracking_number,
            "ship_account": ship_account,
            "invoice_number": invoice_number,
            "customer_name": customer_name,
            "ship_amount": ship_amount,
            "ship_qty": ship_qty,
            "ship_fee": ship_fee,
            "shipping_address": shipping_address,
        })

    return shipments


# ---------------------------------------------------------------------------
# Customer merge (GSA web-only operation)
# ---------------------------------------------------------------------------

def preview_customer(customer_id):
    """Fetch GSA customer preview for merge validation.

    GET /customer/Preview/{id}
    Returns parsed HTML summary of the customer record.
    """
    resp = _web_get(f'/customer/Preview/{customer_id}')
    soup = BeautifulSoup(resp.text, 'html.parser')

    info = {'customer_id': customer_id, 'raw_html_length': len(resp.text)}

    # Extract key facts from the preview panel
    for label in soup.find_all(['label', 'b', 'strong']):
        text = label.get_text(strip=True).rstrip(':')
        sibling = label.find_next_sibling(string=True)
        if sibling:
            info[text] = sibling.strip()

    return info


def merge_customers(source_id, target_id):
    """Merge two GSA customer accounts.

    POST /customer/merge/?source={source_id}&target={target_id}

    Moves Sales Orders, Invoices, Payments, and Credit Memos from source
    to target. Does NOT merge Addresses or Contacts. IRREVERSIBLE.

    Args:
        source_id: GSA customer ID to merge FROM (will become empty shell)
        target_id: GSA customer ID to merge INTO (will receive all records)

    Returns:
        dict with merge result: ok, source_id, target_id, redirect_url
    """
    if source_id == target_id:
        return {'ok': False, 'error': 'Cannot merge a customer into itself'}

    session = _get_web_session()
    base = _base_url()
    url = urljoin(base, f'/customer/merge/?source={source_id}&target={target_id}')

    resp = session.post(url, timeout=30)
    resp.raise_for_status()

    # GSA returns the redirect URL as a JSON string on success
    body = resp.text.strip().strip('"')

    if '/customer/detail/' in body.lower():
        logger.info('GSA merge successful: source=%s -> target=%s', source_id, target_id)
        return {
            'ok': True,
            'source_id': source_id,
            'target_id': target_id,
            'redirect_url': body,
            'message': f'Customer {source_id} merged into {target_id}',
        }
    else:
        logger.error('GSA merge unexpected response: %s', body[:200])
        return {
            'ok': False,
            'source_id': source_id,
            'target_id': target_id,
            'response': body[:500],
            'error': 'Unexpected merge response from GSA',
        }


# ---------------------------------------------------------------------------
# Sales order scraping
# ---------------------------------------------------------------------------

def _safe_int(val):
    if val in (None, ""):
        return None
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return None


def get_sales_order_ids(max_pages=None, start_page=1):
    """Scrape order ids from paginated GSA SalesOrder list pages.

    Returns list of (order_id, so_number) tuples, newest first.
    """
    all_ids = []
    seen = set()
    page = max(int(start_page or 1), 1)
    while True:
        if max_pages and page > max_pages:
            break
        resp = _web_get(f"/SalesOrder?page={page}", timeout=60)
        soup = BeautifulSoup(resp.text, "html.parser")
        links = soup.find_all("a", href=lambda h: h and "SalesOrder/Detail/" in h)
        if not links:
            break

        page_new = 0
        for link in links:
            m = re.search(r'Detail/(\d+)', link.get("href", ""))
            if not m:
                continue
            order_id = int(m.group(1))
            if order_id in seen:
                continue
            seen.add(order_id)
            text = link.get_text(" ", strip=True)
            so_match = re.search(r'(SO\d+)', text)
            so_number = so_match.group(1) if so_match else None
            all_ids.append((order_id, so_number))
            page_new += 1

        if page % 25 == 0:
            logger.info(f"  SalesOrder pages scanned: {page}, discovered orders: {len(all_ids)}")

        # if a page yields no new ids, treat it as exhaustion / loop guard
        if page_new == 0:
            break
        page += 1

    return all_ids


def get_sales_order_header(order_id):
    """Scrape order header from detail page. Returns dict."""
    resp = _web_get(f"/SalesOrder/Detail/{order_id}", timeout=60)
    soup = BeautifulSoup(resp.text, "html.parser")
    html = resp.text

    form = soup.find("form", action="/Common/Save")
    if not form:
        form = soup.find("form", {"id": "dataform"})
    if not form:
        for f in soup.find_all("form"):
            if f.find("input", {"name": "SavingController"}):
                form = f
                break

    fields = _extract_form_fields(form)
    if form:
        for sel in form.find_all("select"):
            name = sel.get("name", "")
            if not name:
                continue
            selected = sel.find("option", selected=True)
            if selected:
                fields[name] = selected.get("value", "")
                fields[f"{name}_text"] = selected.get_text(strip=True)
        for ta in form.find_all("textarea"):
            name = ta.get("name", "")
            if name:
                fields[name] = ta.get_text(strip=True)

    cid_match = re.search(r'orgcustomerid\s*=\s*[\'\"]?(\d+)', html)
    customer_id = int(cid_match.group(1)) if cid_match else _safe_int(fields.get("CustomerVendorId"))

    heading = soup.find("h2")
    heading_text = heading.get_text(" ", strip=True) if heading else ""
    so_match = re.search(r'(SO\d+)', heading_text)
    company_match = re.search(r'for\s*(.+)', heading_text)
    company_name = company_match.group(1).strip()[:256] if company_match else ""

    totals = {}
    for span in soup.find_all("span", class_="price-label"):
        label = span.get_text(strip=True).lower()
        price_span = span.find_next_sibling("span", class_="price-price")
        if price_span:
            totals[label] = _parse_money(price_span.get_text(strip=True))

    total_el = soup.find(class_="totalamount")
    grand_total = _parse_money(total_el.get_text(strip=True)) if total_el else Decimal("0")

    qty_el = soup.find(class_="totalqty")
    total_units = 0
    if qty_el:
        try:
            total_units = int(re.sub(r'[^\d]', '', qty_el.get_text(strip=True)))
        except (ValueError, TypeError):
            pass

    return {
        "external_gsa_order_id": order_id,
        "so_number": so_match.group(1) if so_match else (fields.get("SoNumber") or fields.get("SONumber") or f"SO1{order_id}"),
        "external_gsa_customer_id": customer_id,
        "company_name": company_name or fields.get("CompanyName") or fields.get("CustomerName") or "",
        "order_date": _parse_date(fields.get("OrderDate")),
        "ship_date": _parse_date(fields.get("ShipDate")),
        "cancel_date": _parse_date(fields.get("CancelDate")),
        "customer_po": fields.get("PONumber", ""),
        "payment_terms": fields.get("terms_text") or fields.get("Terms_text") or "",
        "ship_method": fields.get("ShipMethod_text", ""),
        "ship_account": fields.get("ShipAccount", ""),
        "tier_level": _safe_int(fields.get("CustomerTierLevel")),
        "memo": fields.get("PublicMemo") or fields.get("OpenMemo") or "",
        "subtotal": float(totals.get("sub total", grand_total)),
        "shipping_amount": float(totals.get("shipping", Decimal("0"))),
        "tax_amount": float(totals.get("tax", Decimal("0"))),
        "total_amount": float(grand_total or totals.get("receivable", Decimal("0"))),
        "total_units": total_units,
        "status": fields.get("SalesType_text") or fields.get("Status_text") or fields.get("Status") or "",
    }


def get_sales_order_lines(order_id):
    """Scrape order line items from /SalesOrder/OrderDetail/{id}. Returns list of dicts."""
    resp = _web_get(f"/SalesOrder/OrderDetail/{order_id}", timeout=60)
    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    items = []
    for row in rows:
        cells = row.find_all(["td", "th"])
        if len(cells) < 7:
            continue
        item_code = cells[2].get_text(strip=True) if len(cells) > 2 else ""
        if not item_code or item_code.isdigit() or not item_code[0].isalnum():
            continue
        color = cells[4].get_text(strip=True) if len(cells) > 4 else ""
        qty_text = cells[6].get_text(strip=True) if len(cells) > 6 else "0"
        amount_text = cells[9].get_text(strip=True) if len(cells) > 9 else "0"
        qty = _safe_int(re.sub(r'[^\d]', '', qty_text or '')) or 0
        amount = float(_parse_money(amount_text))
        unit_price = round(amount / qty, 2) if qty else 0.0
        items.append({
            "item_code": item_code,
            "color_code": color,
            "color_name": color,
            "qty_ordered": qty,
            "unit_price": unit_price,
            "line_total": amount,
            "sort_order": len(items),
        })
    return items
