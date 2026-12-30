// The City's own code (split from index.html: her content policy runs no inline script). Owner: the owner.
// Requirements: docs/project/city-spec.md. Bridges hook it by the names below; see frontend/city/NOTES-*.md.
'use strict';
// ---------------------------------------------------------------- data
const Q = new URLSearchParams(location.search);
// The GitHub link node's address is the saved one (config.json "github_url", handed over as window.CITY_SETUP.github_url); none saved: no address, no tag
(() => { const g = GRAPH.nodes.find(n => n.id === 'khadijah-github'); if (!g) return;
  const u = String((window.CITY_SETUP || {}).github_url || '');
  if (!g.url && /^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9-]{0,38}(\/[A-Za-z0-9._-]{1,100})?$/.test(u)) g.url = u;
  if (!g.url) { GRAPH.nodes.splice(GRAPH.nodes.indexOf(g), 1); GRAPH.links = GRAPH.links.filter(l => l.source !== g.id && l.target !== g.id); } })();
const NODES = Object.fromEntries(GRAPH.nodes.map(n => [n.id, n]));
const TONE = Object.fromEntries(GROUP_SECTIONS.map(s => [s.group, s.tone]));
TONE.TBU = '#7fe9da';
// One view per neighborhood. cx = the picture column to centre on (source px). planet = where she floats (screen fraction).
// horizon = a tracked point near the horizon (+hdy source px) so the sky grade moves with the shot. sun = side the glow comes from.
Object.assign(TRACKS, TRACKS4K); // every clip is 3840 by 1080, made from his own footage (SPEC C42)
// The night pictures of System, Personal Core, Claude, Google and Drone are real night footage of their own, each with its own tracks (SPEC C55, C60, CL-167)
// One view per neighborhood (= one of her sections). Each has one or more clips, chosen by the light (u: 0 day .. 4 night).
// A clip: cx = the picture column to centre on (source px); horizon = a tracked point near the horizon (+hdy) so the sky grade
// moves with the shot (or hy, a fixed screen fraction); sun = side the glow comes from; native = real dusk or night footage,
// so the clock grade is not laid over it; push = the slow push-in (off for footage that is already enlarged).
const VIEWS = [
  { id: 'financial', group: 'Financial Engines', clips: [{ clip: 'financial-day', place: 'Financial Engines', sub: '', hy: 0.18, sun: 0.18 },
    { clip: 'financial', place: 'Financial Engines', sub: '', hy: 0.36, sun: 0.18, native: true }] },
  { id: 'research', group: 'Market Research', clips: [{ clip: 'research-day', place: 'Market Research', sub: '', hy: 0.55, sun: 0.2 },
    { clip: 'research', place: 'Market Research', sub: '', hy: 0.2, sun: 0.2, native: true, lift: 1.32 }] },
  // System, Personal Core, Claude, Google, Drone: their day clip, and at night real night footage of their own (SPEC C55, C60, CL-167)
  { id: 'system', group: 'System Applications', clips: [{ clip: 'system', place: 'System Applications', sub: '', hy: 0.14, sun: 0.8 },
    { clip: 'system-night', place: 'System Applications', sub: '', hy: 0.14, sun: 0.8, native: true }] },
  // Personal Core: his own six jerseys in one row, from his photo (the owner's order 2026-11-15; tools/build_jerseys.py), by day and at night
  { id: 'personal', group: 'Personal Core', clips: [{ clip: 'personal', place: 'Personal Core', sub: '', hy: 0.1, sun: 0.3 },
    { clip: 'personal-night', place: 'Personal Core', sub: '', hy: 0.1, sun: 0.3, native: true }] },
  { id: 'claude', group: 'AI', clips: [{ clip: 'claude', place: 'AI', sub: '', hy: 0.08, sun: 0.9 },
    { clip: 'claude-night', place: 'AI', sub: '', hy: 0.08, sun: 0.9, native: true, cx: 1 }] },
  { id: 'google', group: 'Google', clips: [{ clip: 'google', place: 'Google', sub: '', hy: 0.06, sun: 0.85 },
    { clip: 'google-night', place: 'Google', sub: '', hy: 0.06, sun: 0.85, native: true }] },
  // City: the cathedral tower by day and at dusk, his night flight over the Old Town at night (SPEC C2, 1.9.0)
  { id: 'cartagena', group: 'City', clips: [
    { clip: 'cartagena-day', place: 'City', sub: '', hy: 0.64, sun: 0.65 },
    { clip: 'cartagena-night', place: 'City', sub: '', hy: 0.6, sun: 0.65, native: true }] },
  { id: 'drone', group: 'Drone Ops & Editing', clips: [{ clip: 'drone', place: 'Drone Ops & Editing', sub: '', hy: 0.3, sun: 0.5 },
    { clip: 'drone-night', place: 'Drone Ops & Editing', sub: '', hy: 0.3, sun: 0.5, native: true }] }
];
// Which clip a neighborhood shows at light u: ONE rule for every section (the owner 2026-12-15): the day clip (the first) from sunrise to
// sunset, the night clip (the last) the rest, by the sun at the saved place (SUN_AT); the same moment for all, never a sunset clip.
// Sunrise and sunset are the sun's centre 0.833 degrees below the horizon. A place with one clip shows it all day.
const SUN_EDGE_U = uFromElev(-0.833);
function clipFor(view, u) { return u < SUN_EDGE_U ? view.clips[0] : view.clips[view.clips.length - 1]; }
// Home: the whole city with no card labels (SPEC C15). The Parkway from the Art Museum, framed wide enough to hold both the
// Center City towers and the Ben Franklin Bridge on the far-left horizon. It is not one of the eight neighborhoods.
// Home follows the hour, all one city (SPEC C15, the owner 2026-11-13): his Parkway flight by day through golden hour and dusk, one shot of her real Home's night film at night.
const HOME = { id: 'home', group: 'Home', home: true, clips: [
  { clip: 'home-day', place: 'Home', sub: '', hy: 0.2, sun: 0.18 },
  { clip: 'home-golden', place: 'Home', sub: '', hy: 0.2, sun: 0.18, native: true },
  { clip: 'home-night', place: 'Home', sub: '', hy: 0.2, sun: 0.18, native: true }] };
