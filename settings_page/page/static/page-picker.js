'use strict';
// "What it does": the picker, what is used from the ticks, and the list to have ready.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- the picker
  // money buttons only where there is a connector or a key (1.0.3): no extra broker node; another broker is the person's own to sort out.
  // A usage card only with its AI ticked on "Your AIs" (R3, 1.1.2)
  function sectionNodes(s) { return s.nodes.filter(n => L.usageOk(n.id, aiTicked())); }
  // a ready section with no node to offer (the AI section with neither Claude nor Gemini ticked) is left out, unless it holds own nodes
  const allSecs = () => (S.cat ? S.cat.sections : []).filter(s => sectionNodes(s).length || (S.sec[s.id] && S.sec[s.id].own.length))
    .map(s => ({ def: s, st: S.sec[s.id], own: false }))
    .concat(S.own.map(o => ({ def: { id: o.id, name: o.name, sub: 'A section of your own: each node opens a web page.', nodes: [] }, st: o, own: true })));
  const count = st => st.nodes.size + st.own.length;
  const accounts = st => ACCOUNTS.filter(id => st.nodes.has(id)).length;
  const counted = () => allSecs().filter(x => x.st.on && count(x.st) > 0).length;

  // the cards the picker, the everyday tools and the saved-picks list are drawn with: one markup for all three
  const tickHtml = (id, attrs, name, what, more) => `<input type="checkbox" id="${id}" ${attrs} aria-describedby="${id}-d">
      <label for="${id}"><b>${esc(name)}</b><span id="${id}-d">${esc(what)}</span>${more || ''}</label>`;
  const nodeCard = (cls, inner) => `<div class="node${cls}">${inner}</div>`;
  const ownCard = (name, words, more) => nodeCard(' picked', `<span aria-hidden="true" class="plus">+</span><div class="grow"><b>${esc(name)}</b><span>${esc(words)}</span>${more || ''}</div>`);
  const secCard = (look, on, head, body) => `<div class="sec ${look}${on ? ' on' : ''}"><div class="sech">${head}</div>${body}</div>`;
  const toolCard = inner => `<div class="tool">${inner}</div>`;
  // the limit of a section, the same on the owner's page (page-k2.js): how many it holds, and the line under a full one
  // (over the limit, it says how many to untick before another can be picked)
  const isFull = n => n >= MAX();
  const cntHtml = (n, name) => `<span class="cnt${isFull(n) ? ' full' : ''}" aria-live="polite">${n} of ${MAX()}<span class="sr"> nodes picked in ${esc(name)}</span></span>`;
  const fullNote = (n, more) => `<p class="full-note">${n} of ${MAX()}: this section is ${n > MAX() ? `over its limit. Untick ${n - MAX() + 1}` : 'full. Untick one'} to pick another${more || ''}.</p>`;

  function nodeHtml(s, st, n, full) {
    const id = 'n-' + s.id + '-' + n.id.replace(/[^a-z0-9-]/gi, ''), on = st.nodes.has(n.id);
    let dis = !on && full, why = '';
    if (n.id === PORTFOLIO && accounts(st) < ACCOUNTS.length) { dis = true; why = '<small>Tick Webull Main and Webull Crypto first.</small>'; }
    const later = LATER[n.id] ? `<small${n.id === 'ibkr-tracker' ? '' : ' class="later"'}>${esc(LATER[n.id])}</small>` : '';
    return nodeCard((on ? ' picked' : '') + (dis ? ' dim' : ''), tickHtml(id, `data-act="node" data-s="${esc(s.id)}" data-n="${esc(n.id)}"${on ? ' checked' : ''}${dis ? ' disabled' : ''}`,
      fill(n.name), fill(n.what), `<small>Needs: <em>${esc(fill(n.needs))}</em></small>${why}${later}`));
  }
  // DRS Companion's notice, standing out wherever it is ticked, before anything is downloaded (R-INS-78):
  // under its node on "What it does", at the top of "Have these ready" and on the same steps in Settings.
  const COMPANION = 'drs-companion';
  function companionNoticeHtml() {
    const k = S.cat && S.cat.companionNotice; if (!k) return '';
    return `<div class="notice notice-strong" role="note"><div><b>${esc(k.title)}</b><p class="must">${esc(k.must)}</p>` +
      `<ul>${k.points.map(p => `<li>${esc(p)}</li>`).join('')}</ul></div></div>`;
  }
  function ownHtml(s, o, i) {
    return ownCard(o.name, 'Your own node: opens ' + o.url, `
      <button type="button" class="x" data-act="ownrm" data-s="${esc(s.id)}" data-i="${i}" aria-label="Remove ${esc(o.name)}">Remove</button>`);
  }
  function renderPicker(focus) {
    if (!S.cat) return;
    const M = MAX();
    let h = '';
    for (const { def: s, st, own } of allSecs()) {
      const n = count(st), full = isFull(n), cid = 's-' + s.id, name = secName(s);
      const head = tickHtml(cid, `data-act="sec" data-s="${esc(s.id)}"${st.on ? ' checked' : ''}${st.on ? ` aria-controls="${cid}-nodes"` : ''}`,
        name, fill(s.sub || (isCity(s.id) ? 'News and films from ' + name + '.' : ''))) +
        (st.on ? cntHtml(n, name) : '') +
        (own ? `<button type="button" class="btn sm" data-act="secrm" data-s="${esc(s.id)}">Remove section</button>` : '');
      let body = '';
      if (st.on) {
        body += `<div class="nodes" id="${cid}-nodes">`;
        // R3 (1.1.2): the section of the usage cards says which AIs have one
        if (s.nodes.some(nd => L.USAGE_AI[nd.id])) body += `<p class="hint mt0">Claude Usage is here when Claude is ticked on Your AIs, and Gemini Usage when Gemini is. ` +
          `ChatGPT, Grok, DeepSeek and Muse need no tick: each one's usage card appears by itself once its key is saved.</p>`;
        body += `<fieldset><legend class="sr">Nodes in ${esc(name)}</legend><div class="ngrid">`;
        sectionNodes(s).forEach(nd => { body += nodeHtml(s, st, nd, full); if (nd.id === COMPANION && st.nodes.has(COMPANION)) body += companionNoticeHtml(); });
        st.own.forEach((o, i) => { body += ownHtml(s, o, i); });
        body += `</div></fieldset><div class="nact">`;
        if (s.nodes.length) body += `<button type="button" class="btn sm" data-act="all" data-s="${esc(s.id)}">All of these</button>`;
        const d = S.drafts[s.id] || {};
        body += `<div class="own" role="group" aria-label="Add your own node to ${esc(name)}">
          <div><label for="on-${s.id}">Your own node: name</label><input class="in" id="on-${s.id}" maxlength="40" data-draft="${esc(s.id)}" data-k="name" value="${esc(d.name || '')}" placeholder="For example Weather map"${full ? ' disabled' : ''}></div>
          <div><label for="ou-${s.id}">Web address it opens</label><input class="in" id="ou-${s.id}" maxlength="300" data-draft="${esc(s.id)}" data-k="url" value="${esc(d.url || '')}" placeholder="example.com"${full ? ' disabled' : ''} aria-describedby="oe-${s.id}"></div>
          <button type="button" class="btn sm" data-act="ownadd" data-s="${esc(s.id)}"${full ? ' disabled' : ''}>Add your own</button></div></div>
          <p class="err" id="oe-${s.id}" role="alert">${esc(d.err || '')}</p>`;
        if (full) body += fullNote(n, ', or make a section of your own');
        else if (!n) body += `<p class="hint">Nothing ticked yet: this section stays off until you tick a node.</p>`;
        body += `</div>`;
      }
      h += secCard(tone(s.id, own), st.on, head, body);
    }
    $('#picker').innerHTML = h;
    $('#newsec').innerHTML = S.addingSection
      ? `<div class="own" role="group" aria-label="New section"><div><label for="ns-name">Name of your section</label><input class="in" id="ns-name" maxlength="19" placeholder="For example Hobbies" value="${esc(S.drafts.newsec || '')}" aria-describedby="ns-err"></div>
         <button type="button" class="btn sm" data-act="secadd">Add section</button><button type="button" class="btn sm" data-act="seccancel">Cancel</button></div><p class="err" id="ns-err" role="alert">${esc(S.drafts.newsecErr || '')}</p>`
      : `<button type="button" class="btn sm" data-act="secnew">+ Add a section of your own</button>`;
    $('#limit-note').textContent = 'Up to ' + M + ' nodes a section, your own included. Sections have no limit (now ' + counted() + ' with something ticked): when they are more than your screen holds, the menu scrolls.';
    tickCheck();
    markAll();
    if (focus) { const e = document.getElementById(focus); if (e) e.focus(); }
  }
  function renderTools() {
    if (!S.cat) return;
    $('#tools').innerHTML = S.cat.tools.map(t => toolCard(tickHtml('t-' + esc(t.id), `data-act="tool" data-t="${esc(t.id)}"${S.tools[t.id] ? ' checked' : ''}`,
      t.name, t.what, TOOL_LATER[t.id] ? `<small>${esc(TOOL_LATER[t.id])}</small>` : ''))).join('');
    markAll();
  }
  const secById = id => allSecs().find(x => x.def.id === id);
  const pickErr = t => { $('#pick-err').textContent = t || ''; };

  function onPicker(e) {
    const t = e.target.closest('[data-act]'); if (!t) return;
    const act = t.dataset.act, x = secById(t.dataset.s), st = x && x.st;
    if (e.type === 'change') {
      pickErr('');
      if (act === 'sec') { st.on = t.checked; say(secName(x.def) + (st.on ? ' on. Its nodes are shown below it, none ticked.' : ' off.')); renderPicker(t.id); }
      else if (act === 'node') {
        if (t.checked) {
          if (count(st) < MAX()) st.nodes.add(t.dataset.n);
        } else st.nodes.delete(t.dataset.n);
        if (x.def.id === 'financial' && accounts(st) < ACCOUNTS.length) st.nodes.delete(PORTFOLIO);
        renderPicker(t.id);
      } else if (act === 'tool') { S.tools[t.dataset.t] = t.checked; tickCheck(); }
      return;
    }
    if (e.type !== 'click' || t.tagName !== 'BUTTON') return;
    pickErr('');
    if (act === 'all') {
      fillSection(x.def, st);
      say(count(st) + ' of ' + MAX() + ' picked in ' + secName(x.def)); renderPicker(t.id);
    } else if (act === 'ownadd') {
      const d = S.drafts[x.def.id] = S.drafts[x.def.id] || {};
      const name = (d.name || '').trim(); const url = webAddress(d.url);
      if (!name) { d.err = 'Type a name for your node.'; renderPicker('on-' + x.def.id); return; }
      if (!url) { d.err = 'Type a web address, for example example.com.'; renderPicker('ou-' + x.def.id); return; }
      if (count(st) >= MAX()) return;
      st.own.push({ name: name.slice(0, 40), url }); S.drafts[x.def.id] = {};
      say(name + ' added. ' + count(st) + ' of ' + MAX() + ' picked.'); renderPicker(count(st) >= MAX() ? 's-' + x.def.id : 'on-' + x.def.id);
    } else if (act === 'ownrm') { st.own.splice(+t.dataset.i, 1); say('Removed.'); renderPicker('s-' + x.def.id); }
    else if (act === 'secnew') { S.addingSection = true; renderPicker('ns-name'); }
    else if (act === 'seccancel') { S.addingSection = false; S.drafts.newsec = ''; S.drafts.newsecErr = ''; renderPicker(); }
    else if (act === 'secadd') {
      const nm = L.oneSpaced(S.drafts.newsec); // spaces as the server keeps them (R-STP-47)
      // what the save refuses too: every section's id and name, one that is not shown included (choices_check.py _own_sections)
      const names = S.cat.sections.flatMap(s => [s.id, secName(s)]).concat(S.own.map(o => o.name));
      const taken = names.some(y => L.oneSpaced(y).toLowerCase() === nm.toLowerCase());
      if (!nm || taken) { S.drafts.newsecErr = nm ? 'There is already a section with that name.' : 'Type a name for your section.'; renderPicker('ns-name'); return; }
      const id = 'own' + (++S.ownSeq);
      S.own.push({ id, name: nm, on: true, nodes: new Set(), own: [] });
      S.addingSection = false; S.drafts.newsec = ''; S.drafts.newsecErr = '';
      say(nm + ' added. Give it nodes of your own.'); renderPicker('on-' + id);
    } else if (act === 'secrm') { S.own = S.own.filter(o => o.id !== x.def.id); say('Section removed.'); renderPicker(); }
  }
  function fillSection(def, st) {
    const nodes = sectionNodes(def);
    for (const nd of nodes) { if (count(st) >= MAX()) break; if (nd.id !== PORTFOLIO) st.nodes.add(nd.id); }
    if (nodes.some(nd => nd.id === PORTFOLIO) && count(st) < MAX() && accounts(st) >= ACCOUNTS.length) st.nodes.add(PORTFOLIO);
  }
  const LOGIN = /^(?:[a-z][a-z0-9+.-]*:)?\/*[^/?#]*@/i; // a web address with a login before the site's name
  function webAddress(raw) {
    let url = str(raw).trim(); if (!url || /\s/.test(url)) return '';
    if (!/^[a-z][a-z0-9+.-]*:/i.test(url)) url = 'https://' + url;
    if (LOGIN.test(url)) return '';
    try { const u = new URL(url); return (u.protocol === 'https:' || u.protocol === 'http:') && /\./.test(u.hostname) ? url : ''; } catch (_) { return ''; }
  }
  $('#takeall').addEventListener('click', () => {
    if (!S.cat) return;
    // every ready section, Google included; a usage card only with its AI ticked (R3), so the AI section may have none
    S.cat.sections.forEach(s => { const st = S.sec[s.id]; if (!sectionNodes(s).length) return; st.on = true; fillSection(s, st); });
    S.cat.tools.forEach(t => { S.tools[t.id] = true; });
    renderPicker(); renderTools();
    pickErr(''); say('Everything ticked. Untick what you do not want.'); $('#takeall').focus();
  });
  $('#clearall').addEventListener('click', () => {
    if (!S.cat) return;
    S.cat.sections.forEach(s => { const st = S.sec[s.id]; st.on = false; st.nodes.clear(); st.own = []; });
    S.own = []; S.cat.tools.forEach(t => { S.tools[t.id] = false; });
    pickErr(''); renderPicker(); renderTools(); say('Everything unticked.'); $('#clearall').focus();
  });
  ['change', 'click'].forEach(ev => { $('#picker').addEventListener(ev, onPicker); $('#newsec').addEventListener(ev, onPicker); $('#tools').addEventListener(ev, onPicker); });
  document.addEventListener('input', e => {
    const t = e.target;
    if (t.dataset && t.dataset.draft) { const d = S.drafts[t.dataset.draft] = S.drafts[t.dataset.draft] || {}; d[t.dataset.k] = t.value; d.err = ''; }
    if (t.id === 'ns-name') S.drafts.newsec = t.value;
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || !e.target.closest) return;
    const own = e.target.closest('.own'); if (!own) return;
    e.preventDefault(); const b = own.querySelector('[data-act=ownadd],[data-act=secadd]'); if (b && !b.disabled) b.click();
  });

  // ---- what is used, from the ticks only
  const used = () => allSecs().filter(x => x.st.on && count(x.st) > 0);
  // the person's own links the page holds now, and those it held in this visit and holds no more: only these are taken out
  // of the settings by a Save (R-STP-49); each as [section, name, address], a section of one's own as "own:" and its name
  const ownHeld = () => used().flatMap(x => x.st.own.map(o => [x.own ? 'own:' + x.def.name : x.def.id, o.name, o.url]));
  function without(all, some) {
    const left = some.map(x => JSON.stringify(x));
    return all.filter(x => { const at = left.indexOf(JSON.stringify(x)); if (at < 0) return true; left.splice(at, 1); return false; });
  }
  function ownGone() {
    const now = ownHeld(), gone = without(S.ownSeen || [], now);
    S.ownSeen = gone.concat(now); return gone;
  }
  const has = id => used().some(x => x.st.nodes.has(id));
  const hasGithub = () => used().some(x => Array.from(x.st.nodes).some(isGithub));
  // every AI ticked on "Your AIs" (step 3), in the catalog's order, and the one that answers first
  const aiTicked = () => $$('input[name=ai]:checked').map(i => i.value);
  // the step-3 rule (1.1.2): nothing past "Your AIs" opens until at least one AI is ticked
  const aiOk = () => S.k2 ? true : aiTicked().length > 0; // the owner's page: no AI ticks, never held at Your AIs (R-PRV-48c)
  const aiPicked = () => L.firstAi(aiTicked(), (document.querySelector('input[name=aifirst]:checked') || {}).value);
  const aiName = id => { const a = S.cat && S.cat.ai.find(x => x.id === id); return a ? a.name : id; };

  // ---- step 5, "Have these ready": the list from the ticks (the AIs too), and its tick
  const handyNow = () => L.handyList({ ais: aiTicked(), nodes: used().flatMap(x => Array.from(x.st.nodes)), tools: S.tools,
    saved: { keys: Object.keys(S.saved).filter(isSaved), voice: S.cat ? S.cat.voiceSaved : null } });
  function renderHandy() {
    const companion = used().some(x => x.st.nodes.has(COMPANION)) ? companionNoticeHtml() : '';
    $('#handy4').innerHTML = companion + `<ul class="need">${handyNow().map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
  }
  // the list changed after the tick (an AI, a section or a tool ticked or unticked): the tick is cleared
  function tickCheck() {
    if (L.skipsReady(S)) S.readTick = true; // Settings and the page after the install: the list was shown once, before the install
    else if (S.readTick && !L.tickHolds(S.readSig, handyNow())) { S.readTick = false; S.readSig = ''; }
    const box = $('#readtick'); if (box) box.checked = S.readTick;
    menuState();
  }
  function menuState() {
    $$('#menu [data-go]').forEach(b => { b.disabled = !L.menuOpen(+b.dataset.go, S.max, S.readTick, aiOk()) || L.planStop(+b.dataset.go, S) !== +b.dataset.go || S.step === STEP.DONE || S.busy || S.gone; });
    if (S.step === STEP.READY) $('#next').disabled = S.gone || !S.cat || !S.readTick;
  }
  // "Download this list" (R-INS-43): the ticks are saved for the next run, the list goes to a file
  $('#savelist').addEventListener('click', async () => {
    const r = await saveProgress();
    const url = URL.createObjectURL(new Blob([L.listText(A(), handyNow())], { type: 'text/plain' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: L.listFileName(A()) });
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    // the page cannot tell whether the file was kept (a cancelled Save box looks the same): it says only what it knows
    const again = ' If no file came, press the button again.';
    const words = r && r.status === 200 ? 'Your ticks are saved. You can stop here: run Setup again and they are filled in.' + again
      : 'Your ticks could not be saved for next time.' + again;
    $('#savelist-msg').textContent = words; say(words);
  });
  $('#readtick').addEventListener('change', e => {
    S.readTick = e.target.checked; S.readSig = S.readTick ? L.handySig(handyNow()) : '';
    $('#readtick-err').textContent = '';
    menuState(); say(S.readTick ? 'Ticked. Next works now.' : 'Not ticked. Next waits for the tick.');
  });
