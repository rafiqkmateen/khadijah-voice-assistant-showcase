// The City page script, the menu with its clock and idle return, and the Home they open. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- menu
// Her real menu (user guide "What you see"; her requirements for the menu): headed Sections; Home with a house mark, the eight
// sections each with its coloured dot, a thin line, then Calendar, Tasks and WhatsApp each with a small mark. The part you are in is
// lit; Tasks and Calendar blink when their list changes while you are elsewhere; WhatsApp shows its unread count; Up and Down move.
const ICON = {
  home: '<path d="M4 11l8-7 8 7M6 10v9h12v-9"/>',
  calendar: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  tasks: '<path d="M10 7h10M10 12h10M10 17h10M4 7l1.5 1.5L8 6M4 12l1.5 1.5L8 11M4 17l1.5 1.5L8 16"/>',
  whatsapp: '<path d="M5 19l1.2-3.6A7.5 7.5 0 1 1 9 18.4L5 19z"/>'
};
const ico = k => `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg>`;
function menuLit(viewId) {
  const key = panel.classList.contains('open') && panel.dataset.tool ? panel.dataset.tool : (viewId || (cur && cur.view.id) || 'home');
  $('menu').querySelectorAll('button').forEach(b => b.classList.toggle('on', (b.dataset.v || b.dataset.tool) === key));
  const lit = $('menu').querySelector('button.on'); if (lit) lit.setAttribute('aria-current', 'page');
  if (lit && $('menu').classList.contains('scrolls')) lit.scrollIntoView({ block: 'nearest' }); // a scrolling menu shows the part you are in
  $('menu').querySelectorAll('button:not(.on)').forEach(b => b.removeAttribute('aria-current'));
}
// something changed for a tool while it is not on screen: its row blinks until it is opened
function menuChanged(tool) { if (!(panel.classList.contains('open') && panel.dataset.tool === tool)) { const b = $('menu').querySelector(`[data-tool="${tool}"]`); b && b.classList.add('blink'); } }
function menuSeen(tool) {
  const b = $('menu').querySelector(`[data-tool="${tool}"]`); b && b.classList.remove('blink');
}
function menuCount() { const b = $('menu').querySelector('[data-tool="whatsapp"]'); if (!b) return; let n = b.querySelector('.n'); const t = waTotal(); if (!t) { n && n.remove(); return; } if (!n) { n = document.createElement('span'); n.className = 'n'; b.appendChild(n); } n.textContent = t; }
(function () {
  const m = $('menu');
  // the small place word under each menu entry: his saved words (config.json "page_words" "menu_places", by view id,
  // "home", and "calendar", "tasks", "whatsapp" for the three tools), else none (separation batch 6, fix 7). The city's
  // line is read under its view id ("cartagena"). WhatsApp says "Off" while config.json "whatsapp_enabled" is not true
  // (window.WA_ON, from template-config.js; fix 11).
  const MPLACE = TPL ? TPL.menuPlace : (((globalThis.PAGE_WORDS || {}).menu_places) || {});
  const MHOME = TPL ? TPL.homeWord : (MPLACE.home || '');
  const TW = TPL ? TPL.toolWords : { calendar: MPLACE.calendar || '', tasks: MPLACE.tasks || '', whatsapp: MPLACE.whatsapp || '' };
  const WA_WORD = window.WA_ON === false ? 'Off' : TW.whatsapp;
  m.innerHTML = '<button type="button" data-v="home" style="--c:rgba(255,255,255,.7)"><b>' + ico('home') + 'Home</b><small>' + MHOME + '</small></button>' +
    VIEWS.map(v => `<button type="button" data-v="${v.id}" style="--c:${TONE[v.group]}"><b>${v.group}</b><small>${MPLACE[v.id] || ''}</small></button>`).join('') + (!TPL || Object.keys(TOOLS).length ? '<i class="sep"></i>' : '') + // on a copy made by Setup the line, and each row under it, only for a tool that is there
    [['calendar', 'Calendar', TW.calendar], ['tasks', 'Tasks', TW.tasks], ['whatsapp', 'WhatsApp', WA_WORD]].map(([k, t, p]) => TPL && !TOOLS[k] ? '' : `<button type="button" class="tool" data-tool="${k}" style="--c:rgba(255,255,255,.45)"><b>${ico(k)}${t}</b><small>${p}</small></button>`).join('');
  if (!TPL) m.querySelectorAll('button').forEach(b => { if ((MPLACE[b.dataset.v || b.dataset.tool] || '').trim()) b.classList.add('own'); }); // a line that was typed shows at every size (fit-screen.css)
  if (window.WA_ON === false) { const w = m.querySelector('[data-tool="whatsapp"]'); w && w.classList.add('waOff'); } // the word Off shows at every size (city.css)
  m.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    lastActive = performance.now();
    if (b.dataset.v === 'home') goHome();
    else if (b.dataset.v) { if (cur && cur.view.home) homeOpen(b.dataset.v, b); else { hidePeek(); openSection(b.dataset.v); } }
    if (b.dataset.tool) TOOLS[b.dataset.tool]();
  });
  // Home, Map style: pointing at a neighborhood shows its footage; Financial Engines and Claude light their mark too (C27)
  m.querySelectorAll('button[data-v]').forEach(b => {
    if (b.dataset.v === 'home') return;
    b.addEventListener('pointerenter', () => { if (cur && cur.view.home && !document.body.classList.contains('panelOpen')) lightSection(b.dataset.v); });
    b.addEventListener('pointerleave', relight);
  });
  if (!herOn) menuCount(); menuLit('home'); // hookup-D no sample unread count at load with her chats on
})();
function rowLight(id, on) { const b = $('menu').querySelector(`button[data-v="${id}"]`); b && b.classList.toggle('hl', on); }
// Up and Down move through the menu, from the lit row; Enter opens (it is a button)
addEventListener('keydown', e => {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  if (/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  const bs = [...$('menu').querySelectorAll('button')]; let i = bs.indexOf(document.activeElement);
  if (i < 0) i = bs.findIndex(b => b.classList.contains('on'));
  i = clamp(i + (e.key === 'ArrowDown' ? 1 : -1), 0, bs.length - 1);
  e.preventDefault(); bs[i].focus();
});

// ---------------------------------------------------------------- clock
function tickClock() {
  const d = new Date();
  // the package: the clock chosen at setup (window.CITY_TEMPLATE.hour24 false: 12-hour with AM or PM)
  const twelveHour = !!((window.CITY_TEMPLATE || window.CITY_SETUP || {}).hour24 === false);
  const clockMm = String(d.getMinutes()).padStart(2, '0');
  $('clkT').textContent = twelveHour
    ? ((d.getHours() % 12) || 12) + ':' + clockMm + (d.getHours() < 12 ? ' AM' : ' PM')
    : String(d.getHours()).padStart(2, '0') + clockMm;
  if (!(window.CityBridge && CityBridge.cards && CityBridge.cards.clock && CityBridge.cards.clock($('clkD'), d))) $('clkD').textContent = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][d.getDay()] + ' ' + d.getDate() + ' ' + ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'][d.getMonth()] + ' ' + d.getFullYear(); // hookup-D the laptop's date order
}
tickClock(); setInterval(tickClock, 1000);