// The words for his own footage and places live in his settings file (config.json "page_words", handed over as
// window.PAGE_WORDS by template-config.js, separation batch 6): a clip's caption ("clip_captions", by clip id: "place" and
// "sub"), and the city section's name ("city_section", set on GROUP_SECTIONS by graph-nodes.js). Without them each clip
// shows the plain words above: its section's name and no line under it.
const PW = (typeof globalThis !== 'undefined' && globalThis.PAGE_WORDS && typeof globalThis.PAGE_WORDS === 'object') ? globalThis.PAGE_WORDS : {};
const pwText = v => (typeof v === 'string' && v.trim() ? v.trim() : '');
// The place beside Home and the line under the name: his saved words ("page_words" "home_place" and "title_line"),
// else none. A template install sets its own (template.js), so they are left to it there.
if (typeof CityTemplate === 'undefined' && typeof document !== 'undefined') {
  const homeA = document.getElementById('homeA'), under = document.querySelector('#title .u');
  if (homeA) homeA.textContent = pwText(PW.home_place);
  if (under) under.textContent = pwText(PW.title_line);
}
VIEWS.concat([HOME]).forEach(v => {
  const s = typeof GROUP_SECTIONS !== 'undefined' && GROUP_SECTIONS.find(g => g.id === v.id);
  if (s && v.group === 'City') { v.group = s.group; v.clips.forEach(c => { if (c.place === 'City') c.place = s.group; }); }
  v.clips.forEach(c => { const w = (PW.clip_captions || {})[c.clip] || {}; c.place = pwText(w.place) || c.place; c.sub = pwText(w.sub) || c.sub; });
});
// The personal assistant template (template.js, only when setup asked for it): the views and Home are rebuilt from the setup. Not on his own page.
if (typeof CityTemplate !== 'undefined') CityTemplate.reshape(VIEWS, HOME, TRACKS);
const TPL = typeof CityTemplate !== 'undefined' ? CityTemplate : null;
if (!TPL && document.getElementById('pillFace')) document.getElementById('pillFace').src = '../assets/khadijah_face.webm'; // her face film (his own file); the template has none and asks for none
const VIEW_OF = id => id === 'home' ? HOME : VIEWS.find(v => v.id === id);
// Khadijah 2's own piece (CL-363, R-PRV-31): the loops its private setup page made, by place and light, from its own
// media folder (window.K2_BACKDROPS, written by template-config.js). Khadijah's own page has none, so nothing changes there.
const K2BD = (typeof window.K2_BACKDROPS === 'object' && window.K2_BACKDROPS) || {};
const K2PLACE = { cartagena: 'city' }; // her view id -> the setup page's place id
// Khadijah 2 (CL-368, R-PRV-50): the "Name shown over" name its Settings page saved for a place (window.K2_TITLES,
// written by template-config.js), read each time a place is shown; a place with no saved name shows what it shows now.
// A copy made by Setup has both in the clip already (template.js, from the picture's own name), so nothing is read over them.
function k2Place(view, cc) { if (TPL) return cc.place; const t = (typeof window.K2_TITLES === 'object' && window.K2_TITLES) ? window.K2_TITLES[K2PLACE[view.id] || view.id] : ''; return typeof t === 'string' && t.trim() ? t : cc.place; }
// Khadijah 2 (CL-372, R-PRV-66): the "Line under it" words its Settings page saved for a place (window.K2_SUBS),
// read the same way; a place with none shows its own line under.
function k2Sub(view, cc) { if (TPL) return cc.sub; const t = (typeof window.K2_SUBS === 'object' && window.K2_SUBS) ? window.K2_SUBS[K2PLACE[view.id] || view.id] : ''; return typeof t === 'string' && t.trim() ? t : cc.sub; }
function k2Light(view, cc) { return view.clips.length > 1 && cc === view.clips[view.clips.length - 1] ? 'night' : 'day'; }
function k2Clip(view, cc) { const p = K2BD[K2PLACE[view.id] || view.id], f = p && p[k2Light(view, cc)]; return f ? '../k2-media/' + encodeURIComponent(f) : ''; }
// R-SCR-86: a clip that is not the page's 3840 by 1080 strip (a 16:9 4K clip) is sized to cover the
// whole screen and centred on it: a laptop shows nearly the whole picture and a wide screen is still filled edge to edge.
// The layer's transform (layout) scales the width and height, so they are in the strip's own units; it only shifts left and
// top, so they are in screen pixels, less that shift. A clip already the strip's shape keeps the page's own box.
function k2Fit(L, M) {
  const v = L.video, tr = L.tr; if (TPL || !v.videoWidth || !v.videoHeight) return;
  const a = v.videoWidth / v.videoHeight;
  if (Math.abs(a - tr.w / tr.h) < 0.02) { v.style.left = '0px'; v.style.top = '0px'; v.style.width = tr.w + 'px'; v.style.height = tr.h + 'px'; return; }
  const sw = W / M.s, sh = H / M.s;
  const vw = Math.max(sw, sh * a), vh = vw / a;
  v.style.width = vw + 'px'; v.style.height = vh + 'px';
  v.style.left = ((W - vw * M.s) / 2 - M.tx) + 'px'; v.style.top = ((H - vh * M.s) / 2 - M.ty) + 'px';
}
const VIEW_OF_GROUP = g => VIEWS.find(v => v.group === g) || (g === 'TBU' ? VIEW_OF('drone') : null);
// Places not filmed: shown as a pointer at the frame edge with light on the horizon.
const OFFFRAME = {}; // no place is off frame (every neighborhood is in its own clip); buildLabels still reads it
const LINKS = {};
GRAPH.links.forEach(l => { (LINKS[l.source] = LINKS[l.source] || []).push(l.target); (LINKS[l.target] = LINKS[l.target] || []).push(l.source); });
const TYPE_WORD = { broker: 'Engine', portfolio: 'Portfolio', reverseengineer: 'Teardown', serverlog: 'Data center', storage: 'Data center', sports: 'Teams',
  claude: 'Usage', gemini: 'Usage', aiusage: 'Usage', googlenews: 'Newsroom', digest: 'News desk', cinema: 'Cinema', comingsoon: 'Cinema', companion: 'Studio', missionplanner: 'Flight desk',
  research: 'Research', debate: 'Debate hall', claudereset: 'Service', flush: 'Data center', netdoctor: 'Data center', link: 'Link', tbu: 'Reserved lot' }; // hookup-D link: Khadijah's GitHub
