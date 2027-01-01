// Takes the user guide's pictures of The City at exactly 1707x987: her real page with every bridge attached (&bridges=1), in a
// private headless Chrome against the look server on 8399 only, with the auditor's stand-in for her server
// (tests\test_city_hookup_harness.mjs: socket, every request to her server, her ear's link and
// boxes answered in the page).
// Purpose: retake the whole guide set the same way each time. Owner: the owner.
// Version 2.1.1, 2026-12-23 (2.1.1: no mic-on picture unless she says LISTENING;
// 2.1.0: saves into his folder's guide by default; 2.0.0: bridges on with the
// stand-in, the whole set; 1.0.0: test mode without bridges, the four card pictures only).
// Nothing here can show her real data: the look server has no socket and none of her data routes, and the stand-in holds only
// made-up tasks, events and chats written below. Every network request is logged and the run stops if one leaves 127.0.0.1:8399.
// Never port 8340. No financial card is opened.
// Usage: node scripts\city\guide-shots\shoot_guide.mjs [outdir] [name ...]   (outdir defaults to <personal folder>\guide\images\city,
//        his full guide, found as util\personal.py finds it (guide_out.js); with no personal folder and no outdir it stops before
//        Chrome starts, never docs\guide, the public one; names, if given, retake only those pictures). Needs the look server on 8399.
import { writeFileSync, mkdirSync } from 'node:fs';
import { spawn } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import { chooseOut, NAME } from './guide_out.js';

let OUT;
try { OUT = chooseOut(process.argv.slice(2)); } catch (e) { console.log('Stopped: ' + e.message); process.exit(2); }
const W = 1707, H = 987, CDP = 9598;
process.env.HOOKUP_PORT = '8399';
process.env.HOOKUP_CDP = String(CDP);
const { newPage, sleep, ORIGIN } = await import('../../../tests/test_city_hookup_harness.mjs');
if (!/^http:\/\/127\.0\.0\.1:8399$/.test(ORIGIN)) { console.log('Refused: only the look server on 8399.'); process.exit(2); }

const ONLYNAMES = process.argv.slice(2).filter(a => NAME.test(a));
const want = n => !ONLYNAMES.length || ONLYNAMES.includes(n);
mkdirSync(OUT, { recursive: true });

// ---------------------------------------------------------------- made-up data for the stand-in (no real person, task or event)
const TASKS = ['Renew drone registration', 'Pick a colour grade for Mill Row', 'Book the Valdoria flight', 'Back up the August footage'];
const day = n => { const d = new Date(); d.setDate(d.getDate() + n); return d; };
const k = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const ev = (id, summary, n, s, e, where) => ({ id, summary, location: where || '', start_date: k(day(n)), end_date: k(day(n)),
  start_time: s || '', end_time: e || '', all_day: !s, editable: false, recurring: false, start_iso: k(day(n)) + (s ? 'T' + s + ':00' : '') });
const EVENTS = [ev('e1', 'Morning walk, Riverside Trail', 0, '08:30', '09:00', 'River Drive'), ev('e2', 'Lunch with Sam', 0, '13:00', '14:00', 'Station Market'),
  ev('e3', 'Dentist', 1, '09:00', '09:30', 'Garden Square'), ev('e4', 'Drone registration due', 2), ev('e5', 'Haircut', 3, '11:00', '11:30'),
  ev('e6', 'Hockey game', 4, '19:30', '22:00', 'On TV'), ev('e7', 'Shoot Mill Row', 5, '06:30', '08:00'), ev('e8', 'Gym', -1, '18:00', '19:00'),
  ev('e9', 'Flight planning, Old Harbor', 2, '14:00', '15:00'), ev('e10', 'Dinner in Old Town', 9, '19:00', '21:00')];
const CHATS = [['Sam Rivera', 'Still on for lunch tomorrow?'], ['Mariana', 'Good morning! The apartment is ready for your dates.'],
  ['Dave', 'Saturday looks calm for flying.'], ['Laura', 'The prints came out great.'], ['Kevin', 'Herons at 2015 tonight. Coming over?']];
const CFG = { tasks: TASKS, routes: { 'GET /api/calendar/month': { body: { ok: true, google: 'off', events: EVENTS } } } };
const BASE = 'test=1&bridges=1&hookuponly=1&only=T9&nodrift=1';

