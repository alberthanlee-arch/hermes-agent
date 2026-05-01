const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
async function rpc(page,sid,module,method,params={}){return page.evaluate(async ({sid,module,method,params})=>fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Math.floor(Math.random()*1e9),method:'call',params:[sid,module,method,params]})}).then(r=>r.json()),{sid,module,method,params});}
function scrub(s){return String(s).replace(/("(?:password|passwd|key|private_key|cert|ca|dh|ta|content|ovpn)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/-----BEGIN [^-]+-----[\s\S]*?-----END [^-]+-----/g,'[PEM_REDACTED]')}
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true}); await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); const lp=page.waitForResponse(async res=>{if(!res.url().includes('/rpc')) return false; try{return !!(await res.json()).result?.sid}catch{return false}}, {timeout:15000}); await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await lp).json()).result.sid;
const tests=[
 ['get_user_list',{}],['get_status',{}],['start',{}],
 ['get_ovpn',{username:'BertRemote'}],['get_ovpn',{name:'BertRemote'}],['get_ovpn',{id:1}],
 ['generate_ovpn',{username:'BertRemote'}],['generate_config',{username:'BertRemote'}],['generate_client_config',{username:'BertRemote'}],
 ['get_client_config',{username:'BertRemote'}],['get_profile',{username:'BertRemote'}],['export',{username:'BertRemote'}],['download',{username:'BertRemote'}]
];
for(const [method,params] of tests){const j=await rpc(page,sid,'ovpn-server',method,params); if(!j.error || !/Method not found|not found/i.test(JSON.stringify(j.error))) console.log(method, scrub(JSON.stringify(j)).slice(0,1500));}
await browser.close();})();
