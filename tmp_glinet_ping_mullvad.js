const fs = require('fs');
const cp = require('child_process');
const { chromium } = require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function rpc(page, sid, module, method, params={}){
  return page.evaluate(async ({sid,module,method,params})=>{
    const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Math.floor(Math.random()*1e9),method:'call',params:[sid,module,method,params]})});
    const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;
  }, {sid,module,method,params});
}
function ping(peer){
  return new Promise(resolve=>{
    const ip=peer.end_point.split(':')[0];
    const p=cp.spawn('ping',['-c','3','-W','1000',ip]);
    let out=''; p.stdout.on('data',d=>out+=d); p.stderr.on('data',d=>out+=d);
    const timer=setTimeout(()=>{try{p.kill()}catch{}},5000);
    p.on('close',()=>{clearTimeout(timer); let loss=100, avg=null, min=null;
      const lm=out.match(/(\d+(?:\.\d+)?)% packet loss/); if(lm) loss=Number(lm[1]);
      const rm=out.match(/round-trip min\/avg\/max\/stddev = ([\d.]+)\/([\d.]+)\/([\d.]+)\/([\d.]+) ms/) || out.match(/rtt min\/avg\/max\/mdev = ([\d.]+)\/([\d.]+)\/([\d.]+)\/([\d.]+) ms/);
      if(rm){min=Number(rm[1]); avg=Number(rm[2]);}
      resolve({...peer, ip, loss, min, avg});
    });
  });
}
async function mapLimit(items, n, fn){ const res=[]; let i=0; await Promise.all([...Array(n)].map(async()=>{while(i<items.length){const idx=i++; res[idx]=await fn(items[idx]);}})); return res; }
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true});
 await page.goto('https://127.0.0.1:18443', {waitUntil:'networkidle'});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginRespP = page.waitForResponse(async res => {
   if (!res.url().includes('/rpc')) return false;
   try { const j = await res.json(); return !!(j.result && j.result.sid); } catch { return false; }
 }, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]');
 const loginResp = await loginRespP;
 const sid=(await loginResp.json()).result.sid;
 if(!sid) throw new Error('no sid');
 const groups=(await rpc(page,sid,'wg-client','get_group_list',{})).groups;
 const mullvad=groups.find(g=>g.group_name==='Mullvad');
 if(!mullvad) throw new Error('Mullvad group missing');
 const peers=(await rpc(page,sid,'wg-client','get_config_list',{group_id:mullvad.group_id})).peers;
 const status=(await rpc(page,sid,'vpn-client','get_status',{})).status_list?.[0] || null;
 await browser.close();
 const targets=peers.map(p=>({name:p.name, location:p.location, end_point:p.end_point, peer_id:p.peer_id}));
 console.log(`Mullvad peers found: ${targets.length}`);
 console.log(`Current router VPN: ${status ? `${status.peer_name} ${status.domain?.[0]||''}:${status.port} status=${status.status}` : 'none'}`);
 const results=await mapLimit(targets, 32, ping);
 const ok=results.filter(r=>r.avg!==null && r.loss===0).sort((a,b)=>a.avg-b.avg);
 const lossy=results.filter(r=>r.avg!==null && r.loss>0).sort((a,b)=>(a.loss-b.loss)||(a.avg-b.avg));
 const current = status ? results.find(r=>r.peer_id===status.peer_id || r.name===status.peer_name) : null;
 console.log('\nTop 20 zero-loss ICMP results:');
 for(const r of ok.slice(0,20)) console.log(`${r.avg.toFixed(1)} ms avg / ${r.min?.toFixed(1)} min | ${r.name} | ${r.location} | ${r.ip}:${r.end_point.split(':')[1]} | peer_id=${r.peer_id}`);
 if(current) console.log(`\nCurrent peer ping: ${current.avg===null?'no ICMP reply':current.avg.toFixed(1)+' ms avg, '+current.loss+'% loss'} | ${current.name} | ${current.location} | peer_id=${current.peer_id}`);
 console.log(`\nResponded zero-loss: ${ok.length}/${results.length}; lossy responders: ${lossy.length}; no ICMP reply: ${results.filter(r=>r.avg===null).length}`);
})();
