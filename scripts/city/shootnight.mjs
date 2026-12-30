// Screenshots of the five night views in the running private headless Chrome (port 9555). Usage: W=1707 H=987 node shootnight.mjs <outdir>
import { writeFileSync, mkdirSync } from 'node:fs';
const PORT = 9555, sleep = ms => new Promise(r => setTimeout(r, ms)), out = process.argv[2]; mkdirSync(out, { recursive: true });
const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const W = +process.env.W, H = +process.env.H;
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: 'http://127.0.0.1:8340/city/home/?nodrift=1' }); await sleep(6000);
await send('Runtime.evaluate', { expression: "grade.live=false;grade.hour=22;grade.u=uNow();grade.snap=true;grade.snapNat=true;" });
for (const v of ['system', 'personal', 'claude', 'google', 'drone']) {
  await send('Runtime.evaluate', { expression: `closePanel();goView('${v}',{t:1});` });
  for (const k of ['a', 'b']) { await sleep(k === 'a' ? 7000 : 4500);
    const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 80 });
    writeFileSync(`${out}/${v}-${W}-${k}.jpg`, Buffer.from(r.data, 'base64')); }
}
ws.close();
