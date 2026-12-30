// The City page script, the one way in for every click on a node or a neighborhood, and the talking (route, chips, voice, mic). Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- the one way in: every click on a node or a neighborhood
// Inside her app (her shell's shOpenNode / shGo exist) the click is handed to her, exactly as a click on an orbiting node:
// she goes to the section and opens the real card. On its own, the prototype shows its card panel and section page.
const clickLog = []; // for the tests: what each click asked for
// Her card code is always in this page; City's own checks (?test=1, bridges off) still test City's own panels, so a click goes
// to her only with the bridges on, or when a check has put its own stand-in in her place (cityUnstub puts hers back).
const herOn = !(Q.get('test') === '1' && Q.get('bridges') !== '1');
const herFn = {}; addEventListener('DOMContentLoaded', () => { herFn.shOpenNode = window.shOpenNode; herFn.shGo = window.shGo; });
const hostNode = () => typeof window.shOpenNode === 'function' && (herOn || window.shOpenNode !== herFn.shOpenNode);
const hostSection = () => typeof window.shGo === 'function' && (herOn || window.shGo !== herFn.shGo);
function cityUnstub(name) { if (herFn[name]) window[name] = herFn[name]; else delete window[name]; }
// A link that cannot be opened (R-STP-55): says so in the reply line and the event line, and how to put it right. The name is
// text; a long one is cut (a joined emoji may be split). Answers false, so that act() leaves these words standing.
const LINK_NAME_MOST = 14; // so many emoji still fit the one line there is beside an open card (city.css body.panelOpen #reply)
function linkDead(n) {
  const all = Array.from(n.label || ''), name = all.length > LINK_NAME_MOST ? all.slice(0, LINK_NAME_MOST).join('') + '…' : all.join('');
  const words = `The address of ${name ? `“${name}”` : 'this link'} cannot be opened. Correct it where you added the link.`;
  reply(words);
  if (typeof shLogEvent === 'function') shLogEvent(words, (VIEW_OF_GROUP(n.group) || {}).id);
  return false;
}
function cityOpenNode(id) {
  const n = NODES[id]; if (!n) return;
  // hookup-D a link node (Khadijah's GitHub, or a link of the person's own; a web address only) opens its page in a new tab at once:
  // no neighborhood, no card, nothing to her server. What window.open returns says nothing: with noopener it is always null.
  if (n.type === 'link') {
    lastActive = performance.now();
    try { if (linkOpens(n.url)) { window.open(n.url, '_blank', 'noopener'); return; } } catch (e) { /* the browser refused it: the words below */ }
    return linkDead(n);
  }
  const view = VIEW_OF_GROUP(n.group);
  lastActive = performance.now();
  clickLog.push({ kind: 'node', id, host: hostNode() });
  const go = () => {
    selected = id;
    trail = { id, t0: performance.now(), rgb: cityHexRgb(TONE[n.group] || '#ffffff') };
    if (hostNode() && n.type !== 'tbu') { closePanel(); window.shOpenNode(n); } else nodePanel(id);
  };
  // The card opens once the neighborhood's footage has faded in, or after 3.5 s if the footage is slow to load: never not at all.
  let done = false; const once = () => { if (done) return; done = true; go(); };
  // Also inside her app: a card of a place opens in its own neighborhood, never over Home (SPEC C56, audit fix 2026-11-15).
  if (cur && cur.view === view) go(); else { goView(view.id, { then: () => setTimeout(once, 300) }); setTimeout(once, 3500); }
}
function openSection(viewId) {
  const view = VIEW_OF(viewId); if (!view) return;
  lastActive = performance.now();
  clickLog.push({ kind: 'section', id: viewId, host: hostSection() });
  goView(viewId);
  if (hostSection()) window.shGo(viewId); // her section ids are the same as these view ids
  sectionPanel(viewId); // City's own section page stays the frame; its tiles open her real cards
}
const cityOpenSection = openSection;
// The card's buttons (close, the node chips and tiles, Google News's sample links) are wired here once, not inline:
// her content policy (script-src 'self') runs no inline handler.
panel.addEventListener('click', e => {
  const t = e.target.closest('[data-close], [data-open][data-node], a[data-noop]'); if (!t || !panel.contains(t)) return;
  if (t.matches('a[data-noop]')) { e.preventDefault(); return; }
  if (t.matches('[data-close]')) { closePanel(); return; }
  cityOpenNode(t.dataset.node);
});

