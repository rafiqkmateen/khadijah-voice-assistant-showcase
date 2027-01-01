'use strict';
// From the ticks to Finish: the choices, the summary, the checks, moving between steps and Finish.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- turning the page into the choices the server takes (keys never in here)
  function readPosition() {
    const raw = $('#c-pos').value.trim(); if (!raw) return null;
    const p = L.posOf(raw);
    return p && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180 ? p : false;
  }
  // R-STP-52: the person emptied the position box, now or before the tab was closed; a box the page itself cleared never counts
  const posEmptied = () => S.place.position_out || (!!S.posShown && !$('#c-pos').value.trim());
  // the words under an empty box say what a Save will do: when the person did not empty it, the server keeps the position saved
  // for a city of this name (setup_city_place.py city_changed; cityKey as its _name_part)
  const cityKey = n => str(n).split(',')[0].normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/ß/g, 'ss').trim().replace(/\s+/g, ' ');
  const keepsPos = was => (!!was && typeof was.latitude === 'number' && cityKey(was.name) === cityKey(S.place.name) && !posEmptied() ? was : null);
  const placeStored = () => S.stored || (S.sv && S.sv.place);
  const posStays = () => keepsPos(placeStored());
  // after a Save with no proper answer the file may hold another place (S.lost): true when a Save now would not leave the same position in each case
  function posUnknown() {
    const at = was => { const k = keepsPos(was); return k ? k.latitude + ',' + k.longitude : ''; };
    return S.lost.some(was => at(was) !== at(placeStored()));
  }
  // the places the file may hold once this Save is stored: the first for the place known now, then one for each that may be there instead
  const placesAfter = () => { const out = placeOut(); return [placeStored(), ...S.lost].map(was => ({ ...keepsPos(was), ...out })); };
  function placeSaved(places, d) { // d: the proper answer, or null
    if (d && d.settings_saved !== true) return;
    const all = d ? places.slice(1) : S.lost.concat(places), key = p => [cityKey(p.name), p.latitude, p.longitude].join('|');
    if (d) S.stored = places[0];
    S.lost = all.filter((p, i) => all.findIndex(q => key(q) === key(p)) === i);
  }
  function emptyWords() {
    return posUnknown() ? 'It is not known which position is saved now. Type it here to be sure.' : posStays() ? 'The position saved before stays as it is.' : 'Without a position the weather line stays empty. You can add it later.';
  }
  function placeOut() {
    if (!S.place) return null;
    const p = S.place, out = { name: p.name, region: p.region, county: p.county, country: p.country, country_code: p.country_code, timezone: p.timezone, label: p.label };
    const cty = $('#c-country').value.trim(), m = cty.match(/^(.*?)\s*\(([A-Za-z]{2})\)\s*$/);
    if (cty) { out.country = m ? m[1] : cty; if (m) out.country_code = m[2].toUpperCase(); }
    const tz = $('#c-tz').value.trim(); if (tz) out.timezone = tz;
    const pos = $('#c-pos').value.trim() !== S.posShown && readPosition(); // the box shows two decimals: untouched, the exact numbers go
    if (pos) { out.latitude = pos.lat; out.longitude = pos.lon; }
    else if (posEmptied()) out.position_out = true;
    else if (typeof p.latitude === 'number') { out.latitude = p.latitude; out.longitude = p.longitude; }
    Object.keys(out).forEach(k => { if (out[k] === '' || out[k] == null) delete out[k]; });
    return out;
  }
  const githubUrl = () => { const u = webAddress(v('gh')); return u ? u.replace(/^http:/i, 'https:').replace(/\/+$/, '') : ''; };
  const code3 = k => v(k).trim().toUpperCase();
  const asked = id => { const q = QUESTIONS.find(x => x.id === id); return q && q.when() && !S.skip[id]; };

  function buildChoices() {
    const sections = [];
    for (const s of S.cat.sections) {
      const st = S.sec[s.id]; if (!st.on || count(st) === 0) continue;
      const own = st.own.map(o => ({ name: o.name, url: o.url }));
      sections.push({ id: s.id, nodes: Array.from(st.nodes), own_nodes: own });
    }
    const ownSections = S.own.filter(o => o.on && o.own.length).map(o => ({ name: o.name, own_nodes: o.own.map(x => ({ name: x.name, url: x.url })) }));
    const tools = {}; S.cat.tools.forEach(t => { tools[t.id] = !!S.tools[t.id]; });
    ['calendar', 'tasks', 'whatsapp', 'voice'].forEach(k => { if (!(k in tools)) tools[k] = !!S.tools[k]; });
    const a = {};
    const you = $('#f-you').value.trim(); if (you) a.user_name = you;
    a.user_units = $('#f-units').value; a.time_style = $('#f-clock').value;
    const langs = $('#f-lang').value.split(',').map(x => x.trim()).filter(Boolean); if (langs.length) a.user_languages = langs;
    moreAnswers(a);
    if (asked('voice') && v('voice')) {
      a.voice_engine = v('voice');
      if ((v('voice') === 'elevenlabs' || v('voice') === 'local') && v('elevenlabs_voice_id').trim()) a.elevenlabs_voice_id = v('elevenlabs_voice_id').trim();
    }
    if (asked('calendar') && S.calendar === 'add' && v('calid').trim()) a.google_calendar_id = v('calid').trim();
    if (asked('whatsapp') && v('wabrief') === 'yes' && v('wanumber').trim()) a.whatsapp_briefing_number = v('wanumber').trim();
    if (asked('sports') && (S.ans.leagues || []).length) {
      a.sports_leagues = S.ans.leagues.slice();
      if ((S.ans.teams || []).length) a.sports_teams = S.ans.teams.map(c => Object.assign({}, c.t)); // never cut: checkQs waits for six or fewer
    }
    if (asked('cinema')) Object.assign(a, cinemaAnswers());
    if (asked('rate') && v('rate')) {
      a.exchange_wanted = v('rate') === 'yes';
      if (a.exchange_wanted) { a.currency_base = code3('curfrom'); a.currency = code3('curto'); }
    }
    if (asked('github') && githubUrl()) a.github_url = githubUrl();
    const calendar = S.tools.calendar && asked('calendar') && S.calendar ? S.calendar : 'no';
    const out = { assistant_name: A(), place: placeOut(), sections, own_sections: ownSections, tools, ai_service: aiPicked(), ai_services: aiTicked(), calendar, answers: a };
    const screens = L.screensOut(S.screens); if (screens) out.screens = screens; // left out when none were found
    out.backdrops = L.backdropsOut(S.bd, S.bdUp, bdPlaces()); // a place left as it is is not sent
    out.backdrop_titles = L.titlesOut(bdPlaces(), S.bd, S.bdUp, S.cat.bdNow, S.bdTitle, S.bdNewTitle); // R-INS-67
    const photo = L.photoOut(S.ph, !!S.phUp); if (photo) out.assistant_photo = photo; // R-INS-68: left as it is: not sent
    // R-INS-90: the small words that changed, for the ticked nodes only; none changed: not sent
    const words = L.wordsOut(sections.flatMap(s => s.nodes), S.nw, S.cat.nodeWords);
    if (Object.keys(words).length) out.node_words = words;
    // step 19 (notes item 7): the menu lines that changed, for the entries offered only; none changed: not sent
    const lines = L.wordsOut(L.menuPlaces(sections, [], tools).map(p => p.key), S.mw, (S.cat || {}).menuPlaces);
    if (Object.keys(lines).length) out.menu_places = lines;
    // R-INS-88: the icon picture (read here, not by a helper: checks run this function on its own)
    const ico = typeof document !== 'undefined' && document.querySelector('input[name=app_icon]:checked');
    if (ico && ['head', 'robot'].includes(ico.value)) out.app_icon = ico.value;
    const films = typeof crChange === 'function' ? crChange() : null; // only what changed; asked for this way as this function is run on its own too
    if (films) out.city_record = films;
    const gone = typeof ownGone === 'function' ? ownGone() : []; // R-STP-49: the links the person took away on this page
    if (gone.length) out.own_gone = gone;
    return out;
  }
  // R-INS-88: the icon picture on step 1 (radio buttons app_icon)
  const pickedIcon = () => { const r = document.querySelector('input[name=app_icon]:checked'); return r ? L.iconOf(r.value) : ''; };
  function pickIcon(v) { $$('input[name=app_icon]').forEach(r => { r.checked = r.value === v; }); }
  const iconWords = v => ({ head: 'Head', robot: 'Robot' }[v] || 'Head');
  const pageState = () => ({ max: S.max, manual: !!(S.place && S.place.manual), units: S.unitsPicked, typed: S.bdTyped, skip: S.skip, ans: Object.assign({}, S.ans, cinemaByName()) });
  function voiceOut() {
    if (!(asked('voice') && v('voice') === 'local' && S.voice.sample_b64)) return null;
    return { sample_b64: S.voice.sample_b64, words: S.voice.words || '' };
  }
  // R-STP-51: a cinema ticked in the list is only a number there, and in the next list that number is another cinema. By its name
  // and address it stays the one the person ticked: for when the list goes (keepCinema) and in the kept progress (pageState)
  const cinemaList = () => (S.cinemas && S.cinemas.state === 'ok' ? S.cinemas.list : []);
  const cinemaTicked = () => (/^c\d+$/.test(v('cin')) && cinemaList()[+v('cin').slice(1)]) || null;
  const cinemaByName = () => { const c = cinemaTicked(); return c ? { cin: 'own', cinname: c.name, cinurl: c.url || v('cinurl') } : {}; };
  const keepCinema = () => { Object.assign(S.ans, cinemaByName()); };
  function cinemaAnswers() {
    const a = {}, got = cinemaList(), c = cinemaTicked(), pick = v('cin');
    if (c) {
      const url = c.url || webAddress(v('cinurl'));
      a.cinema_mode = 'single_theater'; a.cinema_name = c.name; if (url) a.cinema_theater_url = url;
    } else if (pick === 'all') {
      const all = got.filter(c => c.url).slice(0, CINEMAS_MAX).map(c => ({ name: c.name, url: c.url }));
      if (all.length) { a.cinema_mode = 'city'; a.cinema_theaters = all; }
    } else if (pick === 'own' && v('cinname').trim()) {
      a.cinema_mode = 'single_theater'; a.cinema_name = v('cinname').trim().slice(0, 60);
      const url = webAddress(v('cinurl')); if (url) a.cinema_theater_url = url;
    }
    if (a.cinema_mode && has('coming-soon')) { const u = webAddress(v('soonurl')); if (u) a.cinema_coming_soon_url = u; }
    return a;
  }
  function buildKeys() {
    const k = {};
    aiTicked().forEach(ai => { const key = aiKey(ai); if (KEY_NAMES[ai] && key) k[KEY_NAMES[ai]] = key; }); // empty: a saved key stays
    const search = $('#tavilykey').value.trim(); if (search) k.tavily_api_key = search; // optional; empty: a saved key stays
    // the online voice's key, or the own voice's optional backup key ('local'); empty: a saved key stays
    if (asked('voice') && (v('voice') === 'elevenlabs' || v('voice') === 'local') && v('elevenlabs_key').trim()) k.elevenlabs_api_key = v('elevenlabs_key').trim();
    if (asked('calendar') && (S.calendar === 'read' || S.calendar === 'add') && v('calurls').trim()) k.google_calendar_urls = v('calurls').trim();
    if (asked('calendar') && S.calendar === 'add' && S.keyFile) k.google_key_file = S.keyFile;
    if (asked('broker') && (has('webull-main') || has('webull-crypto'))) {
      if (v('webull_key').trim()) k.webull_app_key = v('webull_key').trim();
      if (v('webull_secret').trim()) k.webull_app_secret = v('webull_secret').trim();
    }
    if (asked('sports') && v('sports_key').trim()) k.highlightly_api_key = v('sports_key').trim(); // R-VLC-13; empty: a saved key stays
    return k;
  }
  function wipeKeys() {
    if (S.k2) k2WipeKeys();
    $$('#keys input, #tavilykey').forEach(i => { i.value = ''; i.type = 'password'; });
    ['elevenlabs_key', 'calurls', 'webull_key', 'webull_secret', 'sports_key'].forEach(n => { S.ans[n] = ''; });
    S.keyFile = ''; S.keyFileName = ''; S.voice = {};
    $$('#qs input[type=password], #qs input[type=file], #qs textarea').forEach(i => { i.value = ''; });
  }
  let progressTimer = null;
  function saveProgress() {
    if (S.k2) return Promise.resolve(); // the owner's page keeps nothing before Save
    if (!S.cat || S.gone || S.busy || S.step === STEP.DONE) return Promise.resolve();
    clearTimeout(progressTimer);
    return api('/api/progress', L.progressBody(buildChoices(), pageState())).catch(() => {});
  }
  const saveSoon = () => { clearTimeout(progressTimer); progressTimer = setTimeout(saveProgress, 400); };
  document.addEventListener('change', e => { if (e.target.name === 'app_icon') saveSoon(); }); // kept at once

  // ---- step 8: the summary (keys only ever as "typed (hidden)")
  function renderSum() {
    if (S.k2) { k2RenderSum(); return; }
    const ais = aiTicked(), first = aiPicked(), rows = [];
    rows.push(['Assistant name', esc(A()), 0]); // no Change: Setup's window asked it
    rows.push(['Icon', esc(iconWords(pickedIcon())), STEP.NAME]); // R-INS-88
    rows.push(['Your city', S.place ? esc(S.place.label) : '<span class="warn">Not picked yet</span>', STEP.CITY]);
    if (crSum()) rows.push(['Films and local news', crSum(), STEP.CITY]); // only when something there is changed
    if (S.screens.length) rows.push(['Screens', S.screens.map(s => `<span class="chip">${esc(s.label)}, ${esc(L.num(s.inches))} inches</span>`).join(''), STEP.CITY]);
    const u = used();
    rows.push(['Sections', u.length ? u.map(x => `<div><b>${esc(secName(x.def))}</b>: ${sectionNodes(x.def).filter(n => x.st.nodes.has(n.id)).map(n =>
      `<span class="chip">${esc(fill(n.name))}</span>`).join('')}${x.st.own.map(o => `<span class="chip">${esc(o.name)} (your own)</span>`).join('')}</div>`).join('') : 'None ticked. Home still shows.', STEP.PICK]);
    const tl = S.cat.tools.filter(t => S.tools[t.id]).map(t => t.name);
    rows.push(['Everyday tools', 'Home' + (tl.length ? ', ' + esc(tl.join(', ')) : ''), STEP.PICK]);
    // the AIs are ticked on step 3, their keys typed on Connect: each row's Change goes where it is changed
    rows.push(['AI', ais.length ? ais.map(id => `<span class="chip">${esc(aiName(id))}${ais.length > 1 && id === first ? ' (answers first)' : ''}</span>`).join('')
      : '<span class="warn">Not chosen yet</span>', STEP.AIS]);
    if (ais.length) rows.push(['AI keys', ais.map(id => `<div><b>${esc(aiName(id))}</b> ` +
      (aiKey(id) ? '<span class="chip">Key typed (hidden)</span>' : isSaved(KEY_NAMES[id]) ? '<span class="chip">Key saved before (kept)</span>' : '<span class="warn">No key typed. Unless one was saved before, ' + esc(A()) + ' cannot use it.</span>') + '</div>').join(''), STEP.CONNECT]);
    rows.push(['Web search', $('#tavilykey').value.trim() ? 'Tavily <span class="chip">Key typed (hidden)</span>'
      : isSaved('tavily_api_key') ? 'Tavily <span class="chip">Key saved before (kept)</span>'
      : 'No key typed: unless one was saved before, each search opens DuckDuckGo in a browser window', STEP.CONNECT]);
    const qa = [], qs = QUESTIONS.filter(q => q.when());
    for (const q of qs) {
      if (S.skip[q.id]) { qa.push(fill(q.title) + ': skipped, for later'); continue; }
      qa.push(fill(q.title) + ': ' + (answerWords(q.id) || 'not answered, for later'));
    }
    if (qa.length) rows.push(['Your answers', `<ul>${qa.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`, STEP.CONNECT]);
    rows.push(['Backdrops', esc(backdropWords()), STEP.BACKDROPS]);
    // R-INS-90: the small words that change; an emptied box shows the word the node came with
    const nwOut = L.wordsOut(u.flatMap(x => Array.from(x.st.nodes)), S.nw, (S.cat || {}).nodeWords);
    const nwIds = Object.keys(nwOut);
    const nwName = id => { for (const x of u) { const n = x.def.nodes.find(m => m.id === id); if (n) return fill(n.name); } return id; };
    if (nwIds.length) rows.push(['Small words', nwIds.map(id => `<span class="chip">${esc(nwName(id) + ': ' + (nwOut[id] || 'the word it came with'))}</span>`).join(''), STEP.BACKDROPS]);
    // step 19 (notes item 7): the menu lines that change; an emptied box shows the line the entry came with
    const mwList = mwPlaces(), mwOut = L.wordsOut(mwList.map(p => p.key), S.mw, (S.cat || {}).menuPlaces);
    const mwIds = Object.keys(mwOut);
    if (mwIds.length) rows.push(['Menu lines', mwIds.map(id => `<span class="chip">${esc((mwList.find(p => p.key === id) || { name: id }).name + ': ' + (mwOut[id] || 'the line it came with'))}</span>`).join(''), STEP.BACKDROPS]);
    $('#sum').innerHTML = rows.map(([k, val, step]) => `<dt>${k}</dt><dd>${val}</dd><dd>${step ? `<button type="button" class="btn sm" data-go="${step}" aria-label="Change ${k}">Change</button>` : ''}</dd>`).join('');
  }
  function answerWords(id) {
    const c = buildChoices().answers, k = buildKeys();
    switch (id) {
      case 'voice': return v('voice') === 'local' ? L.voiceSummary(S.cat.voiceSaved, S.voice.sample_b64 ? S.voice.name : '') +
        (k.elevenlabs_api_key ? '; ElevenLabs backup key typed (hidden)' : isSaved('elevenlabs_api_key') ? '; ElevenLabs backup: the key saved before' : '; no ElevenLabs backup') :v('voice') === 'elevenlabs' ? 'online voice' + (k.elevenlabs_api_key ? ', key typed (hidden)' : isSaved('elevenlabs_api_key') ? ', key saved before (kept)' : ', no key yet') : '';
      case 'calendar': return ({ read: 'read your calendar', add: 'read it and add events', no: 'no calendar' })[S.calendar] ? ({ read: 'read your calendar', add: 'read it and add events', no: 'no calendar' })[S.calendar]
        + (k.google_calendar_urls ? ', secret address typed (hidden)' : S.calendar !== 'no' && isSaved('google_calendar_urls') ? ', secret address saved before (kept)' : '')
        + (S.calendar === 'add' ? (k.google_key_file ? ', key file chosen (hidden)' : isSaved('google_service_account') ? ', key file saved before (kept)' : ', no key file yet') + (c.google_calendar_id ? ', calendar ' + c.google_calendar_id : ', calendar name missing') : '') : '';
      case 'whatsapp': return 'phone linked at first start' + (c.whatsapp_briefing_number ? ', morning brief to ' + c.whatsapp_briefing_number : v('wabrief') === 'no' ? ', no morning brief' : '');
      case 'sports': {
        const kw = k.highlightly_api_key ? 'sports key typed (hidden)' : isSaved('highlightly_api_key') ? 'sports key saved before (kept)' : 'no sports key yet';
        // a team an earlier setup saved and not matched is named as such: it stays saved as it is (R-VLC-19)
        const name = t => str(t.name) + (L.isNewTeam(t) ? '' : ' (picked at an earlier setup, kept as it is)');
        return c.sports_leagues ? c.sports_leagues.length + (c.sports_leagues.length === 1 ? ' league' : ' leagues') +
          (c.sports_teams ? ', teams: ' + c.sports_teams.map(name).join(', ') : ', no teams picked yet') + '; ' + kw : '';
      }
      case 'cinema': {
        if (c.cinema_mode === 'city') return 'every cinema listed (' + c.cinema_theaters.length + ')';
        if (c.cinema_name) return c.cinema_name + (c.cinema_theater_url ? '' : ' (no showtimes address yet)');
        const cs = S.cat.cinemaSaved; // nothing new picked: Finish keeps the cinema saved before (R-INS-54)
        if (v('cin') === 'all' && !(cs && cs.mode === 'city')) return 'every cinema listed: none can be saved yet. See Connect' + (cs ? '. Kept until then: ' + cs.name : '');
        return cs ? (cs.mode === 'city' ? 'every cinema listed, as saved before (kept)' : cs.name + ', saved before (kept)') : '';
      }
      case 'rate': return c.exchange_wanted === true ? (c.currency_base || '?') + ' to ' + (c.currency || '?') : c.exchange_wanted === false ? 'no' : '';
      case 'github': return c.github_url || '';
      case 'broker': {
        const wb = has('webull-main') || has('webull-crypto');
        const wbHeld = (k.webull_app_key || isSaved('webull_app_key')) && (k.webull_app_secret || isSaved('webull_app_secret')); // typed now or saved before
        return (wb ? (k.webull_app_key && k.webull_app_secret ? 'Webull keys typed (hidden), ' : wbHeld ? 'Webull keys saved before (kept), ' : 'Webull keys not typed yet, ') : '') + 'reads only';
      }
    }
    return '';
  }
  $('#sum').addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b) go(+b.dataset.go); });

  // ---- checks before moving on
  function check(step) {
    if (S.k2) return k2Check(step); // the owner's page: nothing on the page is required (R-PRV-34)
    if (step === 2) {
      if (!S.place && !$('#city-manual').hidden) {
        const mc = $('#m-city').value.trim(), mr = $('#m-region').value.trim(), mk = $('#m-country').value.trim();
        if (mc && mk) setPlace({ name: mc, region: mr, country: mk, label: [mc, mr, mk].filter(Boolean).join(', ') }, true);
        else { $('#city-err').textContent = 'Please type at least your city and country.'; (mc ? $('#m-country') : $('#m-city')).focus(); return false; }
      }
      const ok = !!S.place;
      $('#city').setAttribute('aria-invalid', String(!ok));
      $('#city-err').textContent = ok ? '' : ($('#city').value.trim() ? 'Please pick your place from the list, so ' + A() + ' knows which one you mean.' : 'Please type your city.');
      if (!ok) { $('#city').focus(); return false; }
      const pos = readPosition();
      $('#c-pos-err').textContent = pos === null ? emptyWords() : pos ? '' : L.posOf($('#c-pos').value) ? 'Your city\'s position is not a real one.'
        : 'Write it as two numbers with decimal points and a comma between them, for example 51.5, -0.12 or 51.0, 5.0.';
      $('#c-pos-err').className = pos === false ? 'bad' : '';
      if (pos === false) { $('#c-pos').focus(); return false; }
      const bad = L.screenProblems(S.screens);
      renderScreens(bad);
      if (bad.length) { const f = document.getElementById('scr-' + bad[0].field + '-' + bad[0].i); if (f) f.focus(); say(bad[0].words); return false; }
      return crOk();
    }
    if (step === STEP.AIS) { // the step-3 rule (1.1.2): at least one AI
      const ok = aiTicked().length > 0;
      $('#ai-err').textContent = ok ? '' : 'Please tick at least one AI.';
      if (!ok) { const r = document.querySelector('input[name=ai]:not(:disabled)'); if (r) r.focus(); return false; }
      return true;
    }
    if (step === STEP.PICK && !S.cat) return false;
    if (step === STEP.READY) {
      tickCheck();
      if (!S.readTick) { $('#readtick-err').textContent = 'Tick "I have read this list" first.'; $('#readtick').focus(); return false; }
      return true;
    }
    if (step === STEP.CONNECT) return keyed() && checkQs();
    if (step === STEP.BACKDROPS) return checkBackdrops();
    if (step === STEP.FINISH && cinemaBox()) { go(STEP.CONNECT); return checkQs(); } // the menu can pass Connect by
    return true;
  }
  // R1 (1.1.2): Connect goes on only when at least one ticked AI has its key typed now or saved before in this copy;
  // the others may stay without one. The server's Finish refuses with the same words.
  function keyed() {
    const t = aiTicked(), ok = t.some(id => !!aiKey(id) || isSaved(KEY_NAMES[id]));
    $('#key-err').textContent = ok ? '' : L.noKeyWords(t.map(aiName));
    if (!ok) { const f = document.getElementById('aikey-' + t[0]); if (f) f.focus(); }
    return ok;
  }
  // a photo or video still on its way holds the backdrop step
  function checkBackdrops() {
    if (!Object.keys(S.bdSending).some(k => S.bdSending[k])) return true;
    say('Wait until your photo or video has been sent.'); const f = $('#bd input[type=file][disabled]'); if (f) f.scrollIntoView({ block: 'nearest' });
    return false;
  }
  // a cinema address the browser cannot read is said, never left out in silence: the box it stands in, or ''
  function cinemaBox() {
    if (!asked('cinema')) return '';
    const c = cinemaTicked(), unread = k => v(k).trim() && !webAddress(v(k));
    if ((c ? !c.url : v('cin') === 'own') && unread('cinurl')) return 'q-cinurl';
    return has('coming-soon') && v('cin') && unread('soonurl') ? 'q-soonurl' : '';
  }
  function checkQs() {
    const bad = (id, words, focus) => { const e = document.getElementById(id); if (e) e.textContent = words; const f = document.getElementById(focus); if (f) f.focus(); return false; };
    if (asked('rate') && v('rate') === 'yes') {
      const okc = x => /^[A-Z]{3}$/.test(x);
      if (!okc(code3('curfrom')) || !okc(code3('curto'))) return bad('q-rate-err', 'Type two currency codes of 3 letters each, for example USD and EUR.', okc(code3('curfrom')) ? 'q-curto' : 'q-curfrom');
    }
    if (asked('sports') && L.teamsProblem(S.ans.teams, S.cat.leagues)) return bad('q-sports-err', L.teamsProblem(S.ans.teams, S.cat.leagues), 'q-saved-team-0');
    if (asked('sports') && L.leaguesProblem(S.ans.leagues)) return bad('q-sports-err', L.leaguesProblem(S.ans.leagues), 'q-sports-err');
    if (asked('github') && v('gh').trim() && !/^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9-]{0,38}(\/[A-Za-z0-9._-]{1,100})?$/.test(githubUrl()))
      return bad('q-gh-err', 'Type your GitHub address, for example github.com/your-name.', 'q-gh');
    const unread = cinemaBox();
    if (unread) return bad('q-cinema-err', 'That web address cannot be read. Type it like example.com/showtimes, or empty the box.', unread);
    if (asked('voice') && v('voice') === 'local') {
      const words = L.wordsProblem(S.voice.words, !!S.voice.sample_b64, S.cat.voiceSaved.recording && S.cat.voiceSaved.words);
      if (words) {
        S.voice.wordsErr = words; const e = $('#q-voicewords-err'); if (e) e.textContent = words;
        const f = S.voice.sample_b64 ? $('#q-voicewords') : $('#q-voicewav'); if (f) f.focus();
        return false;
      }
    }
    if (asked('calendar') && S.calendar === 'add' && !v('calid').trim()) {
      const f = document.getElementById('q-calid'); if (f) { f.setAttribute('aria-invalid', 'true'); f.focus(); }
      say("Adding events needs your calendar's name. Type it, or skip the calendar for now."); return false;
    }
    return true;
  }

  // ---- moving between steps
  const TITLES = { [STEP.NAME]: 'Name', [STEP.CITY]: 'Your city', [STEP.AIS]: 'Your AIs', [STEP.PICK]: 'What it does', [STEP.READY]: 'Get ready',
    [STEP.CONNECT]: 'Connect', [STEP.BACKDROPS]: 'Backdrops', [STEP.FINISH]: 'Finish', [STEP.DONE]: 'Done' };
  function names() {
    $$('.aname').forEach(x => { x.textContent = A(); });
    // Settings calls itself Settings (screenshot fix 9); Setup keeps its own words
    const named = S.cat && S.cat.name, settings = named ? A() + ' Settings' : 'Settings';
    $('#brand').textContent = S.settings ? settings : named ? A() + ' setup' : 'Setup';
    document.title = S.settings ? settings : named ? A() + ' setup' : 'Assistant setup';
    $('#fromcity-wait').hidden = !!S.place;
    $$('#fromcity .in').forEach(i => { i.placeholder = i.dataset.ph; });
  }
  function go(n) {
    if (S.busy) return; // nothing moves while Finish is saving
    names();
    tickCheck(); // a list changed since the tick clears it before the gate is asked
    n = L.gate(n, S.readTick, aiOk()); // past Your AIs only with an AI ticked; Connect, Finish and Done only after "I have read this list"
    n = L.planStop(n, S); // before the install the page ends at the list
    if (L.skipsReady(S) && n === STEP.READY) n = S.step > STEP.READY ? STEP.PICK : STEP.CONNECT; // Settings and the page after the install skip Get ready
    if (S.step !== n && S.step < STEP.DONE) saveSoon();
    S.step = n; S.max = Math.max(S.max, Math.min(n, STEPS));
    $$('[data-step]').forEach(s => { s.hidden = +s.dataset.step !== n; });
    if (n === STEP.CITY) { renderScreens(); crShow(); }
    if (n === STEP.AIS) { renderAi(); showAis(); }
    if (n === STEP.PICK) { renderPicker(); renderTools(); }
    if (n === STEP.READY) { renderHandy(); $('#readtick-err').textContent = ''; }
    $('#ready-when').hidden = !S.plan; // before the install the boxes for these are still to come
    $('#readtick-d').textContent = (S.plan ? 'Install' : 'Next') + ' works once you tick this.';
    if (n === STEP.CONNECT) { renderAi(); showAis(); renderQs(); }
    if (n === STEP.BACKDROPS) renderBackdrops();
    if (n === STEP.FINISH) { $('#finish-err').hidden = true; renderSum(); }
    $$('#menu [data-go]').forEach(b => {
      const k = +b.dataset.go;
      if (k === n) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    $('#prog').className = 'p' + Math.min(n, STEPS);
    $('#next').disabled = S.gone || !S.cat; // nothing can be saved before the catalog (and its notice) is shown
    $('#back').disabled = n === STEP.NAME || S.gone;
    $('#back').hidden = n === STEP.DONE; $('#next').hidden = n === STEP.DONE; $('#navmid').hidden = n === STEP.DONE;
    menuState(); // the menu, and Next on Get ready until the tick
    $('#next').textContent = L.nextLabel(n, S);
    $('#navmid').textContent = n === STEP.FINISH ? (S.settings ? 'Save checks any AI key you typed, then saves your changes.' : 'Finish checks your AI keys and saves your setup.')
      : S.plan && n === STEP.READY ? 'Nothing is installed until you press Install.' : 'Your answers stay when you go back.';
    markAll(); // R-INS-59: every answer on this step says Saved or Not saved
    const h = document.getElementById('h1-' + n); if (h) h.focus();
    $('#steps').scrollTop = 0; // a step opens at its top; it scrolls in its own area (fit-setup.css)
    const at = $('#menu [aria-current]'); if (at) at.scrollIntoView({ block: 'nearest' });
    window.scrollTo(0, 0);
    say(n === STEP.DONE ? 'Done' : S.settings ? 'Settings: ' + TITLES[n] : 'Step ' + n + ' of ' + STEPS + ': ' + TITLES[n]);
  }
  // the person's own links the browser itself cannot read: a click on one opens nothing. The marks nobody can see never count:
  // the home page takes them out before the click (services/own_links.py _MARKS)
  const MARKS = /[\x00-\x08\x0e-\x1b\x7f\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]/g;
  const opens = url => { try { return !!new URL(url.replace(MARKS, '')); } catch (_) { return false; } };
  const deadLinks = () => used().flatMap(x => x.st.own.filter(o => !opens(o.url)).map(o => secName(x.def) + ': ' + o.name + ' needs a web page address, such as https://example.com.'));
  // the button by the name it has now; notes: the box also lists what needs no fixing
  const fixIt = notes => ' Fix what ' + (notes ? 'was not saved' : 'is listed above') + ', then press ' + $('#next').textContent + ' again.';
  // the menu goes round Next's check: a text in the position box that is not taken stops Save and Install too
  const posOk = () => { if (!S.place || readPosition() !== false) return true; go(STEP.CITY); return check(STEP.CITY); };
  async function finish() {
    if (S.k2) { await k2Finish(); return; } // the owner's page: only what changed is sent (R-PRV-48)
    if (S.busy || S.gone) return;
    const ais = aiTicked();
    if (!ais.length) { go(STEP.AIS); check(STEP.AIS); return; } // the step-3 rule
    if (!keyed()) { go(STEP.CONNECT); keyed(); return; } // R1: one ticked AI with its key typed or saved before
    if (!checkQs()) { go(STEP.CONNECT); checkQs(); return; } // a recording without its words would be refused
    if (!checkBackdrops()) { go(STEP.BACKDROPS); return; } // a file still on its way would be refused
    if (!posOk()) return;
    if (!crOk()) return; // a time that is no time would be refused
    const dead = deadLinks(), al = $('#f-alerts').value.trim();
    if (LOGIN.test(al)) dead.push('Water, power and gas alerts needs a web page address, such as https://example.com.');
    if (dead.length) { $('#navmid').textContent = failBox({ problems: dead }, '', '') + '.' + fixIt(); return; } // read from the file: the box takes none
    S.busy = true; clearTimeout(progressTimer);
    $$('#menu [data-go], #sum button').forEach(b => { b.disabled = true; });
    $('#next').disabled = true; $('#back').disabled = true; $('#panel').setAttribute('aria-busy', 'true');
    $('#next').textContent = 'Saving…'; $('#navmid').textContent = 'Please wait: this can take up to two minutes.';
    $('#finish-err').hidden = true;
    const typed = ais.filter(id => aiKey(id)).map(aiName);
    const wait = $('#wait'); $('#wait-words').textContent = L.waitWords(typed); wait.hidden = false;
    say('Saving. ' + L.waitWords(typed));
    const own = crLeft(), places = S.place ? placesAfter() : null;
    const r = await sendSave(L.finishBody(buildChoices(), buildKeys(), voiceOut()));
    if (places) placeSaved(places, L.answered(r)); // stored, also when a key was then refused
    S.busy = false; wait.hidden = true; $('#panel').removeAttribute('aria-busy');
    if (r && r.status === 200 && r.data.ok === true) { wipeKeys(); doneWords(r.data, own); go(STEP.DONE); return; }
    menuState(); $$('#sum button').forEach(b => { b.disabled = false; });
    $('#next').disabled = S.gone; $('#back').disabled = S.gone; $('#next').textContent = L.nextLabel(STEP.FINISH, S);
    const d = L.answered(r), words = d ? str(d.words || d.key_words) || L.finishProblem(r.status) : '';
    const notes = L.savedPart(d) ? L.doneParts(d).notes : [];
    const head = failBox(d, words, d ? 'Setup could not save your choices.' : 'No proper answer came from Setup.', notes);
    $('#navmid').textContent = head + '.' + (S.gone ? '' : d ? fixIt(notes.length > 0) : ' Press ' + $('#next').textContent + ' again.');
  }
  // a Save sent, on both pages; after one that failed, "Films and local news" is read again before Save can be pressed again.
  // Returns what api gave, null when no answer came
  async function sendSave(body) {
    let r = null;
    try { r = await api('/api/finish', body); } catch (e) { if (e.message === 'refused') r = { status: 403, data: {} }; }
    const d = L.answered(r);
    S.partSaved = !!L.savedPart(d) || S.partSaved || (!d && 'maybe');
    if (!(d && d.ok === true)) await crReread(!!d && d.settings_saved === true);
    return r;
  }
  const FOUND = 'What Setup found and set up';
  // the box after a Save that failed, on both pages: what was saved all the same, then why the rest was not. d: the answer
  // (L.answered); words: a reason beside its list; otherwise: what is said when there is no reason at all; notes: what the last
  // page would say, as it does not come now. Returns the box's first words
  function failBox(d, words, otherwise, notes = []) {
    const kept = L.savedPart(d), why = list((d || {}).problems).map(str).filter(Boolean).concat(kept ? L.doneParts(d).notSaved : []), box = $('#finish-err');
    const head = !d ? 'It is not known if everything was saved' : kept ? 'Not everything was saved'
      : S.partSaved === true ? 'Nothing more was saved' : S.partSaved ? 'Nothing was saved this time' : 'Nothing was saved'; // after an earlier Save that saved a part, or may have
    box.innerHTML = `<b>${head}${S.partSaved ? '' : ' yet'}</b>${kept ? `<span>${esc(kept)}</span>` : ''}${words ? `<span>${esc(words)}</span>` : ''}` +
      (why.length ? `${kept ? '<span>Not saved:</span>' : ''}<ul>${why.map(p => `<li>${esc(p)}</li>`).join('')}</ul>` : words ? '' : `<span>${otherwise}${S.gone ? '' : ' Please try again.'}</span>`) +
      (notes.length ? `<span>${FOUND}:</span><ul>${notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : '');
    box.hidden = false; box.scrollIntoView({ block: 'nearest' }); $('#next').focus();
    return head;
  }
  // Install on "Have these ready", before the install (R-INS-49): the choices are kept (never a key) and Setup goes on
  async function planDone() {
    if (S.busy || S.gone) return;
    if (!aiOk()) { go(STEP.AIS); check(STEP.AIS); return; } // the step-3 rule: one AI at least, before anything is kept
    if (!posOk()) return;
    S.busy = true; clearTimeout(progressTimer);
    $('#next').disabled = true; $('#back').disabled = true; $('#next').textContent = 'Keeping your choices…';
    let r = null;
    try { r = await api('/api/plan-done', L.progressBody(buildChoices(), pageState())); } catch (_) { r = null; }
    S.busy = false;
    if (r && r.status === 200 && r.data.ok === true) {
      $('#h1-' + STEP.DONE).textContent = 'Setup is installing ' + A() + ' now';
      $('#done-words').innerHTML = '<p class="lead">Your choices are kept, and you have read what to have ready. Setup now puts the app on this computer ' +
        'and gets what it needs. This page opens again by itself when that is done, for your keys and the rest.</p>';
      $('#done-close').textContent = 'You can close this tab now. The Setup window carries on by itself.';
      $$('[data-step="' + STEP.DONE + '"] .lead').forEach(p => { if (!p.closest('#done-words')) p.hidden = true; });
      go(STEP.DONE); return;
    }
    menuState(); $('#back').disabled = S.gone; $('#next').textContent = L.nextLabel(STEP.READY, S);
    $('#readtick-err').textContent = 'Setup could not keep your choices just now, so nothing was installed. Press Install again.'; showErr();
  }
  // the last page's first line, and its list of what was not saved, by the page itself (crLeft) and then by the server, on both pages
  const PART_SAVED = 'Not every choice was saved. What was not is listed below; the rest is saved.';
  const doneLead = words => $$('[data-step="' + STEP.DONE + '"] .lead').forEach(p => { if (!p.closest('#done-words')) p.textContent = words; });
  const doneLeft = left => (left.length ? `<h2 id="done-left">Not saved</h2><ul class="warn" aria-labelledby="done-left">${left.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : '');
  function doneWords(d, own) {
    const p = L.doneParts(d), left = own.concat(p.notSaved);
    if (left.length) doneLead(PART_SAVED);
    let h = doneLeft(left);
    if (p.saved.length) h += `<p>Kept in Windows' password safe, and wiped from this page: ${esc(p.saved.join(', '))}.</p>`;
    if (p.words) h += `<p>${esc(p.words)}</p>`;
    if (p.notChecked) h += `<p class="warn">An AI key could not be checked just now (no internet, or the service did not answer). It is kept. If it is wrong, ${esc(A())}'s first answer fails; open Settings (Start menu, or its Settings button) and type the right key to replace it.</p>`;
    if (p.notes.length) h += `<h2 id="done-found">${FOUND}</h2><ul aria-labelledby="done-found">${p.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>`;
    if (p.missing.length) h += `<h2 id="done-missing">Still to add (open Settings to add them: Start menu, or the assistant's Settings button)</h2><ul class="warn" aria-labelledby="done-missing">${p.missing.map(n => `<li>${esc(n.charAt(0).toUpperCase() + n.slice(1))}</li>`).join('')}</ul>`;
    h += `<p>The sections you ticked will be in the menu when ${esc(A())} starts.</p>`;
    $('#done-words').innerHTML = h;
  }
  const showErr = () => { const e = $$('[data-step="' + S.step + '"] .err').find(x => x.textContent && x.offsetParent); if (e) e.scrollIntoView({ block: 'nearest' }); };
  $('#next').addEventListener('click', () => {
    if (S.gone || S.busy) return;
    if (!check(S.step)) { showErr(); return; }
    if (S.step === STEP.FINISH) { finish(); return; }
    if (S.plan && S.step === STEP.READY) { planDone(); return; }
    go(S.step + 1);
  });
  $('#back').addEventListener('click', () => { if (!S.busy) go(Math.max(STEP.NAME, S.step - 1)); });
  $('#menu').addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b && !b.disabled && !S.busy) go(+b.dataset.go); });
  $('#aname').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('#next').click(); } });
