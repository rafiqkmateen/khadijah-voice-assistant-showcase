# SPEC 1.7.0: rewrites the page's changed tests and adds the new ones, before the build (owner's
# rule: test first). Works on whole lines found by unique markers, so it fails loudly if the page
# is not the one it expects.
"""Rewrite the page's changed tests and add the new ones, before the build."""

import sys

p = sys.argv[1]
L = open(p, encoding="utf-8").read().split("\n")


def find(marker, start=0):
    """Return the first line holding the marker."""
    hits = [i for i in range(start, len(L)) if marker in L[i]]
    if not hits:
        raise SystemExit("missing: " + marker)
    return hits[0]


def replace_range(a_marker, b_marker, new, include_b=True, start=0):
    """Replace the lines from one marker to the next."""
    a = find(a_marker, start)
    b = find(b_marker, a)
    L[a : b + (1 if include_b else 0)] = new.split("\n")


def replace_line(marker, new):
    """Replace the line holding the marker."""
    i = find(marker)
    L[i] = new


# ---- the switch for running only some tests: ?only=T16,T23 (rule: after a fix, rerun only
# the check that failed)
replace_line(
    "  const R = []; const ok = (t, pass, detail) => { R.push({ t, pass: !!pass, detail "
    "}); paintTests(); };",
    "  const R = []; const ok = (t, pass, detail) => { if (wantT(t.split(' ')[0])) { "
    "R.push({ t, pass: !!pass, detail }); paintTests(); } };",
)
i = find("const T14_START = startView;")
L.insert(
    i + 1,
    "const ONLY = (Q.get('only') || '').split(',').filter(Boolean); // ?only=T16,T23 "
    "runs only those checks",
)
L.insert(i + 2, "const wantT = t => !ONLY.length || ONLY.includes(t);")

