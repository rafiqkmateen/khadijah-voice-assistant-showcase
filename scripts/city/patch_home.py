# One-time patch: adds Home (both styles), Khadijah's pill, the System readout, the Today band, the
# nothing-touches rule and the tests T13 (rewritten) to T21 to the try-out copy's index.html. Every
# replacement must match exactly once.
"""Patch Home, her pill, the System readout and the Today band into index.html."""

import os
import sys

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
s = open(P, encoding="utf-8").read()


def rep(a, b, count=1):
    """Replace a with b, stopping unless it is found count times."""
    global s
    n = s.count(a)
    if n != count:
        sys.exit(f"expected {count} match(es), found {n}: {a[:80]!r}")
    s = s.replace(a, b)


# ---------------------------------------------------------------- header
rep(
    "Owner: maintainer. Version 1.0.0, 2026-11-12. Built on",
    "Owner: maintainer. Version 1.1.0, 2026-11-12 (1.1.0: try-out copy with Home in two "
    "styles, Khadijah's pill, the System readout,\n  the Today band and the "
    "nothing-touches rule, SPEC C15 to C22). Built on",
)
rep(
    "&panel=<node id>|calendar|tasks|whatsapp&cmd=...",
    "&panel=<node id>|calendar|tasks|whatsapp&cmd=...&home=map|cards",
)

# ---------------------------------------------------------------- CSS
CSS = """
/* ---- try-out copy: Home, Khadijah's pill, the System readout, the Today band (SPEC C15 to C22) \
---- */
#planet{display:none !important}
#brand{display:none !important}
#pill{position:fixed;right:28px;top:22px;width:300px;height:74px;border-radius:999px;display:flex;\
align-items:center;gap:13px;padding:8px 20px 8px 9px;--sc:rgb(139,147,255)}
#pill .pf{width:56px;height:56px;border-radius:50%;overflow:hidden;flex:none;position:relative;\
background:radial-gradient(circle at 50% 38%,rgba(255,255,255,.16),rgba(255,255,255,.03));\
box-shadow:0 0 0 1.5px var(--sc),0 0 16px -2px var(--sc);transition:box-shadow .5s}
#pill .pf video{position:absolute;left:50%;top:50%;width:132%;height:auto;\
transform:translate(-50%,-47%)}
#pill .pt{flex:1;min-width:0}
#pill .pn{font-size:10px;letter-spacing:.42em;color:var(--ink2)}
#pill .ps{display:flex;align-items:center;gap:10px;margin-top:3px}
#pill .ps b{font-size:14.5px;font-weight:600;letter-spacing:.14em;color:var(--sc);text-shadow:0 0 \
12px var(--sc);transition:color .4s}
#pill.thinking .ps b{animation:pthink 2.4s ease-in-out infinite}
@keyframes pthink{0%,100%{opacity:.5}50%{opacity:1}}
#pill canvas{flex:1;min-width:0;width:80px;height:20px}
#pill .pm{font-size:11px;color:var(--ink2);margin-top:3px;letter-spacing:.04em;white-space:nowrap}
#sys{position:fixed;left:50%;transform:translateX(-50%);top:84px;display:flex;align-items:center;\
gap:15px;padding:6px 16px;border-radius:999px;font-size:10.5px;letter-spacing:.12em;\
color:var(--ink3);white-space:nowrap}
#sys span b{font-weight:500;color:var(--ink);letter-spacing:.02em;margin-left:6px}
#sys .sample{margin-left:0}
#homeHead{position:fixed;left:44px;top:184px;text-shadow:0 2px 24px rgba(0,0,0,.55)}
#homeHead .o{font-size:10.5px;letter-spacing:.42em;text-transform:uppercase;color:var(--ink2)}
#homeHead .a{font-family:var(--serif);font-size:clamp(30px,2.6vw,44px);line-height:1.06;\
margin-top:8px}
#homeHead .b{font-family:var(--serif);font-style:italic;font-size:clamp(14px,1.05vw,17px);\
color:rgba(243,245,248,.8);margin-top:4px}
#hsw{display:inline-flex;margin-top:14px;padding:4px;border-radius:999px;gap:2px;text-shadow:none}
#hsw button{padding:6px 14px;border-radius:999px;font-size:10.5px;letter-spacing:.16em;\
text-transform:uppercase;color:var(--ink2);transition:background .3s,color .3s}
#hsw button.on{background:rgba(255,255,255,.15);color:var(--ink)}
#today{position:fixed;left:44px;bottom:40px;width:320px;padding:14px 16px 8px;border-radius:16px}
#today .h{font-size:10.5px;letter-spacing:.24em;text-transform:uppercase;color:var(--ink3);\
margin-bottom:4px}
#today button{display:flex;width:100%;justify-content:space-between;align-items:baseline;gap:12px;\
padding:8px 0;border-top:1px solid var(--edge2);text-align:left;font-size:13.5px}
#today button:first-of-type{border-top:0}
#today button b{font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#today button span{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink3);\
flex:none}
#today button:hover b{text-decoration:underline;text-underline-offset:4px;\
text-decoration-color:rgba(255,255,255,.35)}
#beyond{position:fixed;left:44px;top:340px;width:276px;display:flex;flex-direction:column;gap:7px}
#beyond .h{font-size:10px;letter-spacing:.3em;text-transform:uppercase;color:var(--ink2);\
padding-left:4px;margin-bottom:2px;text-shadow:0 1px 10px rgba(0,0,0,.6)}
#beyond button{display:flex;align-items:baseline;gap:10px;padding:9px 14px;border-radius:12px;\
text-align:left;border-left:3px solid var(--c);font-size:13.5px;font-weight:500;\
transition:transform .25s,background .25s}
#beyond button small{font-weight:400;font-size:11.5px;color:var(--ink2);white-space:nowrap;\
overflow:hidden;text-overflow:ellipsis}
#beyond button:hover{transform:translateX(4px);background:linear-gradient(180deg,rgba(255,255,255,\
.16),rgba(255,255,255,.05)),var(--glass2)}
.hmk .tag{border-left:3px solid var(--c)}
.hmk .tag span{letter-spacing:.06em;text-transform:none;font-size:11.5px}
#peek{position:fixed;left:0;top:0;width:248px;border-radius:14px;overflow:hidden;border:1px solid \
rgba(255,255,255,.3);box-shadow:0 18px 40px rgba(0,0,0,.5);opacity:0;pointer-events:none;\
transition:opacity .25s}
#peek.on{opacity:1}
#peek video{width:100%;height:140px;object-fit:cover;display:block;background:#0b0f16}
#peek p{padding:8px 12px 9px;font-size:12px;color:var(--ink2);background:rgba(12,16,24,.88)}
#peek p b{display:block;font-size:13.5px;font-weight:500;color:var(--ink)}
#cards{position:fixed;left:50%;transform:translateX(-50%);bottom:206px;display:flex;gap:12px}
.hc{width:150px;border-radius:12px;overflow:hidden;text-align:left;transition:transform .3s \
cubic-bezier(.2,.7,.2,1),border-color .3s,box-shadow .3s;padding:0}
.hc video{width:100%;height:84px;object-fit:cover;display:block;background:#0b0f16}
.hc p{padding:7px 10px 8px;font-size:12px;font-weight:600;border-top:3px solid var(--c)}
.hc p small{display:block;font-weight:400;color:var(--ink2);font-size:10.5px;white-space:nowrap;\
overflow:hidden;text-overflow:ellipsis}
.hc:hover{transform:translateY(-8px) scale(1.06);border-color:rgba(255,255,255,.45);box-shadow:0 \
14px 30px rgba(0,0,0,.5)}
.homeOnly{transition:opacity .6s}
body:not(.home) .homeOnly{display:none !important}
body.home #place{display:none}
body.style-map #cards{display:none}
body.style-cards #beyond,body.style-cards #hmarks{display:none}
body.panelOpen #cards,body.panelOpen #hmarks{opacity:0;pointer-events:none}
body.panelOpen #cards *{pointer-events:none !important}
@media (max-width:1700px){#cards{bottom:200px}.hc{width:140px}#beyond{top:322px}\
#homeHead{top:168px}#sys{gap:12px;padding:6px 14px}}
@media (min-width:1800px){.hc{width:170px}.hc video{height:96px}#beyond{top:356px}}
"""
rep("@media (max-width:1100px){", CSS.strip() + "\n@media (max-width:1100px){")
# the card panel starts under her pill now, and ends where it did
rep(
    "#panel{position:fixed;right:28px;top:96px;max-height:calc(100vh - 250px);",
    "#panel{position:fixed;right:28px;top:112px;max-height:calc(100vh - 266px);",
)
# the menu sits between the clock and her pill: never wider than that gap
rep(
    "#menu{position:fixed;left:50%;top:30px;transform:translateX(-50%);display:flex;"
    "align-items:center;gap:2px;padding:5px;border-radius:999px;max-width:calc(100vw - "
    "560px);",
    "#menu{position:fixed;left:50%;top:30px;transform:translateX(-50%);display:flex;"
    "align-items:center;gap:2px;padding:5px;border-radius:999px;max-width:calc(100vw - "
    "720px);",
)
rep(
    "@media (max-width:1700px){#menu{max-width:calc(100vw - 400px)}#menu "
    "button{padding:8px 10px;font-size:10.5px;letter-spacing:.08em}",
    "@media (max-width:1700px){#menu{max-width:calc(100vw - 690px)}#menu "
    "button{padding:8px 7px;font-size:10px;letter-spacing:.05em}",
)