if (TPL) Object.assign(TYPE_WORD, TPL.typeWord); // the template's words under a tag: nothing of his footage
const $ = id => document.getElementById(id);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

// ---------------------------------------------------------------- layout and video layers
let W = innerWidth, H = innerHeight;
const mouse = { x: 0, y: 0, sx: 0, sy: 0 };
addEventListener('mousemove', e => { mouse.x = e.clientX / W - .5; mouse.y = e.clientY / H - .5; });
addEventListener('resize', () => { W = innerWidth; H = innerHeight; sizeCanvases(); fitCaptions(); });
const T0 = performance.now();
const STILL = Q.get('still') === '1';
// Windows asks for less motion: the background films and a tool's film stand on a picture, and go on when it no longer asks, also
// while the page is open (R-SCR-30; her face film does the same, FACE_RM in app-fx-and-planet.js). Not by STILL: that is fixed at load.
const FILM_RM = matchMedia('(prefers-reduced-motion: reduce)'), FILMS = '#stage video, #toolbg video';
const filmsHeld = new WeakSet(); // the films stopped here: only these go on again
function holdFilm(v) { if (!v.paused) { filmsHeld.add(v); v.pause(); } }
addEventListener('play', e => { if (FILM_RM.matches && e.target.matches(FILMS)) holdFilm(e.target); }, true); // "play" does not bubble: caught on its way down
FILM_RM.addEventListener('change', () => document.querySelectorAll(FILMS).forEach(v => {
  if (FILM_RM.matches) return holdFilm(v);
  if (!filmsHeld.delete(v)) return;
  if (v.closest('#toolbg:not(.on)')) return v.remove(); // its tool was closed meanwhile: not on unseen, and the next opening makes it anew (app-tool-panels.js)
  const p = v.play(); if (p) p.catch(() => {});
}));
const RATE = 1; // real speed: any slowing is made into the clip (SPEC C43)
let layers = []; // {view, tr, el, video, labels:[], born, op, target, mediaTime, ready}
let cur = null;

function makeLayer(view, seekT, cc) {
  cc = cc || clipFor(view, grade.u);
  const tr = TRACKS[cc.clip];
  const el = document.createElement('div'); el.className = 'layer';
  const v = document.createElement('video');
  v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto';
  v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
  v.width = tr.w; v.height = tr.h; v.style.width = tr.w + 'px'; v.style.height = tr.h + 'px';
  // A copy made by Setup: a picture keeps its own shape, so the frame takes the clip's real size once it is known and layout()
  // cuts it once, centered. A shared loop is 3840 by 1080 and shows as before.
  if (TPL) v.addEventListener('loadedmetadata', () => { if (v.videoWidth > 0 && v.videoHeight > 0) { tr.w = v.videoWidth; tr.h = v.videoHeight;
    v.width = tr.w; v.height = tr.h; v.style.width = tr.w + 'px'; v.style.height = tr.h + 'px'; } });
  const k2 = k2Clip(view, cc); // its own loop for this place and light, when its setup page made one (Khadijah 2, or a copy made by Setup)
  if (k2) { v.src = k2; v.style.objectFit = 'cover'; } else if (!(TPL && !tr.file)) { v.src = '../assets/' + tr.file; v.style.objectFit = 'cover'; } // the template with no media of its own asks for no file at all; cover so a 16:9 clip fills the wide picture (R-SCR-86)
  el.appendChild(v); $('stage').appendChild(el);
  const L = { view, c: cc, tr, el, video: v, born: performance.now(), op: 0, target: 1, mediaTime: 0, ready: false, labels: [], extra: [], seam: 1 };
  const onFrame = (now, md) => { L.mediaTime = md.mediaTime; L.ready = true; v.requestVideoFrameCallback(onFrame); };
  if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(onFrame);
  v.addEventListener('loadeddata', () => {
    v.defaultPlaybackRate = RATE; v.playbackRate = RATE;
    const len = v.duration || 1;
    if (seekT != null) v.currentTime = Math.min(seekT, len - .1);
    if (STILL) { v.pause(); } else { const p = v.play(); if (p) p.catch(() => {}); }
    L.ready = true;
  }, { once: true });
  // No-media mode: the home page is a template, so a missing clip is not a fault. Hide the clip and keep the
  // plain dark background and her sphere; say nothing about footage.
  v.addEventListener('error', () => {
    if (k2 && tr.file && !L.usual) { // its own clip would not play: the usual loop first (item 16)
      L.usual = true; v.src = '../assets/' + tr.file; // played again when it loads, as the first load's handler may be spent
      v.addEventListener('loadeddata', () => { if (STILL) { v.pause(); } else { const p = v.play(); if (p) p.catch(() => {}); } }, { once: true }); return;
    }
    L.noMedia = true; el.style.display = 'none';
    document.body.classList.add('no-media'); $('stage').style.background = '#05070a';
  });
  if (TPL && !tr.file && !k2) { L.noMedia = true; el.style.display = 'none'; document.body.classList.add('no-media'); $('stage').style.background = '#05070a'; } // same as the error handler above
  buildLabels(L);
  return L;
}

