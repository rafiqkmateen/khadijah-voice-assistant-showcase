'use strict';
// "Films and local news" on step 2, both pages: the city record, the translation, the showings and the times.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names; each one here starts with "cr".
// The rules are CR's (page.js). S.cr is null while there is nothing to choose or it cannot be shown: then nothing here is checked or sent.
  // under a control greyed for want of a record: what is done with what is saved in it, else what to do
  const crCanPick = info => list(info.records).some(r => !r.problem);
  const crNoRecord = info => (crCanPick(info) ? 'Pick a city record first.' : 'No city record can be picked just now.');
  const crSavedOff = info => 'This is saved as off, so films are not translated. ' + (crCanPick(info) ? 'To turn it on again, pick a city record first.' : crNoRecord(info));
  const crOwnWords = "Your first language is the one this cinema's site is written in, so there is nothing to translate.";

  // ---- what the page knows
  // the cinema address picked on Connect, exactly as this Save sends it (buildChoices); the owner's page never asks for one
  const crAddress = () => (!S.k2 && asked('cinema') && cinemaAnswers().cinema_theater_url) || '';
  // the Coming Soon address typed there, the same way. Only the saved one is ever named (crRecord); this one takes back a promise
  const crSoon = () => (!S.k2 && asked('cinema') && cinemaAnswers().cinema_coming_soon_url) || '';
  const crUse = () => CR.inUse(S.cr.info, S.cr.now, crAddress());
  // a saved time that is no clock time, under a blank box greyed for want of a record: it stays saved, so its mark says that
  const crBadTimeStays = k => !crUse().record && S.cr.info.saved[k + '_bad'] && !S.cr.now[k];
  // the languages as this Save will keep them, for CR.ownLanguage; null: the saved ones stay
  function crLanguages() {
    const text = $('#f-lang').value;
    if (!S.k2) return text.split(',').some(x => x.trim()) ? { text, asText: false } : null;
    if (text.trim() === str((S.k2base || {}).user_languages).trim()) return null;
    return { text, asText: typeof (S.k2.settings || {}).user_languages === 'string' };
  }
  const crOwn = use => CR.ownLanguage(use.record, crLanguages());
  const crOut = () => { const use = crUse(); return CR.change(S.cr.info, S.cr.now, use, crOwn(use)); };
  // the change to send, or null when there is none
  function crChange() {
    const out = S.cr ? crOut() : {};
    return Object.keys(out).length ? out : null;
  }
  // the summary's row: the changes still to save, then the warnings, then what a Save that failed did save; '' when there are none
  function crSum() {
    if (!S.cr) return '';
    const { info, now, done } = S.cr, use = crUse(), out = crOut();
    const listed = lines => (lines.length ? `<ul>${lines.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '');
    return listed(CR.lines(info, now, use, out)) +
      CR.warnings(info, now, use, out, crAddress()).map(x => `<p class="hint warn">${esc(x)}</p>`).join('') +
      (done.length ? '<p class="hint">Already saved:</p>' + listed(done) : '');
  }
  // what a Save leaves out, in the last page's words: a list of one sentence, or empty. Taken as the body is built: the cinema's
  // address may change while the Save runs
  const crLeft = () => (S.cr ? [CR.leftOut(S.cr.info, S.cr.now, crUse(), crAddress(), true)].filter(Boolean) : []);

  // ---- drawing: once when the page starts (and after a Save that failed), then only what changes, so the keyboard keeps its place
  function crHtml(info) {
    const option = (value, words, off) => `<option value="${esc(value)}"${off ? ' disabled' : ''}>${esc(words)}</option>`;
    const records = list(info.records).map(r => option(r.id, CR.title(info, r) + (r.problem ? ', cannot be used' : ''), !!r.problem)).join('');
    const gone = S.cr.now.id === CR.GONE ? option(CR.GONE, 'The record saved earlier cannot be used', true) : '';
    const time = (id, words) => `<div><label for="${id}">${words}</label><input id="${id}" class="in" maxlength="5" autocomplete="off" spellcheck="false" aria-describedby="cr-time-hint cr-time-err"></div>`;
    return `<h2 id="cr-h">Films and local news</h2>
      <p class="hint tight" id="cr-lead">A city record tells ${esc(A())} how to read one cinema's website and part of the local news. Nothing here changes “Your city”.</p>
      <p class="hint warn" id="cr-note" hidden></p>
      <p class="hint" id="cr-suggest" hidden><span></span> <button type="button" class="btn sm" id="cr-take">Choose it</button></p>
      <div class="facts" role="group" aria-labelledby="cr-h" aria-describedby="cr-lead">
        <div class="fact wide"><label for="cr-id">City record</label><select id="cr-id" class="in" aria-describedby="cr-id-hint cr-broken cr-lost">${option('', 'Not chosen')}${gone}${records}</select><small id="cr-id-hint"></small><small class="bad" id="cr-broken"></small><p class="hint warn" id="cr-lost" hidden></p></div>
        <div class="fact"><span class="flabel">Translate the films</span><div class="ch"><label><input type="checkbox" id="cr-translate" aria-describedby="cr-translate-hint"> Translate to English</label></div><small id="cr-translate-hint"></small></div>
        <div class="fact"><label for="cr-kind">Which showings</label><select id="cr-kind" class="in" aria-describedby="cr-kind-hint"></select><small id="cr-kind-hint"></small></div>
        <div class="fact wide" role="group" aria-labelledby="cr-time-h"><span class="flabel" id="cr-time-h">Only showings between</span>
          <div class="row2">${time('cr-from', 'Start time')}${time('cr-to', 'End time')}</div><small id="cr-time-hint"></small><p class="err" id="cr-time-err" role="alert"></p></div>
      </div>`;
  }
  function crUpdate() {
    const { info, now } = S.cr, use = crUse();
    crRecord(info, now, use);
    crTranslate(info, now, use, crOwn(use));
    crKinds(info, now, use);
    ['from', 'to'].forEach(k => { const box = $('#cr-' + k), held = str(now[k]); if (box.value !== held) box.value = held; box.disabled = !use.record; });
    $('#cr-time-hint').textContent = !use.record ? (now.from || now.to ? 'These times are not used without a city record.'
        : info.saved.from_bad || info.saved.to_bad ? 'The times saved earlier are not used without a city record.' : crNoRecord(info))
      : [CR.savedTimes(info.saved), "By the cinema's own clock, for In Theaters only, such as 1830 to 2100. Leave a box empty for no limit."].filter(Boolean).join(' ');
    if (!CR.problem(now, crOut()).words) crTimeWords({ words: '', box: '' });
  }
  function crRecord(info, now, use) {
    const box = $('#cr-id'), free = CR.inUse(info, { id: '' }, crAddress()).record, words = [], note = $('#cr-note');
    box.querySelector('option').textContent = 'Not chosen' + (free ? ' (in use now: ' + CR.title(info, free) + ')' : '');
    box.value = now.id;
    // the server's note is about the saved record; another one picked answers it
    note.textContent = str(info.note); note.hidden = !info.note || (CR.moved(info, now) && !!use.record);
    $('#cr-broken').textContent = list(info.records).filter(r => r.problem && !str(info.note).includes(r.problem)).map(r => 'Cannot be used: ' + r.problem + '.').join(' ');
    const r = use.record, site = crAddress() ? CR.host(crAddress()) : str(info.cinema_host);
    const soon = str(info.coming_soon_host), typed = crSoon();
    const atOnce = r && (!soon || soon === r.host) && (!typed || (!!r.host && CR.host(typed) === r.host));
    if (r && !r.cinema_page && !site) words.push((atOnce ? 'Coming Soon works at once; ' : '') + "In Theaters needs your cinema's page.");
    if (r && use.byId) words.push(...crElsewhere(r.host, site, soon));
    $('#cr-id-hint').textContent = words.join(' ');
    const lost = $('#cr-lost'); lost.textContent = CR.dropped(info, now, use, crOut()); lost.hidden = !lost.textContent;
    crSuggest(info, use);
  }
  // a record picked by hand serves a cinema card only on its own site (reader_or_note in the app's services\cinema.py); each card goes
  // by its own address. own, site and soon: the sites of the record, the cinema's page and the saved Coming Soon address, '' for none
  function crElsewhere(own, site, soon) {
    const other = at => !!own && !!at && at !== own;
    if (!other(site) && !other(soon)) return [];
    return [`For films, this record is used only for its own site, ${own}. A cinema card whose address is on another site will show only a note.`,
      other(site) ? `Your cinema's page is on another site, ${site}.` : '',
      other(soon) ? `The Coming Soon address saved now is on another site, ${soon}.` : ''].filter(Boolean);
  }
  // only with no record in use: the one it would name is the one in use then
  function crSuggest(info, use) {
    const r = use.record ? null : CR.suggest(info, crAddress(), S.place ? S.place.name : info.city), box = $('#cr-suggest');
    box.hidden = !r; if (!r) return;
    box.querySelector('span').textContent = CR.title(info, r) + ' looks like the right record for you.';
    $('#cr-take').dataset.id = r.id;
    $('#cr-take').setAttribute('aria-label', 'Choose it: ' + CR.title(info, r));
  }
  function crTranslate(info, now, use, own) {
    const tick = $('#cr-translate'), off = !use.record || own;
    tick.checked = CR.ticked(info, now, use, own); tick.disabled = off;
    tick.closest('label').classList.toggle('off', off);
    $('#cr-translate-hint').textContent = !use.record ? (tick.checked ? crNoRecord(info) : crSavedOff(info)) : own ? crOwnWords : 'Film titles and stories. Local news stays as it is.';
  }
  function crKinds(info, now, use) {
    const box = $('#cr-kind'), s = CR.showings(info, now, use), drawn = JSON.stringify(s.list);
    if (S.cr.drawn !== drawn) {
      S.cr.drawn = drawn;
      box.innerHTML = s.list.map(([word, label]) => `<option value="${esc(word)}">${esc(label)}</option>`).join('');
    }
    box.value = s.held; box.disabled = !use.record;
    $('#cr-kind-hint').textContent = !use.record ? (info.saved.filter || info.saved.filter_odd ? 'The showings saved earlier are not used without a city record.' : crNoRecord(info))
      : (CR.misfit(info, now, s) ? 'The showings saved earlier cannot be used here, so the usual ones count. ' : '') + 'The one shown is the one that counts after you save.';
  }

  // the block's own catch: after a fault in it one plain line stands in its place, and the rest of the page goes on
  function crFault() {
    S.cr = null; $('#cr').hidden = false;
    $('#cr').innerHTML = '<p class="hint warn" role="status">The choices for films and local news cannot be shown just now, so they stay as they are saved.</p>';
  }
  function crShow() {
    if (!S.cr) return;
    try { crUpdate(); } catch (_) { crFault(); }
  }
  function crDraw(info, now) {
    S.cr = { info, now, drawn: '', done: [] };
    $('#cr').innerHTML = crHtml(info);
    crUpdate(); $('#cr').hidden = false;
  }
  // drawn once the page holds its answers; progress: the public page's unfinished choices
  function crStart(progress) {
    try {
      const info = S.cat.cityRecord; if (!info) return;
      if (info.fault) { crFault(); return; } // there is something to choose, and the server could not read it
      crDraw(info, CR.restored(info, L.restorePlan(progress, S.cat).city));
    } catch (_) { crFault(); }
  }
  // a Save that failed may still have kept some of it: what is saved is read again, and the page compares with that from then on.
  // What this Save did save is named in the summary until something here is changed; a Save after it that saves nothing more keeps
  // the lines. When it cannot be read, or the server has a fault, the block stays as it was; but once the settings are saved (saved),
  // what it says a Save would do is no longer true, so the plain line takes its place
  async function crReread(saved) {
    if (!S.cr || S.gone) return;
    let fresh = null;
    try { const r = await api('/api/catalog'); fresh = r.status === 200 ? readCatalog(r.data).cityRecord : null; } catch (_) { fresh = null; }
    if (!fresh || fresh.fault) { if (saved) { crFault(); renderSum(); } return; }
    try {
      const { info, now, done } = S.cr, sent = crOut(), part = CR.nowSaved(info, fresh, sent);
      CR.reread(info, now, fresh); crDraw(fresh, now);
      const lines = CR.lines(fresh, now, crUse(), part, sent);
      S.cr.done = lines.length ? lines : done;
    } catch (_) { crFault(); }
    renderSum();
  }
  // R-INS-59: "Saved" on each control that holds what is saved
  function crMarks() {
    if (!S.cr) return;
    const { info, now } = S.cr, sv = info.saved, use = crUse();
    boxMark($('#cr-id'), L.svText(now.id, sv.id));
    const mark = (id, state) => boxMark($(id), state === 'saved' && !use.record ? 'idle' : state); // greyed: saved, and not used
    mark('#cr-kind', L.svText($('#cr-kind').value, use.record ? CR.showings(info, now, use).saved : sv.filter || (sv.filter_odd ? 'odd' : ''), !use.record)); // its list is empty with no record
    ['from', 'to'].forEach(k => mark('#cr-' + k, crBadTimeStays(k) ? 'saved' : L.svText(CR.clock(now[k]), sv[k])));
    optMark($('#cr-translate'), typeof sv.translate === 'boolean' && sv.translate === $('#cr-translate').checked);
  }

  // ---- the times: a bad one stops Next on this step, and Save wherever it is pressed
  function crTimeWords(p) {
    $('#cr-time-err').textContent = p.words;
    ['from', 'to'].forEach(k => { if (p.box === k) $('#cr-' + k).setAttribute('aria-invalid', 'true'); else $('#cr-' + k).removeAttribute('aria-invalid'); });
  }
  function crOk() {
    const p = S.cr ? CR.problem(S.cr.now, crOut()) : { words: '' }; if (!p.words) return true;
    if (S.step !== STEP.CITY) go(STEP.CITY);
    crTimeWords(p); $('#cr-' + p.box).focus(); say(p.words);
    return false;
  }

  // ---- the person's hands
  function crUsed(e) {
    if (!S.cr) return;
    S.cr.done = [];
    const { info, now } = S.cr, t = e.target;
    if (t.id === 'cr-id') CR.pick(info, now, t.value, crAddress());
    else if (t.id === 'cr-kind') CR.pickKind(info, now, crUse(), t.value);
    else if (t.id === 'cr-translate') now.translate = t.checked;
    else if (t.id === 'cr-from' || t.id === 'cr-to') now[t.id.slice(3)] = t.value;
    crShow();
    if (S.cr && e.type === 'change') crTimeWords(CR.problem(now, crOut())); // a time still being typed is not called wrong
    saveSoon();
  }
  $('#cr').addEventListener('input', crUsed);
  $('#cr').addEventListener('change', crUsed);
  $('#cr').addEventListener('click', e => {
    if (!S.cr || !e.target.closest('#cr-take')) return;
    S.cr.done = []; CR.pick(S.cr.info, S.cr.now, $('#cr-take').dataset.id, crAddress()); crShow(); markSoon(); saveSoon();
    $('#cr-id').focus(); say('The city record is chosen.'); // its button is gone, so the keyboard goes to the list
  });
  $('#f-lang').addEventListener('input', crShow);