# ---------------------------------------------------------------- HTML
rep(
    '<div id="brand" class="chrome">Khadijah</div>',
    """<div id="brand" class="chrome">Khadijah</div>
<div id="pill" class="glass chrome" role="status" aria-live="polite" title="Khadijah">
  <div class="pf"><video id="pillFace" src="../assets/khadijah_face.webm" muted loop autoplay \
playsinline></video></div>
  <div class="pt"><div class="pn">KHADIJAH</div><div class="ps"><b id="pillState">LISTENING</b><ca\
nvas id="pillWave" width="160" height="40"></canvas></div>
  <div class="pm"><span id="pillModel">Haiku</span> · voice ready<span \
class="sample">Sample</span></div></div>
</div>
<div id="sys" class="glass chrome" aria-label="Machine readout"></div>""",
)
rep(
    '<div id="title">',
    """<div id="homeHead" class="homeOnly chrome"><div class="o">Home</div><div class="a" \
id="homeA">Philadelphia</div><div class="b" id="homeB"></div>
  <div id="hsw" class="glass" role="group" aria-label="Home style"><button type="button" \
data-style="map">Map</button><button type="button" data-style="cards">Postcards</button></div></di\
v>
<div id="hmarks" class="homeOnly"></div>
<div id="beyond" class="homeOnly chrome"></div>
<div id="cards" class="homeOnly chrome"></div>
<div id="today" class="glass homeOnly chrome"></div>
<div id="peek"><video muted loop playsinline></video><p></p></div>
<div id="title">""",
)
rep(
    '<script src="tracks-city.js"></script>',
    '<script src="tracks-city.js"></script>\n<script src="tracks-home.js"></script>',
)

