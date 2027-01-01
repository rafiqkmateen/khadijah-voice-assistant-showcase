'use strict';
// The page's shared state, fixed lists, talk to the setup server and names.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---- fixed by the interface (the server checks all of them again)
  const KEY_NAMES = { claude: 'anthropic_api_key', gemini: 'gemini_api_key', chatgpt: 'openai_api_key', grok: 'xai_api_key', deepseek: 'deepseek_api_key', muse: 'meta_api_key' };
  const READY_IDS = ['financial', 'research', 'system', 'personal', 'claude', 'google', 'drone'];
  const ACCOUNTS = L.ACCOUNTS;
  const PORTFOLIO = 'portfolio-status';
  const TEAMS_MAX = L.TEAMS_MAX, CINEMAS_MAX = 5;
  const TOOLS_DEFAULT = [
    { id: 'calendar', name: 'Calendar', what: 'Your month: what is coming up, and new events if you want.' },
    { id: 'tasks', name: 'Tasks', what: 'Your list: things to do, kept on this computer.' },
    { id: 'whatsapp', name: 'WhatsApp', what: 'Your chats: read and send messages, and a morning brief.' },
    { id: 'voice', name: 'Voice', what: 'Speaks its answers out loud. Your own voice needs the voice program (a large download; it is not a second voice). When Voice is ticked and your own voice is picked, Setup installs it by itself if it is not installed yet; Settings does not install it.' }
  ];
  // Ticked only (1.0.3): an unticked tool is off in the app and out of its menu; what was saved for it is kept for a later tick
  const TOOL_LATER = { voice: 'Unticked, answers are written, not spoken. A voice chosen before is kept for when you tick it again.' };
  // What a ready node cannot do yet in other people's copies (the build note's list), said plainly on its card.
  // IBKR Tracker's own words (choices.py) already say what it shows, so it is not said twice.
  const LATER = {};
  const STEP = L.STEP, STEPS = L.STEPS;
  const NEEDS_CLAUDE = ['local-news', 'in-theaters', 'coming-soon'];
  const HOW = {
    claude: "On Anthropic's website for developers (console.anthropic.com), sign in or make an account, open API Keys, press Create Key, then copy the key and paste it here. Using the key is paid by use.",
    gemini: "On Google AI Studio (aistudio.google.com), sign in with your Google account, press Get API key, create a key, then copy it and paste it here.",
    chatgpt: "On OpenAI's website for developers (platform.openai.com), sign in or make an account, add credit under Billing (a card is needed; using the key is paid by use), open API keys, create a key, then copy it and paste it here.",
    grok: "On xAI's console (console.x.ai), sign in or make an account, add credit (a card is needed; using the key is paid by use), open API Keys, create a key, then copy it and paste it here. If the key is refused, check the key's permissions in the console: it must be allowed to use the chat models.",
    deepseek: "On DeepSeek's website for developers (platform.deepseek.com), sign in or make an account, top up credit (using the key is paid by use), open API keys, create a key, then copy it and paste it here.",
    muse: "On Meta's website for developers (dev.meta.ai), sign in or make an account, add a card or credit for paid use, create an API key, then copy it and paste it here.",
    tavily: "On Tavily's website (tavily.com), sign up or sign in, then copy the API key shown on your page there and paste it here. Tavily has a free plan with a monthly limit."
  };
  const IMPERIAL = new Set(['US', 'LR', 'MM']);

  const S = { step: 1, max: 1, cat: null, sec: {}, own: [], ownSeq: 0, ownSeen: [], tools: {}, drafts: {}, ans: {}, skip: {}, addingSection: false,
    place: null, posShown: '', // posShown: what the page itself put in the position box (setFacts), never what the person typed
    lost: [], // the places a Save with no proper answer may have stored (placeSaved)
    stored: null, // the place as the last Save of this visit stored it (finish); before one, S.sv has the saved place
    unitsPicked: false, // true: the person chose the units on this page, also before a reload; kept with the progress
    unitsBack: false, // true: opened with no city kept, and the units chosen before are back (page-saved.js restore)
    calendar: '', teams: {}, cinemas: null, keyFile: '', keyFileName: '', busy: false, gone: false,
    screens: [], voice: {}, // voice: the recording and its words, sent with Finish only, never kept in the progress
    readTick: false, readSig: '', // "I have read this list": never kept; the list it was ticked for
    bd: {}, bdUp: {}, bdSending: {}, bdErr: {}, bdTitle: {}, bdNewTitle: {}, bdTyped: {}, bdNaming: {}, bdPick: {}, ph: 'keep', phUp: null, phSending: false, phErr: '', nw: {}, nwSig: '', mw: {}, mwSig: '', // mw: the menu lines typed (step 19); nw: the small words typed (R-INS-90); backdrops: the picks, the files that arrived, the ones on their way, problems
    settings: false, saved: {}, folders: {}, // Settings (R-INS-46): the installed copy's page; keys saved before (names only); folders as saved
    cr: null, // films and local news (page-city.js): {info, now, done}, what the server told, what the controls hold and what a Save that failed did save; null: hidden
    sv: null, // R-INS-59: what this copy has saved (L.savedView of the catalog's saved_state); null before a first save
    partSaved: false, // true: a Save of this page saved some of it; 'maybe': its answer was lost, so that is not known
    plan: false, planned: false }; // R-INS-49: before the install (ends at the list) and after it (opens at Connect)
  // what happens when the page stops: Setup asks typed questions instead; Settings changes nothing more; before the install nothing is installed
  const THEN = () => (S.settings ? 'Close this tab; ' + (S.partSaved === true ? 'what was saved stays saved.' : S.partSaved ? 'it is not known if everything was saved.' : 'nothing was changed.') : S.plan ? 'Close this tab; nothing was installed.'
    : 'Close this tab; the setup window asks the questions instead.');
  const isSaved = name => !!S.saved[name];
  const SAVED_HINT = 'Saved. Leave it empty to keep the saved one, or type a new one to replace it.';
  // R-INS-54, R-INS-59: a saved key's box is outlined, says how to keep it, and carries the large mark (markAll)
  const SAVED_PH = 'Saved (leave empty to keep it)';

  // ---- talking to the setup server
  function stopped(words) {
    if (S.gone) return; S.gone = true;
    if (words || S.settings || S.k2) $('#gone-words').textContent = words || (K2N() ? K2N() + ' Settings' : 'Settings') + ' has closed this page. ' + THEN();
    $('#gone').hidden = false; $('#gone').scrollIntoView({ block: 'nearest' }); $('#next').disabled = true; $('#back').disabled = true;
  }
  // the tab is really unloaded (closed, or left for another page; not kept in the back-forward cache): tell Setup, so its window
  // does not wait 30 minutes. A reload says this too, but its first request follows at once and Setup keeps waiting.
  addEventListener('pagehide', e => { if (!e.persisted && !S.gone) try { fetch('/api/bye', { method: 'POST', keepalive: true, credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (_) { /* nothing to do */ } });
  // one request stays open for as long as this tab lives: the browser ends it with the tab, so Setup notices also when the
  // goodbye above never arrives. The browser opens it again by itself when it is cut; one it ended for good (readyState 2, as
  // Esc does while the page loads) is asked for anew here. After the last step, or 30 misses in a row, Setup is gone.
  let held = null, heldMisses = 0;
  function holdOpen() {
    if (typeof EventSource === 'undefined' || S.gone) return;
    held = new EventSource('/api/open');
    held.onopen = () => { heldMisses = 0; };
    held.onerror = () => {
      heldMisses += 1;
      if (S.gone || S.step === STEP.DONE || heldMisses >= 30) held.close();
      else if (held.readyState === 2) setTimeout(holdOpen, heldMisses > 1 ? 1000 : 0);
    };
  }
  holdOpen();
  async function api(path, body) {
    const opts = { method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error', headers: {} };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(path, opts); } catch (_) {
      if (path === '/api/finish') S.partSaved = S.partSaved || 'maybe';
      if (S.step !== STEP.DONE) stopped('This page cannot reach ' + (S.settings ? 'Settings' : 'Setup') + ' any more. ' + THEN());
      throw new Error('unreachable');
    }
    if (res.status === 403) { stopped(); throw new Error('refused'); }
    let data = null; try { data = await res.json(); } catch (_) { data = null; }
    return { status: res.status, data: data || {} };
  }
  const str = L.str, list = L.list;

  // One normaliser per reply, so a small change in the server's wrapping does not break the page.
  function readCatalog(c) {
    const sections = list(c.sections).filter(s => s && s.id).map(s => ({
      id: str(s.id), name: str(s.name), sub: str(s.what || s.sub || s.about || s.explanation || s.description),
      nodes: list(s.nodes).filter(n => n && n.id).map(n => ({ id: str(n.id), name: str(n.name || n.id), what: str(n.what), needs: str(n.needs) }))
    }));
    let tools = list(c.tools || c.everyday_tools).filter(t => t && t.id).map(t => ({ id: str(t.id), name: str(t.name || t.id), what: str(t.what) }));
    if (!tools.length) tools = TOOLS_DEFAULT;
    let ai = list(c.ai_services).filter(a => a && a.id).map(a => ({ id: str(a.id).toLowerCase(), name: str(a.name || a.id), ready: a.ready === true }));
    if (!ai.length) ai = [['claude', 'Claude'], ['gemini', 'Gemini'], ['chatgpt', 'ChatGPT'], ['grok', 'Grok'], ['deepseek', 'DeepSeek'], ['muse', 'Muse']]
      .map(([id, name]) => ({ id, name, ready: true }));
    const lim = c.limits || {};
    // the league list is the server's own (sports_leagues.LEAGUES): builtin marks the leagues listed with no request and no key
    const leagues = list(c.sports_leagues || c.leagues).filter(l => l && l.key).map(l => ({ key: str(l.key), sport: str(l.sport), league: str(l.league),
      name: str(l.name || l.key), builtin: l.builtin === true }));
    const block = o => (o && typeof o === 'object' && !Array.isArray(o) ? o : {});
    const cn = block(c.companion_notice); // DRS Companion's published notice (R-INS-78)
    return { sections, tools, ai, leagues, name: str(c.assistant_name).trim(), notice: str(c.notice).trim(),
      companionNotice: cn.title ? { title: str(cn.title), must: str(cn.must), points: list(cn.points).map(str) } : null, about: c.about || {}, screens: L.readScreens(c.screens),
      settings: c.settings === true, plan: c.plan === true, planned: c.planned === true, keysSaved: list(c.keys_saved).map(str).filter(Boolean),
      bdNow: block(c.backdrops_now), bdUp: block(c.backdrop_uploads), ownNames: block(c.own_names), nodeWords: block(c.node_words), // R-INS-90
      menuPlaces: block(c.menu_places), // step 19: the saved lines under the menu entries
      // R-INS-54: what is saved, by presence only: said as kept, never as missing
      voiceSaved: { recording: block(c.voice_saved).recording === true, words: block(c.voice_saved).words === true },
      photoNow: c.assistant_photo && typeof c.assistant_photo === 'object' ? { name: str(c.assistant_photo.name) } : null, // R-INS-68
      photoUp: c.assistant_photo_upload === true,
      calLinks: Number(c.calendar_links) > 0 ? Number(c.calendar_links) : 0, // R-INS-56: a number only
      cinemaSaved: c.cinema_saved && typeof c.cinema_saved === 'object' ? { mode: str(c.cinema_saved.mode), name: str(c.cinema_saved.name) } : null,
      progress: c.progress && typeof c.progress === 'object' && !Array.isArray(c.progress) ? c.progress : null,
      savedState: c.saved_state && typeof c.saved_state === 'object' && !Array.isArray(c.saved_state) ? c.saved_state : null, // R-INS-59
      appIcon: L.iconOf(c.app_icon), // R-INS-88: the saved icon picture ('' when none is saved)
      cityRecord: c.city_record && typeof c.city_record === 'object' && !Array.isArray(c.city_record) ? c.city_record : null, // null: the block is hidden
      max: Number(lim.nodes_per_section) > 0 ? Number(lim.nodes_per_section) : 6 };
  }
  const readPlaces = d => ({ places: list(d.places).filter(p => p && p.name), problem: str(d.problem) });
  const readTeams = d => ({ teams: list(Array.isArray(d) ? d : d.teams).filter(t => t && t.name && t.id), problem: str(d.problem),
    ok: Array.isArray(d) || d.ok !== false, why: str(d.why), last: d.last_season === true });
  const readCinemas = d => ({ cinemas: list(Array.isArray(d) ? d : d.cinemas).filter(c => c && c.name), problem: str(d.problem) });

  // ---- names
  const A = () => (S.cat && S.cat.name) || $('#aname').value.trim() || 'Your assistant';
  const C = () => (S.place ? S.place.name : 'Your city');
  const fill = t => String(t).replace(/\{A\}/g, A()).replace(/\{C\}/g, C());
  const say = t => { const l = $('#live'); l.textContent = ''; setTimeout(() => { l.textContent = t; }, 30); };
  const MAX = () => (S.cat ? S.cat.max : 6);
  const isCity = id => !READY_IDS.includes(id) && !!S.cat && S.cat.sections.some(s => s.id === id); // the one section named after the city
  const secName = s => (isCity(s.id) ? (S.place ? S.place.name : fill(s.name || 'Your city')) : fill(s.name));
  const tone = (id, own) => (own ? 'tone-own' : isCity(id) ? 'tone-city' : 'tone-' + id);
  const isGithub = id => /github$/.test(id);