function layout(L) {
  // Exactly her Home video (frontend\shell-backgrounds.js): the clip is 3840 by 1080, shown "cover" and centered. The 49-inch
  // (3840 by 1000) loses a sliver top and bottom, the laptop loses the sides. No push, no parallax, no blurred copy: a picture
  // that never moves on screen is also the smoothest to play (SPEC C23, C43).
  const tr = L.tr;
  const s = Math.max(W / tr.w, H / tr.h);
  let tx = (W - tr.w * s) / 2; if (L.c.cx && tr.w * s > W) tx = clamp(W / 2 - L.c.cx * s, W - tr.w * s, 0);
  return { s, tx, ty: (H - tr.h * s) / 2, narrow: false };
}

// Source frame index for this layer now (exactly the frame on screen, from requestVideoFrameCallback).
function srcFrame(L) {
  const tr = L.tr, N = tr.i1 - tr.i0 + 1;
  const mt = (L.video.paused || !L.video.requestVideoFrameCallback) ? L.video.currentTime : L.mediaTime;
  if (tr.loop === 'xf') { // forward, the last xf frames crossfade into the start: pins follow the outgoing picture and fade over the seam
    const X = tr.xf, Lp = N - X; let g = mt * tr.fps; g = ((g % Lp) + Lp) % Lp;
    L.seam = 1; // labels no longer fade at the join: trackAt glides them from the outgoing picture's place to the incoming one's
    return Math.min(N - 1, X + g);
  }
  L.seam = 1;
  const P = 2 * N - 2;
  let f = mt * tr.fps; f = ((f % P) + P) % P;
  return f < N ? f : P - f; // forward then reversed
}
function trackAt(L, id, f) {
  const tr = L.tr, X = tr.xf, N = tr.i1 - tr.i0 + 1;
  if (tr.loop === 'xf' && f >= N - X) { // the loop's crossfade: the outgoing picture (frame f) fades into the incoming one (frame f - (N - X))
    const w = clamp((f - (N - X)) / (X - 1), 0, 1), o = trackRaw(L, id, f), n = trackRaw(L, id, f - (N - X));
    if (o && n) return { x: lerp(o.x, n.x, w), y: lerp(o.y, n.y, w), life: lerp(o.life, n.life, w) }; // glides, stays shown
    if (o) return { x: o.x, y: o.y, life: o.life * (1 - w) };
    if (n) return { x: n.x, y: n.y, life: n.life * w };
    return null;
  }
  return trackRaw(L, id, f);
}
function trackRaw(L, id, f) {
  const a = L.tr.pts[id]; if (!a) return null;
  const n = a.length / 2, i = clamp(Math.floor(f), 0, n - 1), j = Math.min(i + 1, n - 1), k = f - i;
  const x0 = a[2 * i], y0 = a[2 * i + 1], x1 = a[2 * j], y1 = a[2 * j + 1];
  if (x0 < 0 || x1 < 0) return null;
  // soft life: fade near the ends of a track
  let life = 0, cnt = 0;
  for (const o of [-14, -7, 7, 14]) { const q = clamp(i + o, 0, n - 1); cnt++; if (a[2 * q] >= 0) life++; }
  return { x: lerp(x0, x1, k), y: lerp(y0, y1, k), life: (life + 1) / (cnt + 1) * (L.seam == null ? 1 : L.seam) };
}