# ---------------------------------------------------------------- data: Home is a view of its own,
# not one of the eight
rep(
    "Object.assign(TRACKS, CITY_TRACKS);",
    "Object.assign(TRACKS, CITY_TRACKS);\nObject.assign(TRACKS['art-to-city'].pts, "
    "HOME_TRACKS['art-to-city']); // the bridge, for Home's map",
)
rep(
    "const VIEW_OF = id => VIEWS.find(v => v.id === id);",
    """// Home: the whole city with no card labels (SPEC C15). The Parkway from the Art Museum, \
framed wide enough to hold both the
// Center City towers and the Ben Franklin Bridge on the far-left horizon. It is not one of the \
eight neighborhoods.
const HOME = { id: 'home', group: 'Home', home: true, clips: [{ clip: 'art-to-city', place: \
'Philadelphia', sub: 'The Parkway to City Hall, from the Art Museum', cx: 700, horizon: \
'@cityhall', hdy: -20, sun: 0.18 }] };
const VIEW_OF = id => id === 'home' ? HOME : VIEWS.find(v => v.id === id);""",
)

# ---------------------------------------------------------------- labels keep clear of every fixed
# part (SPEC C22)
rep(
    "      if (panel.classList.contains('open') && x > W - 460) a *= .12; // keep clear "
    "of the open panel\n      if (Math.hypot(x - planet.x, y - planet.y) < 140) a *= "
    ".25; // and clear of Khadijah\n",
    "      if (panel.classList.contains('open') && x > W - 460) a *= .12; // keep clear "
    "of the open panel\n",
)
rep(
    "    lb.el.style.transform = `translate3d(${lb.x}px,${lb.y}px,0)`;\n    "
    "lb.el.style.opacity = lb.a;",
    """    // nothing touches (SPEC C22): a tag that would sit on a fixed part fades out, and \
back in when it is clear
    { const tx = lb.x + shift, ty = up ? lb.y - lb.stem - 4 - (lb.h || 54) : lb.y + lb.stem + 4;
      const hit = hitsFixed(tx, ty, lb.w, lb.h || 54);
      lb.fz = lerp(lb.fz == null ? (hit ? 0 : 1) : lb.fz, hit ? 0 : 1, .4); if (lb.fz < .02) \
lb.fz = 0; lb.a *= lb.fz;
      if (!lb.h) lb.h = lb.el.querySelector('.tag').offsetHeight || 54; }
    lb.el.style.transform = `translate3d(${lb.x}px,${lb.y}px,0)`;
    lb.el.style.opacity = lb.a;""",
)

# ---------------------------------------------------------------- switching views: Home on or off
rep(
    "  document.querySelectorAll('#menu button[data-v]').forEach(b => "
    "b.classList.toggle('on', b.dataset.v === id));",
    "  document.querySelectorAll('#menu button[data-v]').forEach(b => "
    "b.classList.toggle('on', b.dataset.v === id));\n  "
    "document.body.classList.toggle('home', !!view.home);",
)
rep(
    "  setTimeout(() => {\n    $('placeO').textContent = view.group;",
    "  if (view.home) { $('homeB').textContent = cc.sub; buildHome(); return; }\n  "
    "setTimeout(() => {\n    $('placeO').textContent = view.group;",
)

# ---------------------------------------------------------------- her state goes to the pill
rep(
    "function setState(s) { planet.state = s; }",
    """function setState(s) { planet.state = s; pillSet(s); }
// Khadijah's pill (SPEC C19): her app's words (core-status.js CORE_LABELS) and colours \
(style.css: --accent while she listens,
// --warn pulsing while she thinks, her talking mood colour = the Cartagena tone (mood.js), dim \
with the microphone off).
const PILL_WORD = { idle: 'LISTENING', listening: 'LISTENING', thinking: 'THINKING', speaking: \
'TALKING', 'mic-off': 'STANDBY' };
const PILL_COL = { LISTENING: 'rgb(139, 147, 255)', THINKING: 'rgb(232, 176, 90)', TALKING: null, \
STANDBY: 'rgba(255, 255, 255, 0.45)' };
const pill = { word: 'LISTENING', amp: .15, phase: 0 };
function pillSet(s) {
  const w = PILL_WORD[s] || 'LISTENING'; pill.word = w;
  const el = $('pill'); if (!el) return;
  $('pillState').textContent = w;
  el.style.setProperty('--sc', PILL_COL[w] || TONE.Cartagena);
  el.classList.toggle('thinking', w === 'THINKING');
}
function drawPillWave(dt) {
  const cv = $('pillWave'); if (!cv) return; const g = cv.getContext('2d');
  const target = { LISTENING: .16, THINKING: .32, TALKING: .9, STANDBY: 0 }[pill.word];
  const speed = { LISTENING: 2.2, THINKING: 1.2, TALKING: 9, STANDBY: 0 }[pill.word];
  pill.amp = lerp(pill.amp, target * (pill.word === 'TALKING' ? .55 + .45 * \
Math.abs(Math.sin(performance.now() / 170)) : 1), .12);
  pill.phase += dt * speed;
  g.clearRect(0, 0, cv.width, cv.height); g.lineWidth = 3; g.strokeStyle = \
getComputedStyle($('pill')).getPropertyValue('--sc'); g.globalAlpha = pill.word === 'STANDBY' ? \
.5 : 1;
  g.beginPath();
  for (let x = 0; x <= cv.width; x += 2) {
    const k = x / cv.width, env = Math.sin(Math.PI * k);
    const y = cv.height / 2 + env * pill.amp * (cv.height * .42) * (Math.sin(k * 14 + pill.phase) \
* .7 + Math.sin(k * 31 - pill.phase * 1.7) * .3);
    x ? g.lineTo(x, y) : g.moveTo(x, y);
  }
  g.stroke();
}""",
)

# ---------------------------------------------------------------- panel open: body class for the
# Home parts
rep(
    "function closePanel() { panel.classList.remove('open'); selected = null; }",
    "function closePanel() { panel.classList.remove('open'); selected = null; "
    "document.body.classList.remove('panelOpen'); }",
)
rep(
    "panel.classList.add('open'); }",
    "panel.classList.add('open'); document.body.classList.add('panelOpen'); }",
)

