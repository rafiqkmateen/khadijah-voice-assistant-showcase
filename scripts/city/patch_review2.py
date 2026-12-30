# Review fixes, patch 2 (SPEC 1.7.0): the new clips and tracks, Home as grouped pins, no reserved
# lots, no night lights. Run once.
"""Apply review fixes, patch 2, to the page. Run once."""

import re

P = "index.html"
s = open(P, encoding="utf-8").read()


def rep(old, new):
    """Replace old with new, stopping unless it is found once."""
    global s
    assert s.count(old) == 1, ("count %d: " % s.count(old)) + old[:80]
    s = s.replace(old, new)


def cut(a, b, new):  # replace from the start of a up to (not including) b
    """Replace from the start of a up to (not including) b."""
    global s
    i = s.index(a)
    j = s.index(b, i)
    s = s[:i] + new + s[j:]


# ---- scripts: the new tracks
rep(
    '<script src="tracks-city.js"></script>\n<script src="tracks-home.js"></script>\n',
    '<script src="tracks-4k.js"></script>\n',
)
rep(
    "Object.assign(TRACKS, CITY_TRACKS);\nObject.assign(TRACKS['art-to-city'].pts, "
    "HOME_TRACKS['art-to-city']); // the bridge, for Home's map\n",
    "Object.assign(TRACKS, TRACKS4K); // every clip is 3840 by 1080, made from his own "
    "footage (SPEC C42)\n",
)

# ---- the views
cut(
    "const VIEWS = [",
    "// Which clip a neighborhood shows",
    """const VIEWS = [
  { id: 'financial', group: 'Financial Engines', clips: [{ clip: 'financial', place: 'Downtown \
Bogota', sub: 'The bank towers and the mountains, Colombia', hy: 0.36, sun: 0.18 }] },
  { id: 'research', group: 'Market Research', clips: [{ clip: 'research', place: 'The bank \
towers', sub: 'Downtown Tulsa at night, the BOK Tower on the right', hy: 0.2, sun: 0.2, native: \
true, lift: 1.32 }] },
  { id: 'system', group: 'System Applications', clips: [{ clip: 'system', place: 'The data \
center', sub: 'The white building on open ground, and the blocks beyond', hy: 0.14, sun: 0.8 }] },
  { id: 'personal', group: 'Personal Core', clips: [{ clip: 'personal', place: 'The South \
Philadelphia sports complex', sub: 'The arena and Lincoln Financial Field, from the air', hy: 0.1,\
 sun: 0.3, native: true }] },
  { id: 'claude', group: 'Claude', clips: [{ clip: 'claude', place: 'Off San Andres', sub: 'A \
launch crossing the open water, San Andres island, Colombia', hy: 0.08, sun: 0.9 }] },
  { id: 'google', group: 'Google', clips: [{ clip: 'google', place: 'Plaza de Bolivar', sub: 'The \
old center of Bogota, Colombia', hy: 0.06, sun: 0.85 }] },
  // Cartagena: the cathedral tower by day and at dusk, the Clock Tower lit on New Year's Eve at \
night (SPEC C2)
  { id: 'cartagena', group: 'Cartagena', clips: [
    { clip: 'cartagena-day', upTo: 3, place: 'The old city', sub: 'The cathedral tower over \
Cartagena, Colombia', hy: 0.64, sun: 0.65 },
    { clip: 'cartagena-night', place: 'The Clock Tower', sub: 'Cartagena, Colombia, lit on New \
Year\\'s Eve', hy: 0.6, sun: 0.65, native: true, cx: 2700 }] },
  { id: 'drone', group: 'Drone', clips: [{ clip: 'drone', place: 'San Andres', sub: 'San Andres \
island, Colombia: the cliff and the water slide', hy: 0.3, sun: 0.5 }] }
];
""",
)
cut(
    "const HOME = {",
    "const VIEW_OF = ",
    """// Home follows the hour, all Philadelphia (SPEC C15): his Parkway flight by day, the \
skyline at golden hour and dusk, the Ben Franklin Bridge lit green at night.
const HOME = { id: 'home', group: 'Home', home: true, clips: [
  { clip: 'home-day', upTo: 1, place: 'Philadelphia', sub: 'The Parkway to City Hall, from the \
Art Museum', hy: 0.2, sun: 0.18 },
  { clip: 'home-golden', upTo: 3, place: 'Philadelphia', sub: 'Center City at golden hour', hy: \
0.16, sun: 0.18, native: true },
  { clip: 'home-night', place: 'Philadelphia', sub: 'The Ben Franklin Bridge lit green, and the \
city behind it', hy: 0.2, sun: 0.18, native: true }] };
""",
)
# the layout may centre on a column for the laptop (Cartagena's night clip keeps the Clock Tower in
# view)
rep(
    "return { s, tx: (W - tr.w * s) / 2, ty: (H - tr.h * s) / 2, narrow: false };",
    "let tx = (W - tr.w * s) / 2; if (L.c.cx && tr.w * s > W) tx = clamp(W / 2 - L.c.cx "
    "* s, W - tr.w * s, 0);\n  return { s, tx, ty: (H - tr.h * s) / 2, narrow: false };",
)