// ---------------------------------------------------------------- idle: left alone a minute in a neighborhood, back to Home
let lastActive = performance.now();
const DRIFT = Q.get('nodrift') !== '1' && !STILL;
let driftOn = DRIFT, IDLE_MS = 65000;
setInterval(() => {
  if (!driftOn || !cur || cur.view.home || panel.classList.contains('open')) return;
  if (window.CityBridge && CityBridge.cards && CityBridge.cards.holding && CityBridge.cards.holding()) { lastActive = performance.now(); return; } // hookup-D her open card keeps its own time; idle counts from its close
  if (performance.now() - lastActive > IDLE_MS) goHome();
}, 500);
addEventListener('pointerdown', () => lastActive = performance.now());

// ---------------------------------------------------------------- Home (SPEC C15 to C18)
// Map: the two neighborhoods that are really in the Parkway shot are marked where they are and follow the footage; the other
// rest are in the side menu, where pointing shows their footage (SPEC C27). Postcards: one small card per neighborhood with its own footage.
// Home (SPEC C17): every node is a colored dot with its name, on the city, grouped by neighborhood; each group sits on its own tracked
// spot with a soft glow of its section's color behind it. No heading, no anchor, no line. Two sets of spots (the 49-inch spreads wide,
// the laptop keeps them inside the middle of the picture); ids ending ~n are the laptop's.
const HGROUPS = {}; // view id -> {x, y}: where the group's middle is on screen
const aidOf = (L, id) => (W / H < 2.6 && L.tr.pts[id + '~n']) ? id + '~n' : id;
function pinOffsets(n, step = 46, zig = 30) { const o = []; for (let i = 0; i < n; i++) o.push([n > 1 ? (i % 2 ? zig : -zig) : 0, (i - (n - 1) / 2) * step]); return o; }
function unlight() { document.querySelectorAll('#hpins .hpin.sel,#hpins .hgroup.lit').forEach(e => e.classList.remove('sel', 'lit')); $('menu').querySelectorAll('.hl').forEach(b => b.classList.remove('hl')); }
// the pointer has left: every light goes out but that of the name the keyboard is on (R-NOD-09)
function relight() { unlight(); const on = document.activeElement; if (on && on.matches('#hpins .tag')) lightPin(on.closest('.hgroup').dataset.v, on.dataset.node); }
function lightPin(vid, id) { unlight(); const p = document.querySelector(`#hpins .hpin[data-node="${id}"]`); p && p.classList.add('sel'); rowLight(vid, true); const g = document.querySelector(`#hpins .hgroup[data-v="${vid}"]`); g && g.classList.add('lit'); }
function lightSection(vid) { unlight(); document.querySelectorAll(`#hpins .hgroup[data-v="${vid}"] .hpin`).forEach(p => p.classList.add('sel')); rowLight(vid, true); const g = document.querySelector(`#hpins .hgroup[data-v="${vid}"]`); g && g.classList.add('lit'); }
function buildHome() {
  const hp = $('hpins'), first = !hp.children.length;
  if (first) VIEWS.forEach(v => {
    const c = TONE[v.group], nodes = nodesOfView(v), off = pinOffsets(nodes.length);
    const g = document.createElement('div'); g.className = 'hgroup'; g.dataset.v = v.id; g.style.setProperty('--c', c);
    g.innerHTML = nodes.map((n, i) => `<div class="hpin" data-node="${n.id}" style="--c:${c};--dx:${off[i][0]}px;--dy:${off[i][1]}px"><i class="dot"></i><div class="tag" data-node="${n.id}"><b>${n.label}</b></div></div>`).join('');
    g.querySelectorAll('.hpin').forEach(p => {
      const id = p.dataset.node, tag = p.querySelector('.tag');
      tagButton(tag, NODES[id]);
      tag.addEventListener('pointerenter', () => lightPin(v.id, id));
      tag.addEventListener('pointerleave', relight);
      // focus lights it as pointing does (R-NOD-09); a mouse press gives it none (tagButton in app.js), and the light stays under the pointer
      let pressed = false;
      tag.addEventListener('mousedown', () => { pressed = true; setTimeout(() => { pressed = false; }); }); // the press's own focus comes before the timer
      tag.addEventListener('focus', () => { if (!pressed) lightPin(v.id, id); });
      tag.addEventListener('blur', () => { if (!pressed && p.classList.contains('sel')) unlight(); });
    });
    hp.appendChild(g);
  });
  if (first) placeHome(hp); // tag-places.js
  buildToday();
}
function hidePeek() { unlight(); }
// A pick from Home: the picture pushes in toward it while the neighborhood dissolves in and takes over the screen.
function homeOpen(id, anchor) {
  unlight(); lastActive = performance.now();
  const L = cur, r = anchor && anchor.getBoundingClientRect();
  if (L && L.view.home && r) { L.el.style.transition = 'transform 2.2s cubic-bezier(.3,.6,.2,1)'; L.el.style.transformOrigin = `${r.left + r.width / 2}px ${r.top + r.height / 2}px`; L.el.style.transform = 'scale(1.3)'; }
  openSection(id);
}
function goHome() { closePanel(); unlight(); goView('home'); if (hostSection()) window.shGo('home'); }
const homeTabs = (box, live) => box.querySelectorAll('.tag').forEach(t => tagTab(t, live)); // Tab reaches a name only while it shows
function updateHome() {
  const hp = $('hpins'), L = cur;
  if (!L || !L.view.home || !L.M) { hp.style.opacity = 0; homeTabs(hp, false); return; }
  hp.style.opacity = 1;
  const la = clamp((L.op - .5) * 2, 0, 1) * (document.body.classList.contains('intro') ? 0 : 1), S = homePlaces();
  for (const g of hp.children) {
    const v = g.dataset.v, p = S[v];
    if (!p) { g.style.opacity = 0; g.classList.remove('live'); homeTabs(g, false); continue; }
    HGROUPS[v] = { x: p.x, y: p.y };
    g.style.transform = `translate3d(${p.x}px,${p.y}px,0)`; g.style.opacity = la;
    const live = la > .3 && !document.body.classList.contains('panelOpen');
    g.classList.toggle('live', live); homeTabs(g, live);
  }
}
// Fixed spots (the owner 2026-11-13): on Home the tags no longer follow the footage. The eight groups sit in three stacks, in the open
// middle: right of the side menu, below the readout, above the place name and the typing bar. Same spots all day, same at both screens.
// In px of the page; used while they are clear there, else fit-screen.js places the names (homePlaces, tag-places.js).
const FXSLOT = { k: '', slots: {} };
const HOME_COLS = TPL ? TPL.cols3 : [['financial', 'personal', 'google'], ['system', 'claude'], ['research', 'cartagena', 'drone']]; // three stacks, left of where the card opens
const HOME_COLS_WIDE = TPL ? TPL.cols4 : [['financial', 'personal'], ['system', 'google'], ['research', 'cartagena'], ['claude', 'drone']]; // four stacks on a wide screen
function homeSlots() {
  const mr = $('menu').getBoundingClientRect().right, hhe = $('homeHead'), hb = hhe.classList.contains('beside') ? hhe.getBoundingClientRect() : null, k = `${W}x${H}x${mr | 0}x${hb ? (hb.top | 0) + ':' + (hb.right | 0) : 0}`; // the heading's width changes with the hour (its sub text)
  if (FXSLOT.k === k) return FXSLOT.slots;
  // Third pass (the owner 2026-11-14): there is no card on Home (cards open only in a section), so the stacks run from the side menu to the right edge
  // and from the readout down to the bottom, keeping clear of the place name (bottom left) and the typing bar (bottom middle).
  const l = Math.max(mr + 40, 270), r = W - 40, t = 124, out = {}, STEP_OF = {};
  const fs = clamp(W * .0055, 13, 20), tagH = Math.round(fs * 1.25 + 16), step = tagH + 22, cols = r - l >= 900 ? HOME_COLS_WIDE : HOME_COLS, zig = 24;
  const gw = Math.round(212 * fs / 13), bar = $('bar').getBoundingClientRect(), placeR = 930;
  const even = cols === HOME_COLS_WIDE && !hb && evenSlots(cols, l, r, gw, tagH, step, bar, placeR, out); // hookup-D the four wide stacks: even gaps (CL-213)
  if (!even) cols.forEach((ids, c) => { // hookup-D otherwise each stack spaces its own groups, as before
    const left = cols.length > 1 ? l + (r - l - gw) * c / (cols.length - 1) : l;
    let b = H - 40; // the lowest a tag may reach in this stack
    if (hb) { if (left < hb.right + 10 && hb.left < left + gw + 10) b = Math.min(b, hb.top - 16); } // a short window: the place name sits beside the menu, above the typing bar (fix pass 2026-11-15)
    else if (left < placeR) b = Math.min(b, H - 340); // the place name and its caption sit bottom left
    if (bar.width && bar.right > left - 10 && bar.left < left + gw + 10) b = Math.min(b, bar.top - 16); // the typing bar
    const hs = ids.map(id => (nodesOfView(VIEW_OF(id)).length - 1) * step + tagH), sum = hs.reduce((q, h) => q + h, 0);
    let gap = Math.min(240, (b - t - sum) / (ids.length + 1)); // equal space above, between and below the groups of this stack
    const rows = ids.reduce((q, id) => q + nodesOfView(VIEW_OF(id)).length - 1, 0);
    if (gap < 10 && rows) { // too short for the usual spacing: close the tags up (never nearer than 6 px apart), so no two touch (fix pass 2026-11-15)
      const st = Math.max(tagH + 6, Math.floor((b - t - (ids.length + 1) * 10 - ids.length * tagH) / rows));
      ids.forEach(id => { STEP_OF[id] = st; }); ids.forEach((id, i) => { hs[i] = (nodesOfView(VIEW_OF(id)).length - 1) * st + tagH; });
      gap = Math.max(4, (b - t - hs.reduce((q, h) => q + h, 0)) / (ids.length + 1));
    }
    let y = t + gap;
    ids.forEach((id, i) => { out[id] = { x: Math.round(left + 31), y: Math.round(y + hs[i] / 2) }; y += hs[i] + gap; });
  });
  document.querySelectorAll('#hpins .hgroup').forEach(g => { const ps = g.querySelectorAll('.hpin'), off = pinOffsets(ps.length, STEP_OF[g.dataset.v] || step, zig); ps.forEach((p, i) => { p.style.setProperty('--dy', off[i][1] + 'px'); p.style.setProperty('--dx', off[i][0] + 'px'); }); });
  return Object.assign(FXSLOT, { k, slots: out }).slots;
}
// Even gaps on a wide screen (CL-213, the owner 2026-11-16): every stack starts just under the readout strip, or under her pill where the stack // hookup-D
// runs beneath it, and one gap, shared by all four stacks, sits between the groups: the largest the tightest stack has room for, capped. // hookup-D
// The two left stacks still stop above the place name, the stacks over the typing bar above it, so nothing touches a fixed part. // hookup-D
const HOME_TOP_GAP = 24, HOME_GAP_CAP = 180; // hookup-D chosen 2026-11-16 from 240, 200, 180 and 140 tried at both screens: px under the readout (or pill) to the first name; the most room between two groups
function evenSlots(cols, l, r, gw, tagH, step, bar, placeR, out) { // hookup-D
  const sys = $('sys').getBoundingClientRect(), ups = [sys, $('pill').getBoundingClientRect()].filter(q => q.height > 2); // hookup-D
  const S = cols.map((ids, c) => { // hookup-D
    const left = cols.length > 1 ? l + (r - l - gw) * c / (cols.length - 1) : l; // hookup-D (one stack, in the template with few sections: at the left, not NaN)
    const t = Math.round(Math.max(sys.height > 2 ? sys.bottom : 64, ...ups.filter(q => q.right > left - 10 && q.left < left + gw + 10).map(q => q.bottom)) + HOME_TOP_GAP); // hookup-D
    let b = left < placeR ? H - 340 : H - 40; // hookup-D the place name and its caption sit bottom left
    if (bar.width && bar.right > left - 10 && bar.left < left + gw + 10) b = Math.min(b, bar.top - 16); // hookup-D the typing bar
    const hs = ids.map(id => (nodesOfView(VIEW_OF(id)).length - 1) * step + tagH); // hookup-D
    return { ids, left, t, hs, room: (b - t - hs.reduce((q, h) => q + h, 0)) / Math.max(1, ids.length - 1) }; // hookup-D
  }); // hookup-D
  const gap = Math.min(HOME_GAP_CAP, ...S.map(q => q.room)); // hookup-D
  if (gap < 24) return false; // hookup-D too short for even gaps: the per-stack spacing closes the tags up instead
  S.forEach(q => { let y = q.t; q.ids.forEach((id, i) => { out[id] = { x: Math.round(q.left + 31), y: Math.round(y + q.hs[i] / 2) }; y += q.hs[i] + gap; }); }); // hookup-D
  return true; // hookup-D
} // hookup-D