// ---------------------------------------------------------------- talking
let speakOn = false;
let replyTimer = 0;
function reply(text, ms) {
  const r = $('reply'); r.innerHTML = '<small>Khadijah</small>'; r.appendChild(document.createTextNode(text)); r.style.opacity = 1; hushCaptions(); // text, never markup (audit)
  const herVoice = !!(window.CityBridge && CityBridge.mic && CityBridge.mic.isAttached && CityBridge.mic.isAttached()); // hookup-A: her voice decides TALKING, never a written line (R-SCR-49)
  if (!herVoice) setState('speaking'); // hookup-A
  const dur = ms || clamp(text.length * 55, 1400, 6000);
  clearTimeout(replyTimer); if (!herVoice) replyTimer = setTimeout(() => { setState('idle'); }, dur); // hookup-A
  setTimeout(() => { if (r.textContent.endsWith(text)) { r.style.opacity = 0; hushCaptions(); } }, dur + 7000);
  if (speakOn && !(window.CityBridge && CityBridge.chat && (CityBridge.chat.isLive() || CityBridge.chat.paused())) && 'speechSynthesis' in window) { try { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text.replace(/<[^>]+>/g, '')); u.rate = 1; u.onend = () => setState('idle'); speechSynthesis.speak(u); } catch (e) {} }
}
function route(raw, local) { // local: City's own checks keep the line on the page, never sent to her server
  if (!local && window.CityBridge && CityBridge.frame && CityBridge.frame.typed && CityBridge.frame.typed(raw)) return; // hookup-B
  if (!local && window.CityBridge && CityBridge.chat && CityBridge.chat.route(raw)) return;
  const t = raw.toLowerCase().trim(); if (!t) return;
  lastActive = performance.now();
  setState('thinking');
  const act = (fn, words) => setTimeout(() => { const told = fn && fn() === false; if (words && !told) reply(words); }, 650); // false: it has said its own words (linkDead)
  let m;
  if (/^(hi|hello|hey|salaam|as.?salaam|assalam)/.test(t)) return act(null, 'Wa alaikum as-salaam. The city is yours; ask me for anything on the screen.');
  if (/what time|the time/.test(t)) return act(null, `It’s ${tmShow(nowHHMM())}.`);
  const here = tool => !TPL || !(TPL.toolsOff || []).includes(tool); // a tool not ticked at Setup is not in that copy: its words mean nothing here
  if (here('calendar') && /calendar|schedule|agenda|what.?s on/.test(t)) return act(calPanel, `Here’s the month. ${calToday().length} things today. This is sample data.`);
  if (here('tasks') && (m = t.match(/add (?:a )?task(?: to)?\s*(.*)/))) { const x = m[1].replace(/^[:,-]\s*/, ''); if (x) { addTask(x[0].toUpperCase() + x.slice(1)); return act(() => tasksPanel(), `Added “${x}”.${tasksReal() ? '' : ' It’s a sample list, so nothing is saved.'}`); } return act(() => tasksPanel(true), 'What should it say? Type it into the Tasks panel.'); }
  if (here('tasks') && /task|to.?do/.test(t)) return act(() => tasksPanel(), 'Here’s your list.');
  if (here('whatsapp') && ((m = t.match(/(?:message|whatsapp|text)\s+(\w+)(?:\s+(?:that|saying)?\s*(.*))?/)) || /whatsapp/.test(t))) {
    const name = m && m[1] && m[1] !== 'to' ? m[1][0].toUpperCase() + m[1].slice(1) : ''; const body = (m && m[2]) || '';
    if (!name) return act(() => waPanel(), 'WhatsApp.');
    if (!waByName(name)) return act(() => waPanel(), `${name} has not written to you, so there is no chat to reply to.`);
    return act(() => waPanel(name, body || 'Hi ' + name + ', '), `I’ve started a message to ${name}. It’s a draft; nothing is sent.`);
  }
  // "open City", "show me the data center": a whole section, before any single card
  if (/^(go |take me )?(back )?home$|^(open|show( me)?|go to)( the)? home( screen)?$/.test(t)) return act(goHome, 'Home. The whole city.');
  // a section by its name, "&" said as "and" ("Drone Ops and Editing"), or by its hidden id ("open Drone", "open the Claude section"); "OpenAI" and "A.I." are "open AI"
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), names = v => [v.group.toLowerCase(), v.group.toLowerCase().replace(/\s*&\s*/g, ' and '), v.id].map(esc).join('|');
  const ts = t.replace(/\ba\.\s?i\.?(?=\s|$)/g, 'ai').replace(/^openai\b\.?/, 'open ai');
  for (const v of VIEWS) if (new RegExp('^(open|show( me)?|go to|take me to)( the)? (' + names(v) + ')( section| neighborhood)?$').test(ts)) return act(() => openSection(v.id), `${v.group}: ${clipFor(v, grade.u).place}.`);
  // what she says when she opens a card: his saved words for it (config.json "page_words" "node_replies", by the key
  // given here), else the card's own name (separation batch 6)
  const replyWord = (key, id) => pwText(((globalThis.PAGE_WORDS || {}).node_replies || {})[key]) || ((typeof NODES !== 'undefined' && NODES[id] && NODES[id].label) || id) + '.';
  const pwText = v => (typeof v === 'string' && v.trim() ? v.trim() : '');
  const nodeRoutes = [
    [/local news|city news|news from (my|the) city/, 'cartagena-digest', replyWord('cartagena-digest', 'cartagena-digest')],
    [/crypto/, 'webull-crypto', replyWord('webull-crypto', 'webull-crypto')],
    [/ibkr|interactive brokers/, 'ibkr-tracker', replyWord('ibkr-tracker', 'ibkr-tracker')],
    [/webull/, 'webull-main', replyWord('webull-main', 'webull-main')],
    [/portfolio|stocks?|market|positions/, 'portfolio-status', replyWord('portfolio-status', 'portfolio-status')],
    [/sports|teams?|scores?|game/, 'philly-sports', replyWord('philly-sports', 'philly-sports')],
    [/news|headline/, 'google-news', replyWord('google-news', 'google-news')],
    [/coming soon/, 'coming-soon', replyWord('coming-soon', 'coming-soon')],
    [/theat|movie|cinema|film/, 'in-theaters', replyWord('in-theaters', 'in-theaters')],
    [/restart claude/, 'restart-claude', replyWord('restart-claude', 'restart-claude')],
    [/gemini/, 'gemini-usage', 'Gemini Usage, beside Claude Usage.'], // before the next row: "gemini usage" is never Claude's
    [/claude|usage|credits/, 'claude-usage', replyWord('claude-usage', 'claude-usage')],
    // the drone places say the node's saved word (config.json "node_words", window.NODE_WORDS) when there is one, else the saved reply
    [/mission|flight plan/, 'mission-planner', (globalThis.NODE_WORDS || {})['mission-planner'] ? 'Mission Planner, in ' + globalThis.NODE_WORDS['mission-planner'] + '.' : replyWord('mission-planner', 'mission-planner')],
    [/companion|\bdrs\b|resolve|davinci|edit/, 'drs-companion', (globalThis.NODE_WORDS || {})['drs-companion'] ? 'DRS Companion, in ' + globalThis.NODE_WORDS['drs-companion'] + '.' : replyWord('drs-companion', 'drs-companion')],
    [/drone/, 'mission-planner', (globalThis.NODE_WORDS || {})['mission-planner'] ? 'Mission Planner, in ' + globalThis.NODE_WORDS['mission-planner'] + '.' : replyWord('drone', 'mission-planner')],
    [/reserved|tbu|empty lot/, 'tbu-2', 'Twelve reserved lots, open ground for what comes next.'],
    [/github|git hub/, 'khadijah-github', 'Opening Khadijah’s GitHub in a new tab.'], // hookup-D before /server/ and the label match: "open GitHub" is the link node
    [/server/, 'server-info', replyWord('server-info', 'server-info')],
    [/storage|disk/, 'storage-auditor', replyWord('storage-auditor', 'storage-auditor')],
    [/network doctor|wi.?fi|internet|^(?:(?:open|show)(?: me)? )?(?:the |my )?(?:network|devices)$/, 'network-doctor', replyWord('network-doctor', 'network-doctor')], // its device list too
    [/flush|memory|resources/, 'flush-resources', replyWord('flush-resources', 'flush-resources')],
    [/debate/, 'great-debate', replyWord('great-debate', 'great-debate')],
    [/llm|local model/, 'local-llm', replyWord('local-llm', 'local-llm')],
    [/reverse/, 'reverse-engineer', replyWord('reverse-engineer', 'reverse-engineer')],
  ];
  // Adobe Premiere Pro is only on a copy made by Setup; before the drone rows, whose words ("edit") could be in the same line
  if (TPL) nodeRoutes.splice(nodeRoutes.findIndex(r => r[1] === 'mission-planner'), 0, [/premiere/, 'premiere-pro', replyWord('premiere-pro', 'premiere-pro')]); // its name only: the card says whether the program is there
  const own = typeof ownCardSpoken === 'function' ? ownCardSpoken(t) : ''; if (own) return act(() => cityOpenNode(own), replyWord(own, own)); // a card from your own tools folder, by the parts of its own label (own-cards.js)
  for (const [re, id, words] of nodeRoutes) if (re.test(t) && (!TPL || NODES[id])) return act(() => cityOpenNode(id), words); // on a copy made by Setup only a node that is on the page answers
  for (const v of VIEWS) if (new RegExp('(^|[^a-z0-9])(' + esc(v.group.toLowerCase()) + ')($|[^a-z0-9])').test(t) || t.includes(v.id)) return act(() => openSection(v.id), `${v.group}: ${clipFor(v, grade.u).place}.`);
  for (const n of GRAPH.nodes) if (n.type !== 'tbu' && t.includes(n.label.toLowerCase())) return act(() => cityOpenNode(n.id), n.label + '.');
  act(null, 'I don’t have that one yet. Try a suggestion below, or name a neighborhood.');
}
$('bar').addEventListener('submit', e => { e.preventDefault(); const v = $('q').value; $('q').value = ''; route(v); });
const CHIPS = TPL ? TPL.chips : ['What’s on my calendar', 'Add a task', 'Message Sam', 'How is my portfolio', 'Any scores', 'Any news'];
$('chips').innerHTML = CHIPS.filter(c => !herOn || c !== 'Message Sam').map(c => `<button type="button">${c}</button>`).join(''); // hookup-D no sample chat's name with her chats on
if (!herOn) { $('pillModel').textContent = 'Haiku'; $('pillModel').insertAdjacentHTML('afterend', ' · voice ready<span class="sample">Sample</span>'); } // hookup R-SCR-81 the sample model line only in the prototype, never shipped in the page // hookup-D earlier
$('chips').querySelectorAll('button').forEach(b => b.addEventListener('click', () => route(b.textContent)));
$('voice').addEventListener('click', () => { speakOn = !speakOn; $('voice').classList.toggle('on', speakOn); $('vw').setAttribute('opacity', speakOn ? '1' : '.35'); $('voice').title = 'Spoken replies: ' + (speakOn ? 'on' : 'off'); if (!speakOn) try { speechSynthesis.cancel(); } catch (e) {} });
// microphone: her own ear (R-SCR-50); without her bridges there is only typing
function toggleMic() {
  lastActive = performance.now();
  if (window.CityBridge && CityBridge.mic && CityBridge.mic.isAttached && CityBridge.mic.isAttached()) { CityBridge.mic.toggle(); return; } // hookup-A: her own mic (speech-input.js)
  reply('Speech isn’t available in this browser. Type your question below.'); $('q').focus();
}
$('mic').addEventListener('click', toggleMic);
addEventListener('keydown', e => {
  if (e.code === 'Space' && !/INPUT|TEXTAREA|BUTTON/.test(document.activeElement.tagName)) { e.preventDefault(); toggleMic(); }
  if (e.key === 'Escape' && !(panel.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))) closePanel();
  lastActive = performance.now();
});

