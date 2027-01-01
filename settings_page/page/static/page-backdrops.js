'use strict';
// Backdrops: the pictures and videos, the small words, the menu lines and the assistant's photo.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- step 7, Backdrops (R-INS-55): a backdrop behind Home, each ticked section, and Calendar, Tasks and WhatsApp when ticked
  // the ticked ready sections; a section of one's own has a passing id there (own1) and is added by its name instead, or it has two rows (R-STP-47)
  const readySecs = () => used().filter(x => !x.own).map(x => ({ id: x.def.id, name: secName(x.def) }));
  const bdPlaces = () => L.backdropPlaces(readySecs(),
    S.own.filter(o => o.on && o.own.length).map(o => o.name), S.tools);
  const BD_ACCEPT = L.PICTURE_ENDS.concat(L.VIDEO_ENDS).join(',');
  function renderBackdrops(focus) {
    if (S.k2) { k2RenderBackdrops(); return; } // the owner's page: a day and a night pick for every place
    // a name box being typed in keeps the cursor when the step is drawn again (audit 1.0.6, other 9)
    const was = document.activeElement, typing = !focus && was && was.dataset && was.dataset.bdtitle && was.id
      ? { id: was.id, key: was.dataset.bdtitle, a: was.selectionStart, b: was.selectionEnd } : null;
    $('#bd-ai').textContent = L.nameNote(namer());
    $('#bd').innerHTML = bdPlaces().map((p, i) => {
      const pick = S.bd[p.key] || 'keep', up = S.bdUp[p.key], now = L.backdropNow(S.cat.bdNow[p.key]);
      const shown = L.nameShownLine(p.key, S.cat.bdNow[p.key], S.cat.ownNames[p.key]);
      const opt = (val, txt) => `<label><input type="radio" name="bd-${i}" data-bd="${esc(p.key)}" value="${val}"${pick === val ? ' checked' : ''}> ${txt}</label>`;
      const status = S.bdSending[p.key] ? 'Sending it to Setup. A large video can take a few minutes; keep this tab open.'
        : S.bdErr[p.key] ? S.bdErr[p.key] : up ? 'Ready: ' + up.name + '. It is made into a loop after this page.' : 'No file picked yet: until you pick one, it stays as it is.';
      return `<fieldset class="bdrow"><legend>${esc(p.name)} <small class="hint">Now: ${esc(now)}</small></legend>
        <div class="ch">${opt('keep', 'Leave it as it is')}${opt('plain', 'Plain')}${opt('new', 'A photo or video')}</div>
        ${pick === 'new' ? `<div class="mt10"><label class="f" for="bdf-${i}">The photo or video for ${esc(p.name)}</label>
        <input class="in w520" id="bdf-${i}" type="file" data-bdfile="${esc(p.key)}" accept="${BD_ACCEPT}" aria-describedby="bds-${i}"${S.bdSending[p.key] ? ' disabled' : ''}>
        <p class="hint${S.bdErr[p.key] ? ' warn' : ''}" id="bds-${i}" aria-live="polite">${esc(status)}</p></div>` : ''}
        ${titleShown(p.key) ? `<div class="mt10"><label class="f" for="bdt-${i}">Name shown over ${esc(p.name)} (optional)</label>
        <input class="in w520" id="bdt-${i}" data-bdtitle="${esc(p.key)}" maxlength="60" autocomplete="off" value="${esc(titleBox(p.key))}"
          placeholder="${S.bdNaming[p.key] ? 'Asking for a name…' : 'For example the place it shows'}">${shown ? `
        <p class="hint">${esc(shown)}</p>` : ''}</div>` : ''}</fieldset>`;
    }).join('');
    renderPhoto();
    renderWords();
    renderMenuWords();
    markAll();
    if (focus) { const e = document.querySelector(focus); if (e) e.focus(); }
    else if (typing) {
      const e = document.getElementById(typing.id);
      if (e && e.dataset.bdtitle === typing.key) { e.focus(); try { e.setSelectionRange(typing.a, typing.b); } catch (_) { /* not a text box */ } }
    }
  }
  // R-INS-90 (1.2.0): one optional box for the small word under each ticked node; it starts with the saved word.
  // Drawn again only when the ticked nodes change, so a box being typed in keeps its cursor.
  function renderWords() {
    const nodes = [];
    used().forEach(x => sectionNodes(x.def).forEach(n => { if (x.st.nodes.has(n.id) && !nodes.some(m => m.id === n.id)) nodes.push(n); }));
    const sig = nodes.map(n => n.id).join(',');
    if (sig === S.nwSig) return;
    S.nwSig = sig;
    const saved = S.cat.nodeWords || {};
    $('#nw').innerHTML = nodes.map(n => {
      const v = typeof S.nw[n.id] === 'string' ? S.nw[n.id] : str(saved[n.id]);
      return `<div class="mt10"><label class="f" for="nw-${esc(n.id)}">${esc(fill(n.name))}</label>
        <input class="in w460" id="nw-${esc(n.id)}" data-nword="${esc(n.id)}" maxlength="30" autocomplete="off" value="${esc(v)}"
          placeholder="Leave it empty to show the word it came with"></div>`;
    }).join('');
    $('#nw-q').hidden = !nodes.length;
  }
  $('#nw').addEventListener('input', e => {
    const t = e.target;
    if (t.dataset && t.dataset.nword !== undefined) { S.nw[t.dataset.nword] = t.value; saveSoon(); }
  });
  // step 19 (notes item 7): one optional box for the small line under each menu entry (the ticked sections, and Calendar,
  // Tasks and WhatsApp when ticked); it starts with the saved line. Drawn again only when the entries change.
  const mwPlaces = () => L.menuPlaces(readySecs(), [], S.tools);
  function renderMenuWords() {
    const places = mwPlaces(), sig = places.map(p => p.key + ':' + p.name).join(',');
    if (sig === S.mwSig) return;
    S.mwSig = sig;
    const saved = S.cat.menuPlaces || {};
    $('#mw').innerHTML = places.map(p => {
      const v = typeof S.mw[p.key] === 'string' ? S.mw[p.key] : str(saved[p.key]);
      return `<div class="mt10"><label class="f" for="mw-${esc(p.key)}">${esc(p.name)}</label>
        <input class="in w460" id="mw-${esc(p.key)}" data-mword="${esc(p.key)}" maxlength="30" autocomplete="off" value="${esc(v)}"
          placeholder="Leave it empty to show the line it came with"></div>`;
    }).join('');
    $('#mw-q').hidden = !places.length;
  }
  $('#mw').addEventListener('input', e => {
    const t = e.target;
    if (t.dataset && t.dataset.mword !== undefined) { S.mw[t.dataset.mword] = t.value; saveSoon(); }
  });
  // R-INS-68: the assistant's photo, kept, none, or a new one; it never goes to an AI
  function renderPhoto() {
    const now = S.cat.photoNow ? 'a photo' + (S.cat.photoNow.name ? ' (' + S.cat.photoNow.name + ')' : '') : 'the turning globe';
    const opt = (val, txt) => `<label><input type="radio" name="ph-pick" data-ph value="${val}"${S.ph === val ? ' checked' : ''}> ${txt}</label>`;
    const status = S.phSending ? 'Sending it to Setup.' : S.phErr ? S.phErr : S.phUp ? 'Ready: ' + S.phUp + '. It is kept when you press ' + L.nextLabel(STEP.FINISH, S) + '.' : 'No photo picked yet.';
    $('#ph-row').innerHTML = `<p class="hint">Now: ${esc(now)}</p>
      <div class="ch">${opt('keep', 'Leave it as it is')}${opt('none', 'No photo (the globe)')}${opt('new', 'A photo')}</div>
      ${S.ph === 'new' ? `<div class="mt10"><label class="f" for="ph-file">The photo for your assistant</label>
      <input class="in w520" id="ph-file" type="file" data-phfile accept="${L.PHOTO_ENDS.join(',')}" aria-describedby="ph-status"${S.phSending ? ' disabled' : ''}>
      <p class="hint${S.phErr ? ' warn' : ''}" id="ph-status" aria-live="polite">${esc(status)}</p></div>` : ''}`;
  }
  async function sendPhoto(f) {
    S.phErr = ''; // a photo sent before stays the one Finish sends until the new one has arrived (R-STP-56)
    const end = (f.name.match(/\.[a-z0-9]+$/i) || [''])[0].toLowerCase();
    if (!L.PHOTO_ENDS.includes(end)) S.phErr = 'Pick a photo: .jpg, .jpeg, .png or .webp.';
    else if (f.size > L.PHOTO_MAX) S.phErr = 'That photo is too large (15 MB at most).';
    else if (!f.size) S.phErr = 'That file is empty.';
    if (S.phErr) { renderPhoto(); return; }
    S.phSending = true; renderPhoto();
    let words = '';
    try {
      const res = await fetch('/api/assistant-photo?name=' + encodeURIComponent(f.name),
        { method: 'POST', body: f, headers: { 'Content-Type': 'application/octet-stream' }, credentials: 'same-origin', cache: 'no-store', redirect: 'error' });
      if (res.status === 403) { stopped(); return; }
      let d = {}; try { d = await res.json(); } catch (_) { d = {}; }
      if (res.status === 200 && d.ok) S.phUp = str(d.name);
      else words = str(d.problem) || 'Setup could not take that photo. Try again, or pick another.';
    } catch (_) { words = 'The photo did not reach Setup. Try again.'; }
    S.phSending = false; S.phErr = words;
    if (S.step === STEP.BACKDROPS) renderPhoto();
    say(words || 'The photo has been sent.');
    if (S.phUp) saveSoon(); // the photo that arrived is kept with the progress, so a page closed twice keeps it (R-INS-57)
  }
  $('#ph-row').addEventListener('change', e => {
    const t = e.target;
    if (t.dataset.ph !== undefined && t.name === 'ph-pick') { S.ph = t.value; renderPhoto(); markAll(); saveSoon(); return; }
    if (t.dataset.phfile !== undefined) { const f = t.files && t.files[0]; if (f) sendPhoto(f); }
  });
  // R-INS-67: the name box shows for a photo or video that arrived, or one kept as it is
  const titleShown = key => Object.keys(L.titlesOut([{ key }], S.bd, S.bdUp, S.cat.bdNow, {})).length > 0;
  // the box holds the new file's name while a new file is picked, else the kept backdrop's name (audit 1.0.6, D-1)
  const titleBox = key => (S.bd[key] === 'new' ? S.bdNewTitle : S.bdTitle)[key] || '';
  const namer = () => L.namerFor(aiPicked(), aiTicked(), Object.fromEntries(aiTicked().map(id => [id, !!aiKey(id)])), Object.keys(S.saved).filter(isSaved));
  // one small still of the picked file, made in this browser (a JPEG, 384 pixels at most); '' when it cannot be made
  function makeStill(f) {
    return new Promise(done => {
      const url = URL.createObjectURL(f), video = L.backdropKind(f.name) === 'video';
      const el = document.createElement(video ? 'video' : 'img');
      let over = false;
      const end = data => { if (over) return; over = true; clearTimeout(timer); URL.revokeObjectURL(url); done(data); };
      const timer = setTimeout(() => end(''), 8000);
      const draw = () => {
        try {
          const w = video ? el.videoWidth : el.naturalWidth, h = video ? el.videoHeight : el.naturalHeight;
          if (!w || !h) return end('');
          const k = Math.min(1, 384 / Math.max(w, h)), c = document.createElement('canvas');
          c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
          c.getContext('2d').drawImage(el, 0, 0, c.width, c.height);
          end(c.toDataURL('image/jpeg', 0.7).split(',')[1] || '');
        } catch (_) { end(''); }
      };
      el.onerror = () => end('');
      if (video) {
        el.muted = true; el.preload = 'auto';
        el.onloadeddata = () => { el.currentTime = Math.min(1, (el.duration || 2) / 2); };
        el.onseeked = draw;
      } else el.onload = draw;
      el.src = url;
    });
  }
  // ask the person's own AI for a name; a typed name is never replaced, and any fault leaves the box as it is.
  // pick: this file's turn (S.bdPick); an answer for a file picked earlier is dropped (audit 1.0.6, other 1).
  // The name goes only to the new file's own box, never to the kept backdrop's (D-1).
  async function suggestName(key, f, pick) {
    const service = namer(), mine = () => S.bdPick[key] === pick;
    if (!mine()) return; // refused already
    if (!L.takesName(key) || !service || S.bdTyped[key]) { S.bdNaming[key] = false; return; }
    S.bdNaming[key] = true; if (S.step === STEP.BACKDROPS) renderBackdrops();
    let name = '';
    try {
      const image = await makeStill(f);
      if (image && !S.bdTyped[key] && mine()) {
        const r = await api('/api/picture-name', { service, key: aiKey(service), image });
        name = r.status === 200 ? str(r.data.name) : '';
      }
    } catch (_) { name = ''; }
    if (!mine()) return; // a later file's own question answers for it
    S.bdNaming[key] = false;
    S.bdNewTitle[key] = L.takeSuggestion(S.bdNewTitle[key], !!S.bdTyped[key], name);
    if (S.step === STEP.BACKDROPS) renderBackdrops();
  }
  // title: the name in the box before this file was picked. A refused file leaves the one sent before as it was, with
  // that name; the refused file's turn is over, so a name suggested for it goes nowhere (R-STP-56)
  async function sendBackdrop(key, f, title) {
    const before = S.bdUp[key];
    const keepBefore = () => { if (before) S.bdUp[key] = before; S.bdNewTitle[key] = title; S.bdPick[key]++; S.bdNaming[key] = false; };
    S.bdErr[key] = ''; delete S.bdUp[key];
    if (!L.backdropKind(f.name)) S.bdErr[key] = 'Pick a photo (.jpg, .png, .webp) or a video (.mp4, .mov, .mkv, .webm, .avi, .m4v).';
    else if (f.size > L.BACKDROP_MAX) S.bdErr[key] = 'That file is too large (4 GB at most). Pick a shorter video.';
    else if (!f.size) S.bdErr[key] = 'That file is empty.';
    if (S.bdErr[key]) { keepBefore(); renderBackdrops(); return; }
    S.bdSending[key] = true; renderBackdrops();
    let words = '';
    try {
      const res = await fetch('/api/backdrop?place=' + encodeURIComponent(key) + '&name=' + encodeURIComponent(f.name),
        { method: 'POST', body: f, headers: { 'Content-Type': 'application/octet-stream' }, credentials: 'same-origin', cache: 'no-store', redirect: 'error' });
      if (res.status === 403) { stopped(); return; }
      let d = {}; try { d = await res.json(); } catch (_) { d = {}; }
      if (res.status === 200 && d.ok) S.bdUp[key] = { name: str(d.name), kind: str(d.kind) };
      else words = str(d.problem) || 'Setup could not take that file. Try again, or pick another.';
    } catch (_) { words = 'The file did not reach Setup. Try again.'; }
    S.bdSending[key] = false; S.bdErr[key] = words;
    if (words) keepBefore();
    if (S.step === STEP.BACKDROPS) renderBackdrops();
    say(words || 'The file has been sent.');
    if (S.bdUp[key]) saveSoon(); // the file that arrived is kept with the progress, so a page closed twice keeps it (R-INS-57)
  }
  $('#bd').addEventListener('change', e => {
    const t = e.target;
    if (t.dataset.bd) { S.bd[t.dataset.bd] = t.value; renderBackdrops(`input[name="${t.name}"][value="${t.value}"]`); saveSoon(); return; }
    if (t.dataset.bdfile) {
      const f = t.files && t.files[0]; if (!f) return;
      const k = t.dataset.bdfile, title = S.bdNewTitle[k], pick = S.bdPick[k] = (S.bdPick[k] || 0) + 1; // this file's turn
      S.bdNewTitle[k] = L.titleOnNewFile(S.bdNewTitle[k], !!S.bdTyped[k]);
      sendBackdrop(k, f, title); suggestName(k, f, pick);
    }
  });
  // a name typed for a new file, or for the backdrop kept as it is; kept with the progress, so a reload keeps it (audit 1.0.6, other 3)
  $('#bd').addEventListener('input', e => {
    const t = e.target, k = t.dataset.bdtitle; if (!k) return;
    if (S.bd[k] === 'new') { S.bdNewTitle[k] = t.value; S.bdTyped[k] = true; } else S.bdTitle[k] = t.value;
    saveSoon();
  });
  // R-INS-75: each new photo or video with the name it will show, then what happens to the assistant's photo
  function backdropWords() {
    const out = L.backdropsOut(S.bd, S.bdUp, bdPlaces()), places = bdPlaces();
    const named = key => str((S.bdNewTitle || {})[key]).replace(/\s+/g, ' ').trim();
    const rows = places.filter(p => out[p.key]).map(p => p.name + ': ' + (out[p.key] === 'plain' ? 'plain'
      : 'new ' + (S.bdUp[p.key].kind || 'file') + ' (' + S.bdUp[p.key].name + ')' + (!L.takesName(p.key) ? '' : named(p.key) ? ', named ' + named(p.key) : ', no name')));
    const photo = L.photoOut(S.ph, !!S.phUp);
    const ph = photo === 'new' ? 'a new photo (' + str(S.phUp) + ')' : photo === 'remove' ? 'removed, so the turning globe shows' : 'left as it is';
    return (rows.length ? rows.join('; ') + '. The rest stay as they are.' : 'All left as they are.') + " Your assistant's photo: " + ph + '.';
  }
