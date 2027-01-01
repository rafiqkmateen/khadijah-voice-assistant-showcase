// The City page script, the side panel and its tools: buildings, the sample Calendar, Tasks and WhatsApp. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- panel: buildings and tools (sample data only)
const panel = $('panel');
function closePanel() { if (typeof window.shCloseCard === 'function') window.shCloseCard(); toolBg(''); panel.classList.remove('open'); selected = null; document.body.classList.remove('panelOpen'); panel.dataset.tool = ''; menuLit(); hushCaptions(); }
const TOOLBG = { calendar: 1, tasks: 1, whatsapp: 1 };
function toolBg(tool) { if (TPL) return copyToolBg(tool); const on = !!TOOLBG[tool], t = $('toolbg'); if (on) { const f = '../assets/bg-' + tool + '.jpg'; const im = t.querySelector('img'); if (im.getAttribute('src') !== f) im.setAttribute('src', f); k2ToolBg(t, tool); }
  t.classList.toggle('on', on); document.body.classList.toggle('toolbg', on); }
// Khadijah 2's own piece (CL-363, R-PRV-31): a tool's own loop over its still, by the light of the hour, when its setup page made one
function k2ToolBg(t, tool) { const p = K2BD[tool], f = p && (grade.u >= 3 ? p.night || p.day : p.day); let v = t.querySelector('video.k2bg');
  if (!f) { if (v) v.remove(); return; }
  const src = '../k2-media/' + encodeURIComponent(f);
  if (!v) { v = document.createElement('video'); v.className = 'k2bg'; v.muted = true; v.loop = true; v.autoplay = true; v.playsInline = true; v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
    v.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover'; t.appendChild(v); }
  if (v.getAttribute('src') !== src) { v.setAttribute('src', src); const pr = v.play(); if (pr) pr.catch(() => {}); } }
// A copy made by Setup: the loop the person chose for that tool (template.js toolBg), silent, or its night clip after dark; none: plain.
// The page ships no still for it, so none is asked for.
function copyToolBg(tool) { const night = grade.u >= 3 && K2BD[tool] ? K2BD[tool].night : '', f = night || (TPL.toolBg || {})[tool], t = $('toolbg'); let v = t.querySelector('video');
  if (f) { const src = night ? '../k2-media/' + encodeURIComponent(f) : '../assets/' + encodeURIComponent(f);
    if (!v) { v = document.createElement('video'); v.muted = true; v.loop = true; v.playsInline = true; v.setAttribute('muted', ''); v.setAttribute('playsinline', ''); v.setAttribute('aria-hidden', 'true'); t.appendChild(v); }
    if (v.getAttribute('src') !== src) v.setAttribute('src', src);
    const pr = v.play(); if (pr) pr.catch(() => {}); } else if (v) v.pause();
  t.classList.toggle('on', !!f); document.body.classList.toggle('toolbg', !!TOOLBG[tool]); } // the names behind an open tool are hidden with or without a loop
function cityOpenPanel(html, tone, tool, wide) { if (typeof window.shCloseCard === 'function') window.shCloseCard(); const kept = tool && panel.classList.contains('open') && panel.dataset.tool === tool ? ['', '.body', '.waList', '.calGrid'].map(q => [q, q ? panel.querySelector(q) : panel]).filter(([, e]) => e).map(([q, e]) => [q, e.scrollTop, e.scrollLeft]) : []; toolBg(tool); panel.dataset.tool = tool || ''; panel.classList.toggle('wide', !!wide); panel.classList.toggle('full', wide === 'full' || wide === true); panel.classList.toggle('mid', wide === 'mid'); panel.style.setProperty('--c', tone || '#fff'); panel.innerHTML = `<button class="ib x" aria-label="Close" data-close><svg width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button>` + html; panel.classList.add('open'); for (const [q, top, left] of kept) { const e = q ? panel.querySelector(q) : panel; if (e) { e.scrollTop = top; e.scrollLeft = left; } } // drawn again: it stays where it was scrolled to
  document.body.classList.add('panelOpen'); if (tool) menuSeen(tool); menuLit(); hushCaptions(); }
function nodePanel(id) {
  if (NODES[id] && NODES[id].type === 'googlenews') return newsPanel(NODES[id]);
  const n = NODES[id]; const view = VIEW_OF_GROUP(n.group); const c = TONE[n.group] || '#fff';
  // "Also in this neighborhood" (SPEC C37): the other cards of the same section, each opening its own card
  const others = view ? nodesOfView(view).filter(m => m.id !== id && m.type !== 'tbu') : [];
  const chips = others.map(m => `<button data-node="${m.id}" data-open style="--c:${TONE[m.group] || '#888'}"><i></i>${m.label}</button>`).join('');
  let extra = '';
  // (the package's sample cards list no pictures of the owner's)
  const title = n.type === 'tbu' ? 'Reserved lot' : n.label;
  const body = n.type === 'tbu' ? 'Open ground kept for a building that is not made yet. Twelve lots wait here beside the Drone quarter.' : n.excerpt;
  cityOpenPanel(`<div class="grp"><i></i>${n.type === 'tbu' ? 'Drone Ops &amp; Editing · to be built' : n.group}</div><h2>${title}</h2><div class="where">${view ? k2Place(view, clipFor(view, grade.u)) : ''}</div>
    <div class="body"><p>${body}</p>${extra}${chips ? `<h3>Also in this neighborhood</h3><div class="links">${chips}</div>` : ''}
    <div class="note">Prototype card. Inside the app this click opens your real ${title} card.</div></div>`, c);
}
// Google News, laid out like her card (frontend\google-news-card.js, guide picture google-news-home.png): the Home, For you and
// Following tabs, the nine sections, then story groups: headline, source and age, three related headlines side by side, and
// "See more headlines & perspectives". Sample stories with made-up papers; nothing is fetched (SPEC C41).
const GN_CATS = ['U.S.', 'World', 'Local', 'Business', 'Technology', 'Entertainment', 'Sports', 'Science', 'Health'];
const GN_STORIES = [
  ['Council approves a new riverside bike path after a long public hearing', 'The Daily Ledger', '2 hours ago', [['Metro Times', 'Path to open next spring, officials say'], ['Harbor Post', 'Neighbors split on the plan for parking'], ['The Weekly Courier', 'What the new path means for commuters']]],
  ['Local library extends evening hours as visits rise across the city', 'Harbor Post', '1 hour ago', [['The Daily Ledger', 'Teen reading program doubles its sign-ups'], ['Metro Times', 'Branches add quiet rooms for remote workers'], ['City Voice', 'Volunteers sought for the weekend book sale']]],
  ['Researchers report a small drop in energy use at data centers this year', 'Metro Times', '3 hours ago', [['Tech Dispatch', 'Cooling upgrades credited for most of the savings'], ['The Weekly Courier', 'Smaller sites still lag behind the largest'], ['The Daily Ledger', 'What the numbers leave out']]],
  ['Coastal towns prepare for a calm start to the sailing season', 'City Voice', '5 hours ago', [['Harbor Post', 'Marinas report full bookings by May'], ['Metro Times', 'Weather outlook looks mild through the week'], ['The Daily Ledger', 'Safety checks begin at the public docks']]]
];
const cityGnMark = n => `<i class="gn-mark">${n.replace(/^The /, '')[0]}</i>`;
function cityGnStory(g, topic) {
  return `<article class="gn-story">${topic ? `<div class="gn-topic">${topic}</div>` : ''}<a class="gn-head" href="#" data-noop>${g[0]}</a>
    <div class="gn-lead"><div class="gn-src">${cityGnMark(g[1])}<span class="gn-src-name">${g[1]}</span></div><span class="gn-time">${g[2]}</span></div>
    <ul class="gn-related">${g[3].map(r => `<li class="gn-rel"><div class="gn-src">${cityGnMark(r[0])}<span class="gn-src-name">${r[0]}</span></div><a class="gn-rel-title" href="#" data-noop>${r[1]}</a></li>`).join('')}</ul>
    <a class="gn-more" href="#" data-noop>See more headlines &amp; perspectives</a></article>`;
}
let cityGnTab = 'Home', gnCat = 'U.S.';
function newsPanel(n) {
  const c = TONE[n.group] || '#ee5fb7';
  const body = cityGnTab === 'Home' ? `<h3 class="gn-h">Top stories</h3>${GN_STORIES.map(g => cityGnStory(g)).join('')}`
    : cityGnTab === 'For you' ? `<h3 class="gn-h">From your topics</h3>${GN_STORIES.slice(0, 3).map((g, i) => cityGnStory(g, ['Your team', 'Local news', 'DJI'][i])).join('')}`
    : `<h3 class="gn-h">Topics &amp; sources</h3><div class="gn-follow"><b>Topics</b><span>Your teams</span><span>DJI</span><b>Local</b><span>Your city</span></div>`;
  cityOpenPanel(`<div class="grp"><i></i>Google<span class="sample">Sample</span></div><h2>${n.label}</h2>
    <div class="gnWrap"><div class="gn"><nav class="gn-tabs">${['Home', 'For you', 'Following'].map(t => `<button type="button" class="gn-tab${t === cityGnTab ? ' on' : ''}" data-tab="${t}">${t}</button>`).join('')}</nav>
    <div class="gn-cats">${GN_CATS.map(t => `<button type="button" class="gn-tab${t === gnCat ? ' on' : ''}" data-cat="${t}">${t}</button>`).join('')}</div>
    ${body}</div><div class="note">Sample stories with made-up papers. Inside the app this is your real Google News card; here nothing is fetched.</div></div>`, c, 'news', 'mid');
  panel.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => { cityGnTab = b.dataset.tab; newsPanel(n); }));
  panel.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => { gnCat = b.dataset.cat; newsPanel(n); }));
}
// A section's page: every node in it, like her own section view. A click on one opens its card.
function sectionPanel(viewId) {
  const view = VIEW_OF(viewId); const c = TONE[view.group] || '#fff';
  const nodes = nodesOfView(view).filter(n => n.type !== 'tbu');
  const lots = nodesOfView(view).filter(n => n.type === 'tbu').length;
  const tiles = nodes.map(n => `<button class="tile" data-node="${n.id}" style="--c:${c}" data-open><i></i><div><b>${n.label}</b><span>${n.excerpt}</span></div></button>`).join('')
    + (lots ? `<button class="tile" data-node="tbu-2" style="--c:${TONE.TBU}" data-open><i></i><div><b>${lots} reserved lots</b><span>Open ground kept for what comes next.</span></div></button>` : '');
  const place = k2Place(view, clipFor(view, grade.u)), only = nodes.length + (lots ? 1 : 0) === 1; // the place is named only when it is not the heading again
  cityOpenPanel(`<div class="grp"><i></i>Section</div><h2>${view.group}</h2><div class="where">${place === view.group ? '' : place + ' · '}${nodes.length} ${nodes.length === 1 ? 'card' : 'cards'}</div>
    <div class="body"><div class="tiles">${tiles || (TPL ? '<div class="empty">Nothing here yet.</div>' : '')}</div><div class="note">${hostNode() ? (only ? 'Click it to open its card.' : TPL ? 'Each one opens its card.' : 'Each one opens its real card.') : `Prototype section page. Inside the app this opens your real ${view.group} section.`}</div></div>`, c);
  panel.dataset.section = viewId;
}
// Tools: Calendar, Tasks and WhatsApp, laid out like her real screens (SPEC C31 to C33; her frontend\tasks-agenda.js and
// frontend\whatsapp-card.js). Sample data only: nothing is saved, nothing is sent.
const hhmm = s => String(s).replace(':', ''); // her rule: four digits, no colon (1830)
const pad2 = n => String(n).padStart(2, '0');
const dkey = d => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nowHHMM = () => { const d = new Date(); return pad2(d.getHours()) + pad2(d.getMinutes()); };
// the package: the clock chosen at setup (window.CITY_TEMPLATE.hour24 false: 12-hour with AM or PM). Calendar times are
// still kept, sorted, compared and saved as four digits (1430); only what is shown and what is typed change. Otherwise
// military time, as before.
const calTwelve = () => !!((window.CITY_TEMPLATE || window.CITY_SETUP || {}).hour24 === false);
const tmShow = t => { if (!calTwelve() || !/^\d{4}$/.test(String(t))) return t; const h = +t.slice(0, 2) % 24; return (h % 12 || 12) + ':' + t.slice(2) + (h < 12 ? ' AM' : ' PM'); };
// A typed time to four digits: "2:30 pm", "230pm", "2 PM", "2:30 p.m." (1 to 12 with AM or PM), or military "1430" / "14:30".
// Without AM or PM it must be four digits once a colon is taken out, as before: "230" or "2:30" alone is refused, never
// guessed. Anything else comes back as typed, so the form's own check refuses it.
const tmParse = s => { const v = String(s).toLowerCase().replace(/[\s.]/g, ''), m = /^(\d{1,2}):?(\d{2})?([ap])m?$/.exec(v);
  if (m) { const h = +m[1], mm = m[2] || '00'; return h < 1 || h > 12 || +mm > 59 ? String(s) : pad2(h % 12 + (m[3] === 'p' ? 12 : 0)) + mm; }
  const d = v.replace(':', ''); return /^\d{4}$/.test(d) && /^\d{1,2}:?\d{2}$/.test(v) ? d : String(s); };
