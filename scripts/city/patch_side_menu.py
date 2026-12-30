# One side menu for The City (SPEC 1.5.0, C24 to C30): the top menu goes, the side list becomes the
# one menu, the System readout moves to the top center with the date and clock at its right end,
# the Light box goes, and every time is four digits with no colon. Run once on index.html: python
# -I patch_side_menu.py <index.html>
"""Patch one side menu into The City's page. Run once."""

import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()


def rep(a, b, count=1):
    """Replace a with b, stopping if it is missing."""
    global s
    if a not in s:
        raise SystemExit("not found: " + a[:90])
    s = s.replace(a, b, count)


# ---------------------------------------------------------------- CSS
rep(
    """#clock{position:fixed;left:44px;top:34px;pointer-events:none;text-shadow:0 2px 24px rgba(0,\
0,0,.35)}
#clock .t{font-size:76px;font-weight:200;letter-spacing:-.02em;line-height:1}
#clock .d{font-size:15px;font-weight:400;color:var(--ink2);margin-top:8px;letter-spacing:.02em}
#clock .p{display:flex;align-items:center;gap:8px;font-size:11px;letter-spacing:.18em;\
text-transform:uppercase;color:var(--ink3);margin-top:10px}
#clock .p i{width:6px;height:6px;border-radius:50%;background:#ffcf8a;box-shadow:0 0 8px #ffb060}
""",
    "",
)
rep(
    """#menu{position:fixed;left:50%;top:30px;transform:translateX(-50%);display:flex;\
align-items:center;gap:2px;padding:5px;border-radius:999px;max-width:calc(100vw - 720px);\
overflow-x:auto;scrollbar-width:none}
#menu::-webkit-scrollbar{display:none}
#menu button{position:relative;white-space:nowrap;padding:9px 14px;border-radius:999px;\
font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2);transition:color \
.3s, background .3s}
#menu button:hover{color:var(--ink)}
#menu button.on{color:var(--ink);background:rgba(255,255,255,.10)}
#menu button.on::after{content:"";position:absolute;left:30%;right:30%;bottom:3px;height:1px;\
background:var(--c,#fff);box-shadow:0 0 8px var(--c,#fff)}
#menu .sep{width:1px;height:18px;background:var(--edge);margin:0 6px;flex:none}
""",
    """/* the one menu, on the left, in her real order (SPEC C24): Home, the eight sections, a \
line, Calendar, Tasks, WhatsApp */
#menu{position:fixed;left:24px;top:22px;width:212px;display:flex;flex-direction:column;gap:1px;\
padding:12px 8px 10px;border-radius:18px}
#menu .mh{font-size:10px;letter-spacing:.3em;text-transform:uppercase;color:var(--ink3);padding:0 \
12px 8px}
#menu button{position:relative;display:flex;align-items:center;gap:11px;width:100%;\
text-align:left;white-space:nowrap;padding:7px 12px;border-radius:10px;font-size:13.5px;\
color:var(--ink2);transition:color .3s,background .3s;outline:0}
#menu button:hover,#menu button.hl{color:var(--ink);background:rgba(255,255,255,.07)}
#menu button:focus-visible{box-shadow:inset 0 0 0 1px rgba(255,255,255,.4)}
#menu button.on{color:var(--ink);background:rgba(255,255,255,.12)}
#menu button.on::before{content:"";position:absolute;left:0;top:7px;bottom:7px;width:2px;\
border-radius:2px;background:var(--c,#fff);box-shadow:0 0 8px var(--c,#fff)}
#menu button .d{width:7px;height:7px;border-radius:50%;background:var(--c);box-shadow:0 0 8px \
var(--c);flex:none;margin:0 3px}
#menu button svg{flex:none;opacity:.85}
#menu button .n{margin-left:auto;min-width:18px;height:18px;padding:0 5px;border-radius:9px;\
background:#3ccf6e;color:#06140b;font-size:11px;font-weight:600;display:grid;place-items:center}
#menu button.blink{animation:mblink 2.2s ease-in-out infinite}
@keyframes mblink{0%,100%{color:var(--ink2)}50%{color:var(--ink);background:rgba(255,255,255,.14)}}
#menu .sep{height:1px;background:var(--edge);margin:7px 10px;flex:none}
""",
)
rep(
    """#tod{position:fixed;right:40px;bottom:40px;width:230px;padding:14px 16px;border-radius:16px}
#tod .h{display:flex;justify-content:space-between;align-items:baseline;font-size:10.5px;\
letter-spacing:.18em;text-transform:uppercase;color:var(--ink3)}
#tod .v{font-size:15px;font-weight:400;color:var(--ink);letter-spacing:.02em;margin:6px 0 10px;\
display:flex;justify-content:space-between}
#tod .v em{font-style:normal;color:var(--ink2);font-size:12px;letter-spacing:.12em;\
text-transform:uppercase;align-self:center}
#tod input{width:100%;-webkit-appearance:none;appearance:none;height:3px;border-radius:3px;\
background:linear-gradient(90deg,#0d1630,#2a3f78 22%,#ffb070 30%,#dfe9f5 45%,#dfe9f5 62%,#ffb070 \
70%,#5a4a8a 76%,#0d1630);outline:0}
#tod input::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;\
background:#fff;box-shadow:0 0 0 4px rgba(255,255,255,.15),0 2px 8px rgba(0,0,0,.4);\
cursor:pointer}
#live{font-size:10.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--ink2);\
padding:3px 8px;border-radius:999px;border:1px solid var(--edge2)}
#live.on{color:#071014;background:#ffd59a;border-color:transparent}
""",
    "",
)
rep(
    "@media (max-width:1700px){#menu{max-width:calc(100vw - 690px)}#menu "
    "button{padding:8px 7px;font-size:10px;letter-spacing:.05em}#clock "
    ".t{font-size:62px}#place,#title{bottom:150px}#tod{width:200px}}",
    "@media (max-width:1700px){#place,#title{bottom:150px}}",
)
rep(
    "#topmid{position:fixed;left:270px;right:344px;top:30px;",
    "#topmid{position:fixed;left:260px;right:344px;top:30px;",
)
rep("#topmid #menu{position:static;transform:none;max-width:100%}\n", "")
rep(
    "#sys .sample{margin-left:0}",
    """#sys .sample{margin-left:0}
#sysV{display:flex;align-items:center;gap:inherit}
/* the date and clock at the readout's right end, as on her real screen (SPEC C29) */
#sys .clk{display:flex;align-items:baseline;gap:10px;padding-left:15px;border-left:1px solid \
var(--edge)}
#sys .clk small{font-size:10.5px;letter-spacing:.14em;color:var(--ink2)}
#sys .clk b{font-size:15px;font-weight:500;color:var(--ink);letter-spacing:.06em;\
font-variant-numeric:tabular-nums}""",
)
rep(
    "#homeHead{position:fixed;left:44px;top:184px;",
    "#homeHead{position:fixed;left:44px;bottom:212px;",
)
rep(
    """#beyond{position:fixed;left:44px;top:340px;width:276px;display:flex;flex-direction:column;\
gap:7px}
#beyond .h{font-size:10px;letter-spacing:.3em;text-transform:uppercase;color:var(--ink2);\
padding-left:4px;margin-bottom:2px;text-shadow:0 1px 10px rgba(0,0,0,.6)}
#beyond button{display:flex;align-items:baseline;gap:10px;padding:9px 14px;border-radius:12px;\
text-align:left;border-left:3px solid var(--c);font-size:13.5px;font-weight:500;\
transition:transform .25s,background .25s}
#beyond button small{font-weight:400;font-size:11.5px;color:var(--ink2);white-space:nowrap;\
overflow:hidden;text-overflow:ellipsis}
#beyond button:hover{transform:translateX(4px);background:linear-gradient(180deg,rgba(255,255,255,\
.16),rgba(255,255,255,.05)),var(--glass2)}
""",
    "",
)
rep(
    "#cards{position:fixed;left:50%;transform:translateX(-50%);bottom:206px;"
    "display:flex;gap:12px}",
    "#cards{position:fixed;left:430px;right:28px;bottom:206px;display:flex;"
    "justify-content:center;gap:12px;pointer-events:none}\n#cards "
    ".hc{pointer-events:auto}\nbody.intro #cards .hc{pointer-events:none !important}",
)
rep(
    "body.style-cards #beyond,body.style-cards #hmarks{display:none}",
    "body.style-cards #hmarks{display:none}",
)
rep(
    "@media (max-width:1700px){#cards{bottom:200px}.hc{width:140px}#beyond{top:322px}"
    "#homeHead{top:168px}#sys{gap:12px;padding:6px 14px}}",
    "@media (max-width:1700px){#cards{bottom:200px;gap:10px}.hc{width:132px}"
    "#sys{gap:12px;padding:6px 14px}}",
)
rep(
    "@media (max-width:2000px){#menu button{padding:8px 7px;font-size:10px;"
    "letter-spacing:.05em}} /* his laptop is 1707 wide at 150%: the full menu must fit "
    "beside her pill */\n",
    "",
)
rep(
    "@media (min-width:1800px){.hc{width:170px}.hc video{height:96px}#beyond{top:356px}}",
    "@media (min-width:1800px){.hc{width:170px}.hc video{height:96px}}",
)
rep(
    "@media (max-width:1100px){#menu{max-width:calc(100vw - 32px);top:auto;bottom:auto;"
    "top:150px}#tod{display:none}#panel{",
    "@media (max-width:1100px){#panel{",
)
rep(
    "@media (max-width:700px){#clock{left:16px;top:16px}#clock .t{font-size:52px}"
    "#brand{display:none}#place{left:16px;bottom:210px}#menu{top:120px}}",
    "@media (max-width:700px){#brand{display:none}#place{left:16px;bottom:210px}}",
)
# a short window (under 940 high): the menu rows a little tighter, so it never reaches the place
# name
rep(
    "@media (max-width:1700px){#place,#title{bottom:150px}}",
    "@media (max-width:1700px){#place,#title{bottom:150px}}\n@media "
    "(max-height:940px){#menu button{padding:5px 12px}#menu{top:18px;padding-top:10px}}",
)

