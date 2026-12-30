// Where the names stand, on Home and in a section (R-SCR-90). Khadijah's own places come first: Home's stacks (homeSlots),
// the spots of parts/tag-spots.js (lit ground by night, clear of the heads on her films), and in Google and Personal Core the thing
// on the film that the name follows. They are used on any window where every name on show is whole there and touches no part of the
// page, no open card and no other name. Where they are not, fit-screen.js places the names in the room that is left. All names on
// show stand the one way or the other: settled when the window, a card or the title changes, never from picture to picture.
// Loaded after app.js, tag-spots.js and fit-screen.js, before the page starts. fit-screen.js itself knows none of this.
'use strict';
const CARD_ROOM = 452; // px a card takes at the right of a section: kept clear while there is room
const OPEN_CARDS = '#panel.open, #card-panel:not([hidden]), #debate-panel:not([hidden])'; // the page's cards that are open now
const TAG_CLEAR = 6, REPLY_CLEAR = 4; // px between a name and whatever it must not touch; and the ground of her reply
const stemOf = ease => Math.round(12 + (FXSTEM - 12) * ease); // the stem shortens when the spaces close up
// what a name of w by h px needs round its dot: the name over its stem, the dot with its ring under it
const tagReach = (w, h, stem) => ({ l: 21, r: w - 14, t: h + 4 + stem, b: 21 });

