// Takes real-time screenshots of the City page in a private headless Chrome (own temporary profile; his Chrome is not touched).
// Usage: node shoot.mjs <outdir> name1=queryString1 name2=queryString2 ...   (each shot waits WAIT ms after load)
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
const CH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const [, , out, ...shots] = process.argv;
const WAIT = +(process.env.WAIT || 7000);
const PORT = +(process.env.CDP || 9556);
mkdirSync(out, { recursive: true });
// A headless Chrome already listening on PORT is reused (started by hand with its own --user-data-dir); otherwise one is started.
const ch = process.env.NOSPAWN ? { kill() { } } : spawn(CH, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${process.cwd()}\\chprof-hookup`, '--autoplay-policy=no-user-gesture-required',
  '--hide-scrollbars', '--window-size=1600,900', '--mute-audio', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws, id = 0; const pending = new Map();
async function connect() {
  for (let i = 0; i < 150; i++) {
    try { const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); const p = l.find(t => t.type === 'page'); if (p) return p.webSocketDebuggerUrl; } catch { }
    await sleep(200);
  }
  throw new Error('no chrome');
}
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
try {
  ws = new WebSocket(await connect());
  await new Promise(r => ws.onopen = r);
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result || m.error); pending.delete(m.id); } };
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: +(process.env.W || 1600), height: +(process.env.H || 900), deviceScaleFactor: 1, mobile: false });
  for (const s of shots) {
    const [name, q] = s.split('=', 2).length === 2 ? [s.slice(0, s.indexOf('=')), s.slice(s.indexOf('=') + 1)] : [s, ''];
    const [qs, js] = q.split('||');
    await send('Page.navigate', { url: 'http://127.0.0.1:' + (process.env.PORTSRV || 8399) + '/' + (process.env.COPY || 'city/home') + '/?' + qs });
    await sleep(WAIT);
    if (js) { await send('Runtime.evaluate', { expression: js, awaitPromise: true }); await sleep(+(process.env.AFTER || 2500)); }
    const st = await send('Runtime.evaluate', { expression: 'JSON.stringify(window.__state && window.__state())', returnByValue: true });
    const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 86 });
    writeFileSync(`${out}/${name}.jpg`, Buffer.from(r.data, 'base64'));
    console.log(name, st && st.result && st.result.value);
  }
} finally { try { ws && ws.close(); } catch { } ch.kill(); }
