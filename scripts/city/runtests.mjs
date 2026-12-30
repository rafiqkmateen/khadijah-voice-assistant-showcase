// Runs the City's built-in tests (?test=1) in the private headless Chrome on port 9555 and prints the results.
const PORT = 9555, URL = process.argv[2] || 'http://127.0.0.1:8340/city/home/?test=1&nodrift=1';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: +(process.env.W || 1600), height: +(process.env.H || 900), deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL });
const t0 = Date.now(); let T = null;
while (Date.now() - t0 < 1500000) {
  await sleep(3000);
  const r = await send('Runtime.evaluate', { expression: 'JSON.stringify(window.__test || null)', returnByValue: true });
  T = JSON.parse(r.result.value); if (T && T.done) break;
}
const R = T ? T.results : [];
console.log(`done=${T && T.done} passed=${R.filter(r => r.pass).length} of ${R.length}`);
for (const r of R) if (!r.pass) console.log('FAIL', r.t, '|', r.detail);
for (const r of R) if (r.t.includes('real pointer')) console.log(r.pass ? 'pass' : 'FAIL', r.t, '|', r.detail);
ws.close();
