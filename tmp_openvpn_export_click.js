const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}, acceptDownloads:true});
page.on('request', req=>{const pd=req.postData()||''; if(/ovpn|export|get_|download|user/i.test(pd)) console.log('REQ',pd.replace(secret.password,'[REDACTED]').slice(0,1000));});
page.on('response', async res=>{if(res.url().includes('/rpc')){try{const t=await res.text(); if(/ovpn|get_ovpn|file|err|user|export/i.test(t)) console.log('RES',t.replace(/"password":"[^"]+"/g,'"password":"[REDACTED]"').replace(/-----BEGIN[\s\S]+/,'[PEM_REDACTED]').slice(0,1000));}catch{}}});
await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000);
await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(1000); await page.getByText('OpenVPN Server',{exact:true}).first().click(); await page.waitForTimeout(3000);
const downloadPromise=page.waitForEvent('download',{timeout:10000}).catch(e=>null);
await page.getByText('Export Client Configuration',{exact:true}).first().click({timeout:5000});
const dl=await downloadPromise;
if(dl){const path='/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/glinet-ovpnserver-bertremote.ovpn'; await dl.saveAs(path); fs.chmodSync(path,0o600); console.log('download_saved',path,'suggested',dl.suggestedFilename(),'bytes',fs.statSync(path).size);} else {console.log('no_download'); await page.waitForTimeout(5000);}
await browser.close();})();