# ---------------------------------------------------------------- menu: Home first
rep(
    "  m.innerHTML = VIEWS.map(v =>",
    "  m.innerHTML = '<button data-v=\"home\">Home</button>' + VIEWS.map(v =>",
)
rep(
    "    if (b.dataset.v) openSection(b.dataset.v);",
    "    if (b.dataset.v === 'home') goHome(); else if (b.dataset.v) openSection(b.dataset.v);",
)
rep(
    "  for (const v of VIEWS) if (new RegExp('^(open|show( me)?|go to|take me to)",
    "  if (/^(go |take me )?(back )?home$|^(open|show( me)?|go to)( the)? home( "
    "screen)?$/.test(t)) return act(goHome, 'Home. The whole city.');\n  for (const v "
    "of VIEWS) if (new RegExp('^(open|show( me)?|go to|take me to)",
)

# ---------------------------------------------------------------- idle: back to Home, and stay
# there (SPEC C15)
rep(
    """// ---------------------------------------------------------------- idle drift: every \
minute or so, on to the next neighborhood
let lastActive = performance.now();
const DRIFT = Q.get('nodrift') !== '1' && !STILL;
setInterval(() => {
  if (!DRIFT || panel.classList.contains('open') || listening) return;
  if (performance.now() - lastActive > 65000) {
    const i = VIEWS.indexOf(cur.view); goView(VIEWS[(i + 1) % VIEWS.length].id); lastActive = \
performance.now() - 0;
  }
}, 2000);""",
    """// ---------------------------------------------------------------- idle: left alone a \
minute in a neighborhood, back to Home
let lastActive = performance.now();
const DRIFT = Q.get('nodrift') !== '1' && !STILL;
let driftOn = DRIFT, IDLE_MS = 65000;
setInterval(() => {
  if (!driftOn || !cur || cur.view.home || panel.classList.contains('open') || listening) return;
  if (performance.now() - lastActive > IDLE_MS) goHome();
}, 500);""",
)

# ---------------------------------------------------------------- the frame loop: keep each
# layer's place, draw Home and the pill
rep(
    "    const f = srcFrame(L);\n    updateLabels(",
    "    const f = srcFrame(L); L.M = M; L.f = f;\n    updateLabels(",
)
rep(
    "  drawPlanet(dt, now);\n  requestAnimationFrame(frame);",
    "  updateHome();\n  drawPillWave(dt);\n  requestAnimationFrame(frame);",
)
rep("initPlanet();\n", "")
rep(
    "const startView = VIEW_OF(Q.get('view')) ? Q.get('view') : 'financial';",
    "const startView = VIEW_OF(Q.get('view')) ? Q.get('view') : 'home';",
)

