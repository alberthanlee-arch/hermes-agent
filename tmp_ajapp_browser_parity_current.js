const fs = require('fs');
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');

function getSecret(name) {
  return JSON.parse(execFileSync(process.env.HOME + '/.hermes/scripts/lisa-secret', ['get', name], { encoding: 'utf8' }));
}

(async () => {
  const ts = process.argv[2];
  const outPath = process.env.HOME + `/.hermes/incidents/${ts}-ajapp-system-health-monitor-browser-parity.json`;
  const loginUrl = 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html';
  const systemHealthUrl = 'https://ajapp.dnacouture.net/static/system-health.html';
  const candidates = ['production-dna-erp-admin', 'production-dnacouture-jason'];
  const browser = await chromium.launch({ headless: true });
  const result = { observed_at_utc: new Date().toISOString(), login_url: loginUrl, auth_attempts: [] };

  try {
    for (const secretName of candidates) {
      const page = await browser.newPage();
      try {
        const secret = getSecret(secretName);
        await page.goto(loginUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        result.title_before = await page.title();
        await page.fill('input[name="username"], input[type="email"], input[placeholder*="User" i], input[autocomplete="username"]', String(secret.username || ''));
        await page.fill('input[name="password"], input[type="password"]', String(secret.password || ''));
        await Promise.all([
          page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {}),
          page.click('button[type="submit"], button:has-text("Sign in"), button:has-text("Login"), input[type="submit"]')
        ]);
        await page.goto(systemHealthUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.waitForTimeout(4000);
        const titleAfter = await page.title();
        const urlAfter = page.url();
        const bodyText = await page.locator('body').innerText();
        const fetches = await page.evaluate(async () => {
          const routes = ['/api/ajapp/system-health/overview', '/api/ajapp/gsa-sync/overview', '/api/ajapp/activity'];
          const out = {};
          for (const path of routes) {
            const r = await fetch(path, { credentials: 'include' });
            let body;
            try { body = await r.json(); } catch (e) { body = { _parse_error: String(e) }; }
            out[path] = { status: r.status, body };
          }
          return out;
        });
        const authMe = await page.evaluate(async () => {
          const r = await fetch('/auth/me', { credentials: 'include' });
          let body;
          try { body = await r.json(); } catch (e) { body = { _parse_error: String(e) }; }
          return { status: r.status, body };
        });
        const ok = titleAfter.includes('System Health') || urlAfter.includes('/static/system-health.html');
        result.auth_attempts.push({ secret_name: secretName, ok, title_after: titleAfter, url_after: urlAfter, auth_me: authMe });
        if (ok) {
          result.ok = true;
          result.selected_secret = secretName;
          result.title_after = titleAfter;
          result.url_after = urlAfter;
          result.body_text_preview = bodyText.split(/\n+/).map(s => s.trim()).filter(Boolean).slice(0, 120);
          result.fetches = fetches;
          break;
        }
      } catch (err) {
        result.auth_attempts.push({ secret_name: secretName, ok: false, error: String(err && err.stack || err) });
      } finally {
        await page.close().catch(() => {});
      }
      if (result.ok) break;
    }
    if (!result.ok) throw new Error('No credential produced authenticated browser parity');
  } catch (err) {
    result.ok = false;
    result.error = String(err && err.stack || err);
  } finally {
    fs.writeFileSync(outPath, JSON.stringify(result, null, 2));
    await browser.close();
    console.log(JSON.stringify({ outPath, ok: !!result.ok, selected_secret: result.selected_secret || null, title_after: result.title_after || null, url_after: result.url_after || null }, null, 2));
  }
})();