// ---------------------------------------------------------------- labels
function nodesOfView(view) {
  return GRAPH.nodes.filter(n => n.group === view.group && n.type !== 'tbu');
}
// Where each name stands: placeLabels() and settleNames() in tag-places.js, from the spots of parts/tag-spots.js or the room there is.
function buildLabels(L) {
  const box = $('labels');
  nodesOfView(L.view).forEach((n, k) => {
    const fx = !!(TPL && TPL.fixed) || (L.view.id !== 'google' && (L.view.id !== 'personal' || !!L.c.native)); // the template holds every tag still; the owner 2026-11-13: every neighborhood but Google holds its tags still; the footage plays behind them. Personal Core's tag is pinned on its jersey by day (the owner 2026-11-15); its night film shows three people, so there it keeps a fixed spot clear of them
    if (!fx && !L.tr.pts[n.id]) return;
    const c = TONE[n.group] || '#fff';
    if (OFFFRAME[n.id]) {
      const e = document.createElement('div'); e.className = 'ptr'; e.style.setProperty('--c', c);
      e.innerHTML = `<svg width="26" height="26" viewBox="0 0 26 26"><circle cx="13" cy="13" r="12" fill="none" stroke="rgba(255,255,255,.35)"/><path d="M15 8l-5 5 5 5" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><div><b>${n.label}</b><span>${OFFFRAME[n.id].where}</span></div>`;
      e.addEventListener('click', ev => { ev.stopPropagation(); cityOpenNode(n.id); });
      const beam = document.createElement('div'); beam.className = 'beam';
      box.appendChild(beam); box.appendChild(e);
      L.labels.push({ id: n.id, el: e, beam, ptr: true, a: 0 });
      return;
    }
    const e = document.createElement('div'); e.className = fx ? 'pin fx' : 'pin'; e.style.setProperty('--c', c);
    e.innerHTML = `<i class="hit" data-node="${n.id}" title="${n.label}"></i><i class="ring"></i><i class="dot"></i><i class="stem"></i><div class="tag" data-node="${n.id}"><b>${n.label}</b><span><i></i>${(window.NODE_WORDS && window.NODE_WORDS[n.id]) || TYPE_WORD[n.type] || n.group}</span></div>`;
    const tag = e.querySelector('.tag'); tagButton(tag, n);
    tag.addEventListener('mousedown', () => tag.blur()); // a tag the keyboard was on gives it up to a mouse press; the press's own focus is refused in tagButton
    e.querySelector('.hit').addEventListener('click', ev => { ev.stopPropagation(); cityOpenNode(n.id); });
    box.appendChild(e);
    L.labels.push({ id: n.id, el: e, a: 0, stem: 60, fx, k: fx ? (L.fxn = (L.fxn || 0) + 1) - 1 : 0 });
  });
  placeLabels(L, box);
}
// a node's tag, in a section or on Home, is a button named after the node, in the Tab order only while it shows (tagTab)
function tagButton(t, n) {
  t.setAttribute('role', 'button'); t.setAttribute('aria-label', n.label); t.tabIndex = -1;
  t.addEventListener('click', ev => { ev.stopPropagation(); cityOpenNode(n.id); });
  t.addEventListener('keydown', ev => { if (ev.key !== 'Enter' && ev.key !== ' ') return; ev.preventDefault(); ev.stopPropagation(); cityOpenNode(n.id); }); // Enter or Space opens it as a click (R-NOD-10); Space neither scrolls nor toggles the mic
  // a mouse press gives it no focus: no mark stays on it, and the next Space is the mic's (R-NOD-09, R-NOD-10)
  let pressed = false;
  t.addEventListener('mousedown', () => { pressed = true; setTimeout(() => { pressed = false; }); }); // the press's own focus comes before the timer
  t.addEventListener('focus', () => { if (pressed) t.blur(); });
}
// a section's tag takes clicks and the keyboard focus only while live; a faded or not-live tag leaves the Tab order (R-NOD-10)
function tagLive(t, live) { t.style.pointerEvents = live ? 'auto' : 'none'; tagTab(t, live); }
// while a tool screen or the opening title hides the whole tag layer (city.css body.toolbg, body.intro), no tag is in the Tab order either
function tagTab(t, live) { const bc = document.body.classList; if (bc.contains('toolbg') || bc.contains('intro')) live = false; const ti = live ? 0 : -1; if (t.tabIndex !== ti) t.tabIndex = ti; if (!live && document.activeElement === t) t.blur(); }
function dropLayer(L) { if (L.fit) L.fit.off(); L.labels.forEach(l => { l.el.remove(); l.beam && l.beam.remove(); }); L.video.pause(); L.video.removeAttribute('src'); L.video.load(); L.el.remove(); }