function placeLabels(L, layer) {
  const held = L.labels.filter(l => !l.ptr), n = held.length; if (!n) return;
  newRoom(); if (L.fit) L.fit.off();
  const size = Object.keys(FXSPOTS).map(Number).sort((a, b) => a - b).find(k => k >= n);
  L.fit = fitScreen.nodes(layer, {
    groups: held.map(l => [l.el.querySelector('.tag')]), loose: true, spots: size && FXSPOTS[size].slice(0, n), clear: CARD_ROOM, cards: OPEN_CARDS,
    ext: (w, h, ease) => tagReach(w, h, stemOf(ease)),
    draw: (at, ease) => { L.plan = { at: at.map(g => g[0]), stem: stemOf(ease) }; settleLabels(L); }
  });
}
// Her own places while they are clear, else the plan. Asked again by app.js when the title under the names has changed.
function settleLabels(L) {
  if (!L.plan) return;
  const held = L.labels.filter(l => !l.ptr), own = ownPlaces(L, held), aside = own ? [] : planOffHeads(L, held);
  held.forEach((l, i) => {
    const film = !!own && !l.fx, was = l.onFilm; l.onFilm = film; l.own = own ? own[i].boxes : null; l.at = own ? own[i].at : aside[i] ? aside[i].at : L.plan.at[i];
    l.aside = aside[i] ? aside[i].boxes : null;
    l.el.classList.toggle('fx', !film);
    if (film) { if (!was) l.key = null; return; } // updateLabels draws it, picture by picture
    const stem = own ? FXSTEM : L.plan.stem, s = l.el.querySelector('.stem').style, t = l.el.querySelector('.tag').style;
    s.height = stem + 'px'; s.top = s.bottom = s.background = ''; t.bottom = stem + 4 + 'px'; t.top = t.left = '';
  });
}
const pageBox = r => [r.left, r.top, r.right, r.bottom];
const boxesMeet = (a, b, gap) => a.some(q => b.some(p => q[0] < p[2] + gap && p[0] < q[2] + gap && q[1] < p[3] + gap && p[1] < q[3] + gap));
const labelsAt = () => { const e = $('labels'), r = e.getBoundingClientRect(); layerTab(e, r); return { x: r.left, y: r.top - e.scrollTop }; };
// a layer that scrolls is a Tab stop (fit-screen.js), but not while an open card covers all of it: nothing of it could be seen
function layerTab(layer, r) {
  if (!layer.classList.contains('scrolls')) return;
  const hid = [...document.querySelectorAll(OPEN_CARDS)].some(c => { const q = c.getBoundingClientRect(); return q.left <= r.left + 24 && q.top <= r.top + 24 && q.right >= r.right - 24 && q.bottom >= r.bottom - 24; });
  const stop = hid ? '-1' : '0'; if (layer.getAttribute('tabindex') !== stop) layer.setAttribute('tabindex', stop);
  if (hid && document.activeElement === layer) layer.blur();
}
// The names' room (R-SCR-90): the card area as it is while her reply shows at its full height, whether she speaks or not, so that no name
// is placed anew for it. The browser lays the page out with an empty block of that height in her reply's place, and the layer keeps the
// height that is left (tag-places.css). reply is the ground her words can take, in the page's px. True when the room is another one.
const ROOM = { high: 0, reply: null };
function newRoom() {
  const cmd = $('cmd'), foot = $('bar').getBoundingClientRect().top - 12, c = cmd.getBoundingClientRect(), css = getComputedStyle($('reply'));
  ROOM.reply = [c.left + parseFloat(css.marginLeft), foot - parseFloat(css.maxHeight), c.right - parseFloat(css.marginRight), foot];
  const high = whileQuiet(() => { cmd.classList.add('brim'); const h = fitScreen.area.offsetHeight; cmd.classList.remove('brim'); return h; });
  if (!high || high === ROOM.high) return false;
  ROOM.high = high; document.body.style.setProperty('--her-names', high + 'px'); return true;
}
// f() with the page as it stands while she says nothing: her reply lifts the title, can push it beside the menu and makes the names'
// layer lower, and is gone in a moment. No name moves for it, so all three are judged without it.
function whileQuiet(f) {
  const c = $('cmd').classList, right = $('menu').getBoundingClientRect().right, titles = ['place', 'homeHead'].map(id => $(id)), was = titles.map(e => e.className);
  c.add('quiet');
  try {
    for (const e of titles) if (e.offsetHeight > 1) { e.classList.remove('beside'); e.classList.toggle('beside', e.getBoundingClientRect().left > right); }
    return f();
  } finally { titles.forEach((e, i) => { e.className = was[i]; }); c.remove('quiet'); }
}
const PARTS = ['menu', 'sys', 'pill', 'cbHerWarn', 'place', 'homeHead', 'bar', 'events', 'restartBtn', 'stopBtn', 'settingsBtn'];
// every name's boxes lie whole on the page beside the menu, clear of its parts and of one another
function allClear(names, room) {
  const parts = PARTS.map(id => $(id)).filter(Boolean).map(e => pageBox(e.getBoundingClientRect())).filter(b => b[2] - b[0] > 2 && b[3] - b[1] > 2);
  const whole = b => b[0] >= room.left && b[2] <= room.right && b[1] >= 0 && b[3] <= innerHeight;
  return names.every((q, i) => q.every(whole) && !boxesMeet(q, parts, TAG_CLEAR) && !boxesMeet(q, [ROOM.reply], REPLY_CLEAR) && !names.some((o, j) => j > i && boxesMeet(q, o, TAG_CLEAR)));
}
const crowded = layer => layer.classList.contains('scrolls') || layer.offsetHeight < ROOM.high - 1; // no room to choose from
// Each name's own place, { at: its dot in the layer's px, boxes: all it covers in the page's px }, or null when one of them is not clear
function ownPlaces(L, held) {
  const layer = $('labels');
  const tags = held.map(l => l.el.querySelector('.tag')), sizes = tags.map(t => ({ w: t.offsetWidth, h: t.offsetHeight }));
  return whileQuiet(() => {
    if (crowded(layer)) return null;
    const room = layer.getBoundingClientRect(), fixed = held.filter(l => l.fx), spot = fixed.length ? ownSpots(L, fixed, sizes) : [], film = FXFILM[L.c.clip];
    if (film) offHeads(L, film, spot, fixed.map(l => sizes[held.indexOf(l)]), room, FXSTEM, film.keep);
    const out = held.map((l, i) => l.fx ? spot[fixed.indexOf(l)] && around(spot[fixed.indexOf(l)], sizes[i], FXSTEM) : onFilm(L, l, sizes[i]));
    if (out.some(q => !q) || !allClear(out.map(q => q.boxes), room)) return null;
    return out.map(q => ({ at: { x: q.dot.x - room.left, y: q.dot.y - room.top }, boxes: q.boxes }));
  });
}
const around = (dot, q, stem) => ({ dot, boxes: [[dot.x - 14, dot.y - stem - 4 - q.h, dot.x - 14 + q.w, dot.y - stem - 4], [dot.x - 11, dot.y - stem - 4, dot.x + 11, dot.y + 11]] });
// the dots of the section's fixed spots, in the page's px (parts/tag-spots.js has the tables and the sums)
function ownSpots(L, fixed, sizes) {
  const beside = $('place').classList.contains('beside'), cls = beside ? 's' : W > 2600 ? 'w' : 'n', night = !!(/-night$/.test(L.c.clip) || L.c.native);
  const th = sizes[0].h, tw = beside ? Math.max(...sizes.map(q => q.w)) : 200;
  const bar = $('bar').getBoundingClientRect(), g = { W, H, th, tw, cramped: beside, aL: Math.max($('menu').getBoundingClientRect().right + 34, 270), yT: beside ? Math.round($('sys').getBoundingClientRect().bottom + 8) : 132, place: $('place').getBoundingClientRect(), bar };
  g.text = ROOM.reply;
  return tagSpots(L.view.id, cls, fixed.length, night, g).map(sp => { const p = tagSpotXY(sp, g); return { x: p.x + 14, y: p.y + th + 4 + FXSTEM }; });
}
// The spots on a film that shows faces, one after another put off them where the film stands in this window: clear of the page's parts,
// of her reply and of the other names, and off the ground where a card opens while there is room beside it; null where there is no room.
function offHeads(L, film, spots, sizes, room, stem, keep) {
  const M = layout(L), was = spots.slice(), box = (dot, i) => around(dot, sizes[i], stem).boxes;
  spots.forEach((at, i) => {
    const free = b => (!keep || b.every(q => q[3] <= room.bottom)) && !spots.some((o, j) => j !== i && boxesMeet(b, box(o || was[j], j), TAG_CLEAR));
    const look = right => tagSpotOffHeads(at, film, M, dot => box(dot, i), b => free(b) && allClear([b], { left: room.left, right }), keep);
    spots[i] = look(Math.min(room.right, W - CARD_ROOM)) || look(room.right);
  });
}
// The plan of fit-screen.js knows no faces: a name it puts on one steps aside, the others stay. For each such name { at, boxes } as in
// ownPlaces; nothing for the others, for one that finds no room, and while the layer scrolls.
function planOffHeads(L, held) {
  const film = FXFILM[L.c.clip], layer = $('labels'); if (!film || layer.classList.contains('scrolls')) return [];
  const sizes = held.map(l => { const t = l.el.querySelector('.tag'); return { w: t.offsetWidth, h: t.offsetHeight }; });
  return whileQuiet(() => {
    const room = layer.getBoundingClientRect(), was = L.plan.at.map(p => ({ x: room.left + p.x, y: room.top + p.y })), spots = was.slice();
    offHeads(L, film, spots, sizes, room, L.plan.stem, true);
    return spots.map((p, i) => p && p !== was[i] ? { at: { x: p.x - room.left, y: p.y - room.top }, boxes: around(p, sizes[i], L.plan.stem).boxes } : null);
  });
}
// all the ground a name covers while it follows the film once round the loop; null when the film loses the thing on the way
function onFilm(L, l, q) {
  const pts = L.tr.pts[l.id], M = layout(L), xs = [], ys = [];
  for (let i = 0; i < pts.length; i += 2) { if (pts[i] < 0) return null; xs.push(M.tx + pts[i] * M.s); ys.push(M.ty + pts[i + 1] * M.s); }
  const left = Math.min(...xs), right = Math.max(...xs), top = Math.min(...ys), foot = Math.max(...ys), a = around({ x: left, y: top }, q, FILM_STEM).boxes[0];
  if (top - FILM_STEM - 64 <= 116) return null; // updateLabels would hang the name under its dot
  return { dot: { x: left, y: top }, boxes: [[a[0], a[1], a[2] + right - left, a[3] + foot - top], [left - 11, top - FILM_STEM - 4, right + 11, foot + 11]] };
}
const FILM_STEM = 54; // the stem of the first name on a film (updateLabels)
// a name lies under an open card: one that follows the film where it is in this picture, not all the ground it covers in a loop
function tagUnder(L, l) {
  let on = l.own || l.aside; if (!on) return !!L.fit && L.fit.under(l.el.querySelector('.tag'));
  const open = [...document.querySelectorAll(OPEN_CARDS)]; if (!open.length) return false;
  if (l.onFilm && l.x != null) { const t = l.el.querySelector('.tag'); on = around({ x: l.x, y: l.y }, { w: t.offsetWidth, h: t.offsetHeight }, FILM_STEM).boxes; }
  return open.some(c => boxesMeet(on, [pageBox(c.getBoundingClientRect())], -1));
}