# ---------------------------------------------------------------- HTML
rep(
    """<div id="clock" class="chrome"><div class="t" id="clkT">--:--</div><div class="d" \
id="clkD"></div><div class="p"><i></i><span id="clkP"></span></div></div>
""",
    "",
)
rep(
    """<div id="topmid"><nav id="menu" class="glass chrome" aria-label="Neighborhoods """
    """and tools"></nav><div id="sys" class="glass chrome" aria-label="Machine """
    """readout"></div></div>""",
    """<nav id="menu" class="glass chrome" aria-label="Sections"></nav>
<div id="topmid"><div id="sys" class="glass chrome" aria-label="Machine readout"><div \
id="sysV"></div><div class="clk"><small id="clkD"></small><b id="clkT">----</b></div></div></d\
iv>""",
)
rep(
    """<div id="beyond" class="homeOnly chrome"></div>
""",
    "",
)
rep(
    """<div id="tod" class="glass chrome">
  <div class="h"><span>Light</span><button id="live" class="on" type="button">Live</button></div>
  <div class="v"><span id="todT">--:--</span><em id="todP"></em></div>
  <input id="todR" type="range" min="0" max="24" step="0.05" aria-label="Preview the time of day">
</div>
""",
    "",
)

# ---------------------------------------------------------------- JS: the light follows the real
# time only (C30)
rep(
    """  // readouts
  const hh = String(Math.floor(h)).padStart(2, '0'), mm = String(Math.floor((h % 1) * 60 + \
1e-6)).padStart(2, '0');
  const morning = h < 12;
  $('todT').textContent = hh + ':' + mm; $('todP').textContent = phaseName(grade.u, morning);
  $('clkP').textContent = phaseName(grade.u, morning) + (grade.live ? '' : ' · preview');
  if (grade.live) $('todR').value = h;
}
$('todR').addEventListener('input', e => { grade.live = false; grade.hour = +e.target.value; \
$('live').classList.remove('on'); lastActive = performance.now(); });
setInterval(checkClipForHour, 900);
$('live').addEventListener('click', () => { grade.live = true; $('live').classList.add('on'); });
""",
    """}
setInterval(checkClipForHour, 900);
""",
)
rep(
    "if (Q.get('hour')) { grade.live = false; grade.hour = +Q.get('hour'); "
    "$('live').classList.remove('on'); }",
    "if (Q.get('hour')) { grade.live = false; grade.hour = +Q.get('hour'); } // hidden "
    "test setting only; nothing on screen changes the hour",
)