let selected = null;
const screenPos = {}; // id -> {x,y,a} from the topmost layer, for trails and lights
function updateLabels(L, M, f, layerA) {
  const vis = [];
  const lots = [], O = labelsAt(); // where the names' layer stands on the page: a place on the film is in the page's px
  for (const lb of L.labels) {
    if (!lb.ptr && !lb.onFilm) { // its place in the room (tag-places.js): the dot is on the spot, the stem joins it to the tag above
      const p = lb.at; if (!p) { tagLive(lb.el.querySelector('.tag'), false); continue; }
      lb.a = tagUnder(L, lb) ? 0 : layerA; lb.x = p.x; lb.y = p.y;
      lb.el.style.transform = `translate3d(${lb.x}px,${lb.y}px,0)`; lb.el.style.opacity = lb.a; lb.el.style.zIndex = 5 + lb.k;
      lb.el.classList.toggle('sel', selected === lb.id);
      tagLive(lb.el.querySelector('.tag'), L === cur && lb.a > .3);
      screenPos[lb.id] = { x: O.x + lb.x, y: O.y + lb.y, a: lb.a }; // the page's px, for the light trail
      continue;
    }
    let p = lb.lotsCap ? null : trackAt(L, lb.id, f);
    let a = 0, x = 0, y = 0;
    if (lb.lotsCap) {
      continue;
    }
    if (p) {
      x = M.tx + p.x * M.s; y = M.ty + p.y * M.s;
      // fade near the edges; at the top edge the tag hangs down into the screen, so the fade there is short
      // (on his 49-inch the data center's top label sits about 30 px under the top edge and must stay shown)
      const m = Math.min(x, W - x, 20 + (y - 8) * 4, H - y);
      a = p.life * clamp((m - 20) / 80, 0, 1);
      if (tagUnder(L, lb)) a = 0; // under an open card
    }
    if (lb.ptr) {
      const yy = p ? clamp(y, 160, H * .55) : H * .45;
      const pa = layerA * (p ? Math.max(.6, p.life) : .6);
      const px = $('menu').getBoundingClientRect().right + 14; // just right of the side menu, never under it (SPEC C22)
      lb.el.style.transform = `translate3d(${px}px,${yy - 26}px,0)`; lb.el.style.opacity = pa;
      lb.beam.style.transform = `translate3d(${0}px,${(p ? y : H * .45)}px,0)`; lb.beam.style.opacity = pa * (0.35 + 0.65 * grade.lights + 0.15 * Math.sin(performance.now() / 900));
      lb.el.style.pointerEvents = L === cur && pa > .3 ? 'auto' : 'none';
      screenPos[lb.id] = { x: px + 16, y: yy, a: pa };
      continue;
    }
    lb.a = a * layerA;
    if (lb.lot) {
      lb.el.style.transform = `translate3d(${x}px,${y}px,0) scale(${clamp(M.s * 1.1, .7, 1.4)})`;
      lb.el.style.opacity = lb.a * .75;
      lb.el.style.pointerEvents = L === cur && lb.a > .3 ? 'auto' : 'none';
      if (p && a > .2) lots.push([x, y]);
      screenPos[lb.id] = { x, y, a: lb.a };
      continue;
    }
    lb.x = x; lb.y = y;
    vis.push(lb);
    screenPos[lb.id] = { x, y, a: lb.a };
  }
  // stagger stems so neighbours do not collide
  vis.sort((p, q) => p.x - q.x);
  let lastX = -1e9, level = 0;
  for (const lb of vis) {
    if (lb.a < .05) continue;
    level = (lb.x - lastX < 230) ? (level + 1) % 3 : 0;
    lastX = lb.x;
    lb.stem = 54 + level * 58;
  }
  // then lift any tag that would still sit on another's tag (the data center holds six on one building, SPEC C34) // hookup-D
  // A label keeps the height it had while that stays clear, so tags do not jump from frame to frame.
  const placed = [];
  for (const lb of vis) { if (lb.a < .05) continue; const w = lb.w || 160, h = lb.h || 54;
    // the tag hangs above the dot, or below it when above would run into the top of the screen (as drawn further down)
    const box = s => { const up = lb.y - s - 64 > 116, t = up ? lb.y - s - 4 - h : lb.y + s + 4; return { l: lb.x - 14, r: lb.x - 14 + w, t, b: t + h }; };
    const free = s => { const q = box(s); return q.b < H - 8 && !placed.some(b => q.l < b.r + 8 && b.l < q.r + 8 && q.t < b.b + 8 && b.t < q.b + 8)
      && !vis.some(o => o !== lb && o.a > .05 && o.x > q.l - 10 && o.x < q.r + 10 && o.y > q.t - 10 && o.y < q.b + 10); }; // and clear of every other building's dot (else it would fade)
    let s = lb.keep && free(lb.keep) ? lb.keep : null;
    if (s == null) { s = lb.stem; for (let k = 0; k < 6 && !free(s); k++) s += 58; if (!free(s)) s = lb.stem; }
    lb.stem = lb.keep = s;
    placed.push(box(s)); }
  for (const lb of L.labels) {
    if (lb.lot || lb.ptr || !lb.onFilm) continue; // only a name that follows the film is drawn here
    if (lb.lotsCap) {
      if (lots.length) {
        const cx = lots.reduce((s, q) => s + q[0], 0) / lots.length, cy = Math.min(...lots.map(q => q[1]));
        lb.el.style.transform = `translate3d(${cx}px,${cy - 8}px,0)`; lb.el.style.opacity = layerA * clamp(lots.length / 6, 0, 1);
        if (lb.stem !== 70) { lb.stem = 70; lb.el.querySelector('.stem').style.height = '70px'; lb.el.querySelector('.tag').style.bottom = '74px'; }
      } else lb.el.style.opacity = 0;
      continue;
    }
    // label above the point, unless that would run into the top of the screen: then it hangs below
    const up = lb.y - lb.stem - 64 > 116;
    if (!lb.w) lb.w = lb.el.querySelector('.tag').offsetWidth;
    const shift = lb.x + lb.w - 14 > W - 16 ? -(lb.w - 14) : lb.x - 14 < 16 ? -4 : -14; // keep the tag on screen
    const key = lb.stem + (up ? 'u' : 'd') + shift;
    if (lb.key !== key) {
      lb.key = key; const st = lb.el.querySelector('.stem').style, tg = lb.el.querySelector('.tag').style;
      tg.left = shift + 'px';
      st.height = lb.stem + 'px';
      if (up) { st.top = 'auto'; st.bottom = '6px'; st.background = ''; tg.top = 'auto'; tg.bottom = (lb.stem + 4) + 'px'; }
      else { st.bottom = 'auto'; st.top = '6px'; st.background = 'linear-gradient(to bottom,rgba(255,255,255,.75),rgba(255,255,255,.08))'; tg.bottom = 'auto'; tg.top = (lb.stem + 4) + 'px'; }
    }
    // nothing touches (SPEC C22): a tag that would sit on a fixed part fades out, and back in when it is clear
    { const tx = lb.x + shift, ty = up ? lb.y - lb.stem - 4 - (lb.h || 54) : lb.y + lb.stem + 4;
      const th = lb.h || 54;
      const hit = hitsFixed(tx, ty, lb.w, th) || hitsFixed(lb.x - 10, lb.y - 10, 20, 20) // the tag, or the dot itself, under a fixed part
        || vis.some(o => o !== lb && o.a > .05 && o.x > tx - 10 && o.x < tx + lb.w + 10 && o.y > ty - 10 && o.y < ty + th + 10); // or the tag over another building's dot
      lb.fz = lerp(lb.fz == null ? (hit ? 0 : 1) : lb.fz, hit ? 0 : 1, .4); if (lb.fz < .02) lb.fz = 0; lb.a *= lb.fz;
      if (!lb.h) lb.h = lb.el.querySelector('.tag').offsetHeight || 54; }
    lb.el.style.transform = `translate3d(${lb.x - O.x}px,${lb.y - O.y}px,0)`;
    lb.el.style.opacity = lb.a;
    lb.el.style.zIndex = Math.round(lb.y);
    lb.el.classList.toggle('sel', selected === lb.id);
    const live = L === cur && lb.a > .3; // a faded, lost or old-layer label is not clickable anywhere
    tagLive(lb.el.querySelector('.tag'), live);
    const hb = lb.el.querySelector('.hit'); if (hb) hb.style.pointerEvents = live ? 'auto' : 'none';
  }
  // horizon for the grade
  if (L.c.horizon) {
    const p = trackAt(L, L.c.horizon, f);
    if (p) L.hy = clamp((M.ty + (p.y + (L.c.hdy || 0)) * M.s) / H, 0.02, 0.85);
  } else L.hy = L.c.hy;
  L.lights = []; L.city = []; // no drawn night lights anywhere (SPEC C40)
}

