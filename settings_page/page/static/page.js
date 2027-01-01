'use strict';
// The setup page (docs/project/setup-page-build.md). Every call goes to /api/ on the setup server that served this page;
// nothing here reaches the internet. Sections, nodes, tools, AI services and limits come from GET /api/catalog.
// Keys are sent only once, to POST /api/finish, and wiped from the page after it. The one exception is the sports key
// (Highlightly), which the server needs to list the WNBA and soccer teams: it goes only in the body of POST /api/sports-teams.
// The plain helpers come first and touch no page: Node loads this file for the checks in
// tests/test_installer_page_screens.py and gets only the helpers.
// The setup page is several script files, loaded in this order by index.html (they share top-level names):
// page.js (these helpers), page-base.js, page-picker.js, page-connect.js, page-backdrops.js, page-steps.js,
// page-city.js, page-start.js, page-k2.js, page-saved.js, page-run.js (starts the page, so it is last).
  const L = (function () {
    const str = v => (v == null ? '' : String(v));
    const list = v => (Array.isArray(v) ? v : []);
    // the limits first_run.py checks every screen against (SCREEN_INCHES, SCREEN_PX, SCREEN_SCALE)
    const INCHES = [5, 120], PX = [320, 16000], SCALE = [0.5, 4];
    const VOICE_MAX = 15 * 1024 * 1024, WORDS_MAX = 2000, WORDS_FILE_MAX = 100000;
    const KEY_LOOKS = /^(?:(sk-ant-|sk-|sk_|AIza|tvly-|xai-)[A-Za-z0-9_-]{12,}|LLM_\d{6,}_\S{8,})/; // choices_text.py KEY_LOOKS
    // the accounts Stock Portfolio Status reads (choices.ACCOUNT_NODES); it needs both.
    // Interactive Brokers is a link to the person's own page and reads no account, so it never counts.
    const ACCOUNTS = ['webull-main', 'webull-crypto'];
    // the sports card's teams (first_run.TEAMS_MAX: six since 2026-11-26). A list saved under a higher limit is
    // kept whole: the page says so and goes on only once the person has unticked down to six (audit finding 1).
    // Setup 1.0.11 (R-VLC-07): one team a league and six leagues at most (sports_leagues.LEAGUES_MAX).
    const TEAMS_MAX = 6, LEAGUES_MAX = 6;
    function leaguesProblem(leagues) {
      const n = list(leagues).length;
      return n > LEAGUES_MAX ? 'You have ' + n + ' leagues saved, and the card now follows ' + LEAGUES_MAX + ' at most. Untick ' + (n - LEAGUES_MAX) +
        ' to go on. No league or team is removed until you untick it.' : '';
    }
    // R-VLC-19: a team an earlier setup saved (from the earlier lists) has no mark; a new team carries "source": "highlightly".
    // An old team is matched by its full name to one team of the same league's list: case, accents, spacing, the
    // " Women" ending, a club's short name ("Leeds" for "Leeds United") and a renamed team do not matter; only one
    // clear match counts. The service's own ids are never guessed from an old id.
    const NEW_MARK = 'highlightly';
    const isNewTeam = t => !!t && t.source === NEW_MARK;
    const RENAMED = { 'utah hockey club': 'utah mammoth', 'oakland athletics': 'athletics' };
    const teamWords = name => str(name).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
      .replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim().replace(/ women$/, '');
    function matchTeam(name, teams) {
      const all = list(teams).filter(t => t && t.name && t.id), want = teamWords(name);
      if (!want) return null;
      const one = l => (l.length === 1 ? l[0] : null);
      const same = all.filter(t => teamWords(t.name) === want);
      if (same.length) return one(same);
      const renamed = RENAMED[want] && all.filter(t => teamWords(t.name) === RENAMED[want]);
      if (renamed && renamed.length) return one(renamed);
      const w = ' ' + want + ' ';
      // a short name is a whole-word start or end of the long one, either way round
      return one(all.filter(t => { const n = teamWords(t.name); return n && (w.startsWith(' ' + n + ' ') || w.endsWith(' ' + n + ' ') ||
        (' ' + n + ' ').startsWith(w) || (' ' + n + ' ').endsWith(w)); }));
    }
    // each saved team as the sports question shows it: kept as new, matched (now a new team), to pick again, or not checked yet.
    // lists: {league key: {state, list}}; leagues: the catalog's league list. A team in a league not on that list is kept as it is.
    function sortTeams(teams, lists, leagues) {
      const known = list(leagues).map(l => l.key);
      return list(teams).map(c => {
        if (!c || !c.t) return c;
        if (isNewTeam(c.t)) return Object.assign({}, c, { how: c.was ? 'matched' : 'new' }); // was: the old team's name, once matched
        if (!known.includes(c.key)) return Object.assign({}, c, { how: 'unlisted' });
        const got = (lists || {})[c.key], lg = list(leagues).find(l => l.key === c.key) || {};
        if (!got || got.state !== 'ok') return Object.assign({}, c, { how: 'unchecked' });
        const m = matchTeam(c.t.name, got.list);
        if (!m) return Object.assign({}, c, { how: 'again' });
        return { key: c.key, how: 'matched', was: str(c.t.name), t: newTeam({ sport: lg.sport || c.t.sport, league: lg.league || c.t.league }, m) };
      });
    }
    // a team picked from a league's list (GET /api/teams or POST /api/sports-teams), as first_run.py keeps it (contract section 6):
    // the catalog league's sport and league words, the service's id, and the mark of a new team (R-VLC-19). Every new team is made here.
    const newTeam = (lg, team) => ({ name: str(team.name), sport: str(lg.sport), league: str(lg.league), id: str(team.id),
      abbreviation: str(team.abbreviation), source: NEW_MARK });
    // the words for the saved teams that are not plain new teams, one line each (R-VLC-19)
    function oldTeamWords(sorted, leagues) {
      const name = k => { const l = list(leagues).find(x => x.key === k); return l ? str(l.name) : 'a league Setup no longer lists'; };
      return list(sorted).filter(c => c && c.how && c.how !== 'new').map(c => {
        const t = str(c.t.name) + ' (' + name(c.key) + ')';
        if (c.how === 'matched') return str(c.was) + ' (' + name(c.key) + '), picked at an earlier setup, is found as ' + str(c.t.name) +
          ' and is ticked below. It is saved as a team of the new list when you save.';
        if (c.how === 'again') return t + ', picked at an earlier setup, is not in the new list. Pick it again below; until then it stays saved as it is.';
        if (c.how === 'unchecked') return t + ', picked at an earlier setup, is not checked yet: its league\'s list has not been read. It stays saved as it is.';
        return t + ' is kept as it is: Setup no longer lists its league. Untick it here to remove it.';
      });
    }
    // what a list of teams breaks R-VLC-07 by: more than six teams, or two or more in one league ('' when within it).
    // leagues: the catalog's league list, for the league names; a key not on it is a league Setup no longer lists.
    function teamsProblem(teams, leagues) {
      const all = list(teams).filter(c => c && c.t), n = all.length, words = [];
      if (n > TEAMS_MAX) words.push('You have ' + n + ' teams saved, and the card now follows ' + TEAMS_MAX + ' at most. Untick ' + (n - TEAMS_MAX) +
        ' to go on. No team is removed until you untick it.');
      const two = [];
      all.forEach(c => { if (!two.includes(c.key) && all.filter(x => x.key === c.key).length > 1) two.push(c.key); });
      const name = k => { const l = list(leagues).find(x => x && x.key === k); return l ? str(l.name) : 'a league Setup no longer lists'; };
      if (two.length) words.push('Two or more teams are saved in ' + two.map(name).join(', ') + '. Untick down to one team in each league.');
      return words.join(' ');
    }
    const num = v => {
      if (typeof v === 'number') return isFinite(v) ? v : null;
      const m = str(v).match(/^\s*(\d+(?:[.,]\d+)?)/);
      return m ? parseFloat(m[1].replace(',', '.')) : null;
    };
    const within = (n, [lo, hi]) => typeof n === 'number' && n >= lo && n <= hi;

    // ---- the steps: every step number on the page comes from here (setup 1.0.4: the backdrops on
    // their own step between Connect and Finish, R-INS-55; setup 1.1.2: eight steps, the AIs on
    // their own step 3, before "What it does")
    const STEP = { NAME: 1, CITY: 2, AIS: 3, PICK: 4, READY: 5, CONNECT: 6, BACKDROPS: 7, FINISH: 8, DONE: 9 };
    const STEPS = STEP.FINISH;
    // nobody passes "Your AIs" without an AI ticked (aiOk), nor "Have these ready" without its
    // tick: Next, the menu, Change links, Enter
    const gate = (n, ticked, aiOk) => (n > STEP.AIS && !aiOk ? STEP.AIS : n > STEP.READY && !ticked ? STEP.READY : n);
    const menuOpen = (k, max, ticked, aiOk) => k <= max && (k <= STEP.AIS || !!aiOk) && (k <= STEP.READY || !!ticked);
    // an older progress file keeps its place: 1.1.1 wrote seven steps (no "Your AIs"); 1.0.3 six
    // (5 Connect, 6 Finish); 1.0.2 no step count and five steps (4 Connect, 5 Finish)
    const fromOld = (m, page) => {
      const steps = page && page.steps;
      if (steps === STEPS) return m;
      let m7 = m;
      if (steps !== 7) {
        const m3 = steps === 6 ? m : m >= 4 ? m + 1 : m; // 1.0.2's numbers as 1.0.3's
        m7 = m3 >= 6 ? m3 + 1 : m3; // 1.0.3's Finish is 1.0.4's
      }
      return m7 >= STEP.AIS ? m7 + 1 : m7; // 1.1.1's step 3 and on are one later
    };
    // List first (R-INS-49): the page opens twice. Before the install (mode.plan) it ends at
    // "Have these ready", whose button is Install; after it (mode.planned) it opens at Connect.
    // The list is shown in that one step only: Settings and the page after the install skip it.
    // Before the install nothing after the list opens: the server refuses backdrops then.
    const planStop = (n, mode) => ((mode || {}).plan && n > STEP.READY && n <= STEP.FINISH ? STEP.READY : n);
    const nextLabel = (n, mode) => { mode = mode || {};
      return n === STEP.FINISH ? (mode.settings ? 'Save' : 'Finish') : mode.plan && n === STEP.READY ? 'Install' : 'Next'; };
    // after the install the page opens at Connect, or at "Your AIs" when no AI is ticked yet (a 1.1.1 plan holds none)
    const firstStep = (mode, restored, aiOk) => ((mode || {}).planned && restored ? (aiOk ? STEP.CONNECT : STEP.AIS) : STEP.NAME);
    const skipsReady = mode => !!((mode || {}).settings || (mode || {}).planned);

    // ---- R3 (1.1.2): a usage card item only with its AI ticked. ChatGPT, Grok, DeepSeek and Muse have
    // no item: the app draws their cards by saved key (R-INS-87)
    const USAGE_AI = { 'claude-usage': 'claude', 'gemini-usage': 'gemini' };
    const usageOk = (node, ais) => !USAGE_AI[node] || list(ais).includes(USAGE_AI[node]);

    // ---- what to have handy, from the ticks: the AIs ticked on "Your AIs" (c.ais), the sections
    // and the tools, so changing any of them clears the "I have read this list" tick
    const AI_SITES = [['claude', 'anthropic_api_key', 'Claude', 'console.anthropic.com'], ['gemini', 'gemini_api_key', 'Gemini', 'aistudio.google.com'],
      ['chatgpt', 'openai_api_key', 'ChatGPT', 'platform.openai.com'], ['grok', 'xai_api_key', 'Grok', 'console.x.ai'],
      ['deepseek', 'deepseek_api_key', 'DeepSeek', 'platform.deepseek.com'], ['muse', 'meta_api_key', 'Muse', 'dev.meta.ai']];
    function handyList(c) {
      c = c || {};
      const nodes = list(c.nodes), t = c.tools || {}, has = id => nodes.includes(id), l = [];
      // R-INS-54: c.saved = {keys: names saved in this copy's store, voice: {recording, words}}; what is saved is not asked for again
      const sv = c.saved && typeof c.saved === 'object' ? c.saved : {}, keys = list(sv.keys).map(str), kept = n => keys.includes(n);
      const voice = savedVoiceOf(sv.voice), AGAIN = ' (nothing to get, unless you want to replace it)';
      // only the ticked AIs' keys; with none ticked (a call with no AIs), every AI's
      const mine = AI_SITES.filter(([id]) => list(c.ais).map(str).includes(id)), ais = mine.length ? mine : AI_SITES;
      const savedAis = ais.filter(([, n]) => kept(n)).map(([, , w]) => w);
      l.push((!mine.length ? 'A key for each AI you use: ' : mine.length > 1 ? 'A key for each AI you ticked: ' : 'A key for the AI you ticked: ') +
        ais.map(([, , w, site]) => w + ' from ' + site).join(', ') +
        (savedAis.length ? '. Your ' + (savedAis.length > 1 ? savedAis.slice(0, -1).join(', ') + ' and ' + savedAis[savedAis.length - 1] : savedAis[0]) + (savedAis.length > 1 ? ' keys are' : ' key is') + ' saved already' + AGAIN : ''));
      l.push(kept('tavily_api_key') ? 'Your web search key (Tavily) is saved already' + AGAIN
        : 'Optional: a web search key (Tavily, from tavily.com), so searches run quietly; without it each search opens DuckDuckGo in a browser window');
      if (has('webull-main') || has('webull-crypto')) l.push(kept('webull_app_key') && kept('webull_app_secret') ? 'Your Webull app key and app secret are saved already' + AGAIN : 'Your Webull app key and app secret');
      if (nodes.some(id => /github$/.test(id))) l.push('Your GitHub address');
      if (has('sports-teams')) {
        l.push('Your teams: one in each league, up to ' + LEAGUES_MAX + ' leagues');
        // R-VLC-13: each person's own free key, named only when Sports Teams is ticked
        l.push(kept('highlightly_api_key') ? 'Your sports key (Highlightly) is saved already' + AGAIN
          : 'Optional, for Sports Teams: your own free sports key from Highlightly (highlightly.net); the free plan allows 100 requests a day. ' +
            'Without it the card says the key is not added, and the WNBA and soccer teams cannot be listed');
      }
      if (has('in-theaters') || has('coming-soon')) l.push('The cinema you go to, and Google Chrome on this computer');
      if (has('coming-soon')) l.push("Your cinema's Coming Soon page's web address");
      if (has('reverse-engineer')) l.push('Google Chrome on this computer. Nothing to get for taking a program apart: Setup downloads Ghidra and Java, both free, from their makers after the install (about 775 MB). Reading a program needs the internet once');
      if (has('mission-planner')) l.push('A DJI drone, for Mission Planner (the flight file is made for DJI)');
      if (has('drs-companion')) l.push('DRS Companion: DaVinci Resolve Studio 21.2 or newer (paid). Setup downloads the latest Companion (about 3 MB) and Companion fetches ffmpeg (about 169 MB) after this page');
      if (has('premiere-pro')) l.push('Adobe Premiere Pro on this computer');
      if (t.calendar) {
        const calKept = [kept('google_calendar_urls') ? "your calendar's secret address" : '', kept('google_service_account') ? "Google's key file" : ''].filter(Boolean);
        l.push("Your calendar's secret address (from Google Calendar's settings), or, to add events, Google's key file (a service account's .json file)" +
          (calKept.length ? '. ' + calKept.join(' and ').replace(/^./, x => x.toUpperCase()) + (calKept.length > 1 ? ' are' : ' is') + ' saved already' + AGAIN : ''));
      }
      if (t.whatsapp) l.push('Your phone, to link WhatsApp when the assistant first starts');
      // R2 (1.1.2): nothing is asked about the voice program; Setup installs it by itself for the own voice
      if (t.voice) l.push((voice.recording && voice.words ? 'For your own voice: your recording and its words are saved already' + AGAIN
        : 'For your own voice: a .wav recording of 10 to 30 seconds of someone speaking clearly, and its exact words') +
        '. The voice program it needs (a large download; it is not a second voice) is nothing to get: Setup installs it by itself when you pick your own voice. ' +
        'For the online voice: an ElevenLabs key and voice id' + (kept('elevenlabs_api_key') ? ' (the key is saved already)' : '') + '; nothing is installed for it');
      if (t.voice) l.push(kept('elevenlabs_api_key') ? 'Your ElevenLabs key is saved already' + AGAIN + "; for your own voice it is the backup that speaks only if your own voice can't"
        : "Optional, for your own voice: an ElevenLabs key as a backup that speaks only if your own voice can't");
      l.push(backdropNeeds());
      return l;
    }
    // R-INS-55: what to gather for the backdrops, from the media step's own facts
    function backdropNeeds() {
      const ends = a => a.slice(0, -1).join(', ') + ' or ' + a[a.length - 1];
      return 'Optional, for the backdrops behind Home, each section you tick, and Calendar, Tasks and WhatsApp if ticked: a photo (' +
        ends(PICTURE_ENDS) + ') or a video (' + ends(VIDEO_ENDS) + ') for each, ' + Math.round(BACKDROP_MAX / 1024 ** 3) +
        ' GB at most. A video is cut to its first ' + VIDEO_SECONDS + ' seconds and plays without sound; a photo becomes a still. ' +
        'Each keeps its own shape: Setup never cuts or enlarges it, and only makes a very large one smaller (to fit ' + WIDE_MAX +
        ' behind Home and the sections, ' + TOOL_MAX + ' behind Calendar, Tasks and WhatsApp). On the screen it fills the screen, ' +
        'and only what does not fit is trimmed, evenly from both sides';
    }
    const handySig = l => JSON.stringify(list(l));
    const tickHolds = (sig, l) => !!sig && sig === handySig(l);
    // the AI that answers first: the one asked for when it is ticked, else the first ticked
    const firstAi = (ais, wanted) => (list(ais).includes(wanted) ? wanted : str(list(ais)[0]));

    // ---- "Download this list" (R-INS-43): the list as a plain text file the person keeps
    const listText = (name, l) => [name + ': have these ready', ''].concat(list(l).map(x => '- ' + x)).join('\r\n');
    const listFileName = name => (str(name).replace(/[\\/:*?"<>|]+/g, '').trim() || 'Setup') + ' - have these ready.txt';
    // what Windows knows, and over it what the person saved (R-INS-44)
    const mergeAbout = (found, saved) => ['you', 'units', 'clock', 'langs'].reduce((o, k) => {
      const x = str((saved || {})[k]) || str((found || {})[k]);
      if (x) o[k] = x;
      return o;
    }, {});

    // ---- screens: what the catalog found, as the page shows and sends them
    function readScreens(raw) {
      return list(raw).filter(s => s && typeof s === 'object').map(s => ({
        label: str(s.label).trim().slice(0, 40), inches: num(s.inches) == null ? '' : String(num(s.inches)),
        width_px: num(s.width_px), height_px: num(s.height_px), scale: num(s.scale)
      })).filter(s => within(s.width_px, PX) && within(s.height_px, PX));
    }
    function screenProblems(screens) {
      const out = [], seen = {};
      list(screens).forEach((s, i) => {
        const name = str(s.label).trim(), key = name.toLowerCase().replace(/\s+/g, ' ');
        if (!name) out.push({ i, field: 'label', words: 'Give this screen a name, for example Laptop.' });
        else if (name.length > 40) out.push({ i, field: 'label', words: 'A screen name can have up to 40 letters.' });
        else if (seen[key]) out.push({ i, field: 'label', words: 'Two screens have this name. Give each screen its own name.' });
        seen[key] = true;
        if (!within(num(s.inches), INCHES)) out.push({ i, field: 'inches', words: 'Type its size in inches, measured corner to corner: a number from 5 to 120.' });
      });
      return out;
    }
    function screensOut(screens) {
      if (!list(screens).length || screenProblems(screens).length) return null;
      return screens.map(s => ({ label: str(s.label).trim(), inches: num(s.inches), width_px: s.width_px, height_px: s.height_px,
        scale: within(s.scale, SCALE) ? s.scale : 1 }));
    }
    // a found screen takes the name and size the person gave it last time (same pixel size, each used once)
    function mergeScreens(found, saved) {
      const left = readScreens(saved).slice();
      return found.map(f => {
        const i = left.findIndex(s => s.width_px === f.width_px && s.height_px === f.height_px);
        if (i < 0) return Object.assign({}, f);
        const s = left.splice(i, 1)[0];
        return Object.assign({}, f, { label: s.label || f.label, inches: s.inches || f.inches });
      });
    }
    const screenWords = s => s.width_px + ' by ' + s.height_px + ' pixels' + (within(s.scale, SCALE) ? ', Windows scale ' + Math.round(s.scale * 100) + '%' : '');

    // ---- the recorded voice: a .wav file and the exact words spoken in it
    function voiceFileProblem(name, size, head) {
      if (!size) return 'That file is empty. Pick the recording: a .wav file.';
      if (!/\.wav$/i.test(str(name))) return 'That is not a .wav recording. Pick a .wav file of 10 to 30 seconds of someone speaking.';
      if (size > VOICE_MAX) return 'That recording is too large: 15 MB at most. A clear recording of 10 to 30 seconds is much smaller.';
      const h = head || [], at = (o, t) => t.split('').every((c, k) => h[o + k] === c.charCodeAt(0));
      if (h.length < 12 || !at(0, 'RIFF') || !at(8, 'WAVE')) return 'That file is named .wav but is not a .wav recording inside. Save the recording again as a .wav file.';
      return '';
    }
    // seconds of sound, from the header in the first bytes; total is the whole file's size when only its start is given
    function wavSeconds(bytes, total) {
      const b = bytes || [], u32 = o => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;
      if (b.length < 44) return null;
      total = Math.max(Number(total) || 0, b.length);
      let rate = 0, o = 12;
      while (o + 8 <= b.length) {
        const id = String.fromCharCode(b[o], b[o + 1], b[o + 2], b[o + 3]), size = u32(o + 4);
        if (id === 'fmt ' && o + 20 <= b.length) rate = u32(o + 16);
        if (id === 'data') return rate ? Math.min(size, total - o - 8) / rate : null;
        o += 8 + size + (size % 2);
      }
      return null;
    }
    function lengthWords(seconds) {
      if (typeof seconds !== 'number' || !isFinite(seconds)) return '';
      const s = Math.max(1, Math.round(seconds));
      if (s < 10) return 'This recording is about ' + s + (s === 1 ? ' second' : ' seconds') + ' long. 10 to 30 seconds works best: a shorter one may not sound like the speaker.';
      if (s > 30) return 'This recording is about ' + s + ' seconds long. 10 to 30 seconds is enough; the words must match all of it.';
      return 'About ' + s + ' seconds long. Good.';
    }
    function wordsFileProblem(name, size) {
      if (!/\.txt$/i.test(str(name))) return 'Pick a .txt file with the words, or type them in the box.';
      if (!size) return 'That file is empty. Type the words in the box instead.';
      if (size > WORDS_FILE_MAX) return 'That file is too large to be the words of a short recording.';
      return '';
    }
    // savedBoth: a recording and its words are saved from before (an empty box keeps them)
    function wordsProblem(words, hasSample, savedBoth) {
      const w = str(words).trim();
      if (hasSample && !w) return 'Type the exact words spoken in the recording, or pick the .txt file that has them.';
      if (!hasSample && w && savedBoth) return 'To replace the saved recording, pick the new recording these words go with. Or clear the words to keep the saved recording and its words.';
      if (!hasSample && w) return 'Pick the recording these words go with, or clear the words to add your voice later.';
      if (w.length > WORDS_MAX) return 'Those words are too long for a recording of 10 to 30 seconds.';
      return '';
    }
    // R-INS-54: what is saved in voice\personal-voice, told by presence only ({recording, words}); the page never gets the content.
    // Setup writes the recording and its words together, so a half that is missing is added by picking both.
    const savedVoiceOf = s => ({ recording: !!(s && s.recording === true), words: !!(s && s.words === true) });
    function voiceHint(saved, chosen) {
      const s = savedVoiceOf(saved), c = chosen || {};
      if (str(c.name)) return 'Chosen: ' + str(c.name) + '. ' + lengthWords(c.seconds);
      if (s.recording && s.words) return 'Your recording and its words are saved. The boxes stay empty because the page never reads them back: leave both empty to keep them, or pick a new recording and its words to replace them.';
      if (s.recording) return "A recording is saved, but its words are missing, so your own voice cannot speak yet. Pick the recording and type its words: both are saved together.";
      if (s.words) return 'The words are saved, but the recording is missing, so your own voice cannot speak yet. Pick the recording and type its words: both are saved together.';
      return 'Nothing chosen yet.';
    }
    function voiceSummary(saved, chosenName) {
      const s = savedVoiceOf(saved);
      if (str(chosenName)) return 'your own voice, recording ' + str(chosenName) + ' and its words chosen';
      if (s.recording && s.words) return 'your own voice, the recording and its words saved before (kept)';
      if (s.recording) return 'your own voice, the recording saved before is kept but its words are missing (add the recording and its words in Settings)';
      if (s.words) return 'your own voice, the words saved before are kept but the recording is missing (add the recording and its words in Settings)';
      return 'your own voice, no recording chosen yet (add it later)';
    }
    function toBase64(bytes) {
      let bin = '';
      for (let i = 0; i < bytes.length; i += 32768) bin += String.fromCharCode.apply(null, Array.from(bytes.subarray ? bytes.subarray(i, i + 32768) : bytes.slice(i, i + 32768)));
      return btoa(bin);
    }

    // ---- what goes to the server: the voice only with Finish, never in the saved progress
    function finishBody(choices, keys, voice) {
      const body = { choices: Object.assign({}, choices), keys: Object.assign({}, keys) };
      delete body.choices.voice; delete body.choices.page;
      if (voice && str(voice.sample_b64) && str(voice.words).trim()) body.voice = { sample_b64: voice.sample_b64, words: str(voice.words).trim() };
      return body;
    }
    // the page's own extras kept with the progress: only these answers, never a key or anything shaped like one
    const PAGE_ANS = ['voice', 'elevenlabs_voice_id', 'calid', 'wabrief', 'wanumber', 'leagues', 'teams', 'cin', 'cinname', 'cinurl', 'soonurl',
      'rate', 'curfrom', 'curto', 'gh'];
    function clean(v) {
      if (typeof v === 'string') return KEY_LOOKS.test(v.trim()) ? undefined : v.slice(0, 300);
      if (typeof v === 'number' || typeof v === 'boolean') return v;
      if (Array.isArray(v)) return v.map(clean).filter(x => x !== undefined).slice(0, 20);
      if (v && typeof v === 'object') { const o = {}; Object.keys(v).forEach(k => { const c = clean(v[k]); if (c !== undefined) o[k] = c; }); return o; }
      return undefined;
    }
    function pageExtra(p) {
      const ans = {}, src = (p && p.ans) || {};
      PAGE_ANS.forEach(k => { if (src[k] !== undefined && src[k] !== '') { const c = clean(src[k]); if (c !== undefined) ans[k] = c; } });
      const skip = {}; Object.keys((p && p.skip) || {}).forEach(k => { if (p.skip[k] === true && /^[a-z]{2,12}$/.test(k)) skip[k] = true; });
      // the places whose new picture's name the person typed: a suggested name is none of them
      const typed = {}; Object.keys((p && p.typed) || {}).forEach(k => { if (p.typed[k] === true) typed[k] = true; });
      // the "I have read this list" tick is never kept: a reload or a rerun asks for it again
      return { max: Math.max(1, Math.min(STEPS, Number(p && p.max) || 1)), steps: STEPS, manual: !!(p && p.manual), units: !!(p && p.units), typed, skip, ans };
    }
    function progressBody(choices, page) {
      const c = Object.assign({}, choices);
      delete c.voice;
      if (page) c.page = pageExtra(page);
      return { choices: c };
    }

    // ---- saved progress back into the page: only what the catalog still offers, inside its limits
    function restorePlan(prog, cat) {
      const p = prog && typeof prog === 'object' ? prog : {}, page = p.page && typeof p.page === 'object' ? p.page : {};
      const max = cat.max || 6, plan = { sections: {}, own: [], tools: {}, ans: {}, skip: {} };
      // kept: a link this page cannot show; the server marks it, and a Save leaves it in the settings (R-STP-49)
      const okNode = o => o && typeof o === 'object' && o.kept !== true && str(o.name).trim() && /^https?:\/\/[^\s]+\.[^\s]+/i.test(str(o.url));
      const ownOf = raw => list(raw).filter(okNode).map(o => ({ name: str(o.name).trim().slice(0, 40), url: str(o.url) }));
      const ans = page.ans && typeof page.ans === 'object' ? page.ans : {};
      // the AIs first: a usage card comes back only with its AI ticked (R3, 1.1.2)
      const ready = list(cat.ai).filter(a => a && a.ready).map(a => a.id);
      let ais = list(p.ai_services).map(str).filter((x, i, all) => ready.includes(x) && all.indexOf(x) === i);
      if (!ais.length && ready.includes(p.ai_service)) ais = [p.ai_service]; // saved before 1.0.3
      // a broker link saved by an earlier version (its own-node option is gone, 1.0.3) comes back as an ordinary own node
      list(p.sections).forEach(s => {
        const def = s && list(cat.sections).find(d => d.id === s.id); if (!def || plan.sections[def.id]) return;
        const offered = def.nodes.map(n => n.id), nodes = [], own = ownOf(s.own_nodes);
        list(s.nodes).forEach(n => { if (offered.includes(n) && !nodes.includes(n) && usageOk(n, ais)) nodes.push(n); });
        if (nodes.includes('portfolio-status') && !ACCOUNTS.every(n => nodes.includes(n))) nodes.splice(nodes.indexOf('portfolio-status'), 1);
        while (nodes.length + own.length > max) { if (own.length) own.pop(); else nodes.pop(); }
        if (!nodes.length && !own.length) return;
        plan.sections[def.id] = { on: true, nodes, own };
      });
      list(p.own_sections).forEach(o => {
        const own = ownOf(o && o.own_nodes).slice(0, max), name = str(o && o.name).trim().slice(0, 19);
        if (!name || !own.length || o.kept === true) return;
        plan.own.push({ name, own });
      });
      const t = p.tools && typeof p.tools === 'object' ? p.tools : {};
      Object.keys(t).forEach(k => { plan.tools[k] = t[k] === true; });
      plan.ais = ais; plan.ai = firstAi(ais, p.ai_service);
      plan.calendar = ['no', 'read', 'add'].includes(p.calendar) ? p.calendar : '';
      plan.place = p.place && typeof p.place === 'object' && str(p.place.name).trim() ? p.place : null;
      plan.manual = !!page.manual; plan.unitsPicked = page.units === true;
      const a = p.answers && typeof p.answers === 'object' ? p.answers : {};
      plan.about = { you: str(a.user_name), units: str(a.user_units), clock: str(a.time_style), langs: list(a.user_languages).map(str).join(', ') };
      // answers as the server takes them, then the page's own extras on top
      const g = plan.ans;
      if (a.voice_engine) g.voice = str(a.voice_engine);
      if (a.elevenlabs_voice_id) g.elevenlabs_voice_id = str(a.elevenlabs_voice_id);
      if (a.google_calendar_id) g.calid = str(a.google_calendar_id);
      if (a.whatsapp_briefing_number) { g.wabrief = 'yes'; g.wanumber = str(a.whatsapp_briefing_number); }
      if (list(a.sports_leagues).length) g.leagues = list(a.sports_leagues).map(str);
      if (a.cinema_mode === 'city') g.cin = 'all';
      else if (a.cinema_name) { g.cin = 'own'; g.cinname = str(a.cinema_name); if (a.cinema_theater_url) g.cinurl = str(a.cinema_theater_url); }
      if (a.cinema_coming_soon_url) g.soonurl = str(a.cinema_coming_soon_url);
      if (typeof a.exchange_wanted === 'boolean') { g.rate = a.exchange_wanted ? 'yes' : 'no'; g.curfrom = str(a.currency_base); g.curto = str(a.currency); }
      if (a.github_url) g.gh = str(a.github_url);
      // R-STP-51: an older page kept a ticked cinema as its number in a list that is gone: the answers above hold the cinema itself
      const number = /^c\d+$/.test(str(ans.cin));
      PAGE_ANS.forEach(k => { if (ans[k] !== undefined && ans[k] !== '' && !(number && k.startsWith('cin'))) g[k] = clean(ans[k]); });
      if (!Array.isArray(g.leagues)) delete g.leagues;
      if (!Array.isArray(g.teams)) delete g.teams;
      // every saved team: never cut here (teamsProblem); one whose league Setup no longer lists is kept too (R-VLC-19)
      else {
        g.teams = g.teams.filter(c => c && c.t && c.t.id && c.t.name);
        // a listed league holding a saved team is ticked again, so the team shows and can be unticked, never dropped (audit finding 2)
        const lgs = g.leagues || [];
        g.teams.forEach(c => { if (list(cat.leagues).some(l => l.key === c.key) && !lgs.includes(c.key)) lgs.push(c.key); });
        if (lgs.length) g.leagues = lgs;
      }
      Object.keys(page.skip || {}).forEach(k => { if (page.skip[k] === true) plan.skip[k] = true; });
      const reached = (Object.keys(plan.sections).length || plan.own.length) ? STEP.PICK : plan.ais.length ? STEP.AIS : plan.place ? STEP.CITY : STEP.NAME;
      plan.max = Math.max(reached, Math.min(STEPS, fromOld(Number(page.max) || 1, page)));
      if (!plan.place) plan.max = 1;
      plan.gone = list(p.own_gone).filter(x => Array.isArray(x) && x.length === 3 && x.every(t => typeof t === 'string'));
      plan.screens = list(p.screens);
      // backdrop picks kept with the progress; a new file counts only if it reached this page's server
      const bd = p.backdrops && typeof p.backdrops === 'object' && !Array.isArray(p.backdrops) ? p.backdrops : {};
      plan.bd = {}; Object.keys(bd).forEach(k => { if (bd[k] === 'plain' || bd[k] === 'new') plan.bd[k] = bd[k]; });
      // the name typed for a new file comes back with it (audit 1.0.6, other 3)
      const tt = p.backdrop_titles && typeof p.backdrop_titles === 'object' && !Array.isArray(p.backdrop_titles) ? p.backdrop_titles : {};
      plan.titles = {}; Object.keys(tt).forEach(k => { if (plan.bd[k] === 'new' && typeof tt[k] === 'string') plan.titles[k] = tt[k].slice(0, 60); });
      // a typed name brought back still counts as typed: another file's suggestion never takes its place (progress kept
      // by an older page does not say which were typed: each counts)
      plan.typed = {}; Object.keys(plan.titles).forEach(k => { if (plan.titles[k] && (!page.typed || page.typed[k] === true)) plan.typed[k] = true; });
      // R-INS-90: the small words typed so far, an emptied box ('') included
      const nw = p.node_words && typeof p.node_words === 'object' && !Array.isArray(p.node_words) ? p.node_words : {};
      plan.words = {}; Object.keys(nw).forEach(k => { if (typeof nw[k] === 'string') plan.words[k] = nw[k].slice(0, 30); });
      // step 19 (notes item 7): the menu lines typed so far, an emptied box ('') included
      const mw = p.menu_places && typeof p.menu_places === 'object' && !Array.isArray(p.menu_places) ? p.menu_places : {};
      plan.menu = {}; Object.keys(mw).forEach(k => { if (typeof mw[k] === 'string') plan.menu[k] = mw[k].slice(0, 30); });
      // an unfinished choice about films and local news, as it was sent: a null in it is a change too (CR.restored reads it)
      plan.city = p.city_record && typeof p.city_record === 'object' && !Array.isArray(p.city_record) ? p.city_record : null;
      return plan;
    }

    // ---- backdrops (1.0.3): a photo or video, or plain, behind Home, each ticked section and the three tools.
    // The same endings the server takes (process_media.PICTURES and VIDEOS).
    const PICTURE_ENDS = ['.jpg', '.jpeg', '.png', '.webp'], VIDEO_ENDS = ['.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v'];
    const BACKDROP_MAX = 4 * 1024 * 1024 * 1024; // server.BACKDROP_MAX
    // process_media.VIDEO_SECONDS, and the largest a loop is kept (WIDE_MAX for Home and sections, TOOL_MAX): never cut or enlarged (1.0.6)
    const VIDEO_SECONDS = 30, WIDE_MAX = '3840 by 2160', TOOL_MAX = '1920 by 1920';
    function backdropKind(name) {
      const m = str(name).toLowerCase().match(/\.[a-z0-9]+$/), end = m ? m[0] : '';
      return PICTURE_ENDS.includes(end) ? 'photo' : VIDEO_ENDS.includes(end) ? 'video' : '';
    }
    // a name's spaces made single, as the server keeps it (clean_text): an own section's key is refused there with any other (R-STP-47)
    const oneSpaced = s => str(s).replace(/\s+/g, ' ').trim();
    // sections: the ticked ready sections [{id, name}]; own: the names of the person's own sections;
    // tools: the everyday-tool ticks: an unticked tool has no row (it is off in the app)
    function backdropPlaces(sections, own, tools) {
      const on = tools || {};
      return [{ key: 'home', name: 'Home' }]
        .concat(list(sections).map(s => ({ key: str(s.id), name: str(s.name) })))
        .concat(list(own).map(oneSpaced).map(n => ({ key: 'own:' + n, name: n })))
        .concat([{ key: 'calendar', name: 'Calendar' }, { key: 'tasks', name: 'Tasks' }, { key: 'whatsapp', name: 'WhatsApp' }].filter(t => on[t.key] === true));
    }
    // step 19 (notes item 7): the side-menu entries whose small line can be typed: the backdrop places without Home (its line
    // is its Backdrops name) and without own sections (the menu shows none of their own)
    const menuPlaces = (sections, own, tools) => backdropPlaces(sections, own, tools).filter(p => p.key !== 'home' && !p.key.startsWith('own:'));
    // what Finish sends: plain, or new only for a file that arrived; a place left as it is is not sent
    function backdropsOut(picks, uploads, places) {
      const out = {}, p = picks || {}, up = uploads || {};
      list(places).forEach(({ key }) => {
        if (p[key] === 'plain') out[key] = 'plain';
        else if (p[key] === 'new' && up[key] && up[key].name) out[key] = 'new';
      });
      return out;
    }
    function backdropNow(entry) {
      const e = entry || {};
      if (e.kind === 'plain') return 'plain';
      if (e.kind === 'photo' || e.kind === 'video') return 'a ' + e.kind + (str(e.name) ? ' (' + str(e.name) + ')' : '');
      if (e.kind === 'pair') { // a day and night pair: each loop still kept
        const one = (side, x) => x && (x.kind === 'photo' || x.kind === 'video') ? 'a ' + side + ' ' + x.kind + (str(x.name) ? ' (' + str(x.name) + ')' : '') : '';
        const both = [one('day', e.day), one('night', e.night)].filter(Boolean);
        if (both.length) return both.join(' and ');
      }
      return 'nothing chosen yet';
    }
    // the line under a name box: what the installed page shows over the place, its saved name or the page's own word
    // for it (patch-map.json, each section's "place"; Home has none). '' (no line) for a place not listed here.
    // The name is tidied as the installed page's clean() does. shown: an own section's name there, from the server
    // (services/own_links.py); one not saved yet, with nothing left of its name, gets no line. Not copied: a " (2)" of that page.
    const PAGE_NAMES = { home: '', financial: 'Your money', research: 'Research', system: 'This computer', personal: 'Yours', claude: 'AI', google: 'The news', city: 'Local' };
    function nameShownLine(key, entry, shown) {
      const k = str(key), own = k.startsWith('own:');
      if ((entry || {}).kind === 'pair') return ''; // a saved day and night pair: its name is not this box's
      if (!own && !Object.prototype.hasOwnProperty.call(PAGE_NAMES, k)) return '';
      const name = (str((entry || {}).title) || (own ? str(shown) || k.slice(4) : PAGE_NAMES[k]))
        .replace(/&/g, ' and ').replace(/[<>"`]/g, '').replace(/\s+/g, ' ').trim();
      return own && !name ? '' : (entry ? 'Shown now: ' : 'With the box empty: ') + (name || 'no name');
    }

    // ---- R-INS-67 (1.0.6): a name for each photo or video, suggested by the person's own AI
    const AI_KEY = { claude: 'anthropic_api_key', gemini: 'gemini_api_key' };
    const AI_MAKER = { claude: 'Claude (Anthropic)', gemini: 'Gemini (Google)' };
    // the AI that names: the one that answers first when it has a key typed or saved, else another ticked one with a key
    function namerFor(first, ticked, typed, saved) {
      const has = id => !!AI_MAKER[id] && (!!(typed || {})[id] || list(saved).includes(AI_KEY[id]));
      const order = [str(first)].concat(list(ticked).map(str).filter(x => x !== str(first)));
      return order.find(has) || '';
    }
    // said on the step before anything is sent
    function nameNote(service) {
      return AI_MAKER[service]
        ? 'Each photo or video for Home and your sections gets a name, shown over its place. When you pick one, one small still picture of it is sent to ' + AI_MAKER[service] +
          ' to suggest the name; nothing else is sent. It suggests a place or subject only when sure, and never names a person. You can change the name or empty it.'
        : 'Each photo or video for Home and your sections gets a name, shown over its place. Type it in the box under the file, or leave it empty for no name.';
    }
    // the Calendar, Tasks and WhatsApp screens show no name: no box, nothing asked of the AI, none sent
    const takesName = key => !['calendar', 'tasks', 'whatsapp'].includes(str(key));
    // the names Finish sends: for a new photo or video that arrived, and for one kept as it is.
    // titles: the kept backdrops' names; fresh: the new files' own names, kept apart so nothing about a new file
    // (a pick, a suggestion, a reload) ever changes a kept backdrop's name (audit 1.0.6, D-1)
    function titlesOut(places, picks, ups, now, titles, fresh) {
      const out = {}, p = picks || {};
      list(places).filter(x => takesName(x.key)).forEach(({ key }) => {
        const kept = !p[key] || p[key] === 'keep', saved = (now || {})[key] || {};
        const named = (p[key] === 'new' && (ups || {})[key]) || (kept && (saved.kind === 'photo' || saved.kind === 'video'));
        const t = (p[key] === 'new' && fresh ? fresh : titles) || {};
        if (named) out[key] = str(t[key]).replace(/\s+/g, ' ').trim().slice(0, 60);
      });
      return out;
    }
    // R-INS-90 (1.2.0): the small word under each ticked node that Finish sends: only a box that changed from what is saved
    // ('' takes a saved word away); a key typed in a box is never sent
    function wordsOut(ids, typed, saved) {
      const out = {}, t = typed || {}, s = saved || {};
      list(ids).forEach(id => {
        if (typeof t[id] !== 'string') return;
        const w = t[id].replace(/\s+/g, ' ').trim().slice(0, 30);
        if (w !== str(s[id]) && !KEY_LOOKS.test(w)) out[id] = w;
      });
      return out;
    }
    // R-INS-68 (1.0.6): the assistant's photo: what Finish sends ('new' only for a photo that arrived, 'remove' for none)
    const PHOTO_ENDS = ['.jpg', '.jpeg', '.png', '.webp']; // process_media.PHOTO_ENDS
    const PHOTO_MAX = 15 * 1024 * 1024; // server.PHOTO_MAX
    const photoOut = (pick, arrived) => (pick === 'new' && arrived ? 'new' : pick === 'none' ? 'remove' : null);
    // R-INS-88: the icon picture, "head" or "robot"; anything else is '' (none picked or saved)
    const iconOf = v => (['head', 'robot'].includes(v) ? v : '');
    // another file picked: a name the person did not type goes with the old picture
    const titleOnNewFile = (current, typed) => (typed ? str(current) : '');
    // a suggestion fills the box only when the person has not typed in it
    const takeSuggestion = (current, typed, suggested) => (typed ? str(current) : str(suggested) || str(current));

    // ---- R-INS-59: one large mark on every answer, "Saved" when it holds what this copy has saved
    const SV_WORDS = { saved: 'Saved', none: 'Not saved', idle: 'Saved, not in use now', quiet: '' };
    // a list or a line of text, with the spaces and commas tidied, so "a,b" and ["a", "b"] match
    const svNorm = v => (Array.isArray(v) ? v.map(str) : str(v).split(',')).map(x => x.trim()).filter(Boolean).join(', ').replace(/\s+/g, ' ');
    // keeps: an empty box keeps the saved value at Save (the page never sends it), so it says Saved
    const svText = (current, saved, keeps) => { const s = svNorm(saved), c = svNorm(current); return s && (c === s || (keeps && !c)) ? 'saved' : 'none'; };
    // a key, file or words box: Saved only while one is stored and nothing new is in the box (the owner's word, audit 1.0.4)
    const svKey = (stored, changed) => (stored && !changed ? 'saved' : 'none');
    // a position box ("39.80° N, 89.64° W" or "39.8, -89.64") against the saved one, to the two decimals shown
    function posOf(text) {
      const m = str(text).replace(/°/g, '').match(/^\s*(-?\d+(?:\.\d+)?)\s*([NS])?\s*,\s*(-?\d+(?:\.\d+)?)\s*([EW])?\s*$/i);
      if (!m || !(m[1] + m[3]).includes('.')) return null; // R-STP-52: "51,5" may be one number with a comma: never guessed
      let lat = +m[1], lon = +m[3];
      if (m[2] && /s/i.test(m[2])) lat = -Math.abs(lat);
      if (m[4] && /w/i.test(m[4])) lon = -Math.abs(lon);
      return { lat, lon };
    }
    const svPos = (text, lat, lon) => {
      const p = posOf(text), near = (a, b) => Math.abs(a - b) < 0.006;
      return p && typeof lat === 'number' && typeof lon === 'number' && near(p.lat, lat) && near(p.lon, lon) ? 'saved' : 'none';
    };
    // a screen's name or size against the saved screen of the same pixels
    function svScreen(screen, saved, field) {
      const s = list(saved).find(x => x && x.width_px === screen.width_px && x.height_px === screen.height_px);
      if (!s) return 'none';
      if (field === 'inches') return num(screen.inches) != null && num(screen.inches) === num(s.inches) ? 'saved' : 'none';
      return svText(screen.label, s.label);
    }
    // what is saved (the catalog's saved_state, from config.json), in the page's own terms
    const MORE_SAVED = [['f-address', 'user_address'], ['f-wake', 'extra_wake_words'],
      ['f-spell', 'name_spellings'], ['f-todo', 'obsidian_inbox_path']];
    function savedView(saved, cat) {
      if (!saved || typeof saved !== 'object' || Array.isArray(saved)) return null;
      const p = restorePlan(saved, cat), a = saved.answers && typeof saved.answers === 'object' ? saved.answers : {}, more = {}, sections = {};
      MORE_SAVED.forEach(([id, q]) => { if (a[q] !== undefined && a[q] !== null) more[id] = svNorm(a[q]); });
      Object.keys(p.sections).forEach(id => { sections[id] = p.sections[id].nodes.slice(); });
      const ex = saved.extras && typeof saved.extras === 'object' ? saved.extras : {}; // 1.0.5: what Finish found and saved
      return { place: p.place, about: p.about, more, sections, own: p.own.map(o => o.name), tools: p.tools, ais: p.ais, ai: p.ai,
        calendar: p.calendar, ans: p.ans, name: str(saved.assistant_name), screens: list(saved.screens),
        papers: list(ex.papers).map(str).filter(Boolean).join(', '), act: str(ex.activities), alerts: str(a.utility_alerts_url).trim() };
    }
    // the saved newspapers and things-to-do page belong to the saved place: another place shows none (Finish looks again)
    function savedExtras(sv, place) {
      const sp = sv && sv.place, same = !!(sp && place && svText(place.name, sp.name) === 'saved' &&
        (!sp.country || !place.country || svText(place.country, sp.country) === 'saved'));
      return same ? { papers: str(sv.papers), act: str(sv.act), alerts: str(sv.alerts) } : { papers: '', act: '', alerts: '' };
    }

    // ---- the Done screen's words
    const KEY_WORDS = { anthropic_api_key: 'your Claude key', gemini_api_key: 'your Gemini key', openai_api_key: 'your OpenAI key (ChatGPT)',
      xai_api_key: 'your xAI key (Grok)', deepseek_api_key: 'your DeepSeek key', meta_api_key: 'your Meta key (Muse)', elevenlabs_api_key: 'your ElevenLabs key', tavily_api_key: 'your web search key (Tavily)',
      google_calendar_urls: "your calendar's secret address", google_key_file: "Google's key file", google_service_account: "Google's key file",
      webull_app_key: 'your Webull app key', webull_app_secret: 'your Webull app secret', highlightly_api_key: 'your sports key (Highlightly)' };
    const keyWords = n => KEY_WORDS[n] || 'a key';
    // R-INS-56: how many calendar addresses are saved (the server sends the number, never one)
    const linksSaved = n => { const k = Number(n) > 0 ? Math.floor(Number(n)) : 0; return k + (k === 1 ? ' address saved' : ' addresses saved'); };
    // step 19 (notes item 1): the line under the calendar question naming what is saved; '' when nothing is (a first install)
    function calendarSavedLine(links, keyFile, calName) {
      const k = Number(links) > 0 ? Math.floor(Number(links)) : 0, name = str(calName).trim(), w = [];
      if (k) w.push(k + (k === 1 ? ' secret address' : ' secret addresses'));
      if (keyFile === true) w.push("Google's key file");
      if (name) w.push("your calendar's name (" + name + ')');
      return w.length ? 'Saved: ' + andList(w, 'and') + '.' : '';
    }
    function doneParts(d) {
      d = d || {};
      const saved = list(d.saved || d.saved_keys || d.stored).map(str).filter(Boolean);
      const missing = list(d.missing || d.keys_missing || d.missing_keys).map(str).filter(Boolean);
      const uniq = a => a.filter((x, i) => a.indexOf(x) === i);
      return { saved: uniq(saved.map(keyWords)), missing: uniq(missing.map(keyWords)), notes: list(d.notes).map(str).map(x => x.trim()).filter(Boolean),
        notSaved: list(d.not_saved).map(str).map(x => x.trim()).filter(Boolean), words: str(d.words || d.key_words), notChecked: d.key_check === 'not_checked' };
    }
    // the answer to a Save; null when it tells nothing: none came, or a crash that may stand behind a part saved already.
    // A refusal (4xx) comes before anything is saved
    const answered = r => (r && (r.status === 200 ? typeof r.data.ok === 'boolean' : r.status < 500) ? r.data : null);
    // a Save that stopped halfway: what was saved all the same; '' when nothing was
    const FILE_WORDS = { icon: 'your icon', voice: 'your voice recording' }; // what the owner's Save keeps in files of their own
    function savedPart(d) {
      const kept = ((d || {}).settings_saved === true ? ['your settings'] : []).concat(doneParts(d).saved, list((d || {}).files_saved).map(n => FILE_WORDS[n]).filter(Boolean));
      return kept.length ? 'Saved: ' + andList(kept, 'and') + '.' : '';
    }
    const waitWords = ai => {
      const n = (Array.isArray(ai) ? ai : [ai]).map(str).filter(Boolean);
      return 'Checking your ' + (n.length > 1 ? 'keys' : 'key') + (n.length ? ' with ' + n.join(' and ') : '') + waitRest;
    };
    const waitRest = ', saving your choices, and looking for local newspapers and a things-to-do page for your city. This can take up to two minutes. Please keep this tab open.';
    function finishProblem(status) {
      if (status === 413) return 'That was too much to send at once. The voice recording is probably too large: pick a shorter one (15 MB at most), or leave it out and add it later.';
      return '';
    }
    // 1.0.5: the "Your city" step's two lines say only what is true: what Windows gave (found_about), or the saved answers
    const ABOUT_WORDS = [['you', 'name'], ['units', 'units'], ['clock', 'clock'], ['langs', 'languages']];
    const andList = (w, last) => (w.length > 1 ? w.slice(0, -1).join(', ') + ' ' + last + ' ' + w[w.length - 1] : w.join(''));
    // R1 (1.1.2): Connect, Finish and Save need one ticked AI with its key typed or saved before; the
    // server's Finish refuses with the same words. names: the ticked AIs' names, in the catalog's order
    const noKeyWords = names => (list(names).length ? 'Type a key for at least one AI you ticked (' + andList(list(names).map(str), 'or') +
      '), or use one saved before. Without a key the assistant stops at start with "No AI key yet".' : 'Please tick at least one AI.');
    function foundWords(about, screens, settings) {
      const a = about && typeof about === 'object' ? about : {};
      const got = ABOUT_WORDS.filter(([k]) => str(a[k]).trim()).map(([, w]) => w);
      let s;
      if (settings) s = 'Your saved answers are filled in. Change any that are wrong.';
      else if (got.length === ABOUT_WORDS.length) s = 'Your ' + andList(got, 'and') + ' were read from Windows. Please check each one.';
      else if (got.length) s = 'Your ' + andList(got, 'and') + (got.length === 1 && !/s$/.test(got[0]) ? ' was' : ' were') +
        ' read from Windows. Please check ' + (got.length === 1 ? 'it' : 'each one') + ', and fill in the rest.';
      else s = 'Windows did not give your ' + andList(ABOUT_WORDS.map(([, w]) => w), 'or') + ', so please fill them in.';
      return Number(screens) > 0 ? s + ' Your screens were found on this computer: correct a name or size if it is wrong.' : s;
    }
    const moreWords = anySaved => (anySaved ? 'Change any of them here. A box you empty keeps what was saved.' : 'Nothing here is saved yet. Each one is optional.');
    return { str, list, num, andList, readScreens, foundWords, moreWords, screenProblems, screensOut, mergeScreens, screenWords, voiceFileProblem, wavSeconds, lengthWords,
      wordsFileProblem, wordsProblem, voiceHint, voiceSummary, toBase64, finishBody, progressBody, pageExtra, restorePlan, doneParts, answered, savedPart, keyWords, linksSaved, calendarSavedLine, waitWords, finishProblem,
      VOICE_MAX, WORDS_MAX, ACCOUNTS, TEAMS_MAX, LEAGUES_MAX, teamsProblem, leaguesProblem, NEW_MARK, isNewTeam, teamWords, matchTeam, sortTeams, newTeam, oldTeamWords, STEP, STEPS, gate, menuOpen, fromOld, planStop, nextLabel, firstStep, skipsReady, USAGE_AI, usageOk, noKeyWords, handyList, handySig, tickHolds, firstAi, listText, listFileName, mergeAbout,
      BACKDROP_MAX, VIDEO_SECONDS, WIDE_MAX, TOOL_MAX, namerFor, nameNote, titlesOut, wordsOut, takeSuggestion, titleOnNewFile, PHOTO_ENDS, PHOTO_MAX, photoOut, PICTURE_ENDS, VIDEO_ENDS, backdropKind, oneSpaced, backdropPlaces, menuPlaces, backdropsOut, backdropNow, nameShownLine, takesName,
      SV_WORDS, svText, svKey, posOf, svPos, svScreen, savedView, savedExtras, iconOf };
  })();
  // ---- the owner's page (CL-368): the plain helpers of its private pieces, touching no page (Node loads them too)
  const K2 = (function () {
    const str = L.str;
    // the settings boxes this page shows, by how a box's words become the saved value
    const KINDS = { user_name: 'text', user_units: 'text', user_languages: 'langs', user_address: 'text',
      extra_wake_words: 'list', name_spellings: 'list', obsidian_inbox_path: 'text', timezone: 'text', utility_alerts_url: 'text',
      whatsapp_enabled: 'bool', whatsapp_briefing_number: 'text', voice_engine: 'text', elevenlabs_voice_id: 'text',
      google_calendar_id: 'text', ai_service: 'text', assistant_name: 'name' };
    // a saved value as the words its box starts with: a list is joined with commas; anything else odd is ''
    const shown = v => (Array.isArray(v) ? v.filter(x => typeof x === 'string').join(', ') : typeof v === 'boolean' ? v
      : typeof v === 'string' ? v : '');
    const words = t => String(t == null ? '' : t).split(',').map(x => x.trim()).filter(Boolean);
    // a box's words as the value the Save takes; for Languages, a text when the saved one is a text
    function valueOf(name, now, saved) {
      const kind = KINDS[name];
      if (kind === 'bool') return !!now;
      if (kind === 'list') return words(now);
      if (kind === 'langs') return typeof saved === 'string' ? words(now).join(', ') : words(now);
      return String(now == null ? '' : now).trim();
    }
    // only the boxes whose words differ from what they started with (R-PRV-48: only what the owner changed)
    function changedSettings(base, now, saved) {
      const out = {};
      Object.keys(KINDS).forEach(name => {
        if (!(name in now)) return;
        const a = base[name], b = now[name];
        if (KINDS[name] === 'name' && !String(b == null ? '' : b).trim()) return; // an emptied name box keeps the name (fix 9)
        const same = typeof b === 'boolean' ? a === b : String(a == null ? '' : a).trim() === String(b == null ? '' : b).trim();
        if (!same) out[name] = valueOf(name, b, (saved || {})[name]);
      });
      return out;
    }
    // what a Save sent that had no answer, or that kept only a part, may be stored: what the person set back since is sent
    // too, as it stands now (row 110). sent: what those Saves sent; back(key): the value now, undefined: it cannot be sent
    function sentAgain(out, sent, back) {
      Object.keys(sent || {}).forEach(k => { const v = k in out ? undefined : back(k); if (v !== undefined) out[k] = v; });
      return out;
    }
    // the files sent to this page, {"place-light": name}, as the Save's picks {place: {light: "new"}}
    function picksOut(up) {
      const out = {};
      Object.keys(up || {}).forEach(k => {
        const m = /^([a-z]{2,20})-(day|night)$/.exec(k);
        if (m && str(up[k])) (out[m[1]] = out[m[1]] || {})[m[2]] = 'new';
      });
      return out;
    }
    // only the "Name shown over" names typed differently from the saved ones ("" clears a saved name)
    function titlesOut(base, now) {
      const out = {};
      Object.keys(now || {}).forEach(p => {
        const b = String((base || {})[p] || '').trim(), n = String(now[p] || '').trim();
        if (b !== n) out[p] = n;
      });
      return out;
    }
    // the ticks that differ from what they started with, as {id: true or false} (R-PRV-98)
    function ticksOut(base, now) {
      const out = {};
      Object.keys(now || {}).forEach(id => { if (!!now[id] !== !!(base || {})[id]) out[id] = !!now[id]; });
      return out;
    }
    // the typed keys only; an empty box keeps the owner's saved key
    function keysOut(typed) {
      const out = {};
      Object.keys(typed || {}).forEach(k => { const v = String(typed[k] || '').trim(); if (v) out[k] = v; });
      return out;
    }
    // subs: the "Line under it" words typed differently from the saved ones (CL-372, R-PRV-66);
    // words: the small words under the nodes typed differently from the ones shown (R-PRV-71)
    // menus: the side menu's second lines typed differently from the saved ones (screenshot fix 7)
    function finishBody(settings, picks, titles, keys, voice, subs, words, menus) {
      const body = { choices: { settings, backdrops: picks, titles, subs: subs || {}, words: words || {}, menus: menus || {} }, keys };
      if (voice && voice.sample_b64) body.voice = { sample_b64: voice.sample_b64, words: voice.words || '' };
      return body;
    }
    const nothing = b => !Object.keys(b.choices.settings).length && !Object.keys(b.choices.backdrops).length &&
      !Object.keys(b.choices.titles).length && !Object.keys(b.choices.subs || {}).length && !Object.keys(b.choices.words || {}).length &&
      !Object.keys(b.choices.menus || {}).length && !Object.keys(b.keys).length && !b.voice && !b.choices.app_icon && // R-INS-88: a changed icon pick
      !Object.keys(b.choices.city_record || {}).length &&
      !Object.keys(b.choices.node_ticks || {}).length && !Object.keys(b.choices.tool_ticks || {}).length;
    // the line under the calendar box (screenshot fix 1): what is saved, told yes or no only, and what happens then
    function calendarLine(name, cal, id, words) {
      cal = cal || {};
      const have = [cal.address ? 'secret address' : '', cal.key_file ? 'key file' : ''].filter(Boolean);
      const saved = have.length ? 'Saved: ' + have.join(' and ') + '.' : 'Nothing is saved for the calendar yet.';
      const then = !cal.key_file ? 'Adding events needs the Google key file (its box is above).'
        : String(id == null ? '' : id).trim() ? name + ' adds events to this calendar.'
          : cal.address && words && words.calendar_left_empty ? words.calendar_left_empty.replace('{name}', name)
            : 'Type the calendar id here to add events.';
      return saved + ' ' + then;
    }
    return { KINDS, shown, words, valueOf, changedSettings, sentAgain, picksOut, titlesOut, ticksOut, keysOut, finishBody, nothing, calendarLine };
  })();
  // ---- "Films and local news" (the catalog's city_record block): the rules of page-city.js, touching no page. The server
  // checks every change again (city_record.py); these let the page show what will hold before Save.
  // info: the block as the server told it. now: what the controls hold, {id, kind, translate, from, to}.
  const CR = (function () {
    const str = L.str, list = L.list;
    const GONE = '{gone}', EARLIER = '{earlier}'; // entries no record can hold: a saved record that cannot be used, an older typed word
    const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

    // ---- the records
    const good = r => !!r && !r.problem;
    const byId = (info, id) => list(info.records).find(r => good(r) && r.id === id) || null;
    // a site as the server names it (cinema_record.site_host); '' for an odd address
    function host(address) {
      const text = str(address).trim();
      if (/[\\\s\x00-\x1f\x7f]/.test(text)) return '';
      try { const u = new URL(text); return u.username || u.password ? '' : u.hostname.toLowerCase().replace(/^www\./, ''); } catch (_) { return ''; }
    }
    // the record for a site, by the rule of city_records.for_page: a good own one; else a shipped one, but none while any own one
    // is broken (it may be the one that was meant)
    function onHost(records, site) {
      const on = list(records).filter(r => good(r) && !!site && r.host === site), mine = on.find(r => r.own);
      return mine || (list(records).some(r => r.own && !good(r)) ? null : on[0] || null);
    }
    // the record in use: the chosen one; else the one for the cinema address picked now; else the one the app uses already.
    // mine: the saved showings are for it, as it is the record they were saved with, or that one picked by hand now
    function inUse(info, now, address) {
      const sv = info.saved, site = address ? onHost(info.records, host(address)) : byId(info, info.in_use);
      const record = now.id ? byId(info, now.id) : site;
      const before = sv.id || sv.id_odd ? [byId(info, sv.id)] : [byId(info, info.in_use), site];
      return { record, byId: !!now.id, mine: !moved(info, now) || (!!record && before.includes(record)) };
    }
    const moved = (info, now) => now.id !== GONE && (info.saved.id_odd === true || now.id !== str(info.saved.id));
    const folded = t => str(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
    // only words and a button: the record for the cinema's site, else the one of the person's city
    function suggest(info, address, place) {
      const all = list(info.records).filter(good), site = address ? host(address) : str(info.cinema_host), at = folded(place);
      return (site && all.find(r => r.host === site)) || (at && all.find(r => folded(r.city) === at)) || null;
    }
    // a record's name in the list; two with one name carry their ids too
    const title = (info, r) => str(r.name) + (list(info.records).filter(x => x.name === r.name).length > 1 ? ', ' + r.id : '') + (r.own ? ' (your own)' : '');

    // ---- what the controls hold. kind: null is untouched, '' is the usual showings, else the site's word. from, to: null is a
    // saved one that is no clock time and that nobody touched; its box is blank
    function restored(info, sent) { // what is saved, and over it an unfinished choice, as it was sent (a null is "the usual")
      const sv = info.saved, s = sent && typeof sent === 'object' ? sent : {};
      const now = { id: byId(info, sv.id) ? sv.id : sv.id || sv.id_odd ? GONE : '', kind: null, translate: sv.translate !== false,
        from: sv.from_bad ? null : str(sv.from), to: sv.to_bad ? null : str(sv.to) };
      const known = !has(s, 'id') || s.id === null || !!byId(info, s.id); // else the record is gone, and the showings meant for it
      if (known && has(s, 'id')) now.id = str(s.id);
      if (known && has(s, 'filter')) now.kind = str(s.filter);
      else if (known && s.id && moved(info, now)) now.kind = ''; // change sends an id alone only with its usual showings
      if (has(s, 'translate')) now.translate = s.translate !== false;
      ['from', 'to'].forEach(k => { if (has(s, k)) now[k] = str(s[k]).slice(0, 5); });
      return now;
    }
    // another record starts with its own showings; back at the saved one, the saved ones show again. The record in use already,
    // picked by hand, keeps the showings the list shows
    function pick(info, now, id, address) {
      if (id === now.id) return;
      const was = inUse(info, now, address), s = showings(info, now, was);
      now.id = id;
      const same = !!was.record && inUse(info, now, address).record === was.record;
      now.kind = !same || s.left ? null : s.held === EARLIER ? '' : s.held;
    }
    // fresh: the block read again after a Save that failed, as some of it may be saved. What the person changed stays, the rest
    // follows what is saved now
    function reread(info, now, fresh) {
      const was = restored(info, null), is = restored(fresh, null);
      if (now.id && now.id !== GONE && !byId(fresh, now.id)) Object.assign(now, { id: was.id, kind: null }); // the record picked was taken away meanwhile
      Object.keys(is).forEach(k => { if (now[k] === was[k]) now[k] = is[k]; });
    }

    // ---- the showings of the record in use: all of them, the usual one, the one that will hold
    const kindOf = (record, word) => list(record.kinds).find(k => k[0].toLowerCase() === str(word).toLowerCase()) || null;
    function showings(info, now, use) { // saved: the saved kind as this record writes it; '' when none is saved or it has no such kind
      const r = use.record; if (!r) return { list: [], usual: '', held: '', left: true, saved: '' };
      const shown = word => (word === null ? EARLIER : word); // null: an older typed word that is no kind
      const usual = shown(use.byId ? r.usual : r.usual_by_site);
      const byHand = use.byId && use.mine && moved(info, now); // in use already, by its site: untouched, its list stays as it was
      const left = now.kind === null || (now.kind !== '' && !kindOf(r, now.kind)); // untouched, or a kind of another site
      const saved = (kindOf(r, use.mine ? info.saved.filter : '') || [''])[0];
      const held = left ? saved || (byHand ? shown(r.usual_by_site) : usual) : (kindOf(r, now.kind) || [usual])[0];
      return { list: list(r.kinds).concat(usual === EARLIER ? [[EARLIER, 'As set earlier']] : []), usual, held, left, saved };
    }
    // the saved kind as the record in use writes it, when the list shows just that one; '' when not. A new record may have it too
    function stays(info, now, use) {
      const kind = use.record && kindOf(use.record, info.saved.filter);
      return kind && kind[0] === showings(info, now, use).held ? kind[0] : '';
    }
    // a kind picked from the list: back on the saved one is no change, and the usual one stays the usual one
    function pickKind(info, now, use, word) {
      const s = showings(info, now, use);
      now.kind = word === s.saved ? null : word === s.usual ? '' : word;
    }
    // showings saved earlier that the record in use does not have
    const misfit = (info, now, s) => s.left && !s.saved && !moved(info, now) && (info.saved.filter_odd === true || !!info.saved.filter);

    // ---- the person's language, as util/city_choice.py judges it. said: null when the saved ones stay, else {text, asText}:
    // a list's entries are parted by commas only, a saved text at "and", "or", / and ; too
    const TEXT_PARTS = /,|\/|;|(?<![\p{L}\p{N}_])(?:and|or)(?![\p{L}\p{N}_])/iu;
    function ownLanguage(record, said) {
      if (!record || !said) return !!record && record.own_now === true;
      const first = str(said.text).split(said.asText ? TEXT_PARTS : ',').map(x => x.trim()).find(Boolean) || '';
      const word = first.replace(/\s+/g, ' ').normalize('NFC').toLowerCase(), code = /^([a-z]{2})[-_](?:[a-z]{2}|[0-9]{3})$/.exec(word);
      return list(record.own_words).includes(code ? code[1] : word);
    }

    // the tick for translating. With no record in use a pick is not sent, so it shows what is saved, which the cinema cards go by
    const ticked = (info, now, use, own) => (use.record ? now.translate && !own : info.saved.translate !== false);

    // ---- the times: "HH:MM", '' for a blank one, null for what is no clock time
    function clock(value) {
      const text = str(value).normalize('NFKC').trim(), m = /^(\d{1,2}):?(\d{2})$/.exec(text); // 1830 is 18:30. NFKC: wide digits are digits too
      if (!text) return '';
      return m && +m[1] < 24 && +m[2] < 60 ? m[1].padStart(2, '0') + ':' + m[2] : null;
    }
    function windowProblem(from, to) { // the words, and the box they are about
      const a = clock(from), b = clock(to), bad = a === null ? ['start', 'from'] : b === null ? ['end', 'to'] : null;
      if (bad) return { words: 'The ' + bad[0] + ' time must be a 24-hour clock time such as 18:30, or blank.', box: bad[1] };
      if (a && b && b <= a) return { words: 'The end time must be later than the start time, on the same day.', box: 'to' };
      return { words: '', box: '' };
    }
    // times saved earlier are never a reason to stop: only a change is judged
    const problem = (now, out) => (has(out, 'from') || has(out, 'to') ? windowProblem(now.from, now.to) : windowProblem('', ''));
    function savedTimes(sv) { // what the page says about times saved earlier that cannot be used
      if ((sv.from_bad && !sv.to) || (sv.to_bad && !sv.from) || windowProblem(sv.from, sv.to).words) return 'The times saved earlier cannot be used, so there is no time limit until you set new ones.';
      const bad = sv.from_bad ? 'start' : sv.to_bad ? 'end' : '', other = bad === 'start' ? 'end' : 'start';
      return bad && `The ${bad} time saved earlier cannot be used, so only the ${other} time counts until you set a new ${bad} time.`;
    }

    // ---- what Save sends: only what differs from what is saved (null: back to the usual), and nothing for a greyed control
    function change(info, now, use, own) {
      const sv = info.saved, out = {}, s = showings(info, now, use), other = moved(info, now);
      const put = (name, want, saved) => { if (want !== saved) out[name] = want === '' ? null : want; };
      if (now.id !== GONE) put('id', now.id, sv.id_odd ? null : str(sv.id));
      if (other) { // with a new id the server drops saved showings that are not sent: the ones that stay go along, and a null when the usual ones are picked over them
        const kind = stays(info, now, use) || (s.held === s.usual ? '' : s.held);
        if (kind || (!s.left && s.saved)) out.filter = kind || null;
      } else if (!s.left) put('filter', s.held === s.usual ? null : s.held, sv.filter_odd ? '' : sv.filter || null); // '': a saved one the page is not told
      const kept = typeof sv.translate === 'boolean' ? sv.translate : null;
      if (use.record && !own) put('translate', !now.translate ? false : kept === false ? null : kept, kept);
      if (use.record) ['from', 'to'].filter(k => now[k] !== null).forEach(k => { // a bad saved one goes once its box was touched, blank or not
        const time = clock(now[k]); put(k, time === null ? str(now[k]).trim() : time, sv[k + '_bad'] ? null : str(sv[k]));
      });
      return out;
    }
    // the saved showings that this Save takes away, as the record changes; '' when none go
    function dropped(info, now, use, out) {
      const sv = info.saved, had = byId(info, sv.id || info.in_use);
      if (!has(out, 'id') || !(sv.filter || sv.filter_odd) || showings(info, now, use).saved || stays(info, now, use)) return '';
      const kind = (had && kindOf(had, sv.filter)) || list(info.records).map(r => kindOf(r, sv.filter)).find(Boolean);
      return 'When you save, your earlier choice of showings' + (kind ? ' (' + kind[1] + ')' : '') + ' will be removed.';
    }
    // what the person changed and Save leaves out, why, and what to do; '' when nothing is left out.
    // kept: what was saved earlier for it stays, and its control is marked Saved (crMarks); lost: the others. after: for the
    // last page, once the Save is done; it has no Change button
    function leftOut(info, now, use, address, after) {
      const sv = info.saved, lost = [], kept = [], put = (stay, word) => (stay ? kept : lost).push(word);
      const kind = now.kind !== null && (now.kind !== str(sv.filter) || sv.filter_odd) && showings(info, now, use).left;
      if (use.record) return kind ? (after ? 'Not' : 'Will not be') + " saved, because this cinema's city record has no such kind: the showings." : '';
      const goes = dropped(info, now, use, change(info, now, use, false)); // the saved showings go with this Save: not said to stay
      if (kind) put((sv.filter || sv.filter_odd) && !goes, 'showings');
      const times = ['from', 'to'].filter(k => clock(now[k]) !== str(sv[k]) || (sv[k + '_bad'] && now[k] !== null));
      if (times.length) put(times.every(k => sv[k + '_bad'] && !now[k]), 'times'); // a bad one cleared stays saved
      if (now.translate !== (sv.translate !== false)) put(typeof sv.translate === 'boolean', 'translation');
      if (!lost.length && !kept.length) return '';
      const site = address ? host(address) : str(info.cinema_host), them = words => (words.join() === 'translation' ? 'it' : 'them');
      return (lost.length ? 'Not saved: your ' + L.andList(lost, 'and') + '. ' : '') +
        (kept.length ? 'Not changed: your ' + L.andList(kept, 'and') + '. What you saved earlier' + (goes ? ' for ' + them(kept) : '') + ' stays saved. ' : '') +
        (now.id === GONE ? 'The city record saved earlier cannot be used.' // one is picked, so it is not said that none is
          : 'No city record is picked' + (site ? ' for this cinema' : '') + '.') + // true as well when one is there, or offered (suggest)
        ' To ' + (!lost.length ? 'change ' + them(kept) : 'keep ' + (kept.length ? 'your changes' : them(lost))) + (after ? ', open Settings again' : ', press Change') + ' and pick a city record.';
    }
    // the summary's warnings, under its lines
    const warnings = (info, now, use, out, address) => [dropped(info, now, use, out), leftOut(info, now, use, address)].filter(Boolean);

    // after a Save that failed, the part of what was sent that this Save did save. info: the block before it, fresh: the block after
    // it. What was saved before already is no part of it (kept showings go along with an id), nor a record that is unusable by now
    function nowSaved(info, fresh, sent) {
      const plain = v => (v === '' || v === undefined ? null : v);
      const holds = (b, k) => !b.saved[k + '_odd'] && !b.saved[k + '_bad'] && plain(b.saved[k]) === plain(sent[k]);
      return Object.fromEntries(Object.entries(sent).filter(([k, v]) => holds(fresh, k) && !holds(info, k) && (k !== 'id' || !v || byId(fresh, v))));
    }

    // the summary's lines: what changes. sent: all that was sent, when out is only the part of it that is saved: showings sent and
    // not in that part have no line
    function lines(info, now, use, out, sent = out) {
      const l = [], s = showings(info, now, use), from = clock(now.from), to = clock(now.to);
      if (has(out, 'id')) l.push('City record: ' + (out.id ? title(info, byId(info, out.id)) : 'not chosen'));
      if (use.record && (has(out, 'filter') || (has(out, 'id') && !has(sent, 'filter')))) l.push('Showings: ' + s.list.find(k => k[0] === s.held)[1]);
      if (has(out, 'translate')) l.push('Translate the films: ' + (out.translate === false ? 'no' : 'yes'));
      if (has(out, 'from') || has(out, 'to')) l.push('Times: ' + (from && to ? 'from ' + from + ' to ' + to : from ? 'from ' + from : to ? 'until ' + to : 'any time'));
      return l;
    }
    return { GONE, host, inUse, suggest, title, restored, pick, reread, moved, showings, pickKind, misfit, ownLanguage, ticked, clock, windowProblem, problem, savedTimes, change, dropped, leftOut, warnings, nowSaved, lines };
  })();
  if (typeof document === 'undefined' && typeof module !== 'undefined' && module.exports) module.exports = Object.assign({ K2, CR }, L);
