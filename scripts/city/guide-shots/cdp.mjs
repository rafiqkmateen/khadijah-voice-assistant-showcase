// Small CDP helper for the guide shots: a private headless Chrome (own temporary profile, never his Chrome) at exactly 1707x987.
// Purpose: shared by shoot_guide.mjs. Owner: maintainer. Version 1.0.0, 2026-11-16. Never port 8340.
import { spawn } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
export const CH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
export const W = 1707, H = 987;
export const ORIGIN = 'http://localhost:' + (process.env.PORTSRV || 8399);
if (/:8340\b/.test(ORIGIN)) { console.log('Refused: 8340 is her live server.'); process.exit(2); }
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function startChrome(port = +(process.env.CDP || 9597)) {
  const prof = path.join(os.tmpdir(), 'khadijah-guide-shots-profile');
  const ch = spawn(CH, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--autoplay-policy=no-user-gesture-required',
    '--hide-scrollbars', `--window-size=${W},${H}`, '--mute-audio', '--no-first-run', 'about:blank'], { stdio: 'ignore' });
  let wsUrl;
  for (let i = 0; i < 150 && !wsUrl; i++) {
    try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); const p = l.find(t => t.type === 'page'); if (p) wsUrl = p.webSocketDebuggerUrl; } catch { }
    if (!wsUrl) await sleep(200);
  }
  if (!wsUrl) throw new Error('no chrome');
  const ws = new WebSocket(wsUrl); await new Promise(r => ws.onopen = r);
  let id = 0; const pending = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result || m.error); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error('page: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text).split('\n')[0]); return r.result?.value; };
  const until = async (expr, ms = 15000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { try { if (await ev(`!!(${expr})`)) return true; } catch { } await sleep(150); } return false; };
  const shot = async (clip) => { const p = { format: 'jpeg', quality: 85 }; if (clip) p.clip = { ...clip, scale: 1 }; return Buffer.from((await send('Page.captureScreenshot', p)).data, 'base64'); };
  const close = () => { try { ws.close(); } catch { } ch.kill(); };
  return { send, ev, until, shot, close };
}
