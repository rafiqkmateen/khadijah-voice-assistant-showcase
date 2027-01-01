'use strict';
// The "Saved" and "Not saved" marks, and the saved progress put back into the page.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- R-INS-59: "Saved" or "Not saved", large, inside every answer box and on every saved radio button or tick.
  // Saved means saved in this copy (config.json, the key store, the voice files, the backdrops), never a page's progress.
  function boxMark(el, state) {
    if (!el || !el.parentNode) return;
    let w = el.parentNode;
    if (!w.classList || !w.classList.contains('svwrap')) { // wrapped once, when drawn, before anything is focused
      w = document.createElement('span'); w.className = 'svwrap' + (el.tagName === 'TEXTAREA' ? ' svarea' : el.tagName === 'SELECT' ? ' svsel' : '');
      Array.from(el.classList).filter(c => /^w\d+$/.test(c)).forEach(c => { el.classList.remove(c); w.classList.add(c); });
      el.parentNode.insertBefore(w, el); w.appendChild(el);
    }
    let b = w.querySelector(':scope > .sv');
    if (!b) {
      b = document.createElement('span'); b.id = (el.id || 'box' + Math.random().toString(36).slice(2)) + '-sv'; w.appendChild(b);
      el.setAttribute('aria-describedby', ((el.getAttribute('aria-describedby') || '') + ' ' + b.id).trim());
    }
    b.className = 'sv ' + state; b.textContent = L.SV_WORDS[state]; b.hidden = state === 'quiet';
    el.classList.toggle('saved', state === 'saved');
  }
  function optMark(input, saved) {
    const lab = input && (input.closest('label') || (input.id && document.querySelector(`label[for="${input.id}"]`))); if (!lab) return;
    let b = lab.querySelector('.sv');
    if (!saved) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement('span'); (lab.querySelector(':scope > b') || lab).appendChild(b); }
    b.className = 'sv saved'; b.textContent = L.SV_WORDS.saved;
  }
  function groupNone(head, none) {
    if (!head) return;
    let b = head.querySelector(':scope > .sv.group');
    if (!none) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement('span'); head.appendChild(b); }
    b.className = 'sv none group'; b.textContent = L.SV_WORDS.none;
  }
  const legendOf = sel => { const i = typeof sel === 'string' ? $(sel) : sel, fs = i && i.closest('fieldset'); return fs ? fs.querySelector('legend') : null; };
  function markRadios(sel, savedVal) { // the saved one is marked; a question with nothing saved says so by its title
    const inputs = $$(sel); if (!inputs.length) return;
    const has = savedVal !== undefined && savedVal !== null && savedVal !== '';
    inputs.forEach(i => optMark(i, has && i.value === String(savedVal)));
    groupNone(legendOf(inputs[0]), !has);
  }
  function markTicks(inputs, savedOne, any, head) {
    inputs.forEach(i => optMark(i, any && savedOne(i)));
    groupNone(head, !any);
  }
  // step 19, notes item 6: a Show button appears only once something is typed in its key box (a saved key is never on the
  // page, so there is nothing to show); an emptied box hides it again and hides its letters
  function keyShows() {
    $$('.keyrow button').forEach(b => {
      const id = b.dataset.show || b.dataset.showkey, inp = id && document.getElementById(id); if (!inp) return;
      const typed = !!str(inp.value).trim();
      b.hidden = !typed;
      if (!typed && inp.type !== 'password') { inp.type = 'password'; b.textContent = 'Show'; b.setAttribute('aria-pressed', 'false'); }
    });
  }
  function markAll() {
    keyShows();
    if (!S.cat) return;
    try { markEvery(); } catch (_) { /* a fault in a mark never stops a step from being drawn */ }
  }
  function markEvery() {
    const sv = S.sv, ans = sv ? sv.ans : {};
    // keeps: an emptied box keeps the saved value at Save, so it still says Saved (audit 1.0.4, finding 3)
    const box = (el, saved, keeps) => boxMark(el, L.svText(el && el.value, saved, keeps));
    // a key, file or words box: Saved only while one is stored and nothing new is typed or picked (finding 2)
    const filled = el => !!el && (!!str(el.value).trim() || !!(el.files && el.files.length));
    const key = (el, stored, changed) => boxMark(el, L.svKey(stored, changed === undefined ? filled(el) : changed));
    // step 1 and 2: the name, the city and what it gave, about you, and (Settings) more about you and the folders
    const sp = sv && sv.place;
    box($('#aname'), sv && sv.name);
    markRadios('input[name=app_icon]', S.cat.appIcon); // R-INS-88: the saved icon picture, from its own file
    const cityState = S.place && sp && L.svText(S.place.name, sp.name) === 'saved' && (!sp.country || L.svText(S.place.country, sp.country) === 'saved') ? 'saved' : 'none';
    boxMark($('#city'), cityState); boxMark($('#c-place'), cityState);
    box($('#c-country'), sp && sp.country ? sp.country + (sp.country_code ? ' (' + sp.country_code + ')' : '') : '');
    box($('#c-tz'), sp && sp.timezone);
    const pos = $('#c-pos'); boxMark(pos, S.place && pos && !pos.value.trim() && (posUnknown() || posStays()) ? 'quiet' : L.svPos(pos && pos.value, sp && sp.latitude, sp && sp.longitude)); // quiet: the words under the empty box say it
    const ex = L.savedExtras(sv, S.place); box($('#c-papers'), ex.papers); box($('#c-act'), ex.act); box($('#f-alerts'), ex.alerts); // 1.0.5
    $$('#screens input[data-scr]').forEach(i => { const s = S.screens[+i.dataset.scr];
      boxMark(i, s && sv ? L.svScreen(s, sv.screens, i.dataset.k) : 'none'); }); // scr-label-N and scr-inches-N
    box($('#f-you'), sv && sv.about.you, true); box($('#f-units'), sv && sv.about.units);
    box($('#f-clock'), sv && sv.about.clock); box($('#f-lang'), sv && sv.about.langs, true);
    ['#f-address', '#f-wake', '#f-spell', '#f-todo'].forEach(id => box($(id), sv && sv.more[id.slice(1)], true));
    crMarks(); // films and local news
    // step 4: the sections, their nodes and the everyday tools
    const secSaved = id => { const x = secById(id); return !!(sv && (sv.sections[id] || (x && x.own && sv.own.includes(x.def.name)))); };
    markTicks($$('#picker input[data-act=sec]'), i => secSaved(i.dataset.s), !!sv, $('#secs-h'));
    markTicks($$('#picker input[data-act=node]'), i => !!(sv && (sv.sections[i.dataset.s] || []).includes(i.dataset.n)), !!sv, null);
    markTicks($$('#tools input[data-act=tool]'), i => !!(sv && sv.tools[i.dataset.t]), !!sv, $('#tools-h'));
    // step 3: the AIs; step 6: their keys, web search, then the questions
    markTicks($$('input[name=ai]'), i => !!(sv && sv.ais.includes(i.value)), !!(sv && sv.ais.length), legendOf('input[name=ai]'));
    markRadios('input[name=aifirst]', sv && sv.ai);
    $$('#keys input[id^="aikey-"]').forEach(i => key(i, isSaved(KEY_NAMES[i.id.slice(6)])));
    key($('#tavilykey'), isSaved('tavily_api_key'));
    // an empty answer box is not sent, so what is saved stays; the two currencies are needed when the rate is on
    ['elevenlabs_voice_id', 'calid', 'wanumber', 'gh', 'cinname', 'cinurl', 'soonurl'].forEach(n => box(document.getElementById('q-' + n), ans[n], true));
    ['curfrom', 'curto'].forEach(n => box(document.getElementById('q-' + n), ans[n]));
    Object.keys(SECRET_KEYS).forEach(n => key(document.getElementById('q-' + n), isSaved(SECRET_KEYS[n])));
    const wav = $('#q-voicewav'), keyfile = $('#q-keyfile');
    key(wav, S.cat.voiceSaved.recording, !!S.voice.sample_b64 || filled(wav)); key($('#q-voicewords'), S.cat.voiceSaved.words);
    key($('#q-voicetxt'), S.cat.voiceSaved.words); key(keyfile, isSaved('google_service_account'), !!S.keyFile || filled(keyfile));
    markRadios('input[name="q-voice"]', ans.voice);
    markRadios('input[name="q-cal"]', sv ? sv.calendar : '');
    markRadios('input[name="q-wabrief"]', ans.wabrief);
    markRadios('input[name="q-rate"]', ans.rate);
    const cs = S.cat.cinemaSaved;
    if ($('input[name="q-cin"]')) {
      const got = S.cinemas && S.cinemas.state === 'ok' ? S.cinemas.list : [];
      const at = cs && cs.mode !== 'city' ? got.findIndex(c => L.svText(c.name, cs.name) === 'saved') : -1;
      markRadios('input[name="q-cin"]', !cs ? '' : cs.mode === 'city' ? 'all' : at >= 0 ? 'c' + at : 'own');
    }
    const lg = ans.leagues || [], tm = ans.teams || [], team = (k, id) => tm.some(c => c.key === k && c.t && c.t.id === id);
    markTicks($$('#qs input[data-league]'), i => lg.includes(i.dataset.league), lg.length > 0, legendOf('#qs input[data-league]'));
    markTicks($$('#qs input[data-team]'), i => team(i.dataset.team, i.dataset.id), tm.length > 0, null);
    markTicks($$('#qs input[data-saved]'), i => team(i.dataset.saved, i.dataset.id), tm.length > 0, null);
    // step 7: each place's backdrop: the saved kind is marked, and its file box when a photo or video is saved
    $$('#bd fieldset.bdrow').forEach(fs => {
      const r = fs.querySelector('input[data-bd]'); if (!r) return;
      const kind = ((S.cat.bdNow || {})[r.dataset.bd] || {}).kind;
      const want = kind === 'plain' ? 'plain' : kind === 'photo' || kind === 'video' || kind === 'pair' ? 'new' : '';
      fs.querySelectorAll('input[data-bd]').forEach(i => optMark(i, !!want && i.value === want));
      groupNone(fs.querySelector('legend'), !want);
      const f = fs.querySelector('input[data-bdfile]'), place = r.dataset.bd;
      if (f) key(f, want === 'new', !!S.bdUp[place] || !!S.bdSending[place] || filled(f)); // a new file sent is not saved yet
      const tb = fs.querySelector('input[data-bdtitle]'); // R-INS-67: the name box
      if (tb) box(tb, ((S.cat.bdNow || {})[place] || {}).title);
    });
    // R-INS-90: each small word box says Saved while it holds the saved word (an emptied box takes it away)
    $$('#nw input[data-nword]').forEach(i => box(i, (S.cat.nodeWords || {})[i.dataset.nword]));
    $$('#mw input[data-mword]').forEach(i => box(i, (S.cat.menuPlaces || {})[i.dataset.mword])); // step 19: the menu lines
  }
  let markFrame = 0;
  function markSoon() { if (!markFrame) markFrame = requestAnimationFrame(() => { markFrame = 0; markAll(); }); }
  document.addEventListener('input', markSoon); // a box typed in, or a choice changed, is marked again at once
  document.addEventListener('change', markSoon);

  function savedBox(id, name) {
    const i = document.getElementById(id); if (!i) return;
    if (!isSaved(name)) return;
    i.classList.add('saved'); i.placeholder = SAVED_PH; i.title = SAVED_HINT;
  }
  // the answers setup gives a default and Settings changes; a box left empty keeps what is saved
  const MORE = [['f-address', 'user_address']];
  const MORE_LISTS = [['f-wake', 'extra_wake_words'], ['f-spell', 'name_spellings']];
  const MORE_FOLDERS = [['f-todo', 'obsidian_inbox_path']]; // 1.0.6: the Pictures folder box is gone
  // saved: the answers this copy has saved (the catalog's saved_state). A folder is in the page's progress only when it was
  // changed, so a reload takes an untouched one from what is saved (R-INS-46), and "changed" is always against the saved one.
  function showMore(a, saved) {
    if (typeof a.utility_alerts_url === 'string') $('#f-alerts').value = a.utility_alerts_url === 'none' ? '' : a.utility_alerts_url;
    const kept = q => (saved && typeof saved[q] === 'string' ? saved[q] : null);
    MORE.forEach(([id, q]) => { if (typeof a[q] === 'string') $('#' + id).value = a[q]; });
    MORE_FOLDERS.forEach(([id, q]) => { const x = typeof a[q] === 'string' ? a[q] : kept(q); if (x !== null) $('#' + id).value = x; });
    MORE_LISTS.forEach(([id, q]) => { if (Array.isArray(a[q])) $('#' + id).value = a[q].map(str).join(', '); });
    MORE_FOLDERS.forEach(([id, q]) => { S.folders[q] = kept(q) !== null ? kept(q) : typeof a[q] === 'string' ? a[q] : ''; });
  }
  function moreAnswers(a) {
    // the address in the box is always sent, as a corrected position would else drop it; an emptied box is sent as 'none'
    const al = $('#f-alerts').value.trim();
    if (al || L.savedExtras(S.sv, S.place).alerts) a.utility_alerts_url = al ? webAddress(al) || al : 'none';
    if (!S.settings) return;
    MORE.forEach(([id, q]) => { const x = $('#' + id).value.trim(); if (x) a[q] = x; });
    MORE_LISTS.forEach(([id, q]) => { const l = $('#' + id).value.split(',').map(x => x.trim()).filter(Boolean); if (l.length) a[q] = l; });
    // a folder is sent only when changed, so a saved folder on a drive that is not plugged in never stops Save
    MORE_FOLDERS.forEach(([id, q]) => { const x = $('#' + id).value.trim(); if (x && x !== S.folders[q]) a[q] = x; });
  }
  $('#f-units').addEventListener('change', () => { S.unitsPicked = true; });
  function showAbout(ab) {
    if (ab.you) $('#f-you').value = ab.you.slice(0, 40);
    if (['imperial', 'metric'].includes(ab.units)) $('#f-units').value = ab.units;
    if (['12-hour', '24-hour', 'computer'].includes(ab.clock)) $('#f-clock').value = ab.clock;
    if (ab.langs) $('#f-lang').value = ab.langs.slice(0, 80);
  }
  // the saved progress back into the page, through the same steps a person's clicks take; false when no city is kept: all
  // the rest is filled in all the same, or a Save would write this page's empty state over it (R-STP-49)
  function restore(prog) {
    const plan = L.restorePlan(prog, S.cat);
    if (plan.place) { $('#city').value = plan.place.name; setPlace(plan.place, plan.manual); }
    // the units count as chosen when the person picked them or they are saved, not when this page had only filled them in
    S.unitsPicked = plan.unitsPicked;
    if (!plan.place) S.unitsBack = !!plan.about.units && (S.unitsPicked || !!(S.sv && S.sv.about.units));
    if (plan.place && plan.place.timezone) $('#c-tz').value = plan.place.timezone;
    if (plan.place && plan.place.country) $('#c-country').value = plan.place.country + (plan.place.country_code ? ' (' + plan.place.country_code + ')' : '');
    showAbout(L.mergeAbout(S.cat.about, plan.about));
    const savedState = S.cat.savedState;
    showMore((prog && prog.answers) || {}, S.settings && savedState && savedState.answers && typeof savedState.answers === 'object' ? savedState.answers : null);
    if (S.screens.length && plan.screens.length) S.screens = L.mergeScreens(S.screens, plan.screens);
    Object.keys(plan.sections).forEach(id => { const p = plan.sections[id], st = S.sec[id]; st.on = true; p.nodes.forEach(n => st.nodes.add(n)); st.own = p.own; });
    plan.own.forEach(o => { const id = 'own' + (++S.ownSeq); S.own.push({ id, name: o.name, on: true, nodes: new Set(), own: o.own }); });
    S.ownSeen = plan.gone; ownGone(); // what was taken away before a reload stays taken away, and what is back is held
    S.cat.tools.forEach(t => { if (plan.tools[t.id]) S.tools[t.id] = true; });
    S.calendar = plan.calendar === 'no' ? '' : plan.calendar;
    if (plan.calendar === 'no' && S.tools.calendar) S.calendar = 'no';
    Object.assign(S.ans, plan.ans); Object.assign(S.skip, plan.skip); Object.assign(S.bd, plan.bd);
    Object.assign(S.bdNewTitle, plan.titles || {}); // a new file's name; the kept backdrop's saved name is left as it is
    Object.assign(S.bdTyped, plan.typed || {});
    if (!S.nw) S.nw = {};
    Object.assign(S.nw, plan.words || {}); S.nwSig = null; // R-INS-90: the small words typed so far; the boxes are drawn again
    if (!S.mw) S.mw = {};
    Object.assign(S.mw, plan.menu || {}); S.mwSig = null; // step 19: the menu lines typed so far
    // only the built-in lists now (no request, no key); a list that needs the key waits for the sports question, and the server
    // answers it from its saved table, so a reload spends no request again (R-VLC-15, R-VLC-19)
    (S.ans.leagues || []).forEach(k => { if (S.cat.leagues.some(l => l.key === k && l.builtin)) loadTeams(k); });
    plan.ais.forEach(id => { const c = document.querySelector(`input[name=ai][value="${id}"]`); if (c) c.checked = true; });
    if (plan.ai) { const r = document.querySelector(`input[name=aifirst][value="${plan.ai}"]`); if (r) r.checked = true; }
    showAis();
    S.max = plan.max; // the tick is never restored: Get ready asks for it again
    return !!plan.place;
  }
