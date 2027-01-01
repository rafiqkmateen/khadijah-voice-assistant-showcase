// The City page script, the page's own checks (?test=1): tags, joins, face, hookup and layout, and the check box. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- T50 to T53 (SPEC 1.9.0, the owner 2026-11-13): the tags stay where they are
// Written before the build. Home has no Today band; every tag (Home and every neighborhood but Google) sits on one fixed spot while the
// footage plays, is fully shown, is clear of every fixed part, clear of the other tags, and clickable. In a neighborhood it is also clear of the card
// that opens; on Home no tag is ever under a card because every Home tag goes away while a card is open (T56).
// T73 and T74 (audit fix 2026-11-15): her own card inside The City. T73: in a neighborhood her card stands at the right, clear of every
// tag, of her reply and of every fixed part; a wide card (or the Great Debate) puts the tags away until it closes; on Home her card
// ends clear of her reply. Her card is opened with her own openPanel (a loading line only: nothing is asked of her server). With the
// bridges on her menu bridge marks the open card (body.panelOpen); with them off the check sets the same mark itself.
// T74: a click on a Home tag opens the card in that tag's own neighborhood (a stand-in for her opener records where it was called).
async function joinTests(ok, wait, until, show, homeShown, setHour) {
  if (!['T73', 'T74'].some(wantT)) return;
  const dock = $('card-panel'), opac = e => { let o = 1; for (let q = e; q && q !== document.body; q = q.parentElement) o *= +getComputedStyle(q).opacity; return o; };
  const touch = (a, b, g) => a.left < b.right + g && b.left < a.right + g && a.top < b.bottom + g && b.top < a.bottom + g;
  const herOpen = (title, wide) => { closePanel(); openPanel(title, 'Checking...', null, { wide: !!wide }); document.body.classList.add('panelOpen'); };
  const herClose = () => { closeCard(); if (!panel.classList.contains('open')) document.body.classList.remove('panelOpen'); };
  const replyBox = () => { const rg = document.createRange(); rg.selectNodeContents($('reply')); return rg.getBoundingClientRect(); };
  const fixedClear = d => ['#menu', '#sys', '#pill', '#bar', '#place'].map(q => [q, $(q.slice(1))]).filter(([, e]) => e && opac(e) > .05 && e.getBoundingClientRect().height > 1 && touch(d, e.getBoundingClientRect(), 6)).map(([q]) => q);
  if (wantT('T73')) {
    setHour(12); const bad = [];
    for (const id of ['system', 'research', 'drone']) {
      await show(id); await wait(1800);
      const lbl = nodesOfView(VIEW_OF(id))[0].label;
      herOpen(lbl); reply('Khadijah ' + lbl + ' activated.'); await wait(700);
      const d = dock.getBoundingClientRect();
      for (const t of document.querySelectorAll('#labels .pin .tag')) if (opac(t) > .5 && touch(t.getBoundingClientRect(), d, 6)) bad.push(`${id}: ${t.textContent.trim().slice(0, 22)} under her card`);
      if (touch(replyBox(), d, 6)) bad.push(`${id}: her reply runs into her card (card ends ${Math.round(d.bottom)}, reply from ${Math.round(replyBox().top)})`);
      fixedClear(d).forEach(q => bad.push(`${id}: her card on ${q}`));
      herOpen(lbl, true); await wait(700);
      for (const t of document.querySelectorAll('#labels .pin .tag')) { const r = t.getBoundingClientRect(), h = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
        if (opac(t) > .02 || (h && t.contains(h))) bad.push(`${id}: ${t.textContent.trim().slice(0, 22)} still shown under a wide card`); }
      herClose(); await wait(2200);
      for (const t of document.querySelectorAll('#labels .pin .tag')) if (opac(t) < .95) bad.push(`${id}: ${t.textContent.trim().slice(0, 22)} did not come back ${opac(t).toFixed(2)}`);
    }
    closePanel(); goHome(); await homeShown(); await wait(800);
    herOpen('Khadijah Server'); reply('Khadijah Server Info activated.'); await wait(700);
    { const d = dock.getBoundingClientRect(); if (touch(replyBox(), d, 6)) bad.push(`Home: her reply runs into her card (card ends ${Math.round(d.bottom)}, reply from ${Math.round(replyBox().top)})`);
      fixedClear(d).forEach(q => bad.push(`Home: her card on ${q}`)); }
    herClose(); await wait(300);
    ok(`T73 her card in a neighborhood stands clear of every tag, of her reply and of every fixed part; a wide card puts the tags away until it closes; on Home her card ends clear of her reply (${W}x${H})`, bad.length === 0, [...new Set(bad)].slice(0, 6).join('; ') || 'all clear');
  }
  if (wantT('T74')) {
    const bad = [], got = []; window.shOpenNode = n => got.push([n.id, cur && cur.view.id]);
    for (const id of ['server-info', 'google-news', 'coming-soon', 'philly-sports', 'great-debate']) {
      closePanel(); goHome(); await homeShown(); await wait(600);
      const tag = document.querySelector(`#hpins .hpin[data-node="${id}"] .tag`); if (!tag) { bad.push(id + ' has no Home tag'); continue; }
      const n0 = got.length; tag.click(); await until(() => got.length > n0, 5000);
      const want = VIEW_OF_GROUP(NODES[id].group).id, g = got[got.length - 1];
      if (got.length === n0) bad.push(id + ': her opener was never asked'); else if (g[1] !== want) bad.push(`${id} opened on ${g[1]}, not ${want}`);
    }
    cityUnstub('shOpenNode'); closePanel(); goHome(); await homeShown();
    ok(`T74 a card opened from a Home tag opens in its own neighborhood, never over Home (${W}x${H})`, bad.length === 0, bad.join('; ') || 'all five in their neighborhoods');
  }
}