# ---- T2 Cartagena by day and by night
replace_range(
    "// T2 Cartagena: the cut sunset clip",
    "ok('T2 Cartagena is darker",
    """  // T2 Cartagena: the cathedral by day and at sunset, his New Year's Eve footage at night;\
 the day clip darker at sunset (SPEC C2)
  if (wantT('T2')) { const seen = [], br = () => +(($('stage').style.filter.match(/brightness\\(([\
\\d.]+)/) || [0, 1])[1]);
    for (const h of [12, duskH, 22]) { setHour(h); await show('cartagena'); checkClipForHour(); \
await until(() => cur.c === clipFor(VIEW_OF('cartagena'), grade.u) && cur.video.readyState >= 2 \
&& cur.op > .4, 8000); await wait(500); seen.push([h, cur.c.clip, br()]); }
    ok('T2 Cartagena plays the cathedral day clip at 1200 and at sunset, the New Year\\'s Eve \
night clip at 2200', seen[0][1] === 'cartagena-day' && seen[1][1] === 'cartagena-day' && \
seen[2][1] === 'cartagena-night', seen.map(x => x[1]).join(', '));
    ok('T2 the day clip is darker at sunset than at 1200', seen[1][2] < seen[0][2] - .05, \
seen.map(x => (+x[0]).toFixed(1) + ' brightness ' + x[2].toFixed(2)).join(' | ')); }""",
)
# ---- T3 which footage each place plays, and its captions
replace_range(
    "// T3 banks and data center",
    "ok('T3 System is the data center'",
    """  // T3 which footage each place plays (SPEC C3, C4, C11)
  if (wantT('T3')) { const cl = id => VIEW_OF(id).clips[0], cap = id => cl(id).place + ' ' + \
cl(id).sub;
    ok('T3 Market Research is Tulsa, System is the data center', cl('research').clip === \
'research' && /Tulsa/.test(cap('research')) && cl('system').clip === 'system' && /data \
center/i.test(cap('system')), cap('research') + ' | ' + cap('system'));
    ok('T3 Financial Engines and Google are Bogota, Claude is the speedboat at San Andres', \
cl('financial').clip === 'financial' && /Bogot/.test(cap('financial')) && cl('google').clip === \
'google' && /Bogot/.test(cap('google')) && cl('claude').clip === 'claude' && /San \
Andr/.test(cap('claude')), cap('financial') + ' | ' + cap('google') + ' | ' + cap('claude')); }""",
)
# ---- T5 every node has a tracked point for this screen's set
replace_line(
    "const miss = nodesOfView(v).filter(n => { const lb = cur.labels.find(l => l.id === n.id);",
    "      const miss = nodesOfView(v).filter(n => { const lb = cur.labels.find(l => "
    "l.id === n.id); if (!lb) return true; const a = cur.tr.pts[aidOf(cur, n.id)]; "
    "return !a || !a.some((x, i) => i % 2 === 0 && x >= 0); });",
)
replace_line("const want = lb.id === '@lots' ? 'tbu-2' : lb.id;", "      const want = lb.id;")
# ---- T10 captions
replace_line(
    "const notPhilly = VIEWS.flatMap(v => v.clips)",
    "  const notPhilly = VIEWS.filter(v => v.id !== 'personal').flatMap(v => v.clips);",
)
replace_line(
    "ok('T10 no Philadelphia caption on a clip filmed elsewhere'",
    "  ok('T10 no Philadelphia caption on a clip filmed elsewhere (only Home and "
    "Personal Core are Philadelphia)', notPhilly.every(c => "
    "!/philadelphia/i.test(c.place + c.sub)), notPhilly.map(c => c.clip).join(', '));",
)
# ---- T14 Home: the clip by the hour, no building labels line removed
replace_range(
    "ok('T14 it opened on Home'",
    "driftOn = DRIFT; IDLE_MS = 65000;",
    """  if (wantT('T14')) {
  ok('T14 it opened on Home', T14_START === 'home', T14_START);
  ok('T14 Home is first in the menu', $('menu').querySelector('button').dataset.v === 'home', \
$('menu').querySelector('button').textContent);
  { const got = []; for (const [h, w] of [[12, 'home-day'], [duskH, 'home-golden'], [22, \
'home-night']]) { setHour(h); closePanel(); goHome(); checkClipForHour(); await until(() => \
cur.view.home && cur.c.clip === w && cur.video.readyState >= 2 && cur.op > .5, 8000); \
got.push((+h).toFixed(1) + ' ' + cur.c.clip); }
    ok('T14 Home plays the Parkway at 1200, the golden skyline at sunset and the green bridge at \
2200', got.map(x => x.split(' ')[1]).join() === 'home-day,home-golden,home-night', got.join(' | \
')); setHour(12); }
  closePanel(); goHome(); await homeShown(); await wait(800);
  $('menu').querySelector('button[data-v="google"]').click(); await until(() => cur.view.id === \
'google' && panel.dataset.section === 'google', 4000);
  ok('T14 a pick from Home takes over the screen with that neighborhood', cur.view.id === \
'google' && panel.classList.contains('open') && panel.dataset.section === 'google', cur.view.id);
  closePanel(); driftOn = true; IDLE_MS = 1500; lastActive = performance.now();
  await until(() => cur.view.home, 6000);
  ok('T14 left alone in a neighborhood, it goes back to Home', cur.view.home, cur.view.id);
  await wait(3000); ok('T14 on Home it stays', cur.view.home, cur.view.id);
  driftOn = DRIFT; IDLE_MS = 65000; }""",
)
# ---- T15 and T17 withdrawn; T16 is now Home as grouped pins (SPEC C17)
replace_range(
    "// T15 the switch",
    "closePanel(); setHomeStyle('map');",
    """  // T15 and T17 withdrawn with C16 and C18 (no Postcards). T16 Home as grouped pins (SPEC \
C17)
  if (wantT('T16')) {
    closePanel(); setHour(12); goHome(); await homeShown(); await wait(1600);
    const ids = GRAPH.nodes.filter(n => n.type !== 'tbu').map(n => n.id), pins = \
[...document.querySelectorAll('#hpins .hpin')];
    const missing = ids.filter(id => !pins.some(p => p.dataset.node === id));
    ok(`T16 Home shows every node, ${ids.length} of them (${W}x${H})`, missing.length === 0 && \
pins.length === ids.length, missing.join(', ') || pins.length + ' pins');
    const rgb = h => `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3, 5), 16)}, \
${parseInt(h.slice(5, 7), 16)})`;
    const badCol = pins.filter(p => getComputedStyle(p.querySelector('.dot')).backgroundColor !== \
rgb(TONE[NODES[p.dataset.node].group]));
    ok('T16 each dot is in its section\\'s color', badCol.length === 0, badCol.map(p => \
p.dataset.node).join(', ') || 'all');
    const dotC = p => { const r = p.querySelector('.dot').getBoundingClientRect(); return { x: \
r.left + r.width / 2, y: r.top + r.height / 2 }; };
    fixedCache.t = -1e9;
    const hidden = pins.filter(p => { const c = dotC(p); return !visible(p) || c.x < 0 || c.x > W \
|| c.y < 0 || c.y > H || hitsFixed(c.x - 5, c.y - 5, 10, 10); });
    ok(`T16 every dot is on screen, shown and clear of the fixed parts (${W}x${H})`, \
hidden.length === 0, hidden.map(p => p.dataset.node + ' ' + Math.round(dotC(p).x) + ',' + \
Math.round(dotC(p).y)).join(', ') || 'all ' + pins.length);
    const far = [], noGlow = [];
    for (const v of VIEWS) { const g = $('hpins').querySelector(`.hgroup[data-v="${v.id}"]`); if \
(!g || !g.querySelector('.hglow')) { noGlow.push(v.id); continue; }
      const cs = [...g.querySelectorAll('.hpin')].map(dotC), mx = cs.reduce((s, c) => s + c.x, 0) \
/ cs.length, my = cs.reduce((s, c) => s + c.y, 0) / cs.length;
      if (cs.some(c => Math.hypot(c.x - mx, c.y - my) > 260)) far.push(v.id); }
    ok('T16 each section\\'s pins sit together, each group with its soft glow', far.length === 0 \
&& noGlow.length === 0, (far.length ? 'spread: ' + far.join(',') : '') + (noGlow.length ? ' no \
glow: ' + noGlow.join(',') : '') || 'all eight');
    const stray = [...$('hpins').querySelectorAll('*')].filter(e => !e.matches('.hgroup,.hglow,\
.hpin,.hpin *'));
    ok('T16 no heading, anchor or line on Home', stray.length === 0 && \
!document.querySelector('#hpins svg,#hpins line,#hpins .stem'), stray.map(e => e.className || \
e.tagName).join(', ') || 'none');
    for (const k of [.05, .5, .92]) { cur.video.currentTime = cur.video.duration * k; await \
wait(1000);
      const errs = VIEWS.map(v => { const g = HGROUPS[v.id]; const pt = trackAt(cur, aidOf(cur, \
'@g-' + v.id), cur.f); if (!pt || !g) return 'lost'; return Math.round(Math.hypot(g.x - (cur.M.tx \
+ pt.x * cur.M.s), g.y - (cur.M.ty + pt.y * cur.M.s))); });
      ok(`T16 each group sits on its tracked point at ${Math.round(k * 100)} percent of the loop`,\
 errs.every(e => e !== 'lost' && e <= 6), errs.join(', ')); }
    { const got = []; window.shOpenNode = n => got.push(n.id);
      for (const p of pins) { p.querySelector('.tag').click(); await wait(30); }
      delete window.shOpenNode;
      ok('T16 a click on each pin opens its own card', got.length === pins.length && \
pins.every((p, i) => got[i] === p.dataset.node), got.length + ' of ' + pins.length); }
    closePanel(); goHome(); await homeShown(); await wait(800);
    { const p = pins.find(q => q.dataset.node === 'google-news') || pins[0]; \
p.querySelector('.tag').click(); await until(() => panel.classList.contains('open') && \
panel.querySelector('h2'), 5000);
      ok('T16 a real click on a pin opens that card', panel.classList.contains('open') && \
!!panel.querySelector('h2') && panel.querySelector('h2').textContent === \
NODES[p.dataset.node].label, panel.querySelector('h2') && panel.querySelector('h2').textContent); \
}
    closePanel(); goHome(); await homeShown();
    ok('T16 no Postcards switch, no postcards and no lone marks', !$('hsw') && !$('cards') && \
!$('hmarks') && !document.querySelector('.hc,.hmk'), '');
  }""",
)
# ---- T21 states: no Postcards; every card that opens
replace_range(
    "const states = [",
    "  ];",
    """  const states = [
    ['Home', async () => { closePanel(); goHome(); await homeShown(); await wait(1500); }],
    ['Home with Calendar open (T37)', async () => { TOOLS.calendar(); await wait(1300); }],
    ['Home with WhatsApp open (T37)', async () => { TOOLS.whatsapp(); await wait(1300); }],
    ['Home with Tasks open (T37)', async () => { TOOLS.tasks(); await wait(1300); }],
    ['Home with a card open', async () => { closePanel(); goHome(); await homeShown(); \
openNode('google-news'); await until(() => panel.classList.contains('open'), 5000); await \
wait(1300); }],
    ['a neighborhood with Calendar open (T37)', async () => { closePanel(); await \
show('cartagena'); TOOLS.calendar(); await wait(1300); }],
    ['a neighborhood with WhatsApp open (T37)', async () => { TOOLS.whatsapp(); await wait(1300); \
}],
    ['a neighborhood', async () => { closePanel(); await show('financial'); await wait(1800); }],
    ['a neighborhood with a card open', async () => { openNode('portfolio-status'); await \
until(() => panel.classList.contains('open'), 3000); await wait(1300); }],
    ['Personal Core on the stadium clip', async () => { closePanel(); await show('personal'); \
await wait(1800); }],
    ['a section page', async () => { closePanel(); openSection('cartagena'); await wait(2500); }],
    ['the opening title', async () => { closePanel(); goHome(); await homeShown(); startIntro(); \
await wait(2600); }]
  ];""",
)
i = find("for (const [name, go] of states) { await go(); const o = overlaps();")
L[i] = (
    "  if (wantT('T21')) for (const [name, go] of states) { await go(); const o = "
    "overlaps(); ok(`T21 nothing touches: ${name} (${W}x${H})`, o.bad.length === 0, "
    "o.bad.join(', ') || o.n + ' parts'); }"
)
# ---- T22 the footage fills the 49-inch, every clip is 3840 by 1080, no blurred layer
replace_range(
    "// T22 wide screens",
    "{ const m = $('menu'), r = m.getBoundingClientRect(), last",
    """  // T22 the picture fills the screen (SPEC C23): every clip is 3840 by 1080 and reaches \
every side; there is no blurred layer
  if (wantT('T22')) { for (const v of [HOME, ...VIEWS]) { closePanel(); goView(v.id, { t: 1 }); \
await until(() => cur && cur.view.id === v.id && cur.M && cur.video.readyState >= 2, 8000); await \
wait(400);
    const r = cur.video.getBoundingClientRect(), fills = r.left <= .5 && r.top <= .5 && r.right \
>= W - .5 && r.bottom >= H - .5;
    ok(`T22 ${v.id} fills the screen with a 3840 by 1080 clip (${W}x${H})`, fills && \
cur.video.videoWidth === 3840 && cur.video.videoHeight === 1080, Math.round(r.left) + ',' + \
Math.round(r.top) + ' to ' + Math.round(r.right) + ',' + Math.round(r.bottom) + ', ' + \
cur.video.videoWidth + 'x' + cur.video.videoHeight); }
    ok('T22 there is no blurred side layer', !$('wide') && ![...document.querySelectorAll('.layer'\
)].some(e => e.classList.contains('narrow')), ''); }""",
    include_b=False,
)
i = find("  { const m = $('menu'), r = m.getBoundingClientRect(), last")
L[i] = (
    "  if (wantT('T21')) { const m = $('menu'), r = m.getBoundingClientRect(), last = "
    "[...m.querySelectorAll('button')].pop().getBoundingClientRect();"
)
# ---- the new checks run after the card checks
i = find("  await cardTests(ok, wait, until, show, homeShown, visible);")
L.insert(i + 1, "  await newTests(ok, wait, until, show, homeShown, visible, setHour, duskH);")
# ---- T23: each menu entry a card with its colored edge; place on the 49-inch only
i = find("ok('T23 the side menu is in her order, a line before Calendar'")
L.insert(
    i + 1,
    """  { const wideScreen = W >= 2400, bad = [];
    for (const b of rowsOf()) { const cs = getComputedStyle(b), k = keyOf(b), v = VIEW_OF(k);
      const edge = parseFloat(cs.borderLeftWidth) >= 3 && cs.borderLeftColor !== 'rgba(0, 0, 0, \
0)';
      const want = v && !v.home ? (h => `rgb(${parseInt(h.slice(1, 3), 16)}, ${parseInt(h.slice(3,\
 5), 16)}, ${parseInt(h.slice(5, 7), 16)})`)(TONE[v.group]) : null;
      const small = b.querySelector('small'), placeShown = !!small && visible(small) && \
small.textContent.trim().length > 0;
      if (!edge || (want && cs.borderLeftColor !== want)) bad.push(k + ' edge ' + \
cs.borderLeftColor);
      if (v && !v.home && placeShown !== wideScreen) bad.push(k + (wideScreen ? ' no place' : ' \
place shown')); }
    ok(`T23 each menu entry is a card with its colored edge; ${W >= 2400 ? 'name and place on the \
49-inch' : 'only the name on the laptop'} (${W}x${H})`, bad.length === 0, bad.join(', ') || \
rowsOf().length + ' cards'); }""",
)
# ---- T26: pins and menu cards light each other (SPEC C27)
replace_range(
    "// T26 Map: menu rows show footage",
    "  // T27 no colon",
    """  // T26 on Home, pointing at a pin lights it and its section's menu card; pointing at a \
menu card lights its group of pins only
  if (wantT('T26')) { closePanel(); goHome(); await homeShown(); await wait(800); const bad = [];
    for (const p of document.querySelectorAll('#hpins .hpin')) { const v = \
VIEW_OF_GROUP(NODES[p.dataset.node].group).id; const t = p.querySelector('.tag');
      t.dispatchEvent(new PointerEvent('pointerenter')); await wait(40);
      if (!p.classList.contains('sel') || !$('menu').querySelector(`button[data-v="${v}\
"]`).classList.contains('hl')) bad.push(p.dataset.node);
      t.dispatchEvent(new PointerEvent('pointerleave')); await wait(20); }
    ok('T26 pointing at each pin lights it and its section\\'s menu card', bad.length === 0, \
bad.join(', ') || 'all pins');
    const bad2 = [];
    for (const v of VIEWS) { const b = $('menu').querySelector(`button[data-v="${v.id}"]`); \
b.dispatchEvent(new PointerEvent('pointerenter')); await wait(60);
      const lit = [...document.querySelectorAll('#hpins .hpin.sel')].map(p => p.dataset.node), \
mine = nodesOfView(v).map(n => n.id);
      if (lit.length !== mine.length || !mine.every(id => lit.includes(id))) bad2.push(v.id + ' ' \
+ lit.length + '/' + mine.length);
      b.dispatchEvent(new PointerEvent('pointerleave')); await wait(30); }
    ok('T26 pointing at each section\\'s menu card lights all its pins and no other', bad2.length \
=== 0, bad2.join(', ') || 'all eight'); }
  // T27 no colon""",
    include_b=True,
)
# ---- T30, T31: fill the screen beside the menu; T32: wide and centered
i = find("ok(`T30 WhatsApp is a wide card (${W}x${H})`")
L[i] = (
    "  ok(`T30 WhatsApp fills the screen beside the menu (${W}x${H})`, fillsBeside(), boxText());"
)
i = find("const pw = P().getBoundingClientRect();")
L[i] = """  const fillsBeside = () => { const p = P().getBoundingClientRect(), m = \
$('menu').getBoundingClientRect(); return p.left - m.right >= 6 && p.left - m.right <= 40 && W - \
p.right <= 40 && p.height >= .7 * H; };
  const boxText = () => { const p = P().getBoundingClientRect(), m = \
$('menu').getBoundingClientRect(); return 'menu ends ' + Math.round(m.right) + ', card ' + \
Math.round(p.left) + ' to ' + Math.round(p.right) + ', ' + Math.round(p.height) + ' high'; };"""
i = find("ok(`T31 Calendar is a wide card with the weekday heads")
L.insert(
    i,
    "  ok(`T31 Calendar fills the screen beside the menu (${W}x${H})`, fillsBeside(), boxText());",
)
i = find("ok(`T32 Tasks stays the small card (${W}x${H})`")
L[i] = (
    "  { const p = P().getBoundingClientRect(), m = $('menu').getBoundingClientRect(), "
    "mid = (p.left + p.right) / 2, space = (m.right + W) / 2; ok(`T32 Tasks is wide and "
    "centered beside the menu (${W}x${H})`, p.width >= 760 && Math.abs(mid - space) <= "
    "W * .02, Math.round(p.width) + ' px wide, middle ' + Math.round(mid) + ', space "
    "middle ' + Math.round(space)); }"
)
# ---- T34, T35 the clips' names
i = find("ok('T34 Personal Core plays the stadium clip")
L[i] = (
    "  ok('T34 Personal Core plays the sports complex clip, captioned with the sports "
    "complex', pc.clip === 'personal' && /sports complex/i.test(pc.place + pc.sub) && "
    "!!TRACKS.personal, pc.place);"
)
i = find("ok('T35 Drone plays his San Andrés flight")
L[i] = (
    "  ok('T35 Drone plays his San Andrés flight, captioned with the real place', "
    "dr.clip === 'drone' && /San Andrés/.test(dr.place + dr.sub) && "
    "!/philadelphia/i.test(dr.place + dr.sub) && !!TRACKS.drone, dr.place + ', ' + "
    "dr.sub);"
)
# ---- new checks T39 to T46 (SPEC C40 to C46)
i = find("function paintTests() {")
L[i:i] = """// T39 to T46: SPEC 1.7.0 (C40 to C46)
async function newTests(ok, wait, until, show, homeShown, visible, setHour, duskH) {
  const P = () => panel;
  // T39 no night lights anywhere
  if (wantT('T39')) { setHour(22); fxStats.lights = 0;
    for (const v of [HOME, ...VIEWS]) { closePanel(); goView(v.id, { t: 1 }); await until(() => \
cur && cur.view.id === v.id && cur.op > .5, 8000); await wait(600); }
    ok('T39 at 2200 no night light is drawn on Home or in any neighborhood, and no clip carries \
light points', fxStats.lights === 0 && !Object.values(TRACKS).some(t => t.lights && \
t.lights.length) && !document.querySelector('.beam'), fxStats.lights + ' lights'); setHour(12); }
  // T40 Google News, wide and centered, laid out like hers
  if (wantT('T40')) { closePanel(); openNode('google-news'); await until(() => \
P().classList.contains('open') && P().querySelector('.gn'), 6000); await wait(900);
    const p = P().getBoundingClientRect(), m = $('menu').getBoundingClientRect(), mid = (p.left + \
p.right) / 2, space = (m.right + W) / 2;
    ok(`T40 Google News opens wide and centered beside the menu (${W}x${H})`, p.width >= 900 && \
Math.abs(mid - space) <= W * .02, Math.round(p.width) + ' px, middle ' + Math.round(mid) + ' of ' \
+ Math.round(space));
    const tabs = [...P().querySelectorAll('.gn-tabs .gn-tab')].map(t => t.textContent), cats = \
P().querySelectorAll('.gn-cats .gn-tab').length;
    ok('T40 the tab row (Home, For you, Following) and the category row', tabs.join() === 'Home,\
For you,Following' && cats >= 6, tabs.join(',') + ', ' + cats + ' categories');
    const st = [...P().querySelectorAll('.gn-story')], badSt = st.filter(s => { const rel = \
[...s.querySelectorAll('.gn-rel')]; const rr = rel.map(r => r.getBoundingClientRect());
      return !s.querySelector('.gn-head') || !s.querySelector('.gn-lead .gn-src-name') || \
!s.querySelector('.gn-lead .gn-time') || rel.length !== 3 || !(rr[1].left > rr[0].left && \
rr[2].left > rr[1].left && Math.abs(rr[0].top - rr[2].top) < 4) || !/^See more headlines & \
perspectives$/.test((s.querySelector('.gn-more') || {}).textContent || ''); });
    ok('T40 story groups: headline, source and time, three related side by side, "See more \
headlines & perspectives"', st.length >= 3 && badSt.length === 0, st.length + ' groups' + \
(badSt.length ? ', ' + badSt.length + ' wrong' : ''));
    ok('T40 it is marked sample and no time shows a colon', !!P().querySelector('.sample') && \
!/\\b\\d{1,2}:\\d{2}\\b/.test(P().textContent), '');
    closePanel(); }
  // T41 every clip and background: 3840 by 1080, 30 frames a second, crossfade loops
  if (wantT('T41')) { const bad = [];
    for (const c of [...HOME.clips, ...VIEWS.flatMap(v => v.clips)]) { const t = TRACKS[c.clip]; \
if (!t || t.w !== 3840 || t.h !== 1080 || t.fps !== 30 || t.loop !== 'xf' || !(t.xf > 0)) \
bad.push(c.clip); }
    for (const k of ['calendar', 'tasks', 'whatsapp']) { const im = new Image(); im.src = \
'../assets/bg-' + k + '.jpg'; await until(() => im.complete, 5000); if (im.naturalWidth !== 3840 \
|| im.naturalHeight !== 1080) bad.push('bg-' + k + ' ' + im.naturalWidth + 'x' + \
im.naturalHeight); }
    ok('T41 every clip is 3840 by 1080 at 30 frames a second with a crossfade loop, and each \
background is 3840 by 1080', bad.length === 0, bad.join(', ') || 'all'); }
  // T42 no live blur; every panel glossy; speed 1; frames on time
  if (wantT('T42')) { const blur = [...document.querySelectorAll('*')].filter(e => { const cs = \
getComputedStyle(e); return (cs.backdropFilter && cs.backdropFilter !== 'none') || \
(cs.webkitBackdropFilter && cs.webkitBackdropFilter !== 'none') || /blur/.test(cs.filter); });
    ok('T42 no live blur anywhere in the page', blur.length === 0, blur.map(e => e.id || \
e.className).slice(0, 8).join(', ') || 'none');
    closePanel(); goHome(); await homeShown(); TOOLS.calendar(); await wait(900);
    const gl = [...document.querySelectorAll('.glass, #menu button, #panel, .hpin \
.tag')].filter(e => visible(e));
    const flat = gl.filter(e => { const cs = getComputedStyle(e); return \
!/linear-gradient/.test(cs.backgroundImage) || !/inset/.test(cs.boxShadow) || cs.borderTopColor \
=== 'rgba(0, 0, 0, 0)'; });
    ok('T42 every panel has its sheen and rim', gl.length > 5 && flat.length === 0, flat.map(e => \
e.id || e.className).slice(0, 8).join(', ') || gl.length + ' panels'); closePanel();
    await show('financial'); await wait(1500);
    ok('T42 the footage plays at its real speed', cur.video.playbackRate === 1 && RATE === 1, \
'rate ' + cur.video.playbackRate);
    const ts = []; const v = cur.video; let on = true; const cb = (now, md) => { \
ts.push(md.mediaTime); if (on) v.requestVideoFrameCallback(cb); }; v.requestVideoFrameCallback(cb)\
;
    await wait(20000); on = false;
    let late = 0; for (let i = 1; i < ts.length; i++) { const d = ts[i] - ts[i - 1]; if (d > 1.5 \
/ 30 && d < 1) late++; }
    ok(`T42 over 20 seconds fewer than 2 in 100 video frames arrive late (${W}x${H})`, ts.length \
> 400 && late / ts.length < .02, ts.length + ' frames, ' + late + ' late'); }
  // T43 no reserved lots anywhere
  if (wantT('T43')) { await show('drone'); openSection('drone'); await wait(800); const txt = \
document.body.innerText;
    ok('T43 no reserved lot: no lot pin or caption, none on Home, no "reserved lot" text', \
!document.querySelector('.lot') && !/reserved lot/i.test(txt) && !cur.labels.some(l => \
/^tbu/.test(l.id)) && ![...document.querySelectorAll('#hpins .hpin')].some(p => \
/^tbu/.test(p.dataset.node)), ''); closePanel(); }
  // T44 Calendar, Tasks and WhatsApp over their own stills, which drift
  if (wantT('T44')) { await show('cartagena'); const seen = [];
    for (const k of ['calendar', 'tasks', 'whatsapp']) { TOOLS[k](); await wait(1500); const im = \
$('toolbg').querySelector('img'), t0 = getComputedStyle(im).transform; await wait(3000); const t1 \
= getComputedStyle(im).transform;
      seen.push([k, $('toolbg').classList.contains('on') && visible($('toolbg')), \
(im.getAttribute('src') || '').split('/').pop(), t0 !== t1]); closePanel(); await wait(300); }
    const files = seen.map(s => s[2]);
    ok('T44 Calendar, Tasks and WhatsApp each show their own still, different from each other and \
from the footage, and it drifts', seen.every(s => s[1] && s[3]) && files.join() === \
'bg-calendar.jpg,bg-tasks.jpg,bg-whatsapp.jpg' && !files.includes(TRACKS[cur.c.clip].file), \
seen.map(s => s[0] + ' ' + s[2] + (s[1] ? '' : ' hidden') + (s[3] ? ' drifts' : ' still')).join(' \
| ')); }
  // T45 Cartagena plays at every hour and keeps its three labels on screen
  if (wantT('T45')) { const cv = document.createElement('canvas'); cv.width = 96; cv.height = 27; \
const cg = cv.getContext('2d', { willReadFrequently: true });
    const grab = () => { cg.drawImage(cur.video, 0, 0, 96, 27); return cg.getImageData(0, 0, 96, \
27).data; };
    const res = [];
    for (const h of [12, duskH, 22]) { setHour(h); closePanel(); await show('cartagena'); \
checkClipForHour(); await until(() => cur.c === clipFor(VIEW_OF('cartagena'), grade.u) && \
cur.video.readyState >= 2 && cur.op > .5, 8000); await wait(500);
      const a = grab(); await wait(3000); const b = grab(); let d = 0; for (let i = 0; i < \
a.length; i += 4) d += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]); \
res.push([(+h).toFixed(1), cur.c.clip, d / (a.length / 4)]); }
    ok('T45 Cartagena\\'s picture changes over 3 seconds at 1200, at sunset and at 2200', \
res.every(r => r[2] > 1.5), res.map(r => r[0] + ' ' + r[1] + ' ' + r[2].toFixed(1)).join(' | '));
    setHour(12); closePanel(); await show('cartagena'); const lab = [];
    for (const k of [.1, .45, .8]) { cur.video.currentTime = cur.video.duration * k; await \
wait(1500); lab.push(cur.labels.filter(l => l.a > .6).length + ' of ' + cur.labels.length); }
    ok(`T45 at three moments of the day loop all three Cartagena labels are on screen (${W}x${H}\
)`, lab.every(s => s === '3 of 3'), lab.join(' | ')); }
  // T46 every view on a new clip
  if (wantT('T46')) { const old = [...HOME.clips, ...VIEWS.flatMap(v => v.clips)].filter(c => \
!TRACKS[c.clip] || !/^c4k-/.test(TRACKS[c.clip].file) || TRACKS[c.clip].w !== 3840 || \
/^(city-|opus-)/.test(c.clip) || ['art-to-city', 'across-the-bridge', \
'constitution'].includes(c.clip));
    ok('T46 every view plays a new 3840 by 1080 clip, none of the old clips or tracks', \
old.length === 0, old.map(c => c.clip).join(', ') || 'all new'); }
  setHour(12); closePanel(); goHome(); await homeShown();
}
""".split("\n")
open(p, "w", encoding="utf-8").write("\n".join(L))
print("ok", len(L))
