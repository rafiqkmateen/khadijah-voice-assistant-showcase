// Opens one URL in the private headless Chrome on port 9555 at a given size, waits, prints console errors and one expression.
// Usage: node probe.mjs <url> <width> <height> <wait ms> "<js expression>"
const [, , URL, w, h, waitMs, expr] = process.argv;
const PORT = 9555, sleep = ms => new Promise(r => setTimeout(r, ms));
const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(), errs = [];
ws.onmessage = e => { const m = JSON.parse(e.data);
  if (m.method === 'Runtime.exceptionThrown') errs.push('exception: ' + m.params.exceptionDetails.exception?.description?.split('\n')[0]);
  if (m.method === 'Runtime.consoleAPICalled' && /error|warn/.test(m.params.type)) errs.push(m.params.type + ': ' + m.params.args.map(a => a.value ?? a.description).join(' '));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errs.push('log: ' + m.params.entry.text + ' ' + (m.params.entry.url || ''));
  if (pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Runtime.enable'); await send('Log.enable');
await send('Emulation.setDeviceMetricsOverride', { width: +w, height: +h, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL });
await sleep(+waitMs);
const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
console.log('errors:', errs.length ? '\n  ' + errs.join('\n  ') : 'none');
console.log('result:', JSON.stringify(r.result.value ?? r.result.description));
ws.close();
