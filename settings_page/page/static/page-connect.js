'use strict';
// "Your AIs" and Connect: the AI ticks, the questions, the key boxes and the sports and cinema lists.
// Part of the setup page's scripts: index.html loads them in a fixed order and they share top-level names.
// The code keeps the 2-space indent it had inside the page's one wrapper, so each line reads as it always did.
  // ---- step 3, "Your AIs": the AI ticks and which one answers first; step 6, Connect: the ticked AIs' keys, then only
  // the questions the ticks need
  function renderAi() {
    if (S.k2) { k2RenderAi(); return; } // the owner's page: one key box for each key it reads, no AI ticks
    if (!S.cat || $('#ai-ch').childElementCount) return;
    const ready = S.cat.ai.filter(a => a.ready);  // 1.1.0: every AI listed answers; one not ready is left off
    $('#ai-ch').innerHTML = ready.map(a => `<label><input type="checkbox" name="ai" value="${esc(a.id)}"> ${esc(a.name)}</label>`).join('');
    $('#keys').innerHTML = ready.map(a => `<div class="kb" id="kb-${esc(a.id)}" hidden>
      <label class="f" for="aikey-${esc(a.id)}">Your ${esc(a.name)} key</label>
      <div class="keyrow"><input id="aikey-${esc(a.id)}" class="in w520" type="password" autocomplete="off" spellcheck="false" autocapitalize="off" data-lpignore="true" aria-describedby="aikey-hint">
      <button type="button" class="btn sm" data-showkey="aikey-${esc(a.id)}" aria-pressed="false" aria-controls="aikey-${esc(a.id)}" hidden>Show</button></div>
      <button type="button" class="link" data-how="${esc(a.id)}" aria-expanded="false" aria-controls="aihow-${esc(a.id)}">Where to get it</button>
      <div class="how" id="aihow-${esc(a.id)}" hidden>${esc(HOW[a.id] || '')}</div></div>`).join('');
    ready.forEach(a => savedBox('aikey-' + a.id, KEY_NAMES[a.id]));
    $('#first-ch').innerHTML = ready.map(a => `<label><input type="radio" name="aifirst" value="${esc(a.id)}"> ${esc(a.name)}</label>`).join('');
  }
  // only the ticked AIs show a key box; "Which one answers first?" only with two or more ticked
  function showAis() {
    if (S.k2) { markAll(); return; }
    const t = aiTicked(), f = aiPicked();
    $$('#keys .kb').forEach(b => { b.hidden = !t.includes(b.id.slice(3)); });
    $('#aikey-hint').hidden = !t.length;
    $('#first').hidden = t.length < 2;
    $$('input[name=aifirst]').forEach(r => { r.checked = r.value === f; r.closest('label').hidden = !t.includes(r.value); });
    if (t.length) $('#ai-err').textContent = '';
    geminiNote();
    markAll();
  }
  // any AI ticked without Claude: looking at the screen needs a Claude key, and so do the city news summaries and some cinema pages
  function geminiNote() {
    const n = $('#gemini-note'), t = aiTicked(), need = t.length > 0 && !t.includes('claude');
    n.hidden = !need;
    if (need) n.textContent = 'Without Claude, looking at your screen cannot work: only Claude reads pictures.' +
      (NEEDS_CLAUDE.some(has) ? ' The city news also shows its headlines without putting them into English or summing up the day, and a cinema page with no film list built in cannot be read.' : '') +
      ' Tick Claude too, with its key, if you want ' + (NEEDS_CLAUDE.some(has) ? 'those.' : 'that.');
  }
  // an AI ticked or unticked on "Your AIs": a usage card goes with its AI (R3, 1.1.2), and the list to have ready is
  // drawn again, which clears "I have read this list" when it changed
  function aisChanged() {
    const t = aiTicked();
    if (S.cat) S.cat.sections.forEach(s => {
      const st = S.sec[s.id]; if (!st) return;
      Array.from(st.nodes).forEach(n => { if (!L.usageOk(n, t)) st.nodes.delete(n); });
      if (!count(st) && !sectionNodes(s).length) st.on = false;
    });
    showAis(); renderPicker();
  }
  const QUESTIONS = [
    { id: 'voice', when: () => S.tools.voice, tone: 'tone-tool', title: 'Voice', why: 'You turned on Voice.' },
    { id: 'calendar', when: () => S.tools.calendar, tone: 'tone-tool', title: 'Calendar', why: 'You turned on Calendar.' },
    { id: 'whatsapp', when: () => S.tools.whatsapp, tone: 'tone-wa', title: 'WhatsApp', why: 'You turned on WhatsApp.' },
    { id: 'sports', when: () => has('sports-teams'), tone: 'tone-personal', title: 'Sports Teams', why: 'You ticked Sports Teams.' },
    { id: 'cinema', when: () => has('in-theaters') || has('coming-soon'), tone: 'tone-city', title: 'Your cinema', why: 'You ticked In Theaters or Coming Soon.' },
    { id: 'rate', when: () => has('local-news'), tone: 'tone-city', title: 'Exchange rate', why: 'You ticked {C} News.' },
    { id: 'github', when: hasGithub, tone: 'tone-system', title: 'GitHub', why: 'You ticked GitHub.' },
    { id: 'broker', when: () => L.ACCOUNTS.some(has), tone: 'tone-financial', title: 'Your broker', why: 'You ticked a money node.' }
  ];
  const v = k => S.ans[k] || '';
  const radios = (name, opts, label) => `<fieldset><legend>${label}</legend><div class="ch">${opts.map(([val, txt]) =>
    `<label><input type="radio" name="q-${name}" data-q="${name}" value="${esc(val)}"${v(name) === val ? ' checked' : ''}> ${esc(txt)}</label>`).join('')}</div></fieldset>`;
  const text = (name, label, ph, hint, type, size) => `<div class="mt10"><label class="f" for="q-${name}">${label}</label>
    <input class="in ${size || 'w520'}" id="q-${name}" data-q="${name}" type="${type || 'text'}" value="${esc(v(name))}" placeholder="${esc(ph || '')}" autocomplete="off" spellcheck="false"${hint ? ` aria-describedby="q-${name}-h"` : ''}>${hint ? `<p class="hint" id="q-${name}-h">${hint}</p>` : ''}</div>`;
  // the page's key boxes and the names the store keeps them under (a saved one is said, never shown)
  const SECRET_KEYS = { elevenlabs_key: 'elevenlabs_api_key', calurls: 'google_calendar_urls', webull_key: 'webull_app_key', webull_secret: 'webull_app_secret',
    sports_key: 'highlightly_api_key' };
  // R-INS-56: the calendar box's one title, for "read" and for "read and add events"
  const CAL_TITLE = 'Secret addresses of calendars to show (yours can go here too)';
  const secret = (name, label, hint, count) => `<div class="mt10"><label class="f" for="q-${name}">${label}</label>
    <div class="keyrow"><input class="in w520${isSaved(SECRET_KEYS[name]) ? ' saved' : ''}" id="q-${name}" data-q="${name}" type="password" value="${esc(v(name))}" autocomplete="off" spellcheck="false" autocapitalize="off" data-lpignore="true" aria-describedby="q-${name}-h"${isSaved(SECRET_KEYS[name]) ? ` placeholder="${SAVED_PH}"` : ''}>
    <button type="button" class="btn sm" data-show="q-${name}" aria-pressed="false" aria-controls="q-${name}"${v(name) ? '' : ' hidden'}>Show</button></div>
    <p class="hint" id="q-${name}-h">${count ? `<b class="count">${esc(count)}.</b> ` : ''}${isSaved(SECRET_KEYS[name]) ? SAVED_HINT + ' ' : ''}${hint} It is kept like a key, only in Windows' password safe.</p></div>`;

  // the recording and its words: held in S.voice (never S.ans), so a new look of the questions keeps them
  function voiceBody() {
    const vo = S.voice, sv = S.cat.voiceSaved, both = sv.recording && sv.words;
    // R2 (1.1.2): nothing is asked about the voice program; Settings never installs or changes it
    const program = S.settings ? 'Settings does not install or change the voice program (a large download; it is not a second voice). If it is not on this computer yet, run Setup again: it installs it by itself.'
      : 'Setup installs the voice program by itself after this page (a large download; it is not a second voice), unless it is there already; nothing is asked.';
    return `<p class="hint">What is needed: a recording of 10 to 30 seconds of someone speaking clearly in a quiet room, saved as a .wav file, and the exact words spoken in it. ${esc(A())} learns to sound like that voice. ${program} The first time it starts, the voice program also downloads its voice model from the internet (about 6 GB); until that is done, replies are silent, unless you add the backup below. You can also leave this and add it later in the assistant's Settings.</p>
      <p class="hint">The voice model is for non-commercial use only. Use your own voice, or a voice you have permission to copy.</p>
      <div class="mt10"><label class="f" for="q-voicewav">The recording (.wav file, 15 MB at most)</label>
      <input class="in w520${sv.recording ? ' saved' : ''}" id="q-voicewav" type="file" accept=".wav,audio/wav,audio/x-wav" aria-describedby="q-voicewav-h q-voicewav-err">
      <p class="hint${!vo.name && sv.recording !== sv.words ? ' warn' : ''}" id="q-voicewav-h">${esc(L.voiceHint(sv, vo))}</p>
      <p class="err" id="q-voicewav-err" role="alert">${esc(vo.fileErr || '')}</p></div>
      <div class="mt10"><label class="f" for="q-voicewords">The exact words spoken in the recording</label>
      <textarea class="in w520${sv.words ? ' saved' : ''}" id="q-voicewords" rows="3" maxlength="${L.WORDS_MAX}" spellcheck="true" aria-describedby="q-voicewords-h q-voicewords-err"${sv.words ? ` placeholder="${SAVED_PH}"` : ''}>${esc(vo.words || '')}</textarea>
      <p class="hint" id="q-voicewords-h">${both ? 'The saved words stay with the saved recording. Only with a new recording: type its words word for word, or pick the .txt file that has them.' : 'Type them word for word, or pick the .txt file that has them.'}</p>
      <label class="f mt8" for="q-voicetxt">Or pick the words' .txt file</label>
      <input class="in w520" id="q-voicetxt" type="file" accept=".txt,text/plain" aria-describedby="q-voicewords-err">
      <p class="err" id="q-voicewords-err" role="alert">${esc(vo.wordsErr || '')}</p></div>`;
  }
  // the optional ElevenLabs backup for the own voice (R-INS-39): with no key typed or saved, nothing is sent anywhere
  function backupBody() {
    const kept = isSaved('elevenlabs_api_key')
      ? ' An ElevenLabs key is saved from before: it stays and is used as the backup.'
      : ' With no key, nothing is sent and your own voice is the only one.';
    return `<div class="mt14"><h4 class="sub">A backup voice (you can leave this out)</h4>
      <p class="hint">If you add an ElevenLabs key, ${esc(A())} speaks with ElevenLabs only if your own voice can't (the voice program is not installed, or fails). While your own voice is still loading, ${esc(A())} waits for it. Those words are then sent to ElevenLabs, a paid online service. A key saved before stays and is used as the backup.${esc(kept)}</p></div>` +
      secret('elevenlabs_key', 'ElevenLabs key for the backup (optional)', 'Leave it empty to skip the backup. A key saved before stays and is used as the backup.') +
      text('elevenlabs_voice_id', 'ElevenLabs voice id for the backup (optional, not a key)', 'The id of the voice you chose', 'Leave it empty for a standard voice.', 'text', 'w360');
  }
  function readVoiceFile(f) {
    S.voice.fileErr = '';
    const done = () => { if (S.step === STEP.CONNECT) renderQs('#q-voicewav'); };
    const head = f.slice(0, 64 * 1024), rd = new FileReader();
    rd.onload = () => {
      const top = new Uint8Array(rd.result), problem = L.voiceFileProblem(f.name, f.size, top);
      if (problem) { Object.assign(S.voice, { name: '', sample_b64: '', seconds: null, fileErr: problem }); done(); return; }
      const all = new FileReader();
      all.onload = () => {
        const bytes = new Uint8Array(all.result);
        Object.assign(S.voice, { name: f.name, sample_b64: L.toBase64(bytes), seconds: L.wavSeconds(top, f.size), fileErr: '', wordsErr: '' });
        say('Recording chosen: ' + f.name + '. ' + L.lengthWords(S.voice.seconds)); done();
      };
      all.onerror = () => { S.voice.fileErr = 'That file could not be read. Try picking it again.'; done(); };
      all.readAsArrayBuffer(f);
    };
    rd.onerror = () => { S.voice.fileErr = 'That file could not be read. Try picking it again.'; done(); };
    rd.readAsArrayBuffer(head);
  }
  function readWordsFile(f) {
    const problem = L.wordsFileProblem(f.name, f.size);
    if (problem) { S.voice.wordsErr = problem; renderQs('#q-voicetxt'); return; }
    const rd = new FileReader();
    rd.onload = () => {
      S.voice.words = String(rd.result).replace(/^﻿/, '').trim().slice(0, L.WORDS_MAX); S.voice.wordsErr = '';
      say('The words are in the box. Check they match the recording.'); renderQs('#q-voicewords');
    };
    rd.onerror = () => { S.voice.wordsErr = 'That file could not be read. Type the words instead.'; renderQs('#q-voicetxt'); };
    rd.readAsText(f);
  }

  function qBody(id) {
    switch (id) {
      case 'voice': {
        let h = radios('voice', [['local', 'My own voice'], ['elevenlabs', 'An online voice']], 'How should ' + esc(A()) + ' sound?');
        if (v('voice') === 'local') h += voiceBody() + backupBody();
        if (v('voice') === 'elevenlabs') h += `<p class="hint">The online voice comes from ElevenLabs, a paid online service. Both come from your ElevenLabs account.</p>` +
          secret('elevenlabs_key', 'Your ElevenLabs key', 'Needed for the online voice.') +
          text('elevenlabs_voice_id', 'Your ElevenLabs voice id (not a key)', 'The id of the voice you chose', 'Which ElevenLabs voice to use.', 'text', 'w360');
        return h;
      }
      case 'calendar': {
        let h = `<fieldset><legend>What should it do with your calendar?</legend><div class="ch">${[['read', 'Read my calendar'], ['add', 'Read it and add events'], ['no', 'No calendar']].map(([val, txt]) =>
          `<label><input type="radio" name="q-cal" data-cal="1" value="${val}"${S.calendar === val ? ' checked' : ''}> ${txt}</label>`).join('')}</div></fieldset>`;
        const calSaved = L.calendarSavedLine(S.cat.calLinks, isSaved('google_service_account'), S.sv && S.sv.ans && S.sv.ans.calid);
        if (calSaved) h += `<p class="hint" id="cal-saved">${esc(calSaved)}</p>`; // step 19, notes item 1: what is saved, under the question
        // R-INS-56: "N addresses saved"; with the Saved line above, the count is said there only (audit: not three times)
        const calCount = calSaved ? '' : L.linksSaved(S.cat.calLinks);
        if (S.calendar === 'read') h += secret('calurls', CAL_TITLE, "Lets the assistant read your calendar. In Google Calendar: Settings, your calendar, Integrate calendar, copy 'Secret address in iCal format'. For more than one, put commas between.", calCount);
        if (S.calendar === 'add') {
          h += `<div class="mt10"><label class="f" for="q-keyfile">Google key file (a service account's .json file)</label>
            <input class="in w520${isSaved('google_service_account') ? ' saved' : ''}" id="q-keyfile" type="file" accept=".json,application/json" aria-describedby="q-keyfile-h">
            <p class="hint" id="q-keyfile-h">The .json key file of a Google service account, which lets the assistant add, change and delete events. If you already have a service account, download a .json key for it and choose that file here. If not, you make one once in Google Cloud; the install guide shows the steps. Setup then shows an email address: share your calendar with it and choose 'Make changes to events'. The file stays where it is; its text is kept only in Windows' password safe.${isSaved('google_service_account') ? ' A key file is saved: leave this empty to keep it.' : ''}${S.keyFileName ? ' Chosen: ' + esc(S.keyFileName) + '.' : ''}</p>
            <p class="err" id="q-keyfile-err" role="alert"></p></div>` +
            text('calid', "Your calendar's name, written like an email address", 'name@example.com', 'For your main calendar, type your Gmail address. For another calendar: in Google Calendar, Settings, click that calendar, Integrate calendar, Calendar ID. This one is needed to add events.') +
            secret('calurls', CAL_TITLE, 'Calendars the assistant shows but does not change; you can leave this out. Commas between.', calCount);
        }
        return h;
      }
      case 'whatsapp': {
        let h = `<p class="hint mt0 warn">Not ready on this page yet: your phone is linked when the assistant first starts. It shows a code then; on your phone open WhatsApp, Settings, Linked devices, Link a device, and point it at the code.</p><p class="hint">WhatsApp does not endorse the add-on used here and could limit your account for using it.</p>`;
        h += radios('wabrief', [['yes', 'Yes'], ['no', 'No']], 'Send the morning brief to your own WhatsApp number?');
        if (v('wabrief') === 'yes') h += text('wanumber', 'Your WhatsApp number', 'For example +1 555 123 4567', 'With your country code.', 'tel', 'w360');
        return h;
      }
      case 'sports': {
        const picked = (S.ans.leagues || []), full = picked.length >= L.LEAGUES_MAX;
        // R-VLC-13: the person's own free key, optional, asked before the team lists; never said to be checked at Finish
        let h = `<p class="hint mt0">The scores, games and tables come from Highlightly, a sports data service, with your own key.</p>` +
          secret('sports_key', 'Your sports key (Highlightly, optional)', 'Optional. Get it free at highlightly.net: sign up, then copy your API key and paste it here. ' +
            'The free plan allows 100 requests a day; the card counts them and stops before the limit. NFL, MLB, NBA and NHL teams are listed without it; ' +
            'the WNBA and soccer teams need it. Without it the card says the key is not added, and Settings adds it later. It goes only to Highlightly.');
        h += `<fieldset><legend>Which leagues do your teams play in? Up to ${L.LEAGUES_MAX}.</legend><div class="ch">${S.cat.leagues.map(l => {
          const on = picked.includes(l.key), off = !on && full;
          return `<label${off ? ' class="off"' : ''}><input type="checkbox" data-league="${esc(l.key)}"${on ? ' checked' : ''}${off ? ' disabled' : ''}> ${esc(l.name)}</label>`;
        }).join('')}</div></fieldset>`;
        const lgOver = L.leaguesProblem(picked);
        if (lgOver) h += `<p class="hint warn">${esc(lgOver)}</p>`;
        if (picked.length) {
          const chosen = S.ans.teams || [], sorted = L.sortTeams(chosen, S.teams, S.cat.leagues);
          h += `<p class="hint">Pick one team in each league. The card shows each team's last game, next game and standings, while a game is live or its next game is within 14 days.</p>`;
          const over = L.teamsProblem(chosen, S.cat.leagues); // the count over, and each league holding two (R-VLC-07)
          const odd = L.oldTeamWords(sorted, S.cat.leagues);
          if (odd.length) h += `<ul class="hint">${odd.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
          if (over || sorted.some(c => c && c.how === 'unlisted')) { // every saved team shown, each can be unticked here
            h += `<fieldset class="league"><legend>Your saved teams</legend><p class="hint mt0">${esc(over)}</p><div class="ch teams">${chosen.map((c, i) =>
              `<label><input type="checkbox" id="q-saved-team-${i}" data-saved="${esc(c.key)}" data-id="${esc(c.t.id)}" checked> ${esc(c.t.name)}</label>`).join('')}</div></fieldset>`;
          }
          h += `<p class="err" id="q-sports-err" role="alert"></p>`;
          for (const key of picked) {
            const lg = S.cat.leagues.find(l => l.key === key), got = S.teams[key];
            h += `<div class="league" role="group" aria-labelledby="lg-${esc(key)}"><h4 id="lg-${esc(key)}">${esc(lg ? lg.name : key)}</h4>`;
            if (!got || got.state === 'loading') h += `<p class="hint">Looking up the teams…</p>`;
            else if (got.state === 'error') h += `<p class="hint">${esc(got.problem || 'The teams could not be listed just now.')} <button type="button" class="link" data-reteams="${esc(key)}">Try again</button></p>`;
            else if (!got.list.length) h += `<p class="hint">No teams were found for this league. <button type="button" class="link" data-reteams="${esc(key)}">Try again</button></p>`;
            else {
              if (got.last) h += `<p class="hint">This season's table has no teams yet, so these are last season's teams.</p>`;
              h += `<div class="ch teams">${got.list.map(t => {
                const on = chosen.some(c => c.key === key && c.t.id === t.id);
                return `<label><input type="checkbox" data-team="${esc(key)}" data-id="${esc(t.id)}"${on ? ' checked' : ''}> ${esc(t.name)}</label>`;
              }).join('')}</div>`;
            }
            h += `</div>`;
          }
        }
        return h;
      }
      case 'cinema': {
        // an answer for another place, or for another text in the position box, is an old one: the new one is on its way
        const got = S.cinemas && S.cinemas.forPlace === placeKey() ? S.cinemas : null, cs = S.cat.cinemaSaved;
        let h = cs ? `<p class="hint mt0">Saved now: ${esc(cs.mode === 'city' ? 'every cinema listed' : cs.name)}. If nothing new is picked here, it is kept.</p>` : '';
        if (!got || got.state === 'loading') h += `<p class="hint mt0">Looking for cinemas near ${esc(C())}…</p>`;
        else if (got.state === 'error') h += `<p class="hint mt0">${esc(got.problem || 'Cinemas could not be looked up right now.')} You can type your own below. <button type="button" class="link" data-recinemas="1">Try again</button></p>`;
        const opts = (got && got.state === 'ok' ? got.list : []).map((c, i) => ['c' + i, c.name]);
        if (got && got.state === 'ok' && !opts.length) h += `<p class="hint mt0">No cinemas were found near ${esc(C())} in the free map data. You can type your own.</p>`;
        if (opts.length > 1 || v('cin') === 'all') opts.push(['all', 'Every cinema listed (up to ' + CINEMAS_MAX + ')']);
        opts.push(['own', 'Type my own']);
        h += radios('cin', opts, 'Which cinema? (found near ' + esc(C()) + ')');
        h += '<p class="hint">Cinema search by <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap contributors</a>.</p>';
        const one = cinemaTicked();
        if (one && !one.url) h += text('cinurl', "Its showtimes web address (the map data has none)", 'example.com/showtimes', 'The In Theaters card reads the films from this page.');
        if (v('cin') === 'all') h += `<p class="hint">Only cinemas the map data gives a web address for are kept, up to ${CINEMAS_MAX}.</p>`;
        if (v('cin') === 'own') h += `<div class="row2"><div>${text('cinname', "The cinema's name", 'Its name')}</div><div>${text('cinurl', 'Its showtimes web address', 'example.com/showtimes')}</div></div>`;
        if (has('coming-soon') && v('cin')) h += text('soonurl', "Its Coming Soon page's web address (the Coming Soon card needs it)", 'example.com/coming-soon');
        h += '<p class="err" id="q-cinema-err" role="alert"></p>';
        return h;
      }
      case 'rate': {
        let h = radios('rate', [['yes', 'Yes'], ['no', 'No']], 'Show an exchange rate on the news card?');
        if (v('rate') === 'yes') h += `<div class="row2 w520"><div>${text('curfrom', 'From (3 letters)', 'USD', '', 'text', 'w120')}</div><div>${text('curto', 'To (3 letters)', 'EUR', '', 'text', 'w120')}</div></div>
          <p class="hint">Any two currency codes, for example USD and EUR. The card reads: 1 of the first = so much of the second.</p><p class="err" id="q-rate-err" role="alert"></p>`;
        return h;
      }
      case 'github': return text('gh', 'Your GitHub address', 'github.com/your-name', 'It opens your own GitHub page, for example github.com/your-name.') + `<p class="err" id="q-gh-err" role="alert"></p>`;
      case 'broker': {
        let h = `<p class="hint mt0">Every broker connection only reads your balances and positions. It never buys, sells or changes an order.</p>`;
        if (has('webull-main') || has('webull-crypto')) h += `<p class="hint">Your Webull keys, from your Webull account's API settings. Both are kept only in Windows' password safe.</p>` +
          secret('webull_key', 'Your Webull app key', 'For Webull Main and Webull Crypto.') +
          secret('webull_secret', 'Your Webull app secret', 'It goes with the app key.');
        return h;
      }
    }
    return '';
  }
  function renderQs(focus) {
    if (S.k2) { k2RenderQs(); return; } // the owner's page: only the questions whose answers it reads
    const qs = QUESTIONS.filter(q => q.when());
    if (qs.some(q => q.id === 'sports') && !S.skip.sports && S.step === STEP.CONNECT) {
      // R-VLC-19: a league's list is read when the person reaches the sports question, never when the page just opens;
      // an old team matched in a list it reached becomes a new team here, so the next Save keeps it as one
      (S.ans.leagues || []).forEach(k => { if (!S.teams[k]) loadTeams(k); });
      if ((S.ans.teams || []).length) S.ans.teams = L.sortTeams(S.ans.teams, S.teams, S.cat.leagues)
        .map(c => { if (!c || !c.how) return c; const o = Object.assign({}, c); delete o.how; return o; });
    }
    // asked for before the drawing: a cinema ticked in the list that goes is drawn as the person's own (keepCinema)
    if (qs.some(q => q.id === 'cinema' && !S.skip.cinema) && (!S.cinemas || S.cinemas.forPlace !== placeKey())) loadCinemas();
    let h = qs.length ? `<h2>Only what your choices need</h2>` : `<p class="hint">Nothing else to ask: you did not tick anything that needs more.</p>`;
    for (const q of qs) {
      const sk = S.skip[q.id];
      h += `<div class="q ${q.tone}" role="group" aria-labelledby="qh-${q.id}"><div class="qh"><h3 id="qh-${q.id}">${esc(fill(q.title))}</h3>
        <p>${esc(fill(q.why))} <button type="button" class="link" data-skip="${q.id}" aria-pressed="${sk ? 'true' : 'false'}">${sk ? 'Answer it now' : 'Skip this'}</button></p></div>
        ${sk ? `<p class="skipped">Skipped. You can answer it later in the assistant's Settings (Start menu, or its Settings button).</p>` : qBody(q.id)}</div>`;
    }
    $('#qs').innerHTML = h;
    geminiNote();
    markAll(); // before the focus: a box is wrapped for its mark only when drawn
    if (focus) { const e = document.getElementById(focus) || document.querySelector(focus); if (e) e.focus(); }
  }

  // R-VLC-14, R-VLC-17, R-VLC-18: NFL, MLB, NBA and NHL come from the built-in lists (GET, no key, nothing sent on);
  // any other league through POST /api/sports-teams, the typed key in its body only ('' uses the saved key).
  // The server lists from a saved table of the season whatever its age; only Try again (again) reads a new one.
  // Before the install the page sends nothing for those leagues.
  async function loadTeams(key, again) {
    const lg = S.cat.leagues.find(l => l.key === key); if (!lg) return;
    if (!lg.builtin && S.plan) {
      S.teams[key] = { state: 'error', list: [], problem: 'These teams are listed after the install, on the Connect step.' };
      if (S.step === STEP.CONNECT) renderQs();
      return;
    }
    S.teams[key] = { state: 'loading', list: [] };
    try {
      const keyBox = Object.keys(SECRET_KEYS).find(k => SECRET_KEYS[k] === 'highlightly_api_key');
      const r = lg.builtin ? await api('/api/teams?league=' + encodeURIComponent(key))
        : await api('/api/sports-teams', { league: key, key: str(v(keyBox)).trim(), again: !!again });
      const d = readTeams(r.data);
      S.teams[key] = r.status === 200 && d.ok && (d.teams.length || !d.problem) ? { state: 'ok', list: d.teams, last: d.last }
        : { state: 'error', list: [], problem: d.problem, why: d.why };
    } catch (_) { S.teams[key] = { state: 'error', list: [], problem: '' }; }
    if (S.step === STEP.CONNECT) renderQs();
  }
  // no position to send, and a text in its box that is none: the menu goes round the check of the box
  const posUnread = p => !!p && p.latitude == null && readPosition() === false;
  const POS_UNREAD = 'The box "Position (for the weather)" on the step Your city holds something that is not a position, so the cinemas ' +
    'near your city cannot be listed. To list them, write two numbers there with decimal points and a comma between them, for example 51.5, -0.12.';
  // the place as it is sent (placeOut), so a position typed or emptied by hand asks for the cinemas again
  const placeKey = () => { const p = placeOut(); return p ? [p.name, p.region, p.country, p.latitude, p.longitude, posUnread(p)].join('|') : ''; };
  async function loadCinemas() {
    const forPlace = placeKey(), unread = posUnread(placeOut()), mine = { state: 'loading', list: [], forPlace };
    keepCinema(); S.cinemas = mine;
    let got;
    try {
      await saveProgress(); // the server looks near the saved place
      const r = await api('/api/cinemas');
      const d = readCinemas(r.data);
      got = r.status === 200 && (d.cinemas.length || !d.problem) ? { state: 'ok', list: d.cinemas, forPlace } : { state: 'error', list: [], problem: unread ? POS_UNREAD : d.problem, forPlace };
    } catch (_) { got = { state: 'error', list: [], problem: '', forPlace }; }
    if (S.cinemas !== mine) return; // a newer question took its place: this answer is dropped whole
    S.cinemas = forPlace === placeKey() ? got : null; // the place changed since: dropped too, and Connect asks again
    // the cinema named under "Type my own" is ticked in the list when it is there by the same name and address
    const at = v('cin') === 'own' ? cinemaList().findIndex(c => c.url && c.url === webAddress(v('cinurl')) && c.name === v('cinname').trim()) : -1;
    if (at >= 0) S.ans.cin = 'c' + at;
    if (S.step === STEP.CONNECT) renderQs();
    else if (S.step === STEP.FINISH && !S.busy && v('cin') === 'all') { // only now is it known what "every cinema listed" saves
      const was = $$('#sum [data-go]').indexOf(document.activeElement); renderSum();
      if (was >= 0) $$('#sum [data-go]')[was].focus();
    }
  }
  // a showtimes address typed for one cinema never goes to the next one ticked; ticked again, the first has it back
  const cinemaUrls = new Map();
  function tickCinema(value) {
    const named = () => (cinemaTicked() || { name: v('cin') === 'own' ? v('cinname').trim() : '' }).name;
    cinemaUrls.set(named(), v('cinurl')); S.ans.cin = value; S.ans.cinurl = cinemaUrls.get(named()) || '';
  }

  $('#qs').addEventListener('change', e => {
    const t = e.target;
    if (t.dataset.league) {
      const set = new Set(S.ans.leagues || []), key = t.dataset.league;
      if (t.checked && set.size >= L.LEAGUES_MAX) { t.checked = false; say('Up to ' + L.LEAGUES_MAX + ' leagues. Untick one to pick another.'); return; }
      if (t.checked) { set.add(key); if (!S.teams[key] || S.teams[key].state === 'error') loadTeams(key); }
      else {
        set.delete(key);
        S.ans.teams = (S.ans.teams || []).filter(c => c.key !== key);
      }
      S.ans.leagues = S.cat.leagues.map(l => l.key).filter(k => set.has(k));
      renderQs(`[data-league="${key}"]`); return;
    }
    if (t.dataset.saved && !t.checked) { // unticked from "Your saved teams" (more saved than the card follows)
      S.ans.teams = (S.ans.teams || []).filter(c => !(c.key === t.dataset.saved && c.t.id === t.dataset.id));
      say(L.teamsProblem(S.ans.teams, S.cat.leagues) || 'Now ' + S.ans.teams.length + ' of ' + TEAMS_MAX + ' teams.'); renderQs('#q-saved-team-0'); return;
    }
    if (t.dataset.team) {
      const lg = S.cat.leagues.find(l => l.key === t.dataset.team), got = S.teams[t.dataset.team];
      const team = got && got.list.find(x => x.id === t.dataset.id); if (!lg || !team) return;
      // one team a league (R-VLC-07): a new pick takes the place of the league's other team, an old one to pick again included.
      // Each team as first_run.py keeps it (contract section 6): the league list's sport and league words, the service's id,
      // and the mark of a new team (R-VLC-19), which every way of saving keeps.
      const chosen = (S.ans.teams || []).filter(c => c.key !== lg.key || (!t.checked && c.t.id !== team.id));
      if (t.checked) chosen.push({ key: lg.key, t: L.newTeam(lg, team) });
      S.ans.teams = chosen; renderQs(`[data-team="${t.dataset.team}"][data-id="${t.dataset.id}"]`); return;
    }
    if (t.dataset.cal) { S.calendar = t.value; renderQs(`input[name="q-cal"][value="${t.value}"]`); return; }
    if (t.id === 'q-keyfile') {
      const f = t.files && t.files[0]; S.keyFile = ''; S.keyFileName = '';
      if (!f) return;
      if (f.size > 100000) { $('#q-keyfile-err').textContent = 'That file is too big to be a Google key file.'; return; }
      const rd = new FileReader();
      rd.onload = () => {
        let ok = false; try { const j = JSON.parse(rd.result); ok = !!(j && j.type === 'service_account' && j.private_key && j.client_email); } catch (_) { ok = false; }
        if (!ok) { $('#q-keyfile-err').textContent = 'That is not a Google key file. It should be the .json file Google Cloud gave you.'; t.value = ''; return; }
        S.keyFile = String(rd.result); S.keyFileName = f.name; $('#q-keyfile-err').textContent = '';
        $('#q-keyfile-h').textContent = $('#q-keyfile-h').textContent.replace(/ Chosen: .*$/, '') + ' Chosen: ' + f.name + '.';
      };
      rd.readAsText(f); return;
    }
    if (t.id === 'q-voicewav') { const f = t.files && t.files[0]; if (f) readVoiceFile(f); return; }
    if (t.id === 'q-voicetxt') { const f = t.files && t.files[0]; if (f) readWordsFile(f); return; }
    if (t.dataset.q) {
      if (t.dataset.q === 'cin') tickCinema(t.value); else S.ans[t.dataset.q] = t.value;
      if (t.type === 'radio') renderQs(`input[name="${t.name}"][value="${t.value}"]`);
      // a sports key typed: the lists that could not be read without one are asked once more (the server's saved table first)
      if (SECRET_KEYS[t.dataset.q] === 'highlightly_api_key' && t.value.trim()) (S.ans.leagues || []).forEach(k => {
        const lg = S.cat.leagues.find(l => l.key === k), got = S.teams[k];
        if (lg && !lg.builtin && got && got.state === 'error' && ['no-key', 'refused'].includes(got.why)) loadTeams(k);
      });
    }
  });
  $('#qs').addEventListener('input', e => {
    const t = e.target;
    if (t.id === 'q-voicewords') { S.voice.words = t.value; if (S.voice.wordsErr) { S.voice.wordsErr = ''; $('#q-voicewords-err').textContent = ''; } return; }
    if (t.dataset.q && t.type !== 'radio') S.ans[t.dataset.q] = t.value;
  });
  $('#qs').addEventListener('click', e => {
    const t = e.target.closest('button'); if (!t) return;
    if (t.dataset.skip) { S.skip[t.dataset.skip] = !S.skip[t.dataset.skip]; renderQs(`[data-skip="${t.dataset.skip}"]`); say(S.skip[t.dataset.skip] ? 'Skipped.' : 'Shown again.'); }
    else if (t.dataset.show) toggleShow(document.getElementById(t.dataset.show), t);
    else if (t.dataset.reteams) { loadTeams(t.dataset.reteams, true); renderQs(); } // Try again: a new table is read (R-VLC-15)
    else if (t.dataset.recinemas) { S.cinemas = null; renderQs(); }
  });

  function toggleShow(inp, btn) {
    const show = inp.type === 'password'; inp.type = show ? 'text' : 'password';
    btn.textContent = show ? 'Hide' : 'Show'; btn.setAttribute('aria-pressed', String(show));
  }
  $('#ai-ch').addEventListener('change', aisChanged);
  $('#first-ch').addEventListener('change', showAis);
  $('#aihow-tavily').textContent = HOW.tavily;
  // Show and "Where to get it" for the AI keys and the web search key
  const keyClick = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.showkey) toggleShow(document.getElementById(b.dataset.showkey), b);
    else if (b.dataset.how) {
      const open = b.getAttribute('aria-expanded') !== 'true'; b.setAttribute('aria-expanded', String(open));
      document.getElementById('aihow-' + b.dataset.how).hidden = !open;
    }
  };
  $('#keys').addEventListener('click', keyClick);
  $('#keys').addEventListener('input', () => { $('#key-err').textContent = ''; }); // a key typed: the refusal is gone until Next asks again
  $('#search-q').addEventListener('click', keyClick);
  const aiKey = id => { const i = document.getElementById('aikey-' + id); return i ? i.value.trim() : ''; };
