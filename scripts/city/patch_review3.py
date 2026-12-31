# Review fixes, patch 3 (SPEC 1.7.0): Google News wide and centered, and the own stills behind
# Calendar, Tasks and WhatsApp. Run once.
"""Apply review fixes, patch 3, to the page. Run once."""

import re

P = "index.html"
s = open(P, encoding="utf-8").read()


def rep(old, new):
    """Replace old with new, stopping unless it is found once."""
    global s
    assert s.count(old) == 1, ("count %d: " % s.count(old)) + old[:80]
    s = s.replace(old, new)


# ---- the stills behind the three tools (C45): their own picture, darkened, drifting very slowly
rep(
    '<div id="stage"></div>\n',
    '<div id="stage"></div>\n<div id="toolbg" aria-hidden="true"><img alt=""></div>\n',
)
rep(
    ".layer{position:absolute;inset:0;opacity:0;will-change:opacity}",
    ".layer{position:absolute;inset:0;opacity:0;will-change:opacity}\n"
    "#toolbg{position:fixed;inset:0;overflow:hidden;opacity:0;transition:opacity .8s;"
    "pointer-events:none;background:#080c12}\n"
    "#toolbg.on{opacity:1}\n"
    "#toolbg img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;"
    "transform-origin:50% 50%;animation:tbdrift 80s ease-in-out infinite alternate;"
    "will-change:transform}\n"
    '#toolbg::after{content:"";position:absolute;inset:0;'
    "background:linear-gradient(180deg,rgba(8,14,22,.5),rgba(8,14,22,.34) 30%,rgba(8,14,"
    "22,.34) 70%,rgba(8,14,22,.55))}\n"
    "@keyframes tbdrift{from{transform:scale(1.08) translate3d(-1.5%,.6%,0)}"
    "to{transform:scale(1.08) translate3d(1.5%,-.6%,0)}}\n"
    "body.toolbg #labels,body.toolbg #place{opacity:0 !important;pointer-events:none !important}",
)
rep(
    "function openPanel(html, tone, tool, wide) { panel.dataset.tool = tool || '';",
    "const TOOLBG = { calendar: 1, tasks: 1, whatsapp: 1 };\n"
    "function toolBg(tool) { const on = !!TOOLBG[tool], t = $('toolbg'); if (on) { "
    "const f = '../assets/bg-' + tool + '.jpg'; const im = t.querySelector('img'); if "
    "(im.getAttribute('src') !== f) im.setAttribute('src', f); }\n"
    "  t.classList.toggle('on', on); document.body.classList.toggle('toolbg', on); }\n"
    "function openPanel(html, tone, tool, wide) { toolBg(tool); panel.dataset.tool = tool || '';",
)
rep(
    "function closePanel() { panel.classList.remove('open');",
    "function closePanel() { toolBg(''); panel.classList.remove('open');",
)

