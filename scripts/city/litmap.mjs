// Maps how lit the real night picture is under every spot of the open pane, over the whole loop, for the five night views.
// Usage: W=1707 H=987 node litmap.mjs > litmap-<W>x<H>.json   (private headless Chrome on port 9555, page server on 8781)
// For each view it plays the night clip and, at 16 moments 0.8 s apart, reads a 24 px patch of the real video frame on a 24 px grid
// of screen positions; it keeps the darkest patch seen at each position. tools\pickspots.mjs turns that into tag spots.
const PORT = 9555, sleep = ms => new Promise(r => setTimeout(r, ms));
const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const ws = new WebSocket(l.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const W = +(process.env.W || 1707), H = +(process.env.H || 987);
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: 'http://127.0.0.1:8340/city/home/?nodrift=1&nospots=1' });
await sleep(6000);
const expr = `(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (fn, ms) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { if (fn()) return true; await wait(100); } return !!fn(); };
  const out = {}, PATCH = 24, STEP = 24, MOM = 16;
  const cv = document.createElement('canvas'); cv.width = PATCH; cv.height = PATCH; const cg = cv.getContext('2d', { willReadFrequently: true });
  grade.live = false; grade.hour = 22; grade.u = uNow(); grade.snap = true; grade.snapNat = true;
  for (const vid of ['system', 'personal', 'claude', 'drone']) {
    closePanel(); goView(vid, { t: 1 });
    await until(() => cur && cur.view.id === vid && /-night$/.test(cur.c.clip) && cur.op > .99 && cur.video.readyState >= 3, 12000); await wait(1500);
    const menuR = document.getElementById('menu').getBoundingClientRect().right, bar = document.getElementById('bar').getBoundingClientRect();
    const aL = Math.max(menuR + 34, 270);
    const xs = [], ys = [];
    for (let x = aL; x <= innerWidth - 470; x += STEP) xs.push(x);
    for (let y = 132; y <= innerHeight - 130; y += STEP) ys.push(y);
    const mn = ys.map(() => xs.map(() => 1e9)), cnt = ys.map(() => xs.map(() => 0)), sm = ys.map(() => xs.map(() => 0));
    const full = document.createElement('canvas'); full.width = innerWidth; full.height = innerHeight; const fg = full.getContext('2d', { willReadFrequently: true });
    for (let m = 0; m < MOM; m++) {
      const M = cur.M, v = cur.video; fg.clearRect(0, 0, full.width, full.height);
      fg.drawImage(v, 0, 0, v.videoWidth, v.videoHeight, M.tx, M.ty, v.videoWidth * M.s, v.videoHeight * M.s);
      const d = fg.getImageData(0, 0, full.width, full.height).data, Wd = full.width;
      ys.forEach((y, j) => xs.forEach((x, i) => { let s = 0, n = 0;
        for (let yy = Math.round(y - PATCH / 2); yy < Math.round(y + PATCH / 2); yy += 2) for (let xx = Math.round(x - PATCH / 2); xx < Math.round(x + PATCH / 2); xx += 2) { const k = (yy * Wd + xx) * 4; s += .299 * d[k] + .587 * d[k + 1] + .114 * d[k + 2]; n++; }
        const a = s / n; mn[j][i] = Math.min(mn[j][i], a); sm[j][i] += a; if (a >= 48) cnt[j][i]++; }));
      await wait(Math.max(700, 1000 * (cur.video.duration || 12) / MOM));
    }
    out[vid] = { clip: cur.c.clip, aL, menuR, bar: { l: bar.left, r: bar.right, t: bar.top, w: bar.width }, th: cur.labels.find(b => b.fx) && cur.labels.find(b => b.fx).el.querySelector('.tag').offsetHeight, stem: FXSTEM,
      tags: cur.labels.filter(b => b.fx).map(b => b.id), xs, ys, mn: mn.map(r => r.map(v => Math.round(v))), cnt, av: sm.map(r => r.map(v => Math.round(v / MOM))) };
  }
  return JSON.stringify({ W: innerWidth, H: innerHeight, views: out });
})()`;
const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
if (r.exceptionDetails) { console.error(JSON.stringify(r.exceptionDetails).slice(0, 600)); process.exit(1); }
console.log(r.result.value);
ws.close();