// ---------------------------------------------------------------- switching views
let switching = false;
function goView(id, opts = {}) {
  const view = VIEW_OF(id); if (!view) return;
  lastActive = performance.now();
  const cc = clipFor(view, grade.u);
  if (cur && cur.view.id === id && cur.c === cc) { opts.then && opts.then(); return; }
  const L = makeLayer(view, opts.t != null ? opts.t : (STILL ? 0 : Math.random() * 6), cc);
  layers.forEach(o => { o.target = 0; if (opts.slow) o.slow = true; });
  if (opts.slow) L.slow = true;
  layers.push(L); cur = L;
  L.onShown = opts.then;
  document.body.classList.toggle('home', !!view.home);
  const c = TONE[view.group];
  menuLit(id);
  $('place').style.opacity = 0;
  if (view.home) { $('homeB').textContent = cc.sub; buildHome(); fitCaptions(); settleNames(); return; }
  setTimeout(() => {
    $('placeO').textContent = view.group; $('placeA').textContent = k2Place(view, cc); $('placeB').textContent = k2Sub(view, cc);
    $('place').style.setProperty('--c', c); fitCaptions(); settleNames(); $('place').style.opacity = 1;
  }, 700);
}
// Where the menu, the titles and the rest of the frame stand: fit-screen.css; fitMenu() and fitCaptions(): fit-screen.js.
// Her spoken reply rises above the typing bar, and a wide card can reach down to the bottom left. Where either would touch the title
// (a long title on a narrower window), the title fades out while she speaks or the card is open, and comes back after, as a building
// label does on a fixed part (SPEC C22). The card is measured where it comes to rest, not where it slides in from.
function hushCaptions() {
  const rp = $('reply'); let tb = null;
  if (+rp.style.opacity > 0 && rp.textContent) { const rg = document.createRange(); rg.selectNodeContents(rp); tb = rg.getBoundingClientRect(); }
  const at = $('fitCards').getBoundingClientRect(), px = at.left + panel.offsetLeft, py = at.top + panel.offsetTop, pb = panel.classList.contains('open') ? { left: px, top: py, right: px + panel.offsetWidth, bottom: py + panel.offsetHeight } : null;
  const dock = ['card-panel', 'debate-panel'].map(i => document.getElementById(i)).find(e => e && !e.hidden); const db = dock ? dock.getBoundingClientRect() : null; // her card (bridge-menu.js calls this as it opens and closes)
  const near = (r, b, g) => !!b && r.left < b.right + g && b.left < r.right + g && r.top < b.bottom + g && b.top < r.bottom + g;
  for (const id of ['place', 'homeHead']) { const e = $(id), r = e.getBoundingClientRect();
    e.classList.toggle('hush', r.height > 1 && (near(r, tb, 12) || near(r, pb, 12) || near(r, db, 12))); }
}
// The light changed enough that this neighborhood now has another clip (City at sunset, at nightfall): dissolve to it.
function checkClipForHour() {
  if (!cur || switching) return;
  const cc = clipFor(cur.view, grade.u);
  if (cc !== cur.c) goView(cur.view.id, { t: 0, slow: true });
}