# ---- Google News (C41): wide and centered, laid out like hers (frontend\google-news-card.js)
rep(
    "function nodePanel(id) {\n  const n = NODES[id];",
    "function nodePanel(id) {\n  if (NODES[id] && NODES[id].type === 'googlenews') "
    "return newsPanel(NODES[id]);\n  const n = NODES[id];",
)
rep(
    "// A section's page: every node in it, like her own section view.",
    """// Google News, laid out like her card (frontend\\google-news-card.js, guide picture \
google-news-home.png): the Home, For you and
// Following tabs, the nine sections, then story groups: headline, source and age, three related \
headlines side by side, and
// "See more headlines & perspectives". Sample stories with made-up papers; nothing is fetched \
(SPEC C41).
const GN_CATS = ['U.S.', 'World', 'Local', 'Business', 'Technology', 'Entertainment', 'Sports', \
'Science', 'Health'];
const GN_STORIES = [
  ['Council approves a new riverside bike path after a long public hearing', 'The Daily Ledger', \
'2 hours ago', [['Metro Times', 'Path to open next spring, officials say'], ['Harbor Post', \
'Neighbors split on the plan for parking'], ['The Weekly Courier', 'What the new path means for \
commuters']]],
  ['Local library extends evening hours as visits rise across the city', 'Harbor Post', '1 hour \
ago', [['The Daily Ledger', 'Teen reading program doubles its sign-ups'], ['Metro Times', \
'Branches add quiet rooms for remote workers'], ['City Voice', 'Volunteers sought for the weekend \
book sale']]],
  ['Researchers report a small drop in energy use at data centers this year', 'Metro Times', '3 \
hours ago', [['Tech Dispatch', 'Cooling upgrades credited for most of the savings'], ['The Weekly \
Courier', 'Smaller sites still lag behind the largest'], ['The Daily Ledger', 'What the numbers \
leave out']]],
  ['Coastal towns prepare for a calm start to the sailing season', 'City Voice', '5 hours ago', \
[['Harbor Post', 'Marinas report full bookings by May'], ['Metro Times', 'Weather outlook looks \
mild through the week'], ['The Daily Ledger', 'Safety checks begin at the public docks']]]
];
const gnMark = n => `<i class="gn-mark">${n.replace(/^The /, '')[0]}</i>`;
function gnStory(g, topic) {
  return `<article class="gn-story">${topic ? `<div class="gn-topic">${topic}</div>` : ''}<a \
class="gn-head" href="#" onclick="return false">${g[0]}</a>
    <div class="gn-lead"><div class="gn-src">${gnMark(g[1])}<span class="gn-src-name">${g[1]}\
</span></div><span class="gn-time">${g[2]}</span></div>
    <ul class="gn-related">${g[3].map(r => `<li class="gn-rel"><div class="gn-src">${gnMark(r[0])}\
<span class="gn-src-name">${r[0]}</span></div><a class="gn-rel-title" href="#" onclick="return \
false">${r[1]}</a></li>`).join('')}</ul>
    <a class="gn-more" href="#" onclick="return false">See more headlines &amp; \
perspectives</a></article>`;
}
let gnTab = 'Home', gnCat = 'U.S.';
function newsPanel(n) {
  const c = TONE[n.group] || '#ee5fb7';
  const body = gnTab === 'Home' ? `<h3 class="gn-h">Top stories</h3>${GN_STORIES.map(g => \
gnStory(g)).join('')}`
    : gnTab === 'For you' ? `<h3 class="gn-h">From your topics</h3>${GN_STORIES.slice(0, \
3).map((g, i) => gnStory(g, ['Comets', 'Springfield', 'DJI'][i])).join('')}`
    : `<h3 class="gn-h">Topics &amp; sources</h3><div class="gn-follow"><b>Topics</b><span>Pilots<\
/span><span>Rockets</span><span>Comets</span><span>Falcons</span><span>DJI</span><b>Local</b><span>\
Springfield</span></div>`;
  openPanel(`<div class="grp"><i></i>Google<span class="sample">Sample</span></div><h2>${n.label}\
</h2>
    <div class="gnWrap"><div class="gn"><nav class="gn-tabs">${['Home', 'For you', \
'Following'].map(t => `<button type="button" class="gn-tab${t === gnTab ? ' on' : ''}" \
data-tab="${t}">${t}</button>`).join('')}</nav>
    <div class="gn-cats">${GN_CATS.map(t => `<button type="button" class="gn-tab${t === gnCat ? ' \
on' : ''}" data-cat="${t}">${t}</button>`).join('')}</div>
    ${body}</div><div class="note">Sample stories with made-up papers. Inside Khadijah this is \
her real Google News card; here nothing is fetched.</div></div>`, c, 'news', 'mid');
  panel.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => { gnTab = \
b.dataset.tab; newsPanel(n); }));
  panel.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => { gnCat = \
b.dataset.cat; newsPanel(n); }));
}
// A section's page: every node in it, like her own section view.""",
)
rep(
    "#panel.full{left:262px;right:28px;width:auto}",
    "#panel.full{left:262px;right:28px;width:auto}\n"
    ".gnWrap{flex:1;overflow-y:auto;scrollbar-width:thin;padding-right:4px;min-height:0}\n"
    ".gn{max-width:780px;margin:6px auto 0;padding:6px 26px 20px;border-radius:16px;"
    "background:#202124;color:#e8eaed}\n"
    ".gn-tabs,.gn-cats{display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid "
    "rgba(255,255,255,.1)}\n"
    ".gn-cats{margin-bottom:6px}\n"
    ".gn-tab{padding:12px 10px 10px;font-size:14px;color:#bdc1c6;border-bottom:3px "
    "solid transparent;margin-bottom:-1px}\n"
    ".gn-cats .gn-tab{font-size:12.5px;padding:10px 8px 8px}\n"
    ".gn-tab.on{color:#8ab4f8;border-bottom-color:#8ab4f8}\n"
    ".gn-h{font-size:24px;font-weight:300;color:#e8eaed;margin:18px 0 12px;"
    "letter-spacing:0;text-transform:none}\n"
    ".gn-story{background:#2a2b2e;border-radius:14px;padding:16px 18px;margin-bottom:12px}\n"
    ".gn-topic{font-size:11px;letter-spacing:.14em;text-transform:uppercase;"
    "color:#9aa0a6;margin-bottom:6px}\n"
    ".gn-head{display:block;font-size:20px;line-height:1.3;color:#e8eaed;text-decoration:none}\n"
    ".gn-lead{display:flex;align-items:center;gap:12px;margin-top:8px;font-size:12.5px;"
    "color:#9aa0a6}\n"
    ".gn-src{display:flex;align-items:center;gap:7px;font-size:12.5px;color:#bdc1c6}\n"
    ".gn-mark{width:16px;height:16px;border-radius:50%;background:#5f6368;color:#fff;"
    "font-style:normal;font-size:9px;display:grid;place-items:center}\n"
    ".gn-related{list-style:none;margin:14px 0 10px;padding:12px 0 0;border-top:1px "
    "solid rgba(255,255,255,.1);display:grid;grid-template-columns:repeat(3,1fr)}\n"
    ".gn-rel{padding:0 14px;border-left:1px solid rgba(255,255,255,.1);display:flex;"
    "flex-direction:column;gap:6px}\n"
    ".gn-rel:first-child{padding-left:0;border-left:0}\n"
    ".gn-rel-title{font-size:13.5px;line-height:1.35;color:#8ab4f8;text-decoration:none}\n"
    ".gn-more{display:inline-block;padding:7px 14px;border:1px solid rgba(255,255,255,"
    ".2);border-radius:999px;font-size:13px;color:#8ab4f8;text-decoration:none}\n"
    ".gn-follow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.gn-follow "
    "b{width:100%;font-size:11px;letter-spacing:.14em;text-transform:uppercase;"
    "color:#9aa0a6;margin-top:8px}.gn-follow span{padding:6px 12px;border-radius:999px;"
    "background:#2a2b2e;font-size:13px}",
)
# the reserved-lot look is gone with the lots
s = re.sub(r"\.lot(?:::after)?\{[^\n]*\n", "", s)
open(P, "w", encoding="utf-8").write(s)
print("ok")