const tmIn = s => (calTwelve() ? tmParse(s) : s); // the 24-hour form takes exactly what it took before
const DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const dayOf = k => { const p = k.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); };
const ICO_PEN = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/></svg>';
const ICO_X = '<svg width="14" height="14" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';

// ---------------------------------------------------------------- Calendar (C32): her month grid, the list beside it, the form
let CAL_EV = (() => {
  const T = new Date();
  const at = (off, t0, t1, title, where) => { const d = new Date(T.getFullYear(), T.getMonth(), T.getDate() + off); return { date: dkey(d), end: dkey(d), t0, t1, title, where }; };
  return [
    at(0, '0830', '0900', 'Morning walk, river trail', 'Riverside path'), at(0, '1000', '1045', 'Khadijah review', 'Home office'),
    at(0, '1300', '1400', 'Lunch with Sam', 'The market'), at(0, '1630', '1700', 'Call, the landlord', 'Video call'),
    at(0, '2015', '2330', 'Team game', 'On TV'), at(1, '0900', '0930', 'Dentist', 'Town square'), at(2, '', '', 'Drone registration due', ''),
    at(2, '1400', '1500', 'Flight planning, Punta Canoa', 'Mission Planner'), at(3, '1100', '1130', 'Haircut', 'South Street'),
    at(4, '1930', '2200', 'Team game', 'On TV'), at(5, '0630', '0900', 'Shoot the river at dawn', 'Riverside path'), at(6, '', '', 'Pay the rent', ''),
    at(-1, '1800', '1900', 'Gym', 'Home'), at(-3, '1200', '1300', 'Lunch with Dave', 'Center City'), at(-6, '0900', '1000', 'Back up the August footage', 'Home office'),
    at(9, '0700', '1300', 'Flight out', 'Airport'), at(12, '1900', '2100', 'Dinner out', 'Old town'), at(15, '', '', 'Independence festival', 'Downtown'),
    at(20, '1000', '1100', 'Car service', 'Harbor'), at(-10, '1900', '2200', 'Team game', 'On TV'), at(25, '1500', '1600', 'Call, accountant', 'Phone'),
    at(-14, '', '', 'Passport photos', '')
  ].map((e, i) => ({ id: 'e' + i, ...e }));
})();
let calSeq = CAL_EV.length;
var calLive = null; // her live calendar (frontend/city/bridge-calendar.js) while attached; null = the sample events above
// The calendar bridge is attached but her server has not answered yet: no sample event is shown as hers (the bridge empties CAL_EV
// as it attaches), the card says it is reading, and nothing can be added until her calendar is there (audit fix 2026-11-15).
const calWaiting = () => !calLive && !!(window.CityBridge && CityBridge.calendar && typeof CityBridge.calendar.waiting === 'function' && CityBridge.calendar.waiting());
const CAL_READING = 'Reading your calendar. Your events show here as soon as the server answers.';
// What to say in place of the events of a month her calendar has not brought yet ('' once it was read, and for the sample); with no
// month given, of "Coming up", which goes by this month and the next. The bridge knows which it is (its state()).
const calMissing = (y, m) => { const c = window.CityBridge && CityBridge.calendar, s = c && typeof c.state === 'function' ? c.state(y, m) : 'read';
  return s === 'reading' ? CAL_READING : s === 'failed' ? c.NOT_LOADED : ''; };