# ---------------------------------------------------------------- JS: times with no colon (C28)
rep(
    "const CHATS = { Sam:",
    "const hhmm = s => String(s).replace(':', ''); // her rule: four digits, no colon "
    "(1830)\nconst CHATS = { Sam:",
)
rep(
    '`<div class="row"><div class="tm">${a}<small>${b}</small></div>',
    '`<div class="row"><div class="tm">${hhmm(a)}<small>${hhmm(b)}</small></div>',
)
rep(
    "${t}<small>${tm}</small></div>`).join('');",
    "${t}<small>${hhmm(tm)}</small></div>`).join('');",
)

# ---------------------------------------------------------------- JS: which menu row is lit (C26)
rep(
    "function closePanel() { panel.classList.remove('open'); selected = null; "
    "document.body.classList.remove('panelOpen'); }",
    "function closePanel() { panel.classList.remove('open'); selected = null; "
    "document.body.classList.remove('panelOpen'); panel.dataset.tool = ''; menuLit(); }",
)
rep(
    "function openPanel(html, tone) { panel.style.setProperty('--c', tone || '#fff');",
    "function openPanel(html, tone, tool) { panel.dataset.tool = tool || ''; "
    "panel.style.setProperty('--c', tone || '#fff');",
)
rep(
    "panel.classList.add('open'); document.body.classList.add('panelOpen'); }",
    "panel.classList.add('open'); document.body.classList.add('panelOpen'); if (tool) "
    "menuSeen(tool); menuLit(); }",
)
rep(
    '<div class="note">Sample data. Not your real calendar; nothing here is '
    "saved.</div></div>`, '#9fd0ff');",
    '<div class="note">Sample data. Not your real calendar; nothing here is '
    "saved.</div></div>`, '#9fd0ff', 'calendar');",
)
rep(
    '<div class="note">Sample list. Changes live only on this screen and are not '
    "saved.</div></div>`, '#9ff0d8');",
    '<div class="note">Sample list. Changes live only on this screen and are not '
    "saved.</div></div>`, '#9ff0d8', 'tasks');",
)
rep(
    '<div class="note">Sample messages. The prototype never sends '
    "anything.</div></div>`, '#8ee6a8');",
    '<div class="note">Sample messages. The prototype never sends '
    "anything.</div></div>`, '#8ee6a8', 'whatsapp');",
)
rep(
    "  document.querySelectorAll('#menu button[data-v]').forEach(b => "
    "b.classList.toggle('on', b.dataset.v === id));\n",
    "",
)
rep(
    "  $('menu').querySelectorAll('button').forEach(b => b.style.setProperty('--c', "
    "TONE[(VIEW_OF(b.dataset.v) || {}).group] || '#fff'));\n",
    "  menuLit(id);\n",
)
# a task added by voice while Tasks is not on screen makes Tasks blink, as hers does
rep(
    "if (x) { TASKS.unshift([x[0].toUpperCase() + x.slice(1), false]); return act(",
    "if (x) { addTask(x[0].toUpperCase() + x.slice(1)); return act(",
)

