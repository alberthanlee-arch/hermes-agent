const fs=require('fs'); const crypto=require('crypto'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
const outSecret='/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/glinet-ovpnserver-bertremote.json';
const existing=fs.existsSync(outSecret)?JSON.parse(fs.readFileSync(outSecret,'utf8')):{};
const username=existing.username||'BertRemote';
const password=existing.password||crypto.randomBytes(18).toString('base64url');
async function rpc(page,sid,module,method,params={}){return page.evaluate(async ({sid,module,method,params})=>fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Math.floor(Math.random()*1e9),method:'call',params:[sid,module,method,params]})}).then(r=>r.json()),{sid,module,method,params});}
function safe(j){let s=JSON.stringify(j); s=s.replaceAll(password,'[REDACTED]').replace(/("(?:password|passwd|key|private_key|cert|ca|dh|ta|content|ovpn)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/-----BEGIN [^-]+-----[\s\S]*?-----END [^-]+-----/g,'[PEM_REDACTED]'); return s.slice(0,1200)}
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true}); await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle',timeout:30000}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); const lp=page.waitForResponse(async res=>{if(!res.url().includes('/rpc')) return false; try{return !!(await res.json()).result?.sid}catch{return false}}, {timeout:15000}); await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await lp).json()).result.sid;
let list=await rpc(page,sid,'ovpn-server','get_user_list',{}); console.log('before', safe(list));
let users=list.result?.user_list||[]; if(!users.some(u=>u.username===username||u.name===username)){
  const variants=[{username,password},{name:username,password},{user:username,password},{username,passwd:password},{name:username,passwd:password}];
  for(const params of variants){const r=await rpc(page,sid,'ovpn-server','add_user',params); console.log('add_try', Object.keys(params).join(','), safe(r)); const nl=await rpc(page,sid,'ovpn-server','get_user_list',{}); users=nl.result?.user_list||[]; if(users.some(u=>u.username===username||u.name===username)){list=nl; break;}}
}
await rpc(page,sid,'ovpn-server','start',{});
await new Promise(r=>setTimeout(r,2000));
let status=await rpc(page,sid,'ovpn-server','get_status',{}); console.log('status', safe(status));
list=await rpc(page,sid,'ovpn-server','get_user_list',{}); console.log('after_list', safe(list));
fs.writeFileSync(outSecret, JSON.stringify({username,password,host:'ch72b79.glddns.com',port:1194,proto:'udp',router:'GL-BE3600',created_or_verified:new Date().toISOString()}, null, 2)); fs.chmodSync(outSecret,0o600); console.log('secret_saved', outSecret);
await browser.close();})();