const calState = { y: new Date().getFullYear(), m: new Date().getMonth(), pick: null, form: null, armed: false, updated: nowHHMM() }; // form.vals and base: see calKeep; form.brief: see calBrief
const evSort = (a, b) => (a.date + (a.t0 || '0000')).localeCompare(b.date + (b.t0 || '0000'));
const evPast = e => { const k = dkey(new Date()); return e.end < k || (e.end === k && e.t1 && e.t1 < nowHHMM()); };
const evOn = k => CAL_EV.filter(e => e.date <= k && e.end >= k).sort(evSort);
// today's timed events as [start, end, title, where] (Today band); kept under the old name
const calToday = () => evOn(dkey(new Date())).filter(e => e.t0).map(e => [e.t0, e.t1, e.title, e.where]);
function calGoto(delta) { const d = new Date(calState.y, calState.m + delta, 1); calState.y = d.getFullYear(); calState.m = d.getMonth(); calState.pick = null; calPanel(); }
const calRow = (e, withDay) => `<button type="button" class="row ev${evPast(e) ? ' past' : ''}" data-ev="${e.id}">${calRowIn(e, withDay)}</button>`;
function calRowIn(e, withDay) { // what stands in the row of an event: its time, title and place
  const day = dayOf(e.date);
  return `<div class="tm"${calTwelve() ? ' style="width:70px"' : ''}>${tmShow(e.t0) || 'All'}<small>${e.t0 ? tmShow(e.t1 === '2400' ? '0000' : e.t1) : 'day'}</small></div><div class="bar2" style="--c:#9fd0ff"></div><div class="tx">${esc(e.title)}<small>${[e.where && esc(e.where), withDay ? ((window.CityBridge && CityBridge.cards && CityBridge.cards.dateText && CityBridge.cards.dateText(day, 'short')) || DOW[day.getDay()] + ' ' + day.getDate() + ' ' + day.toLocaleString('en-US', { month: 'short' })) : ''].filter(Boolean).join(' · ')}</small></div>`; // hookup-D
}
// The list of a day; a form that is not to be lost waits behind it (form.behind), until the day is left
const calBehind = f => !!f.behind && f.behind === calState.pick;
function calList(day) {
  const f = calState.form, v = calKeep(); // kept: words not saved, a red line, or a new event sent once
  if (v && (v.typed || v.err || (!f.id && v.title))) f.behind = day; else calState.form = null;
  calState.pick = day; calPanel();
}
// "Brief me", on a saved event: her server's short text on it takes the place of the form, whose words are kept (calKeep). form.brief is
// one press: { got: its answer (brief in bridge-calendar.js), null while it is awaited }. A redraw draws it again and asks nothing.
function calAskBrief() {
  const p = calState.form.brief = { got: null };
  calPanel();
  calLive.brief(calState.form.id).then(got => { p.got = got; // of a brief put away since, or asked again, nothing is drawn; under another card it waits
    if (calState.form && calState.form.brief === p && panel.classList.contains('open') && panel.dataset.tool === 'calendar') calPanel(); });
}
function calBrief(got) {
  const line = (cls, text) => `<div class="${cls}">${esc(text)}</div>`;
  const sent = () => { const rows = [...got.notes.map(t => ['Note', t]), ...got.tasks.map(t => ['Task', t])];
    return line('also', rows.length ? 'Also sent to the AI:' : 'No matching notes or tasks.') + rows.map(([kind, t]) => `<div class="row sent">${line('kind', kind)}${line('tx', t)}</div>`).join(''); };
  const body = !got ? line('empty card-loading', 'Reading...') : !got.event ? line('empty', got.note)
    : `<div class="row">${calRowIn(got.event, true)}</div>${got.text ? line('text', got.text) : line('empty', got.note)}${got.sent ? sent() : ''}${got.text ? line('end', 'From the saved event. Written by an AI: check the details.') : ''}`;
  return `<div class="calBrief"><div class="ch">Brief<button type="button" class="lnk" data-a="brief-back">Back</button></div>${body}</div>`;
}
// Under the events of a day: why those on no calendar of the owner's own have no brief. While Google is away the own ones cannot be changed
// either, but keep their id (herId).
function calNoBrief(list) {
  const other = calLive ? list.filter(e => !e.herId) : [];
  return (other.some(e => e.link) ? '<div class="empty">Events from a read-only link show only their title and time, so there is no brief.</div>' : '')
    + (other.some(e => !e.link) ? '<div class="empty">Events on read-only calendars have no brief.</div>' : '');
}
function calSide() {
  const f = calState.form;
  if (f && !calBehind(f)) {
    if (f.brief) return calBrief(f.brief.got);
    const e = f.id ? (f.ev = CAL_EV.find(x => x.id === f.id) || f.ev) : null; // f.ev: still known once a refresh has taken it off the list
    const v = Object.assign({}, e || { title: '', date: f.date, end: f.date, t0: '', t1: '', where: '', notes: '' });
    let allDay = e ? !e.t0 : false;
    let t0 = e ? e.t0 : (f.date === dkey(new Date()) ? pad2(Math.min(new Date().getHours() + 1, 22)) + '00' : '0900');
    let t1 = e ? e.t1 : pad2(+t0.slice(0, 2) + 1) + '00';
    if (f.vals) { const k = f.vals; v.title = k.title; v.date = k.d0; v.end = k.d1; v.where = k.where; v.notes = k.notes; allDay = k.allday; t0 = k.t0; t1 = k.t1; } // kept across a redraw
    if (!f.vals && e && e.t0 && t1 === '2400') { t1 = '0000'; const nx = dayOf(v.end); nx.setDate(nx.getDate() + 1); v.end = dkey(nx); } // hookup-D an end at midnight shows as 0000 on the next day, as her form does
    return `<form class="calForm" novalidate data-key="${f.id || 'new:' + f.date}"><div class="top"><div class="ch">${e ? 'Change event' : 'New event'}</div>${calLive && e && !e.ro ? '<button type="button" class="lnk" data-a="brief">Brief me</button>' : ''}</div>
      <label>Title<input name="title" maxlength="200" value="${esc(v.title)}"></label>
      <label class="ck"><input type="checkbox" name="allday" ${allDay ? 'checked' : ''}>All day</label>
      <div class="two"${calTwelve() ? ' style="grid-template-columns:1fr 104px"' : ''}><label>Starts<input type="date" name="d0" value="${v.date}"></label><label class="tt">Time<input name="t0" inputmode="${calTwelve() ? 'text' : 'numeric'}" maxlength="${calTwelve() ? 10 : 4}" placeholder="${calTwelve() ? '9:00 AM' : '0900'}" value="${tmShow(t0)}" ${allDay ? 'disabled' : ''}></label></div>
      <div class="two"${calTwelve() ? ' style="grid-template-columns:1fr 104px"' : ''}><label>Ends<input type="date" name="d1" value="${v.end}"></label><label class="tt">Time<input name="t1" inputmode="${calTwelve() ? 'text' : 'numeric'}" maxlength="${calTwelve() ? 10 : 4}" placeholder="${calTwelve() ? '10:00 AM' : '1000'}" value="${tmShow(t1)}" ${allDay ? 'disabled' : ''}></label></div>
      <label>Place<input name="where" maxlength="200" value="${esc(v.where || '')}"></label>
      <label>Notes<textarea name="notes" rows="2" maxlength="2000">${esc(v.notes || '')}</textarea></label>
      ${e && e.rep ? '<div class="where">This event repeats. A change or delete here is for this one day only.</div>' : ''}<div class="err" role="alert"></div>
      <div class="acts"><button type="submit" class="pri">Save</button><button type="button" data-a="cancel">Cancel</button>${e ? `<button type="button" class="del" data-a="delete">${'Delete'}</button>` : ''}</div></form>`;
  }
  if (calState.pick) {
    const d = dayOf(calState.pick), list = evOn(calState.pick);
    return `<div class="ch">${(window.CityBridge && CityBridge.cards && CityBridge.cards.dateText && CityBridge.cards.dateText(d, 'day')) || `${DOW[d.getDay()]} ${d.getDate()} ${d.toLocaleString('en-US', { month: 'long' })}`}<button type="button" class="lnk" data-a="close-day">Back</button></div>${list.map(e => calRow(e, false)).join('') || '<div class="empty">Nothing on this day.</div>'}${calNoBrief(list)}${calLive && !calLive.canAddOn(calState.pick) ? '' : `<button type="button" class="addEv" data-a="new" data-day="${calState.pick}">New event on this day</button>`}`; // hookup-D the day heading in the laptop's date order
  }
  const k = dkey(new Date()), soon = CAL_EV.filter(e => e.end >= k && !evPast(e)).sort(evSort).slice(0, 7), none = calMissing() || (soon.length ? '' : 'Nothing coming up.');
  return `<div class="ch">Coming up</div>${soon.map(e => calRow(e, true)).join('')}${none && `<div class="empty">${none}</div>`}`;
}
// What stands in a form, and the same as one text, to compare. calState.base is that text of what the open form was drawn with or,
// after a Save, of what was sent: a form whose words are no longer that has been changed since (vals.typed).
const calRead = f => ({ title: f.title.value, allday: f.allday.checked, d0: f.d0.value, t0: f.t0.value, d1: f.d1.value, t1: f.t1.value, where: f.where.value, notes: f.notes.value });
function calWords(v) { return JSON.stringify([v.title, v.allday, v.d0, v.t0, v.d1, v.t1, v.where, v.notes]); }
const calFormKey = o => o.id || 'new:' + o.date; // which form is open: the form's data-key
// Puts what stands in the open form, its red line too, on calState.form.vals, so that it outlives a redraw and a closed card.
function calKeep() {
  const o = calState.form, f = panel.querySelector('.calForm');
  if (o && f && f.dataset.key === calFormKey(o)) { const v = calRead(f); o.vals = Object.assign(v, { err: f.querySelector('.err').textContent, typed: calWords(v) !== calState.base }); }
  return o && o.vals;
}
function calPanel() {
  calKeep(); { const o = calState.form; if (o && !o.vals && calLive) o.vals = calLive.words(calFormKey(o)); } // words of a change on its way, or refused
  calState.armed = false; clearTimeout(calState.armT);
  const { y, m } = calState, now = new Date(), here = y === now.getFullYear() && m === now.getMonth();
  const month = new Date(y, m, 1).toLocaleString('en-US', { month: 'long', year: 'numeric' });
  cityOpenPanel(`<div class="grp" style="--c:#9fd0ff"><i></i>Calendar${calLive ? '' : '<span class="sample">Sample</span>'}</div>
    <div class="calTop"><button type="button" class="cs" data-a="prev" aria-label="Previous month">‹</button><h2>${month}</h2><button type="button" class="cs tb" data-a="today" ${here ? 'disabled' : ''}>Today</button><button type="button" class="cs" data-a="next" aria-label="Next month">›</button>
      <span class="gap"></span><button type="button" class="cs tb" data-a="refresh">Refresh</button></div>
    <div class="where">${calCount(y, m)}</div>
    <div class="body calWrap"><div class="calGrid" data-month="${y}-${m}" style="grid-template-rows:auto repeat(${Math.ceil((new Date(y, m, 1).getDay() + new Date(y, m + 1, 0).getDate()) / 7)},1fr)">${calDays(y, m)}</div><div class="calSide">${calSide()}</div></div>
    <div class="note">${calLive ? esc(calLive.note) : 'Sample events. Inside the app this is your real Google Calendar; here nothing is saved.'}</div>`, '#9fd0ff', 'calendar', true);
  calWire();
  const at = JSON.stringify([calState.pick, calState.form && (calState.form.id || calState.form.date)]); // a day or a form just opened comes into view where it stands under the month
  if (at !== calState.at && (calState.pick || calState.form)) panel.querySelector('.calSide').scrollIntoView({ block: 'nearest', inline: 'nearest' });
  calState.at = at;
  if (calLive) calLive.want(y, m);
  const wait = calWaiting(); if (wait) { const sb = panel.querySelector('.grp .sample'); if (sb) sb.remove(); CityBridge.calendar.readNow(); } // read at once, not on the next minute; the heading says it is being read, or could not be
  calFoot(wait ? '' : panel.querySelector('.note').textContent);
}
// The foot. With nothing to say it keeps its place, so nothing moves when the calendar comes in.
function calFoot(text) { const nt = panel.querySelector('.note'); nt.textContent = text || '\u00a0'; nt.style.visibility = text ? '' : 'hidden'; }
// the days of a month, and the line above them
function calDays(y, m) {
  const first = new Date(y, m, 1).getDay(), days = new Date(y, m + 1, 0).getDate(), tk = dkey(new Date());
  let cells = DOW.map(d => `<div class="dow">${d[0]}</div>`).join('') + '<div class="cd blank"></div>'.repeat(first);
  for (let d = 1; d <= days; d++) {
    const k = dkey(new Date(y, m, d)), evs = evOn(k), left = evs.filter(e => !evPast(e)), shown = evs.length > 2 ? [(k === tk && left.find(e => e.t0)) || left[0] || evs[0]] : evs; // a busy day: the next one not over yet, today a timed one before an all-day one; all over: the first
    cells += `<div class="cd${k === tk ? ' today' : ''}${calState.pick === k ? ' picked' : ''}" data-day="${k}"><button type="button" class="cn" data-a="new" data-day="${k}" aria-label="New event on ${k}">${d}</button>`
      + shown.map(e => `<button type="button" class="cc${evPast(e) ? ' past' : ''}" data-ev="${e.id}" title="${esc(e.title)}">${e.t0 ? `<b>${tmShow(e.t0)}</b>` : ''}${esc(e.title)}</button>`).join('')
      + (evs.length > shown.length ? `<button type="button" class="cc more" data-a="day" data-day="${k}">+${evs.length - shown.length} more</button>` : '') + '</div>';
  }
  return cells;
}
function calCount(y, m) {
  const count = CAL_EV.filter(e => e.date.startsWith(`${y}-${pad2(m + 1)}`)).length;
  return calMissing(y, m) || `${count} ${count === 1 ? 'event' : 'events'} this month · updated ${tmShow((calLive && calLive.timeOf(y, m)) || calState.updated)}`;
}
// Draws those two and the foot again and nothing else, for a change that comes in while a form is open: the form, the cursor in it, its
// red line and a half-pressed Delete are not touched. The month is the one in the heading: calState can be past midnight, in the next one.
function calMonth() {
  const g = panel.querySelector('.calGrid'), [y, m] = g.dataset.month.split('-').map(Number);
  g.innerHTML = calDays(y, m); panel.querySelector('.where').textContent = calCount(y, m); calFoot(calLive.noteOf(y, m));
}
// the first press on Delete: for three seconds one more press deletes
function calArm(b) { calState.armed = true; b.textContent = 'Press again to delete'; clearTimeout(calState.armT); calState.armT = setTimeout(() => { calState.armed = false; if (b.isConnected) b.textContent = 'Delete'; }, 3000); }
function calWire() {
  panel.querySelector('.calTop').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.a === 'prev') calGoto(-1); else if (b.dataset.a === 'next') calGoto(1);
    else if (b.dataset.a === 'today') { const n = new Date(); calState.y = n.getFullYear(); calState.m = n.getMonth(); calState.pick = null; calPanel(); }
    else if (b.dataset.a === 'refresh') { if (calLive) return calLive.refresh(b); calState.updated = nowHHMM(); calPanel(); } });
  panel.querySelector('.calWrap').addEventListener('click', e => {
    if (calWaiting()) return; // her calendar is not read yet: nothing to open, nothing to add
    const b = e.target.closest('button'), cell = e.target.closest('.cd[data-day]');
    if (calState.form && calState.form.brief && (b || cell)) { // Back, an event or a day: the brief is put away first, as all that follows goes by the form
      if (e.detail > 1) return; // the second click of a double click on "Brief me", which stood where Back is
      calState.form.brief = null; calPanel();
      if (b && b.dataset.a === 'brief-back') return;
    }
    if (b && b.dataset.a === 'brief') { if (e.detail < 2) calAskBrief(); return; } // nor does a double click on Back ask again
    if (b && b.dataset.ev && !CAL_EV.some(x => x.id === b.dataset.ev)) return calPanel(); // gone from the list since the card was drawn: no form for it, an open one stays
    if (b ? b.dataset.ev || b.dataset.a === 'new' : cell && !e.target.closest('.calForm')) { // it shows a list or another form: no words are lost by it
      const f = calState.form, v = calKeep(), ev = b && CAL_EV.find(x => x.id === b.dataset.ev), day = cell ? cell.dataset.day : b.dataset.day || calState.pick || ev.date;
      const own = v && (ev ? ev.id === f.id : !f.id && (day === f.date || day === v.d0)), shut = calLive && (ev ? ev.ro : !calLive.canAddOn(day));
      if (v && !own && shut) { if (ev || (b && evOn(day).length)) calList(day); return; }
      if (v && (v.typed || (v.err && v.title))) { // back to the form, which says why if the click was not on its own event or day
        if (calBehind(f)) calState.pick = null;
        calPanel(); if (!own) { const h = panel.querySelector('.calForm .ch'); h.textContent = 'Not saved: Save or Cancel'; h.style.color = '#ff9a9a'; }
        return;
      }
    }
    if (b && b.dataset.ev && calLive && CAL_EV.some(x => x.id === b.dataset.ev && x.ro)) { calState.pick = cell ? cell.dataset.day : calState.pick || CAL_EV.find(x => x.id === b.dataset.ev).date; calState.form = null; return calPanel(); }
    if (b && b.dataset.ev) { calState.form = { id: b.dataset.ev }; calState.armed = false; return calPanel(); }
    if (b && b.dataset.a === 'day') return calList(b.dataset.day);
    { const f = calState.form, k = (b || cell || panel).dataset.day; if (f && calBehind(f) && !f.id && (k === f.date || k === f.vals.d0)) { calState.pick = null; return calPanel(); } } // its own day, or the one in its Starts: back to it
    if (b && b.dataset.a === 'new' && calLive && !calLive.canAddOn(b.dataset.day)) { if (evOn(b.dataset.day).length) { calState.pick = b.dataset.day; calState.form = null; calPanel(); } return; }
    if (b && b.dataset.a === 'new') { calState.form = { id: null, date: b.dataset.day }; return calPanel(); }
    if (b && b.dataset.a === 'close-day') { calState.pick = null; return calPanel(); }
    if (b && b.dataset.a === 'cancel') { // the second click of a double click puts no second form away
      if (e.detail > 1) return;
      const f = calState.form; calState.form = null; calPanel(); if (calLive) calLive.back(calFormKey(f)); return; // refused words that waited behind it
    }
    if (b && b.dataset.a === 'delete') {
      if (!calState.armed) return calArm(b);
      if (calLive) return calLive.remove(calState.form.id, b);
      CAL_EV = CAL_EV.filter(x => x.id !== calState.form.id); calState.form = null; calState.armed = false; menuChanged('calendar'); return calPanel();
    }
    if (!b && cell && !e.target.closest('.calForm') && !(calLive && !calLive.canAddOn(cell.dataset.day))) { calState.form = { id: null, date: cell.dataset.day }; calPanel(); }
  });
  const f = panel.querySelector('.calForm'); if (!f) return;
  { const v = calState.form.vals; if (v && v.err) f.querySelector('.err').textContent = v.err; if (!v || !v.typed) calState.base = calWords(calRead(f)); }
  for (const t of ['input', 'change']) f.addEventListener(t, calKeep); // so that the words are kept when another card takes this one's place
  const ad = f.allday, sync = () => { f.t0.disabled = f.t1.disabled = ad.checked; };
  ad.addEventListener('change', sync);
  f.d0.addEventListener('change', () => { if (!f.d1.value || f.d1.value < f.d0.value) f.d1.value = f.d0.value; });
  const twelve = calTwelve(); // the package: a 12-hour box takes "2:30 pm", "230pm" or "1430"
  for (const t of [f.t0, f.t1]) t.addEventListener('input', () => { t.value = twelve ? t.value.replace(/[^0-9: .apmAPM]/g, '').slice(0, 10) : t.value.replace(/\D/g, '').slice(0, 4); });
  f.t0.addEventListener('change', () => { const v = tmIn(f.t0.value); if (!/^\d{4}$/.test(v) || f.d1.value !== f.d0.value || tmIn(f.t1.value) > v) return; const h = +v.slice(0, 2); f.t1.value = tmShow(h >= 23 ? '2359' : pad2(h + 1) + v.slice(2)); });
  f.addEventListener('submit', e => { e.preventDefault();
    const okT = s => /^([01]\d|2[0-3])[0-5]\d$/.test(s), err = f.querySelector('.err');
    const title = f.title.value.trim(), all = ad.checked, d0 = f.d0.value, d1 = f.d1.value || d0, t0 = all ? '' : tmIn(f.t0.value), t1 = all ? '' : tmIn(f.t1.value);
    if (!title) return err.textContent = 'Give the event a title.';
    if (!d0) return err.textContent = 'Pick a start date.';
    if (!all && (!okT(t0) || !(okT(t1) || t1 === '2400'))) return err.textContent = twelve ? 'Write a time like 9:30 AM, 6:45 pm or 1845.' : 'Times are four digits, for example 0930 or 1845.';
    if (d1 < d0 || (d1 === d0 && !all && t1 <= t0)) return err.textContent = 'The end must come after the start.';
    const rec = { title, date: d0, end: d1, t0, t1, where: f.where.value.trim(), notes: f.notes.value };
    if (calLive) return calLive.save(calState.form.id, rec, f);
    if (calState.form.id) Object.assign(CAL_EV.find(x => x.id === calState.form.id), rec); else CAL_EV.push({ id: 'e' + calSeq++, ...rec });
    calState.form = null; menuChanged('calendar'); calPanel(); if (cur && cur.view.home) buildToday(); });
  setTimeout(() => f.isConnected && f.title.focus(), 0);
}