# ---------------------------------------------------------------- JS: the menu itself
rep(
    """(function () {
  const m = $('menu');
  m.innerHTML = '<button data-v="home">Home</button>' + VIEWS.map(v => `<button data-v="${v.id}" \
style="--c:${TONE[v.group]}">${v.group}</button>`).join('') + '<i class="sep"></i>' +
    ['Calendar', 'Tasks', 'WhatsApp'].map(t => `<button data-tool="${t.toLowerCase()}">${t}\
</button>`).join('');
  m.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.v === 'home') goHome(); else if (b.dataset.v) openSection(b.dataset.v);
    if (b.dataset.tool) TOOLS[b.dataset.tool]();
  });
})();""",
    """// Her real menu (user guide "What you see"; her requirements for the menu): headed \
Sections; Home with a house mark, the eight
// sections each with its coloured dot, a thin line, then Calendar, Tasks and WhatsApp each with \
a small mark. The part you are in is
// lit; Tasks and Calendar blink when their list changes while you are elsewhere; WhatsApp shows \
its unread count; Up and Down move.
const ICON = {
  home: '<path d="M4 11l8-7 8 7M6 10v9h12v-9"/>',
  calendar: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  tasks: '<path d="M10 7h10M10 12h10M10 17h10M4 7l1.5 1.5L8 6M4 12l1.5 1.5L8 11M4 17l1.5 1.5L8 \
16"/>',
  whatsapp: '<path d="M5 19l1.2-3.6A7.5 7.5 0 1 1 9 18.4L5 19z"/>'
};
const ico = k => `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" \
stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}\
</svg>`;
let waUnread = (() => { const msgs = CHATS.Sam || []; let n = 0; for (let i = msgs.length - 1; i \
>= 0 && msgs[i][0] === 'them'; i--) n++; return n; })();
function menuLit(viewId) {
  const key = panel.classList.contains('open') && panel.dataset.tool ? panel.dataset.tool : \
(viewId || (cur && cur.view.id) || 'home');
  $('menu').querySelectorAll('button').forEach(b => b.classList.toggle('on', (b.dataset.v || \
b.dataset.tool) === key));
  const lit = $('menu').querySelector('button.on'); if (lit) lit.setAttribute('aria-current', \
'page');
  $('menu').querySelectorAll('button:not(.on)').forEach(b => b.removeAttribute('aria-current'));
}
// something changed for a tool while it is not on screen: its row blinks until it is opened
function menuChanged(tool) { if (!(panel.classList.contains('open') && panel.dataset.tool === \
tool)) { const b = $('menu').querySelector(`[data-tool="${tool}"]`); b && \
b.classList.add('blink'); } }
function menuSeen(tool) {
  const b = $('menu').querySelector(`[data-tool="${tool}"]`); b && b.classList.remove('blink');
  if (tool === 'whatsapp' && waUnread) { waUnread = 0; menuCount(); if (cur && cur.view.home) \
buildToday(); }
}
function menuCount() { const b = $('menu').querySelector('[data-tool="whatsapp"]'); let n = \
b.querySelector('.n'); if (!waUnread) { n && n.remove(); return; } if (!n) { n = \
document.createElement('span'); n.className = 'n'; b.appendChild(n); } n.textContent = waUnread; }
function addTask(text) { TASKS.unshift([text, false]); menuChanged('tasks'); if (cur && \
cur.view.home) buildToday(); }
(function () {
  const m = $('menu');
  m.innerHTML = '<div class="mh">Sections</div><button type="button" data-v="home">' + \
ico('home') + 'Home</button>' +
    VIEWS.map(v => `<button type="button" data-v="${v.id}" style="--c:${TONE[v.group]}"><i \
class="d"></i>${v.group}</button>`).join('') + '<i class="sep"></i>' +
    [['calendar', 'Calendar'], ['tasks', 'Tasks'], ['whatsapp', 'WhatsApp']].map(([k, t]) => \
`<button type="button" data-tool="${k}">${ico(k)}${t}</button>`).join('');
  m.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    lastActive = performance.now();
    if (b.dataset.v === 'home') goHome();
    else if (b.dataset.v) { if (cur && cur.view.home && homeStyle === 'map') homeOpen(b.dataset.v,\
 b); else { hidePeek(); openSection(b.dataset.v); } }
    if (b.dataset.tool) TOOLS[b.dataset.tool]();
  });
  // Home, Map style: pointing at a neighborhood shows its footage; Financial Engines and Claude \
light their mark too (C27)
  m.querySelectorAll('button[data-v]').forEach(b => {
    if (b.dataset.v === 'home') return;
    b.addEventListener('pointerenter', () => { if (cur && cur.view.home && homeStyle === 'map' && \
!document.body.classList.contains('panelOpen')) { showPeek(b.dataset.v, b); markLight(b.dataset.v,\
 true); } });
    b.addEventListener('pointerleave', () => { hidePeek(); markLight(b.dataset.v, false); });
  });
  menuCount(); menuLit('home');
})();
function markLight(id, on) { const mk = HOME_MARKS.find(x => x.v === id); if (mk && mk.el) \
mk.el.classList.toggle('sel', on); }
function rowLight(id, on) { const b = $('menu').querySelector(`button[data-v="${id}"]`); b && \
b.classList.toggle('hl', on); }
// Up and Down move through the menu, from the lit row; Enter opens (it is a button)
addEventListener('keydown', e => {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  if (/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  const bs = [...$('menu').querySelectorAll('button')]; let i = bs.indexOf(document.activeElement);
  if (i < 0) i = bs.findIndex(b => b.classList.contains('on'));
  i = clamp(i + (e.key === 'ArrowDown' ? 1 : -1), 0, bs.length - 1);
  e.preventDefault(); bs[i].focus();
});""",
)

