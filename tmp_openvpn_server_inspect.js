const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}, acceptDownloads:true});
page.on('request', req=>{const pd=req.postData()||''; if(/ovpn|download|export|user|get_|add_/i.test(pd)) console.log('REQ',pd.replace(secret.password,'[REDACTED]').slice(0,1200));});
page.on('response', async res=>{if(res.url().includes('/rpc')){try{const t=await res.text(); if(/ovpn|download|export|user|file|err|status/i.test(t)) console.log('RES',t.replace(/"password":"[^"]+"/g,'"password":"[REDACTED]"').slice(0,1200));}catch{}}});
await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000);
await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(1000); await page.getByText('OpenVPN Server',{exact:true}).first().click(); await page.waitForTimeout(5000);
console.log('BODY\n'+(await page.locator('body').innerText()).slice(0,5000));
const labels=['Export','Download','Apply','Start','Generate','Configuration File','BertRemote'];
for(const label of labels){let c=await page.getByText(label,{exact:false}).count().catch(()=>0); console.log('count',label,c)}
await page.screenshot({path:'/tmp/openvpn_server_page.png', fullPage:true}); console.log('screenshot /tmp/openvpn_server_page.png');
await browser.close();})();
