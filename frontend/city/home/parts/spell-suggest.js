// Spelling suggestions on right-click in the two one-line text boxes: the control bar's #text-input and the WhatsApp reply
// box #wa-reply-input. The browser underlines a misspelled word there, but the window the page runs in shows no suggestions
// on right-click, so the page offers its own: right-click a misspelled word and a small menu lists up to six likely words
// (click one to put it in place of that word), then Cut, Copy, Paste, Select all and "Add to dictionary". A word spelled
// right, or a click on no word, gets the browser's own menu as before. English (en_US) only: a Spanish word is flagged too,
// and "Add to dictionary" takes it off the list for good (kept in this browser's localStorage).
// The dictionary and the search for suggestions live in spell-worker.js, a background worker started the first time either
// box is used, so nothing here can freeze the page. If the worker cannot start or the dictionary cannot load, this file
// steps aside and the browser's own menu is always shown. Uses must()
// and onResize() from core.js. Classic deferred script in the shared global scope: no module, no IIFE (CLAUDE.md).

const SPELL_INPUTS = [must('text-input'), must('wa-reply-input')];
const SPELL_STORE_KEY = 'spellUserWords'; // localStorage: the words he added, lower case, as a JSON list
const SPELL_LOAD_TIMEOUT_MS = 20000; // a dictionary not ready by then counts as failed
const SPELL_MAX_WORDS_PER_CHECK = 200;
const SPELL_POINTER_MS = 2500; // a right-button press this recent means the menu came from the mouse, not the keyboard
// The worker sits next to this file; worked out now, while this script is the one running.
const SPELL_WORKER_URL =
    document.currentScript && document.currentScript.src
        ? new URL('spell-worker.js', document.currentScript.src).href
        : '/city/home/parts/spell-worker.js';