# ---------------------------------------------------------------- JS: the clock in the readout
# (C29), four digits (C28)
rep(
    """  $('clkT').textContent = String(d.getHours()).padStart(2, '0') + ':' + \
String(d.getMinutes()).padStart(2, '0');
  $('clkD').textContent = d.toLocaleDateString('en-US', { weekday: 'long', day: 'numeric', month: \
'long', year: 'numeric' });""",
    """  $('clkT').textContent = String(d.getHours()).padStart(2, '0') + \
String(d.getMinutes()).padStart(2, '0');
  $('clkD').textContent = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][d.getDay()] + ' ' + \
d.getDate() + ' ' + ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', \
'DEC'][d.getMonth()] + ' ' + d.getFullYear();""",
)
rep("  $('sys').innerHTML = `<span>CPU", "  $('sysV').innerHTML = `<span>CPU")

# ---------------------------------------------------------------- JS: Home without the Beyond list
rep(
    """    e.querySelectorAll('.tag,.hit').forEach(x => { x.addEventListener('click', """
    """ev => { ev.stopPropagation(); homeOpen(m.v, e); }); """
    """x.addEventListener('pointerenter', () => showPeek(m.v, x)); """
    """x.addEventListener('pointerleave', hidePeek); });""",
    """    e.querySelectorAll('.tag,.hit').forEach(x => { x.addEventListener('click', """
    """ev => { ev.stopPropagation(); homeOpen(m.v, e); }); """
    """x.addEventListener('pointerenter', () => { showPeek(m.v, x); rowLight(m.v, """
    """true); }); x.addEventListener('pointerleave', () => { hidePeek(); rowLight(m.v,"""
    """ false); }); });""",
)
rep(
    """  // the list beyond the picture
  const on = HOME_MARKS.map(m => m.v);
  $('beyond').innerHTML = '<div class="h">Beyond the picture</div>' + VIEWS.filter(v => \
!on.includes(v.id)).map(v =>
    `<button type="button" class="glass" data-home="${v.id}" style="--c:${TONE[v.group]}\
">${v.group}<small>${placeOf(v)}</small></button>`).join('');
""",
    "",
)
rep(
    """  $('beyond').querySelectorAll('button').forEach(b => { b.addEventListener('click', () => \
homeOpen(b.dataset.home, b)); b.addEventListener('pointerenter', () => showPeek(b.dataset.home, \
b)); b.addEventListener('pointerleave', hidePeek); });
""",
    "",
)
rep(
    "function hidePeek() { const pk = $('peek'); pk.classList.remove('on'); "
    "pk.querySelector('video').pause(); }",
    "function hidePeek() { const pk = $('peek'); pk.classList.remove('on'); "
    "pk.querySelector('video').pause(); $('menu').querySelectorAll('.hl').forEach(b => "
    "b.classList.remove('hl')); HOME_MARKS.forEach(m => m.el && "
    "m.el.classList.remove('sel')); }",
)
rep(
    """  const msgs = CHATS.Sam || []; let fresh = 0; for (let i = msgs.length - 1; i >= 0 && \
msgs[i][0] === 'them'; i--) fresh++;
""",
    "  const fresh = waUnread;\n",
)
rep(
    "const FIXED = ['#clock', '#menu', '#sys', '#pill', '#place', '#homeHead', '#today',"
    " '#beyond', '#cards', '#bar', '#tod', '#panel', '#title'];",
    "const FIXED = ['#menu', '#sys', '#pill', '#place', '#homeHead', '#today', '#cards "
    ".hc', '#bar', '#panel', '#title'];",
)
# '#cards .hc': the postcards themselves, not their wide row box
rep(
    """  for (const sel of FIXED) {
    const e = document.querySelector(sel); if (!e) continue;""",
    """  for (const sel of FIXED) for (const e of document.querySelectorAll(sel)) {""",
)