# ---------------------------------------------------------------- Home, the readout, Today, fixed
# parts (new code)
HOMECODE = """
// ---------------------------------------------------------------- Home (SPEC C15 to C18)
// Map: the two neighborhoods that are really in the Parkway shot are marked where they are and \
follow the footage; the other
// six are listed under "Beyond the picture". Postcards: one small card per neighborhood with its \
own footage.
const HOME_MARKS = [{ v: 'financial', pt: 'portfolio-status', where: 'The Center City towers' }, \
{ v: 'claude', pt: '@bridge', where: 'The Ben Franklin Bridge, on the horizon' }];
const homeStore = { get() { try { return localStorage.getItem('cityHomeStyle'); } catch (e) { \
return null; } }, set(v) { try { localStorage.setItem('cityHomeStyle', v); } catch (e) { } } };
let homeStyle = /^(map|cards)$/.test(Q.get('home') || '') ? Q.get('home') : (homeStore.get() === \
'cards' ? 'cards' : 'map');
function setHomeStyle(v) {
  homeStyle = v === 'cards' ? 'cards' : 'map'; homeStore.set(homeStyle);
  document.body.classList.toggle('style-map', homeStyle === 'map'); document.body.classList.toggle\
('style-cards', homeStyle === 'cards');
  $('hsw').querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.style === \
homeStyle));
  hidePeek();
}
$('hsw').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { \
lastActive = performance.now(); setHomeStyle(b.dataset.style); } });
const clipFile = view => TRACKS[clipFor(view, grade.u).clip].file;
function buildHome() {
  const placeOf = v => clipFor(v, grade.u).place;
  // the marks
  const hm = $('hmarks');
  if (!hm.children.length) HOME_MARKS.forEach(m => {
    const v = VIEW_OF(m.v), c = TONE[v.group];
    const e = document.createElement('div'); e.className = 'pin hmk'; e.style.setProperty('--c', \
c); e.dataset.home = m.v;
    e.innerHTML = `<i class="hit" data-home="${m.v}" title="${v.group}"></i><i \
class="ring"></i><i class="dot"></i><i class="stem"></i><div class="tag" data-home="${m.v}\
"><b>${v.group}</b><span><i></i>${m.where}</span></div>`;
    e.querySelectorAll('.tag,.hit').forEach(x => { x.addEventListener('click', ev => { \
ev.stopPropagation(); homeOpen(m.v, e); }); x.addEventListener('pointerenter', () => showPeek(m.v,\
 x)); x.addEventListener('pointerleave', hidePeek); });
    hm.appendChild(e); m.el = e;
  });
  // the list beyond the picture
  const on = HOME_MARKS.map(m => m.v);
  $('beyond').innerHTML = '<div class="h">Beyond the picture</div>' + VIEWS.filter(v => \
!on.includes(v.id)).map(v =>
    `<button type="button" class="glass" data-home="${v.id}" style="--c:${TONE[v.group]}\
">${v.group}<small>${placeOf(v)}</small></button>`).join('');
  // the postcards
  $('cards').innerHTML = VIEWS.map(v => { const f = clipFile(v);
    return `<button type="button" class="hc glass" data-home="${v.id}" style="--c:${TONE[v.group]}\
"><video muted loop playsinline preload="none" poster="../assets/${f.replace('.mp4', '.jpg')}" \
data-src="../assets/${f}"></video><p>${v.group}<small>${placeOf(v)}</small></p></button>`; }\
).join('');
  $('beyond').querySelectorAll('button').forEach(b => { b.addEventListener('click', () => \
homeOpen(b.dataset.home, b)); b.addEventListener('pointerenter', () => showPeek(b.dataset.home, \
b)); b.addEventListener('pointerleave', hidePeek); });
  $('cards').querySelectorAll('.hc').forEach(b => {
    const vd = b.querySelector('video');
    b.addEventListener('click', () => homeOpen(b.dataset.home, b));
    b.addEventListener('pointerenter', () => { if (!vd.src) vd.src = vd.dataset.src; \
vd.playbackRate = RATE; const p = vd.play(); if (p) p.catch(() => { }); });
    b.addEventListener('pointerleave', () => vd.pause());
  });
  buildToday();
}
function showPeek(id, anchor) {
  const v = VIEW_OF(id); if (!v) return; const pk = $('peek'), vd = pk.querySelector('video'), r \
= anchor.getBoundingClientRect();
  const f = '../assets/' + clipFile(v);
  if (vd.getAttribute('src') !== f) { vd.src = f; vd.poster = f.replace('.mp4', '.jpg'); }
  vd.playbackRate = RATE; const p = vd.play(); if (p) p.catch(() => { });
  pk.querySelector('p').innerHTML = `<b>${v.group}</b>${clipFor(v, grade.u).place}. Click to go \
in.`;
  let x = r.right + 14, y = r.top - 10;
  if (x + 250 > W - 16) x = r.left - 262;
  y = clamp(y, 120, H - 240);
  pk.style.transform = `translate3d(${x}px,${y}px,0)`; pk.classList.add('on'); pk.dataset.view = \
id;
}
function hidePeek() { const pk = $('peek'); pk.classList.remove('on'); \
pk.querySelector('video').pause(); }
// A pick from Home: the picture pushes in toward it while the neighborhood dissolves in and \
takes over the screen.
function homeOpen(id, anchor) {
  hidePeek(); lastActive = performance.now();
  const L = cur, r = anchor && anchor.getBoundingClientRect();
  if (L && L.view.home && r) { L.el.style.transition = 'transform 2.2s cubic-bezier(.3,.6,.2,1)'; \
L.el.style.transformOrigin = `${r.left + r.width / 2}px ${r.top + r.height / 2}px`; \
L.el.style.transform = 'scale(1.3)'; }
  openSection(id);
}
function goHome() { closePanel(); hidePeek(); goView('home'); }
function updateHome() {
  if (!cur || !cur.view.home || !cur.M || homeStyle !== 'map') { HOME_MARKS.forEach(m => { if \
(m.el) { m.el.style.opacity = 0; m.el.querySelectorAll('.tag,.hit').forEach(x => \
x.style.pointerEvents = 'none'); } }); return; }
  const L = cur, M = L.M, la = clamp((L.op - .5) * 2, 0, 1) * (document.body.classList.contains('i\
ntro') ? 0 : 1);
  for (const m of HOME_MARKS) {
    if (!m.el) continue;
    const p = trackAt(L, m.pt, L.f);
    if (!p) { m.el.style.opacity = 0; continue; }
    const x = M.tx + p.x * M.s, y = M.ty + p.y * M.s; m.x = x; m.y = y;
    const edge = clamp((Math.min(x, W - x, y, H - y) - 20) / 60, 0, 1);
    if (!m.w) { const t = m.el.querySelector('.tag'); m.w = t.offsetWidth; m.h = t.offsetHeight; }
    const stem = 46, shift = x + m.w - 14 > W - 16 ? -(m.w - 14) : -14;
    const up = y - stem - m.h - 6 > 140;
    const tx = x + shift, ty = up ? y - stem - 4 - m.h : y + stem + 4;
    const hit = hitsFixed(tx, ty, m.w, m.h, ['#hmarks']);
    m.fz = lerp(m.fz == null ? (hit ? 0 : 1) : m.fz, hit ? 0 : 1, .4); if (m.fz < .02) m.fz = 0;
    const a = la * p.life * edge * m.fz;
    const key = up + ':' + shift;
    if (m.key !== key) { m.key = key; const st = m.el.querySelector('.stem').style, tg = \
m.el.querySelector('.tag').style; tg.left = shift + 'px'; st.height = stem + 'px';
      if (up) { st.top = 'auto'; st.bottom = '6px'; st.background = ''; tg.top = 'auto'; \
tg.bottom = (stem + 4) + 'px'; }
      else { st.bottom = 'auto'; st.top = '6px'; st.background = 'linear-gradient(to bottom,\
rgba(255,255,255,.75),rgba(255,255,255,.08))'; tg.bottom = 'auto'; tg.top = (stem + 4) + 'px'; } }
    m.el.style.transform = `translate3d(${x}px,${y}px,0)`; m.el.style.opacity = a;
    const live = a > .3 && !document.body.classList.contains('panelOpen');
    m.el.querySelectorAll('.tag,.hit').forEach(q => q.style.pointerEvents = live ? 'auto' : \
'none');
  }
}

// ---------------------------------------------------------------- Today (SPEC C21): the next \
calendar item, open tasks, new WhatsApp
function buildToday() {
  const d = new Date(), now = d.getHours() * 60 + d.getMinutes();
  const next = CAL.find(([a]) => { const [h, m] = a.split(':').map(Number); return h * 60 + m > \
now; });
  const open = TASKS.filter(t => !t[1]).length;
  const msgs = CHATS.Sam || []; let fresh = 0; for (let i = msgs.length - 1; i >= 0 && msgs[i][0] \
=== 'them'; i--) fresh++;
  $('today').innerHTML = `<div class="h">Today<span class="sample">Sample</span></div>
    <button type="button" data-tool="calendar"><b>${next ? 'Next: ' + next[0].replace(':', '') + \
' ' + next[2] : 'Nothing more today'}</b><span>Calendar</span></button>
    <button type="button" data-tool="tasks"><b>${open} ${open === 1 ? 'task' : 'tasks'} \
open</b><span>Tasks</span></button>
    <button type="button" data-tool="whatsapp"><b>${fresh ? fresh + ' new from Sam' : 'No new \
messages'}</b><span>WhatsApp</span></button>`;
  $('today').querySelectorAll('button').forEach(b => b.addEventListener('click', () => { \
lastActive = performance.now(); TOOLS[b.dataset.tool](); }));
}
setInterval(() => { if (cur && cur.view.home) buildToday(); }, 30000);

// ---------------------------------------------------------------- the System readout (SPEC C20),\
 copied from her MACHINE readout
// Inside her app these come from /api/hud/machine every 5 s (hud-telemetry.js). Here they are \
sample numbers, marked so.
const SYS = { cpu: 18, ram: 54, gpu: 12, vram: 3.1, temp: 142, disk: 412 };
function drawSys() {
  const j = (v, a, lo, hi) => clamp(v + (Math.random() - .5) * a, lo, hi);
  SYS.cpu = Math.round(j(SYS.cpu, 8, 6, 34)); SYS.ram = Math.round(j(SYS.ram, 2, 50, 58)); \
SYS.gpu = Math.round(j(SYS.gpu, 6, 4, 26)); SYS.temp = Math.round(j(SYS.temp, 3, 134, 150));
  $('sys').innerHTML = `<span>CPU<b>${SYS.cpu}%</b></span><span>RAM<b>${SYS.ram}\
%</b></span><span>GPU<b>${SYS.gpu}%</b></span><span>VIDEO MEM<b>${SYS.vram.toFixed(1)} \
GB</b></span><span>TEMP<b>${SYS.temp}°F</b></span><span>C: FREE<b>${SYS.disk} GB</b></span><i \
class="sample">Sample</i>`;
}
drawSys(); setInterval(drawSys, 5000);

// ---------------------------------------------------------------- nothing touches (SPEC C22): \
the fixed parts and their boxes
const FIXED = ['#clock', '#menu', '#sys', '#pill', '#place', '#homeHead', '#today', '#beyond', \
'#cards', '#bar', '#tod', '#panel', '#title'];
let fixedCache = { t: -1e9, list: [] };
function fixedBoxes() {
  const now = performance.now(); if (now - fixedCache.t < 250) return fixedCache.list;
  const list = [];
  for (const sel of FIXED) {
    const e = document.querySelector(sel); if (!e) continue;
    if (sel === '#panel' && !e.classList.contains('open')) continue;
    if (sel === '#title' && !document.body.classList.contains('intro')) continue;
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') \
continue;
    let op = 1; for (let q = e; q && q !== document.body; q = q.parentElement) op *= \
+getComputedStyle(q).opacity;
    if (op < .05 && sel !== '#panel') continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    list.push({ sel, r });
  }
  return (fixedCache = { t: now, list }).list;
}
function hitsFixed(x, y, w, h, skip) {
  const g = 6;
  for (const b of fixedBoxes()) { if (skip && skip.includes(b.sel)) continue; const r = b.r;
    if (x < r.right + g && x + w > r.left - g && y < r.bottom + g && y + h > r.top - g) return \
b.sel; }
  return null;
}
setHomeStyle(homeStyle);
"""
rep(
    "// ---------------------------------------------------------------- main loop",
    HOMECODE.strip()
    + "\n\n// ---------------------------------------------------------------- main loop",
)

