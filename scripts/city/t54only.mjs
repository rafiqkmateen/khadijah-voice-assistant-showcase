// Runs only T54 (SPEC 1.9.0): after a card has been opened and closed, every Home tag can still be clicked. Same steps as the check in the page,
// without running the whole set. Usage: W=3840 H=1000 node t54only.mjs   (private headless Chrome on 9555, local server on 8781)
const W = +process.env.W, H = +process.env.H;
const l = await (await fetch('http://127.0.0.1:9555/json/list')).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: 'http://127.0.0.1:8340/city/home/?view=home&hour=12&notitle=1&nodrift=1' });
await new Promise(r => setTimeout(r, 5000));
const expr = `(async()=>{ const wait=ms=>new Promise(r=>setTimeout(r,ms)); const until=async(fn,ms)=>{const t0=performance.now(); while(performance.now()-t0<ms){ if(fn()) return true; await wait(100);} return !!fn(); };
 const homeShown=()=>until(()=>cur&&cur.view.home&&cur.video.readyState>=2&&cur.op>.6,8000); const bad=[]; const per=[];
 for (const [name,open] of [['Google News',()=>openNode('google-news')],['Calendar',()=>TOOLS.calendar()],['Tasks',()=>TOOLS.tasks()],['WhatsApp',()=>TOOLS.whatsapp()],['Cartagena News',()=>openNode('cartagena-digest')]]) {
   closePanel(); goHome(); await homeShown(); await wait(500); open(); await until(()=>panel.classList.contains('open'),3000); await wait(900);
   closePanel(); goHome(); await homeShown(); await wait(1500); const b=[];
   for (const t of document.querySelectorAll('#hpins .hpin .tag')) { const r=t.getBoundingClientRect(), h=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2); if(!h||!t.contains(h)) b.push(t.textContent.trim().slice(0,18)); }
   per.push(name+': '+(b.length? b.join(', '):'all 22 clickable')); b.forEach(x=>bad.push(x)); }
 return JSON.stringify({pass: bad.length===0, per}); })()`;
const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
const o = JSON.parse(r.result.value);
console.log(`${W}x${H} T54 ${o.pass ? 'PASS' : 'FAIL'}`); o.per.forEach(x => console.log('  ' + x));
ws.close();