# ---------------------------------------------------------------- tests: the earlier ones, moved
# off the Beyond list and the Light box
rep(
    "const setHour = h => { grade.live = false; grade.hour = h; grade.u = uNow(); "
    "grade.snap = true; grade.snapNat = true; $('live').classList.remove('on'); };",
    "const setHour = h => { grade.live = false; grade.hour = h; grade.u = uNow(); "
    "grade.snap = true; grade.snapNat = true; };",
)
rep(
    """  $('beyond').querySelector('button[data-home="google"]').click(); await until(""",
    """  $('menu').querySelector('button[data-v="google"]').click(); await until(""",
)
rep(
    "ok('T15 the switch turns Postcards on', document.body.classList.contains('style-car"
    "ds') && visible($('cards')) && !visible($('beyond')), document.body.className);",
    "ok('T15 the switch turns Postcards on', document.body.classList.contains('style-car"
    "ds') && visible($('cards')) && !visible($('hmarks')), document.body.className);",
)
rep(
    "ok('T15 the switch turns Map back on', document.body.classList.contains('style-map'"
    ") && visible($('beyond')) && !visible($('cards')), document.body.className);",
    "ok('T15 the switch turns Map back on', document.body.classList.contains('style-map'"
    ") && !visible($('cards')), document.body.className);",
)
rep(
    """  const listIds = [...$('beyond').querySelectorAll('button')].map(b => b.dataset.home);
  ok('T16 the other six are listed Beyond the picture', listIds.length === 6 && VIEWS.every(v => \
listIds.includes(v.id) || HOME_MARKS.some(m => m.v === v.id)), listIds.join(','));
  const peekTargets = [...HOME_MARKS.map(m => [m.v, m.el.querySelector('.tag')]), \
...[...$('beyond').querySelectorAll('button')].map(b => [b.dataset.home, b])];""",
    """  const listIds = [...$('menu').querySelectorAll('button[data-v]')].map(b => \
b.dataset.v).filter(v => v !== 'home');
  ok('T16 every neighborhood is in the side menu', listIds.length === 8 && VIEWS.every(v => \
listIds.includes(v.id)), listIds.join(','));
  const peekTargets = [...HOME_MARKS.map(m => [m.v, m.el.querySelector('.tag')]), \
...[...$('menu').querySelectorAll('button[data-v]')].filter(b => b.dataset.v !== 'home').map(b => \
[b.dataset.v, b])];""",
)
rep(
    """  { const m = $('menu'); ok(`T21 the whole menu fits, nothing hidden (${W}x${H})`, \
m.scrollWidth <= m.clientWidth + 1, m.scrollWidth + ' of ' + m.clientWidth); }
  endIntro(); closePanel(); setHomeStyle('map'); goHome(); await homeShown();
  closePanel(); setHour(new Date().getHours() + new Date().getMinutes() / 60); grade.live = true; \
$('live').classList.add('on');""",
    """  { const m = $('menu'), r = m.getBoundingClientRect(), last = \
[...m.querySelectorAll('button')].pop().getBoundingClientRect();
    ok(`T21 the whole side menu fits, nothing hidden (${W}x${H})`, m.scrollHeight <= \
m.clientHeight + 1 && r.bottom <= H && last.bottom <= r.bottom, Math.round(r.top) + ' to ' + \
Math.round(r.bottom) + ' of ' + H); }
  await sideMenuTests(ok, wait, until, show, homeShown, visible, setHour, duskH);
  endIntro(); closePanel(); setHomeStyle('map'); goHome(); await homeShown();
  closePanel(); setHour(new Date().getHours() + new Date().getMinutes() / 60); grade.live = tr\
ue;""",
)

