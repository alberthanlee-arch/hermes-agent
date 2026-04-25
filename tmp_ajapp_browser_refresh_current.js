const fs = require('fs');
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');

function getSecret(name) {
  return JSON.parse(execFileSync(process.env.HOME + '/.hermes/scripts/lisa-secret', ['get', name], { encoding: 'utf8' }));
}

(async () => {
  const ts = process.argv[2] || new Date().toISOString().replace(/[-:]/g,'').replace(/\.\d+Z$/,'Z');
  const outPath = process.env.HOME + `/.hermes/incidents/${ts}-ajapp-system-health-browser-refresh.json`;
  const loginUrl = 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html';
  const systemHealthUrl = 'https://ajapp.dnacouture.net/static/system-health.html';
  const candidates = ['production-dna-erp-admin', 'production-dnacouture-jason'];
  const browser = await chromium.launch({ headless: true });
  const result = { observed_at_utc: new Date().toISOString(), login_url: loginUrl, auth_attempts: [] };

  async function capture(page, label) {
    const body = (await page.locator('body').innerText()).split(/\n+/).map(s => s.trim()).filter(Boolean);
    const fetches = await page.evaluate(async () => {
      const routes = ['/api/ajapp/system-health/overview', '/api/ajapp/gsa-sync/overview', '/api/ajapp/activity', '/auth/me'];
      const out = {};
      for (const path of routes) {
        const r = await fetch(path, { credentials: 'include' });
        let body;
        try { body = await r.json(); } catch (e) { body = { _parse_error: String(e) }; }
        out[path] = { status: r.status, body };
      }
      return out;
    });
    return { label, title: await page.title(), url: page.url(), body_preview: body.slice(0, 130), fetches };
  }

  try {
    for (const secretName of candidates) {
      const page = await browser.newPage();
      try {
        const secret = getSecret(secretName);
        await page.goto(loginUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.fill('input[name="username"], input[type="email"], input[placeholder*="User" i], input[autocomplete="username"]', String(secret.username || ''));
        await page.fill('input[name="password"], input[type="password"]', String(secret.password || ''));
        await Promise.all([
          page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {}),
          page.click('button[type="submit"], button:has-text("Sign In"), button:has-text("Sign in"), button:has-text("Login"), input[type="submit"]')
        ]);
        await page.goto(systemHealthUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.waitForTimeout(4000);
        const titleAfter = await page.title();
        const urlAfter = page.url();
        const ok = titleAfter.includes('System Health') || urlAfter.includes('/static/system-health.html');
        result.auth_attempts.push({ secret_name: secretName, ok, title_after: titleAfter, url_after: urlAfter });
        if (!ok) { await page.close().catch(() => {}); continue; }
        result.ok = true;
        result.selected_secret = secretName;
        result.first = await capture(page, 'first');
        const refresh = page.locator('button', { hasText: 'Refresh all' }).first();
        result.refresh_button_count = await page.locator('button', { hasText: 'Refresh all' }).count();
        if (result.refresh_button_count) {
          await refresh.click({ timeout: 5000 }).catch(() => {});
          result.clicked_refresh = true;
          await page.waitForTimeout(5000);
          result.second = await capture(page, 'second');
        } else {
          result.clicked_refresh = false;
        }
        await page.close().catch(() => {});
        break;
      } catch (err) {
        result.auth_attempts.push({ secret_name: secretName, ok: false, error: String(err && err.stack || err) });
        await page.close().catch(() => {});
      }
    }
    if (!result.ok) throw new Error('No credential produced authenticated browser parity');
  } catch (err) {
    result.ok = false;
    result.error = String(err && err.stack || err);
  } finally {
    fs.writeFileSync(outPath, JSON.stringify(result, null, 2));
    await browser.close();
    console.log(JSON.stringify({ outPath, ok: !!result.ok, selected_secret: result.selected_secret || null }, null, 2));
  }
})();
