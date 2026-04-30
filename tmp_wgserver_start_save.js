const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
const outPath='/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/glinet-wgserver-bertremote.conf';
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key|preshared_key|public_key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/("sid"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/PrivateKey\s*=\s*[^\n]+/gi,'PrivateKey = [REDACTED]').replace(/PublicKey\s*=\s*[^\n]+/gi,'PublicKey = [REDACTED]')}
async function rpc(page,sid,module,method,params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{
 const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[]; page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /wg-server|peer|start|stop|config|status/i.test(pd)) seen.push(['REQ',scrub(pd).slice(0,2000)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/wg-server|peer|status|error|result/i.test(t)) seen.push(['RES',scrub(t).slice(0,2500)]);}});
 await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginP=page.waitForResponse(async r=>{if(!r.url().includes('/rpc')) return false; try{return !!(await r.json()).result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await loginP).json()).result.sid; await page.waitForTimeout(2000);
 const peers=(await rpc(page,sid,'wg-server','get_peer_list',{})).peers;
 const peer=(peers||[]).find(p=>p.name==='BertRemote') || peers?.[0];
 if(!peer) throw new Error('no peer found');
 const gen=await rpc(page,sid,'wg-server','generate_peer',{peer_id:peer.peer_id});
 let wan={}; try{wan=await rpc(page,sid,'ddns','get_wan_ip',{})}catch(e){wan={error:e.message}}
 const endpoint=(wan.domain&&wan.domain[0]) || (wan.pub_ip&&wan.pub_ip[0]) || (wan.wan_ip&&wan.wan_ip[0]) || '99.167.210.55';
 const conf=`[Interface]\nPrivateKey = ${gen.private_key}\nAddress = ${gen.address}\nDNS = ${gen.dns}\nMTU = ${gen.mtu}\n\n[Peer]\nPublicKey = ${gen.public_key}\nAllowedIPs = ${gen.allowed_ips}\nEndpoint = ${endpoint}:${gen.listen_port}\nPersistentKeepalive = ${gen.persistent_keepalive}\n`;
 fs.writeFileSync(outPath, conf, {mode:0o600});
 let startRes;
 try{startRes=await rpc(page,sid,'wg-server','start',{})}catch(e){startRes='ERR '+e.message}
 await new Promise(r=>setTimeout(r,3000));
 const status=await rpc(page,sid,'wg-server','get_status',{});
 console.log(JSON.stringify({peer_id:peer.peer_id,name:peer.name,endpoint,conf_path:outPath,start:scrub(JSON.stringify(startRes)),status:scrub(JSON.stringify(status)),seen:seen.slice(-12)},null,2));
 await browser.close();
})();
