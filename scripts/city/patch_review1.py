# Review fixes, patch 1 (SPEC 1.7.0): no live blur, glossy glass, the card menu, panel sizes for
# the four tools. Run once.
"""Apply review fixes, patch 1, to the page. Run once."""

import re

P = "index.html"
s = open(P, encoding="utf-8").read()


def rep(old, new, count=1):
    """Replace old with new, stopping if it is missing."""
    global s
    assert s.count(old) >= 1, "missing: " + old[:70]
    s = s.replace(old, new) if count == 0 else s.replace(old, new, count)


# 1 no live blur anywhere (C43)
n0 = len(re.findall(r"(?:-webkit-)?backdrop-filter:[^;]*;", s))
s = re.sub(r"(?:-webkit-)?backdrop-filter:[^;]*;", "", s)
# 2 glossy glass: a darker tint, a bright sheen across the top edge, a fine light rim
rep(
    "--glass:rgba(16,20,28,.34); --glass2:rgba(16,20,28,.52);",
    "--glass:rgba(12,16,24,.66); --glass2:rgba(12,16,24,.78);",
)
rep(
    ".glass{background:linear-gradient(180deg,rgba(255,255,255,.09),rgba(255,255,255,"
    ".02)),var(--glass);border:1px solid var(--edge);",
    ".glass{background:linear-gradient(180deg,rgba(255,255,255,.26) 0,rgba(255,255,255,"
    ".07) 26px,rgba(255,255,255,0) 90px),var(--glass);border:1px solid rgba(255,255,255,"
    ".22);",
)
rep(
    "box-shadow:0 20px 60px rgba(0,0,0,.28),inset 0 1px 0 rgba(255,255,255,.10)}",
    "box-shadow:0 20px 60px rgba(0,0,0,.34),inset 0 1px 0 rgba(255,255,255,.34),inset 0 "
    "0 0 1px rgba(255,255,255,.05)}",
)
# 3 the card menu (C24): the nav is only a column; every entry is its own glossy card with a
# colored left edge
rep(
    '<nav id="menu" class="glass chrome" aria-label="Sections"></nav>',
    '<nav id="menu" class="chrome" aria-label="Sections"></nav>',
)
rep(
    "#menu{position:fixed;left:24px;top:22px;width:212px;display:flex;"
    "flex-direction:column;gap:1px;padding:12px 8px 10px;border-radius:18px}",
    "#menu{position:fixed;left:24px;top:18px;width:212px;display:flex;"
    "flex-direction:column;gap:6px}",
)
s = re.sub(
    r"#menu button\{position:relative;[^\n]*\n",
    "#menu button{position:relative;display:flex;flex-direction:column;"
    "justify-content:center;align-items:flex-start;gap:1px;width:100%;text-align:left;"
    "white-space:nowrap;padding:7px 12px 7px 16px;border-radius:12px;font-size:13.5px;"
    "color:var(--ink2);border:1px solid rgba(255,255,255,.2);"
    "background:linear-gradient(180deg,rgba(255,255,255,.24) 0,rgba(255,255,255,.06) "
    "12px,rgba(255,255,255,0) 40px),var(--glass);box-shadow:0 8px 22px rgba(0,0,0,.3),"
    "inset 0 1px 0 rgba(255,255,255,.3);transition:color .3s,background .3s,transform "
    '.25s;outline:0;overflow:hidden}\n#menu button::after{content:"";position:absolute;'
    "left:0;top:0;bottom:0;width:5px;background:var(--c,rgba(255,255,255,.55));"
    "box-shadow:0 0 10px var(--c,transparent)}\n#menu button b{font-weight:500;"
    "color:var(--ink)}\n#menu button small{font-size:10.5px;letter-spacing:.08em;"
    "color:var(--ink3)}\n#menu button.tool b,#menu button[data-v=home] b{display:flex;"
    "align-items:center;gap:9px}\n",
    s,
    count=1,
)
rep(
    "#menu button:hover,#menu button.hl{color:var(--ink);background:rgba(255,255,255,.07)}",
    "#menu button:hover,#menu button.hl{color:var(--ink);transform:translateX(4px);"
    "background:linear-gradient(180deg,rgba(255,255,255,.34) 0,rgba(255,255,255,.12) "
    "12px,rgba(255,255,255,.04) 40px),var(--glass2)}",
)
rep(
    "#menu button.on{color:var(--ink);background:rgba(255,255,255,.12)}",
    "#menu button.on{color:var(--ink);background:linear-gradient(180deg,rgba(255,255,"
    "255,.36) 0,rgba(255,255,255,.14) 12px,rgba(255,255,255,.06) 40px),var(--glass2);"
    "border-color:rgba(255,255,255,.4)}",
)
s = re.sub(r"#menu button\.on::before\{[^\n]*\n", "", s, count=1)
rep(
    "#menu button .n{margin-left:auto;",
    "#menu button .n{position:absolute;right:10px;top:50%;margin-top:-9px;",
)
rep(
    "#menu .sep{height:1px;background:var(--edge);margin:7px 10px;flex:none}",
    "#menu .sep{height:10px;flex:none}",
)
rep(
    "@media (max-height:940px){#menu button{padding:5px 12px}#menu{top:18px;padding-top:10px}}",
    "@media (max-width:2400px){#menu button small{display:none}#menu "
    "button{min-height:40px}}\n@media (min-width:2401px){#menu button{min-height:50px}}",
)
PL = {
    "financial": "Hilltown",
    "research": "Rivertown",
    "system": "The data center",
    "personal": "South Springfield",
    "claude": "the coast",
    "google": "Hilltown",
    "city": "Springfield",
    "drone": "the coast",
}
old_build = s[
    s.index('  m.innerHTML = \'<div class="mh">Sections</div>') : s.index(
        "  m.addEventListener('click', e => {\n    const b = e.target.closest('button');"
        " if (!b) return;"
    )
]
new_build = (
    "  const MPLACE = " + repr(PL).replace("'", '"') + ";\n"
    '  m.innerHTML = \'<button type="button" data-v="home" style="--c:rgba(255,255,'
    "255,.7)\"><b>' + ico('home') + 'Home</b><small>Springfield</small></button>' +\n"
    '    VIEWS.map(v => `<button type="button" data-v="${v.id}" '
    'style="--c:${TONE[v.group]}"><b>${v.group}</b><small>${MPLACE[v.id]}'
    "</small></button>`).join('') + '<i class=\"sep\"></i>' +\n"
    "    [['calendar', 'Calendar', 'Her month'], ['tasks', 'Tasks', 'Her list'], "
    "['whatsapp', 'WhatsApp', 'Her chats']].map(([k, t, p]) => `<button type=\"button\" "
    'class="tool" data-tool="${k}" style="--c:rgba(255,255,255,.45)"><b>${ico(k)}'
    "${t}</b><small>${p}</small></button>`).join('');\n"
)
s = s.replace(old_build, new_build)
# 4 panel sizes (C31 to C33, C41): Calendar and WhatsApp fill the screen beside the menu; Tasks and
# Google News wide and centered
rep(
    "function openPanel(html, tone, tool, wide) { panel.dataset.tool = tool || ''; "
    "panel.classList.toggle('wide', !!wide);",
    "function openPanel(html, tone, tool, wide) { panel.dataset.tool = tool || ''; "
    "panel.classList.toggle('wide', !!wide); panel.classList.toggle('full', wide === "
    "'full' || wide === true); panel.classList.toggle('mid', wide === 'mid');",
)
rep(
    "#panel.wide{width:min(1120px,calc(100vw - 300px));height:calc(100vh - 266px)}",
    "#panel.wide{height:calc(100vh - 252px);top:104px}\n#panel.full{left:262px;"
    "right:28px;width:auto}\n#panel.mid{left:262px;right:28px;width:min(1040px,"
    "calc(100vw - 290px));margin:0 auto}",
)
rep("</form>`, '#9ff0d8', 'tasks');", "</form>`, '#9ff0d8', 'tasks', 'mid');")
rep(
    "RATE = 0.8; // calmer than real time",
    "RATE = 1; // real speed: any slowing is made into the clip (SPEC C43)",
)
open(P, "w", encoding="utf-8").write(s)
print("ok, removed", n0, "blur rules")
