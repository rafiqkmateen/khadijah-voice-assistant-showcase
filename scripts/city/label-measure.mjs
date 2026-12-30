// Samples every neighborhood label over its whole loop and says how long it is on screen, and why not when it is not.
const W = +process.env.W, H = +process.env.H;
const runs = (process.env.RUNS || 'financial:12,research:12,system:12,personal:12,claude:12,google:12,cartagena:12,cartagena:22,drone:12').split(',');
const SECS = +(process.env.SECS || 21);
const l = await (await fetch('http://127.0.0.1:9555/json/list')).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const SEL = process.env.SEL || '#labels .pin'; // Home's pins are '#hpins .hpin' (set SEL for Home)
const probe = `(()=>{const out=[];for(const p of document.querySelectorAll('${SEL}')){const t=p.querySelector('.tag'); if(!t) continue; const d=p.querySelector('.dot').getBoundingClientRect(); const r=t.getBoundingClientRect(); const o=+getComputedStyle(p).opacity;
 let fixed=false; try{ fixed = !!(hitsFixed(r.left,r.top,r.width,r.height)||hitsFixed(d.left-6,d.top-6,20,20)); }catch(e){}
 out.push({n:t.dataset.node||p.dataset.node,o,x:Math.round(d.left),y:Math.round(d.top),fixed});} return out;})()`;
for (const run of runs) {
  const [v, h] = run.split(':');
  await send('Page.navigate', { url: `http://127.0.0.1:8340/city/home/?view=${v}&hour=${h}&notitle=1&nodrift=1` });
  await new Promise(r => setTimeout(r, 3500));
  const S = {};
  const n = Math.round(SECS / 0.3);
  for (let i = 0; i < n; i++) {
    const r = await send('Runtime.evaluate', { expression: probe, returnByValue: true });
    for (const q of (r.result.value || [])) {
      const s = S[q.n] || (S[q.n] = { n: 0, on: 0, off: 0, edge: 0, fixed: 0, other: 0 });
      s.n++;
      if (q.o > .5) { s.on++; continue; }
      if (q.x < 0 || q.x > W || q.y < 0 || q.y > H) s.off++;
      else if (q.x < 100 || q.x > W - 100 || q.y > H - 100 || q.y < 60) s.edge++;
      else if (q.fixed) s.fixed++;
      else s.other++;
    }
    await new Promise(r => setTimeout(r, 300));
  }
  for (const [k, s] of Object.entries(S)) console.log(`${W}x${H} ${v}@${h} ${k.padEnd(18)} on ${String(Math.round(100 * s.on / s.n)).padStart(3)}%  off-screen ${Math.round(100 * s.off / s.n)}%  near-edge ${Math.round(100 * s.edge / s.n)}%  under-a-fixed-part ${Math.round(100 * s.fixed / s.n)}%  loop-join-or-other ${Math.round(100 * s.other / s.n)}%`);
}
ws.close();
