const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key|preshared_key|public_key|client_private_key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/("sid"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/PrivateKey\s*=\s*[^\n]+/gi,'PrivateKey = [REDACTED]').replace(/PublicKey\s*=\s*[^\n]+/gi,'PublicKey = [REDACTED]')}
(async()=>{
 const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[]; page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /wg-server|peer|config|start|enable/i.test(pd)) seen.push(['REQ',scrub(pd).slice(0,3000)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/wg-server|peer|config|status|error|result|conf/i.test(t)) seen.push(['RES',scrub(t).slice(0,4000)]);}});
 await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000);
 await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(500); await page.getByText('WireGuard Server',{exact:true}).first().click(); await page.waitForTimeout(2500);
 await page.getByText('Profiles',{exact:true}).click(); await page.waitForTimeout(800); await page.locator('button:has-text("Add")').filter({visible:true}).first().click(); await page.waitForTimeout(800);
 await page.locator('.el-dialog:visible input[type="text"]').last().fill('BertRemote');
 await page.locator('.el-dialog:visible button:has-text("Apply")').last().click(); await page.waitForTimeout(3500);
 console.log('BODY\n'+scrub((await page.locator('body').innerText()).slice(0,5000)));
 console.log('SEEN'); for(const x of seen) console.log(JSON.stringify(x));
 await browser.close();
})();
