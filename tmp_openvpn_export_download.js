const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}, acceptDownloads:true}); await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000); await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(1000); await page.getByText('OpenVPN Server',{exact:true}).first().click(); await page.waitForTimeout(3000); await page.getByText('Export Client Configuration',{exact:true}).first().click({timeout:5000}); await page.waitForTimeout(1000);
await page.evaluate(() => {
  const inputs = [...document.querySelectorAll('input')];
  const target = inputs.reverse().find(i => /\d+\.\d+\.\d+\.\d+/.test(i.value || '') && !i.disabled);
  if (!target) throw new Error('editable address input not found');
  target.value = 'ch72b79.glddns.com';
  target.dispatchEvent(new Event('input', { bubbles: true }));
  target.dispatchEvent(new Event('change', { bubbles: true }));
});
const downloadPromise=page.waitForEvent('download',{timeout:15000});
await page.getByText('Export',{exact:true}).last().click({timeout:5000});
const dl=await downloadPromise; const path='/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/glinet-ovpnserver-bertremote.ovpn'; await dl.saveAs(path); fs.chmodSync(path,0o600); console.log('saved',path,'suggested',dl.suggestedFilename(),'bytes',fs.statSync(path).size);
await browser.close();})();