// ---------------------------------------------------------------- Tasks (C33): her small list, this week's events, pencil, Undo
let TASKS = [['Renew car registration', false], ['Back up the August footage', true], ['Pick a colour grade for the river footage', false], ['Book the flight', false]];
const TASK_MAX = 400; // her limit (R-TSK-03)
let taskUndo = null; // { text, index, timer } while the Undo bar shows
const tasksReal = () => !!(window.CityBridge && CityBridge.tasks && CityBridge.tasks.isLive()); // her Tasks.md while the tasks bridge is attached
function weekEvents() {
  const t = new Date(), a = dkey(t), b = dkey(new Date(t.getFullYear(), t.getMonth(), t.getDate() + 6));
  return CAL_EV.filter(e => e.date >= a && e.date <= b && !evPast(e)).sort(evSort).slice(0, 6); // hers: up to six in the next seven days
}
// What the Tasks card says of her calendar, and the two counts: "Tasks (4)" is one task and three events. Drawn with the card, and by
// itself when the calendar has news (bridge-calendar.js), so that a task being typed or changed is not touched.
function tasksWeek() {
  const reading = calWaiting(), evs = reading ? [] : weekEvents(), open = TASKS.filter(t => !t[1]).length; // not read yet: no sample event is shown as hers
  const row = html => `<div class="row tkev"><span class="calm">${ico('calendar')}</span><div class="tx">${html}</div></div>`;
  panel.querySelector('h2').textContent = `Tasks (${open + evs.length})`;
  panel.querySelector('.where').textContent = `${open} open · ${evs.length} coming in the next seven days`;
  panel.querySelector('.tkWeek').innerHTML = reading ? row(calMissing()) : evs.map(e => row(`${DOW[dayOf(e.date).getDay()]} ${tmShow(e.t0) || 'all day'} · ${esc(e.title)}${e.where ? `<small>${esc(e.where)}</small>` : ''}`)).join(''); // hookup-D a failed read says so
}
function tasksPanel(focus) {
  const open = TASKS.map((t, i) => [t, i]).filter(([t]) => !t[1]);
  const rows = open.map(([[t], i]) => `<div class="row tk" data-i="${i}"><button type="button" class="chk" data-a="tick" role="checkbox" aria-checked="false" aria-label="Done"></button><div class="tx">${esc(t)}</div>
      <span class="tka"><button type="button" class="tkb" data-a="edit" aria-label="Edit task" title="Edit task">${ICO_PEN}</button><button type="button" class="tkb" data-a="del" aria-label="Delete task" title="Delete task">${ICO_X}</button></span></div>`).join('');
  // her layout (guide "Tasks and calendar"): your tasks, the calendar items under them, the Undo bar, the Add box at the bottom;
  // only the list scrolls, so after a delete the bar is in sight however long the list is
  cityOpenPanel(`<div class="grp" style="--c:#9ff0d8"><i></i>Tasks${tasksReal() ? '' : '<span class="sample">Sample</span>'}</div><h2></h2><div class="where"></div><div class="body">
    <div class="tkList">${rows || '<div class="empty">No open tasks.</div>'}</div>
    <div class="tkWeek"></div></div>
    <div class="undo" ${taskUndo ? '' : 'hidden'}><span>${taskUndo ? 'Deleted: ' + esc(taskUndo.text) : ''}</span><button type="button" data-a="undo">Undo</button></div>
    <div class="note">${tasksReal() ? 'Your Tasks.md. A tick, an edit, a delete or an add is saved there.' : 'Sample list. Inside the app this is your Tasks.md; here changes live only on this screen.'}</div>
    <form class="fld"><input name="t" maxlength="${TASK_MAX}" placeholder="Add a task"><button>Add</button></form>`, '#9ff0d8', 'tasks', 'mid');
  tasksWeek();
  if (tasksReal()) CityBridge.tasks.wire(panel); else tasksWire();
  if (focus) setTimeout(() => { const i = panel.querySelector('.fld input'); i && i.focus(); }, 400);
}
function tasksWire() {
  const body = panel.querySelector('.body');
  body.addEventListener('click', e => {
    let b = e.target.closest('button[data-a]');
    if (!b) { const tr = e.target.closest('.tk:not(.editing) .tx'); if (tr) b = tr.closest('.tk').querySelector('[data-a="tick"]'); } // the words tick too, as hers
    if (!b) return;
    const row = b.closest('.tk'), i = row ? +row.dataset.i : -1;
    if (b.dataset.a === 'tick') { if (row.classList.contains('busy')) return; row.classList.add('busy', 'done'); b.classList.add('on'); b.setAttribute('aria-checked', 'true');
      const task = TASKS[i]; setTimeout(() => { task[1] = true; if (panel.dataset.tool === 'tasks') tasksPanel(); if (cur && cur.view.home) buildToday(); }, 400); }
    else if (b.dataset.a === 'del') { const [[text]] = TASKS.splice(i, 1); clearTimeout(taskUndo && taskUndo.timer);
      taskUndo = { text, index: i, timer: setTimeout(() => { taskUndo = null; const u = panel.dataset.tool === 'tasks' && panel.querySelector('.undo'); if (u) u.hidden = true; }, 10000) };
      tasksPanel(); if (cur && cur.view.home) buildToday(); }
    else if (b.dataset.a === 'edit') {
      if (row.classList.contains('editing')) return; row.classList.add('editing');
      const tx = row.querySelector('.tx'), inp = document.createElement('input');
      inp.className = 'tkEdit'; inp.maxLength = TASK_MAX; inp.value = TASKS[i][0]; inp.setAttribute('aria-label', 'Edit task');
      tx.replaceWith(inp); inp.focus(); inp.select(); let done = false;
      const cancel = () => { if (done) return; done = true; row.classList.remove('editing'); inp.replaceWith(tx); };
      inp.addEventListener('keydown', k => {
        if (k.key === 'Enter') { k.preventDefault(); const v = inp.value.trim().replace(/\s+/g, ' '); if (!v || v === TASKS[i][0]) return cancel(); done = true; TASKS[i][0] = v; tasksPanel(); }
        else if (k.key === 'Escape') { k.preventDefault(); k.stopPropagation(); cancel(); }
      });
      inp.addEventListener('blur', cancel);
    }
  });
  panel.querySelector('.undo button').addEventListener('click', () => { if (!taskUndo) return; clearTimeout(taskUndo.timer); TASKS.splice(Math.min(taskUndo.index, TASKS.length), 0, [taskUndo.text, false]); taskUndo = null; tasksPanel(); if (cur && cur.view.home) buildToday(); }); // it stands under the list, not in it
  panel.querySelector('.fld').addEventListener('submit', e => { e.preventDefault(); const v = e.target.t.value.trim().replace(/\s+/g, ' ').slice(0, TASK_MAX); if (v) { TASKS.push([v, false]); tasksPanel(true); if (cur && cur.view.home) buildToday(); } });
}
function addTask(text) { if (tasksReal()) return CityBridge.tasks.add(text); TASKS.push([text, false]); menuChanged('tasks'); if (cur && cur.view.home) buildToday(); }