// ---- Home: the same, group by group ----
const HOME_AT = {}, HOME_PLAN = { at: null, fit: null }; // view id -> {x, y}: the middle of its group, in the layer's px
function homePlaces() { return HOME_AT; }
const homePins = () => [...$('hpins').children].map(g => ({ g, pins: [...g.querySelectorAll('.hpin')] })).filter(q => q.pins.length);
function placeHome(hp) {
  newRoom(); if (HOME_PLAN.fit) HOME_PLAN.fit.off();
  HOME_PLAN.fit = fitScreen.nodes(hp, {
    groups: homePins().map(q => q.pins.map(p => p.querySelector('.tag'))), stacks: 4,
    ext: (w, h) => ({ l: 10, r: 14 + w, t: h / 2, b: h / 2 }), // the name stands right of its dot
    draw: at => { HOME_PLAN.at = at; settleHome(); }
  });
}
function settleHome() {
  if (!HOME_PLAN.at || !document.body.classList.contains('home')) return;
  const hp = $('hpins'), sets = homePins(), px = (p, k) => parseFloat(p.style.getPropertyValue(k)) || 0;
  const own = whileQuiet(() => {
    if (crowded(hp)) return null;
    FXSLOT.k = ''; const S = homeSlots(), room = hp.getBoundingClientRect(); if (sets.some(q => !S[q.g.dataset.v])) return null;
    const names = sets.flatMap(q => q.pins.map(p => { const c = S[q.g.dataset.v], t = p.querySelector('.tag'), x = c.x + px(p, '--dx'), y = c.y + px(p, '--dy'); return [[x - 10, y - t.offsetHeight / 2, x + 14 + t.offsetWidth, y + t.offsetHeight / 2]]; }));
    return allClear(names, room) && Object.fromEntries(sets.map(q => { const c = S[q.g.dataset.v]; return [q.g.dataset.v, { x: c.x - room.left, y: c.y - room.top }]; }));
  });
  sets.forEach((q, i) => {
    if (own) { HOME_AT[q.g.dataset.v] = own[q.g.dataset.v]; return; } // homeSlots has set each name's place in its group
    const at = HOME_PLAN.at[i], n = at.length, mid = k => Math.round(at.reduce((sum, p) => sum + p[k], 0) / n), m = HOME_AT[q.g.dataset.v] = { x: mid('x'), y: mid('y') };
    q.pins.forEach((p, j) => { p.style.setProperty('--dx', at[j].x - m.x + 'px'); p.style.setProperty('--dy', at[j].y - m.y + 'px'); });
  });
}
// A part of the page has another size (the letters have loaded, a longer title, a battery in the readout): the names are settled again.
// In another room they are planned afresh, never from where they stood: the same window always gives the same places.
function settleNames() {
  if (typeof cur === 'undefined' || !cur) return; const home = cur.view.home;
  if (!newRoom()) { if (home) settleHome(); else settleLabels(cur); return; }
  if (home && HOME_PLAN.fit) placeHome($('hpins')); else if (!home) placeLabels(cur, $('labels'));
}
fitScreen.onArea(settleNames);
// her reply takes the mouse only while it is longer than its box and scrolls (tag-places.css): else a click goes to what is behind it
{
  const her = $('reply'), look = () => her.classList.toggle('scrolls', her.scrollHeight > her.clientHeight + 1);
  if (window.ResizeObserver) new ResizeObserver(look).observe(her); new MutationObserver(look).observe(her, { childList: true, characterData: true, subtree: true });
}
if (window.ResizeObserver) { // the badge, the event line and the buttons come later than this file
  const parts = new ResizeObserver(settleNames), seen = new Set();
  const look = () => PARTS.map(id => $(id)).forEach(e => { if (e && !seen.has(e)) { seen.add(e); parts.observe(e); } });
  look(); for (const id of ['pill', 'fitLog', 'fitButtons']) new MutationObserver(look).observe($(id), { childList: true, subtree: true });
}
