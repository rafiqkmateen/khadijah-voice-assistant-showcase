'use strict';
// The owner's own Settings page: its private pieces on top of the regular page.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- the owner's page (CL-368, R-PRV-47 to R-PRV-50): the regular Settings page with its private pieces. Only the
  // boxes the owner's own code reads are shown (R-PRV-49); the rest are hidden. Each box starts from what the owner's program has
  // saved, and Save sends only what was changed (R-PRV-48). Keys go only to the owner's store (R-PRV-33).
  const K2_BOX = { user_name: 'f-you', user_units: 'f-units', user_languages: 'f-lang', user_address: 'f-address',
    extra_wake_words: 'f-wake', name_spellings: 'f-spell', obsidian_inbox_path: 'f-todo', timezone: 'c-tz',
    utility_alerts_url: 'f-alerts' };
  const k2hide = el => { if (el) el.hidden = true; };
  const k2fact = id => { const i = document.getElementById(id); return i ? i.closest('.fact') : null; };
  function k2Panel(id, after, html) {
    let box = document.getElementById(id);
    if (!box) { box = document.createElement('div'); box.id = id; after.insertAdjacentElement('afterend', box); }
    box.innerHTML = html;
    return box;
  }
  // what the owner's program does not read is hidden (R-PRV-49), and the page says so in its own words
  function k2Mode() {
    document.body.classList.add('k2');
    names(); // the brand and the tab say Settings (screenshot fix 9)
    $('#settings-lead').textContent = 'Change what you want, then press Save on the last step. Anything you do not touch stays ' +
      'exactly as it is, backdrops and saved keys too. Only the boxes ' + A() + ' reads are shown.';
    // the page's own usage-card hint names items to pick on the next step; only a copy made by Setup has them
    const nocard = $('#nocard-hint');
    if (nocard && S.k2.template !== true) nocard.textContent = 'The card for ChatGPT, Grok, DeepSeek or Muse appears by itself once its key is saved.';
    // "switch to Claude" picks Haiku only in a copy made by Setup (voice/commands.py); this one answers to "Haiku"
    const first = $('#first-hint');
    if (first && S.k2.template !== true) first.textContent = first.textContent.replace('"switch to Claude" (Haiku)', '"switch to Haiku"');
    // the name can be changed (screenshot fix 9): an empty box keeps it; Save writes it, a restart uses it
    const an = $('#aname'); an.readOnly = false; an.removeAttribute('aria-readonly');
    $('#aname-hint').textContent = 'Type a new name to change it. It is used once ' + A() + ' restarts.' +
      (S.k2 && S.k2.words && S.k2.words.name_left_empty ? ' ' + S.k2.words.name_left_empty : '');
    const skip = $('.skip'); if (skip) skip.textContent = 'Skip to the settings';
    $('#menu').setAttribute('aria-label', 'Settings steps');
    // what the page sends anywhere, as Settings does it: no place, cinema, sports or newspaper lookups here
    const foot = $('.foot'); if (foot) foot.innerHTML = '<b>This page runs on this computer only.</b> Your answers stay here. ' +
      'An AI key you type goes only to its maker: to be checked when you press Save. ' +
      'It is then kept in ' + esc(K2N() ? K2N() + "'s key store" : 'the key store') + '. ' +
      'A photo or video you pick stays here; only a small still of it goes to your own AI, to suggest its name.';
    const ico = $('#ico-hint'); if (ico) ico.textContent = 'Your Desktop, Start menu and app tab icons change to the picture you pick; Installed apps keeps the head.';
    const back = $('#restored span'); if (back) back.textContent = 'Carry on where you left off, or pick any step in the list. Keys are never kept until you press Save, so their boxes start empty.';
    const last = $('#menu [data-go="' + STEP.FINISH + '"]'), check = 'Check and save';
    if (last) last.innerHTML = '<b>Save</b><small>' + check + '</small>';
    $('#h1-' + STEP.FINISH).textContent = check;
    // Your city: the city, its position, the clock, the screens, newspapers and activities come from the saved
    // settings and are not changed on this page (k2_save.NEVER_SAVED)
    ['label[for=city]', '.combo', '#city-hint', '#city-status', '#city-picked', '#city-manual', '#city-err', '#fromcity-wait']
      .forEach(s => k2hide($(s)));
    k2hide($('#city-hint') && $('#city-hint').nextElementSibling);
    ['f-clock', 'c-place', 'c-country', 'c-pos', 'c-papers', 'c-act'].forEach(id => k2hide(k2fact(id)));
    k2hide($('#screens') && $('#screens').closest('.fact'));
    k2hide($('#fromcity') && $('#fromcity').nextElementSibling);
    $('#h1-2').textContent = 'About you';
    $('[data-step="2"] .lead').textContent = 'The city comes from the saved settings and is not changed on this page. Change only what is wrong here.';
    $('#fromcity-h').textContent = 'Time zone and local alerts';
    $('#found-hint').textContent = 'Each one starts from what ' + A() + ' has saved.';
    // What it does: every section and node is drawn by the owner's code; the rows for the owner's own files instead
    ['.notice.tpl', '#limit-note', '#pick-err', '#secs-h', '#picker', '#newsec', '#tools-h', '#tools'].forEach(s => k2hide($(s)));
    k2hide($('#tools-h') && $('#tools-h').nextElementSibling);
    // screenshot fix 3: a heading that asks nothing, and why there is nothing to tick; a setup made for a person
    // (config.json "template") shows its ticks instead, and they can be changed (R-PRV-98)
    const picks = S.k2.template === true;
    $('#h1-4').textContent = 'What it does';
    $('[data-step="4"] .lead').textContent = (picks
      ? 'The sections and nodes ' + A() + ' has on are ticked below. Tick or untick what you want; the rest stays as it is. '
      : 'Sections and nodes come with ' + A() + ', so there is nothing to tick here. ') +
      'To change the small word under a node, go to Backdrops.';
    k2Panel('k2-rows', $('#tools'), k2RowsHtml());
    if (picks) { k2TicksStart(); k2RenderPicks(); } // added last, so it sits above the rows
    // Your AIs (step 3, as on the public page since Setup 1.1.2): no AI ticks, only which one answers first. Nothing here
    // is required: the owner's page saves with no AI ticked and no key (R-PRV-48c, R-PRV-55)
    k2hide($('#ai-ch') && $('#ai-ch').closest('fieldset'));
    $('[data-step="3"] .lead').textContent = A() + ' uses every AI whose key it loads. Pick the one that answers first; ' +
      'the keys are on Connect.';
    // Connect: one key box for each key the owner's program reads; web search is one of them
    ['#aikey-hint', '#gemini-note', '#search-q', '#keys', '#keys-h', '#key-err', '#qs'].forEach(s => k2hide($(s)));
    $('[data-step="6"] .lead').textContent = 'Every box can be left empty: an empty key box keeps the key ' + A() + ' uses now.';
    // Backdrops: no assistant's photo; a day and a night pick for every place, with the name shown over it
    k2hide($('#ph')); k2hide($('#bd'));
    $('[data-step="7"] .lead').textContent = 'A day and a night photo or video for every place, and the name shown over it. ' +
      'You can leave this out: every place keeps what it has.';
    $('#bd-h').textContent = 'Day and night, behind every place';
    const hint = $('#bd-q .hint'); if (hint) hint.textContent = "Pick a photo or a video for a place's day or night, and Save makes it " +
      'into a silent loop in ' + A() + "'s own media folder (this needs the free program FFmpeg; it is never installed by this page). " +
      'Your own file is never changed. A place and light you do not pick keeps what it has.';
    $('#done-close').textContent = 'You can close this tab now. The Settings window restarts ' + A() + ' if it is running.';
  }
  // The ticks of "What it does" in a setup made for a person (R-PRV-98). They start from what the program has on, told by
  // the server (k2_page.nodes_shown, tools_shown), so a pick shows with no saved city or AI tick. A section with nothing on
  // is closed, and its tick opens it. The person's own links can be removed, and count in the six a section holds: a
  // full one greys out its other boxes, as the regular page does (page-picker.js), and the server refuses a seventh.
  const k2Own = id => list((list((S.cat.savedState || {}).sections).find(s => s.id === id) || {}).own_nodes);
  // the links taken away here and not yet saved, each as [section, name, address] (R-STP-49)
  const k2Left = (place, own) => own.filter(o => !S.k2gone.some(g => g[0] === place && g[1] === o.name && g[2] === o.url));
  function k2TicksStart() {
    S.k2gone = [];
    const on = list(S.k2.nodes_shown), tools = S.k2.tools_shown || {};
    S.k2nodes = {}; S.k2tools = {}; S.k2open = {};
    S.cat.sections.forEach(s => {
      s.nodes.forEach(n => { S.k2nodes[n.id] = on.includes(n.id); });
      S.k2open[s.id] = s.nodes.some(n => S.k2nodes[n.id]) || k2Own(s.id).length > 0;
    });
    S.cat.tools.forEach(t => { S.k2tools[t.id] = tools[t.id] === true; });
    S.k2nodeBase = Object.assign({}, S.k2nodes); S.k2toolBase = Object.assign({}, S.k2tools);
  }
  // the nodes as a Save takes them: one in a closed section is off, and is back when the section is opened again
  function k2NodesNow() {
    const now = {};
    S.cat.sections.forEach(s => s.nodes.forEach(n => { now[n.id] = S.k2open[s.id] && S.k2nodes[n.id]; }));
    return now;
  }
  function k2RenderPicks(focus) {
    k2Panel('k2-picks', $('#tools'), k2PicksHtml());
    const box = focus && document.getElementById(focus); if (box) box.focus();
  }
  function k2PicksHtml() {
    const box = (kind, id, on, name, what, fixed) => tickHtml(`k2p-${kind}-${esc(id)}`,
      `data-k2${kind}="${esc(id)}"${fixed ? ' disabled' : ''}${on ? ' checked' : ''}`, name, what);
    const node = (n, full) => {
      const on = S.k2nodes[n.id], dis = !on && full;
      return nodeCard((on ? ' picked' : '') + (dis ? ' dim' : ''), box('node', n.id, on, fill(n.name), fill(n.what), dis)) +
        (on && n.id === COMPANION ? companionNoticeHtml() : '');
    };
    const linkCard = (place, o, i) => ownCard(o.name, 'Own node: opens ' + o.url, o.kept ? '' :
      `<button type="button" class="x" data-k2own="${esc(place)}" data-i="${i}" aria-label="Remove ${esc(o.name)}">Remove</button>`);
    const section = (id, look, name, sub, nodes, all, open, place = id) => {
      const own = k2Left(place, all);
      const count = nodes.filter(n => S.k2nodes[n.id]).length + own.length, full = isFull(count);
      const cards = nodes.map(n => node(n, full)).join('') + all.map((o, i) => own.includes(o) ? linkCard(place, o, i) : '').join('');
      const head = box('sec', id, open, name, sub + (own.length ? ' It holds links of your own, so it stays on.' : ''), own.length > 0) + (open ? cntHtml(count, name) : '');
      return secCard(look, open, head, !open ? '' : `<div class="nodes"><div class="ngrid">${cards}</div>${full && nodes.length ? fullNote(count) : !count
        ? '<p class="hint">Nothing ticked yet: this section stays off until you tick a node.</p>' : ''}</div>`);
    };
    const ready = S.cat.sections.map(s => section(s.id, tone(s.id), fill(secName(s)), fill(s.sub), s.nodes, k2Own(s.id), S.k2open[s.id]));
    const added = list((S.cat.savedState || {}).own_sections).filter(o => list(o.own_nodes).length).map((o, i) =>
      section('own' + (i + 1), 'tone-own', str(o.name), 'A section of your own.', [], list(o.own_nodes), true, 'own:' + str(o.name)));
    return `<h2 id="k2-picks-h">Sections</h2><div class="secs" role="group" aria-labelledby="k2-picks-h">${ready.concat(added).join('')}</div>` +
      `<h2 id="k2-picks-tools-h">Everyday tools</h2><div class="tools" role="group" aria-labelledby="k2-picks-tools-h">` +
      `${S.cat.tools.map(t => toolCard(box('tool', t.id, S.k2tools[t.id], t.name, t.what))).join('')}</div>`;
  }
  function k2OwnRemove(place, i) {
    const mine = list((S.cat.savedState || {}).own_sections).find(o => place === 'own:' + str(o.name));
    const o = (mine ? list(mine.own_nodes) : k2Own(place))[i];
    if (o) { S.k2gone.push([place, o.name, o.url]); k2RenderPicks(); }
  }
  // a tick changed: true when it was one of these. WhatsApp's tick and the box "WhatsApp on" at Connect are one switch
  function k2Ticked(t) {
    if (S.k2.template !== true) return false;
    const d = t.dataset || {}, wa = document.getElementById('k2-wa');
    if (t === wa) { S.k2tools.whatsapp = t.checked; k2RenderPicks(); return true; }
    if (d.k2sec) S.k2open[d.k2sec] = t.checked;
    else if (d.k2node) S.k2nodes[d.k2node] = t.checked;
    else if (d.k2tool) S.k2tools[d.k2tool] = t.checked;
    else return false;
    if (d.k2tool === 'whatsapp' && wa) wa.checked = t.checked;
    k2RenderPicks(t.id);
    return true;
  }
  // the changed ticks a Save sends; WhatsApp goes as the setting "whatsapp_enabled", and the server saves the two together
  function k2TicksOut() {
    if (S.k2.template !== true) return {};
    const sent = S.k2sent || {}, nodes = k2NodesNow(), tools = Object.assign({}, S.k2tools), out = {};
    if (S.k2gone.length) out.own_gone = S.k2gone.slice();
    delete tools.whatsapp;
    const nodeTicks = K2.sentAgain(K2.ticksOut(S.k2nodeBase, nodes), sent.node_ticks, id => !!nodes[id]);
    const toolTicks = K2.sentAgain(K2.ticksOut(S.k2toolBase, tools), sent.tool_ticks, id => !!tools[id]);
    if (Object.keys(nodeTicks).length) out.node_ticks = nodeTicks;
    if (Object.keys(toolTicks).length) out.tool_ticks = toolTicks;
    return out;
  }
  // the changed ticks in words, for the list on the last step
  function k2TicksSum(c) {
    if (S.k2.template !== true) return '';
    const ticks = Object.assign({}, c.node_ticks, c.tool_ticks), names = {};
    if ('whatsapp_enabled' in c.settings) ticks.whatsapp = c.settings.whatsapp_enabled;
    S.cat.sections.forEach(s => s.nodes.forEach(n => { names[n.id] = fill(n.name); }));
    S.cat.tools.forEach(t => { names[t.id] = t.name; });
    const said = (on, words) => { const l = Object.keys(ticks).filter(id => ticks[id] === on).map(id => names[id] || id); return l.length ? words + esc(l.join(', ')) : ''; };
    const removed = list(c.own_gone).map(g => g[1]).join(', ');
    return [said(true, 'On: '), said(false, 'Off: '), removed && 'Removed: ' + esc(removed)].filter(Boolean).join('<br>');
  }
  function k2RowsHtml() {
    const rows = S.k2.rows && typeof S.k2.rows === 'object' ? S.k2.rows : {};
    const items = Object.keys(rows).map(k => {
      const r = rows[k] || {}, l = list(r.items).map(str).filter(Boolean);
      return `<div class="fact wide"><span class="flabel">${esc(r.words || k)}</span>${l.length ? l.slice(0, 40).map(x =>
        `<span class="chip">${esc(x)}</span>`).join('') + (r.count > 40 ? ` <small>and ${esc(r.count - 40)} more</small>` : '')
        : '<small>Nothing found.</small>'}</div>`;
    }).join('');
    return `<h2 id="k2-rows-h">From the first assistant's files</h2><p class="hint tight">Names only; those files are only read. A change made here goes only to ${esc(K2N() ? K2N() + "'s copy" : 'this copy')}. No key is ever shown.</p>` +
      `<div class="facts" role="group" aria-labelledby="k2-rows-h">${items}</div>`;
  }
  // each shown box from the owner's saved settings, and its words remembered: Save sends only a box that changed
  function k2Fill() {
    k2Mode();
    const saved = S.k2.settings && typeof S.k2.settings === 'object' ? S.k2.settings : {};
    S.k2base = {}; S.k2up = {}; S.k2sending = {}; S.k2err = {}; S.k2titles = {}; S.k2subs = {}; S.k2voice = {};
    // names suggested for a picked file (R-PRV-70): each slot's pick count, the questions still out, the names typed here
    S.k2pick = {}; S.k2naming = {}; S.k2typed = {}; S.k2suggested = {}; S.k2nameWait = false;
    Object.keys(K2_BOX).forEach(name => {
      const box = document.getElementById(K2_BOX[name]); if (!box) return;
      const words = K2.shown(saved[name]);
      if (name === 'user_units' && !['imperial', 'metric'].includes(words)) { S.k2base[name] = box.value; return; }
      box.value = words; S.k2base[name] = box.value;
    });
    S.k2base.whatsapp_enabled = saved.whatsapp_enabled === true;
    ['whatsapp_briefing_number', 'voice_engine', 'elevenlabs_voice_id', 'google_calendar_id', 'ai_service']
      .forEach(name => { S.k2base[name] = K2.shown(saved[name]); });
    if (S.k2base.voice_engine === 'local') S.k2base.voice_engine = 'omni';
    S.k2base.assistant_name = $('#aname').value; // the name box (fix 9) starts with the saved name
    S.k2now = Object.assign({}, S.k2base);
    // the side menu's second lines (fix 7) start with the saved ones; unchanged, they are not sent
    S.k2menus = {}; list(S.k2.menu_words).forEach(m => { S.k2menus[m.id] = str(m.word); });
    S.k2menuBase = Object.assign({}, S.k2menus);
    // a box starts with the saved words, else the words shown now; unchanged, it is not saved
    list(S.k2.places).forEach(p => { S.k2titles[p.id] = str(p.title) || str(p.title_now); S.k2subs[p.id] = str(p.sub) || str(p.sub_now); });
    S.k2titleBase = Object.assign({}, S.k2titles); S.k2subBase = Object.assign({}, S.k2subs);
    // R-PRV-71: the small word under each node starts with the saved word, else the word shown now
    S.k2words = {}; list(S.k2.node_words).forEach(n => { S.k2words[n.id] = str(n.word) || str(n.now); });
    S.k2wordBase = Object.assign({}, S.k2words);
    Object.keys(S.cat.bdUp || {}).forEach(k => { if (/^[a-z]{2,20}-(day|night)$/.test(k)) S.k2up[k] = str(S.cat.bdUp[k].name) || 'the file sent before'; });
    k2RenderAi(true); k2RenderQs(true);
  }
  // R-PRV-71: the small word under each node, one box each, on the Backdrops panel
  const k2WordBoxes = () => !list(S.k2.node_words).length ? '' : `<div class="q" role="group" aria-labelledby="k2words-h">
    <h3 class="sub" id="k2words-h">The small word under each node</h3>
    ${list(S.k2.node_words).map(n => `<label class="f" for="k2word-${esc(n.id)}">${esc(n.label)}</label>
      <input id="k2word-${esc(n.id)}" class="in w460" maxlength="30" autocomplete="off" data-k2word="${esc(n.id)}" value="${esc((S.k2words || {})[n.id] || '')}" placeholder="Leave it empty to show the word it came with">`).join('')}</div>`;
  // screenshot fix 7: the side menu's second line under each place, one box each (page_words.menu_places)
  const k2MenuBoxes = () => !list(S.k2.menu_words).length ? '' : `<div class="q" role="group" aria-labelledby="k2menu-h">
    <h3 class="sub" id="k2menu-h">Side menu subtitles</h3>
    <p class="hint">The small line under each name in the side menu. Leave a box empty for no line.</p>
    ${list(S.k2.menu_words).map(m => `<label class="f" for="k2menu-${esc(m.id)}">${esc(m.label)}</label>
      <input id="k2menu-${esc(m.id)}" class="in w460" maxlength="${esc(S.k2.menu_max)}" autocomplete="off" data-k2menu="${esc(m.id)}" value="${esc((S.k2menus || {})[m.id] || '')}">`).join('')}</div>`;
  const K2_ENGINES = [['omni', 'Its own voice, on this computer'], ['elevenlabs', 'ElevenLabs, online']];
  // Your AIs: "Which one answers first?" (every AI whose key the owner's program loads); Connect: the key boxes, then the plain warning
  function k2RenderAi(force) {
    if (!S.k2 || (!force && document.getElementById('k2-keys'))) return; // drawn once: a typed key stays when the step is shown again
    const first = $('#first'); first.hidden = false;
    const ais = list(S.k2.ai_services).filter(a => a && a.id);
    $('#first-ch').innerHTML = ais.map(a => `<label><input type="radio" name="k2first" value="${esc(a.id)}"${(S.k2now || {}).ai_service === a.id ? ' checked' : ''}> ${esc(a.name)}</label>`).join('');
    const boxes = list(S.k2.keys).filter(k => k && k.name);
    k2Panel('k2-keys', $('#keys'), (S.k2.key_warning ? `<p class="hint warn" id="k2-key-warning">${esc(S.k2.key_warning)}</p>` : '') +
      // screenshot fix 6: "Key saved" or "No key saved" in the box, "Leave empty to keep it" or "...to skip it" under
      // it (both from k2_page); Show only once something is typed: the page never has a saved key to show
      boxes.map(k => k.name === 'google_service_account'
        ? `<div class="kb"><label class="f" for="k2key-${esc(k.name)}">${esc(k.words)}</label>
          <input id="k2key-${esc(k.name)}" type="file" accept=".json,application/json" data-k2file="${esc(k.name)}">
          <p class="hint">${esc([k.placeholder, k.note].filter(Boolean).join('. '))}</p><p class="err" id="k2key-${esc(k.name)}-err" role="alert"></p></div>`
        : `<div class="kb"><label class="f" for="k2key-${esc(k.name)}">${esc(k.words)}</label>
          <div class="keyrow"><input id="k2key-${esc(k.name)}" class="in w520" type="password" autocomplete="off" spellcheck="false" autocapitalize="off" data-lpignore="true" data-k2key="${esc(k.name)}" placeholder="${esc(k.placeholder || '')}">
          <button type="button" class="btn sm" data-k2show="k2key-${esc(k.name)}" aria-pressed="false" aria-controls="k2key-${esc(k.name)}" hidden>Show</button></div>
          <p class="hint">${esc(k.note || '')}</p></div>`).join(''));
  }
  // the Show button follows its own box: hidden while the box is empty, and an emptied box hides its key again
  function k2ShowFollows(box) {
    const b = document.querySelector('[data-k2show="' + box.id + '"]'); if (!b) return;
    const typed = !!str(box.value);
    b.hidden = !typed;
    if (!typed) { box.type = 'password'; b.textContent = 'Show'; b.setAttribute('aria-pressed', 'false'); }
  }
  const K2_UNREAD = 'That file could not be read. Try picking it again.';
  // the line under the recording box: the file chosen, else what is saved
  const k2VoiceHint = vo => vo.name ? 'Recording chosen: ' + vo.name : (S.cat.voiceSaved && S.cat.voiceSaved.recording ? A() + ' has a recording; it is kept unless you pick a new one.' : 'No recording is saved.');
  // Connect: the questions whose answers the owner's program reads (voice, WhatsApp, the Google calendar id)
  function k2RenderQs(force) {
    if (!S.k2 || (!force && document.getElementById('k2-qs'))) return; // drawn once: what is typed stays
    const n = S.k2now || {}, vo = S.k2voice || {};
    const radio = (name, val, txt, on) => `<label><input type="radio" name="${name}" value="${esc(val)}"${on ? ' checked' : ''}> ${esc(txt)}</label>`;
    const box = (id, label, val, hint) => `<div class="mt10"><label class="f" for="${id}">${label}</label><input id="${id}" class="in w520" maxlength="300" autocomplete="off" spellcheck="false" value="${esc(val)}">${hint ? `<p class="hint">${esc(hint)}</p>` : ''}</div>`;
    k2Panel('k2-qs', $('#qs'), `<div class="q tone-tool" role="group" aria-labelledby="k2-voice-h"><h3 class="sub" id="k2-voice-h">Voice</h3>
      <fieldset><legend>Which voice speaks?</legend><div class="ch">${K2_ENGINES.map(([v, t]) => radio('k2voice', v, t, n.voice_engine === v)).join('')}</div></fieldset>
      ${box('k2-voiceid', 'ElevenLabs voice id', n.elevenlabs_voice_id || '', 'Used when ElevenLabs speaks. Leave it as it is to keep it.')}
      <div class="mt10"><label class="f" for="k2-voicewav">A new recording of the voice (.wav, optional)</label><input id="k2-voicewav" type="file" accept=".wav,audio/wav">
      <p class="hint" id="k2-voicewav-hint">${esc(k2VoiceHint(vo))}</p>
      <p class="err" id="k2-voicewav-err" role="alert">${esc(vo.fileErr || '')}</p>
      <label class="f" for="k2-voicewords">The words spoken in it</label><textarea id="k2-voicewords" class="in" rows="3" maxlength="2000">${esc(vo.words || '')}</textarea>
      <p class="err" id="k2-voicewords-err" role="alert"></p></div></div>
      <div class="q tone-tool" role="group" aria-labelledby="k2-wa-h"><h3 class="sub" id="k2-wa-h">WhatsApp</h3>
      <label class="agree" for="k2-wa"><input type="checkbox" id="k2-wa"${n.whatsapp_enabled ? ' checked' : ''}><span class="agree-t"><b>WhatsApp on</b><span>${esc(A())} links its own phone pairing at its first start.</span></span></label>
      ${box('k2-wanumber', 'The number the morning brief goes to', n.whatsapp_briefing_number || '', 'With the country code, for example +57 300 000 0000.')}</div>
      <div class="q tone-tool" role="group" aria-labelledby="k2-cal-h"><h3 class="sub" id="k2-cal-h">Google Calendar</h3>
      ${box('k2-calid', "Your calendar's id (to add events)", n.google_calendar_id || '', '')}
      <p class="hint" id="k2-calid-hint">${esc(K2.calendarLine(A(), S.k2.calendar, n.google_calendar_id, S.k2.words))}</p></div>`);
  }
  // screenshot fix 1: the line under the calendar box follows what is typed in it
  const k2CalLine = () => { const h = $('#k2-calid-hint'), i = $('#k2-calid'); if (h && i) h.textContent = K2.calendarLine(A(), S.k2.calendar, i.value, S.k2.words); };
  // Backdrops: a day and a night pick for every place (R-PRV-47 a), and the name shown over it (R-PRV-50)
  function k2RenderBackdrops() {
    if (!S.k2) return;
    const slot = (p, light) => {
      const key = p.id + '-' + light, s = p[light] || {}, up = S.k2up[key], busy = S.k2sending[key];
      return `<div class="fact"><span class="flabel">${light === 'day' ? 'Day' : 'Night'}</span>
        <small>Now: ${esc(s.shown || 'Empty')}</small>
        <input type="file" accept="${esc(BD_ACCEPT)}" id="k2bd-${esc(key)}" data-k2bd="${esc(key)}"${busy ? ' disabled' : ''} aria-label="${esc(p.words + ' ' + light)}">
        <small${S.k2err[key] ? ' class="bad"' : ''}>${esc(S.k2err[key] || (busy ? 'Sending…' : up ? 'New: ' + up + ' (made into a loop when you press Save)' : 'Kept as it is'))}</small></div>`;
    };
    // the night words, said where they differ from the day words in the boxes and none is saved
    const night = p => {
      const at = [!p.title && p.night_title !== p.title_now ? p.night_title : '', !p.sub && p.night_sub !== p.sub_now ? p.night_sub : ''].filter(Boolean);
      return at.length ? `<p class="hint">At night it shows: ${esc(at.join(' / '))}. What you type is used day and night.</p>` : '';
    };
    // a name or line box that had the focus gets it back, with its caret, after the step is drawn again (CL-376)
    const had = document.activeElement, back = had && /^k2(title|sub|word|menu)-/.test(had.id || '')
      ? { id: had.id, from: had.selectionStart, to: had.selectionEnd } : null;
    // the name box: not for Calendar, Tasks and WhatsApp, which show no name (CL-376, finding 15)
    const nameBox = p => !L.takesName(p.id) ? '' : `<label class="f" for="k2title-${esc(p.id)}">Name shown over it</label>
      <input id="k2title-${esc(p.id)}" class="in w460" maxlength="60" autocomplete="off" data-k2title="${esc(p.id)}" value="${esc(S.k2titles[p.id] || '')}" placeholder="Leave it empty to show the words it shows now">`;
    // those three show no line under it either, so no box; a line already saved is not sent and stays
    const lineBox = p => !L.takesName(p.id) ? '' : `<label class="f" for="k2sub-${esc(p.id)}">Line under it</label>
      <input id="k2sub-${esc(p.id)}" class="in w460" maxlength="120" autocomplete="off" data-k2sub="${esc(p.id)}" value="${esc(S.k2subs[p.id] || '')}" placeholder="Leave it empty to show the line it shows now">`;
    k2Panel('k2-bd', $('#bd'), list(S.k2.places).map(p => `<div class="q" role="group" aria-labelledby="k2bd-h-${esc(p.id)}">
      <h3 class="sub" id="k2bd-h-${esc(p.id)}">${esc(p.words)}</h3>
      ${nameBox(p)}
      ${lineBox(p)}${night(p)}
      <div class="facts">${slot(p, 'day')}${slot(p, 'night')}</div></div>`).join('') + k2WordBoxes() + k2MenuBoxes() +
      (S.k2.clips_note ? `<p class="hint warn">${esc(S.k2.clips_note)}</p>` : ''));
    // the day and night cards sit two to a row and the file pick stays inside its card (found on screen, 2026-12-11);
    // set through the elements' own style because the page's security policy refuses a style tag
    document.querySelectorAll('#k2-bd .facts').forEach(g => { g.style.gridTemplateColumns = 'repeat(2,minmax(0,1fr))'; });
    document.querySelectorAll('#k2-bd .fact').forEach(f => { f.style.minWidth = '0'; });
    document.querySelectorAll('#k2-bd input[type=file]').forEach(i => {
      i.style.maxWidth = '100%'; i.style.width = '100%'; i.style.boxSizing = 'border-box'; i.style.fontSize = '13px';
    });
    if (back) {
      const el = document.getElementById(back.id);
      if (el) { el.focus(); try { el.setSelectionRange(back.from, back.to); } catch (_) { /* a box with no caret */ } }
    }
    // said before anything is sent: who gets the one small still, or, with no AI key, that the name is typed (C8)
    const note = document.getElementById('bd-ai');
    if (note) {
      const service = k2Namer();
      note.textContent = service ? L.nameNote(service) : 'Type the name shown over each place in its box above the files; ' +
        'an empty box shows the words it shows now. No Claude or Gemini key is saved or typed, so no name is suggested.';
      note.hidden = false;
    }
  }
  // R-PRV-70 (CL-376): after a photo or video has arrived, the person's own AI suggests the name shown over its place
  // from one small still made in this browser. The AI that answers first when it has a key saved or typed on Connect,
  // else another with one; with no key nothing is sent.
  const K2_AI_KEY = { claude: 'anthropic_api_key', gemini: 'gemini_api_key' };
  // her saved name for the Settings lines, '' when none is saved (then the plain words stay)
  const K2N = () => (S.cat && S.cat.name ? A() : '');
  const k2TypedKey = id => { const i = document.getElementById('k2key-' + K2_AI_KEY[id]); return i ? str(i.value).trim() : ''; };
  function k2Namer() {
    const r = document.querySelector('input[name=k2first]:checked');
    const first = r ? r.value : (S.k2base || {}).ai_service;
    const ids = list(S.k2.ai_services).filter(a => a && a.id).map(a => str(a.id));
    const typed = Object.fromEntries(Object.keys(K2_AI_KEY).map(id => [id, !S.settings && !!k2TypedKey(id)]));
    return L.namerFor(first, ids, typed, list(S.k2.keys).filter(k => k && k.saved).map(k => str(k.name)));
  }
  // a question still out holds Save, unless its place has a typed name (its answer would not be used)
  const k2Naming = () => Object.keys(S.k2naming || {}).some(k => S.k2naming[k] && !(S.k2typed || {})[k.split('-')[0]]);
  const k2Busy = () => Object.keys(S.k2sending || {}).some(k => S.k2sending[k]);
  // pick: this file's turn in its slot (place and day or night); an answer for a file picked earlier is dropped. One
  // name per place: a day answer always wins, a night answer is used only while the day slot has no file sent or being
  // sent. A name typed or emptied here is never replaced. A suggested name belongs to its file: when the next file gets
  // no name, the box is left empty; a box that holds no suggestion keeps its words. The line under it is never
  // written. The box is set without drawing the step again, and the name is what Save sends.
  async function k2Name(key, f, pick) {
    const m = /^([a-z]{2,20})-(day|night)$/.exec(key), place = m ? m[1] : '';
    const service = k2Namer(), mine = () => S.k2pick[key] === pick;
    if (!place || !L.takesName(place) || !service || S.k2typed[place]) return;
    if (m[2] === 'night' && S.k2up[place + '-day']) return; // the day file has the name: nothing is sent
    S.k2naming[key] = true;
    let name = '';
    try {
      const image = await makeStill(f);
      if (image && mine() && !S.k2typed[place]) {
        const r = await api('/api/picture-name', { service, key: S.settings ? '' : k2TypedKey(service), image });
        name = r && r.status === 200 && r.data ? str(r.data.name).replace(/\s+/g, ' ').trim().slice(0, 60) : '';
      }
    } catch (_) { name = ''; }
    if (!mine()) return; // a later file's own question answers for this slot
    S.k2naming[key] = false;
    const day = place + '-day';
    if ((name || S.k2suggested[place]) && !S.k2typed[place] && (m[2] === 'day' || (!S.k2up[day] && !S.k2sending[day]))) {
      S.k2titles[place] = name; S.k2suggested[place] = !!name;
      const box = document.getElementById('k2title-' + place); if (box) box.value = name;
      if (S.step === STEP.FINISH) k2RenderSum();
    }
    // Save was pressed while the name was being suggested: the note goes, and Save is pressed again by the person
    if (S.k2nameWait && !k2Naming()) {
      S.k2nameWait = false;
      const wait = $('#finish-err'); if (wait) wait.hidden = true;
      if (S.step === STEP.FINISH) say('The name is ready. Press Save to save.');
    }
  }
  async function k2Send(key, f, pick) {
    const m = /^([a-z]{2,20})-(day|night)$/.exec(key); if (!m || !f) return;
    S.k2err[key] = ''; S.k2sending[key] = true; k2RenderBackdrops();
    let ok = false, words = '';
    try {
      const q = new URLSearchParams({ place: m[1], light: m[2], name: f.name });
      const res = await fetch('/api/backdrop?' + q.toString(), { method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
        headers: { 'Content-Type': 'application/octet-stream' }, body: f });
      if (res.status === 403) stopped();
      let data = null; try { data = await res.json(); } catch (_) { data = null; }
      ok = res.status === 200 && data && data.ok === true; words = data && data.problem ? str(data.problem) : '';
    } catch (_) { words = 'The file could not be sent. Pick it again.'; }
    S.k2sending[key] = false;
    if (ok) { S.k2up[key] = f.name; say('Sent: ' + f.name); } else S.k2err[key] = words || 'The file could not be sent. Pick it again.';
    if (S.step === STEP.BACKDROPS) k2RenderBackdrops();
    if (ok && pick) k2Name(key, f, pick);
  }
  function k2ReadVoice(f) {
    S.k2voice = S.k2voice || {};
    const rd = new FileReader();
    const took = (name, sample, problem) => { // a file that will not do also drops the one picked before
      Object.assign(S.k2voice, { name, sample_b64: sample, fileErr: problem });
      const e = $('#k2-voicewav-err'); if (e) e.textContent = problem;
      const h = $('#k2-voicewav-hint'); if (h) h.textContent = k2VoiceHint(S.k2voice);
    };
    rd.onload = () => {
      const bytes = new Uint8Array(rd.result), problem = L.voiceFileProblem(f.name, f.size, bytes.subarray(0, 64 * 1024));
      if (problem) took('', '', problem);
      else took(f.name, L.toBase64(bytes), '');
    };
    rd.onerror = () => took('', '', K2_UNREAD);
    rd.readAsArrayBuffer(f);
  }
  function k2ReadKeyFile(name, f) {
    const rd = new FileReader();
    const took = (text, problem) => {
      S.k2keyFile = text;
      const e = $('#k2key-' + name + '-err'); if (e) e.textContent = problem;
    };
    rd.onload = () => took(String(rd.result || ''), '');
    rd.onerror = () => took('', K2_UNREAD);
    rd.readAsText(f);
  }
  document.addEventListener('change', e => {
    if (!S.k2) return;
    const t = e.target;
    if (k2Ticked(t)) return;
    if (t.dataset && t.dataset.k2bd && t.files && t.files[0]) {
      const key = t.dataset.k2bd, pick = S.k2pick[key] = (S.k2pick[key] || 0) + 1; // this file's turn in its slot
      S.k2naming[key] = false; // an earlier file's question no longer holds Save
      k2Send(key, t.files[0], pick);
    }
    else if (t.id === 'k2-voicewav' && t.files && t.files[0]) k2ReadVoice(t.files[0]);
    else if (t.dataset && t.dataset.k2file && t.files && t.files[0]) k2ReadKeyFile(t.dataset.k2file, t.files[0]);
  });
  document.addEventListener('input', e => {
    if (!S.k2) return;
    const t = e.target;
    if (t.dataset && t.dataset.k2title) { S.k2titles[t.dataset.k2title] = t.value; S.k2typed[t.dataset.k2title] = true; }
    if (t.dataset && t.dataset.k2sub) S.k2subs[t.dataset.k2sub] = t.value;
    if (t.dataset && t.dataset.k2word) { if (!S.k2words) S.k2words = {}; S.k2words[t.dataset.k2word] = t.value; }
    if (t.dataset && t.dataset.k2menu) { if (!S.k2menus) S.k2menus = {}; S.k2menus[t.dataset.k2menu] = t.value; }
    if (t.dataset && t.dataset.k2key) k2ShowFollows(t);
    if (t.id === 'k2-calid') k2CalLine();
    if (t.id === 'k2-voicewords') S.k2voice.words = t.value;
  });
  document.addEventListener('click', e => {
    const b = S.k2 && e.target.closest && e.target.closest('[data-k2show]'); if (!b) return;
    const i = document.getElementById(b.dataset.k2show); if (!i) return;
    const show = i.type === 'password'; i.type = show ? 'text' : 'password';
    b.textContent = show ? 'Hide' : 'Show'; b.setAttribute('aria-pressed', String(show));
  });
  document.addEventListener('click', e => {
    const b = S.k2 && e.target.closest && e.target.closest('[data-k2own]');
    if (b) k2OwnRemove(b.dataset.k2own, Number(b.dataset.i));
  });
  // what the boxes say now, in the shape changedSettings compares with what they started with
  function k2Now() {
    const now = {};
    Object.keys(K2_BOX).forEach(name => { const box = document.getElementById(K2_BOX[name]); if (box) now[name] = box.value; });
    const pick = sel => { const r = document.querySelector(sel); return r ? r.value : null; };
    const val = (id, keep) => { const i = document.getElementById(id); return i ? i.value : keep; };
    const base = S.k2base || {};
    const first = pick('input[name=k2first]:checked'); now.ai_service = first === null ? base.ai_service : first;
    const voice = pick('input[name=k2voice]:checked'); now.voice_engine = voice === null ? base.voice_engine : voice;
    now.elevenlabs_voice_id = val('k2-voiceid', base.elevenlabs_voice_id);
    const wa = document.getElementById('k2-wa'); now.whatsapp_enabled = wa ? wa.checked : base.whatsapp_enabled;
    now.whatsapp_briefing_number = val('k2-wanumber', base.whatsapp_briefing_number);
    now.google_calendar_id = val('k2-calid', base.google_calendar_id);
    now.assistant_name = val('aname', base.assistant_name);
    S.k2now = now;
    return now;
  }
  function k2Keys() {
    const typed = {};
    $$('#k2-keys input[data-k2key]').forEach(i => { typed[i.dataset.k2key] = i.value; });
    if (S.k2keyFile) typed.google_service_account = S.k2keyFile;
    return K2.keysOut(typed);
  }
  function k2Body() {
    const saved = S.k2.settings && typeof S.k2.settings === 'object' ? S.k2.settings : {};
    const voice = S.k2voice && S.k2voice.sample_b64 ? S.k2voice : null;
    const body = K2.finishBody(K2.changedSettings(S.k2base || {}, k2Now(), saved), K2.picksOut(S.k2up), K2.titlesOut(S.k2titleBase, S.k2titles), k2Keys(), voice,
      K2.titlesOut(S.k2subBase, S.k2subs), K2.titlesOut(S.k2wordBase, S.k2words), K2.titlesOut(S.k2menuBase, S.k2menus));
    const sent = S.k2sent || {}, again = (part, back) => K2.sentAgain(body.choices[part], sent[part], back);
    const was = (rows, key) => id => str((list(rows).find(x => x.id === id) || {})[key]); // the saved words; '' when none were
    again('settings', name => { // an AI or a voice that was never picked cannot be sent, nor an empty name
      const now = S.k2now[name], none = !str(now).trim() && ['ai_service', 'voice_engine', 'assistant_name'].includes(name);
      return none ? undefined : K2.valueOf(name, now, saved[name]);
    });
    again('titles', was(S.k2.places, 'title')); again('subs', was(S.k2.places, 'sub'));
    again('words', was(S.k2.node_words, 'word')); again('menus', id => str(S.k2menuBase[id]));
    const icon = k2Icon(); // R-INS-88: sent only when it differs from the saved one (none saved: the head)
    if (icon && (icon !== (L.iconOf(S.cat.appIcon) || 'head') || sent.app_icon)) body.choices.app_icon = icon;
    const films = crChange(); // films and local news: only what changed (R-PRV-48)
    if (films) body.choices.city_record = films;
    Object.assign(body.choices, k2TicksOut());
    return body;
  }
  // the icon picture picked on step 1 (its own file, never the owner's settings)
  const k2Icon = () => { const r = document.querySelector('input[name=app_icon]:checked'); return r ? L.iconOf(r.value) : ''; };
  function k2Check(step) {
    if (step === STEP.CITY) return crOk();
    if (step === STEP.CONNECT && S.k2voice && S.k2voice.sample_b64 && !String(S.k2voice.words || '').trim()) {
      const e = $('#k2-voicewords-err'); if (e) e.textContent = 'Type the words spoken in the recording, or pick no recording.';
      const f = $('#k2-voicewords'); if (f) f.focus();
      return false;
    }
    if ((step === STEP.BACKDROPS || step === STEP.FINISH) && k2Busy()) {
      say('Wait until your photo or video has been sent.'); return false;
    }
    if (step === STEP.FINISH && k2Naming()) { // Save waits for a name still being suggested (finding 14)
      const words = 'A name for your photo or video is still being suggested. Press Save again in a moment.';
      failBox({}, words); S.k2nameWait = true; say(words); return false;
    }
    return true;
  }
  function k2RenderSum() {
    const b = k2Body(), rows = [];
    const names = Object.fromEntries(list(S.k2.keys).map(k => [k.name, k.words]));
    const placeWords = Object.fromEntries(list(S.k2.places).map(p => [p.id, p.words]));
    // fix 9: the name as it will be saved (an emptied box keeps the saved one), with its Change button
    rows.push(['Assistant name', esc(str(b.choices.settings.assistant_name) || A()), STEP.NAME]);
    rows.push(['Icon', k2Icon() === 'robot' ? 'Robot' : 'Head', STEP.NAME]); // R-INS-88
    const set = Object.keys(b.choices.settings), ticks = k2TicksSum(b.choices);
    if (ticks) rows.push(['What it does', ticks, STEP.PICK]);
    // beside a city choice or a changed tick, or after a Save that saved a part, "None" would not be true
    if (set.length || !(crSum() || ticks || S.partSaved)) rows.push(['Settings changed', set.length ? `<ul>${set.map(k => `<li>${esc(k)}: ${esc(K2.shown(b.choices.settings[k]))}</li>`).join('')}</ul>` : 'None: every setting stays as it is', STEP.CITY]);
    const keys = Object.keys(b.keys);
    rows.push(['Keys', keys.length ? keys.map(k => `<span class="chip">${esc(names[k] || k)}: typed (hidden)</span>`).join('') +
      (S.k2.key_warning ? `<p class="hint warn">${esc(S.k2.key_warning)}</p>` : '') : 'None typed: ' + esc(K2N() ? K2N() + "'s saved keys" : 'the saved keys') + ' stay as they are', STEP.CONNECT]);
    const picks = Object.keys(b.choices.backdrops).flatMap(p => Object.keys(b.choices.backdrops[p]).map(l => (placeWords[p] || p) + ' ' + l));
    const titles = Object.keys(b.choices.titles).map(p => (placeWords[p] || p) + ': ' + (b.choices.titles[p] || 'the words it shows now'));
    const subs = Object.keys(b.choices.subs || {}).map(p => (placeWords[p] || p) + ': ' + (b.choices.subs[p] || 'the line it shows now'));
    rows.push(['Backdrops', (picks.length ? 'New: ' + esc(picks.join(', ')) : 'Every place keeps what it has') +
      (titles.length ? '<br>Names shown over: ' + esc(titles.join('; ')) : '') +
      (subs.length ? '<br>Lines under: ' + esc(subs.join('; ')) : '') +
      (Object.keys(b.choices.words || {}).length ? '<br>Small words changed: ' + esc(Object.keys(b.choices.words)
        .map(id => (str((list(S.k2.node_words).find(n => n.id === id) || {}).label) || id) + ': ' + (b.choices.words[id] || 'the word it came with'))
        .join('; ')) : '') +
      (Object.keys(b.choices.menus || {}).length ? '<br>Side menu lines changed: ' + esc(Object.keys(b.choices.menus)
        .map(id => (str((list(S.k2.menu_words).find(m => m.id === id) || {}).label) || id) + ': ' + (b.choices.menus[id] || 'no line'))
        .join('; ')) : ''), STEP.BACKDROPS]);
    if (b.voice) rows.push(['Voice recording', 'A new recording: ' + esc(S.k2voice.name || ''), STEP.CONNECT]);
    if (crSum()) rows.push(['Films and local news', crSum(), STEP.CITY]);
    if (K2.nothing(b)) rows.push(['Save', 'Nothing is changed: Save keeps ' + esc(A()) + ' exactly as it is.', 0]);
    $('#sum').innerHTML = rows.map(([k, val, step]) => `<dt>${k}</dt><dd>${val}</dd><dd>${step ? `<button type="button" class="btn sm" data-go="${step}" aria-label="Change ${k}">Change</button>` : ''}</dd>`).join('');
  }
  function k2WipeKeys() {
    $$('#k2-keys input').forEach(i => { i.value = ''; if (i.type !== 'file') { i.type = 'password'; k2ShowFollows(i); } });
    S.k2keyFile = ''; S.k2voice = {};
  }
  async function k2Finish() {
    if (S.busy || S.gone) return;
    if (!k2Check(STEP.CONNECT)) { go(STEP.CONNECT); return; }
    if (!k2Check(STEP.FINISH)) { if (k2Busy()) go(STEP.BACKDROPS); return; } // a name still coming: stay here
    if (!crOk()) return; // a time that is no time would be refused
    const body = k2Body(), own = crLeft();
    S.busy = true;
    $$('#menu [data-go], #sum button').forEach(b => { b.disabled = true; });
    $('#next').disabled = true; $('#back').disabled = true; $('#panel').setAttribute('aria-busy', 'true');
    $('#next').textContent = 'Saving…'; $('#finish-err').hidden = true;
    const wait = $('#wait'); $('#wait-words').textContent = Object.keys(body.keys).length ? 'The AI keys you typed are checked with their makers first.' : ''; wait.hidden = false;
    say('Saving.');
    const r = await sendSave(body);
    S.busy = false; wait.hidden = true; $('#panel').removeAttribute('aria-busy');
    if (r && r.status === 200 && r.data.ok === true) { wipeKeys(); k2DoneWords(r.data, own); go(STEP.DONE); return; }
    const d = L.answered(r);
    if (!d || L.savedPart(d)) { // some of it is stored, or may be: k2Body sends again what is set back
      const c = body.choices, had = S.k2sent || {};
      S.k2sent = { app_icon: c.app_icon || had.app_icon };
      ['settings', 'titles', 'subs', 'words', 'menus', 'node_ticks', 'tool_ticks'].forEach(k => { S.k2sent[k] = Object.assign({}, had[k], c[k]); });
    }
    menuState(); $$('#sum button').forEach(b => { b.disabled = false; });
    $('#next').disabled = S.gone; $('#back').disabled = S.gone; $('#next').textContent = 'Save';
    failBox(d, d ? L.finishProblem(r.status) : '', d ? 'The Settings window could not save your changes.' : 'No proper answer came from the Settings window.');
  }
  function k2DoneWords(d, own) {
    const saved = list(d.saved).map(str).filter(Boolean), notes = list(d.notes).map(str).filter(Boolean), left = own.concat(L.doneParts(d).notSaved);
    // something left out: did this Save, or an earlier one of this page, save a part? sendSave has counted this one in already.
    // 'maybe': an earlier one had no proper answer and this one saved nothing, so neither is claimed
    const none = left.length && !S.partSaved, unsure = left.length && S.partSaved === 'maybe';
    $('#h1-' + STEP.DONE).textContent = unsure ? document.title : A() + "'s settings are " + (none ? 'not changed' : left.length ? 'partly saved' : 'saved');
    doneLead(none ? 'Nothing was saved. Why is listed below.' : unsure ? 'It is not known whether your earlier Save went through. Open Settings again to see what is stored.'
      : left.length ? PART_SAVED : 'What you changed is saved' + (K2N() ? ' in ' + K2N() : '') + '; everything else stays as it was.');
    let h = doneLeft(left);
    if (saved.length) h += `<p>Kept in ${esc(K2N() ? K2N() + "'s key store" : 'the key store')}, and wiped from this page: ${esc(saved.join(', '))}.</p>`;
    if (notes.length) h += `<ul>${notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>`;
    $('#done-words').innerHTML = h;
  }