// ---------------------------------------------------------------- a private headless Chrome at 1707x987 (own profile, never his)
const prof = path.join(os.tmpdir(), 'khadijah-guide-shots-profile');
const switches = ['--headless=new', `--remote-debugging-port=${CDP}`, `--user-data-dir=${prof}`,
  '--no-first-run', '--no-default-browser-check', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream',
  '--use-fake-device-for-media-stream', '--mute-audio', '--hide-scrollbars',
  // nothing but this computer is reached: every other name has no address
  '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1',
  `--window-size=${W},${H}`];
// without this one the page's microphone would be the laptop's own
if (!switches.includes('--use-fake-device-for-media-stream')) {
  throw new Error('Chrome not started: no fake microphone');
}
const ch = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',
  [...switches, 'about:blank'], { stdio: 'ignore' });
for (let i = 0; i < 150; i++) { try { await fetch(`http://127.0.0.1:${CDP}/json/version`); break; } catch { await sleep(200); } }

const p = await newPage();
await p.init();
const NET = new Set(), BAD = [];
await p.send('Network.enable');
p.on('Network.requestWillBeSent', e => {
  const u = e.request.url; if (/^(data|blob|about):/.test(u)) return;
  const host = new URL(u).host; NET.add(host);
  if (host !== '127.0.0.1:8399') BAD.push(u);
});

async function open(q, { cfg = CFG } = {}) {
  await p.open(`${BASE}&notitle=1&${q}`, { cfg, w: W, h: H });
  await p.until('window.__test && window.__test.done', 30000);
  await p.eval(`(() => { const s = document.createElement('style'); s.textContent = '#testbox{display:none!important}'; document.head.appendChild(s); return 1; })()`);
  await p.until('window.__state && __state().view === "home" && __state().rs >= 3 && __state().op > .97', 20000);
  await sleep(2500); // footage settles
}
const box = async sels => p.eval(`(() => { let a = null; for (const s of ${JSON.stringify(sels)}) { const e = document.querySelector(s); if (!e) continue; const r = e.getBoundingClientRect();
  if (r.width < 1) continue; a = a ? { l: Math.min(a.l, r.left), t: Math.min(a.t, r.top), r: Math.max(a.r, r.right), b: Math.max(a.b, r.bottom) } : { l: r.left, t: r.top, r: r.right, b: r.bottom }; } return a; })()`);
async function shot(name, sels, m = 12) {
  if (!want(name)) return;
  if (BAD.length) throw new Error('a request left the look server: ' + BAD.join(' '));
  const prm = { format: 'jpeg', quality: 85 };
  if (sels) {
    const a = await box(sels); if (!a) throw new Error('nothing to crop for ' + name);
    const x = Math.max(0, Math.floor(a.l - m)), y = Math.max(0, Math.floor(a.t - m));
    prm.clip = { x, y, width: Math.min(W, Math.ceil(a.r + m)) - x, height: Math.min(H, Math.ceil(a.b + m)) - y, scale: 1 };
  }
  const buf = Buffer.from((await p.send('Page.captureScreenshot', prm)).data, 'base64');
  writeFileSync(path.join(OUT, name + '.jpg'), buf);
  const st = await p.eval(`JSON.stringify({ view: __state().view, clip: __state().clip, op: +__state().op.toFixed(2), word: document.getElementById('pillState').textContent,
    micOff: !!document.getElementById('micOff') && __her.vis('#micOff'), events: (document.getElementById('events') || {}).innerText, sample: document.querySelectorAll('.sample').length && [...document.querySelectorAll('.sample')].filter(e => __her.vis(e)).length })`);
  console.log(name, Math.round(buf.length / 1024) + ' KB', st);
}
const any = (...n) => n.some(want);
// Two close-ups that sit far apart on the screen (the pill at the top right, the event line at the lower left), side by side in
// one picture with a dark gap between them, put together in the page's own canvas.
async function shotPair(name, selsA, selsB, m = 12) {
  if (!want(name)) return;
  if (BAD.length) throw new Error('a request left the look server: ' + BAD.join(' '));
  const grab = async sels => { const a = await box(sels); const x = Math.max(0, Math.floor(a.l - m)), y = Math.max(0, Math.floor(a.t - m));
    const clip = { x, y, width: Math.min(W, Math.ceil(a.r + m)) - x, height: Math.min(H, Math.ceil(a.b + m)) - y, scale: 1 };
    return (await p.send('Page.captureScreenshot', { format: 'png', clip })).data; };
  const [A, B] = [await grab(selsA), await grab(selsB)];
  const b64 = await p.eval(`(async () => { const ld = s => new Promise(r => { const i = new Image(); i.onload = () => r(i); i.src = 'data:image/png;base64,' + s; });
    const a = await ld(${JSON.stringify(A)}), b = await ld(${JSON.stringify(B)}), gap = 24, c = document.createElement('canvas');
    c.width = a.width + gap + b.width; c.height = Math.max(a.height, b.height); const g = c.getContext('2d'); g.fillStyle = '#0b0d12'; g.fillRect(0, 0, c.width, c.height);
    g.drawImage(a, 0, (c.height - a.height) / 2); g.drawImage(b, a.width + gap, (c.height - b.height) / 2); return c.toDataURL('image/jpeg', .85).split(',')[1]; })()`);
  const buf = Buffer.from(b64, 'base64');
  writeFileSync(path.join(OUT, name + '.jpg'), buf);
  console.log(name, Math.round(buf.length / 1024) + ' KB', await p.eval(`document.getElementById('pillState').textContent + ' | ' + (document.getElementById('events') || {}).innerText`));
}