// ---------------------------------------------------------------- grade (follows the real clock)
const PRESETS = [ // u = 0 daylight, 1 golden, 2 dusk, 3 blue hour, 4 night
  { f: [1, 1, 1, 0, 0], top: [255, 255, 255], hor: [255, 255, 255], gnd: [252, 252, 252], warm: .04, teal: .03, glow: [255, 236, 210, .05], vig: .24, grain: .04, lights: 0 }, // noon: his footage is already graded, so the page adds almost nothing
  { f: [1.02, 1.22, 1.16, .03, -7], top: [214, 172, 170], hor: [255, 204, 160], gnd: [214, 188, 176], warm: .26, teal: .14, glow: [255, 168, 88, .5], vig: .44, grain: .06, lights: .06 },
  { f: [.92, 1.12, 1.10, .08, -6], top: [92, 98, 172], hor: [252, 164, 122], gnd: [118, 110, 150], warm: .22, teal: .16, glow: [255, 130, 90, .34], vig: .50, grain: .07, lights: .45 },
  // blue hour and night on a day clip: clearly dark (the owner, 2026-11-13: "darker nights"), but never crushed: the lights still read
  { f: [.80, 1.14, .96, 0, -8], top: [74, 92, 160], hor: [132, 146, 200], gnd: [80, 92, 136], warm: .05, teal: .22, glow: [255, 175, 110, .20], vig: .56, grain: .07, lights: .9 },
  { f: [.70, 1.16, .90, 0, -10], top: [50, 62, 118], hor: [100, 112, 166], gnd: [62, 72, 114], warm: .03, teal: .24, glow: [255, 160, 90, .18], vig: .62, grain: .08, lights: 1 }
];
// Real dusk or night footage already carries its light: only a touch of contrast and a soft vignette, no drawn lights.
const NATIVE = { f: [1.03, 1.08, 1.06, 0, 0], top: [255, 255, 255], hor: [255, 255, 255], gnd: [250, 250, 252], warm: .03, teal: .04, glow: [255, 200, 150, .06], vig: .34, grain: .05, lights: 0 };
const grade = { u: 0, lights: 0, hour: 12, live: true, nat: 0 };
const SUN_AT = (window.CITY_SUN && isFinite(window.CITY_SUN.lat) && isFinite(window.CITY_SUN.lon)) ? window.CITY_SUN : { lat: 0, lon: -new Date().getTimezoneOffset() / 4 }; // the saved place (template-config.js); without one, the equator at the computer's own time-zone longitude
function sunElev(date) { // degrees at the saved place (NOAA-style approximation)
  const lat = SUN_AT.lat * Math.PI / 180, lon = SUN_AT.lon;
  const start = Date.UTC(date.getUTCFullYear(), 0, 0);
  const doy = (date - start) / 864e5;
  const g = 2 * Math.PI / 365 * (doy - 1);
  const decl = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
  const eqt = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const utcMin = date.getUTCHours() * 60 + date.getUTCMinutes() + date.getUTCSeconds() / 60;
  const tst = utcMin + eqt + 4 * lon;
  const ha = (tst / 4 - 180) * Math.PI / 180;
  const cz = Math.sin(lat) * Math.sin(decl) + Math.cos(lat) * Math.cos(decl) * Math.cos(ha);
  return 90 - Math.acos(clamp(cz, -1, 1)) * 180 / Math.PI;
}
function uFromElev(e) {
  if (e > 14) return 0; if (e > 4) return (14 - e) / 10; if (e > -2) return 1 + (4 - e) / 6;
  if (e > -6) return 2 + (-2 - e) / 4; if (e > -12) return 3 + (-6 - e) / 6; return 4;
}
function phaseName(u, morning) {
  if (u < .5) return 'Daylight'; if (u < 1.5) return 'Golden hour'; if (u < 2.5) return morning ? 'Dawn' : 'Dusk'; if (u < 3.5) return 'Blue hour'; return 'Night';
}
function dateAtHour(h) { const d = new Date(); d.setHours(Math.floor(h), Math.round((h % 1) * 60), 0, 0); return d; }
let gradeKey = '';
function applyGrade(hy, sunX) {
  const now = new Date();
  const h = grade.live ? now.getHours() + now.getMinutes() / 60 : grade.hour;
  const d = grade.live ? now : dateAtHour(h);
  const u = uFromElev(sunElev(d));
  grade.u = lerp(grade.u, u, grade.snap ? 1 : .06); grade.snap = false;
  const i = Math.min(3, Math.floor(grade.u)), k = grade.u - i, A = PRESETS[i], B = PRESETS[i + 1];
  grade.nat = lerp(grade.nat, cur && cur.c.native ? 1 : 0, grade.snapNat ? 1 : .05); grade.snapNat = false;
  const n = grade.nat, lift = (cur && cur.c.lift) || 1;
  const N0 = lift === 1 ? NATIVE : Object.assign({}, NATIVE, { f: [NATIVE.f[0] * lift, NATIVE.f[1] * .97, NATIVE.f[2], 0, 0] });
  const mix = (a, b) => a.map((v, j) => lerp(v, b[j], k));
  const nat = (a, b) => a.map((v, j) => lerp(v, b[j], n));
  const f = nat(mix(A.f, B.f), N0.f), top = nat(mix(A.top, B.top), N0.top), hor = nat(mix(A.hor, B.hor), N0.hor), gnd = nat(mix(A.gnd, B.gnd), N0.gnd), glow = nat(mix(A.glow, B.glow), N0.glow);
  const warm = lerp(lerp(A.warm, B.warm, k), N0.warm, n), teal = lerp(lerp(A.teal, B.teal, k), N0.teal, n), vig = lerp(lerp(A.vig, B.vig, k), N0.vig, n);
  grade.lights = 0; // no drawn night lights (SPEC C40); night is only darker
  const key = [grade.u.toFixed(3), hy.toFixed(3), sunX.toFixed(2), n.toFixed(3), lift].join();
  if (key !== gradeKey) {
    gradeKey = key;
    const rgb = c => `rgb(${c.map(Math.round).join(',')})`;
    // no filter over the whole screen (it costs frames on the 49-inch): the darkening is folded into the multiply layer instead
    const br = Math.min(1, f[0]); for (const a of [top, hor, gnd]) { a[0] *= br; a[1] *= br; a[2] *= br; }
    $('stage').style.filter = f[0] > 1.05 ? `brightness(${f[0].toFixed(3)})` : 'none';
    const hp = (hy * 100);
    $('ovMul').style.background = `linear-gradient(to bottom, ${rgb(top)} 0%, ${rgb(mix([top[0], top[1], top[2]], hor).map((v, j) => (v + hor[j]) / 2))} ${Math.max(0, hp - 14).toFixed(1)}%, ${rgb(hor)} ${hp.toFixed(1)}%, ${rgb(gnd)} ${(hp + 9).toFixed(1)}%, ${rgb(gnd.map(v => v * .86))} 100%)`;
    $('ovSoft').style.background = `radial-gradient(ellipse 70% 60% at ${(sunX * 100).toFixed(0)}% ${hp.toFixed(1)}%, rgba(255,170,90,${(warm * 2.2).toFixed(3)}), rgba(255,170,90,0) 70%), linear-gradient(rgba(20,90,120,${teal.toFixed(3)}), rgba(10,60,100,${(teal * 1.4).toFixed(3)}))`;
    $('ovGlow').style.background = `radial-gradient(ellipse 60% 34% at ${(sunX * 100).toFixed(0)}% ${hp.toFixed(1)}%, rgba(${glow.slice(0, 3).map(Math.round).join(',')},${glow[3].toFixed(3)}), rgba(0,0,0,0) 72%)`;
    $('ovVig').style.background = `radial-gradient(ellipse 85% 80% at 50% 48%, rgba(0,0,0,0) 52%, rgba(2,4,10,${vig.toFixed(3)}) 100%), linear-gradient(to bottom, rgba(2,4,10,${(vig * .45).toFixed(3)}), rgba(0,0,0,0) 22%, rgba(0,0,0,0) 70%, rgba(2,4,10,${(vig * .7).toFixed(3)}))`;
    $('grain').style.opacity = lerp(A.grain, B.grain, k).toFixed(3);
  }
}
setInterval(checkClipForHour, 900);

// grain tile, moved every frame
(function () {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); const im = g.createImageData(256, 256);
  for (let i = 0; i < im.data.length; i += 4) { const v = 128 + (Math.random() + Math.random() + Math.random() - 1.5) * 90; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
  g.putImageData(im, 0, 0); $('grain').style.backgroundImage = `url(${c.toDataURL()})`;
})();

