'use strict';
// The first steps and the start-up: the screens found, the city box, start, Settings mode and the plan page.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- the screens this computer found: each name and size can be corrected; the pixels come from Windows
  function renderScreens(bad) {
    const box = $('#screens'); bad = bad || [];
    if (!S.screens.length) { box.innerHTML = `<p class="hint mt0">${S.cat ? 'No screens were found on this computer, so pages use a standard size.' : 'Looking for your screens…'}</p>`; return; }
    box.innerHTML = S.screens.map((s, i) => {
      const el = bad.find(b => b.i === i && b.field === 'label'), ei = bad.find(b => b.i === i && b.field === 'inches');
      return `<fieldset class="scr"><legend>Screen ${i + 1}: ${esc(L.screenWords(s))}</legend>
        <div><label for="scr-label-${i}">Name</label><input class="in" id="scr-label-${i}" data-scr="${i}" data-k="label" maxlength="40" value="${esc(s.label)}" autocomplete="off" spellcheck="false" placeholder="For example Laptop"${el ? ' aria-invalid="true"' : ''} aria-describedby="scr-err-${i}"></div>
        <div><label for="scr-inches-${i}">Size in inches, corner to corner</label><input class="in" id="scr-inches-${i}" data-scr="${i}" data-k="inches" inputmode="decimal" maxlength="6" value="${esc(s.inches)}" autocomplete="off" placeholder="For example 15.6"${ei ? ' aria-invalid="true"' : ''} aria-describedby="scr-err-${i}"></div>
        <p class="err" id="scr-err-${i}">${esc([el, ei].filter(Boolean).map(b => b.words).join(' '))}</p></fieldset>`;
    }).join('');
    markAll();
  }
  $('#screens').addEventListener('input', e => {
    const t = e.target, s = t.dataset && t.dataset.scr != null ? S.screens[+t.dataset.scr] : null; if (!s) return;
    s[t.dataset.k] = t.value; t.removeAttribute('aria-invalid'); saveSoon();
  });

  // ---- the city box: places come from the setup server (GET /api/places), never straight from the internet
  const city = $('#city'), clist = $('#city-list'), status = $('#city-status');
  let timer = null, seq = 0, results = [], active = -1;
  const setStatus = t => { status.textContent = t; };
  function closeList() { clist.hidden = true; city.setAttribute('aria-expanded', 'false'); city.removeAttribute('aria-activedescendant'); active = -1; }
  function setFacts(p) {
    $('#c-place').value = p ? p.label : '';
    $('#c-country').value = p ? p.country + (p.country_code ? ' (' + p.country_code + ')' : '') : '';
    $('#c-tz').value = p && p.timezone ? p.timezone : '';
    $('#c-pos').value = p && typeof p.latitude === 'number' ? Math.abs(p.latitude).toFixed(2) + '° ' + (p.latitude >= 0 ? 'N' : 'S') + ', ' + Math.abs(p.longitude).toFixed(2) + '° ' + (p.longitude >= 0 ? 'E' : 'W') : '';
    S.posShown = $('#c-pos').value; $('#c-pos-err').textContent = '';
    const ex = L.savedExtras(S.sv, p); // 1.0.5: what Finish saved for this place; empty for another place
    $('#c-papers').value = ex.papers; $('#c-act').value = ex.act;
    // the saved alert page goes and comes with its place; one just typed stays
    const al = $('#f-alerts'), was = al.value.trim(); if (!S.k2 && (!was || (S.sv && was === S.sv.alerts))) al.value = ex.alerts;
    if (p && p.country_code && !S.unitsBack && !((S.cat && S.cat.about) || {}).units) $('#f-units').value = IMPERIAL.has(p.country_code) ? 'imperial' : 'metric';
  }
  function setPlace(r, manual) {
    const at = typeof r.latitude === 'number' && typeof r.longitude === 'number'; // both or neither, as in the settings
    S.place = { name: str(r.name), region: str(r.region), county: str(r.county), country: str(r.country), country_code: str(r.country_code).toUpperCase(),
      latitude: at ? r.latitude : null, longitude: at ? r.longitude : null, position_out: !at && r.position_out === true, // emptied before the tab was closed
      timezone: str(r.timezone), label: str(r.label) || [r.name, r.region, r.country].filter(Boolean).join(', '), manual: !!manual };
    setFacts(S.place);
    $('#city-picked').hidden = false; $('#city-picked').textContent = (manual ? 'Typed by hand: ' : 'Picked: ') + S.place.label;
    $('#city-err').textContent = ''; city.setAttribute('aria-invalid', 'false');
    if (!$('#c-pos').value) { // the words stand there at once, also after a closed tab
      $('#c-pos-err').className = '';
      $('#c-pos-err').textContent = manual && !posStays() && !posUnknown() ? 'Typed by hand, so the time zone and position are not known. Add them if you can.' : emptyWords();
    }
    keepCinema(); S.cinemas = null; names(); crShow(); markSoon();
  }
  function clearPick() { S.place = null; setFacts(null); $('#city-picked').hidden = true; names(); crShow(); markSoon(); }
  function showManual(prefill) { $('#city-manual').hidden = false; if (prefill && !$('#m-city').value) $('#m-city').value = prefill; }
  function renderList() {
    clist.innerHTML = results.map((r, i) => {
      const label = r.label || [r.name, r.region, r.country].filter(Boolean).join(', ');
      const rest = label.indexOf(r.name + ', ') === 0 ? label.slice(r.name.length + 2) : label;
      return `<li id="city-opt-${i}" role="option" aria-selected="false" data-i="${i}"><b>${esc(r.name)}</b>${rest ? `<small>${esc(rest)}</small>` : ''}</li>`;
    }).join('');
    clist.hidden = false; city.setAttribute('aria-expanded', 'true'); active = -1;
  }
  function move(to) {
    if (clist.hidden || !results.length) return;
    active = (to + results.length) % results.length;
    $$('#city-list li').forEach((li, i) => li.setAttribute('aria-selected', String(i === active)));
    const li = document.getElementById('city-opt-' + active);
    city.setAttribute('aria-activedescendant', li.id); li.scrollIntoView({ block: 'nearest' });
  }
  function pick(i) {
    const r = results[i]; if (!r) return;
    city.value = r.name; closeList(); setPlace(r); setStatus('');
    $('#city-manual').hidden = true; say('Picked ' + S.place.label + '.');
  }
  async function lookup(q) {
    const mine = ++seq;
    let d = null;
    try { const r = await api('/api/places?q=' + encodeURIComponent(q)); d = r.status === 200 ? readPlaces(r.data) : { places: [], problem: 'refused' }; }
    catch (_) { d = { places: [], problem: 'unreachable' }; }
    if (mine !== seq) return;
    results = d.places;
    if (!results.length) {
      closeList();
      setStatus(d.problem ? 'Places could not be looked up right now (no internet, or the map service did not answer). Type your city, state or region and country below.'
        : 'No place called “' + q + '” was found. Check the spelling, or type your city, state or region and country below.');
      showManual(q); return;
    }
    renderList();
    setStatus(results.length + (results.length === 1 ? ' place matches.' : ' places match.') + ' Use the arrow keys and Enter to pick yours.');
  }
  city.addEventListener('input', () => {
    clearPick(); $('#city-err').textContent = ''; $('#city-manual').hidden = true;
    clearTimeout(timer);
    const q = city.value.trim();
    if (q.length < 2) { seq++; closeList(); results = []; setStatus(''); return; }
    setStatus('Looking for places…');
    timer = setTimeout(() => lookup(q), 350);
  });
  city.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (clist.hidden && results.length) renderList(); move(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (clist.hidden && results.length) renderList(); move(active - 1); }
    else if (e.key === 'Escape') { if (!clist.hidden) { e.preventDefault(); closeList(); } }
    else if (e.key === 'Enter') {
      e.preventDefault();
      if (!clist.hidden && active >= 0) pick(active);
      else if (!clist.hidden && results.length === 1) pick(0);
      else if (!clist.hidden) setStatus('Choose one place from the list with the arrow keys, then press Enter.');
      else $('#next').click();
    }
  });
  clist.addEventListener('mousedown', e => { const li = e.target.closest('li'); if (li) { e.preventDefault(); pick(+li.dataset.i); city.focus(); } });
  city.addEventListener('blur', () => setTimeout(closeList, 120));
  $$('#m-city,#m-region,#m-country').forEach(i => i.addEventListener('input', () => { $('#city-err').textContent = ''; if (S.place && S.place.manual) clearPick(); }));
  $$('#c-pos').forEach(i => i.addEventListener('input', () => { const e = $('#c-pos-err'); e.className = ''; e.textContent = S.place && !i.value.trim() ? emptyWords() : ''; }));

  // ---- start: the catalog first (it carries the name the Setup window took)
  async function start() {
    go(1);
    try {
      const r = await api('/api/catalog');
      if (r.status !== 200) throw new Error('catalog');
      S.cat = readCatalog(r.data);
      S.k2 = r.data && r.data.k2 && typeof r.data.k2 === 'object' ? r.data.k2 : null; // the owner's private pieces (CL-368)
      S.cat.keysSaved.forEach(n => { S.saved[n] = true; }); // every mode: a key saved before is said as saved (R-INS-54)
      S.sv = L.savedView(S.cat.savedState, S.cat); // R-INS-59: what this copy has saved, never the page's progress
      if (S.cat.settings) settingsMode();
      else if (S.cat.plan) S.plan = true; // before the install: ends at the list (R-INS-49)
      else if (S.cat.planned) plannedMode(); // after the install: opens at Connect, no list again
      S.cat.sections.forEach(s => { S.sec[s.id] = { on: false, nodes: new Set(), own: [] }; });
      $('#aname').value = S.cat.name || '';
      if (!S.cat.name) $('#aname-err').textContent = S.settings ? 'No name is saved yet. Type one here, then press Save on the last step.' // fix 9
        : 'Setup did not send the name. It is kept as you typed it in the Setup window.';
      S.screens = S.cat.screens.map(s => Object.assign({}, s));
      S.bdUp = Object.assign({}, S.cat.bdUp); // files already sent to this page (a reload keeps them)
      if (S.cat.photoUp) { S.ph = 'new'; S.phUp = 'the photo sent before'; } // R-INS-68: a reload keeps the photo sent
      Object.keys(S.cat.bdNow || {}).forEach(k => { if (str(S.cat.bdNow[k].title)) S.bdTitle[k] = str(S.cat.bdNow[k].title); }); // saved names (R-INS-67)
      if (S.cat.notice) { $('#earlier-words').textContent = S.cat.notice; $('#earlier').hidden = false; }
      names(); renderAi(); savedBox('tavilykey', 'tavily_api_key');
      showAbout(L.mergeAbout(S.cat.about, null));
      let back = false;
      if (S.cat.progress) { try { back = restore(S.cat.progress); } catch (_) { back = false; } }
      // R-INS-88: the progress's pick wins (with no place too), else the saved one, else the head
      pickIcon(L.iconOf((S.cat.progress || {}).app_icon) || S.cat.appIcon || 'head');
      if (S.settings) S.max = STEPS; // Settings is a finished setup: every step, Backdrops too, is one click away
      if (S.k2) k2Fill(); // the owner's page (CL-368): only the boxes it reads, filled from what it has saved
      crStart(S.k2 ? null : S.cat.progress); // films and local news: also with no place kept, as the icon
      $('#found-hint').textContent = L.foundWords(S.cat.about, S.cat.screens.length, S.settings);
      $('#more-hint').textContent = L.moreWords(!!(S.sv && S.sv.more && Object.keys(S.sv.more).some(k => S.sv.more[k])));
      $('#restored').hidden = !back;
      $('#next').disabled = S.gone;
      menuState(); // Connect and Finish stay shut until "I have read this list" is ticked again
      if (L.firstStep(S, back, aiOk()) !== STEP.NAME) { S.max = Math.max(S.max, STEP.CONNECT); go(L.firstStep(S, back, aiOk())); }
      if (S.cat.notice) say('Before you start: ' + S.cat.notice);
      else if (S.planned && back) say('Setup has installed the app and your choices are back. ' + (aiOk() ? 'Now connect what you picked.' : 'Now tick the AIs you use, then connect what you picked.'));
      else if (back) say('Your answers from last time are back.');
    } catch (_) {
      if (!S.gone) {
        $('#picker').innerHTML = '<p class="err">The sections could not be loaded. ' + esc(THEN()) + '</p>';
        $('#aname-err').textContent = 'Setup could not be reached. ' + THEN();
      }
    }
    $('#next').focus();
  }
  // Settings (R-INS-46): the same page, filled from what is saved. No "Have these ready" step (the list is shown once,
  // at setup), its own words, the answers setup left for Settings, and saved keys named as saved (never shown).
  function settingsMode() {
    S.settings = true; S.readTick = true;
    S.cat.keysSaved.forEach(n => { S.saved[n] = true; });
    document.body.classList.add('settings');
    $$('#menu [data-go="' + STEP.READY + '"]').forEach(b => { b.closest('li').hidden = true; });
    TITLES[STEP.FINISH] = 'Save'; // its last step saves (screenshot fix 9)
    $$('[data-step]').forEach(s => { const g = s.querySelector('.grp'); if (g && +s.dataset.step !== STEP.DONE) g.lastChild.textContent = 'Settings: ' + TITLES[+s.dataset.step]; });
    $('#h1-1').textContent = 'Settings';
    $('#settings-lead').hidden = false;
    $('#more').hidden = false;
    $('#done-close').textContent = 'You can close this tab now. The Settings window makes your backdrops and restarts the assistant if it is running.';
    savedBox('tavilykey', 'tavily_api_key');
  }

  // After the install (R-INS-49): the plan's choices are back, the list was read before the install, so Get ready is
  // skipped and hidden in the menu as in Settings; saved keys are named as saved (an upgrade keeps them).
  function plannedMode() {
    S.planned = true; S.readTick = true;
    S.cat.keysSaved.forEach(n => { S.saved[n] = true; });
    $$('#menu [data-go="' + STEP.READY + '"]').forEach(b => { b.closest('li').hidden = true; });
    savedBox('tavilykey', 'tavily_api_key');
  }