// ---------------------------------------------------------------- WhatsApp (C31): every chat at once, like hers
const WA_MAX = 10; // the owner: room for 10 (hers holds 20)
const WA_MAX_CHARS = 4000; // her limit (R-WA-08)
const waC = (name, lang, manual, unread, msgs) => ({ id: name.toLowerCase().replace(/\W+/g, ''), name, lang, manual, unread, draft: '', seq: 0, msgs: msgs.map(([w, t, tm]) => ({ out: w === 'me', text: t, time: tm })) });
let WA = [
  waC('Sam', 'English', false, 1, [['them', 'Still on for lunch tomorrow?', '1802'], ['me', 'Yes, 1300 at the market.', '1805'], ['them', 'Perfect. I’ll grab a table.', '1806']]),
  waC('Maria', 'English', false, 3, [['me', 'Hi Maria, is the room free on the 22nd?', '0840'], ['them', 'Good morning! Yes, it is ready for your dates.', '0912'], ['them', '[Photo]', '0913'], ['them', 'Do you need a ride from the station?', '0915']]),
  waC('Andy', 'English', false, 0, [['me', 'Is the boat trip still on Saturday?', '1120'], ['them', 'Yes, 0800 at the pier.', '1131'], ['them', 'Bring sunscreen, it is strong this week.', '1132'], ['me', 'Will do. See you there.', '1140']]),
  waC('Dave', 'English', false, 0, [['them', 'Did you get the tickets yesterday?', '1544'], ['me', 'Not yet, the site was down.', '1550'], ['them', 'Try again Saturday.', '1551']]),
  waC('Laura', 'English', false, 2, [['me', 'Sending the photos now.', '1010'], ['them', 'The prints came out great.', '1342'], ['them', '[Photo]', '1342']]),
  waC('Chris', 'English', true, 0, [['me', 'How much is the parking permit?', '0905'], ['them', 'About 50. I will send the form.', '0921'], ['them', '[Document]', '0922']]),
  waC('Kevin', 'English', false, 1, [['them', 'The game is at 2015 tonight. Coming over?', '1611']]),
  waC('Nadia', 'English', false, 0, [['me', 'Thanks for the backup drive.', '1902'], ['them', 'Any time!', '1910']]),
  waC('Tony', 'English', false, 0, [['them', 'I have two seats for the game on Thursday.', '1230'], ['me', 'I’ll take them.', '1236']]),
  waC('Joe', 'English', false, 1, [['them', 'Hey, call me when you can about the car.', '1722']])
];
[...WA].sort((a, b) => a.msgs[a.msgs.length - 1].time.localeCompare(b.msgs[b.msgs.length - 1].time)).forEach((c, i) => { c.seq = i + 1; });
let waSeqN = WA.length, waOpenId = 'sam';
const waOf = id => WA.find(c => c.id === id) || null;
const waTotal = () => WA.reduce((n, c) => n + c.unread, 0);
const waInit = n => { const p = String(n).split(/\s+/).filter(Boolean); return ((p[0] || '?')[0] + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase(); };
const waPh = t => /^\[[^\]]+\]$/.test(String(t).trim());
const waHost = () => (window.CityBridge && CityBridge.whatsapp && CityBridge.whatsapp.attached ? CityBridge.whatsapp : null);
const waKey = s => String(s || '').toLowerCase().replace(/\W+/g, '');
const waByName = n => { const k = waKey(n); return WA.find(c => c.id === k || waKey(c.name) === k) || WA.find(c => waKey(String(c.name).split(/\s+/)[0]) === k) || null; };
function waState() { return { list: WA, openId: waOpenId, nextSeq: () => ++waSeqN, now: nowHHMM }; }
function waClear() { WA.length = 0; waOpenId = null; if (panel.classList.contains('open') && panel.dataset.tool === 'whatsapp') waRender(); else waSync(); }
function waSync() { menuCount(); if (cur && cur.view.home) buildToday(); }
// a message arrives (a new person adds a row under the last; past 10 the chat quiet longest that is not open leaves)
function waIncoming(name, text, chatId) {
  const id = chatId || name.toLowerCase().replace(/\W+/g, '');
  let c = waOf(id);
  if (!c) { c = waC(name, 'English', false, 0, []); c.id = id; WA.push(c);
    if (WA.length > WA_MAX) { const idle = WA.filter(x => x.id !== waOpenId && x.id !== id).sort((a, b) => a.seq - b.seq)[0]; if (idle) WA.splice(WA.indexOf(idle), 1); } }
  c.name = name; c.seq = ++waSeqN; c.msgs.push({ out: false, text, time: nowHHMM() });
  const shown = panel.classList.contains('open') && panel.dataset.tool === 'whatsapp';
  if (!(shown && c.id === waOpenId)) c.unread++;
  if (!waOpenId) waOpenId = c.id;
  if (shown) waRender(false, true); else menuChanged('whatsapp');
  waSync();
}
function waPanel(name, draft) {
  if (name) { const c = waByName(name); // only a chat that has written (R-WA-23)
    if (c) { waOpenId = c.id; if (draft && !c.draft) c.draft = draft; } }
  waRender(true);
}
function waRender(focus, keep) {
  const c = waOf(waOpenId); if (c) c.unread = 0;
  const oldIn = panel.querySelector('.waReply input'), typing = keep && oldIn && document.activeElement === oldIn, caret = typing ? oldIn.selectionStart : 0;
  const oldM = panel.querySelector('.waMsgs'), atBottom = !oldM || oldM.scrollHeight - oldM.scrollTop - oldM.clientHeight < 40, oldTop = oldM ? oldM.scrollTop : 0;
  const list = WA.map(x => { const last = x.msgs[x.msgs.length - 1]; return `<button type="button" class="waRow${x.id === waOpenId ? ' on' : ''}${x.unread ? ' new' : ''}" data-chat="${x.id}"${x.id === waOpenId ? ' aria-current="true"' : ''}>
      <span class="av">${esc(waInit(x.name))}</span><span class="wm"><b>${esc(x.name)}</b><span>${last ? esc((last.out ? 'You: ' : '') + last.text) : ''}</span></span>
      <span class="ws"><span class="wt">${last ? tmShow(last.time) : ''}</span>${x.unread ? `<span class="wb" aria-label="${x.unread} unread">${x.unread}</span>` : ''}</span></button>`; }).join('');
  const conv = c ? `<div class="waHead"><span class="av">${esc(waInit(c.name))}</span><div class="who"><b>WhatsApp · ${esc(c.name)}</b><button type="button" class="ib sm" data-a="rename" aria-label="Rename contact" title="Save this contact as">${ICO_PEN}</button>
        <div class="lang">Replies: ${esc(c.lang)}${c.manual ? '' : ' (auto)'}<button type="button" class="ib sm" data-a="lang" aria-label="Reply language" title="Language your replies go out in">${ICO_PEN}</button></div></div>
        <button type="button" class="ib" data-a="dismiss" aria-label="Close this chat" title="Close this chat">${ICO_X}</button></div>
      <div class="waMsgs">${c.msgs.map(m => `<div class="bub${m.out ? ' me' : ''}${waPh(m.text) ? ' ph' : ''}">${esc(m.text)}<small>${tmShow(m.time)}</small></div>`).join('')}</div>
      <form class="waReply${c.failed ? ' failed' : ''}"><input name="m" maxlength="${WA_MAX_CHARS}" placeholder="Reply to ${esc(c.name)}..." value="${esc(c.draft)}" spellcheck="true"><span class="cnt${c.draft.length >= WA_MAX_CHARS ? ' limit' : ''}">${c.draft.length}/${WA_MAX_CHARS}</span><button${c.sending ? ' disabled' : ''}>Send</button></form>`
    : '<div class="empty">No conversation yet. A new WhatsApp message opens here.</div>';
  cityOpenPanel(`<div class="grp" style="--c:#8ee6a8"><i></i>WhatsApp${waHost() ? '' : '<span class="sample">Sample</span>'}</div><div class="where" style="margin:8px 0 12px">${WA.length} chats · ${waTotal()} unread · replies go only to the open chat</div>
    <div class="body waWrap" data-as-written><div class="waList" role="list">${list}</div><div class="waConv">${conv}</div></div>
    <div class="note">${waHost() ? 'Your real WhatsApp chats. A reply sent here goes out to the open chat.' : 'Sample chats. Inside the app these are your real WhatsApp chats; here nothing is ever sent.'}</div>`, '#8ee6a8', 'whatsapp', true);
  waSync();
  const msgs = panel.querySelector('.waMsgs'); if (msgs) msgs.scrollTop = keep && !atBottom ? oldTop : msgs.scrollHeight; // reading history is not interrupted
  if (typing) { const ni = panel.querySelector('.waReply input'); if (ni) { ni.focus(); ni.setSelectionRange(caret, caret); } }
  panel.querySelector('.waList').addEventListener('click', e => { const r = e.target.closest('.waRow'); if (!r) return;
    const cc = waOf(waOpenId), inp = panel.querySelector('.waReply input'); if (cc && inp) cc.draft = inp.value; waOpenId = r.dataset.chat; const h = waHost(); if (h) h.opened(waOpenId); waRender(true); });
  const conv2 = panel.querySelector('.waConv');
  conv2.addEventListener('click', e => { const b = e.target.closest('button[data-a]'); if (!b || !c) return; const h = waHost(); if (h && b.dataset.a === 'rename') return h.rename(c); if (h && b.dataset.a === 'lang') return h.language(c);
    if (b.dataset.a === 'dismiss') { const i = WA.indexOf(c); WA.splice(i, 1); const next = WA.find(x => x.unread > 0) || WA[Math.min(i, WA.length - 1)] || null; waOpenId = next ? next.id : null; waRender(); }
    else if (b.dataset.a === 'rename') { const v = prompt('Save this contact as:', c.name); if (v && v.trim()) { c.name = v.trim(); waRender(); } }
    else if (b.dataset.a === 'lang') { const v = prompt('Language your replies to this contact go out in, for example Spanish. Type English for no translation, or Auto to follow what they write:', c.manual ? c.lang : 'Auto');
      if (v !== null && v.trim()) { if (/^auto$/i.test(v.trim())) { c.manual = false; } else { c.lang = v.trim()[0].toUpperCase() + v.trim().slice(1).toLowerCase(); c.manual = true; } waRender(); } } });
  const form = panel.querySelector('.waReply');
  if (form) { const inp = form.m, cnt = form.querySelector('.cnt');
    inp.addEventListener('input', () => { c.draft = inp.value; c.failed = false; form.classList.remove('failed'); cnt.textContent = `${inp.value.length}/${WA_MAX_CHARS}`; cnt.classList.toggle('limit', inp.value.length >= WA_MAX_CHARS); });
    form.addEventListener('submit', e => { e.preventDefault(); const h = waHost(); if (h) return h.send(c, inp.value); reply('This is a sample. Nothing is sent from the prototype; your text stays in the box.'); });
    if (focus) setTimeout(() => inp.isConnected && inp.focus(), 300); }
}
const TOOLS = { calendar: calPanel, tasks: () => tasksPanel(), whatsapp: () => waPanel() };
if (TPL) (TPL.toolsOff || []).forEach(k => { delete TOOLS[k]; }); // a tool not ticked at Setup is not in that copy (template.js toolsOff)

