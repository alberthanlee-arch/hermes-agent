const fs = require('fs');
const cp = require('child_process');
const { chromium } = require('playwright');
const routerUrl = 'https://127.0.0.1:18443';
const secret = JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
async function rpc(page, sid, module, method, params={}){
  return page.evaluate(async ({sid,module,method,params})=>{
    const res = await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Math.floor(Math.random()*1e9),method:'call',params:[sid,module,method,params]})});
    const json = await res.json();
    if(json.error) throw new Error(JSON.stringify(json.error));
    return json.result;
  }, {sid,module,method,params});
}
function ping(peer, count=8){
  return new Promise(resolve=>{
    const [ip,port] = String(peer.end_point||'').split(':');
    const p = cp.spawn('ping',['-c',String(count),'-W','1000',ip]);
    let out=''; p.stdout.on('data',d=>out+=d); p.stderr.on('data',d=>out+=d);
    const timer=setTimeout(()=>{try{p.kill()}catch{}},(count+3)*1000);
    p.on('close',()=>{clearTimeout(timer); const loss=out.match(/(\d+(?:\.\d+)?)% packet loss/); const rtt=out.match(/(?:round-trip|rtt) min\/avg\/max\/(?:stddev|mdev) = ([\d.]+)\/([\d.]+)\/([\d.]+)\/([\d.]+) ms/); resolve({name:peer.name,location:peer.location,peer_id:peer.peer_id,end_point:peer.end_point,ip,port,loss: loss?Number(loss[1]):100, avg:rtt?Number(rtt[2]):null, min:rtt?Number(rtt[1]):null});});
  });
}
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true});
 await page.goto(routerUrl,{waitUntil:'networkidle',timeout:30000});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginP=page.waitForResponse(async res=>{if(!res.url().includes('/rpc')) return false; try{const j=await res.json(); return !!j.result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]');
 const sid=(await (await loginP).json()).result.sid;
 const groups=(await rpc(page,sid,'wg-client','get_group_list',{})).groups||[];
 const group=groups.find(g=>String(g.group_name).toLowerCase()==='mullvad');
 if(!group) throw new Error('Mullvad group not found');
 const peers=(await rpc(page,sid,'wg-client','get_config_list',{group_id:group.group_id})).peers||[];
 const sjc=peers.filter(p=>/sjc|san jose/i.test(`${p.name} ${p.location}`));
 const pinged=await Promise.all(sjc.map(p=>ping(p,8)));
 const ok=pinged.filter(r=>r.avg!==null && r.loss===0).sort((a,b)=>a.avg-b.avg);
 console.log('San Jose candidates:');
 for(const r of ok.slice(0,10)) console.log(`${r.avg.toFixed(1)} ms avg / ${r.min?.toFixed(1)} min | ${r.name} | ${r.location} | ${r.ip}:${r.port} | peer_id=${r.peer_id}`);
 if(!ok.length) throw new Error('No responding San Jose candidates');
 const chosen=ok[0];
 console.log('chosen', `${chosen.name} peer_id=${chosen.peer_id} avg=${chosen.avg.toFixed(1)}ms`);
 const before=((await rpc(page,sid,'vpn-client','get_status',{})).status_list||[])[0]||{};
 const tunnel=(await rpc(page,sid,'vpn-client','get_tunnel',{}));
 const active = (tunnel.tunnels||tunnel.tunnel_list||[]).find(t=>t.enabled) || (Array.isArray(tunnel)?tunnel.find(t=>t.enabled):null) || {tunnel_id:10};
 const tunnel_id = active.tunnel_id || 10;
 await rpc(page,sid,'vpn-client','set_tunnel',{enabled:true,tunnel_id,via:{group_id:group.group_id,peer_id:chosen.peer_id,type:'wireguard'}});
 await new Promise(r=>setTimeout(r,12000));
 const after=((await rpc(page,sid,'vpn-client','get_status',{})).status_list||[])[0]||{};
 const tunnelAfter=await rpc(page,sid,'vpn-client','get_tunnel',{});
 await browser.close();
 console.log('before', JSON.stringify({peer_name:before.peer_name, peer_id:before.peer_id, status:before.status, port:before.port}));
 console.log('after', JSON.stringify({peer_name:after.peer_name, peer_id:after.peer_id, status:after.status, domain:after.domain, port:after.port}));
 console.log('tunnel_id', tunnel_id);
})();