# ---------------------------------------------------------------- tests: T13 rewritten, T14 to T21
# added
rep(
    """  // T13 Khadijah at the side, title low, suggestions hidden until the bar is used
  closePanel(); document.activeElement && document.activeElement.blur();
  await wait(1800); // let her glide back from beside a card that just closed
  const xs = []; for (const v of VIEWS) { await show(v.id); xs.push(planet.x); }
  ok('T13 Khadijah stays at the side, in one place', xs.every(x => (x < .15 * W || x > .85 * W) \
&& Math.abs(x - xs[0]) < 2), xs.map(x => Math.round(x)).join(','));""",
    """  // T13 Khadijah's pill in the top right corner, in one place; no globe; title low; \
suggestions hidden until the bar is used
  closePanel(); document.activeElement && document.activeElement.blur(); await wait(800);
  const pr = []; for (const v of VIEWS) { await show(v.id); pr.push($('pill').getBoundingClientRec\
t()); }
  openNode('cartagena-digest'); await until(() => panel.classList.contains('open'), 3000); await \
wait(900); pr.push($('pill').getBoundingClientRect()); closePanel();
  ok('T13 Khadijah\\'s pill stays in the top right corner, in one place', pr.every(r => W - \
r.right <= 60 && r.top <= 60 && Math.abs(r.left - pr[0].left) < 1 && Math.abs(r.top - pr[0].top) \
< 1), pr.map(r => Math.round(r.left) + ',' + Math.round(r.top)).join(' '));
  ok('T13 no globe is shown', getComputedStyle($('planet')).display === 'none', \
getComputedStyle($('planet')).display);""",
)