try {
  for (const [hour, tag] of [[12, 'day'], [22, 'night']]) {
    if (!any(`screen-${tag}-mic-off`, `screen-${tag}-mic-on`, 'piece-pill-mic-off', 'piece-restart-and-stop', 'piece-the-box-mic-on', 'piece-pill-listening-and-event-line')) continue;
    await open(`hour=${hour}&t=6`);
    await shot(`screen-${tag}-mic-off`);
    if (hour === 12) { await shot('piece-pill-mic-off', ['#pill']); await shot('piece-restart-and-stop', ['#restartBtn', '#stopBtn']); }
    await p.click('#mic');
    const word = "document.getElementById('pillState').textContent";
    const listens = await p.until(`${word} === 'LISTENING'`, 10000);
    if (!listens) throw new Error('she never said LISTENING: no mic-on picture taken');
    await sleep(1500);
    await shot(`screen-${tag}-mic-on`);
    if (hour === 12) { await shot('piece-the-box-mic-on', ['#bar']); await shotPair('piece-pill-listening-and-event-line', ['#pill'], ['#events']); }
  }
  if (any('piece-pill-thinking', 'screen-her-reply', 'piece-event-line')) {
    await open('hour=12&t=6');
    const id = await p.ask('What time is it?');
    await p.until(`document.getElementById('pillState').textContent === 'THINKING'`, 4000); await sleep(800);
    await shot('piece-pill-thinking', ['#pill']);
    const hhmm = await p.eval(`(d => String(d.getHours()).padStart(2, '0') + String(d.getMinutes()).padStart(2, '0'))(new Date())`);
    await p.eval(`__her.push({ type: 'response', id: ${id}, text: 'It is ${hhmm}.', audio: __her.wav(5), more: false })`);
    await p.until(`document.getElementById('pillState').textContent === 'TALKING'`, 5000); await sleep(1200);
    await shot('screen-her-reply');
    await shot('piece-event-line', ['#events']);
  }
  if (any('screen-card-open', 'city-tasks-card', 'city-calendar-card', 'city-whatsapp-card')) {
    for (const [name, tool] of [['city-tasks-card', 'tasks'], ['city-calendar-card', 'calendar'], ['city-whatsapp-card', 'whatsapp']]) {
      if (!any(name, ...(tool === 'calendar' ? ['screen-card-open'] : []))) continue;
      await open('hour=12&t=6');
      if (tool === 'whatsapp') { for (const [i, [from, text]] of CHATS.entries()) { await p.push({ type: 'wa_message', chatId: `1555000000${i}@c.us`, from, text }); await sleep(150); } }
      await p.eval(`TOOLS[${JSON.stringify(tool)}](); 1`);
      await p.until(`document.getElementById('panel').classList.contains('open')`, 6000); await sleep(2500);
      if (tool === 'calendar') await shot('screen-card-open');
      await shot(name, ['#panel'], 6);
    }
  }
  if (want('screen-restart-box')) {
    await open('hour=12&t=6');
    await p.click('#restartBtn'); await sleep(1200);
    await shot('screen-restart-box');
  }
  if (want('screen-after-restart')) {
    // the page her start script opens again: the start-up wait (her server not ready yet) with the opening title
    // (no test=1 here: City's T9 check clicks the title away, and this picture is of the title holding while she starts)
    await p.open('bridges=1&nodrift=1&hour=22&t=6', { cfg: Object.assign({}, CFG, { ready: false }), w: W, h: H, waitLive: false });
    await p.until(`+getComputedStyle(document.getElementById('title')).opacity > .97 && __state().rs >= 3 && __state().op > .97`, 15000);
    await sleep(800);
    await shot('screen-after-restart');
  }
  console.log('hosts reached:', [...NET].join(', '), '| outside 8399:', BAD.length);
} finally { await p.close(); ch.kill(); }