# ---------------------------------------------------------------- tests T23 to T29 (SPEC 1.5.0)
rep(
    """function paintTests() {""",
    """async function sideMenuTests(ok, wait, until, show, homeShown, visible, setHour, duskH) {
  const rowsOf = () => [...$('menu').querySelectorAll('button')];
  const keyOf = b => b.dataset.v || b.dataset.tool;
  const lit = () => { const b = $('menu').querySelector('button.on'); return b ? keyOf(b) : ''; };
  // T23 no menu at the top; the side menu in her order, on every screen; each row opens
  const want = ['home', ...VIEWS.map(v => v.id), 'calendar', 'tasks', 'whatsapp'];
  const got = rowsOf().map(keyOf);
  const sepBeforeCal = (() => { const s = $('menu').querySelector('.sep'); return s && \
s.nextElementSibling && s.nextElementSibling.dataset.tool === 'calendar'; })();
  const topRow = [...document.querySelectorAll('nav,button')].filter(e => visible(e) && \
!e.closest('#menu,#pill,#panel,#cmd,#homeHead,#today,#cards,#hmarks,#labels,#testbox') && \
e.getBoundingClientRect().top < 80);
  ok('T23 no menu across the top', topRow.length === 0, topRow.map(e => e.id || \
e.textContent.trim().slice(0, 20)).join(', ') || 'none');
  ok('T23 the side menu is in her order, a line before Calendar', got.join() === want.join() && \
sepBeforeCal, got.join(','));
  const where = [];
  closePanel(); goHome(); await homeShown(); where.push(['Home', $('menu').getBoundingClientRect()\
]);
  await show('cartagena'); where.push(['a neighborhood', $('menu').getBoundingClientRect()]);
  openNode('cartagena-digest'); await until(() => panel.classList.contains('open'), 3000); await \
wait(800); where.push(['a card open', $('menu').getBoundingClientRect()]);
  ok('T23 the side menu is there on Home, in a neighborhood and with a card open', where.every(([,\
 r]) => visible($('menu')) && r.left < 60 && r.width > 150 && Math.abs(r.left - where[0][1].left) \
< 1), where.map(([n, r]) => n + ' ' + Math.round(r.left) + ',' + Math.round(r.top)).join(' | '));
  for (const k of want) {
    closePanel(); await wait(150);
    $('menu').querySelector(`[data-v="${k}"],[data-tool="${k}"]`).click(); await wait(900);
    const okk = k === 'home' ? cur.view.home : TOOLS[k] ? panel.classList.contains('open') && \
panel.dataset.tool === k : cur.view.id === k && panel.dataset.section === k;
    ok(`T23 the ${k} row opens it`, okk, (cur && cur.view.id) + ' ' + (panel.dataset.tool || \
panel.dataset.section || ''));
  }
  closePanel(); goHome(); await homeShown();
  // T24 the readout at the top center, six values
  const sr = $('sys').getBoundingClientRect(), mr = $('menu').getBoundingClientRect(), pr = \
$('pill').getBoundingClientRect();
  const mid = (sr.left + sr.right) / 2, midScreen = W / 2, midGap = (mr.right + pr.left) / 2;
  ok(`T24 the readout is centered at the top (${W}x${H})`, sr.top < 80 && (Math.abs(mid - \
midScreen) < W * .02 || Math.abs(mid - midGap) < W * .02), 'middle ' + Math.round(mid) + ', \
screen ' + Math.round(midScreen) + ', gap ' + Math.round(midGap) + ', top ' + Math.round(sr.top));
  ok('T24 the readout has its six values', $('sys').querySelectorAll('span').length === 6, \
$('sys').querySelectorAll('span').length + '');
  // T25 lit row, blink, unread count, Up/Down/Enter
  closePanel(); goHome(); await homeShown(); const l1 = lit();
  await show('drone'); const l2 = lit();
  TOOLS.calendar(); await wait(300); const l3 = lit(); closePanel(); await wait(100); const l4 = \
lit();
  ok('T25 the lit row follows the screen', l1 === 'home' && l2 === 'drone' && l3 === 'calendar' \
&& l4 === 'drone', [l1, l2, l3, l4].join(' > '));
  const tb = $('menu').querySelector('[data-tool="tasks"]');
  addTask('Test task from the check'); await wait(100);
  const blinked = tb.classList.contains('blink');
  TOOLS.tasks(); await wait(300); const stopped = !tb.classList.contains('blink');
  TASKS.shift(); closePanel();
  ok('T25 a task added while Tasks is closed makes Tasks blink; opening Tasks stops it', blinked \
&& stopped, 'blink=' + blinked + ' stopped=' + stopped);
  waUnread = 2; menuCount(); const nEl = () => $('menu').querySelector('[data-tool="whatsapp"] \
.n');
  const before = nEl() ? nEl().textContent : '';
  goHome(); await homeShown(); const todayWa = $('today').querySelectorAll('button')[2].textConten\
t;
  TOOLS.whatsapp(); await wait(300); const after = nEl() ? nEl().textContent : '';
  closePanel();
  ok('T25 the WhatsApp count matches the unread and clears when WhatsApp opens', before === '2' \
&& /2 new/.test(todayWa) && after === '', 'before ' + before + ', Today "' + todayWa + '", after \
"' + after + '"');
  goHome(); await homeShown(); document.activeElement && document.activeElement.blur();
  dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true })); await wait(50);
  const f = document.activeElement; const fk = f && keyOf(f);
  f && f.click(); await until(() => cur.view.id === 'financial', 4000);
  ok('T25 Down from Home moves to Financial Engines and Enter opens it', fk === 'financial' && \
cur.view.id === 'financial', fk + ' > ' + cur.view.id);
  // T26 Map: menu rows show footage; marks and rows light each other
  closePanel(); setHomeStyle('map'); goHome(); await homeShown(); await wait(800);
  for (const v of VIEWS) {
    const b = $('menu').querySelector(`button[data-v="${v.id}"]`);
    b.dispatchEvent(new PointerEvent('pointerenter')); await wait(300);
    const src = $('peek').querySelector('video').getAttribute('src') || '';
    const mk = HOME_MARKS.find(m => m.v === v.id); const markLit = mk ? \
mk.el.classList.contains('sel') : true;
    ok(`T26 pointing at ${v.id} in the menu shows its footage${mk ? ' and lights its mark' : ''}`,\
 $('peek').classList.contains('on') && src.endsWith(clipFile(v)) && markLit, src.split('/').pop() \
+ (mk ? ' mark ' + markLit : ''));
    b.dispatchEvent(new PointerEvent('pointerleave')); await wait(100);
  }
  for (const m of HOME_MARKS) {
    const t = m.el.querySelector('.tag'); t.dispatchEvent(new PointerEvent('pointerenter')); \
await wait(200);
    const rl = $('menu').querySelector(`button[data-v="${m.v}"]`).classList.contains('hl');
    t.dispatchEvent(new PointerEvent('pointerleave')); await wait(100);
    ok(`T26 pointing at the ${m.v} mark lights its menu row`, rl, '' + rl);
  }
  // T27 no colon in any time on screen
  const colon = () => { const out = []; const walk = n => { if (n.id === 'testbox') return; if \
(n.nodeType === 3) { if (/\\b\\d{1,2}:\\d{2}\\b/.test(n.textContent) && visible(n.parentElement)) \
out.push(n.textContent.trim().slice(0, 30)); return; } for (const c of n.childNodes) walk(c); }; \
walk(document.body); return out; };
  const found = []; goHome(); await homeShown(); found.push(...colon());
  for (const k of ['calendar', 'tasks', 'whatsapp']) { TOOLS[k](); await wait(500); \
found.push(...colon()); }
  closePanel();
  ok('T27 no time with a colon on screen (readout, Today, Calendar, Tasks, WhatsApp)', \
found.length === 0, found.join(' | ') || 'none');
  // T28 the date and clock in the readout's right end, clear of her pill; no big clock
  const ck = $('sys').querySelector('.clk').getBoundingClientRect(), sr2 = \
$('sys').getBoundingClientRect(), pr2 = $('pill').getBoundingClientRect();
  ok(`T28 the date and clock sit at the readout's right end, clear of her pill (${W}x${H})`, \
Math.abs(ck.right - sr2.right) < 24 && ck.left > (sr2.left + sr2.right) / 2 && pr2.left - \
sr2.right >= 24 && /^\\d{4}$/.test($('clkT').textContent), Math.round(pr2.left - sr2.right) + ' \
px clear, clock ' + $('clkT').textContent);
  ok('T28 no big clock', !document.getElementById('clock'), '');
  // T29 no Light box; the light changes by itself with the hour
  ok('T29 no Light box, slider or Live button', !document.getElementById('tod') && \
!document.querySelector('input[type=range]') && !document.getElementById('live'), '');
  const us = []; for (const h of [12, duskH, 22]) { setHour(h); await show('cartagena'); await \
wait(300); checkClipForHour(); await until(() => cur.video.readyState >= 2 && cur.op > .4, 8000); \
us.push([h, +grade.u.toFixed(2), cur.c.clip]); }
  ok('T29 the light and Cartagena\\'s clip change by themselves with the hour', us[0][1] < .5 && \
us[2][1] > 3.5 && us[0][2] !== us[1][2] && us[1][2] !== us[2][2], us.map(x => (x[0] && \
x[0].toFixed ? x[0].toFixed(1) : x[0]) + ':' + x[1] + ' ' + x[2]).join(' | '));
  closePanel();
}
function paintTests() {""",
)
rep(
    "// ---------------------------------------------------------------- the tests "
    "(SPEC.md T1-T10, T13-T21), run with ?test=1",
    "// ---------------------------------------------------------------- the tests "
    "(SPEC.md T1-T10, T13-T29), run with ?test=1",
)
rep(
    "  Owner: maintainer. Version 1.1.0, 2026-11-12 (1.1.0:",
    "  Owner: maintainer. Version 1.2.0, 2026-11-13 (1.2.0: one side menu, the readout with "
    "the clock at the top center, no Light box,\n  times with no colon, SPEC C24 to C30;"
    " 1.1.0:",
)

io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("patched")