// The light under a tag's dot: the mean brightness (0 to 255) of a 24 px patch of the screen, read from the film itself at the place the
// dot stands on (filmPoint, parts/tag-spots.js), so place and patch are true for a film of any size. Gives { at, light }, or { at, why }
// when it could not be read. The canvas is cleared first: a draw that does nothing would else leave the last tag's light.
const DOT_PATCH = 24;
function dotReader() {
  const cv = document.createElement('canvas'); cv.width = DOT_PATCH; cv.height = DOT_PATCH; const cg = cv.getContext('2d', { willReadFrequently: true });
  return (lb, video) => {
    const r = lb.el.querySelector('.dot').getBoundingClientRect(), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2, at = [Math.round(x), Math.round(y)];
    const vw = video.videoWidth, vh = video.videoHeight, p = filmPoint(x, y, video.getBoundingClientRect(), vw, vh), side = DOT_PATCH / p.scale, left = p.x - side / 2, top = p.y - side / 2;
    if (!(left >= 0 && top >= 0 && left + side <= vw && top + side <= vh)) return { at, why: 'its dot is off the film' };
    cg.clearRect(0, 0, DOT_PATCH, DOT_PATCH);
    let d; try { cg.drawImage(video, left, top, side, side, 0, 0, DOT_PATCH, DOT_PATCH); d = cg.getImageData(0, 0, DOT_PATCH, DOT_PATCH).data; } catch (e) { return { at, why: 'the film could not be drawn' }; }
    let sum = 0; for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 255) return { at, why: 'the film was not drawn' }; sum += .299 * d[i] + .587 * d[i + 1] + .114 * d[i + 2]; }
    return { at, light: sum / (DOT_PATCH * DOT_PATCH) };
  };
}
// Holds layer L's film still on second t and waits, 10 seconds at most, until that very picture is on the screen (L.mediaTime is the
// second of the picture shown) and the tags have been placed for it. False when it did not land.
async function filmHeldAt(L, t, until) {
  const v = L.video, FRAME = 1 / 24 + .002; // the slowest of the films runs at 24 a second
  v.pause(); v.currentTime = t;
  const landed = await until(() => !v.seeking && v.readyState >= 2 && Math.abs(v.currentTime - t) < .01 && L.mediaTime <= t + .002 && t - L.mediaTime < FRAME, 10000);
  if (landed) for (let i = 0; i < 2; i++) await new Promise(r => requestAnimationFrame(r));
  return landed;
}
async function fixedTagTests(ok, wait, until, show, homeShown, setHour, duskH) {
  // T55 System, Google, Claude, Drone and Personal Core play a night picture of their own at 2200 (SPEC C55)
  if (wantT('T55')) { const cv = document.createElement('canvas'); cv.width = 96; cv.height = 27; const cg = cv.getContext('2d', { willReadFrequently: true });
    const shown = () => { cg.drawImage(cur.video, 0, 0, 96, 27); const d = cg.getImageData(0, 0, 96, 27).data; let s = 0; for (let i = 0; i < d.length; i += 4) s += .299 * d[i] + .587 * d[i + 1] + .114 * d[i + 2]; const m = $('ovMul').style.background.match(/rgb\((\d+), ?(\d+), ?(\d+)\)/); return (s / (d.length / 4)) * (m ? (+m[1] + +m[2] + +m[3]) / 765 : 1); };
    const bad = [], rows = [];
    for (const id of ['system', 'google', 'claude', 'drone', 'personal']) {
      const out = {}; for (const h of [12, 22]) { setHour(h); closePanel(); await show(id); checkClipForHour(); await until(() => cur.c === clipFor(VIEW_OF(id), grade.u) && cur.video.readyState >= 2 && cur.op > .5, 8000); await wait(900); const ls = []; for (const k of [.08, .35, .65, .9]) { cur.video.currentTime = cur.video.duration * k; await wait(800); ls.push(shown()); } const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop(); out[h] = { clip: cur.c.clip, native: !!cur.c.native, luma: ls.reduce((x, y) => x + y) / ls.length, low: Math.min(...ls), dur: cur.video.duration, file }; }  // four moments along the loop, not just its start
      const d = out[12], n = out[22], dark = 1 - n.luma / d.luma;
      if (d.clip !== id || n.clip !== id + '-night' || !n.native || n.file !== `c4k-${id}-night-loop.mp4` || d.file === n.file || dark < .4 || n.luma < 16 || n.low < 10) bad.push(`${id}: ${d.clip} ${d.luma.toFixed(0)} / ${n.clip} ${n.luma.toFixed(0)}, lowest ${n.low.toFixed(0)} (${(dark * 100).toFixed(0)}% darker, ${d.dur.toFixed(2)} s vs ${n.dur.toFixed(2)} s)`);
      rows.push(`${id} ${d.luma.toFixed(0)}>${n.luma.toFixed(0)} (lowest ${n.low.toFixed(0)})`); }
    ok(`T55 each of System, Google, Claude, Drone and Personal Core plays its day clip at 1200 and its own real night clip (c4k-<view>-night-loop.mp4) at 2200, on average at least 40 percent darker and not below 16 of 255, never below 10, sampled at four moments of the loop (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); setHour(12); closePanel(); }
  // T61 the four real night clips are night footage of their own: own file, marked native, own tracks for every tag (SPEC C60, CL-167).
  // Personal Core left this test on 2026-11-15: its night picture is his jersey photo under low lights (C65, checked by T69).
  if (wantT('T61')) { const bad = [], rows = [];
    for (const id of ['system', 'claude', 'google', 'drone']) {
      const v = VIEW_OF(id), nc = v.clips[v.clips.length - 1], dc = v.clips[0], nt = TRACKS[nc.clip], dt = TRACKS[dc.clip];
      if (nc.clip !== id + '-night' || !nc.native) bad.push(id + ' night clip not native');
      if (!nt || nt.file !== `c4k-${id}-night-loop.mp4` || nt.file === (dt && dt.file)) bad.push(id + ' night file ' + (nt && nt.file));
      for (const n of nodesOfView(v)) { const a = nt && nt.pts[n.id], b = dt && dt.pts[n.id]; if (!a) { bad.push(id + ' no night track for ' + n.id); continue; }
        if (b && a.length === b.length && a.every((x, i) => x === b[i])) bad.push(id + ' ' + n.id + ' track is the day track'); }
      rows.push(`${id} ${nt && nt.file}`); }
    ok(`T61 the four real night clips (System, Claude, Google, Drone) are night footage of their own: own file, marked as night footage, and a track of its own for every tag`, bad.length === 0, bad.join('; ') || rows.join(' | ')); }
  // T62 and T63 are retired (2026-12-27): they read only results files taken out of the project on purpose (f74debd7).
  // T64 the night tag that follows the film (Google's) follows its spot smoothly, stay in view and do not travel far (SPEC
  // T64, CL-168). Every other view holds its tags on fixed spots (buildLabels, app.js) and never uses its tracks; the light under each dot is T66's
  if (wantT('T64')) { const bad = [], rows = [];
    for (const id of ['google']) { const t = TRACKS[id + '-night']; if (!t) { bad.push(id + ' no night tracks'); continue; }
      const sc = Math.max(W / t.w, H / t.h), vx0 = (t.w - W / sc) / 2, vy0 = (t.h - H / sc) / 2;
      for (const [aid, p] of Object.entries(t.pts)) { if (aid[0] === '@') continue; let sx = 0, sy = 0, out = 0, n = 0, x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
        for (let i = 0; i < p.length; i += 2) { n++; const x = p[i], y = p[i + 1]; if (x < vx0 || x > t.w - vx0 || y < vy0 || y > t.h - vy0) out++; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
          if (i) { sx = Math.max(sx, Math.abs(x - p[i - 2]) / t.w); sy = Math.max(sy, Math.abs(y - p[i - 1]) / t.h); } }
        const tx = (x1 - x0) / t.w, ty = (y1 - y0) / t.h;
        if (sx > .015 || sy > .015) bad.push(`${id} ${aid} jumps ${(100 * Math.max(sx, sy)).toFixed(1)}%`);
        if (out) bad.push(`${id} ${aid} out of view in ${out} of ${n} frames`);
        if (tx > .12 || ty > .25) bad.push(`${id} ${aid} travels ${(100 * tx).toFixed(0)}% by ${(100 * ty).toFixed(0)}%`);
        rows.push(`${id}/${aid} ${(100 * tx).toFixed(0)}x${(100 * ty).toFixed(0)}`); } }
    ok(`T64 night tags that follow the film (Google): no jump above 1.5 percent between frames, always in view, travel at most 12 by 25 percent (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); }
  // T66 the picture under every tag's dot on screen is lit, in the six night views, through the loop (SPEC T66, CL-169)
  // The film is held still at 48 fixed moments, (m + 0.5) / 48 of its length, the same on every run; the light under each dot (dotReader) must be
  // 48 of 255 or more at 40 of them. Whatever cannot be read is a fail, never a skip: no night film, a film that does not land or is changed
  // meanwhile, a dot off the film, a draw that fails, a tag not measured at every moment. The film's time and playing are put back as found.
  if (wantT('T66')) { const bad = [], rows = [], LIT_MIN = +(Q.get('litmin') || 48), MOMENTS = 48, LIT_NEED = 40, light = dotReader();
    setHour(22);
    for (const id of ['system', 'personal', 'claude', 'google', 'drone', 'research']) {
      const film = VIEW_OF(id).clips.slice(-1)[0]; // the night film is the view's last (clipFor); Market Research's has no -night in its name
      const up = () => cur && cur.view.id === id && cur.c === film && film.native && cur.op > .99 && cur.video.readyState >= 3;
      await show(id); if (await until(up, 10000)) await wait(1500);
      if (!up()) { bad.push(`${id}: its night film never came up`); continue; }
      const L = cur, v = L.video, was = { time: v.currentTime, paused: v.paused }, tags = {}; let stop = '';
      const tagOf = aid => tags[aid] || (tags[aid] = { n: 0, lit: 0, min: Infinity, at: '?', why: '' });
      nodesOfView(VIEW_OF(id)).forEach(n => tagOf(n.id)); // a tag the page never put up is not measured, so it fails
      try {
        for (let m = 0; m < MOMENTS && !stop; m++) {
          const t = v.duration * (m + .5) / MOMENTS, landed = await filmHeldAt(L, t, until);
          if (cur !== L) stop = `the page changed the film at moment ${m + 1} of ${MOMENTS}`; else if (!landed) stop = `the film did not land on ${t.toFixed(2)} s, moment ${m + 1} of ${MOMENTS}`;
          if (!stop) for (const lb of L.labels) { if (lb.ptr || lb.lot || lb.lotsCap) continue;
            const w = tagOf(lb.id); if (!(lb.a > .3)) { w.why = 'not shown'; continue; }
            const r = light(lb, v); w.at = r.at; if (r.why) { w.why = r.why; continue; }
            w.n++; w.min = Math.min(w.min, r.light); if (r.light >= LIT_MIN) w.lit++; } }
      } finally { if (cur === L) { v.currentTime = was.time; if (!was.paused) await v.play().catch(() => {}); } }
      if (stop) bad.push(`${id}: ${stop}`); if (!Object.keys(tags).length) bad.push(id + ' no tag measured');
      for (const [aid, w] of Object.entries(tags)) { const lit = `lit ${w.lit} of ${MOMENTS}, darkest ${w.n ? w.min.toFixed(0) : 'unknown'}`; rows.push(`${id}/${aid} @${w.at} ${lit}`);
        if (stop) continue; if (w.n < MOMENTS) bad.push(`${id}/${aid} measured at ${w.n} of ${MOMENTS} moments: ${w.why || 'no tag on the page'}`); else if (w.lit < LIT_NEED) bad.push(`${id}/${aid} dot at ${w.at}: ${lit} (needs ${LIT_NEED}, limit ${LIT_MIN})`); } }
    ok(`T66 in the six night views (System, Personal Core, AI, Google, Drone, Market Research) the picture under every tag's dot (24 px patch of the film itself, held still) has a mean brightness of at least ${LIT_MIN} of 255 at ${LIT_NEED} or more of ${MOMENTS} fixed moments spread evenly over the film (raw film; the page's own grade shows about 12 percent less) (${W}x${H})`, bad.length === 0, (bad.length ? 'FAILED: ' + bad.join('; ') + ' | all: ' : '') + rows.join(' | ')); }
  // T67 System's night clip on the page (SPEC T67): its own file, 3840 by 1080, and at three moments of the loop the five System tags:
  // all five shown each time, none overlapping, every shown dot on the lit picture
  if (wantT('T67')) { const bad = [], rows = [], light = dotReader(), t = TRACKS['system-night'] || {};
    setHour(22); closePanel(); await show('system'); checkClipForHour(); await until(() => cur && cur.c.clip === 'system-night' && cur.video.readyState >= 3 && cur.op > .99, 10000); await wait(1200);
    const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop();
    if (cur.video.videoWidth !== 3840 || cur.video.videoHeight !== 1080 || t.w !== 3840 || t.h !== 1080 || file !== 'c4k-system-night-loop.mp4') bad.push(`clip ${file} ${cur.video.videoWidth}x${cur.video.videoHeight}`);
    let all5 = false;
    for (const k of [.25, .5, .8]) { if (!await filmHeldAt(cur, cur.video.duration * k, until)) { bad.push(`${Math.round(k * 100)}%: the film did not land`); continue; }
      const sys = cur.labels.filter(l => !l.lot && !l.ptr && !l.lotsCap), sh = sys.filter(l => l.a > .6);
      const boxes = sh.map(l => l.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
      const dark = sh.filter(l => !(light(l, cur.video).light >= 48)).map(l => l.id);
      if (sys.length !== 5 || sh.length < 5 || lap || dark.length) bad.push(`${Math.round(k * 100)}%: ${sh.length} of ${sys.length} shown, ${lap} overlaps, dark under ${dark.join(',') || 'none'}`);
      if (sh.length === 5) all5 = true; rows.push(`${Math.round(k * 100)}% ${sh.length}/${sys.length} shown, ${lap} overlaps`); }
    if (!all5) bad.push('never all five shown at once');
    ok(`T67 System's night clip plays its own file, 3840 by 1080, and at three moments all five tags shown, none overlapping, each dot on the lit picture (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); await cur.video.play().catch(() => {}); setHour(12); closePanel(); }
  // T70 Market Research's night clip on the page (SPEC T70): its own file, marked native, 3840 by 1080, with a place text, and at three
  // moments of the loop all three Market Research tags shown, none overlapping, every dot on the lit picture
  if (wantT('T70')) { const bad = [], rows = [], light = dotReader(), t = TRACKS['research'] || {}, v = VIEW_OF('research'), nc = v.clips[v.clips.length - 1];
    if (nc.clip !== 'research' || !nc.native || !(nc.place + ' ' + nc.sub).trim()) bad.push('text: ' + nc.place + ' / ' + nc.sub);
    setHour(22); closePanel(); await show('research'); checkClipForHour(); await until(() => cur && cur.c.clip === 'research' && cur.video.readyState >= 3 && cur.op > .99, 10000); await wait(1200);
    const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop();
    if (cur.video.videoWidth !== 3840 || cur.video.videoHeight !== 1080 || t.w !== 3840 || t.h !== 1080 || file !== 'c4k-research-night-loop.mp4') bad.push(`clip ${file} ${cur.video.videoWidth}x${cur.video.videoHeight}`);
    for (const k of [.2, .5, .8]) { if (!await filmHeldAt(cur, cur.video.duration * k, until)) { bad.push(`${Math.round(k * 100)}%: the film did not land`); continue; }
      const tg = cur.labels.filter(q => !q.lot && !q.ptr && !q.lotsCap), sh = tg.filter(q => q.a > .6);
      const boxes = sh.map(q => q.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
      const dark = sh.filter(q => !(light(q, cur.video).light >= 48)).map(q => q.id);
      if (tg.length !== 3 || sh.length !== 3 || lap || dark.length) bad.push(`${Math.round(k * 100)}%: ${sh.length} of ${tg.length} shown, ${lap} overlaps, dark under ${dark.join(',') || 'none'}`);
      rows.push(`${Math.round(k * 100)}% ${sh.length}/${tg.length} shown, ${lap} overlaps`); }
    ok(`T70 Market Research's night clip plays its own file, marked as night footage, 3840 by 1080, with a place text, and at three moments all three tags shown, none overlapping, each dot on the lit picture (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); await cur.video.play().catch(() => {}); setHour(12); closePanel(); }
  // T71 Drone's day clip (his San Andres flight) on the page (SPEC T71): its own file, a dissolve of at most 2 frames where it starts over, and
  // at three moments both Drone tags shown, not overlapping
  if (wantT('T71')) { const bad = [], rows = [], t = TRACKS['drone'] || {};
    if (!(t.xf <= 2)) bad.push('dissolve where it starts over ' + t.xf + ' frames'); // 2 mixed frames, the stated exception of SPEC T41
    setHour(12); closePanel(); await show('drone'); checkClipForHour(); await until(() => cur && cur.c.clip === 'drone' && cur.video.readyState >= 3 && cur.op > .99, 10000); await wait(1200);
    const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop(); if (file !== 'c4k-drone-day-loop.mp4') bad.push('clip ' + file);
    for (const k of [.2, .5, .8]) { cur.video.currentTime = cur.video.duration * k; await wait(1600);
      const tg = cur.labels.filter(q => !q.lot && !q.ptr && !q.lotsCap), sh = tg.filter(q => q.a > .6);
      const boxes = sh.map(q => q.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
      if (sh.length !== tg.length || !tg.length || lap) bad.push(`${Math.round(k * 100)}%: ${sh.length} of ${tg.length} shown, ${lap} overlaps`);
      rows.push(`${Math.round(k * 100)}% ${sh.length}/${tg.length} shown, ${lap} overlaps`); }
    ok(`T71 Drone's day clip plays its own file, starts over with a dissolve of at most 2 frames (the stated exception of T41), and at three moments every Drone tag shown, none overlapping (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); closePanel(); }
  // T72 Drone's night clip on the page (SPEC T72): its own file at its listed size (FILM_SIZES), and at three moments both Drone tags shown and none overlapping.
  // The tags sit at fixed spots like every other night loop; the dot may be over dark sky for part of the loop (the label's own dark glass keeps it readable), so dark under a dot is only reported.
  if (wantT('T72')) { const bad = [], rows = [], light = dotReader(), want = FILM_SIZES['drone-night'];
    setHour(22); closePanel(); await show('drone'); checkClipForHour(); await until(() => cur && cur.c.clip === 'drone-night' && cur.video.readyState >= 3 && cur.op > .99, 10000); await wait(1200);
    const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop();
    if (cur.video.videoWidth !== want[0] || cur.video.videoHeight !== want[1] || file !== 'c4k-drone-night-loop.mp4') bad.push(`clip ${file} ${cur.video.videoWidth}x${cur.video.videoHeight}, listed ${want.join('x')}`);
    for (const k of [.25, .5, .8]) { cur.video.currentTime = cur.video.duration * k; await wait(1600);
      const tg = cur.labels.filter(q => !q.lot && !q.ptr && !q.lotsCap), sh = tg.filter(q => q.a > .6);
      const boxes = sh.map(q => q.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
      const dark = sh.filter(q => !(light(q, cur.video).light >= 48)).map(q => q.id);
      if (tg.length !== 2 || sh.length !== 2 || lap) bad.push(`${Math.round(k * 100)}%: ${sh.length} of ${tg.length} shown, ${lap} overlaps, dark under ${dark.join(',') || 'none'}`);
      rows.push(`${Math.round(k * 100)}% ${sh.length}/${tg.length} shown, ${lap} overlaps, dark under ${dark.join(',') || 'none'}`); }
    ok(`T72 Drone's night clip plays its own file at its listed size (${want.join(' by ')}), and at three moments both tags shown and none overlapping (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); setHour(12); closePanel(); }
  // T57 Financial Engines and Market Research play a day clip of their own at 1200 and their real night clip at 2200 (SPEC C57)
  if (wantT('T57')) { const cv = document.createElement('canvas'); cv.width = 96; cv.height = 27; const cg = cv.getContext('2d', { willReadFrequently: true });
    const shown = () => { cg.drawImage(cur.video, 0, 0, 96, 27); const d = cg.getImageData(0, 0, 96, 27).data; let s = 0; for (let i = 0; i < d.length; i += 4) s += .299 * d[i] + .587 * d[i + 1] + .114 * d[i + 2]; const m = $('ovMul').style.background.match(/rgb\((\d+), ?(\d+), ?(\d+)\)/); return (s / (d.length / 4)) * (m ? (+m[1] + +m[2] + +m[3]) / 765 : 1); };
    const bad = [], rows = [];
    for (const id of ['financial', 'research']) {
      const out = {}; for (const h of [12, duskH, 22]) { setHour(h); closePanel(); await show(id); checkClipForHour(); await until(() => cur.c === clipFor(VIEW_OF(id), grade.u) && cur.video.readyState >= 2 && cur.op > .5, 8000); await wait(900); const ls = []; for (const k of [.08, .35, .65, .9]) { cur.video.currentTime = cur.video.duration * k; await wait(800); ls.push(shown()); }
        const file = (cur.video.currentSrc || cur.video.src || '').split('/').pop();  // the file really playing, not just the clip's name
        const miss = nodesOfView(VIEW_OF(id)).filter(n => { const a = cur.tr.pts[n.id]; if (!a) return true; let on = 0, tot = 0; for (let i = 0; i < a.length; i += 2) { tot++; if (a[i] >= 0) on++; } return on / tot < .9; }).map(n => n.id);  // every dot has a track that is on screen for at least 90 percent of the loop
        out[h] = { clip: cur.c.clip, native: !!cur.c.native, luma: ls.reduce((x, y) => x + y) / ls.length, low: Math.min(...ls), dur: cur.video.duration, miss, file }; }  // four moments along the loop, not just its start
      const d = out[12], s = out[duskH], n = out[22], dark = 1 - n.luma / d.luma;
      if (s.clip !== id + '-day' || s.native || s.file !== `c4k-${id}-day-loop.mp4` || d.file !== `c4k-${id}-day-loop.mp4` || n.file !== `c4k-${id}-night-loop.mp4` || !n.native || d.clip !== id + '-day' || d.native || n.clip !== id || d.luma < 50 || dark < .4 || d.miss.length || n.miss.length) bad.push(`${id}: ${d.clip}${d.native ? ' native' : ''} ${d.luma.toFixed(0)} / ${n.clip} ${n.luma.toFixed(0)} (${(dark * 100).toFixed(0)}% darker), dots missing day [${d.miss}] night [${n.miss}]`);
      rows.push(`${id} ${d.clip} ${d.luma.toFixed(0)} > ${n.clip} ${n.luma.toFixed(0)} (${(dark * 100).toFixed(0)}% darker, ${d.dur.toFixed(1)} s and ${n.dur.toFixed(1)} s)`); }
    ok(`T57 Financial Engines and Market Research play their own day clip at 1200 and at sunset (the right file, not marked as night footage, mean brightness at least 50 of 255 at 1200) and their real night clip at 2200 (the right file), left as it was, the night on average at least 40 percent darker, sampled at four moments of each loop, and every tag's dot has a track on screen for at least 90 percent of both loops (${W}x${H})`, bad.length === 0, bad.join('; ') || rows.join(' | ')); setHour(12); closePanel(); }
  // T60 the clock moving from day to night (or back) dissolves slowly, over several seconds, and the real night clips of Financial Engines and Market Research carry no day-style night tint (the owner 2026-11-14)
  if (wantT('T60')) { const bad = [];
    for (const id of ['financial', 'research', 'cartagena']) { setHour(12); closePanel(); await show(id); await until(() => cur.video.readyState >= 2 && cur.op > .5, 8000); setHour(22); grade.snap = true; checkClipForHour();
      if (!cur.slow || !cur.view.clips.find(c => c === cur.c).native) bad.push(id + (cur.slow ? '' : ' fades fast') + (cur.c.native ? '' : ' night not native')); }
    ok('T60 the clock dissolve from day to night is slow and lands on a real night clip marked as night footage (Financial Engines, Market Research, City)', bad.length === 0, bad.join('; ') || 'all three'); setHour(12); closePanel(); }
  if (!['T50', 'T51', 'T52', 'T53', 'T54', 'T56'].some(wantT)) return;
  const bx = r => ({ l: r.left, r: r.right, t: r.top, b: r.bottom });
  const near = (a, b, g) => a.l < b.r + g && b.l < a.r + g && a.t < b.b + g && b.t < a.b + g;
  const opac = e => { let o = 1; for (let q = e; q && q !== document.body; q = q.parentElement) o *= +getComputedStyle(q).opacity; return o; };
  const parts = () => { fixedCache.t = -1e9; return fixedBoxes().filter(b => b.sel !== '#panel').map(b => ({ sel: b.sel, ...bx(b.r) })); };
  const cardBox = () => ({ sel: 'the card that opens', l: W - 28 - 400 - 12, r: W, t: 100, b: H - 150 });
  // sample the tags 3 times, 2.2 seconds apart, while the footage plays
  const sample = async q => { const out = []; for (let i = 0; i < 3; i++) { out.push([...document.querySelectorAll(q)].map(e => ({ e, r: bx(e.getBoundingClientRect()) }))); if (i < 2) await wait(2200); } return out; };
  const judge = (smp, want, withCard) => {
    const bad = [], first = smp[0], P = parts(), C = cardBox();
    if (first.length !== want) bad.push(`${first.length} tags, want ${want}`);
    smp.forEach((one, k) => one.forEach((t, i) => { const f = first[i]; if (!f) return;
      if (Math.abs(t.r.l - f.r.l) > 1 || Math.abs(t.r.t - f.r.t) > 1) bad.push(`${t.e.textContent.trim().slice(0, 20)} moved`); }));
    first.forEach((t, i) => { const nm = t.e.textContent.trim().slice(0, 22);
      if (t.r.l < 8 || t.r.t < 8 || t.r.r > W - 8 || t.r.b > H - 8) bad.push(nm + ' off the screen');
      const pb = P.find(p => near(t.r, p, 2)); if (pb) bad.push(nm + ' under ' + pb.sel);
      if (withCard && near(t.r, C, 2)) bad.push(nm + ' under the card');
      if (opac(t.e) < .95) bad.push(nm + ' faded ' + opac(t.e).toFixed(2));
      first.forEach((o, j) => { if (j > i && near(t.r, o.r, 2)) bad.push(nm + ' over ' + o.e.textContent.trim().slice(0, 22)); });
      const hit = document.elementFromPoint((t.r.l + t.r.r) / 2, (t.r.t + t.r.b) / 2); if (!hit || !t.e.contains(hit)) bad.push(nm + ' not clickable'); });
    return [...new Set(bad)];
  };
  // T50 Home has no Today band
  closePanel(); setHour(12); goHome(); await homeShown(); await wait(800);
  ok('T50 Home has no Today band', !document.getElementById('today') && !document.querySelector('.homeOnly .h'), document.getElementById('today') ? 'still there' : 'gone');
  // T51 Home: every node's tag stays on its spot, fully shown, clear of everything, clickable
  for (const hr of [12, 22]) {
    closePanel(); setHour(hr); goHome(); await homeShown(); await wait(1600);
    const want = GRAPH.nodes.filter(n => n.type !== 'tbu').length;
    const bad = judge(await sample('#hpins .hpin .tag'), want, false);
    ok(`T51 Home at ${hr}00: ${want} tags stay on their spots, whole, clear of every fixed part and of each other, clickable (${W}x${H})`, bad.length === 0, bad.slice(0, 6).join('; ') || 'all steady');
  }
  // T56 (CL-159) Home: no tag is ever under a card, because every Home tag goes away while any card is open and comes back when it closes
  { const bad = [], tags = () => [...document.querySelectorAll('#hpins .hpin .tag')], nTags = GRAPH.nodes.filter(n => n.type !== 'tbu').length; // 23 since Khadijah's GitHub (CL-211)
    for (const [nm, open] of [['Calendar', () => TOOLS.calendar()], ['Tasks', () => TOOLS.tasks()], ['WhatsApp', () => TOOLS.whatsapp()]]) {
      closePanel(); setHour(12); goHome(); await homeShown(); await wait(800); open(); await until(() => panel.classList.contains('open'), 3000); await wait(1400);
      for (const t of tags()) { const r = t.getBoundingClientRect(), h = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
        if (opac(t) > .02) bad.push(`${nm}: ${t.textContent.trim().slice(0, 18)} still shown ${opac(t).toFixed(2)}`);
        if (h && t.contains(h)) bad.push(`${nm}: ${t.textContent.trim().slice(0, 18)} still catches clicks`); }
      closePanel(); await wait(1600);
      for (const t of tags()) if (opac(t) < .95) bad.push(`${nm}: ${t.textContent.trim().slice(0, 18)} did not come back ${opac(t).toFixed(2)}`); }
    ok(`T56 on Home, while Calendar, Tasks or WhatsApp is open every one of the ${nTags} tags is gone and catches no click, and all ${nTags} are back when it closes (${W}x${H})`, bad.length === 0 && tags().length === nTags, [...new Set(bad)].slice(0, 6).join('; ') || 'all gone while open, all back after'); }
  // T52 every neighborhood but Google: the tags are fixed too, and stay out of the card's way
  for (const v of VIEWS.filter(v => v.id !== 'google' && v.id !== 'personal')) { // Personal Core's one tag is pinned on a jersey (C52, C65; T69 checks it)
    for (const hr of [12, 22]) {
      closePanel(); setHour(hr); await show(v.id); await wait(1800);
      const want = nodesOfView(v).length;
      const bad = judge(await sample('#labels .pin.fx .tag'), want, true);
      // CL-156, his 2026-11-14 look: every tag has its dot under it and a stem joining the two; with three or more tags they are spread over the pane, not in one row or one column
      const jb = [...document.querySelectorAll('#labels .pin.fx')].map(p => ({ t: bx(p.querySelector('.tag').getBoundingClientRect()), d: p.querySelector('.dot'), s: p.querySelector('.stem'), nm: p.querySelector('.tag').textContent.trim().slice(0, 18) }));
      jb.forEach(({ t, d, s, nm }) => { const dr = d.getBoundingClientRect(), sr = s.getBoundingClientRect(), dc = (dr.top + dr.bottom) / 2, dx = (dr.left + dr.right) / 2;
        if (dr.width < 4 || opac(d) < .95) bad.push(nm + ' has no dot'); else if (dc < t.b) bad.push(nm + ' dot is not under its tag'); else if (dx < t.l - 2 || dx > t.r + 2) bad.push(nm + ' dot is off its tag');
        if (sr.height < (cur.labels.some(l => l.own) ? FXSTEM : cur.plan.stem) - 2 || opac(s) < .95) bad.push(nm + ' has no stem'); else if (sr.top > t.b + 8 || sr.bottom < dc - 8) bad.push(nm + ' stem does not join tag and dot'); });
      if (jb.length >= 3) { const xs = jb.map(j => j.t.l), ys = jb.map(j => j.t.t), dn = $('place').classList.contains('beside') ? 60 : 120; if (Math.max(...xs) - Math.min(...xs) < 120 || Math.max(...ys) - Math.min(...ys) < dn) bad.push('tags sit in one row or one column'); } // a short window has about 130 px of height above the place name: 60 px down there (fix pass 2026-11-15)
      ok(`T52 ${v.id} at ${hr}00: ${want} tags stay on their spots, whole, clear of every fixed part and the card, clickable, each with its dot and stem, spread over the pane (${W}x${H})`, bad.length === 0, bad.slice(0, 6).join('; ') || 'all steady');
    }
  }
  // T54 (found by the independent auditor at 3840 by 1000): once a card has been opened and closed, nothing invisible is left over the Home tags
  { const bad = [];
    for (const open of [() => cityOpenNode('google-news'), () => TOOLS.calendar(), () => TOOLS.tasks(), () => TOOLS.whatsapp(), () => cityOpenNode('cartagena-digest')]) {
      closePanel(); goHome(); await homeShown(); await wait(500); open(); await until(() => panel.classList.contains('open'), 3000); await wait(900);
      closePanel(); goHome(); await homeShown(); await wait(1500);
      for (const t of document.querySelectorAll('#hpins .hpin .tag')) { const r = t.getBoundingClientRect(), h = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2); if (!h || !t.contains(h)) bad.push(t.textContent.trim().slice(0, 18)); } }
    ok(`T54 after a card is opened and closed (Google News, Calendar, Tasks, WhatsApp, City News) every Home tag can still be clicked (${W}x${H})`, bad.length === 0, [...new Set(bad)].join(', ') || 'all clickable'); }
  // T53 Personal Core plays his jersey clip by day and his Sports night clip by night (C35, C65), and no title names a stadium. The title is only the section's name (C60).
  // T58 and T59 are withdrawn with C58 and C59.
  { const seen = [];
    for (const [hour, clip, film] of [[12, 'personal', 'c4k-personal-day-loop.mp4'], [22, 'personal-night', 'c4k-personal-night-loop.mp4']]) {
      setHour(hour); const on = await show('personal'), at = decodeURIComponent(cur.video.currentSrc.split('/').pop()), title = [k2Place(cur.view, cur.c), k2Sub(cur.view, cur.c)].join(' ').trim();
      seen.push({ pass: on && cur.c.clip === clip && at === film && !!cur.c.native === (hour === 22) && !/Lincoln|Wells Fargo|Citizens Bank|sports complex|stadium|Schuylkill|\briver\b/i.test(title), say: `${hour}00 ${cur.c.clip}, ${at}, "${title}"` }); }
    ok('T53 Personal Core plays his jersey clip by day and his Sports night clip by night, and no title names a stadium, the sports complex or the river', seen.every(q => q.pass), seen.map(q => q.say).join(' | ')); }
  setHour(12); closePanel(); goHome(); await homeShown();
}

// T84 her face in the pill (C69, R-SCR-82, CL-185), written by the face fix's independent auditor before the build. As on her old screen
// (frontend\assistant-face.js kfStep, kfHold, KF_REST_S): the clip is held paused at its rest second, 9.0 (mouth closed), in every state
// but speaking; speaking plays it from the start of the clip, looping; it is back at rest within 1 s when she stops; it is never started
// while her live face pictures are expected (window.flBusy() from face-live.js, stubbed here and put back after); with reduced motion it
// always holds the still frame. The face follows her state (setState), not the pill's word, except that it rests while the pill reads
// THINKING. Which clauses apply is read from the page's own prefers-reduced-motion (the runner, scripts\city\hookup\run_face_tests.sh,
// emulates it); the others are listed as skipped.
async function faceTests(ok, wait, until) {
  if (!wantT('T84')) return;
  const fv = $('pillFace'), REST = 9.0, RM = matchMedia('(prefers-reduced-motion: reduce)').matches, RMx = ' [reduced motion ' + (RM ? 'on' : 'off') + ']';
  const at = () => `${fv.paused ? 'paused' : 'playing'} t=${fv.currentTime.toFixed(2)} rs=${fv.readyState} word=${$('pillState').textContent}`;
  const still = () => fv.paused && Math.abs(fv.currentTime - REST) <= .1 && fv.readyState >= 2;
  // looks every 250 ms for ms: every look must pass fn
  const hold = async (fn, ms) => { const seen = [], bad = []; for (let t = 0; t <= ms; t += 250) { const s = at(); seen.push(s); if (!fn()) bad.push(s); await wait(250); } return { ok: !bad.length, seen, bad }; };
  const sum = h => h.ok ? `${h.seen[0]} ... ${h.seen[h.seen.length - 1]} (${h.seen.length} looks)` : `${h.bad.length} of ${h.seen.length} looks wrong, first: ${h.bad[0]}`;
  await until(() => fv.readyState >= 2, 8000);
  ok('T84 the face video asks for the whole clip (preload auto), has no autoplay, loops, and is longer than its rest second', fv.getAttribute('preload') === 'auto' && !fv.hasAttribute('autoplay') && fv.loop && fv.duration > REST + .1,
    `preload=${fv.getAttribute('preload')} autoplay=${fv.hasAttribute('autoplay')} loop=${fv.loop} duration=${(fv.duration || 0).toFixed(2)} s` + RMx);
  for (const st of ['idle', 'listening', 'thinking', 'mic-off']) {
    setState(st); await until(still, 1500);
    const h = await hold(still, 3000);
    ok(`T84 ${st}: her face is paused at 9.0 s (within 0.1 s) with a frame drawn, over 3 s`, h.ok, sum(h) + RMx);
  }
  setState('idle'); await until(still, 1500);
  const FL = ['T84 speaking: her face plays from under 1 s into the clip', 'T84 speaking: it keeps playing (looping) for 3 s', 'T84 back to idle: paused at 9.0 s within 1 s, and stays',
    'T84 while her live face pictures are expected (flBusy), speaking does not start it'];
  if (RM) {
    for (const t of FL) skip(t, 'reduced motion is on: the face always holds its still frame (the reduced motion clause checks it)');
    setState('speaking'); await wait(300);
    const h = await hold(still, 3000);
    ok('T84 reduced motion: speaking leaves her face paused at 9.0 s', h.ok, sum(h) + RMx);
    setState('idle'); await until(still, 1500); return;
  }
  skip('T84 reduced motion: speaking leaves her face paused at 9.0 s', 'reduced motion is off on this run (the runner runs it again with reduced motion emulated)');
  const busyNow = typeof window.flBusy === 'function' && window.flBusy();
  setState('speaking'); const t0 = performance.now(); await until(() => !fv.paused, 1000);
  const began = !fv.paused, first = fv.currentTime, ms = Math.round(performance.now() - t0);
  ok(FL[0], began && first < 1, `${began ? 'playing' : 'still paused'} after ${ms} ms, at t=${first.toFixed(2)} (was at rest before); ${at()}; flBusy before: ${busyNow}` + RMx);
  let last = fv.currentTime, moved = 0, looks = 0; const stopped = [];
  for (let t = 0; t < 3000; t += 250) { await wait(250); looks++; const c = fv.currentTime; if (fv.paused || fv.readyState < 2) stopped.push(at()); if (c !== last) moved++; last = c; }
  ok(FL[1], !stopped.length && moved >= looks - 2, `${looks} looks, the clip moved on ${moved}, ${stopped.length ? 'stopped: ' + stopped[0] : 'never stopped'}; now ${at()}` + RMx);
  setState('idle'); const t1 = performance.now(); const back = await until(still, 1000), backMs = Math.round(performance.now() - t1);
  const stay = await hold(still, 1000);
  ok(FL[2], back && stay.ok, (back ? `at rest after ${backMs} ms` : 'not at rest within 1 s') + '; then ' + sum(stay) + RMx);
  await until(still, 1500);
  const had = Object.prototype.hasOwnProperty.call(window, 'flBusy'), orig = window.flBusy;
  try {
    window.flBusy = () => true;
    setState('speaking'); await wait(300);
    const h = await hold(still, 2000);
    ok(FL[3], h.ok, sum(h) + RMx);
  } finally { setState('idle'); if (had) window.flBusy = orig; else delete window.flBusy; }
  await until(still, 1500);
}

// T75 to T83: The City hooked up to her parts (CL-182, R-SCR-49 to R-SCR-81, C68), written by the hookup's independent auditor before
// the build. The pieces are made by the bridges as they attach, so these run only with the bridges on (&bridges=1) and are listed as
// skipped without them. Places and sizes are the hookup joins sheet's, at both of his window sizes (1333 by 633 and 1333 by 687):
// #events in the frame (its place is R-SCR-83's, checked by T85), under the pill, at most four lines, clear of every Home tag; RESTART then
// STOP KHADIJAH to the right of #bar, 12 px from it and 12 px apart, centred on it; #lightGold and #lightListen two 10 px dots at the
// pill's top right beside the name line; MIC OFF and VOICE NOT READY on the .pm line before the model name; #edgeGlow over the whole
// edge, taking no clicks, above the city and below the menu, the cards and the pill; nothing of the listed parts overlaps another.
async function hookupTests(ok, wait, until, show) {
  const ALL = ['T75 a written line never turns her state to TALKING', 'T76 RESTART and STOP KHADIJAH right of the bar', 'T77 the event line under the pill',
    'T78 the two lights in the pill', 'T79 MIC OFF on the line under her state word', 'T80 the edge glow', 'T81 nothing overlaps',
    'T82 no sample leftovers', 'T83 no 3D card code'];
  if (!LIVE) { for (const t of ALL) skip(t, 'bridges off: the hookup\'s pieces are made by the bridges (run with &bridges=1)'); return; }
  const near = (a, b, tol = 1) => Math.abs(a - b) <= tol;
  const shown = e => { if (!e || !e.isConnected || e.closest('[hidden]')) return false; const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false; let op = 1; for (let q = e; q && q.nodeType === 1; q = q.parentElement) { const cs = getComputedStyle(q); if (cs.display === 'none' || cs.visibility === 'hidden') return false; op *= +cs.opacity; } return op > .3; };
  const overlap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const homeUp = () => until(() => cur && cur.view.home && cur.video.readyState >= 2 && cur.op > .6, 8000);
  const sz = `(${W}x${H})`;
  closePanel(); if (typeof closeCard === 'function') closeCard(); goHome(); await homeUp(); await wait(1200);

  if (wantT('T75')) { const seen = []; const mo = new MutationObserver(() => seen.push($('pillState').textContent)); mo.observe($('pillState'), { childList: true, characterData: true, subtree: true });
    reply('Khadijah ' + NODES['cartagena-digest'].label + ' activated.'); await wait(1600); mo.disconnect();
    ok('T75 a written line (City\'s reply()) never turns her state to TALKING', !seen.includes('TALKING') && $('pillState').textContent !== 'TALKING', seen.join(' > ') || $('pillState').textContent); }

  if (wantT('T76')) { const rs = $('restartBtn'), st = $('stopBtn'), tplT = window.CITY_TEMPLATE;
    // the name the page is told, as bridge-frame.js writes it on the buttons
    const herUp = (String((tplT || window.CITY_SETUP || {}).assistant || '').replace(/&/g, ' and ').replace(/[<>"`]/g, '').replace(/\s+/g, ' ').trim().slice(0, 40) || (tplT ? 'Assistant' : 'Khadijah')).trim().toUpperCase();
    if (!rs || !st) ok(`T76 RESTART and STOP KHADIJAH are on the page ${sz}`, false, 'missing ' + [!rs && '#restartBtn', !st && '#stopBtn'].filter(Boolean).join(' '));
    else { const b = $('bar').getBoundingClientRect(), r1 = rs.getBoundingClientRect(), r2 = st.getBoundingClientRect(), cy = r => (r.top + r.bottom) / 2;
      ok(`T76 RESTART then STOP, each with the assistant's name, sit right of the bar, 12 px from it and 12 px apart, centred on it ${sz}`, rs.textContent.trim() === 'RESTART ' + herUp && st.textContent.trim() === 'STOP ' + herUp && near(r1.left - b.right, 12) && near(r2.left - r1.right, 12) && near(cy(r1), cy(b)) && near(cy(r2), cy(b)),
        `to the bar ${(r1.left - b.right).toFixed(1)} px, apart ${(r2.left - r1.right).toFixed(1)} px, middles bar ${cy(b).toFixed(1)} RESTART ${cy(r1).toFixed(1)} STOP ${cy(r2).toFixed(1)}`);
      ok(`T76 both are in their place in the frame (R-SCR-89), shown and wholly on screen ${sz}`, !!rs.closest('#fitButtons') && !!st.closest('#fitStop, #fitButtons') && shown(rs) && shown(st) && r1.left >= 0 && r2.right <= W && r1.top >= 0 && r2.bottom <= H, `RESTART ${Math.round(r1.left)},${Math.round(r1.top)} STOP to ${Math.round(r2.right)},${Math.round(r2.bottom)}`); } }

  if (wantT('T77')) { const e = $('events');
    if (!e) ok(`T77 the event line is on the page ${sz}`, false, 'no #events');
    else { try { ['T77 one', 'T77 two', 'T77 three', 'T77 four', 'T77 five'].forEach(t => CityBridge.frame.event(t)); } catch (x) { /* frame not there: the checks below say so */ }
      await wait(400);
      // its lines, top to bottom: one element per line (inside any one wrapper), or else its text lines
      let box = e; while (box.children.length === 1 && box.children[0].textContent.trim() === box.textContent.trim() && box.children[0].children.length) box = box.children[0];
      const kids = [...box.children].filter(k => getComputedStyle(k).display !== 'none' && k.textContent.trim());
      const evl = (kids.length && kids.every(k => /^\s*\d{4}/.test(k.textContent)) ? kids.map(k => k.textContent) : box.innerText.split('\n')).map(s => s.replace(/\s+/g, ' ').trim()).filter(Boolean);
      const r = e.getBoundingClientRect(), p = $('pill').getBoundingClientRect(), n = evl.length;
      ok(`T77 the event line is in its place in the frame (R-SCR-89; T85 checks where) ${sz}`, !!e.closest('#fitLog'), `position ${getComputedStyle(e).position}, left ${r.left.toFixed(1)}, top ${r.top.toFixed(1)}, width ${r.width.toFixed(1)}`);
      ok(`T77 it sits under the pill and shows at most four lines, the newest at the top ${sz}`, r.top >= p.bottom && n >= 1 && n <= 4 && /T77 five/.test(evl[0] || ''), `pill bottom ${Math.round(p.bottom)}, top ${Math.round(r.top)}, ${n} lines: ${evl.join(' / ')}`);
      const tags = [...document.querySelectorAll('#hpins .hpin .tag, #hpins .hpin .dot')].filter(shown), hit = tags.filter(t => overlap(t.getBoundingClientRect(), r));
      ok(`T77 it is clear of every Home tag ${sz}`, tags.length > 0 && hit.length === 0, hit.map(t => t.closest('.hpin').dataset.node).join(', ') || tags.length + ' tags'); } }

  if (wantT('T78')) { const p = $('pill'), pr = p.getBoundingClientRect(), pn = p.querySelector('.pn').getBoundingClientRect();
    for (const id of ['lightGold', 'lightListen']) { const e = $(id);
      if (!e || !p.contains(e)) { ok(`T78 #${id} is a dot inside the pill ${sz}`, false, e ? 'not inside #pill' : 'missing'); continue; }
      const r = e.getBoundingClientRect(), cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
      ok(`T78 #${id} is a 10 px dot at the pill's top right, beside the name line ${sz}`, near(r.width, 10) && near(r.height, 10) && cx > pr.left + pr.width * .6 && cx < pr.right && cy > pr.top && cy < pr.top + pr.height / 2 && cy >= pn.top - 6 && cy <= pn.bottom + 6, `${r.width.toFixed(1)}x${r.height.toFixed(1)} at ${Math.round(cx - pr.left)},${Math.round(cy - pr.top)} in a ${Math.round(pr.width)}x${Math.round(pr.height)} pill, name line ${Math.round(pn.top - pr.top)}-${Math.round(pn.bottom - pr.top)}`); } }

  if (wantT('T79')) { const pm = $('pill').querySelector('.pm'), m = $('micOff'), v = $('voiceNotReady'), model = $('pillModel');
    const onLine = e => { if (!e || !pm) return false; if (pm.contains(e)) return true; const a = e.getBoundingClientRect(), b = pm.getBoundingClientRect(); return near((a.top + a.bottom) / 2, (b.top + b.bottom) / 2, 4); };
    const before = e => !!e && !!model && !!(e.compareDocumentPosition(model) & Node.DOCUMENT_POSITION_FOLLOWING) && (!shown(e) || e.getBoundingClientRect().right <= model.getBoundingClientRect().left + 1);
    ok(`T79 MIC OFF shows (the mic is off at load) inside the pill, on the line under her state word, before the model name ${sz}`, !!m && $('pill').contains(m) && shown(m) && m.textContent.trim() === 'MIC OFF' && onLine(m) && before(m), m ? `${m.textContent.trim()} ${shown(m) ? 'shown' : 'hidden'}, on the line ${onLine(m)}, before the model ${before(m)}` : 'no #micOff');
    ok(`T79 VOICE NOT READY has its place there too (inside the pill, on that line, before the model name) ${sz}`, !!v && $('pill').contains(v) && v.textContent.trim() === 'VOICE NOT READY' && (pm.contains(v) || onLine(v)) && before(v), v ? v.outerHTML.slice(0, 160) : 'no #voiceNotReady');
    const mic = $('mic');
    ok(`T79 the mic button stays where it is, first in the bar ${sz}`, !!mic && mic.parentElement === $('bar') && $('bar').querySelector('button') === mic, mic ? mic.parentElement.id : 'no #mic'); }

  if (wantT('T80')) { const g = $('edgeGlow');
    if (!g) ok(`T80 the edge glow is on the page ${sz}`, false, 'no #edgeGlow');
    else { const r = g.getBoundingClientRect(), cs = getComputedStyle(g);
      ok(`T80 #edgeGlow is fixed over the whole screen and takes no clicks ${sz}`, cs.position === 'fixed' && cs.pointerEvents === 'none' && near(r.left, 0) && near(r.top, 0) && near(r.right, W) && near(r.bottom, H), `${cs.position}, pointer-events ${cs.pointerEvents}, ${Math.round(r.left)},${Math.round(r.top)} to ${Math.round(r.right)},${Math.round(r.bottom)}`);
      // which is on top: the glow is made hit-testable for a moment, then put back
      const keep = g.style.pointerEvents; g.style.setProperty('pointer-events', 'auto', 'important'); g.querySelectorAll('*').forEach(x => x.style.setProperty('pointer-events', 'auto', 'important'));
      const at = (x, y) => { const e = document.elementFromPoint(x, y); return e ? (g.contains(e) ? 'glow' : e.closest('#pill') ? 'pill' : e.closest('#menu') ? 'menu' : e.closest('#bar') ? 'bar' : e.id || e.tagName) : 'nothing'; };
      const mid = e => { const q = e.getBoundingClientRect(); return [(q.left + q.right) / 2, (q.top + q.bottom) / 2]; };
      const top = { pill: at(...mid($('pill'))), menu: at(...mid($('menu').querySelector('button'))), bar: at(...mid($('q'))), city: at(W - 3, H * .55) };
      g.style.pointerEvents = keep; g.querySelectorAll('*').forEach(x => x.style.removeProperty('pointer-events'));
      ok(`T80 the glow is above the city and below the pill, the menu and the bar ${sz}`, top.city === 'glow' && top.pill === 'pill' && top.menu === 'menu' && top.bar === 'bar', JSON.stringify(top)); } }

  if (wantT('T81')) {
    const SET = ['#events', '#pill', '#stopBtn', '#restartBtn', '#bar', '#reply', '#chips', '#menu', '#card-panel', '#debate-panel'];
    const check = name => { const boxes = [];
      for (const s of SET) { const e = document.querySelector(s); if (e && shown(e)) boxes.push({ s, r: e.getBoundingClientRect() }); }
      for (const t of document.querySelectorAll('#hpins .hpin .tag')) if (shown(t) && cur.view.home) boxes.push({ s: 'Home tag ' + t.closest('.hpin').dataset.node, r: t.getBoundingClientRect() });
      const bad = []; for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) if (overlap(boxes[i].r, boxes[j].r)) bad.push(boxes[i].s + '/' + boxes[j].s);
      ok(`T81 nothing overlaps: ${name} ${sz}`, bad.length === 0 && boxes.some(b => b.s === '#stopBtn') && boxes.some(b => b.s === '#events'), bad.join(', ') || boxes.map(b => b.s.split(' ')[0]).filter((x, i, a) => a.indexOf(x) === i).join(' ')); };
    closePanel(); goHome(); await homeUp(); await wait(1200);
    try { ['T81 one', 'T81 two', 'T81 three', 'T81 four'].forEach(t => CityBridge.frame.event(t)); } catch (x) { /* frame not there */ }
    reply('A line from her that is long enough to fill the reply line across the bottom of the screen.'); $('q').focus(); await wait(900);
    check('Home, with her reply line and the suggestions shown');
    $('q').blur(); await wait(300);
    await show('system'); await wait(800); cityOpenNode('server-info'); await until(() => !$('card-panel').hidden, 8000); await wait(1600);
    check('a neighborhood with her card open');
    if (typeof closeCard === 'function') closeCard(); await wait(400);
    await show('research'); await wait(800); cityOpenNode('great-debate'); await until(() => !$('debate-panel').hidden, 8000); await wait(1600);
    check('the Great Debate open');
    if (typeof closeDebate === 'function') closeDebate(); closePanel(); goHome(); await homeUp(); await wait(800); }

  if (wantT('T82')) { const pmT = $('pill').querySelector('.pm').textContent;
    ok('T82 no sample leftovers: no "Message Sam" chip, no "voice ready" text, no Sample mark on the pill or the readout', !$('chips').textContent.includes('Message Sam') && !/voice ready/i.test(pmT.replace(/VOICE NOT READY/g, '')) && ![...document.querySelectorAll('#pill .sample, #sys .sample')].some(shown), $('chips').textContent + ' | ' + pmT); }

  if (wantT('T83')) { const res = performance.getEntriesByType('resource').map(e => e.name).filter(n => /card-3d/i.test(n));
    ok('T83 no 3D card code is loaded (no card-3d.js or card-3d.css, no 3D mark on any card)', res.length === 0 && !document.querySelector('.s3d, script[src*="card-3d"], link[href*="card-3d"]'), res.join(', ')); }
}

// T85 and T86: the event line at the lower left and the cards to the right margin (C70; R-SCR-63, R-SCR-83, R-SCR-84; CL-188, CL-189),
// written by the layout fix's independent auditor before the build. The event line is made by the frame bridge, so these run only with
// the bridges on (&bridges=1) and are listed as skipped without them. The runner (scripts\city\hookup\run_layout_tests.sh) runs them at
// 1333 by 633, 1333 by 687, 1575 by 890, 1707 by 987 and 3840 by 1000, at 1200 and at 2200 (&hour=); T85 looks on Home and in Drone.
// T85: left edge the menu's (within 2 px), top under the menu, right edge 12 px or more before the typing bar, bottom level with the
// bar's (within 2 px) or lower but 12 px or more above the window's bottom; of six events sent, the newest shown whole, newest at the
// top, four lines (one at 1333 by 633), none cut; the narrate switch inside the box on its top row at the right, not over a line, and
// clickable; it touches nothing (menu, bar, her reply line, the suggestions, RESTART, STOP KHADIJAH, the place name, the Home heading,
// the tags, an open card: with her reply line and the suggestions shown, with Calendar open, with WhatsApp open, and in System with her
// card open); the place name and Home heading sit above it under the menu, or beside the menu.
// T86: Calendar and WhatsApp from 262 px to 28 px from the right (within 2 px; WhatsApp in the middle of that on a wide screen), top under her pill (6 to 20 px below it, as The City
// places its cards), backing as City's own Tasks card and see-through; Tasks and Google News centered beside the menu; her own card in a
// neighborhood at the right margin under the pill with no tag under it.
async function layoutTests(ok, wait, until, show) {
  if (!['T85', 'T86'].some(wantT)) return;
  if (!LIVE) { for (const t of ['T85 the event line at the lower left', 'T86 the cards reach the right margin']) skip(t, 'bridges off: the event line is made by the frame bridge (run with &bridges=1)'); return; }
  const near = (a, b, tol = 2) => Math.abs(a - b) <= tol;
  const shown = e => { if (!e || !e.isConnected || e.closest('[hidden]')) return false; const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false; let op = 1; for (let q = e; q && q.nodeType === 1; q = q.parentElement) { const cs = getComputedStyle(q); if (cs.display === 'none' || cs.visibility === 'hidden') return false; op *= +cs.opacity; } return op > .3; };
  const overlap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const box = r => `${Math.round(r.left)},${Math.round(r.top)} to ${Math.round(r.right)},${Math.round(r.bottom)}`;
  const sz = `(${W}x${H} at ${String(Math.floor(grade.hour)).padStart(2, '0')}00)`;
  const homeUp = () => until(() => cur && cur.view.home && cur.video.readyState >= 2 && cur.op > .6, 8000);
  const goTo = async id => { closePanel(); if (typeof closeCard === 'function') closeCard(); if (id === 'home') { goHome(); await homeUp(); } else await show(id); await wait(1200); };
  const pillB = () => $('pill').getBoundingClientRect().bottom;

  if (wantT('T85')) {
    const LINE = /^\s*\d{4}\s+\S/;
    // the lines the event line shows, top to bottom: the innermost elements whose text is "HHMM text"; one clipped away (by the box or a
    // box inside it) is not shown; one shown in part, outside the box, or cut short at its end is not whole
    const evLines = () => { const e = $('events'), B = e.getBoundingClientRect(), out = [];
      for (const k of e.querySelectorAll('*')) { if (!LINE.test(k.textContent) || [...k.children].some(c => LINE.test(c.textContent))) continue;
        const r = k.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
        let vis = true; for (let q = k; q && q !== e.parentElement; q = q.parentElement) { const cs = getComputedStyle(q); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .05) { vis = false; break; } }
        if (!vis) continue;
        let c = { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
        for (let q = k.parentElement; q && q !== e.parentElement; q = q.parentElement) { const cs = getComputedStyle(q); if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') { const b = q.getBoundingClientRect(); c = { left: Math.max(c.left, b.left), top: Math.max(c.top, b.top), right: Math.min(c.right, b.right), bottom: Math.min(c.bottom, b.bottom) }; } }
        if (c.right - c.left < 1 || c.bottom - c.top < 1) continue;
        const cut = getComputedStyle(k).display !== 'inline' && k.scrollWidth > k.clientWidth + 1;
        const whole = c.left <= r.left + .5 && c.right >= r.right - .5 && c.top <= r.top + .5 && c.bottom >= r.bottom - .5 && r.left >= B.left - .5 && r.right <= B.right + .5 && r.top >= B.top - .5 && r.bottom <= B.bottom + .5 && !cut;
        out.push({ k, text: k.textContent.replace(/\s+/g, ' ').trim(), whole, r }); }
      return out.sort((a, b) => a.r.top - b.r.top); };
    const touches = (where, cards) => { const e = $('events');
      if (!e || !shown(e)) { ok(`T85 the event line touches nothing: ${where} ${sz}`, false, e ? 'the event line is not shown' : 'no #events'); return; }
      const r = e.getBoundingClientRect(), L = [];
      for (const s of ['#menu', '#bar', '#reply', '#chips', '#restartBtn', '#stopBtn', '#place', '#homeHead', '#panel', '#card-panel', '#debate-panel']) { const x = document.querySelector(s); if (!x || !shown(x) || (s === '#panel' && !x.classList.contains('open'))) continue; L.push({ s, r: x.getBoundingClientRect() }); }
      for (const t of document.querySelectorAll('#hpins .hpin .tag, #labels .pin .tag')) if (shown(t) && !e.contains(t)) L.push({ s: 'tag ' + ((t.closest('.hpin, .pin') || {}).dataset || {}).node, r: t.getBoundingClientRect() });
      const hit = L.filter(o => overlap(o.r, r)), seenCard = !cards || L.some(o => cards.includes(o.s));
      ok(`T85 the event line touches nothing: ${where} ${sz}`, !hit.length && seenCard, (hit.length ? 'touches ' + hit.map(o => o.s + ' ' + box(o.r)).join(', ') + '; ' : '') + (seenCard ? '' : 'the card is not open; ') + 'event line ' + box(r) + ', looked at ' + L.length + ' parts'); };
    let round = 0;
    for (const v of ['home', 'drone']) {
      await goTo(v); round++;
      const tag = v[0] + round, sent = [1, 2, 3, 4, 5, 6].map(i => `T85 ${tag}${i}`);
      try { sent.forEach(t => CityBridge.frame.event(t)); } catch (x) { /* frame not there: the checks below say so */ }
      reply('A line from her that is long enough to fill the reply line across the bottom of the screen.'); $('q').focus(); await wait(1200);
      const e = $('events'), n = $('cbfNarrate');
      if (!e || !shown(e)) { ok(`T85 the event line is shown: ${v} ${sz}`, false, e ? 'hidden' : 'no #events'); $('q').blur(); continue; }
      const r = e.getBoundingClientRect(), m = $('menu').getBoundingClientRect(), b = $('bar').getBoundingClientRect();
      const okL = near(r.left, m.left), okT = r.top >= m.bottom, okR = r.right <= b.left - 12, okB = near(r.bottom, b.bottom) || (r.bottom > b.bottom && r.bottom <= H - 12);
      ok(`T85 the event line is at the lower left: left edge the menu's, top under the menu, right edge 12 px or more before the bar, bottom level with the bar's or lower but 12 px above the window's bottom: ${v} ${sz}`, okL && okT && okR && okB,
        `event line ${box(r)}; left ${okL ? 'ok' : 'off'} (menu left ${Math.round(m.left)}), top ${okT ? 'ok' : 'off'} (menu bottom ${Math.round(m.bottom)}), right ${okR ? 'ok' : 'off'} (bar left ${Math.round(b.left)}), bottom ${okB ? 'ok' : 'off'} (bar bottom ${Math.round(b.bottom)}, window ${H})`);
      const want = W === 1333 && H === 633 ? 1 : 4, ls = evLines(), newest = sent.slice().reverse().slice(0, want);
      const inOrder = ls.length === want && ls.every((l, i) => new RegExp('^\\d{4} ' + newest[i] + '$').test(l.text)), allWhole = ls.every(l => l.whole);
      ok(`T85 it shows the newest ${want === 1 ? 'line' : want + ' lines'} whole, newest at the top: ${v} ${sz}`, inOrder && allWhole, ls.map(l => l.text + (l.whole ? '' : ' (not whole)')).join(' / ') || 'no lines shown');
      if (!n) ok(`T85 the narrate switch is inside the box on its top row at the right, and clickable: ${v} ${sz}`, false, 'no #cbfNarrate');
      else { const nr = n.getBoundingClientRect(), first = ls[0];
        const inBox = nr.left >= r.left - .5 && nr.right <= r.right + .5 && nr.top >= r.top - .5 && nr.bottom <= r.bottom + .5;
        const topRow = !!first && nr.top < first.r.bottom && nr.bottom > r.top, atRight = nr.left >= r.left + r.width / 2 && r.right - nr.right <= 24;
        const overText = ls.some(l => { const rg = document.createRange(); rg.selectNodeContents(l.k); return [...rg.getClientRects()].some(q => q.width > 0 && overlap(q, nr)); });
        const hitEl = document.elementFromPoint((nr.left + nr.right) / 2, (nr.top + nr.bottom) / 2), hits = !!hitEl && n.contains(hitEl);
        const a0 = n.getAttribute('aria-pressed') + '|' + n.textContent.trim(); if (hits) hitEl.click(); await wait(250);
        const a1 = n.getAttribute('aria-pressed') + '|' + n.textContent.trim(), toggled = a1 !== a0; if (toggled) { n.click(); await wait(250); }
        ok(`T85 the narrate switch is inside the box on its top row at the right, not over a line, and clickable: ${v} ${sz}`, inBox && topRow && atRight && !overText && hits && toggled,
          `switch ${box(nr)} in ${box(r)}: inside ${inBox}, top row ${topRow}, at the right ${atRight}, over a line ${overText}, a click there reaches it ${hits} (${hitEl ? (hitEl.id || hitEl.tagName) : 'nothing'}), it switched ${toggled} (${a0} > ${a1})`); }
      const heads = ['#place', '#homeHead'].map(s => document.querySelector(s)).filter(x => x && shown(x));
      const badHead = heads.filter(x => { const q = x.getBoundingClientRect(); return !((q.top >= m.bottom - .5 && q.bottom <= r.top + .5) || q.left >= m.right); });
      ok(`T85 the place name and Home heading sit above it under the menu, or beside the menu: ${v} ${sz}`, !badHead.length, heads.map(x => '#' + x.id + ' ' + box(x.getBoundingClientRect())).join(', ') + ` | menu ${box(m)}, event line ${box(r)}` + (heads.length ? '' : ' (neither shown here)'));
      touches(`${v}, with her reply line and the suggestions shown`);
      $('q').blur(); await wait(300);
      for (const k of ['calendar', 'whatsapp']) { closePanel(); await wait(300); TOOLS[k](); await wait(1400); touches(`${v}, with ${k === 'calendar' ? 'Calendar' : 'WhatsApp'} open`, ['#panel']); }
      closePanel(); await wait(400);
    }
    await goTo('system'); cityOpenNode('server-info'); await until(() => !$('card-panel').hidden, 8000); await wait(1600);
    touches('System with her card open', ['#card-panel']);
    if (typeof closeCard === 'function') closeCard(); await wait(400);
  }

  if (wantT('T86')) {
    const backing = el => { const cs = getComputedStyle(el); return [cs.backgroundColor, cs.backgroundImage, cs.backdropFilter || cs.webkitBackdropFilter || 'none', cs.borderTopColor].join(' | '); };
    const alphaOf = c => { const m = /rgba?\(([^)]+)\)/.exec(c); if (!m) return c === 'transparent' ? 0 : 1; const p = m[1].split(/[ ,/]+/).filter(Boolean); return p.length > 3 ? +p[3] : 1; };
    const seeThrough = el => alphaOf(getComputedStyle(el).backgroundColor) < .95;
    // the open card: City's own (#panel) or, inside her app, hers (#card-panel)
    const openCard = () => (shown($('card-panel')) ? $('card-panel') : panel.classList.contains('open') ? panel : null);
    // the room a card leaves at each side, by fit-screen.css's own rule: 262 and 28 px in a wide window, less in a narrow one (R-SCR-89)
    const sides = () => { const a = $('fitCards').getBoundingClientRect(), share = (low, part, high) => Math.min(high, Math.max(low, part * a.width));
      return { left: a.left + share(8, .018, 26), right: W - a.right + share(10, .0195, 28) }; };
    const centered = (name, minW) => { const c = openCard();
      if (!c) { ok(`T86 ${name} stays centered beside the menu ${sz}`, false, 'no card open'); return; }
      const p = c.getBoundingClientRect(), m = $('menu').getBoundingClientRect(), mid = (p.left + p.right) / 2, space = (m.right + W) / 2;
      ok(`T86 ${name} stays centered beside the menu ${sz}`, p.width >= minW && p.left >= m.right && Math.abs(mid - space) <= W * .02, `#${c.id} ${Math.round(p.width)} px wide, middle ${Math.round(mid)}, the space's middle ${Math.round(space)}, card ${box(p)}`); };
    await goTo('home');
    TOOLS.tasks(); await wait(1400);
    const ref = backing(panel);
    centered('Tasks', 760);
    for (const [k, name] of [['calendar', 'Calendar'], ['whatsapp', 'WhatsApp']]) {
      closePanel(); await wait(300); TOOLS[k](); await wait(1400);
      const p = panel.getBoundingClientRect(), pb = pillB(), bk = backing(panel), at = sides();
      const middle = k === 'whatsapp' && panel.querySelector('.waConv').getBoundingClientRect().width >= 1090 && near(p.left - at.left, W - at.right - p.right); // a wider room than it takes (SPEC C31)
      ok(`T86 ${name} opens from 262 px to 28 px from the right edge (within 2 px), its top under her pill ${sz}`, panel.classList.contains('open') && (middle || near(p.left, at.left) && near(W - p.right, at.right)) && p.top >= pb + 3 && p.top <= pb + 20,
        `left ${Math.round(p.left)}, ${Math.round(W - p.right)} px from the right, top ${Math.round(p.top)} (pill bottom ${Math.round(pb)}), card ${box(p)}`);
      ok(`T86 ${name} keeps its see-through backing, the same as City's own cards ${sz}`, bk === ref && seeThrough(panel), bk + (bk === ref ? '' : ' | Tasks: ' + ref));
    }
    closePanel(); await wait(300); cityOpenNode('google-news'); await until(() => !!openCard(), 6000); await wait(1400);
    centered('Google News', 900);
    if (typeof closeCard === 'function') closeCard(); closePanel(); await wait(300);
    await goTo('system'); cityOpenNode('server-info'); await until(() => !$('card-panel').hidden, 8000); await wait(1600);
    { const c = $('card-panel'), r = c.getBoundingClientRect(), pb = pillB(), tags = [...document.querySelectorAll('#labels .pin .tag')].filter(shown), under = tags.filter(t => overlap(t.getBoundingClientRect(), r));
      ok(`T86 her own card in a neighborhood stands at the right margin under her pill, with no tag under it ${sz}`, shown(c) && near(W - r.right, sides().right) && r.top >= pb + 3 && r.top <= pb + 20 && !under.length,
        `card ${box(r)}, ${Math.round(W - r.right)} px from the right, top ${Math.round(r.top)} (pill bottom ${Math.round(pb)}), ${tags.length} tags, under it: ${under.map(t => (t.closest('.pin') || { dataset: {} }).dataset.node).join(', ') || 'none'}`); }
    if (typeof closeCard === 'function') closeCard(); closePanel(); await wait(400);
  }
  closePanel(); goHome(); await homeUp(); await wait(600);
}

function paintTests() {
  let box = $('testbox'); if (!box) { box = document.createElement('div'); box.id = 'testbox'; box.style.cssText = 'position:fixed;left:16px;top:120px;z-index:99;max-height:70vh;overflow:auto;width:520px;font:12px/1.5 Consolas,monospace;background:rgba(0,0,0,.78);color:#dfe;padding:10px 12px;border-radius:10px;pointer-events:none'; document.body.appendChild(box); }
  const R = window.__test.results, bad = R.filter(r => !r.pass).length;
  box.innerHTML = `<b>${window.__test.done ? 'DONE' : 'running'}: ${R.length - bad} passed, ${bad} failed</b><br>` + R.map(r => `<span style="color:${r.pass ? '#8f8' : '#f88'}">${r.pass ? 'PASS' : 'FAIL'}</span> ${r.t} <span style="opacity:.6">${r.detail || ''}</span>`).join('<br>');
}
