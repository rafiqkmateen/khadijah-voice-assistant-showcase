// Says which clip each view plays at a given hour and whether its picture is moving (two readings 2 seconds apart).
// Usage: W=1707 H=987 RUNS=home:12,home:17,home:22,system:12,claude:12 node clipcheck.mjs   (server on 8781, Chrome debug port 9555)
const W = +process.env.W, H = +process.env.H;
const runs = (process.env.RUNS || 'home:12').split(',');
const l = await (await fetch('http://127.0.0.1:9555/json/list')).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const q = "cur.c.clip + ' t=' + cur.video.currentTime.toFixed(2) + ' of ' + cur.video.duration.toFixed(2) + ' ready=' + cur.video.readyState + ' op=' + (+cur.op).toFixed(2)";
for (const run of runs) {
  const [v, h] = run.split(':');
  await send('Page.navigate', { url: `http://127.0.0.1:8340/city/home/?view=${v}&hour=${h}&notitle=1&nodrift=1` });
  await new Promise(r => setTimeout(r, 3500));
  const a = (await send('Runtime.evaluate', { expression: q, returnByValue: true })).result.value;
  await new Promise(r => setTimeout(r, 2000));
  const b = (await send('Runtime.evaluate', { expression: q, returnByValue: true })).result.value;
  console.log(`${W}x${H} ${v}@${h}: ${a}  ->  ${b}`);
}
ws.close();
