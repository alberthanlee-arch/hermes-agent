const fs = require('fs');
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');

function secretField(name, field) {
  return execFileSync(process.env.HOME + '/.hermes/scripts/lisa-secret', ['get', name, '--field', field], { encoding: 'utf8' }).trim();
}

(async () => {
  const ts = process.argv[2];
  const outPath = process.env.HOME + `/.hermes/incidents/${ts}-ajapp-system-health-monitor-browser-parity.json`;
  const username = secretField('production-dna-erp-admin', 'username');
  const password = secretField('production-dna-erp-admin', 'password');
  const loginUrl = 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html';
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const result = { login_url: loginUrl, observed_at_utc: new Date().toISOString() };
  try {
    await page.goto(loginUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    result.title_before = await page.title();
    await page.fill('input[name="username"], input[type="email"], input[placeholder*="User" i], input[autocomplete="username"]', username);
    await page.fill('input[name="password"], input[type="password"]', password);
    await Promise.all([
      page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {}),
      page.click('button[type="submit"], button:has-text("Sign in"), button:has-text("Login"), input[type="submit"]')
    ]);
    await page.goto('https://ajapp.dnacouture.net/static/system-health.html', { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForTimeout(4000);
    result.title_after = await page.title();
    result.url_after = page.url();
    const bodyText = await page.locator('body').innerText();
    result.body_text_preview = bodyText.split(/\n+/).map(s => s.trim()).filter(Boolean).slice(0, 80);
    result.fetches = await page.evaluate(async () => {
      const routes = [
        '/api/ajapp/system-health/overview',
        '/api/ajapp/gsa-sync/overview',
        '/api/ajapp/activity'
      ];
      const out = {};
      for (const path of routes) {
        const r = await fetch(path, { credentials: 'include' });
        let body;
        try { body = await r.json(); } catch (e) { body = { _parse_error: String(e) }; }
        out[path] = { status: r.status, body };
      }
      return out;
    });
    result.ok = true;
  } catch (err) {
    result.ok = false;
    result.error = String(err && err.stack || err);
  } finally {
    fs.writeFileSync(outPath, JSON.stringify(result, null, 2));
    await browser.close();
    console.log(JSON.stringify({ outPath, ok: result.ok, title_after: result.title_after, url_after: result.url_after }, null, 2));
  }
})();