// One word: letters (any alphabet), digits, underscore and apostrophes. Digits or underscore inside mean "not a word".
const SPELL_WORD_CHAR = /[\p{L}\p{M}\p{N}_'’]/u;

let spellWorker = null;
let spellState = 'idle'; // idle -> loading -> ready | failed
let spellLoadTimer = 0;
const spellResults = new Map(); // word as typed -> { ok, sugg } (sugg null until the worker has the suggestions)
const spellUserWords = spellReadUserWords();
let spellMenu = null; // the open menu: { el, input, word, start, end, selStart, selEnd, items, active }
let spellLastPress = null; // { input, x, y, t } of the last right-button press in one of the two boxes
const spellCheckTimers = new Map(); // input -> debounce timer
let spellCanvasCtx = null;
let spellToastTimer = 0;

function spellReadUserWords() {
    try {
        const raw = localStorage.getItem(SPELL_STORE_KEY);
        const list = raw ? JSON.parse(raw) : [];
        return new Set(Array.isArray(list) ? list.filter(w => typeof w === 'string') : []);
    } catch (e) {
        return new Set();
    }
}

function spellSaveUserWords() {
    try {
        localStorage.setItem(SPELL_STORE_KEY, JSON.stringify([...spellUserWords].sort()));
    } catch (e) {
        /* storage blocked or full: the word still counts until the page reloads */
    }
}

// ---- The worker: started once, on first use -------------------------------------------------------------------------

function spellStart() {
    if (spellState !== 'idle') return;
    spellState = 'loading';
    try {
        spellWorker = new Worker(SPELL_WORKER_URL);
    } catch (e) {
        spellFail('worker blocked: ' + (e && e.message));
        return;
    }
    spellWorker.onmessage = spellOnMessage;
    spellWorker.onerror = ev => {
        if (ev && ev.preventDefault) ev.preventDefault();
        spellFail('worker error: ' + ((ev && ev.message) || 'could not load'));
    };
    spellLoadTimer = setTimeout(() => {
        if (spellState === 'loading') spellFail('dictionary took too long to load');
    }, SPELL_LOAD_TIMEOUT_MS);
}

function spellFail(reason) {
    if (spellState === 'failed') return;
    spellState = 'failed';
    clearTimeout(spellLoadTimer);
    console.warn('Spelling suggestions are off: ' + reason + '. The browser menu is used instead.');
    try {
        if (spellWorker) spellWorker.terminate();
    } catch (e) {
        /* already gone */
    }
    spellWorker = null;
    if (spellMenu) spellRender();
}

function spellOnMessage(ev) {
    try {
        const m = ev.data || {};
        if (m.type === 'ready') {
            spellState = 'ready';
            clearTimeout(spellLoadTimer);
        } else if (m.type === 'failed') {
            spellFail(m.reason || 'dictionary did not load');
        } else if (m.type === 'result' && typeof m.word === 'string') {
            if (spellResults.size > 3000) spellResults.clear();
            spellResults.set(m.word, { ok: !!m.ok, sugg: Array.isArray(m.sugg) ? m.sugg : null });
            if (spellMenu && spellMenu.word === m.word) spellRender();
        }
    } catch (e) {
        /* a bad message is ignored */
    }
}

function spellPost(msg) {
    if (!spellWorker || spellState === 'failed') return;
    try {
        spellWorker.postMessage(msg);
    } catch (e) {
        spellFail('worker unreachable');
    }
}

// ---- Words -----------------------------------------------------------------------------------------------------------

// The word that covers character `index` of `text`: { word, start, end } (apostrophes inside a word belong to it, the
// ones around it do not), or null when that character is not part of a word.
function spellWordAt(text, index) {
    if (index < 0 || index >= text.length || !SPELL_WORD_CHAR.test(text[index])) return null;
    let start = index;
    let end = index + 1;
    while (start > 0 && SPELL_WORD_CHAR.test(text[start - 1])) start--;
    while (end < text.length && SPELL_WORD_CHAR.test(text[end])) end++;
    while (start < end && /['’]/.test(text[start])) start++;
    while (end > start && /['’]/.test(text[end - 1])) end--;
    if (start >= end) return null;
    return { word: text.slice(start, end), start, end };
}

// Whether a word is one to check at all. Skipped: single letters, anything with a digit or underscore, short ALL-CAPS
// (USA, NASA), names written with a capital inside (WhatsApp, iPhone), web addresses and emails, and his own words.
function spellWorthChecking(text, w) {
    const word = w.word;
    if (word.length < 2 || /[\p{N}_]/u.test(word)) return false;
    const letters = word.replace(/[^\p{L}]/gu, '');
    if (letters.length < 2) return false;
    const upper = letters === letters.toUpperCase() && letters !== letters.toLowerCase();
    if (upper && letters.length <= 5) return false;
    if (!upper && /\p{Lu}/u.test(letters.slice(1))) return false;
    let a = w.start;
    let b = w.end;
    while (a > 0 && !/\s/.test(text[a - 1])) a--;
    while (b < text.length && !/\s/.test(text[b])) b++;
    const chunk = text.slice(a, b);
    if (/@|:\/\/|^www\.|\.\p{L}{2,}/iu.test(chunk)) return false;
    if (spellUserWords.has(word.toLowerCase().replace(/’/g, "'"))) return false;
    return true;
}

// Every word in the box worth checking (stops after SPELL_MAX_WORDS_PER_CHECK).
function spellWordsIn(text) {
    const out = [];
    for (let i = 0; i < text.length && out.length < SPELL_MAX_WORDS_PER_CHECK;) {
        const w = spellWordAt(text, i);
        if (!w) {
            i++;
            continue;
        }
        if (spellWorthChecking(text, w)) out.push(w.word);
        i = Math.max(w.end, i + 1);
        while (i < text.length && SPELL_WORD_CHAR.test(text[i])) i++;
    }
    return out;
}

// Looks the box's words up ahead of time, so a right-click usually finds its answer already waiting.
function spellQueueCheck(input) {
    spellStart();
    if (spellState === 'failed') return;
    const words = spellWordsIn(input.value).filter(w => !spellResults.has(w));
    if (words.length) spellPost({ type: 'check', words: [...new Set(words)] });
}

// ---- Where the pointer is in the text ----------------------------------------------------------------------------

function spellFontOf(cs) {
    return cs.font || [cs.fontStyle, cs.fontVariant, cs.fontWeight, cs.fontSize + '/' + cs.lineHeight, cs.fontFamily].join(' ');
}

// Width in CSS pixels of text[0..n) as the box draws it (same font, same letter spacing).
function spellMeasurer(input) {
    if (!spellCanvasCtx) spellCanvasCtx = document.createElement('canvas').getContext('2d');
    const ctx = spellCanvasCtx;
    const cs = getComputedStyle(input);
    ctx.font = spellFontOf(cs);
    const ls = parseFloat(cs.letterSpacing) || 0;
    const text = input.value;
    return {
        cs,
        width: n => ctx.measureText(text.slice(0, n)).width + ls * n
    };
}

// The left edge of the text inside the box, in viewport pixels (the box scrolls sideways when the text is long).
function spellTextLeft(input, cs) {
    const rect = input.getBoundingClientRect();
    return (
        rect.left +
        (parseFloat(cs.borderLeftWidth) || 0) +
        (parseFloat(cs.paddingLeft) || 0) +
        (parseFloat(cs.textIndent) || 0) -
        input.scrollLeft
    );
}

// The index of the character under viewport x, or -1 when x is before the text or past its end.
function spellIndexAtX(input, clientX) {
    const text = input.value;
    if (!text) return -1;
    const m = spellMeasurer(input);
    if (m.cs.direction === 'rtl') return -1;
    const x = clientX - spellTextLeft(input, m.cs);
    if (x < 0 || x >= m.width(text.length)) return -1;
    let lo = 0;
    let hi = text.length - 1; // the answer: the first i whose right edge, width(i + 1), is past x
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (m.width(mid + 1) > x) hi = mid;
        else lo = mid + 1;
    }
    return lo;
}

// Viewport x of the caret position `index` (for a menu opened from the keyboard).
function spellXOfIndex(input, index) {
    const m = spellMeasurer(input);
    const rect = input.getBoundingClientRect();
    const x = spellTextLeft(input, m.cs) + m.width(index);
    return Math.min(Math.max(x, rect.left), rect.right);
}

// ---- The menu ------------------------------------------------------------------------------------------------------

function spellInjectStyle() {
    if (document.getElementById('spell-style')) return;
    const st = document.createElement('style');
    st.id = 'spell-style';
    st.textContent = `
#spell-menu, #spell-toast {
    position: fixed;
    z-index: 9999;
    box-sizing: border-box;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.1) 0, rgba(255, 255, 255, 0) 26px), rgba(12, 16, 24, 0.94);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 14px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.34);
    font: 13px/1.4 var(--font);
    color: var(--ink);
}
#spell-menu {
    min-width: 190px;
    max-width: 340px;
    padding: 6px;
    outline: none;
    user-select: none;
}
#spell-menu .spell-item {
    display: flex;
    justify-content: space-between;
    gap: 18px;
    padding: 6px 10px;
    border-radius: 8px;
    cursor: default;
    white-space: nowrap;
}
#spell-menu .spell-label {
    overflow: hidden;
    text-overflow: ellipsis;
}
#spell-menu .spell-key {
    color: rgba(243, 245, 248, 0.72);
}
#spell-menu .spell-sugg {
    font-weight: 600;
}
#spell-menu .spell-note {
    color: rgba(243, 245, 248, 0.72);
    font-style: italic;
}
#spell-menu .spell-item.spell-active {
    background: rgba(255, 255, 255, 0.12);
}
#spell-menu .spell-item[aria-disabled='true'] {
    color: rgba(243, 245, 248, 0.38);
}
#spell-menu .spell-item[aria-disabled='true'] .spell-key {
    color: inherit;
}
#spell-menu .spell-item[aria-disabled='true'].spell-active {
    background: none;
}
#spell-menu .spell-sep {
    height: 1px;
    margin: 6px 10px;
    background: var(--edge);
}
#spell-toast {
    padding: 8px 14px;
    pointer-events: none;
}`;
    document.head.appendChild(st);
}

// The menu's rows for the word it was opened on, from what the worker has said so far.
function spellItems() {
    const s = spellMenu;
    const res = spellResults.get(s.word);
    const items = [];
    if (spellState === 'failed') {
        items.push({ note: 'Spell check unavailable' });
    } else if (!res || (!res.ok && !res.sugg)) {
        items.push({ note: 'checking…' });
    } else if (res.ok) {
        items.push({ note: 'Spelled correctly' });
    } else if (!res.sugg.length) {
        items.push({ note: 'No suggestions' });
    } else {
        for (const sug of res.sugg) items.push({ label: sug, sugg: true, act: () => spellReplace(sug) });
    }
    if (spellState !== 'failed' && !(res && res.ok)) items.push({ label: `Add “${s.word}” to dictionary`, act: spellAddWord });
    items.push({ sep: true });
    const hasSel = s.selEnd > s.selStart;
    items.push({ label: 'Cut', key: 'Ctrl+X', disabled: !hasSel || s.input.readOnly, act: () => spellClipboard('cut') });
    items.push({ label: 'Copy', key: 'Ctrl+C', disabled: !hasSel, act: () => spellClipboard('copy') });
    items.push({ label: 'Paste', key: 'Ctrl+V', disabled: s.input.readOnly, act: spellPaste });
    items.push({ label: 'Select all', key: 'Ctrl+A', disabled: !s.input.value, act: spellSelectAll });
    return items;
}

// (Re)draws the open menu's rows, keeping the highlighted row where it was when it is still there.
function spellRender() {
    const s = spellMenu;
    if (!s) return;
    const prevLabel = s.active >= 0 && s.items[s.active] ? s.items[s.active].label : null;
    s.items = spellItems();
    s.el.textContent = '';
    s.active = -1;
    s.items.forEach((it, i) => {
        if (it.sep) {
            const sep = document.createElement('div');
            sep.className = 'spell-sep';
            sep.setAttribute('role', 'separator');
            s.el.appendChild(sep);
            return;
        }
        const row = document.createElement('div');
        row.className = 'spell-item';
        row.id = 'spell-item-' + i;
        row.setAttribute('role', 'menuitem');
        const label = document.createElement('span');
        label.className = 'spell-label' + (it.sugg ? ' spell-sugg' : it.note ? ' spell-note' : '');
        label.textContent = it.label || it.note;
        row.appendChild(label);
        if (it.key) {
            const k = document.createElement('span');
            k.className = 'spell-key';
            k.textContent = it.key;
            row.appendChild(k);
        }
        if (it.note || it.disabled) row.setAttribute('aria-disabled', 'true');
        row.addEventListener('mousemove', () => spellSetActive(i));
        row.addEventListener('click', e => {
            e.preventDefault();
            spellActivate(i);
        });
        s.el.appendChild(row);
        if (prevLabel && it.label === prevLabel) s.active = i;
    });
    spellSetActive(s.active);
    spellPlace();
}

function spellEnabled(i) {
    const it = spellMenu && spellMenu.items[i];
    return !!(it && it.act && !it.disabled && !it.note && !it.sep);
}

function spellSetActive(i) {
    const s = spellMenu;
    if (!s) return;
    if (!spellEnabled(i)) i = -1;
    s.active = i;
    for (const row of s.el.querySelectorAll('.spell-item')) row.classList.toggle('spell-active', row.id === 'spell-item-' + i);
    // Focus stays in the text box (moving it would scroll a long line back to its start under the menu), so the box
    // carries aria-activedescendant for screen readers while the menu is open.
    if (i >= 0) s.input.setAttribute('aria-activedescendant', 'spell-item-' + i);
    else s.input.removeAttribute('aria-activedescendant');
}

function spellMove(dir) {
    const s = spellMenu;
    const n = s.items.length;
    let i = s.active;
    for (let step = 0; step < n; step++) {
        i = i < 0 ? (dir > 0 ? 0 : n - 1) : (i + dir + n) % n;
        if (spellEnabled(i)) {
            spellSetActive(i);
            return;
        }
    }
}

function spellActivate(i) {
    if (!spellEnabled(i)) return;
    const act = spellMenu.items[i].act;
    try {
        act();
    } catch (e) {
        console.warn('Spelling menu action failed:', e && e.message);
        spellClose(false);
    }
}

// Puts the menu at the pointer, kept on screen and clear of the text box so the word stays in view: below the box when
// there is room, otherwise above it (the usual case, the boxes sit at the bottom of the screen).
function spellPlace() {
    const s = spellMenu;
    if (!s) return;
    const w = s.el.offsetWidth;
    const h = s.el.offsetHeight;
    const box = s.input.getBoundingClientRect();
    let left = s.x;
    let top = Math.max(s.y, box.bottom + 2);
    if (left + w > window.innerWidth - 4) left = Math.max(4, window.innerWidth - w - 4);
    if (top + h > window.innerHeight - 4) top = Math.max(4, Math.min(s.y, box.top - 2) - h);
    s.el.style.left = left + 'px';
    s.el.style.top = top + 'px';
}

function spellOpen(input, w, x, y) {
    spellClose(false);
    spellInjectStyle();
    const el = document.createElement('div');
    el.id = 'spell-menu';
    el.setAttribute('role', 'menu');
    el.setAttribute('aria-label', 'Spelling suggestions for ' + w.word);
    spellMenu = {
        el,
        input,
        word: w.word,
        start: w.start,
        end: w.end,
        selStart: input.selectionStart || 0,
        selEnd: input.selectionEnd || 0,
        items: [],
        active: -1,
        x,
        y
    };
    el.addEventListener('mousedown', e => e.preventDefault()); // keeps focus (and the caret) in the text box
    el.addEventListener('contextmenu', e => e.preventDefault());
    document.body.appendChild(el);
    input.setAttribute('aria-controls', 'spell-menu');
    input.setAttribute('aria-expanded', 'true');
    spellRender();
    document.addEventListener('pointerdown', spellOnOutside, true);
    document.addEventListener('keydown', spellOnKey, true);
    window.addEventListener('scroll', spellOnScroll, true);
    window.addEventListener('wheel', spellOnScroll, { capture: true, passive: true });
    window.addEventListener('blur', spellOnBlur);
}

// Closes the menu. refocus: give the box its focus and selection back (Escape, or after an action).
function spellClose(refocus) {
    const s = spellMenu;
    if (!s) return;
    spellMenu = null;
    document.removeEventListener('pointerdown', spellOnOutside, true);
    document.removeEventListener('keydown', spellOnKey, true);
    window.removeEventListener('scroll', spellOnScroll, true);
    window.removeEventListener('wheel', spellOnScroll, { capture: true, passive: true });
    window.removeEventListener('blur', spellOnBlur);
    s.el.remove();
    s.input.removeAttribute('aria-activedescendant');
    s.input.removeAttribute('aria-controls');
    s.input.removeAttribute('aria-expanded');
    if (refocus) spellRefocus(s);
}

function spellRefocus(s) {
    try {
        s.input.focus({ preventScroll: true });
        s.input.setSelectionRange(s.selStart, s.selEnd);
    } catch (e) {
        /* the box was hidden meanwhile */
    }
}

function spellOnOutside(e) {
    if (spellMenu && !spellMenu.el.contains(e.target)) spellClose(false);
}

function spellOnScroll(e) {
    if (spellMenu && !(e.target instanceof Node && spellMenu.el.contains(e.target))) spellClose(false);
}

function spellOnBlur() {
    spellClose(false);
}

// The menu's keys, taken before the page sees them (Enter must not send the line): up/down/Home/End move, Enter picks,
// Escape closes. Tab or any other key closes the menu and goes on to the box as usual.
function spellOnKey(e) {
    const s = spellMenu;
    if (!s) return;
    let handled = true;
    if (e.key === 'ArrowDown') spellMove(1);
    else if (e.key === 'ArrowUp') spellMove(-1);
    else if (e.key === 'Home') {
        s.active = -1;
        spellMove(1);
    } else if (e.key === 'End') {
        s.active = -1;
        spellMove(-1);
    } else if (e.key === 'Enter') {
        if (s.active >= 0) spellActivate(s.active);
        else spellClose(true);
    } else if (e.key === 'Escape') spellClose(true);
    else {
        handled = false;
        if (!['Shift', 'Control', 'Alt', 'Meta', 'ContextMenu'].includes(e.key)) spellClose(false);
    }
    if (handled) {
        e.preventDefault();
        e.stopPropagation();
    }
}

// ---- What the rows do ----------------------------------------------------------------------------------------------

// Writes `text` over [start, end) of the box the way typing would: it can be undone with Ctrl+Z and the box hears an
// 'input' event. If the browser refuses the edit command, the text is set directly and the event is sent by hand.
function spellInsert(input, start, end, text) {
    input.focus({ preventScroll: true });
    input.setSelectionRange(start, end);
    const before = input.value;
    let done = false;
    try {
        done = document.execCommand('insertText', false, text);
    } catch (e) {
        done = false;
    }
    const expected = before.slice(0, start) + text + before.slice(end);
    if (!done || input.value !== expected) {
        input.value = expected;
        input.setSelectionRange(start + text.length, start + text.length);
        input.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertReplacementText', data: text }));
    }
}

// Finds the word again if the text moved while the menu was open; null when it is gone.
function spellFindWord(s) {
    const v = s.input.value;
    if (v.slice(s.start, s.end) === s.word) return [s.start, s.end];
    let best = null;
    for (let i = v.indexOf(s.word); i >= 0; i = v.indexOf(s.word, i + 1)) {
        const w = spellWordAt(v, i);
        if (w && w.start === i && w.end === i + s.word.length && (!best || Math.abs(i - s.start) < Math.abs(best[0] - s.start)))
            best = [i, w.end];
    }
    return best;
}

function spellReplace(sug) {
    const s = spellMenu;
    spellClose(false);
    const at = spellFindWord(s);
    if (!at) {
        spellRefocus(s);
        return;
    }
    spellInsert(s.input, at[0], at[1], sug);
}

function spellAddWord() {
    const s = spellMenu;
    spellUserWords.add(s.word.toLowerCase().replace(/’/g, "'"));
    spellSaveUserWords();
    spellClose(true);
}

function spellClipboard(kind) {
    const s = spellMenu;
    spellClose(true); // focus and selection back in the box, which is what cut and copy act on
    const text = s.input.value.slice(s.selStart, s.selEnd);
    let done = false;
    try {
        done = document.execCommand(kind);
    } catch (e) {
        done = false;
    }
    if (done) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(
            () => {
                if (kind === 'cut') spellInsert(s.input, s.selStart, s.selEnd, '');
            },
            () => spellToast(s.input, kind === 'cut' ? 'Cut blocked: press Ctrl+X' : 'Copy blocked: press Ctrl+C')
        );
    } else {
        spellToast(s.input, kind === 'cut' ? 'Cut blocked: press Ctrl+X' : 'Copy blocked: press Ctrl+C');
    }
}

function spellPaste() {
    const s = spellMenu;
    spellClose(true);
    const blocked = () => spellToast(s.input, 'Paste blocked: press Ctrl+V');
    if (!navigator.clipboard || !navigator.clipboard.readText) {
        blocked();
        return;
    }
    navigator.clipboard.readText().then(text => {
        if (!text) return;
        const flat = text.replace(/\r?\n/g, ' '); // a one-line box
        const a = Math.min(s.selStart, s.input.value.length);
        const b = Math.min(Math.max(s.selEnd, a), s.input.value.length);
        spellInsert(s.input, a, b, flat);
    }, blocked);
}

function spellSelectAll() {
    const s = spellMenu;
    spellClose(false);
    s.input.focus({ preventScroll: true });
    s.input.select();
}

// A short note just above the box, for a clipboard action the browser refused.
function spellToast(input, text) {
    try {
        spellInjectStyle();
        let t = document.getElementById('spell-toast');
        if (!t) {
            t = document.createElement('div');
            t.id = 'spell-toast';
            t.setAttribute('role', 'status');
            document.body.appendChild(t);
        }
        t.textContent = text;
        const r = input.getBoundingClientRect();
        t.style.left = Math.max(4, r.left) + 'px';
        t.style.top = Math.max(4, r.top - 34) + 'px';
        clearTimeout(spellToastTimer);
        spellToastTimer = setTimeout(() => t.remove(), 2500);
    } catch (e) {
        /* nothing to show it on */
    }
}

// ---- The right-click itself ------------------------------------------------------------------------------------------

function spellOnContextMenu(e) {
    try {
        const input = e.currentTarget;
        if (spellState === 'failed' || input.disabled) return;
        spellStart();
        if (spellState === 'failed') return;
        const p = spellLastPress;
        const fromMouse =
            p &&
            p.input === input &&
            performance.now() - p.t < SPELL_POINTER_MS &&
            Math.abs(p.x - e.clientX) < 12 &&
            Math.abs(p.y - e.clientY) < 12;
        const text = input.value;
        let w;
        let x;
        let y;
        if (fromMouse) {
            w = spellWordAt(text, spellIndexAtX(input, e.clientX));
            x = e.clientX;
            y = e.clientY;
        } else {
            // The menu key or Shift+F10: the word at the caret, menu just under it.
            const c = input.selectionStart || 0;
            w = spellWordAt(text, c) || spellWordAt(text, c - 1);
            const r = input.getBoundingClientRect();
            x = spellXOfIndex(input, c);
            y = r.bottom;
        }
        spellLastPress = null;
        if (!w || !spellWorthChecking(text, w)) return;
        const res = spellResults.get(w.word);
        if (res && res.ok) return; // spelled right: the browser's own menu
        e.preventDefault();
        if (!res || !res.sugg) spellPost({ type: 'urgent', word: w.word });
        spellOpen(input, w, x, y);
    } catch (err) {
        console.warn('Spelling menu skipped:', err && err.message); // the browser's own menu shows instead
    }
}

function spellOnPointerDown(e) {
    try {
        spellStart();
        if (e.button === 2) spellLastPress = { input: e.currentTarget, x: e.clientX, y: e.clientY, t: performance.now() };
        spellQueueCheck(e.currentTarget);
    } catch (err) {
        /* never in the way of a click */
    }
}

function spellOnInput(e) {
    const input = e.currentTarget;
    clearTimeout(spellCheckTimers.get(input));
    spellCheckTimers.set(
        input,
        setTimeout(() => {
            try {
                spellQueueCheck(input);
            } catch (err) {
                /* checked again on the next keystroke */
            }
        }, 200)
    );
}

function spellOnFocus(e) {
    try {
        spellQueueCheck(e.currentTarget);
    } catch (err) {
        /* checked again on the next keystroke */
    }
}

for (const input of SPELL_INPUTS) {
    input.addEventListener('contextmenu', spellOnContextMenu);
    input.addEventListener('pointerdown', spellOnPointerDown);
    input.addEventListener('input', spellOnInput);
    input.addEventListener('focus', spellOnFocus);
}
onResize(() => spellClose(false));