TESTS = """
  // ---------------------------------------------------------------- T14 to T21 (this copy)
  const homeShown = () => until(() => cur && cur.view.home && cur.video.readyState >= 2 && cur.op \
> .6, 8000);
  const visible = e => { if (!e) return false; const cs = getComputedStyle(e); if (cs.display === \
'none') return false; let op = 1; for (let q = e; q && q !== document.body; q = q.parentElement) \
op *= +getComputedStyle(q).opacity; return op > .3; };
  // T14 Home
  ok('T14 it opened on Home', T14_START === 'home', T14_START);
  ok('T14 Home is first in the menu', $('menu').querySelector('button').dataset.v === 'home', \
$('menu').querySelector('button').textContent);
  closePanel(); setHomeStyle('map'); goHome(); await homeShown(); await wait(1200);
  ok('T14 Home shows no building label', cur.labels.length === 0 && ![...document.querySelectorAll\
('#labels .pin,#labels .lot,#labels .ptr')].some(visible), cur.labels.length + ' labels');
  $('beyond').querySelector('button[data-home="google"]').click(); await until(() => cur.view.id \
=== 'google' && panel.dataset.section === 'google', 4000);
  ok('T14 a pick from Home takes over the screen with that neighborhood', cur.view.id === \
'google' && panel.classList.contains('open') && panel.dataset.section === 'google', cur.view.id);
  closePanel(); driftOn = true; IDLE_MS = 1500; lastActive = performance.now();
  await until(() => cur.view.home, 6000);
  ok('T14 left alone in a neighborhood, it goes back to Home', cur.view.home, cur.view.id);
  await wait(3000); ok('T14 on Home it stays', cur.view.home, cur.view.id);
  driftOn = DRIFT; IDLE_MS = 65000;
  // T15 the switch
  $('hsw').querySelector('[data-style="cards"]').click(); await wait(200);
  ok('T15 the switch turns Postcards on', document.body.classList.contains('style-cards') && \
visible($('cards')) && !visible($('beyond')), document.body.className);
  ok('T15 the choice is kept for next time', homeStore.get() === 'cards', homeStore.get());
  $('hsw').querySelector('[data-style="map"]').click(); await wait(200);
  ok('T15 the switch turns Map back on', document.body.classList.contains('style-map') && \
visible($('beyond')) && !visible($('cards')), document.body.className);
  ok('T15 Map is kept too', homeStore.get() === 'map', homeStore.get());
  // T16 Map
  for (const t of [3, 12, 22]) {
    cur.video.currentTime = t; await wait(900);
    const errs = HOME_MARKS.map(m => { const p = trackAt(cur, m.pt, cur.f); if (!p) return 'lost';\
 const x = cur.M.tx + p.x * cur.M.s, y = cur.M.ty + p.y * cur.M.s; const r = \
m.el.querySelector('.dot').getBoundingClientRect(); return Math.round(Math.hypot(r.left + r.width \
/ 2 - x, r.top + r.height / 2 - y)); });
    ok(`T16 the marks sit on their tracked points at ${t} s`, errs.every(e => e !== 'lost' && e \
<= 6), errs.join(', '));
  }
  const listIds = [...$('beyond').querySelectorAll('button')].map(b => b.dataset.home);
  ok('T16 the other six are listed Beyond the picture', listIds.length === 6 && VIEWS.every(v => \
listIds.includes(v.id) || HOME_MARKS.some(m => m.v === v.id)), listIds.join(','));
  const peekTargets = [...HOME_MARKS.map(m => [m.v, m.el.querySelector('.tag')]), \
...[...$('beyond').querySelectorAll('button')].map(b => [b.dataset.home, b])];
  for (const [id, el] of peekTargets) {
    goHome(); await homeShown(); await wait(600);
    el.dispatchEvent(new PointerEvent('pointerenter')); await wait(400);
    const src = $('peek').querySelector('video').getAttribute('src') || '';
    ok(`T16 pointing at ${id} shows its own footage`, $('peek').classList.contains('on') && \
src.endsWith(clipFile(VIEW_OF(id))), src.split('/').pop());
    el.dispatchEvent(new PointerEvent('pointerleave'));
    el.click(); await until(() => cur.view.id === id && panel.dataset.section === id, 4000);
    ok(`T16 a click on ${id} opens it`, cur.view.id === id && panel.dataset.section === id, \
cur.view.id);
  }
  // T17 Postcards
  closePanel(); setHomeStyle('cards'); goHome(); await homeShown(); await wait(800);
  const cards = [...$('cards').querySelectorAll('.hc')];
  ok('T17 eight postcards, one per neighborhood', cards.length === 8 && VIEWS.every(v => \
cards.some(c => c.dataset.home === v.id)), cards.length + '');
  for (const v of VIEWS) {
    goHome(); await homeShown(); await wait(500);
    const c = $('cards').querySelector(`.hc[data-home="${v.id}"]`), vd = c.querySelector('video');
    ok(`T17 ${v.id}'s card carries its own footage`, vd.dataset.src.endsWith(clipFile(v)), \
vd.dataset.src.split('/').pop());
    c.dispatchEvent(new PointerEvent('pointerenter')); await until(() => !vd.paused && \
vd.readyState >= 2, 4000);
    ok(`T17 pointing at ${v.id}'s card plays it`, !vd.paused && vd.readyState >= 2, 'paused=' + \
vd.paused + ' rs=' + vd.readyState);
    c.dispatchEvent(new PointerEvent('pointerleave'));
    c.click(); await until(() => cur.view.id === v.id && panel.dataset.section === v.id, 4000);
    ok(`T17 a click on ${v.id}'s card opens it`, cur.view.id === v.id && panel.dataset.section \
=== v.id, cur.view.id);
  }
  closePanel(); setHomeStyle('map');
  // T18 the pill
  const colOf = () => getComputedStyle($('pillState')).color;
  const wantCol = { LISTENING: 'rgb(139, 147, 255)', THINKING: 'rgb(232, 176, 90)', TALKING: (h \
=> `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3, 5), 16)}, ${parseInt(h.slice(5, 7), \
16)})`)(TONE.Cartagena), STANDBY: 'rgba(255, 255, 255, 0.45)' };
  for (const [st, w] of [['idle', 'LISTENING'], ['listening', 'LISTENING'], ['thinking', \
'THINKING'], ['speaking', 'TALKING'], ['mic-off', 'STANDBY']]) {
    setState(st); await wait(700);
    ok(`T18 ${st}: the pill says ${w} in its colour`, $('pillState').textContent === w && colOf() \
=== wantCol[w], $('pillState').textContent + ' ' + colOf());
  }
  setState('speaking'); await wait(300);
  const snap = () => $('pillWave').getContext('2d').getImageData(0, 0, 160, 40).data.join(',');
  const s1 = snap(); await wait(250); const s2 = snap();
  ok('T18 the voice line moves while she talks', s1 !== s2, '');
  setState('idle');
  ok('T18 the model line is there and marked sample', /Haiku/.test($('pill').querySelector('.pm').\
textContent) && !!$('pill').querySelector('.pm .sample'), $('pill').querySelector('.pm').textConte\
nt);
  const fv = $('pillFace'); await until(() => !fv.paused && fv.readyState >= 2, 4000);
  ok('T18 her face is playing in the pill', !fv.paused && fv.readyState >= 2, 'rs=' + \
fv.readyState);
  // T19 the readout
  const sv = [...$('sys').querySelectorAll('span')].map(e => e.textContent);
  ok('T19 the readout shows six named values', sv.length === 6 && ['CPU', 'RAM', 'GPU', 'VIDEO \
MEM', 'TEMP', 'C: FREE'].every((n, i) => sv[i].startsWith(n)), sv.join(' | '));
  ok('T19 the temperature is in Fahrenheit', sv[4] && sv[4].endsWith('°F'), sv[4]);
  ok('T19 the readout is marked sample', !!$('sys').querySelector('.sample'), '');
  // T20 Today
  goHome(); await homeShown();
  const tb = [...$('today').querySelectorAll('button')];
  ok('T20 Today shows three lines', tb.length === 3, tb.map(b => b.textContent).join(' | '));
  for (const [i, word] of [[0, 'Calendar'], [1, 'Tasks'], [2, 'WhatsApp']]) {
    closePanel(); await wait(200); $('today').querySelectorAll('button')[i].click(); await \
wait(500);
    ok(`T20 the ${word} line opens ${word}`, panel.classList.contains('open') && \
panel.querySelector('.grp').textContent.startsWith(word), panel.querySelector('.grp') && \
panel.querySelector('.grp').textContent);
  }
  closePanel();
  // T21 nothing touches
  const overlaps = () => { fixedCache.t = -1e9; const B = fixedBoxes(), bad = [];
    for (let i = 0; i < B.length; i++) for (let j = i + 1; j < B.length; j++) { const a = B[i].r, \
b = B[j].r;
      if (a.left < b.right + 6 && b.left < a.right + 6 && a.top < b.bottom + 6 && b.top < \
a.bottom + 6) bad.push(B[i].sel + '/' + B[j].sel); }
    const tags = [...document.querySelectorAll('#labels .pin .tag, #hmarks .pin .tag')].filter(t \
=> { let op = 1; for (let q = t; q && q !== document.body; q = q.parentElement) op *= \
+getComputedStyle(q).opacity; return op > .5 && getComputedStyle(t).display !== 'none' && \
!t.closest('.homeOnly:not(:is(body.home *))'); });
    for (const t of tags) { const r = t.getBoundingClientRect(); for (const b of B) { const q = \
b.r; if (r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom) \
bad.push('label ' + (t.dataset.node || t.dataset.home) + '/' + b.sel); } }
    return { bad, n: B.length }; };
  const states = [
    ['Home, Map', async () => { closePanel(); setHomeStyle('map'); goHome(); await homeShown(); \
await wait(1500); }],
    ['Home, Postcards', async () => { setHomeStyle('cards'); await wait(800); }],
    ['Home with a card open', async () => { TOOLS.calendar(); await wait(1300); }],
    ['Home, Map with a card open', async () => { setHomeStyle('map'); await wait(800); }],
    ['a neighborhood', async () => { closePanel(); await show('financial'); await wait(1800); }],
    ['a neighborhood with a card open', async () => { openNode('portfolio-status'); await \
until(() => panel.classList.contains('open'), 3000); await wait(1300); }],
    ['a section page', async () => { closePanel(); openSection('cartagena'); await wait(2500); }],
    ['the opening title', async () => { closePanel(); goHome(); await homeShown(); startIntro(); \
await wait(2600); }]
  ];
  for (const [name, go] of states) { await go(); const o = overlaps(); ok(`T21 nothing touches: \
${name} (${W}x${H})`, o.bad.length === 0, o.bad.join(', ') || o.n + ' parts'); }
  endIntro(); closePanel(); setHomeStyle('map'); goHome(); await homeShown();
"""
rep(
    "  closePanel(); setHour(new Date().getHours() + new Date().getMinutes() / 60); "
    "grade.live = true; $('live').classList.add('on');\n  window.__test.done = true;",
    TESTS.rstrip()
    + "\n  closePanel(); setHour(new Date().getHours() + new Date().getMinutes() / 60); "
    "grade.live = true; $('live').classList.add('on');\n  window.__test.done = true;",
)
rep(
    "async function runTests() {",
    "const T14_START = startView; // what it opened on, for T14\nasync function runTests() {",
)
rep(
    "// ---------------------------------------------------------------- the tests "
    "(SPEC.md T1-T10, T13), run with ?test=1",
    "// ---------------------------------------------------------------- the tests "
    "(SPEC.md T1-T10, T13-T21), run with ?test=1",
)
open(P, "w", encoding="utf-8").write(s)
print("patched", len(s))
