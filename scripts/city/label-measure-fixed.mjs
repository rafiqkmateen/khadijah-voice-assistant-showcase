// Strict per-tag measure for the fixed tags (SPEC 1.9.0, C51 and C52), over a whole loop. A tag counts as clear only when ALL hold:
// its own opacity times every parent's is 0.95 or more (this reads Home's group fade, which the old tool missed), it is inside the screen,
// it is not under a fixed part (menu, readout, pill, place name, typing bar, title), it is not under the card that opens, and the point
// at its centre is the tag itself (nothing covers it). Prints one line per tag: percent of samples clear and the reasons it was not.
// Usage (ports 8781 and 9555 as in the Handover): W=1707 H=987 node label-measure-fixed.mjs      (RUNS and SECS can be set)
const W = +process.env.W, H = +process.env.H;
const runs = (process.env.RUNS || 'home:12,home:22,financial:12,research:12,system:12,personal:12,claude:12,cartagena:12,cartagena:22,drone:12').split(',');
const l = await (await fetch('http://127.0.0.1:9555/json/list')).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const probe = sel => `(()=>{ fixedCache.t=-1e9; const P=fixedBoxes().filter(b=>b.sel!=='#panel'); const C={l:W-28-400-12,r:W,t:100,b:H-150}; const out=[];
 for (const t of document.querySelectorAll('${sel}')) { const r=t.getBoundingClientRect(); let o=1; for(let q=t;q&&q!==document.body;q=q.parentElement) o*=+getComputedStyle(q).opacity;
  const why=[]; if(o<.95) why.push('faded'); if(r.left<0||r.top<0||r.right>W||r.bottom>H) why.push('off-screen');
  const pb=P.find(b=>r.left<b.r.right+2&&b.r.left<r.right+2&&r.top<b.r.bottom+2&&b.r.top<r.bottom+2); if(pb) why.push('under '+pb.sel);
  if(r.left<C.r&&C.l<r.right&&r.top<C.b&&C.t<r.bottom) why.push('under the card');
  const h=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2); if(!h||!t.contains(h)) why.push('covered');
  out.push({n:t.dataset.node, why}); } return out; })()`;
for (const run of runs) {
  const [v, h] = run.split(':');
  const sel = v === 'home' ? '#hpins .hpin .tag' : '#labels .pin.fx .tag';
  const secs = +(process.env.SECS || (v === 'home' ? 40 : 24));
  await send('Page.navigate', { url: `http://127.0.0.1:8340/city/home/?view=${v}&hour=${h}&notitle=1&nodrift=1` });
  await new Promise(r => setTimeout(r, 4500));
  const S = {}, n = Math.round(secs / 0.5);
  for (let i = 0; i < n; i++) {
    const r = await send('Runtime.evaluate', { expression: probe(sel), returnByValue: true });
    for (const q of (r.result.value || [])) { const s = S[q.n] || (S[q.n] = { n: 0, ok: 0, why: {} }); s.n++; if (!q.why.length) s.ok++; else q.why.forEach(w => s.why[w] = (s.why[w] || 0) + 1); }
    await new Promise(r => setTimeout(r, 500));
  }
  for (const [k, s] of Object.entries(S)) console.log(`${W}x${H} ${v}@${h} ${k.padEnd(18)} clear ${String(Math.round(100 * s.ok / s.n)).padStart(3)}% of ${s.n} samples${Object.keys(s.why).length ? '  not clear: ' + Object.entries(s.why).map(([a, b]) => a + ' ' + b).join(', ') : ''}`);
}
ws.close();