# ---- no reserved lots (C44)
rep(
    "return GRAPH.nodes.filter(n => n.group === view.group || (view.id === 'drone' && "
    "n.type === 'tbu'));",
    "return GRAPH.nodes.filter(n => n.group === view.group && n.type !== 'tbu');",
)
cut(
    "    if (n.type === 'tbu') {\n      const e = document.createElement('div'); "
    "e.className = 'lot'",
    "    if (OFFFRAME[n.id]) {",
    "",
)
cut("  // one caption for the reserved lots\n", "}\nfunction dropLayer", "")
# ---- no night lights (C40)
cut(
    "  // night: warm glow on each labelled building",
    "// ---------------------------------------------------------------- switching views",
    "  L.lights = []; L.city = []; // no drawn night lights anywhere (SPEC C40)\n}\n\n",
)
rep(
    "grade.lights = lerp(A.lights, B.lights, k) * (1 - n);",
    "grade.lights = 0; // no drawn night lights (SPEC C40); night is only darker",
)

# ---- Home as grouped pins (C17)
cut(
    "const HOME_MARKS =",
    "// ---------------------------------------------------------------- Today (SPEC C21)",
    """// Home (SPEC C17): every node is a colored dot with its name, on the city, grouped by \
neighborhood; each group sits on its own tracked
// spot with a soft glow of its section's color behind it. No heading, no anchor, no line. Two \
sets of spots (the 49-inch spreads wide,
// the laptop keeps them inside the middle of the picture); ids ending ~n are the laptop's.
const HGROUPS = {}; // view id -> {x, y}: where the group's middle is on screen
const aidOf = (L, id) => (W / H < 2.6 && L.tr.pts[id + '~n']) ? id + '~n' : id;
function pinOffsets(n) { const o = []; for (let i = 0; i < n; i++) o.push([n > 1 ? (i % 2 ? 30 : \
-30) : 0, (i - (n - 1) / 2) * 46]); return o; }
function unlight() { document.querySelectorAll('#hpins .hpin.sel,#hpins .hgroup.lit').forEach(e \
=> e.classList.remove('sel', 'lit')); $('menu').querySelectorAll('.hl').forEach(b => \
b.classList.remove('hl')); }
function lightPin(vid, id) { unlight(); const p = document.querySelector(`#hpins \
.hpin[data-node="${id}"]`); p && p.classList.add('sel'); rowLight(vid, true); const g = \
document.querySelector(`#hpins .hgroup[data-v="${vid}"]`); g && g.classList.add('lit'); }
function lightSection(vid) { unlight(); document.querySelectorAll(`#hpins .hgroup[data-v="${vid}\
"] .hpin`).forEach(p => p.classList.add('sel')); rowLight(vid, true); const g = \
document.querySelector(`#hpins .hgroup[data-v="${vid}"]`); g && g.classList.add('lit'); }
function buildHome() {
  const hp = $('hpins');
  if (!hp.children.length) VIEWS.forEach(v => {
    const c = TONE[v.group], nodes = nodesOfView(v), off = pinOffsets(nodes.length);
    const g = document.createElement('div'); g.className = 'hgroup'; g.dataset.v = v.id; \
g.style.setProperty('--c', c);
    g.innerHTML = '<i class="hglow"></i>' + nodes.map((n, i) => `<div class="hpin" \
data-node="${n.id}" style="--c:${c};--dx:${off[i][0]}px;--dy:${off[i][1]}px"><i \
class="dot"></i><div class="tag" data-node="${n.id}"><b>${n.label}</b></div></div>`).join('');
    g.querySelectorAll('.hpin').forEach(p => {
      const id = p.dataset.node, tag = p.querySelector('.tag');
      tag.addEventListener('click', ev => { ev.stopPropagation(); lastActive = performance.now(); \
openNode(id); });
      tag.addEventListener('pointerenter', () => lightPin(v.id, id));
      tag.addEventListener('pointerleave', unlight);
    });
    hp.appendChild(g);
  });
  buildToday();
}
function hidePeek() { unlight(); }
// A pick from Home: the picture pushes in toward it while the neighborhood dissolves in and \
takes over the screen.
function homeOpen(id, anchor) {
  unlight(); lastActive = performance.now();
  const L = cur, r = anchor && anchor.getBoundingClientRect();
  if (L && L.view.home && r) { L.el.style.transition = 'transform 2.2s cubic-bezier(.3,.6,.2,1)'; \
L.el.style.transformOrigin = `${r.left + r.width / 2}px ${r.top + r.height / 2}px`; \
L.el.style.transform = 'scale(1.3)'; }
  openSection(id);
}
function goHome() { closePanel(); unlight(); goView('home'); }
function updateHome() {
  const hp = $('hpins'), L = cur;
  if (!L || !L.view.home || !L.M) { hp.style.opacity = 0; return; }
  hp.style.opacity = 1;
  const M = L.M, la = clamp((L.op - .5) * 2, 0, 1) * (document.body.classList.contains('intro') ? \
0 : 1);
  for (const g of hp.children) {
    const v = g.dataset.v, p = trackAt(L, aidOf(L, '@g-' + v), L.f);
    if (!p) { g.style.opacity = 0; g.classList.remove('live'); continue; }
    const x = M.tx + p.x * M.s, y = M.ty + p.y * M.s; HGROUPS[v] = { x, y };
    g.style.transform = `translate3d(${x}px,${y}px,0)`; g.style.opacity = la * p.life;
    g.classList.toggle('live', la * p.life > .3 && !document.body.classList.contains('panelOpen'));
  }
}

""",
)
# ---- the menu: pointing from Home lights the group; no peek, no style switch
rep(
    "if (cur && cur.view.home && homeStyle === 'map') homeOpen(b.dataset.v, b); else { "
    "hidePeek(); openSection(b.dataset.v); }",
    "if (cur && cur.view.home) homeOpen(b.dataset.v, b); else { hidePeek(); "
    "openSection(b.dataset.v); }",
)
rep(
    "b.addEventListener('pointerenter', () => { if (cur && cur.view.home && homeStyle "
    "=== 'map' && !document.body.classList.contains('panelOpen')) { "
    "showPeek(b.dataset.v, b); markLight(b.dataset.v, true); } });\n    "
    "b.addEventListener('pointerleave', () => { hidePeek(); markLight(b.dataset.v, "
    "false); });",
    "b.addEventListener('pointerenter', () => { if (cur && cur.view.home && "
    "!document.body.classList.contains('panelOpen')) lightSection(b.dataset.v); });\n   "
    " b.addEventListener('pointerleave', unlight);",
)
rep(
    "function markLight(id, on) { const mk = HOME_MARKS.find(x => x.v === id); if (mk "
    "&& mk.el) mk.el.classList.toggle('sel', on); }\n",
    "",
)
rep(
    "const FIXED = ['#menu', '#sys', '#pill', '#place', '#homeHead', '#today', '#cards "
    ".hc', '#bar', '#panel', '#title'];",
    "const FIXED = ['#menu button', '#sys', '#pill', '#place', '#homeHead', '#today', "
    "'#bar', '#panel', '#title'];",
)
rep("setHomeStyle(homeStyle);\n", "")
# ---- the page
rep(
    '  <div id="hsw" class="glass" role="group" aria-label="Home style"><button '
    'type="button" data-style="map">Map</button><button type="button" '
    'data-style="cards">Postcards</button></div></div>\n<div id="hmarks" '
    'class="homeOnly"></div>\n<div id="cards" class="homeOnly chrome"></div>\n',
    '</div>\n<div id="hpins" class="homeOnly"></div>\n',
)
s = re.sub(r'<div id="peek">.*?</div>\n', "", s, count=1, flags=re.S)
# css: drop the old Home styles, add the pins
s = re.sub(r"#hsw[^\n]*\n", "", s)
s = re.sub(r"body\.style-map #cards\{[^\n]*\n", "", s)
s = re.sub(r"body\.style-cards #hmarks\{[^\n]*\n", "", s)
rep(
    "body.panelOpen #cards,body.panelOpen #hmarks{opacity:0;pointer-events:none}"
    "\nbody.panelOpen #cards *{pointer-events:none !important}",
    "body.panelOpen #hpins{opacity:0 !important;pointer-events:none}\nbody.panelOpen "
    "#hpins *{pointer-events:none !important}",
)
rep(
    "@media (max-width:1700px){#cards{bottom:200px;gap:10px}.hc{width:132px}"
    "#sys{gap:12px;padding:6px 14px}}",
    "@media (max-width:1700px){#sys{gap:12px;padding:6px 14px}}",
)
rep(
    ".hmk .tag{border-left:3px solid var(--c)}",
    """#hpins{position:fixed;inset:0;pointer-events:none;transition:opacity .6s}
.hgroup{position:absolute;left:0;top:0;width:0;height:0;opacity:0;will-change:transform,opacity}
.hglow{position:absolute;left:-210px;top:-170px;width:420px;height:340px;border-radius:50%;\
background:radial-gradient(closest-side,color-mix(in srgb,var(--c) 42%,transparent),transparent);\
opacity:.7;transition:opacity .3s;pointer-events:none}
.hgroup.lit .hglow{opacity:1}
.hpin{position:absolute;left:var(--dx);top:var(--dy);width:0;height:0}
.hpin .dot{position:absolute;left:-7px;top:-7px;width:14px;height:14px;border-radius:50%;\
background:var(--c);box-shadow:0 0 0 3px rgba(255,255,255,.55),0 0 14px var(--c);\
transition:transform .25s}
.hpin .tag{position:absolute;left:14px;top:-17px;white-space:nowrap;padding:7px 13px 7px 12px;\
border-radius:10px;font-size:13px;pointer-events:none;border:1px solid rgba(255,255,255,.24);\
border-left:3px solid var(--c);background:linear-gradient(180deg,rgba(255,255,255,.26) 0,rgba(255,\
255,255,.06) 12px,rgba(255,255,255,0) 34px),var(--glass);box-shadow:0 8px 20px rgba(0,0,0,.34),\
inset 0 1px 0 rgba(255,255,255,.32);transition:transform .25s,background .25s}
.hpin .tag b{font-weight:500}
.hgroup.live .hpin .tag{pointer-events:auto;cursor:pointer}
.hpin.sel .dot{transform:scale(1.35)}
.hpin.sel .tag{transform:translateY(-2px);background:linear-gradient(180deg,rgba(255,255,255,.4) \
0,rgba(255,255,255,.14) 12px,rgba(255,255,255,.04) 34px),var(--glass2);border-color:rgba(255,255,\
255,.5);border-left-color:var(--c)}""",
)
rep(".hmk .tag span{letter-spacing:.06em;text-transform:none;font-size:11.5px}\n", "")
# ---- tests that named the old pieces
rep(
    "endIntro(); closePanel(); setHomeStyle('map'); goHome();",
    "endIntro(); closePanel(); goHome();",
)
rep(
    "#labels .pin .tag, #hmarks .pin .tag, #labels .ptr",
    "#labels .pin .tag, #hpins .hpin .tag, #labels .ptr",
)
rep(
    ".closest('#menu,#pill,#panel,#cmd,#homeHead,#today,#cards,#hmarks,#labels,#testbox')",
    ".closest('#menu,#pill,#panel,#cmd,#homeHead,#today,#hpins,#labels,#testbox')",
)
open(P, "w", encoding="utf-8").write(s)
print("ok")
