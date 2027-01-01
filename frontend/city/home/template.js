// The personal assistant template: reshapes the home page from the setup the server hands it. Owner: the owner.
// Version 1.1.0, 2026-12-22. Requirements: R-STP-35 to R-STP-40.
// Loaded after template-config.js (window.CITY_TEMPLATE), parts/graph-nodes.js and web-address.js, before app.js. Without a setup
// (null) it does nothing. With one it changes only data: the node and section lists (in place, so app.js and shell-core.js read the
// new lists) and, in CityTemplate.reshape(), the views and Home.
// Every node sits at a fixed spot (CityTemplate.fixed), so no footage is needed to place anything.
'use strict';
(function () {
  const T = window.CITY_TEMPLATE;
  if (!T || typeof GRAPH === 'undefined' || typeof GROUP_SECTIONS === 'undefined') return;

  // ---- the words from setup, made safe: the page writes labels as HTML
  const clean = (s, max) => String(s == null ? '' : s).replace(/&/g, ' and ').replace(/[<>"`]/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
  const A = clean(T.assistant, 40) || 'Assistant';
  const city = clean(T.city, 40);
  const sportsLabel = clean(T.sports_label, 40) || 'Sports Teams';
  const feat = T.features || {};
  const off = new Set(Array.isArray(T.disabled) ? T.disabled : []);
  const table = v => (v && typeof v === 'object' && !Array.isArray(v) ? v : {}); // a missing or odd value reads as an empty table
  const texts = (v, max) => Object.fromEntries(Object.entries(table(v)).filter(([, t]) => typeof t === 'string' && t.trim()).map(([k, t]) => [k, clean(t, max)]));
  const ticked = Array.isArray(T.nodes_on); // Setup sent single ticks: then only ticked nodes are on, System's too
  // the person's own links: a name and a web address (web-address.js) with a site in it and no space or markup
  const webAddress = u => { const s = String(u || ''); return isWebAddress(s) && /:\/\/./.test(s) && !/[\s<>"`]/.test(s) ? s : ''; };
  const ownLinks = list => (Array.isArray(list) ? list : [])
    .filter(e => e && typeof e.name === 'string' && webAddress(e.url))
    .map(e => ({ name: clean(e.name, 60), url: webAddress(e.url) })).filter(e => e.name);
  const OWN = table(T.own_nodes);
  const MOST = 6; // items a section holds, its own nodes first
  const MENU = texts(table(window.PAGE_WORDS).menu_places, 30); // the person's line under a menu entry, by section or tool id
  const media = (Array.isArray(T.media) ? T.media : []).filter(n => typeof n === 'string' && /^media-\d{2}\.mp4$/.test(n));
  const videoUrl = /^https?:\/\/[^\s<>"]+$/.test(String(T.video_url || '')) ? String(T.video_url) : '';
  // the loop behind each place (services/place_media.py), '' for plain
  const BD = Object.fromEntries(Object.entries(table(T.backdrops))
    .filter(([, f]) => typeof f === 'string' && (f === '' || /^[A-Za-z0-9][A-Za-z0-9._-]{0,100}\.(?:mp4|webm)$/.test(f))));
  const hasBd = k => Object.prototype.hasOwnProperty.call(BD, k);
  const TITLE = texts(T.backdrop_titles, 60); // the picture's name, over the place; Home shows it or nothing, never the city
  const CLIPS = table(window.K2_BACKDROPS); // a place's clips by the light of the hour: { day, night }, one or both
  const hasClip = k => { const q = table(CLIPS[k]); return !!(q.day || q.night); };
  // the person's own GitHub page, by the server's rule (services/city_template.py GITHUB_PAGE)
  const github = (/^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9-]{0,38}(\/(?!\.\.?$)[\w.-]{1,100})?$/.exec(table(window.CITY_SETUP).github_url) || [''])[0];
  const named = s => String(s || '').replace(/Khadijah/g, A);

  // the server names two nodes differently (features.py NODE_GROUP)
  const SERVER_ID = { 'cartagena-digest': 'local-news', 'philly-sports': 'sports-teams' };
  const GATE = { 'cartagena-digest': 'local_digest', 'in-theaters': 'cinema', 'coming-soon': 'cinema', 'philly-sports': 'sports' };
  const isOff = id => off.has(id) || off.has(SERVER_ID[id]);
  const nodeOn = (id, always) => (always && !ticked) || (!isOff(id) && (!GATE[id] || feat[GATE[id]] === true));

  const old = Object.fromEntries(GRAPH.nodes.map(n => [n.id, n]));
  // only a copy made by Setup has this node, so it is not in graph-nodes.js
  if (feat.video === true) old['premiere-pro'] = { id: 'premiere-pro', label: 'Adobe Premiere Pro', group: 'Drone Ops & Editing', color: '#00e5cc', val: 6,
    type: 'premiere', excerpt: 'Opens Adobe Premiere Pro on this computer. For now it only opens the program.' };
  // a section's colour by its group name or its hidden id, so a renamed one keeps its colour
  const toneOf = group => (GROUP_SECTIONS.find(s => s.group === group || s.id === String(group).toLowerCase()) || {}).tone || '#d4dce4';
  const sportsHome = !!T.sports_in_city && !!city && feat.sports === true;

  const DEFS = [
    { id: 'financial', group: 'Financial Engines', gate: 'money', ids: ['portfolio-status', 'ibkr-tracker', 'webull-main', 'webull-crypto'],
      word: 'Your accounts', place: 'Your money', sub: 'Accounts, portfolio and markets in one place' },
    { id: 'research', group: 'Market Research', gate: 'market_research', ids: ['reverse-engineer', 'local-llm', 'great-debate'],
      word: 'Research', place: 'Research', sub: 'Tools for digging into a question' },
    { id: 'system', group: 'System Applications', always: true, gate: 'system', ids: ['server-info', 'storage-auditor', 'flush-resources', 'network-doctor', 'khadijah-github'],
      word: 'This computer', place: 'This computer', sub: 'Checks and fixes for the machine and the network' },
    { id: 'personal', group: 'Personal Core', gate: 'sports', ids: sportsHome ? [] : ['philly-sports'],
      word: 'Yours', place: 'Yours', sub: sportsHome ? 'What matters to you' : 'Your teams and what matters to you' },
    { id: 'claude', group: 'AI', gate: 'claude', ids: ['claude-usage', 'gemini-usage'],
      word: 'AI', place: 'AI', sub: 'What your AI services use and cost' },
    { id: 'google', group: 'Google', gate: 'google', ids: ['google-news'],
      word: 'Google', place: 'The news', sub: 'Top stories from Google News' }
  ];
  if (city) {
    let group = city;
    if (DEFS.some(d => d.group.toLowerCase() === group.toLowerCase())) group = (city + ' (city)').slice(0, 40); // never two sections of one name
    DEFS.push({ id: 'city', group, city: true, ids: ['cartagena-digest', 'in-theaters', 'coming-soon'].concat(sportsHome ? ['philly-sports'] : []),
      word: 'Your city', place: 'Local', sub: 'News, films' + (sportsHome ? ' and sport' : '') + ' from ' + city });
  }
  // before the cards of your own tools folder, so one that names this section finds it
  DEFS.push({ id: 'drone', group: 'Drone Ops & Editing', gate: 'video', ids: ['mission-planner', 'drs-companion', 'premiere-pro'],
    word: 'Drone', place: 'Drone ops', sub: 'Flight planning and video editing' });
  // a card from your own tools folder (own-cards.js made its node) counts as one of its section's items; it does not make a
  // section show whose switch is off
  (Array.isArray(window.OWN_CARDS) ? window.OWN_CARDS : []).forEach(card => {
    const d = card && old[card.id] && DEFS.find(x => x.id === card.section);
    if (!d || DEFS.some(x => x.ids.includes(card.id))) return;
    const at = d.ids.indexOf(card.after);
    d.ids = d.ids.slice();
    d.ids.splice(at < 0 ? d.ids.length : at + 1, 0, card.id);
  });
  // the person's own sections: only their links, the picture under own:<name>; a name already taken gets a number, the next
  // one that makes it free
  (Array.isArray(T.own_sections) ? T.own_sections : []).forEach((s, i) => {
    const name = clean(s && s.name, 40);
    if (!name) return;
    let group = name;
    for (let n = i + 1; DEFS.some(d => d.group.toLowerCase() === group.toLowerCase()); n++) group = name.slice(0, 34) + ' (' + n + ')';
    DEFS.push({ id: 'own-' + (i + 1), bd: 'own:' + String(s.name).trim(), group, own: true, ids: [], links: ownLinks(s.nodes), word: group, place: group, sub: 'Your own links' });
  });

  const TEXT = { // what a node says in the template: the owner's own words are never carried over
    'cartagena-digest': { label: city + ' News', excerpt: 'Local news for ' + city + ': weather, alerts and headlines.' },
    'in-theaters': { excerpt: 'Films showing now in ' + (city || 'your city') + '.' },
    'coming-soon': { excerpt: 'Films coming soon to the cinema, by release date.' },
    'philly-sports': { label: sportsLabel, excerpt: 'Scores and schedules for your teams.' },
    'server-info': { label: A + ' Server Info' },
    'khadijah-github': { label: 'Your GitHub', excerpt: 'Opens your own GitHub page in a new browser tab. A plain link: no card, no account, nothing sent to the server.' }
  };
  const OWN_LOGO = new Set(['cartagena-digest', 'in-theaters', 'coming-soon', 'philly-sports']);
  const SYSTEM = new Set(DEFS.find(d => d.id === 'system').ids);
  // what lacks its key, program or file (services/node_ready.py) is off, in System too; one only switched off
  // stays in System until single ticks are sent
  (Array.isArray(T.lacking) ? T.lacking : []).forEach(id => { off.add(id); SYSTEM.delete(id); });

  const sections = [], nodes = [];
  for (const d of DEFS) {
    const ids = d.ids.filter(id => old[id] && nodeOn(id, SYSTEM.has(id)) && (id !== 'khadijah-github' || (github && !isOff(id)))); // GitHub only with an address
    ids.splice(MOST);
    const own = (d.own ? d.links : ownLinks(OWN[d.id])).slice(0, MOST - ids.length); // own links fill the section up
    const ownIds = own.map((l, i) => 'link-' + d.id + '-' + (i + 1));
    const always = d.always && !ticked;
    if (!always && !(d.city || d.own || feat[d.gate] === true) && !own.length) continue;
    if (!always && !ids.length && !own.length) continue; // on, but with nothing in it: not shown
    sections.push({ id: d.id, group: d.group, tone: d.city ? toneOf('cartagena') : toneOf(d.group), def: d, ids: ids.concat(ownIds) });
    for (const id of ids) {
      const n = JSON.parse(JSON.stringify(old[id])), t = TEXT[id] || {};
      n.group = d.group;
      n.label = clean(t.label || named(n.label), 60);
      n.excerpt = named(t.excerpt || n.excerpt);
      if (OWN_LOGO.has(id)) delete n.logo;
      if (id === 'khadijah-github') n.url = github;
      nodes.push(n);
    }
    own.forEach((l, i) => nodes.push({ id: ownIds[i], label: l.name, group: d.group, color: '#d4dce4', val: 5,
      type: 'link', url: l.url, excerpt: 'Opens ' + l.name + ' in a new browser tab. A link of your own.' }));
  }
  const have = new Set(nodes.map(n => n.id));
  const links = GRAPH.links.filter(l => have.has(l.source) && have.has(l.target));
  GRAPH.nodes.splice(0, GRAPH.nodes.length, ...nodes);
  GRAPH.links.splice(0, GRAPH.links.length, ...links);
  GROUP_SECTIONS.splice(0, GROUP_SECTIONS.length, ...sections.map(s => ({ id: s.id, group: s.group, tone: s.tone })));

  // ---- Home's stacks: three, or four on a wide screen; each section goes to the shortest so far
  const filled = sections.filter(s => s.ids.length);
  const stacks = n => {
    const cols = Array.from({ length: Math.min(n, filled.length) }, () => ({ ids: [], h: 0 }));
    filled.forEach(s => { const c = cols.reduce((a, b) => (b.h < a.h ? b : a)); c.ids.push(s.id); c.h += s.ids.length + 1; });
    return cols.map(c => c.ids).filter(c => c.length);
  };

  // ---- the footage: a place's own loop, else the person's media loops in turn, else plain dark
  const track = file => ({ file, fps: 30, i0: 0, i1: 899, w: 3840, h: 1080, loop: 'xf', xf: 30, pts: {} });
  const fileFor = i => (media.length ? media[i % media.length] : '');
  const hint = 'Open Settings to put a photo or video behind Home and each place.';
  // an unticked everyday tool leaves the menu, talk, TOOLS and the suggestions
  const TOOL_IDS = ['calendar', 'tasks', 'whatsapp'], toolsOff = TOOL_IDS.filter(k => table(T.tools_on)[k] === false);
  // a place with a day or a night clip holds its clip twice, so the page's sun rule picks the light
  const lights = (id, clip) => (hasClip(id) ? [clip, Object.assign({}, clip)] : [clip]);

  const CT = window.CityTemplate = {
    on: true, fixed: true, assistant: A, city, media, hasMedia: media.length > 0, videoUrl,
    // behind a tool screen (app-tool-panels.js): its day clip, else its own loop, else plain
    toolBg: Object.fromEntries(TOOL_IDS.map(k => [k, BD[k] === '' ? '' : table(CLIPS[k]).day || BD[k]]).filter(([, f]) => typeof f === 'string' && f)),
    toolsOff,
    cols3: stacks(3), cols4: stacks(4),
    menuPlace: Object.fromEntries(sections.map(s => [s.id, MENU[s.id] || s.def.word])),
    homeWord: TITLE.home || '',
    chips: [['calendar', 'What’s on my calendar'], ['tasks', 'Add a task'], ['', 'Any news']].filter(([k]) => !toolsOff.includes(k)).map(([, words]) => words),
    typeWord: { premiere: 'Studio', sports: 'Teams', serverlog: 'This computer', storage: 'This computer', flush: 'This computer', netdoctor: 'Network', digest: 'Local news' },
    toolWords: { calendar: MENU.calendar || 'Your month', tasks: MENU.tasks || 'Your list', whatsapp: MENU.whatsapp || 'Your chats' },
    // app.js calls this once, right after it defines the three
    reshape(VIEWS, HOME, TRACKS) {
      VIEWS.length = 0;
      sections.forEach((s, i) => {
        const key = 'tpl-' + s.id, bd = s.def.bd || s.id;
        TRACKS[key] = track(hasBd(bd) ? BD[bd] : fileFor(i + 1));
        VIEWS.push({ id: s.id, group: s.group, clips: lights(s.id, { clip: key, place: TITLE[bd] || s.def.place, sub: s.def.sub, hy: 0.2, sun: 0.3 }) });
      });
      TRACKS['tpl-home'] = track(hasBd('home') ? BD.home : fileFor(0));
      const pictured = TRACKS['tpl-home'].file || hasBd('home') || hasClip('home');
      Object.assign(HOME, { id: 'home', group: 'Home', home: true, clips: lights('home', { clip: 'tpl-home', place: TITLE.home || '', sub: pictured ? '' : hint, hy: 0.2, sun: 0.18 }) });
    }
  };

  // ---- the words in the page's own HTML (this file runs after the page's elements, before app.js)
  const set = (id, text) => { const e = document.getElementById(id); if (e) e.textContent = text; };
  if (typeof document !== 'undefined' && document.getElementById) {
    document.title = A;
    set('brand', A); set('homeA', TITLE.home || '');
    const put = (at, text) => { const e = document.querySelector(at); if (e) e.textContent = text; };
    put('#pill .pn', A.toUpperCase()); put('#title .k', A); put('#title .u', 'Your personal assistant'); put('#title .r', city);
    const q = document.getElementById('q');
    if (q) { q.dataset.ph = 'Ask ' + A + ', or press Space to speak'; q.placeholder = q.dataset.ph; q.setAttribute('aria-label', 'Ask ' + A); }
    const pill = document.getElementById('pill'); if (pill) pill.title = A;
    const planet = document.getElementById('planet'); if (planet) planet.title = A;
    // the assistant's photo, over the planet (G swaps the two, her-planet.js); one that will not load is taken away
    const photo = T.face_photo, face = document.querySelector('#pill .pf');
    if (face && /^assistant-photo\.(jpg|jpeg|png|webp)\?v=\d{1,12}$/.test(photo)) {
      const im = document.createElement('img'); im.className = 'tpl-face'; im.alt = ''; im.setAttribute('aria-hidden', 'true');
      im.onerror = () => { im.remove(); if (pill) pill.classList.remove('tpl-photo'); };
      im.src = '../assets/' + photo; face.appendChild(im); if (pill) pill.classList.add('tpl-photo');
    }
    // the link to the sample video, beside the word Home; it opens in a new tab
    const o = document.querySelector('#homeHead .o');
    if (o && videoUrl) {
      const a = document.createElement('a'); a.className = 'tplLink'; a.href = videoUrl; a.target = '_blank'; a.rel = 'noopener noreferrer';
      a.textContent = 'Watch the sample video'; o.appendChild(a);
    }
    // wherever the page says "Khadijah", in text or an attribute people read, now or later, it says the assistant's name instead;
    // the cards' fixed titles, read from graph-nodes.js, change with it
    const esc = s => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), own = id => (old[id] && old[id].label) || id;
    // a name inside its own new name (Sports Teams in Lisbon Sports Teams) is left, or it would match on every pass
    const TITLES = [[own('cartagena-digest'), (city || 'Local') + ' News'], [own('philly-sports'), sportsLabel]]
      .filter(([from, to]) => from && !to.includes(from)).map(([from, to]) => [new RegExp(esc(from), 'g'), to]);
    // ALL finds the assistant's own name first and leaves it, so a name like Khadijah 2 settles
    const HAS = new RegExp(['khadijah'].concat(TITLES.map(([re]) => re.source)).join('|'), 'i'), ALL = new RegExp(esc(A) + '|khadijah', 'gi'), ATTRS = ['title', 'aria-label', 'placeholder', 'alt'];
    const swap = s => TITLES.reduce((x, [re, to]) => x.replace(re, to), s).replace(ALL, m => (m.toLowerCase() === A.toLowerCase() ? m : m === m.toUpperCase() ? A.toUpperCase() : A));
    // a box marked data-as-written holds text from outside (messages, headlines): it stays as written
    const fix = n => {
      const at = n.nodeType === 3 ? n.parentElement : n;
      if (at && at.closest && at.closest('[data-as-written]')) return;
      if (n.nodeType === 3) { if (HAS.test(n.nodeValue)) { const t = swap(n.nodeValue); if (t !== n.nodeValue) n.nodeValue = t; } return; } // only a change, or it would loop
      if (n.nodeType !== 1 || /^(SCRIPT|STYLE)$/.test(n.tagName)) return;
      for (const a of ATTRS) { const v = n.getAttribute(a); if (v && HAS.test(v)) { const t = swap(v); if (t !== v) n.setAttribute(a, t); } }
      n.childNodes.forEach(fix);
    };
    fix(document.body);
    new MutationObserver(list => {
      for (const m of list) {
        if (m.type === 'childList') m.addedNodes.forEach(fix);
        else fix(m.target);
      }
    }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
})();
