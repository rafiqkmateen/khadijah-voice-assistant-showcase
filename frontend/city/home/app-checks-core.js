// The City page script, the page's own checks (?test=1): the runner and the menu, card and new-clip checks. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- the tests (SPEC.md T1-T10, T13-T29), run with ?test=1
const T14_START = startView; // what it opened on, for T14
const ONLY = (Q.get('only') || '').split(',').filter(Boolean); // ?only=T16,T23 runs only those checks
const wantT = t => !ONLY.length || ONLY.includes(t);
// With the bridges on the checks meet her real data; the ones that would change it are listed here instead of run (see runTests)
const LIVE = herOn, SKIPPED = [], skip = (t, why) => { if (wantT(t.split(' ')[0])) SKIPPED.push({ t, why }); };
// Each film's own size, written by hand from the files (ffprobe, 2026-12-24), so a check holds the real film to this list and never to
// itself. Five are 2160 high on purpose: clips he sent and said to keep, or had made larger (CL-366, CL-367, CL-376). tracks-4k.js says
// 1080 for all of them, because the page places its tags by that strip; that stays as it is.
const FILM_SIZES = {
  'home-day': [3840, 1080], 'home-golden': [3840, 1080], 'home-night': [3840, 1080],
  'financial-day': [3840, 1080], financial: [3840, 2160], 'research-day': [3840, 1080], research: [3840, 1080],
  system: [3840, 1080], 'system-night': [3840, 1080], personal: [3840, 1080], 'personal-night': [3840, 1080],
  claude: [3840, 1080], 'claude-night': [3840, 2160], google: [3840, 2160], 'google-night': [3840, 2160],
  'cartagena-day': [3840, 1080], 'cartagena-night': [3840, 1080], drone: [3840, 1080], 'drone-night': [3840, 2160]
};
// Opens a clip's film in a player that is never shown and reads its real size: '' when that is its listed size, else what is wrong.
async function filmSizeFault(clip, until) {
  const want = FILM_SIZES[clip], t = TRACKS[clip]; if (!want || !t) return clip + ' is on no list';
  const v = document.createElement('video'); v.preload = 'metadata'; v.muted = true; v.src = '../assets/' + t.file;
  await until(() => v.videoWidth > 0 || v.error, 8000);
  const got = v.videoWidth > 0 ? v.videoWidth + 'x' + v.videoHeight : ''; v.removeAttribute('src'); v.load();
  return got === want.join('x') ? '' : got ? `${clip} is ${got}, listed ${want.join('x')}` : clip + ' could not be read';
}
async function runTests() {
  // These checks are for the owner's own page: a copy made by Setup has other sections and clips, so there they end at once, with no result.
  if (TPL) { window.__test = { done: true, results: [], skipped: [] }; paintTests(); return; }
  const R = []; const ok = (t, pass, detail) => { if (wantT(t.split(' ')[0])) { R.push({ t, pass: !!pass, detail }); paintTests(); } };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (fn, ms) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { if (fn()) return true; await wait(100); } return !!fn(); };
  const setHour = h => { grade.live = false; grade.hour = h; grade.u = uNow(); grade.snap = true; grade.snapNat = true; };
  const show = async id => { closePanel(); goView(id, { t: 1 }); return until(() => cur && cur.view.id === id && cur.video.readyState >= 2 && cur.op > .4, 8000); };
  // With the bridges on (&bridges=1) the page shows her real data. Checks that would change it (send, rename, save, tick, delete)
  // or that need City's ten sample chats are not run then; each is listed in window.__test.skipped with the reason (audit fix 2026-11-15).
  SKIPPED.length = 0;
  window.__test = { done: false, results: R, skipped: SKIPPED };
  // a sunset hour for today, from the same sun model the page uses
  let duskH = null; for (let h = 15; h < 19.5; h += .05) { const u = uFromElev(sunElev(dateAtHour(h))); if (u > 1.3 && u < 2.3) { duskH = h; break; } }
  // T9 first: the title played on load and ended by itself; a click skips it
  ok('T9 title played on load', intro.seen || Q.get('notitle') === '1', 'seen=' + intro.seen);
  await until(() => intro.ended || !intro.seen, 8000);
  ok('T9 title ended by itself', intro.ended || !intro.seen, 'ended=' + intro.ended);
  startIntro(); await wait(300); window.dispatchEvent(new PointerEvent('pointerdown'));
  ok('T9 a click skips the title', !document.body.classList.contains('intro'), '');
  // &hookuponly=1 (the City hookup's runner, CL-182): after T9 only the hookup checks T75 to T83 (and the face check T84, CL-185, and the layout checks T85 and T86, CL-188) run, so they need not wait for T1 to T13
  if (Q.get('hookuponly') === '1') { await faceTests(ok, wait, until); await hookupTests(ok, wait, until, show); await layoutTests(ok, wait, until, show); endIntro(); closePanel(); window.__test.done = true; paintTests(); return; }
  // T1 every neighborhood shows a picture at 12:00 and 22:00
  for (const h of [12, 22]) { setHour(h); for (const v of VIEWS) { const pic = await show(v.id); ok(`T1 ${v.id} at ${h}:00 shows footage`, pic, cur && cur.c.clip); } }
  // T2 City: the cathedral by day and at sunset, his night flight at night; the day clip darker at sunset (SPEC C2)
  if (wantT('T2')) { const seen = [], br = () => { const m = $('ovMul').style.background.match(/rgb\((\d+), ?(\d+), ?(\d+)\)/); return m ? (+m[1] + +m[2] + +m[3]) / 765 : 1; }; // how much the page darkens the picture (the multiply layer)
    for (const h of [12, duskH, 22]) { setHour(h); await show('cartagena'); checkClipForHour(); await until(() => cur.c === clipFor(VIEW_OF('cartagena'), grade.u) && cur.video.readyState >= 2 && cur.op > .4, 8000); await wait(500); seen.push([h, cur.c.clip, br(), cur.video.duration, cur.video.playbackRate]); }
    ok('T2 City plays the cathedral day clip at 1200 and at sunset, and at 2200 his Clock Tower night flight: a native clip of about 30 seconds at real speed', seen[0][1] === 'cartagena-day' && seen[1][1] === 'cartagena-day' && seen[2][1] === 'cartagena-night' && !!cur.c.native && seen[2][3] > 28 && seen[2][3] < 29.5 && seen[2][4] === 1, seen.map(x => x[1] + (x[3] ? ' ' + x[3].toFixed(1) + ' s' : '')).join(', '));
    ok('T2 the day clip is darker at sunset than at 1200', seen[1][2] < seen[0][2] - .05, seen.map(x => (+x[0]).toFixed(1) + ' brightness ' + x[2].toFixed(2)).join(' | ')); }
  // T3 which footage each place plays (SPEC C3, C4, C11)
  if (wantT('T3')) { const cl = id => VIEW_OF(id).clips[0], cap = id => cl(id).place + ' ' + cl(id).sub;
    ok('T3 Market Research has its caption, System is the data center', cl('research').clip === 'research-day' && !!cap('research') && cl('system').clip === 'system' && /data center/i.test(cap('system')), cap('research') + ' | ' + cap('system'));
    ok('T3 Financial Engines, Google and Claude each show their own clip and a caption', cl('financial').clip === 'financial-day' && !!cap('financial') && cl('google').clip === 'google' && !!cap('google') && cl('claude').clip === 'claude' && !!cap('claude'), cap('financial') + ' | ' + cap('google') + ' | ' + cap('claude')); }
  // T5 every node has a pin or click area somewhere in its loop, by day and at night
  for (const h of [12, 22]) {
    setHour(h);
    for (const v of VIEWS) {
      await show(v.id);
      const miss = nodesOfView(v).filter(n => { const lb = cur.labels.find(l => l.id === n.id); if (!lb) return true; if (!lb.ptr && !lb.onFilm) return false; /* a fixed tag is always there (T52 checks it) */ const a = cur.tr.pts[aidOf(cur, n.id)]; return !a || !a.some((x, i) => i % 2 === 0 && x >= 0); });
      ok(`T5 ${v.id} at ${h}:00: every node can be clicked`, miss.length === 0, miss.map(n => n.id).join(', ') || nodesOfView(v).length + ' nodes');
    }
  }
  // T6 a click on each building's area opens that node (prototype panel), and inside her app calls shOpenNode with it
  setHour(12);
  for (const v of VIEWS) {
    await show(v.id);
    for (const lb of cur.labels) {
      const el = lb.el.querySelector('.hit') || (lb.lot || lb.ptr ? lb.el : null); if (!el) continue;
      const want = lb.id;
      if (NODES[want] && NODES[want].type === 'link') { // a link name (Khadijah's GitHub, CL-211) opens its page in a new tab, never a card
        const got = [], wo = window.open; window.open = u => { got.push(u); return null; }; el.click(); await until(() => got.length > 0, 2500); window.open = wo;
        ok(`T6 ${v.id}: click on ${want} opens its page in a new tab`, got.length === 1 && got[0] === NODES[want].url, got.join() || 'nothing opened'); continue; }
      if (LIVE) { // bridges on: the click must reach her own card opener with this node (a stand-in, so no real card opens)
        const got = []; window.shOpenNode = n => got.push(n.id); el.click(); await until(() => got.length > 0, 4000); cityUnstub('shOpenNode');
        ok(`T6 ${v.id}: click on ${want} opens its card`, got.length === 1 && got[0] === want, got.join() || 'nothing asked'); continue; }
      const before = clickLog.length; el.click(); await wait(80);
      const last = clickLog[clickLog.length - 1];
      await until(() => panel.classList.contains('open'), 3000);
      const h2 = panel.querySelector('h2'); const label = NODES[want] ? (NODES[want].type === 'tbu' ? 'Reserved lot' : NODES[want].label) : '';
      ok(`T6 ${v.id}: click on ${want} opens its card`, clickLog.length > before && last.id === want && h2 && h2.textContent === label, h2 && h2.textContent);
    }
  }
  { const got = []; window.shOpenNode = n => got.push(n.id); await show('cartagena'); const el = cur.labels.find(l => l.id === 'in-theaters' || l.id === 'coming-soon').el.querySelector('.hit'); el.click(); await wait(500); cityUnstub('shOpenNode');
    ok('T6 inside her app a click calls shOpenNode with the node', got.length === 1 && (got[0] === 'in-theaters' || got[0] === 'coming-soon'), got.join()); }
  // T6 with the real pointer: what is under the mouse at each visible dot is that node's own click area; nothing clickable
  // in an empty corner, and nothing while the title plays
  for (const id of ['cartagena', 'system', 'financial']) {
    for (const h of [12, 22]) {
      setHour(h); await show(id); await wait(1500); closePanel();
      const vis = cur.labels.filter(l => !l.lot && !l.ptr && !l.lotsCap && l.a > .6);
      const ptOf = l => { if (!l.onFilm) { const r = l.el.querySelector('.tag').getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2]; } return [l.x, l.y]; }; // a fixed tag is hit at its middle, a tracked one at its dot
      const bad = vis.filter(l => { const e = document.elementFromPoint(...ptOf(l)); const d = e && e.closest('[data-node]'); return !d || d.dataset.node !== l.id; });
      ok(`T6 real pointer, ${id} at ${h}:00: each visible dot opens its own node`, vis.length > 0 && bad.length === 0, vis.length + ' visible' + (bad.length ? ', wrong at ' + bad.map(l => { const e = document.elementFromPoint(...ptOf(l)), d = e && e.closest('[data-node]'); return l.id + ' (under it: ' + (d ? d.dataset.node : e ? (e.id || e.className || e.tagName) : 'nothing') + ')'; }).join(', ') : ''));
      const corner = document.elementFromPoint(30, 30), cd = corner && corner.closest('[data-node],.lot,.ptr');
      ok(`T6 real pointer, ${id} at ${h}:00: nothing clickable in the top-left corner`, !cd, cd ? cd.dataset.node || cd.className : '');
      if (h === 12 && vis[0]) { startIntro(); await wait(100); const e = document.elementFromPoint(...ptOf(vis[0])); const d = e && e.closest('[data-node]'); endIntro();
        ok(`T6 real pointer, ${id}: no hidden building can be clicked while the title plays`, !d, d ? d.dataset.node : ''); }
    }
  }
  // T7 each neighborhood in the menu opens its section with all its nodes; a node in the list opens its card; shGo inside her app
  for (const v of VIEWS) {
    $('menu').querySelector(`button[data-v="${v.id}"]`).click(); await wait(150);
    const tiles = [...panel.querySelectorAll('.tile')]; const nodes = nodesOfView(v).filter(n => n.type !== 'tbu'); const lots = nodesOfView(v).length - nodes.length;
    const all = tiles.length === nodes.length + (lots ? 1 : 0) && nodes.every(n => tiles.some(t => t.dataset.node === n.id));
    ok(`T7 ${v.id}: menu opens the section with all ${nodes.length + lots} nodes`, panel.dataset.section === v.id && all && cur.view.id === v.id, tiles.length + ' tiles');
    tiles[0].click(); await until(() => panel.querySelector('h2') && panel.querySelector('h2').textContent !== v.group, 3000);
    const want = NODES[tiles[0].dataset.node]; ok(`T7 ${v.id}: a node in the list opens its card`, panel.querySelector('h2').textContent === (want.type === 'tbu' ? 'Reserved lot' : want.label), panel.querySelector('h2').textContent);
  }
  { const got = []; window.shGo = id => got.push(id); $('menu').querySelector('button[data-v="drone"]').click(); await wait(200); cityUnstub('shGo');
    ok('T7 inside her app the menu calls shGo with the section', got.join() === 'drone', got.join()); }
  // T8 voice and typing
  closePanel(); route('open ' + (GROUP_SECTIONS.find(s => s.id === 'cartagena') || {}).group, true); await wait(1200); ok('T8 "open <section name>" opens that section', cur.view.id === 'cartagena' && panel.dataset.section === 'cartagena' && panel.querySelector('h2').textContent === 'Cartagena', panel.querySelector('h2') && panel.querySelector('h2').textContent);
  route(NODES['cartagena-digest'].label, true); await wait(1600); ok('T8 the local news card\'s own name opens its card', panel.querySelector('h2').textContent === NODES['cartagena-digest'].label, panel.querySelector('h2').textContent);
  route('calendar', true); await wait(1200); ok('T8 "calendar" opens the calendar', /Calendar/.test(panel.querySelector('.grp').textContent), panel.querySelector('.grp').textContent);
  // T10 captions name the real place
  const notHome = VIEWS.filter(v => v.id !== 'personal').flatMap(v => v.clips);
  ok('T10 every clip filmed elsewhere carries a caption of its own', notHome.every(c => (c.place + c.sub).trim().length > 0), notHome.map(c => c.clip).join(', '));
  // T13 Khadijah's pill in the top right corner, in one place; no globe; title low; suggestions hidden until the bar is used
  closePanel(); document.activeElement && document.activeElement.blur(); await wait(800);
  const pr = []; for (const v of VIEWS) { await show(v.id); pr.push($('pill').getBoundingClientRect()); }
  cityOpenNode('cartagena-digest'); await until(() => panel.classList.contains('open'), 3000); await wait(900); pr.push($('pill').getBoundingClientRect()); closePanel();
  ok('T13 Khadijah\'s pill stays in the top right corner, in one place', pr.every(r => W - r.right <= 60 && r.top <= 60 && Math.abs(r.left - pr[0].left) < 1 && Math.abs(r.top - pr[0].top) < 1), pr.map(r => Math.round(r.left) + ',' + Math.round(r.top)).join(' '));
  ok('T13 no globe is shown', getComputedStyle($('planet')).display === 'none', getComputedStyle($('planet')).display);
  startIntro(); await wait(50); const tr = $('title').getBoundingClientRect(); endIntro();
  ok('T13 the title sits in the lower third', tr.top > H * .6, Math.round(tr.top) + ' of ' + H);
  ok('T13 suggestions hidden until the bar is used', getComputedStyle($('chips')).opacity === '0', getComputedStyle($('chips')).opacity);

  // ---------------------------------------------------------------- T14 to T21 (this copy)
  const homeShown = () => until(() => cur && cur.view.home && cur.video.readyState >= 2 && cur.op > .6, 8000);
  const visible = e => { if (!e) return false; const cs = getComputedStyle(e); if (cs.display === 'none') return false; let op = 1; for (let q = e; q && q !== document.body; q = q.parentElement) op *= +getComputedStyle(q).opacity; return op > .3; };
  // T14 Home
  if (wantT('T14')) {
  ok('T14 it opened on Home', T14_START === 'home', T14_START);
  ok('T14 Home is first in the menu', $('menu').querySelector('button').dataset.v === 'home', $('menu').querySelector('button').textContent);
  { const got = []; for (const [h, w] of [[12, 'home-day'], [duskH, 'home-day'], [22, 'home-night']]) { setHour(h); closePanel(); goHome(); checkClipForHour(); await until(() => cur.view.home && cur.c.clip === w && cur.video.readyState >= 2 && cur.op > .5, 8000); got.push((+h).toFixed(1) + ' ' + cur.c.clip); }
    ok('T14 Home plays the Parkway by day (1200 and the hour before sunset, no sunset clip), and her night shot at 2200', got.map(x => x.split(' ')[1]).join() === 'home-day,home-day,home-night', got.join(' | ')); setHour(12); }
  closePanel(); goHome(); await homeShown(); await wait(800);
  $('menu').querySelector('button[data-v="google"]').click(); await until(() => cur.view.id === 'google' && panel.dataset.section === 'google', 4000);
  ok('T14 a pick from Home takes over the screen with that neighborhood', cur.view.id === 'google' && panel.classList.contains('open') && panel.dataset.section === 'google', cur.view.id);
  closePanel(); driftOn = true; IDLE_MS = 1500; lastActive = performance.now();
  await until(() => cur.view.home, 6000);
  ok('T14 left alone in a neighborhood, it goes back to Home', cur.view.home, cur.view.id);
  await wait(3000); ok('T14 on Home it stays', cur.view.home, cur.view.id);
  driftOn = DRIFT; IDLE_MS = 65000; }
  // T15 and T17 withdrawn with C16 and C18 (no Postcards). T16 Home as grouped pins (SPEC C17)
  if (wantT('T16')) {
    closePanel(); setHour(12); goHome(); await homeShown(); await wait(1600);
    const ids = GRAPH.nodes.filter(n => n.type !== 'tbu').map(n => n.id), pins = [...document.querySelectorAll('#hpins .hpin')];
    const missing = ids.filter(id => !pins.some(p => p.dataset.node === id));
    ok(`T16 Home shows every node, ${ids.length} of them (${W}x${H})`, missing.length === 0 && pins.length === ids.length, missing.join(', ') || pins.length + ' pins');
    const rgb = h => `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3, 5), 16)}, ${parseInt(h.slice(5, 7), 16)})`;
    const badCol = pins.filter(p => getComputedStyle(p.querySelector('.dot')).backgroundColor !== rgb(TONE[NODES[p.dataset.node].group]));
    ok('T16 each dot is in its section\'s color', badCol.length === 0, badCol.map(p => p.dataset.node).join(', ') || 'all');
    const dotC = p => { const r = p.querySelector('.dot').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
    fixedCache.t = -1e9;
    const hidden = pins.filter(p => { const c = dotC(p); return !visible(p) || c.x < 0 || c.x > W || c.y < 0 || c.y > H || hitsFixed(c.x - 5, c.y - 5, 10, 10); });
    ok(`T16 every dot is on screen, shown and clear of the fixed parts (${W}x${H})`, hidden.length === 0, hidden.map(p => p.dataset.node + ' ' + Math.round(dotC(p).x) + ',' + Math.round(dotC(p).y)).join(', ') || 'all ' + pins.length);
    const far = [], noGlow = [];  // CL-162: noGlow lists any group that has a haze (or an odd part) behind it
    for (const v of VIEWS) { const g = $('hpins').querySelector(`.hgroup[data-v="${v.id}"]`); if (!g) { noGlow.push(v.id); continue; } if (g.querySelector('.hglow') || [...g.children].some(c => !c.matches('.hpin'))) noGlow.push(v.id);
      const cs = [...g.querySelectorAll('.hpin')].map(dotC), mx = cs.reduce((s, c) => s + c.x, 0) / cs.length, my = cs.reduce((s, c) => s + c.y, 0) / cs.length;
      if (cs.some(c => Math.hypot(c.x - mx, c.y - my) > 260)) far.push(v.id); }
    ok('T16 each section\'s pins sit together, with no glow or haze behind any group', far.length === 0 && noGlow.length === 0, (far.length ? 'spread: ' + far.join(',') : '') + (noGlow.length ? ' haze or odd part: ' + noGlow.join(',') : '') || 'all eight');
    const stray = [...$('hpins').querySelectorAll('*')].filter(e => !e.matches('.hgroup,.hpin,.hpin *'));
    ok('T16 no heading, anchor or line on Home', stray.length === 0 && !document.querySelector('#hpins svg,#hpins line,#hpins .stem'), stray.map(e => e.className || e.tagName).join(', ') || 'none');
    for (const k of [.05, .5, .92]) { cur.video.currentTime = cur.video.duration * k; await wait(1000);
      const errs = VIEWS.map(v => { const g = HGROUPS[v.id], sl = homePlaces()[v.id]; if (!sl || !g) return 'lost'; return Math.round(Math.hypot(g.x - sl.x, g.y - sl.y)); });
      ok(`T16 each group sits on its fixed spot at ${Math.round(k * 100)} percent of the loop`, errs.every(e => e !== 'lost' && e <= 6), errs.join(', ')); }
    { const got = [], wo = window.open; window.shOpenNode = n => got.push(n.id); window.open = u => { got.push('tab ' + u); return null; }; // a link node (Khadijah's GitHub, CL-211) opens its page in a new tab, not a card
      const want = pins.map(p => NODES[p.dataset.node].type === 'link' ? 'tab ' + NODES[p.dataset.node].url : p.dataset.node);
      for (const p of pins) { const n0 = got.length; goHome(); await homeShown(); p.querySelector('.tag').click(); await until(() => got.length > n0, 4500); } // the card opens in its own neighborhood (C56)
      cityUnstub('shOpenNode'); window.open = wo;
      ok('T16 a click on each pin opens its own card (a link pin its own page in a new tab)', got.length === pins.length && want.every((w, i) => got[i] === w), got.length + ' of ' + pins.length); }
    closePanel(); goHome(); await homeShown(); await wait(800);
    { const p = pins.find(q => q.dataset.node === 'google-news') || pins[0]; p.querySelector('.tag').click(); await until(() => panel.classList.contains('open') && panel.querySelector('h2'), 5000);
      ok('T16 a real click on a pin opens that card', panel.classList.contains('open') && !!panel.querySelector('h2') && panel.querySelector('h2').textContent === NODES[p.dataset.node].label, panel.querySelector('h2') && panel.querySelector('h2').textContent); }
    closePanel(); goHome(); await homeShown();
    ok('T16 no Postcards switch, no postcards and no lone marks', !$('hsw') && !$('cards') && !$('hmarks') && !document.querySelector('.hc,.hmk'), '');
  }
  // T18 the pill. Bridges off (the prototype, C19): her app's words and colours as City's own setState drives them; idle may read
  // STANDBY, since the prototype's mic is off at load (R-SCR-52). Bridges on (inside her app, C19 and C68): R-SCR-49 and R-SCR-52 hold,
  // so with the mic off she reads STANDBY with MIC OFF under it, and the model line has no Sample mark and no "voice ready" text
  // (rewritten by the City hookup's auditor, CL-182; the live states with the mic on are checked in tests\test_city_bridge_mic.mjs).
  const colOf = () => getComputedStyle($('pillState')).color;
  const wantCol = { LISTENING: 'rgb(139, 147, 255)', THINKING: 'rgb(232, 176, 90)', TALKING: (h => `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3, 5), 16)}, ${parseInt(h.slice(5, 7), 16)})`)(TONE[(GROUP_SECTIONS.find(s => s.id === 'cartagena') || {}).group]), STANDBY: 'rgba(255, 255, 255, 0.45)' };
  const pmText = () => $('pill').querySelector('.pm').textContent;
  if (LIVE) {
    setState('idle'); await wait(700);
    ok('T18 bridges on, idle with the mic off: the pill says STANDBY in its colour, with MIC OFF under it', $('pillState').textContent === 'STANDBY' && colOf() === wantCol.STANDBY && !!$('micOff') && visible($('micOff')) && $('micOff').textContent.trim() === 'MIC OFF', $('pillState').textContent + ' ' + colOf() + ' | MIC OFF ' + ($('micOff') ? (visible($('micOff')) ? 'shown' : 'hidden') : 'missing'));
    ok('T18 bridges on: the model line names her model, with no Sample mark and no "voice ready" text', !!$('pillModel').textContent.trim() && ![...$('pill').querySelectorAll('.sample')].some(visible) && !/voice ready/i.test(pmText().replace(/VOICE NOT READY/g, '')), pmText());
  } else {
    for (const [st, w] of [['idle', 'LISTENING'], ['listening', 'LISTENING'], ['thinking', 'THINKING'], ['speaking', 'TALKING'], ['mic-off', 'STANDBY']]) {
      setState(st); await wait(700);
      const said = $('pillState').textContent, okWord = said === w || (st === 'idle' && said === 'STANDBY');
      ok(`T18 ${st}: the pill says ${w}${st === 'idle' ? ' (or STANDBY, the mic being off)' : ''} in its colour`, okWord && colOf() === wantCol[said], said + ' ' + colOf());
    }
    setState('speaking'); await wait(300);
    const snap = () => $('pillWave').getContext('2d').getImageData(0, 0, 160, 40).data.join(',');
    const s1 = snap(); await wait(250); const s2 = snap();
    ok('T18 the voice line moves while she talks', s1 !== s2, '');
    setState('idle');
    ok('T18 the model line is there and marked sample', /Haiku/.test(pmText()) && !!$('pill').querySelector('.pm .sample'), pmText());
  }
  // her face holds its still frame at rest (C69, R-SCR-82; changed for CL-185 by the face fix's auditor: it no longer plays all the time)
  const fv = $('pillFace'); setState('idle'); await until(() => fv.paused && Math.abs(fv.currentTime - 9) <= .1 && fv.readyState >= 2, 5000);
  ok('T18 her face holds its still frame at rest: paused at 9.0 s of the clip, a frame drawn (C69, T84)', fv.paused && Math.abs(fv.currentTime - 9) <= .1 && fv.readyState >= 2, (fv.paused ? 'paused' : 'playing') + ' t=' + fv.currentTime.toFixed(2) + ' rs=' + fv.readyState);
  await faceTests(ok, wait, until);
  // T19 the readout. Bridges off: City's sample numbers, marked sample (C20). Bridges on: her live numbers only, never marked sample and
  // never the sample numbers (R-SCR-77, R-SCR-81; rewritten by the City hookup's auditor, CL-182; the formats and colours are checked in
  // tests\test_city_bridge_cards.mjs).
  const svText = $('sysV').textContent.replace(/\s+/g, ' '), svAt = ['CPU', 'RAM', 'GPU', 'VIDEO MEM', 'TEMP', 'C: FREE'].map(n => svText.indexOf(n));
  const svTemp = (svText.match(/TEMP\s*([^A-Z]*?°F|N\/A|--)/) || [])[1] || '';
  ok('T19 the readout shows six named values', svAt.every((i, k) => i >= 0 && (k === 0 || i > svAt[k - 1])), svText);
  ok('T19 the temperature is in Fahrenheit', svTemp.endsWith('°F') || (LIVE && /^(N\/A|--)$/.test(svTemp)), svTemp || svText);
  if (LIVE) ok('T19 bridges on: the readout is never marked sample', ![...$('sys').querySelectorAll('.sample')].length && !/sample/i.test($('sys').textContent), $('sys').textContent);
  else ok('T19 the readout is marked sample', !!$('sys').querySelector('.sample'), '');
  // T20 withdrawn: the Today band was taken off Home (T50 checks it is gone)
  // T21 nothing touches
  const overlaps = () => { fixedCache.t = -1e9; const B = fixedBoxes(), bad = [];
    for (let i = 0; i < B.length; i++) for (let j = i + 1; j < B.length; j++) { const a = B[i].r, b = B[j].r;
      if (a.left < b.right + 6 && b.left < a.right + 6 && a.top < b.bottom + 6 && b.top < a.bottom + 6) bad.push(B[i].sel + '/' + B[j].sel); }
    const tags = [...document.querySelectorAll('#labels .pin .tag, #hpins .hpin .tag, #labels .ptr')].filter(t => { let op = 1; for (let q = t; q && q !== document.body; q = q.parentElement) op *= +getComputedStyle(q).opacity; return op > .5 && getComputedStyle(t).display !== 'none' && !t.closest('.homeOnly:not(:is(body.home *))'); });
    for (const t of tags) { const r = t.getBoundingClientRect(); for (const b of B) { const q = b.r; if (r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom) bad.push('label ' + (t.dataset.node || t.dataset.home || 'pointer') + '/' + b.sel); } }
    return { bad, n: B.length }; };
  const states = [
    ['Home', async () => { closePanel(); goHome(); await homeShown(); await wait(1500); }],
    ['Home with Calendar open (T37)', async () => { TOOLS.calendar(); await wait(1300); }],
    ['Home with WhatsApp open (T37)', async () => { TOOLS.whatsapp(); await wait(1300); }],
    ['Home with Tasks open (T37)', async () => { TOOLS.tasks(); await wait(1300); }],
    ['Home with a card open', async () => { closePanel(); goHome(); await homeShown(); cityOpenNode('google-news'); await until(() => panel.classList.contains('open'), 5000); await wait(1300); }],
    ['a neighborhood with Calendar open (T37)', async () => { closePanel(); await show('cartagena'); TOOLS.calendar(); await wait(1300); }],
    ['a neighborhood with WhatsApp open (T37)', async () => { TOOLS.whatsapp(); await wait(1300); }],
    ['a neighborhood', async () => { closePanel(); await show('financial'); await wait(1800); }],
    ['a neighborhood with a card open', async () => { cityOpenNode('portfolio-status'); await until(() => panel.classList.contains('open'), 3000); await wait(1300); }],
    ['Personal Core on the stadium clip', async () => { closePanel(); await show('personal'); await wait(1800); }],
    ['a section page', async () => { closePanel(); openSection('cartagena'); await wait(2500); }],
    ['the opening title', async () => { closePanel(); goHome(); await homeShown(); startIntro(); await wait(2600); }]
  ];
  if (wantT('T21')) for (const [name, go] of states) { await go(); const o = overlaps(); ok(`T21 nothing touches: ${name} (${W}x${H})`, o.bad.length === 0, o.bad.join(', ') || o.n + ' parts'); }
  // T22 the picture fills the screen (SPEC C23), by night and by day: every clip is its own listed size (FILM_SIZES) and reaches every side; there is
  // no blurred layer. A film picked on a setup page (k2Clip) has no listed size, so it need only fill the screen. Day last, as the checks after it expect.
  if (wantT('T22')) { for (const h of [22, 12]) { setHour(h); for (const v of [HOME, ...VIEWS]) { closePanel(); goView(v.id, { t: 1 }); await until(() => cur && cur.view.id === v.id && cur.c === clipFor(v, grade.u) && cur.M && cur.video.readyState >= 2, 8000); await wait(400);
    const r = cur.video.getBoundingClientRect(), fills = r.left <= .5 && r.top <= .5 && r.right >= W - .5 && r.bottom >= H - .5;
    const size = cur.video.videoWidth + 'x' + cur.video.videoHeight, picked = !!k2Clip(v, cur.c) && !cur.usual, want = (FILM_SIZES[cur.c.clip] || ['on', 'no list']).join('x');
    ok(`T22 ${v.id} at ${h}00 fills the screen with a clip of its listed size (${W}x${H})`, fills && (picked ? cur.video.videoWidth > 0 : size === want), Math.round(r.left) + ',' + Math.round(r.top) + ' to ' + Math.round(r.right) + ',' + Math.round(r.bottom) + ', ' + cur.c.clip + ' ' + size + (picked ? ', a picked film' : ', listed ' + want)); } }
    ok('T22 there is no blurred side layer', !$('wide') && ![...document.querySelectorAll('.layer')].some(e => e.classList.contains('narrow')), ''); }
  if (wantT('T21')) { const m = $('menu'), r = m.getBoundingClientRect(), last = [...m.querySelectorAll('button')].pop().getBoundingClientRect();
    ok(`T21 the whole side menu fits, nothing hidden (${W}x${H})`, m.scrollHeight <= m.clientHeight + 1 && r.bottom <= H && last.bottom <= r.bottom, Math.round(r.top) + ' to ' + Math.round(r.bottom) + ' of ' + H); }
  await sideMenuTests(ok, wait, until, show, homeShown, visible, setHour, duskH);
  await cardTests(ok, wait, until, show, homeShown, visible, setHour);
  await newTests(ok, wait, until, show, homeShown, visible, setHour, duskH);
  await fixedTagTests(ok, wait, until, show, homeShown, setHour, duskH);
  await joinTests(ok, wait, until, show, homeShown, setHour);
  if (wantT('T68')) await titleMenuTests(ok, wait, until, homeShown, setHour, duskH);
  await hookupTests(ok, wait, until, show);
  await layoutTests(ok, wait, until, show);
  endIntro(); closePanel(); goHome(); await homeShown();
  closePanel(); setHour(new Date().getHours() + new Date().getMinutes() / 60); grade.live = true;
  window.__test.done = true; paintTests();
}
// T68 the view title, its sub text, the small group label (HOME on Home), the opening title and every menu button never overlap one another,
// nor the readout, the pill or the typing bar: each text is measured by its own glyphs (not its block), a 6 px gap at least, in every view and every clip.
function titleMenuBoxes() {
  const parts = [['menu', '#menu button'], ['place', '#place .o, #place .a, #place .b'], ['homeHead', '#homeHead .o, #homeHead .a, #homeHead .b'],
    ['title', '#title .k, #title .u'], ['reply', '#reply'], ['chips', '#chips button'], ['bar', '#bar'], ['sys', '#sys'], ['pill', '#pill']], out = [];
  for (const [grp, sel] of parts) for (const e of document.querySelectorAll(sel)) {
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    let op = 1; for (let q = e; q && q !== document.body; q = q.parentElement) { const s = getComputedStyle(q); if (s.display === 'none') op = 0; op *= +s.opacity; }
    if (op < .05) continue;
    let r = e.getBoundingClientRect();
    if (grp === 'place' || grp === 'homeHead' || grp === 'title' || grp === 'reply') { const rg = document.createRange(); rg.selectNodeContents(e); const t = rg.getBoundingClientRect(); if (t.width >= 1 && t.height >= 1) r = t; }
    if (r.width < 2 || r.height < 2) continue;
    out.push({ grp, name: grp === 'menu' ? 'menu ' + (e.dataset.v || e.dataset.tool) : grp + (e.className ? ' .' + e.className : ''), r });
  }
  return out;
}
function titleMenuOverlaps() {
  const B = titleMenuBoxes(), bad = [], g = 6;
  for (let i = 0; i < B.length; i++) for (let j = i + 1; j < B.length; j++) { if (B[i].grp === B[j].grp) continue; const a = B[i].r, b = B[j].r;
    if (a.left < b.right + g && b.left < a.right + g && a.top < b.bottom + g && b.top < a.bottom + g) bad.push(B[i].name + ' / ' + B[j].name); }
  const off = B.filter(b => b.r.left < 0 || b.r.top < 0 || b.r.right > innerWidth || b.r.bottom > innerHeight).map(b => b.name + ' off screen');
  return { bad: bad.concat(off), n: B.length, seen: [...new Set(B.map(b => b.grp))].join(',') };
}
window.__titleMenu = titleMenuOverlaps;
async function titleMenuTests(ok, wait, until, homeShown, setHour, duskH) {
  const Wd = innerWidth, Hd = innerHeight;
  for (const v of [HOME, ...VIEWS]) {
    const done = new Set();
    for (const h of [12, duskH || 17.5, 22]) {
      setHour(h); await wait(150); const c = clipFor(v, grade.u); if (done.has(c.clip)) continue; done.add(c.clip);
      closePanel(); goView(v.id, { t: 1 });
      const settled = v.home ? () => cur && cur.view.id === v.id && document.body.classList.contains('home') && $('homeB').textContent === c.sub && +getComputedStyle($('homeHead')).opacity > .95
        : () => cur && cur.view.id === v.id && $('placeA').textContent === k2Place(v, c) && $('placeB').textContent === k2Sub(v, c) && +getComputedStyle($('place')).opacity > .95;
      const up = await until(settled, 9000); await wait(300);
      const o = titleMenuOverlaps(), need = v.home ? 'homeHead' : 'place';
      ok(`T68 title, sub text, label and menu clear of one another: ${v.id} ${c.clip} (${Wd}x${Hd})`, up && o.bad.length === 0 && o.seen.includes(need) && o.seen.includes('menu'),
        (up ? '' : 'caption never settled; ') + (o.bad.join(', ') || o.n + ' parts: ' + o.seen));
      reply(v.group + ': ' + c.place + '.'); await wait(900); const q = titleMenuOverlaps();
      ok(`T68 title, sub text and label clear of her spoken reply: ${v.id} ${c.clip} (${Wd}x${Hd})`, q.bad.length === 0 && q.seen.includes('reply'), q.bad.join(', ') || q.n + ' parts: ' + q.seen + ($(v.home ? 'homeHead' : 'place').classList.contains('hush') ? ' (the title faded while she spoke)' : ''));
      $('reply').style.opacity = 0; hushCaptions(); await wait(1100);
    }
  }
  for (const id of ['home', 'system']) { closePanel(); goView(id, { t: 1 }); await wait(2600); $('q').focus(); await wait(600); const f = titleMenuOverlaps(); $('q').blur(); await wait(500);
    ok(`T68 with the typing bar in use, its suggestions clear of the title: ${id} (${Wd}x${Hd})`, f.bad.length === 0 && f.seen.includes('chips'), f.bad.join(', ') || f.n + ' parts: ' + f.seen); }
  closePanel(); goHome(); await homeShown(); startIntro(); await wait(2600);
  const o = titleMenuOverlaps();
  ok(`T68 the opening title clear of everything (${Wd}x${Hd})`, o.bad.length === 0 && o.seen.includes('title'), o.bad.join(', ') || o.n + ' parts: ' + o.seen);
  endIntro(); const hand = []; for (const ms of [150, 400, 750, 1050]) { await wait(ms - (hand.length ? [150, 400, 750, 1050][hand.length - 1] : 0)); hand.push(...titleMenuOverlaps().bad.map(b => ms + ' ms: ' + b)); }
  ok(`T68 the opening title hands over to the menu without touching it (${Wd}x${Hd})`, hand.length === 0, hand.join(', ') || 'clear at 150, 400, 750 and 1050 ms');
  await wait(1200);
}
async function sideMenuTests(ok, wait, until, show, homeShown, visible, setHour, duskH) {
  const rowsOf = () => [...$('menu').querySelectorAll('button')];
  const keyOf = b => b.dataset.v || b.dataset.tool;
  const lit = () => { const b = $('menu').querySelector('button.on'); return b ? keyOf(b) : ''; };
  // T23 no menu at the top; the side menu in her order, on every screen; each row opens
  const want = ['home', ...VIEWS.map(v => v.id), 'calendar', 'tasks', 'whatsapp'];
  const got = rowsOf().map(keyOf);
  const sepBeforeCal = (() => { const s = $('menu').querySelector('.sep'); return s && s.nextElementSibling && s.nextElementSibling.dataset.tool === 'calendar'; })();
  const topRow = [...document.querySelectorAll('nav,button')].filter(e => visible(e) && !e.closest('#menu,#pill,#panel,#card-panel,#debate-panel,#cmd,#homeHead,#today,#hpins,#labels,#testbox') && e.getClientRects().length > 0 && e.getBoundingClientRect().top < 80);
  ok('T23 no menu across the top', topRow.length === 0, topRow.map(e => e.id || e.textContent.trim().slice(0, 20)).join(', ') || 'none');
  ok('T23 the side menu is in her order, a line before Calendar', got.join() === want.join() && sepBeforeCal, got.join(','));
  { const wideScreen = W >= 2400, bad = [];
    for (const b of rowsOf()) { const cs = getComputedStyle(b), k = keyOf(b), v = VIEW_OF(k);
      const edge = parseFloat(cs.borderLeftWidth) >= 3 && cs.borderLeftColor !== 'rgba(0, 0, 0, 0)';
      const want = v && !v.home ? (h => `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3, 5), 16)}, ${parseInt(h.slice(5, 7), 16)})`)(TONE[v.group]) : null;
      const small = b.querySelector('small'), placeShown = !!small && visible(small) && small.textContent.trim().length > 0;
      if (!edge || (want && cs.borderLeftColor !== want)) bad.push(k + ' edge ' + cs.borderLeftColor);
      if (v && !v.home && placeShown !== wideScreen) bad.push(k + (wideScreen ? ' no place' : ' place shown')); }
    ok(`T23 each menu entry is a card with its colored edge; ${W >= 2400 ? 'name and place on the 49-inch' : 'only the name on the laptop'} (${W}x${H})`, bad.length === 0, bad.join(', ') || rowsOf().length + ' cards'); }
  const where = [];
  closePanel(); goHome(); await homeShown(); where.push(['Home', $('menu').getBoundingClientRect()]);
  await show('cartagena'); where.push(['a neighborhood', $('menu').getBoundingClientRect()]);
  cityOpenNode('cartagena-digest'); await until(() => panel.classList.contains('open'), 3000); await wait(800); where.push(['a card open', $('menu').getBoundingClientRect()]);
  ok('T23 the side menu is there on Home, in a neighborhood and with a card open', where.every(([, r]) => visible($('menu')) && r.left < 60 && r.width > 150 && Math.abs(r.left - where[0][1].left) < 1), where.map(([n, r]) => n + ' ' + Math.round(r.left) + ',' + Math.round(r.top)).join(' | '));
  for (const k of want) {
    closePanel(); await wait(150);
    $('menu').querySelector(`[data-v="${k}"],[data-tool="${k}"]`).click(); await wait(900);
    const okk = k === 'home' ? cur.view.home : TOOLS[k] ? panel.classList.contains('open') && panel.dataset.tool === k : cur.view.id === k && panel.dataset.section === k;
    ok(`T23 the ${k} row opens it`, okk, (cur && cur.view.id) + ' ' + (panel.dataset.tool || panel.dataset.section || ''));
  }
  // every card in every section page opens its own card (the owner: "make sure all the cards and all the sections work")
  for (const v of VIEWS) {
    const ids = nodesOfView(v).filter(n => n.type !== 'tbu').map(n => n.id).concat(nodesOfView(v).some(n => n.type === 'tbu') ? ['tbu-2'] : []);
    const bad = [];
    for (const id of ids) { openSection(v.id); await wait(120); const t = panel.querySelector(`.tile[data-node="${id}"]`); if (!t) { bad.push(id + ' missing'); continue; }
      if (NODES[id].type === 'link') { const got = [], wo = window.open; window.open = u => { got.push(u); return null; }; t.click(); await until(() => got.length > 0, 2500); window.open = wo; if (got.join() !== NODES[id].url) bad.push(id + ' opened ' + (got.join() || 'nothing')); continue; } // a link name opens its page in a new tab (CL-211)
      if (LIVE && NODES[id].type !== 'tbu') { const got = []; window.shOpenNode = n => got.push(n.id); t.click(); await until(() => got.length > 0, 4000); cityUnstub('shOpenNode'); if (got.join() !== id) bad.push(id + ' asked her for ' + (got.join() || 'nothing')); continue; } // bridges on: her real card, through her opener
      t.click(); await wait(120);
      const h2 = panel.querySelector('h2'), want = NODES[id].type === 'tbu' ? 'Reserved lot' : NODES[id].label; if (!h2 || h2.textContent !== want) bad.push(id + ' showed ' + (h2 && h2.textContent)); }
    ok(`T23 every card in ${v.id}'s section page opens its own card`, bad.length === 0, bad.join(', ') || ids.length + ' cards');
  }
  closePanel(); goHome(); await homeShown();
  // T24 the readout at the top center, six values
  const sr = $('sys').getBoundingClientRect(), mr = $('menu').getBoundingClientRect(), pr = $('pill').getBoundingClientRect();
  const mid = (sr.left + sr.right) / 2, midScreen = W / 2, midGap = (mr.right + pr.left) / 2;
  ok(`T24 the readout is centered at the top (${W}x${H})`, sr.top < 80 && (Math.abs(mid - midScreen) < W * .02 || Math.abs(mid - midGap) < W * .02), 'middle ' + Math.round(mid) + ', screen ' + Math.round(midScreen) + ', gap ' + Math.round(midGap) + ', top ' + Math.round(sr.top));
  ok('T24 the readout has its six values', $('sys').querySelectorAll('span').length === 6, $('sys').querySelectorAll('span').length + '');
  // T25 lit row, blink, unread count, Up/Down/Enter
  closePanel(); goHome(); await homeShown(); const l1 = lit();
  await show('drone'); const l2 = lit();
  TOOLS.calendar(); await wait(300); const l3 = lit(); closePanel(); await wait(100); const l4 = lit();
  ok('T25 the lit row follows the screen', l1 === 'home' && l2 === 'drone' && l3 === 'calendar' && l4 === 'drone', [l1, l2, l3, l4].join(' > '));
  const tb = $('menu').querySelector('[data-tool="tasks"]');
  if (LIVE) skip('T25 a task added while Tasks is closed makes Tasks blink; opening Tasks stops it', 'bridges on: it would add a line to her real Tasks.md (test_city_bridge_tasks covers the live list)');
  else {
  addTask('Test task from the check'); await wait(100);
  const blinked = tb.classList.contains('blink');
  TOOLS.tasks(); await wait(300); const stopped = !tb.classList.contains('blink');
  TASKS.pop(); closePanel();
  ok('T25 a task added while Tasks is closed makes Tasks blink; opening Tasks stops it', blinked && stopped, 'blink=' + blinked + ' stopped=' + stopped);
  }
  if (LIVE || WA.length < 2) skip('T25 the WhatsApp count matches the unread and clears when that chat opens', 'bridges on: it would change the unread marks of her real chats (test_city_bridge_whatsapp covers them)');
  else {
  WA.forEach(c => { c.unread = 0; }); WA[1].unread = 2; waOpenId = WA[1].id; menuCount(); const nEl = () => $('menu').querySelector('[data-tool="whatsapp"] .n');
  const before = nEl() ? nEl().textContent : '';
  goHome(); await homeShown(); const todayWa = '';
  TOOLS.whatsapp(); await wait(300); const after = nEl() ? nEl().textContent : '';
  closePanel();
  ok('T25 the WhatsApp count matches the unread and clears when that chat opens', before === '2' && after === '', 'before ' + before + ', Today "' + todayWa + '", after "' + after + '"');
  }
  goHome(); await homeShown(); document.activeElement && document.activeElement.blur();
  dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true })); await wait(50);
  const f = document.activeElement; const fk = f && keyOf(f);
  f && f.click(); await until(() => cur.view.id === 'financial', 4000);
  ok('T25 Down from Home moves to Financial Engines and Enter opens it', fk === 'financial' && cur.view.id === 'financial', fk + ' > ' + cur.view.id);
  // T26 on Home, pointing at a pin lights it and its section's menu card; pointing at a menu card lights its group of pins only
  if (wantT('T26')) { closePanel(); goHome(); await homeShown(); await wait(800); const bad = [];
    for (const p of document.querySelectorAll('#hpins .hpin')) { const v = VIEW_OF_GROUP(NODES[p.dataset.node].group).id; const t = p.querySelector('.tag');
      t.dispatchEvent(new PointerEvent('pointerenter')); await wait(40);
      if (!p.classList.contains('sel') || !$('menu').querySelector(`button[data-v="${v}"]`).classList.contains('hl')) bad.push(p.dataset.node);
      t.dispatchEvent(new PointerEvent('pointerleave')); await wait(20); }
    ok('T26 pointing at each pin lights it and its section\'s menu card', bad.length === 0, bad.join(', ') || 'all pins');
    const bad2 = [];
    for (const v of VIEWS) { const b = $('menu').querySelector(`button[data-v="${v.id}"]`); b.dispatchEvent(new PointerEvent('pointerenter')); await wait(60);
      const lit = [...document.querySelectorAll('#hpins .hpin.sel')].map(p => p.dataset.node), mine = nodesOfView(v).map(n => n.id);
      if (lit.length !== mine.length || !mine.every(id => lit.includes(id))) bad2.push(v.id + ' ' + lit.length + '/' + mine.length);
      b.dispatchEvent(new PointerEvent('pointerleave')); await wait(30); }
    ok('T26 pointing at each section\'s menu card lights all its pins and no other', bad2.length === 0, bad2.join(', ') || 'all eight'); }
  // T27 no colon
  const colon = () => { const out = []; const walk = n => { if (n.id === 'testbox') return; if (n.nodeType === 3) { if (/\b\d{1,2}:\d{2}\b/.test(n.textContent) && visible(n.parentElement)) out.push(n.textContent.trim().slice(0, 30)); return; } for (const c of n.childNodes) walk(c); }; walk(document.body); return out; };
  const found = []; goHome(); await homeShown(); found.push(...colon());
  for (const k of ['calendar', 'tasks', 'whatsapp']) { TOOLS[k](); await wait(500); found.push(...colon()); }
  for (const v of VIEWS) { sectionPanel(v.id); await wait(80); found.push(...colon()); }
  for (const id of Object.keys(NODES)) { if (NODES[id].type === 'tbu') continue; nodePanel(id); await wait(60); found.push(...colon().map(x => id + ': ' + x)); }
  closePanel();
  ok('T27 no time with a colon on screen (readout, Today, Calendar, Tasks, WhatsApp, every section page and every card)', found.length === 0, found.join(' | ') || 'none');
  // T28 the date and clock in the readout's right end, clear of her pill; no big clock
  const ck = $('sys').querySelector('.clk').getBoundingClientRect(), sr2 = $('sys').getBoundingClientRect(), pr2 = $('pill').getBoundingClientRect();
  ok(`T28 the date and clock sit at the readout's right end, clear of her pill (${W}x${H})`, Math.abs(ck.right - sr2.right) < 24 && ck.left > (sr2.left + sr2.right) / 2 && pr2.left - sr2.right >= 24 && /^\d{4}$/.test($('clkT').textContent), Math.round(pr2.left - sr2.right) + ' px clear, clock ' + $('clkT').textContent);
  ok('T28 no big clock', !document.getElementById('clock'), '');
  // T29 no Light box; the light changes by itself with the hour
  ok('T29 no Light box, slider or Live button', !document.getElementById('tod') && !document.querySelector('input[type=range]') && !document.getElementById('live'), '');
  const us = []; for (const h of [12, duskH, 22]) { setHour(h); await show('cartagena'); await wait(300); checkClipForHour(); await until(() => cur.video.readyState >= 2 && cur.op > .4, 8000); us.push([h, +grade.u.toFixed(2), cur.c.clip]); }
  ok('T29 the light changes by itself with the hour', us[0][1] < .5 && us[1][1] > 1 && us[1][1] < 3 && us[2][1] > 3.5, us.map(x => (x[0] && x[0].toFixed ? x[0].toFixed(1) : x[0]) + ':' + x[1] + ' ' + x[2]).join(' | '));
  closePanel();
}
// T30 to T32, T36, T37: the new cards (SPEC C31 to C33, C37, C38)
async function cardTests(ok, wait, until, show, homeShown, visible, setHour) {
  const P = () => panel;
  closePanel(); goHome(); await homeShown();
  // T30 WhatsApp
  TOOLS.whatsapp(); await wait(700);
  // A short window (under 760 high: his 1333 by 633 and 1333 by 687) cannot give the card 70 percent of its height: the card then runs
  // from under the pill to 6 px above her one-line reply, at least 55 percent of the height (SPEC C38, audit fix 2026-11-15).
  // At every size the card ends clear of her one-line reply above the typing bar (bar top less 12 px margin, less 42 px of reply).
  const SHORT = H < 760, replyFoot = () => $('bar').getBoundingClientRect().top - 12 - 42;
  const reaches = (p, m) => p.left - m.right <= 40 && W - p.right <= 40;
  // WhatsApp stops at a conversation of about 1,100 px and stands in the middle of a wider room (SPEC C31)
  const waWide = (p, m) => { const c = P().querySelector('.waConv').getBoundingClientRect().width; return c <= 1110 && (reaches(p, m) || c >= 1090 && Math.abs((p.left - m.right) - (W - p.right)) <= 40); };
  const fillsBeside = (wide = reaches) => { const p = P().getBoundingClientRect(), m = $('menu').getBoundingClientRect(); return p.left - m.right >= 6 && wide(p, m) && p.height >= (SHORT ? .55 : .7) * H && p.bottom <= replyFoot() - 6 + .5 && p.top >= $('pill').getBoundingClientRect().bottom + 6; };
  const boxText = () => { const p = P().getBoundingClientRect(), m = $('menu').getBoundingClientRect(); return 'menu ends ' + Math.round(m.right) + ', card ' + Math.round(p.left) + ' to ' + Math.round(p.right) + ', ' + Math.round(p.top) + ' to ' + Math.round(p.bottom) + ', ' + Math.round(p.height) + ' high, her reply from ' + Math.round(replyFoot()) + (SHORT ? ' (short window: 55 percent)' : ''); };
  ok(`T30 WhatsApp stands beside the menu, its conversation about 1,100 px wide at most (${W}x${H})`, fillsBeside(waWide), boxText());
  if (LIVE) { // bridges on: her real chats; only the layout is checked, nothing is opened, typed, renamed or removed
    closePanel(); TOOLS.calendar(); await wait(700);
    ok(`T31 Calendar fills the screen beside the menu (${W}x${H})`, fillsBeside(), boxText()); closePanel();
    for (const t of ['T30 ten chats and the rest of the WhatsApp card', 'T31 the rest of the Calendar card', 'T32', 'T36', 'T37'])
      skip(t, "bridges on: these checks open, type in, rename, remove, save and delete on City's sample chats, events and tasks; with the bridges on that would be her real WhatsApp, Google Calendar and Tasks.md (test_city_bridge_whatsapp, _calendar and _tasks cover the live cards)");
    return; }
  const rows = [...P().querySelectorAll('.waRow')];
  const rowOk = rows.every(r => r.querySelector('.av') && r.querySelector('.wm b').textContent && /^\d{4}$/.test(r.querySelector('.wt').textContent));
  ok('T30 ten chats, each with initials, name, last line and a four-digit time', rows.length === 10 && rowOk, rows.length + ' rows');
  const lr = P().querySelector('.waList').getBoundingClientRect(), lastR = rows[rows.length - 1].getBoundingClientRect();
  if (SHORT) { const wl = P().querySelector('.waList'), rh = rows[0].getBoundingClientRect().height, whole = rows.filter(r => { const b = r.getBoundingClientRect(); return b.top >= lr.top - .5 && b.bottom <= lr.bottom + .5; }).length;
    ok(`T30 on a short window at least four chats show whole and the list scrolls to the tenth (${W}x${H})`, whole >= 4 && wl.scrollHeight > wl.clientHeight && /auto|scroll/.test(getComputedStyle(wl).overflowY), whole + ' whole, rows ' + Math.round(rh) + ' high, list ' + Math.round(lr.height)); }
  else ok(`T30 all ten chats show without scrolling (${W}x${H})`, lastR.bottom <= lr.bottom + 1, Math.round(lastR.bottom) + ' of ' + Math.round(lr.bottom));
  const badgeOk = WA.every(c => { const r = P().querySelector(`.waRow[data-chat="${c.id}"]`); const b = r && r.querySelector('.wb'); return c.unread ? b && b.textContent === String(c.unread) : !b; });
  ok('T30 each badge shows that chat’s unread', badgeOk, WA.map(c => c.name + ' ' + c.unread).join(', '));
  const total = waTotal(), mc = $('menu').querySelector('[data-tool="whatsapp"] .n');
  ok('T30 the menu count is the total unread', total ? mc && mc.textContent === String(total) : !mc, total + ' / ' + (mc ? mc.textContent : 'none'));
  const target = WA.find(c => c.unread && c.id !== waOpenId) || WA[1];
  P().querySelector(`.waRow[data-chat="${target.id}"]`).click(); await wait(250);
  const bubs = [...P().querySelectorAll('.waMsgs .bub')];
  ok('T30 picking a chat shows its bubbles, newest last, and clears its badge', waOpenId === target.id && bubs.length === target.msgs.length && bubs[bubs.length - 1].textContent.startsWith(target.msgs[target.msgs.length - 1].text) && target.unread === 0 && !P().querySelector(`.waRow[data-chat="${target.id}"] .wb`), target.name + ', ' + bubs.length + ' bubbles');
  const photo = WA.find(c => c.msgs.some(m => m.text === '[Photo]'));
  P().querySelector(`.waRow[data-chat="${photo.id}"]`).click(); await wait(200);
  ok('T30 a photo shows as a "[Photo]" stand-in', [...P().querySelectorAll('.waMsgs .bub.ph')].some(b => b.textContent.startsWith('[Photo]')), photo.name);
  let inp = P().querySelector('.waReply input'); inp.value = 'Draft for ' + photo.name; inp.dispatchEvent(new Event('input'));
  P().querySelector(`.waRow[data-chat="${WA[0].id}"]`).click(); await wait(200);
  P().querySelector(`.waRow[data-chat="${photo.id}"]`).click(); await wait(200);
  inp = P().querySelector('.waReply input');
  ok('T30 a draft stays with its own chat', inp.value === 'Draft for ' + photo.name, inp.value);
  inp.value = 'x'.repeat(4000); inp.dispatchEvent(new Event('input'));
  const cnt = P().querySelector('.waReply .cnt');
  ok('T30 the count reads n/4000 and turns red at 4000; the box stops at 4000', cnt.textContent === '4000/4000' && cnt.classList.contains('limit') && inp.maxLength === 4000, cnt.textContent);
  inp.value = ''; inp.dispatchEvent(new Event('input'));
  { const other = WA.find(x => x.id !== waOpenId), u0 = other.unread, mine = waOf(waOpenId); waIncoming(other.name, 'Check message'); await wait(150); waIncoming(mine.name, 'Check message 2'); await wait(150);
    ok('T30 a message to a closed chat raises its badge; one to the open chat stays read', other.unread === u0 + 1 && mine.unread === 0 && P().querySelector(`.waRow[data-chat="${other.id}"] .wb`).textContent === String(u0 + 1), other.name + ' ' + other.unread + ', open ' + mine.unread); other.msgs.pop(); other.unread = u0; mine.msgs.pop(); waRender(); await wait(100); inp = P().querySelector('.waReply input'); }
  ok('T30 the language label reads Replies: and (auto) or a set language, both pencils and the x are there', /^Replies: \S+( \(auto\))?$/.test(P().querySelector('.waHead .lang').textContent.trim()) && (waOf(waOpenId).manual || /\(auto\)/.test(P().querySelector('.waHead .lang').textContent)) && /^Replies: /.test(P().querySelector('.waHead .lang').textContent) && !!P().querySelector('[data-a="lang"]') && !!P().querySelector('[data-a="rename"]') && !!P().querySelector('[data-a="dismiss"]'), P().querySelector('.waHead .lang').textContent);
  const keepPrompt = window.prompt; window.prompt = () => 'Renamed in check'; P().querySelector('[data-a="rename"]').click(); await wait(150); window.prompt = keepPrompt;
  const nameNow = P().querySelector('.waHead .who b').textContent;
  ok('T30 the rename pencil changes the name at once', nameNow.endsWith('Renamed in check'), nameNow);
  waOf(waOpenId).name = photo.id === 'laura' ? 'Laura' : photo.name; waRender();
  const quiet = WA.filter(c => c.id !== waOpenId).sort((a, b) => a.msgs[a.msgs.length - 1].time.localeCompare(b.msgs[b.msgs.length - 1].time))[0].id; // worked out from the times shown, not the code's own counter
  waIncoming('Rosa', 'Hola, are you in town next week?'); await wait(200);
  ok('T30 an 11th chat removes the one quiet longest that is not open', WA.length === 10 && !waOf(quiet) && !!waOf('rosa') && !!waOf(waOpenId), 'removed ' + quiet + ', ' + WA.length + ' chats');
  const openNow = waOpenId; P().querySelector('[data-a="dismiss"]').click(); await wait(200);
  ok('T30 the x closes the chat and opens the next', !waOf(openNow) && !!waOpenId && waOpenId !== openNow && !!P().querySelector('.waHead'), openNow + ' > ' + waOpenId);
  // T31 Calendar
  closePanel(); calState.y = new Date().getFullYear(); calState.m = new Date().getMonth(); calState.pick = null; calState.form = null; TOOLS.calendar(); await wait(700);
  const nowD = new Date(), dim = new Date(nowD.getFullYear(), nowD.getMonth() + 1, 0).getDate();
  ok(`T31 Calendar fills the screen beside the menu (${W}x${H})`, fillsBeside(), boxText());
  ok(`T31 Calendar is a wide card with the weekday heads and every day of this month (${W}x${H})`, P().classList.contains('wide') && P().querySelectorAll('.calGrid .dow').length === 7 && P().querySelectorAll('.cd[data-day]').length === dim, P().querySelectorAll('.cd[data-day]').length + ' days');
  ok('T31 today is marked', !!P().querySelector('.cd.today') && P().querySelector('.cd.today').dataset.day === dkey(nowD), '');
  const busy = [...P().querySelectorAll('.cd[data-day]')].find(c => evOn(c.dataset.day).length >= 3);
  const moreTxt = busy && busy.querySelector('.cc.more') ? busy.querySelector('.cc.more').textContent : '';
  ok('T31 a day with three or more events shows one line and "+N more"', !!busy && busy.querySelectorAll('.cc:not(.more)').length === 1 && moreTxt === '+' + (evOn(busy.dataset.day).length - 1) + ' more', moreTxt || 'no busy day');
  const tBtn = () => P().querySelector('[data-a="today"]');
  const greyed = tBtn().disabled; P().querySelector('[data-a="next"]').click(); await wait(200);
  const nextM = P().querySelector('.calTop h2').textContent, live = !tBtn().disabled; tBtn().click(); await wait(200);
  ok('T31 the arrows change the month; Today comes back and is greyed on this month', greyed && live && nextM !== P().querySelector('.calTop h2').textContent && tBtn().disabled, nextM + ' > ' + P().querySelector('.calTop h2').textContent);
  ok('T31 Refresh is there', !!P().querySelector('[data-a="refresh"]'), '');
  const dayK = dkey(new Date(nowD.getFullYear(), nowD.getMonth(), Math.min(dim, nowD.getDate() + 1)));
  P().querySelector(`.cd[data-day="${dayK}"] .cn`).click(); await wait(200);
  let f = P().querySelector('.calForm');
  ok('T31 a click on a day opens New event with that date', !!f && /New event/.test(f.textContent) && f.d0.value === dayK, f ? f.d0.value : 'no form');
  f.title.value = 'Check event'; f.t0.value = '1415'; f.t1.value = '1500'; f.querySelector('.pri').click(); await wait(200);
  const cell = P().querySelector(`.cd[data-day="${dayK}"]`), saved = CAL_EV.find(e => e.title === 'Check event');
  ok('T31 a saved new event is in its day', !!saved && evOn(dayK).includes(saved) && (cell.textContent.includes('Check event') || /more/.test(cell.textContent)), cell.textContent.slice(0, 60));
  { const chip = P().querySelector(`.cc[data-ev="${saved.id}"]`) || P().querySelector(`.cd[data-day="${dayK}"] .cc.more`); chip.click(); await wait(200);
    if (!chip.dataset.ev) { P().querySelector(`.calSide .row.ev[data-ev="${saved.id}"]`).click(); await wait(200); } } f = P().querySelector('.calForm');
  ok('T31 a click on an event opens Change event', !!f && /Change event/.test(f.textContent) && f.title.value === 'Check event', '');
  const del = () => P().querySelector('[data-a="delete"]');
  del().click(); await wait(100); const asked = /again/.test(del().textContent) && CAL_EV.includes(saved);
  del().click(); await wait(200);
  ok('T31 Delete asks for a second press and then removes it', asked && !CAL_EV.includes(saved), '');
  calState.form = { id: null, date: dayK }; calPanel(); await wait(150); f = P().querySelector('.calForm');
  const timeBoxes = [...P().querySelectorAll('.calForm input')].filter(i => i.type === 'time').length;
  f.title.value = 'Bad time'; f.t0.value = '1460'; f.querySelector('.pri').click(); await wait(100);
  const colonTxt = /\b\d{1,2}:\d{2}\b/.test(P().textContent) || [...P().querySelectorAll('input')].some(i => /\d:\d/.test(i.value));
  ok('T31 times are four-digit text, never a colon box; a bad time is refused', timeBoxes === 0 && !colonTxt && f.t0.maxLength === 4 && /four digits/.test(f.querySelector('.err').textContent) && !CAL_EV.some(e => e.title === 'Bad time'), f.querySelector('.err').textContent);
  { const evs2 = CAL_EV.filter(e => e.date.startsWith(dkey(nowD).slice(0, 7)) && e.t0).slice(0, 2); calState.form = null; calPanel(); await wait(100);
    calState.form = { id: evs2[0].id }; calPanel(); await wait(100); P().querySelector('.calForm').title.value = 'Typed but not saved';
    calState.form = { id: evs2[1].id }; calPanel(); await wait(100); const t2v = P().querySelector('.calForm').title.value;
    ok('T31 opening another event shows that event, never the text typed in the one before', t2v === evs2[1].title && evs2[0].title !== 'Typed but not saved', t2v); }
  calState.form = null;
  // T32 Tasks
  closePanel(); await wait(100); TOOLS.tasks(); await wait(700);
  const pt = P().getBoundingClientRect();
  const evRows = P().querySelectorAll('.tkWeek .row');
  { const p = P().getBoundingClientRect(), m = $('menu').getBoundingClientRect(), mid = (p.left + p.right) / 2, space = (m.right + W) / 2; ok(`T32 Tasks is wide and centered beside the menu (${W}x${H})`, p.width >= 760 && Math.abs(mid - space) <= W * .02, Math.round(p.width) + ' px wide, middle ' + Math.round(mid) + ', space middle ' + Math.round(space)); }
  ok('T32 open tasks first, then this week’s events with no tick box', P().querySelectorAll('.tkList .tk').length === TASKS.filter(t => !t[1]).length && evRows.length === weekEvents().length && [...evRows].every(r => !r.querySelector('.chk')) && !!(P().querySelector('.tkList').compareDocumentPosition(P().querySelector('.tkWeek')) & 4), evRows.length + ' events');
  const n0 = TASKS.filter(t => !t[1]).length, first = P().querySelector('.tk'), firstText = first.querySelector('.tx').textContent;
  first.querySelector('[data-a="tick"]').click(); await wait(100); const struck = first.classList.contains('done');
  await wait(600);
  ok('T32 a tick strikes the task, then it leaves the list', struck && TASKS.filter(t => !t[1]).length === n0 - 1 && ![...P().querySelectorAll('.tk .tx')].some(x => x.textContent === firstText), firstText);
  const tk2 = () => P().querySelector('.tk'); let t2 = tk2().querySelector('.tx').textContent;
  tk2().querySelector('[data-a="edit"]').click(); await wait(100); let ed = P().querySelector('.tkEdit');
  ed.value = 'Changed in the check'; ed.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await wait(100);
  const kept = tk2().querySelector('.tx').textContent === t2;
  tk2().querySelector('[data-a="edit"]').click(); await wait(100); ed = P().querySelector('.tkEdit');
  const edMax = ed.maxLength; ed.value = 'Changed in the check'; ed.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await wait(150);
  ok('T32 the pencil edits in place: Escape keeps the old text, Enter saves the new', kept && edMax === TASK_MAX && TASK_MAX === 400 && tk2().querySelector('.tx').textContent === 'Changed in the check', tk2().querySelector('.tx').textContent);
  const idx = +tk2().dataset.i; t2 = TASKS[idx][0]; const n1 = TASKS.length;
  tk2().querySelector('[data-a="del"]').click(); await wait(150);
  const bar = P().querySelector('.undo'), shownBar = !!bar && !bar.hidden && bar.textContent.includes('Deleted: ' + t2.slice(0, 20));
  P().querySelector('[data-a="undo"]').click(); await wait(150);
  ok('T32 the x deletes with an Undo bar, and Undo puts it back where it was', shownBar && TASKS.length === n1 && TASKS[idx][0] === t2 && P().querySelector('.undo').hidden, t2);
  tk2().querySelector('[data-a="del"]').click(); await wait(150); const gone = TASKS.length === n1 - 1;
  await wait(9000); const stillThere = !P().querySelector('.undo').hidden; await wait(1600);
  ok('T32 the Undo bar stays about 10 seconds, then goes by itself', gone && stillThere && P().querySelector('.undo').hidden, 'at 9 s ' + (stillThere ? 'shown' : 'gone'));
  TASKS.splice(idx, 0, [t2, false]); tasksPanel(); await wait(100);
  const fi = P().querySelector('.fld input'); fi.value = 'Added in the check'; P().querySelector('.fld button').click(); await wait(150);
  const rowsNow = [...P().querySelectorAll('.tk .tx')].map(x => x.textContent);
  ok('T32 Add puts the new task last, as hers; the box stops at 400', TASKS[TASKS.length - 1][0] === 'Added in the check' && rowsNow[rowsNow.length - 1] === 'Added in the check' && P().querySelector('.fld input').maxLength === 400, rowsNow.join(' | '));
  const h2t = P().querySelector('h2').textContent, nOpen = TASKS.filter(t => !t[1]).length, nW = weekEvents().length;
  ok('T32 the title counts tasks and events; at most six events, each with a calendar mark', h2t === `Tasks (${nOpen + nW})` && nW <= 6 && P().querySelectorAll('.tkWeek .row').length === nW && [...P().querySelectorAll('.tkWeek .row')].every(r => r.querySelector('.calm svg')), h2t + ', ' + nW + ' events');
  TASKS.pop(); TASKS.forEach(t => { if (t[0] === 'Changed in the check') t[0] = firstText === 'Renew car registration' ? 'Pick a colour grade for the river footage' : 'Renew car registration'; if (t[0] === firstText) t[1] = false; });
  // T36 Also in this neighborhood
  closePanel(); const bad = [];
  for (const v of VIEWS) { const ns = nodesOfView(v).filter(n => n.type !== 'tbu'); if (ns.length < 2) continue;
    nodePanel(ns[0].id); await wait(60);
    const hs = [...P().querySelectorAll('h3')].map(h => h.textContent), chips = [...P().querySelectorAll('.links button')].map(b => b.dataset.node);
    if (!hs.includes('Also in this neighborhood') || hs.includes('Linked buildings') || chips.length !== ns.length - 1 || !ns.slice(1).every(n => chips.includes(n.id))) bad.push(v.id + ' ' + chips.length + '/' + (ns.length - 1));
    P().querySelector(`.links button[data-node="${ns[1].id}"]`).click(); await until(() => P().classList.contains('open') && P().querySelector('h2') && P().querySelector('h2').textContent === ns[1].label, 9000);
    if (P().querySelector('h2').textContent !== ns[1].label) bad.push(v.id + ' click showed ' + (P().querySelector('h2') && P().querySelector('h2').textContent) + ' on ' + (cur && cur.view.id) + (P().classList.contains('open') ? '' : ' (closed)')); }
  ok('T36 every card shows "Also in this neighborhood" with every other card of its section, and a click opens it', bad.length === 0, bad.join(', ') || 'all sections');
  closePanel();
  // T33 the data center: all five labels (five since the two network tools became one, 2026-12-13) on the white building, shown, and no two tags overlap, at three moments of the loop
  await show('system'); const dcRes = [];
  for (const k of [.02, .2, .5, .8]) { cur.video.currentTime = cur.video.duration * k; await wait(1600);
    const sys = cur.labels.filter(l => !l.lot && !l.ptr && !l.lotsCap), shownL = sys.filter(l => l.a > .6);
    const boxes = shownL.map(l => l.el.querySelector('.tag').getBoundingClientRect()); let lap = 0;
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) lap++; }
    dcRes.push([k, sys.length, shownL.length, lap, sys.filter(l => l.a <= .6).map(l => l.id + ' y' + Math.round(l.y) + ' fz' + (l.fz || 0).toFixed(2) + ' under ' + (hitsFixed(l.x - 10, l.y - 10, 20, 20) || '')).join(',')]); }
  ok(`T33 the data center shows all five labels with no tags overlapping, at three moments (${W}x${H})`, dcRes.every(r => r[1] === 5 && r[2] >= 5 && r[3] === 0) && dcRes.some(r => r[2] === 5), dcRes.map(r => Math.round(r[0] * 100) + '%: ' + r[2] + ' of ' + r[1] + ' shown, ' + r[3] + ' overlaps' + (r[4] ? ' hidden ' + r[4] : '')).join(' | '));
  // T34 Personal Core on his jersey clip (fix pass 2026-11-15); T35 Drone on his San Andres flight
  setHour(12); const pcOn = await show('personal'), pcFilm = decodeURIComponent(cur.video.currentSrc.split('/').pop()), dr = VIEW_OF('drone').clips[0];
  ok('T34 Personal Core plays its jersey clip by day, with its track', pcOn && cur.c.clip === 'personal' && pcFilm === 'c4k-personal-day-loop.mp4' && !!cur.tr.pts['philly-sports'], cur.c.clip + ', ' + pcFilm);
  ok('T35 Drone plays its own flight, captioned with the real place', dr.clip === 'drone' && (dr.place + dr.sub).trim().length > 0 && !!TRACKS.drone, dr.place + ', ' + dr.sub);
  closePanel(); goHome(); await homeShown();
}
// T39 to T46: SPEC 1.7.0 (C40 to C46)
async function newTests(ok, wait, until, show, homeShown, visible, setHour, duskH) {
  const P = () => panel;
  // T39 no night lights anywhere
  if (wantT('T39')) { setHour(22); let lit = 0;
    for (const v of [HOME, ...VIEWS]) { closePanel(); goView(v.id, { t: 1 }); await until(() => cur && cur.view.id === v.id && cur.op > .5, 8000); await wait(600); lit += grade.lights + layers.reduce((n, L) => n + (L.lights ? L.lights.length : 0) + (L.city ? L.city.length : 0), 0); }
    ok('T39 at 2200 no night light is drawn on Home or in any neighborhood, and no clip carries light points', lit === 0 && ![...HOME.clips, ...VIEWS.flatMap(v => v.clips)].some(c => TRACKS[c.clip] && TRACKS[c.clip].lights && TRACKS[c.clip].lights.length) && !document.querySelector('.beam'), lit + ' lights'); setHour(12); }
  // T40 Google News, wide and centered, laid out like hers. Inside her app the node opens her own card (#card-panel), so that box is
  // measured; the story and sample checks are only for The City's sample card, which shows when no live connections are on.
  if (wantT('T40')) { const her = hostNode(), box = () => her ? $('card-panel') : P(); closePanel(); cityOpenNode('google-news'); await until(() => (her ? !box().hidden : box().classList.contains('open')) && box().querySelector('.gn-tabs'), 6000); await wait(900);
    const p = box().getBoundingClientRect(), m = $('menu').getBoundingClientRect(), mid = (p.left + p.right) / 2, space = (m.right + W) / 2;
    ok(`T40 Google News opens wide and centered beside the menu (${W}x${H})`, p.width >= 900 && Math.abs(mid - space) <= W * .02, Math.round(p.width) + ' px, middle ' + Math.round(mid) + ' of ' + Math.round(space));
    const tabs = [...box().querySelectorAll('.gn-tabs .gn-tab')].map(t => t.textContent), cats = box().querySelectorAll('.gn-cats .gn-tab').length;
    ok('T40 the tab row (Home, For you, Following) and the category row', tabs.join() === 'Home,For you,Following' && cats >= 6, tabs.join(',') + ', ' + cats + ' categories');
    if (!her) { const st = [...P().querySelectorAll('.gn-story')], badSt = st.filter(s => { const rel = [...s.querySelectorAll('.gn-rel')]; const rr = rel.map(r => r.getBoundingClientRect());
      return !s.querySelector('.gn-head') || !s.querySelector('.gn-lead .gn-src-name') || !s.querySelector('.gn-lead .gn-time') || rel.length !== 3 || !(rr[1].left > rr[0].left && rr[2].left > rr[1].left && Math.abs(rr[0].top - rr[2].top) < 4) || !/^See more headlines & perspectives$/.test((s.querySelector('.gn-more') || {}).textContent || ''); });
    ok('T40 story groups: headline, source and time, three related side by side, "See more headlines & perspectives"', st.length >= 3 && badSt.length === 0, st.length + ' groups' + (badSt.length ? ', ' + badSt.length + ' wrong' : ''));
    ok('T40 it is marked sample and no time shows a colon', !!P().querySelector('.sample') && !/\b\d{1,2}:\d{2}\b/.test(P().textContent), ''); }
    closePanel(); }
  // T41 every clip and background. The real film is its own listed size (FILM_SIZES); the track list lays each out as the 3840 by 1080 strip the tags are
  // placed by, 30 track points a second (the list's own count: eleven of the films run at 24), with a crossfade loop. Every background is 3840 by 1080.
  if (wantT('T41')) { const bad = [];
    for (const c of [...HOME.clips, ...VIEWS.flatMap(v => v.clips)]) { const t = TRACKS[c.clip]; if (!t || t.w !== 3840 || t.h !== 1080 || t.fps !== 30 || t.loop !== 'xf' || !(t.xf > 0)) bad.push(c.clip + ' in the track list'); const f = await filmSizeFault(c.clip, until); if (f) bad.push(f); }
    for (const k of ['calendar', 'tasks', 'whatsapp']) { const im = new Image(); im.src = '../assets/bg-' + k + '.jpg'; await until(() => im.complete, 5000); if (im.naturalWidth !== 3840 || im.naturalHeight !== 1080) bad.push('bg-' + k + ' ' + im.naturalWidth + 'x' + im.naturalHeight); }
    ok('T41 every film is its own listed size, the track list lays each out as a 3840 by 1080 strip at 30 points a second with a crossfade loop, and each background is 3840 by 1080', bad.length === 0, bad.join(', ') || 'all'); }
  // T42 no live blur; every panel glossy; speed 1; frames on time
  if (wantT('T42')) { const blur = [...document.querySelectorAll('*')].filter(e => { const cs = getComputedStyle(e); return (cs.backdropFilter && cs.backdropFilter !== 'none') || (cs.webkitBackdropFilter && cs.webkitBackdropFilter !== 'none') || /blur/.test(cs.filter); });
    ok('T42 no live blur anywhere in the page', blur.length === 0, blur.map(e => e.id || e.className).slice(0, 8).join(', ') || 'none');
    closePanel(); goHome(); await homeShown(); TOOLS.calendar(); await wait(900);
    const gl = [...document.querySelectorAll('.glass, #menu button, #panel, .hpin .tag')].filter(e => visible(e));
    const flat = gl.filter(e => { const cs = getComputedStyle(e); return !/linear-gradient/.test(cs.backgroundImage) || !/inset/.test(cs.boxShadow) || cs.borderTopColor === 'rgba(0, 0, 0, 0)'; });
    ok('T42 every panel has its sheen and rim', gl.length > 5 && flat.length === 0, flat.map(e => e.id || e.className).slice(0, 8).join(', ') || gl.length + ' panels'); closePanel();
    await show('financial'); await wait(1500);
    ok('T42 the footage plays at its real speed', cur.video.playbackRate === 1 && RATE === 1, 'rate ' + cur.video.playbackRate);
    const ts = []; const v = cur.video; let on = true; const cb = (now, md) => { ts.push(md.mediaTime); if (on) v.requestVideoFrameCallback(cb); }; v.requestVideoFrameCallback(cb);
    await wait(20000); on = false;
    let late = 0; for (let i = 1; i < ts.length; i++) { const d = ts[i] - ts[i - 1]; if (d > 1.5 / 30 && d < 1) late++; }
    ok(`T42 over 20 seconds fewer than 2 in 100 video frames arrive late (${W}x${H})`, ts.length > 400 && late / ts.length < .02, ts.length + ' frames, ' + late + ' late'); }
  // T43 no reserved lots anywhere
  if (wantT('T43')) { await show('drone'); openSection('drone'); await wait(800); const txt = document.body.innerText;
    ok('T43 no reserved lot: no lot pin or caption, none on Home, no "reserved lot" text', !document.querySelector('.lot') && !/reserved lot/i.test(txt) && !cur.labels.some(l => /^tbu/.test(l.id)) && ![...document.querySelectorAll('#hpins .hpin')].some(p => /^tbu/.test(p.dataset.node)), ''); closePanel(); }
  // T44 Calendar, Tasks and WhatsApp over their own stills, which drift, and stand still under reduced motion
  if (wantT('T44')) { await show('cartagena'); const seen = [], RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
    for (const k of ['calendar', 'tasks', 'whatsapp']) { TOOLS[k](); await wait(1500); const im = $('toolbg').querySelector('img'), t0 = getComputedStyle(im).transform; await wait(3000); const t1 = getComputedStyle(im).transform;
      seen.push([k, $('toolbg').classList.contains('on') && visible($('toolbg')), (im.getAttribute('src') || '').split('/').pop(), t0 !== t1]); closePanel(); await wait(300); }
    const files = seen.map(s => s[2]);
    ok('T44 Calendar, Tasks and WhatsApp each show their own still, different from each other and from the footage, and it ' + (RM ? 'stands still [reduced motion on]' : 'drifts'), seen.every(s => s[1] && s[3] === !RM) && files.join() === 'bg-calendar.jpg,bg-tasks.jpg,bg-whatsapp.jpg' && !files.includes(TRACKS[cur.c.clip].file), seen.map(s => s[0] + ' ' + s[2] + (s[1] ? '' : ' hidden') + (s[3] ? ' drifts' : ' still')).join(' | ')); }
  // T45 City plays at every hour and keeps its three labels on screen
  if (wantT('T45')) { const cv = document.createElement('canvas'); cv.width = 96; cv.height = 27; const cg = cv.getContext('2d', { willReadFrequently: true });
    const grab = () => { cg.drawImage(cur.video, 0, 0, 96, 27); return cg.getImageData(0, 0, 96, 27).data; };
    const res = [];
    for (const h of [12, duskH, 22]) { setHour(h); closePanel(); await show('cartagena'); checkClipForHour(); await until(() => cur.c === clipFor(VIEW_OF('cartagena'), grade.u) && cur.video.readyState >= 2 && cur.op > .5, 8000); await wait(500);
      const a = grab(); await wait(3000); const b = grab(); let d = 0; for (let i = 0; i < a.length; i += 4) d += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]); res.push([(+h).toFixed(1), cur.c.clip, d / (a.length / 4)]); }
    ok('T45 City\'s picture changes over 3 seconds at 1200, at sunset and at 2200', res.every(r => r[2] > 1.5), res.map(r => r[0] + ' ' + r[1] + ' ' + r[2].toFixed(1)).join(' | '));
    setHour(12); closePanel(); await show('cartagena'); const lab = [];
    for (const k of [.1, .45, .8]) { cur.video.currentTime = cur.video.duration * k; await wait(1500); lab.push(cur.labels.filter(l => l.a > .6).length + ' of ' + cur.labels.length); }
    ok(`T45 at three moments of the day loop all three City labels are on screen (${W}x${H})`, lab.every(s => s === '3 of 3'), lab.join(' | ')); }
  // T46 every view on a new clip, each film its own listed size (FILM_SIZES)
  if (wantT('T46')) { const old = [...HOME.clips, ...VIEWS.flatMap(v => v.clips)].filter(c => !TRACKS[c.clip] || !/^c4k-/.test(TRACKS[c.clip].file) || TRACKS[c.clip].w !== 3840 || /^(city-|opus-)/.test(c.clip) || ['art-to-city', 'across-the-bridge', 'constitution'].includes(c.clip));
    const bad = old.map(c => c.clip + ' is old'); for (const c of [...HOME.clips, ...VIEWS.flatMap(v => v.clips)]) { const f = await filmSizeFault(c.clip, until); if (f) bad.push(f); }
    ok('T46 every view plays a new clip, 3840 wide and its own listed size, none of the old clips or tracks', bad.length === 0, bad.join(', ') || 'all new'); }
  setHour(12); closePanel(); goHome(); await homeShown();
}

