const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}}); page.on('response', async r=>{const u=r.url(); if((u.includes('/js/')||u.includes('/css/'))&&u.match(/\.(js|css)(\?|$)/)){try{const t=await r.text(); const fn='/tmp/glinet_'+u.split('/').pop().split('?')[0]; fs.writeFileSync(fn,t); if(/ovpn|openvpn/i.test(t)) console.log('MATCH_JS',u,t.length,fn); }catch(e){}} if(u.includes('/rpc')){try{const t=await r.text(); if(/ovpn|openvpn|user_list|get_ovpn/i.test(t)) console.log('RPC_RES',t.slice(0,1000).replace(/"password":"[^"]+"/g,'"password":"[REDACTED]"'));}catch{}}});
page.on('request', req=>{const pd=req.postData()||''; if(/ovpn|openvpn|get_ovpn|user/i.test(pd)) console.log('RPC_REQ',pd.replace(secret.password,'[REDACTED]').slice(0,1000));});
await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000);
await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(1000);
for(const label of ['OpenVPN Server','OpenVPN','VPN Dashboard']){try{await page.getByText(label,{exact:true}).first().click({timeout:3000}); console.log('clicked',label); await page.waitForTimeout(5000);}catch(e){}}
console.log('texts', (await page.locator('body').innerText()).slice(0,4000));
await browser.close();})();
