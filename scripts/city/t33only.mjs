// Runs only the data center check (the five labels on the white building) at one screen size, and saves a picture at each moment.
// Usage: W=3840 H=1000 node t33only.mjs <out folder>
import { writeFileSync } from 'node:fs';
const OUT = process.argv[2], W = +(process.env.W || 3840), H = +(process.env.H || 1000);
const URL = 'http://127.0.0.1:8340/city/home/?nodrift=1&notitle=1';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const l = await (await fetch('http://127.0.0.1:9555/json/list')).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); return r.result.value ?? r.exceptionDetails?.exception?.description; };
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL });
await sleep(9000);
// the same steps as the page's own data center check
await ev(`(async () => { const wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (fn, ms) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { if (fn()) return true; await wait(100); } return !!fn(); };
  closePanel(); goView('system', { t: 1 }); return until(() => cur && cur.view.id === 'system' && cur.video.readyState >= 2 && cur.op > .4, 8000); })()`);
const rows = [];
for (const k of [.02, .2, .5, .8]) {
  const r = await ev(`(async () => { const wait = ms => new Promise(r => setTimeout(r, ms));
    cur.video.currentTime = cur.video.duration * ${k}; await wait(1600);
    const sys = cur.labels.filter(l => !l.lot && !l.ptr && !l.lotsCap), shownL = sys.filter(l => l.a > .6);
    const boxes = shownL.map(l => l.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
    return { k: ${k}, n: sys.length, shown: shownL.length, lap, each: sys.map(l => l.id + ' y' + Math.round(l.y) + ' a' + l.a.toFixed(2)).join(', ') }; })()`);
  rows.push(r);
  const shot = await send('Page.captureScreenshot', { format: 'jpeg', quality: 80 });
  writeFileSync(`${OUT}/dc-${W}x${H}-${Math.round(k * 100)}.jpg`, Buffer.from(shot.data, 'base64'));
}
const pass = rows.every(r => r.n === 5 && r.shown >= 4 && r.lap === 0) && rows.some(r => r.shown === 5);
console.log(`${pass ? 'PASS' : 'FAIL'} data center labels at ${W}x${H}`);
for (const r of rows) console.log(`${Math.round(r.k * 100)}%: ${r.shown} of ${r.n} shown, ${r.lap} overlaps | ${r.each}`);
ws.close();
