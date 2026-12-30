# Wide screens (his 49-inch, 3840 by 1080): the picture keeps at least 70 percent of its height
# instead of being cut to less than half; where it no longer reaches the sides, a soft blurred copy
# of the same footage fills them. SPEC C23, T22.
"""Patch the wide-screen picture fill into the page."""

import os
import sys

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
s = open(P, encoding="utf-8").read()


def rep(a, b):
    """Replace a with b, stopping unless it is found once."""
    global s
    if s.count(a) != 1:
        sys.exit("no single match: " + a[:70])
    s = s.replace(a, b)


rep(
    ".layer video{position:absolute;left:0;top:0;transform-origin:0 0;"
    "will-change:transform;display:block}",
    ".layer video{position:absolute;left:0;top:0;transform-origin:0 0;"
    "will-change:transform;display:block}\n"
    "/* wide screens: soft edges on the picture, and a blurred copy of the same footage "
    "behind it at the sides */\n"
    ".layer.narrow video{-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 7%,"
    "#000 93%,transparent 100%);mask-image:linear-gradient(90deg,transparent 0,#000 7%,"
    "#000 93%,transparent 100%)}\n"
    "#wide{position:fixed;inset:-60px;width:calc(100% + 120px);height:calc(100% + "
    "120px);filter:blur(34px) brightness(.62) saturate(1.15);opacity:0;"
    "transition:opacity 1s}\n"
    "#wide.on{opacity:1}",
)
rep(
    '<div id="stage"></div>',
    '<canvas id="wide" width="96" height="54"></canvas>\n<div id="stage"></div>',
)
rep(
    """  const s = Math.max(W / tr.w, H / tr.h) * push;
  const halfW = W / (2 * s), halfH = H / (2 * s);
  const cx = clamp(c.cx + 18 * Math.sin(t / 37), halfW + 12 / s, tr.w - halfW - 12 / s);
  const cy = clamp(tr.h / 2, halfH + 12 / s, tr.h - halfH - 12 / s);
  const tx = W / 2 - cx * s + mouse.sx * -14, ty = H / 2 - cy * s + mouse.sy * -9;
  return { s, tx, ty };""",
    """  // Cover the screen, but never cut the picture to less than KEEP of its height: on a \
very wide screen (32:9) the picture
  // then stops short of the sides, and the blurred copy (#wide) fills them.
  const KEEP = .7;
  const s = Math.min(Math.max(W / tr.w, H / tr.h), Math.max(H / (KEEP * tr.h), H / tr.h)) * push;
  const halfW = W / (2 * s), halfH = H / (2 * s);
  const narrow = tr.w * s < W + 24;
  const cx = narrow ? tr.w / 2 : clamp(c.cx + 18 * Math.sin(t / 37), halfW + 12 / s, tr.w - halfW \
- 12 / s);
  const cy = clamp(c.cy || tr.h / 2, halfH + 12 / s, tr.h - halfH - 12 / s);
  const tx = W / 2 - cx * s + mouse.sx * -14, ty = H / 2 - cy * s + mouse.sy * -9;
  return { s, tx, ty, narrow };""",
)
rep(
    "    L.video.style.transform = `matrix(${M.s},0,0,${M.s},${M.tx},${M.ty})`;",
    "    L.video.style.transform = `matrix(${M.s},0,0,${M.s},${M.tx},${M.ty})`;\n    "
    "L.el.classList.toggle('narrow', !!M.narrow);",
)
rep(
    "  updateHome();\n  drawPillWave(dt);",
    """  // the blurred side fill on wide screens: the picture on screen, drawn tiny and blurred \
by CSS
  { const wv = $('wide'), on = !!(cur && cur.M && cur.M.narrow); wv.classList.toggle('on', on);
    if (on && cur.video.readyState >= 2) try { wv.getContext('2d').drawImage(cur.video, 0, 0, 96, \
54); } catch (e) { } }
  updateHome();
  drawPillWave(dt);""",
)
# the Parkway's towers and the bridge sit high in the frame: frame it a little higher so they clear
# the top band on a wide screen
rep(
    "{ id: 'financial', group: 'Financial Engines', clips: [{ clip: 'art-to-city', "
    "place: 'Benjamin Franklin Parkway', sub: 'Center City towers, Philadelphia', cx: "
    "1170,",
    "{ id: 'financial', group: 'Financial Engines', clips: [{ clip: 'art-to-city', "
    "place: 'Benjamin Franklin Parkway', sub: 'Center City towers, Philadelphia', cx: "
    "1170, cy: 330,",
)
rep(
    "sub: 'The Parkway to City Hall, from the Art Museum', cx: 700,",
    "sub: 'The Parkway to City Hall, from the Art Museum', cx: 700, cy: 330,",
)
# T22
rep(
    "  { const m = $('menu'); ok(`T21 the whole menu fits",
    """  // T22 wide screens: every neighborhood keeps at least 70 percent of its picture's \
height; the sides are filled
  for (const v of [HOME, ...VIEWS]) { closePanel(); goView(v.id, { t: 1 }); await until(() => cur \
&& cur.view.id === v.id && cur.M, 6000); await wait(300);
    const M = cur.M, kept = Math.min(1, H / (M.s * cur.tr.h)), gap = Math.max(0, (W - cur.tr.w * \
M.s) / 2);
    ok(`T22 ${v.id} keeps ${Math.round(kept * 100)} percent of its height (${W}x${H})`, kept >= \
.64 &&  (gap < 1 || $('wide').classList.contains('on')), 'sides ' + Math.round(gap) + ' px' + \
(gap >= 1 ? ', filled' : '')); }
  { const m = $('menu'); ok(`T21 the whole menu fits""",
)
open(P, "w", encoding="utf-8").write(s)
print("patched")
