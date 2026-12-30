// The spell checker's background worker, started by spell-suggest.js the first time one of the two text boxes is used.
// It loads Typo.js and the en_US Hunspell dictionary (vendor/spell/, fetched from this same origin) and answers
// "is this word spelled right, and if not, what are the likely words?". It runs off the page's thread, so loading the
// dictionary and building suggestions never freezes the 3D scene or typing. Its own global scope (a worker, not part
// of index.html); classic script, no module, no IIFE.
//
// Messages in:  { type: 'check', words: [...] }  words to look up; each answer comes back on its own
//               { type: 'urgent', word }           same, but jump the queue (a right-click is waiting on it)
// Messages out: { type: 'ready' } | { type: 'failed', reason } | { type: 'result', word, ok, sugg }
//               sugg is null for a word spelled right, otherwise up to SPELL_MAX_SUGG words, best first.

importScripts('vendor/spell/typo.js');

const SPELL_DICT_BASE = 'vendor/spell/en_US';
const SPELL_MAX_SUGG = 6;
const SPELL_MAX_WORD = 40; // longer "words" are not English words; they get no suggestions
const SPELL_MAX_ANSWER = 200; // longer still: not even looked up, and never cached
const SPELL_ED2_BUDGET_MS = 250; // the most time one word's two-edit search may take
const SPELL_LETTERS = "abcdefghijklmnopqrstuvwxyz'";
const SPELL_VOWELS = 'aeiouy';
// Keys next to each other on a US keyboard: swapping one for a neighbour is the cheapest kind of typo.
const SPELL_KEY_ROWS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];

let spellTypo = null;
let spellFailed = false;
const spellQueue = []; // words waiting for an answer, first one next
const spellQueued = new Set();
const spellCache = new Map(); // word -> { ok, sugg }
let spellBusy = false;

function spellKeyPos(ch) {
    for (let r = 0; r < SPELL_KEY_ROWS.length; r++) {
        const c = SPELL_KEY_ROWS[r].indexOf(ch);
        if (c >= 0) return [r, c + r * 0.5];
    }
    return null;
}

// How likely it is that someone meant `to` but typed `from`, as a cost: low = likely.
function spellReplaceCost(from, to) {
    if (SPELL_VOWELS.includes(from) && SPELL_VOWELS.includes(to)) return 0.6;
    const a = spellKeyPos(from);
    const b = spellKeyPos(to);
    if (a && b && Math.abs(a[0] - b[0]) <= 1 && Math.abs(a[1] - b[1]) <= 1) return 0.7;
    return 1;
}

// Every string one edit away from `w`, with the cost of that edit: delete, swap two neighbours, replace, insert.
// Doubling or undoubling a letter and adding an apostrophe ("dont" -> "don't") are the cheapest.
function spellEdits1(w, emit) {
    const n = w.length;
    for (let i = 0; i <= n; i++) {
        const head = w.slice(0, i);
        const tail = w.slice(i);
        if (tail) {
            const ch = tail[0];
            const doubled = (i > 0 && w[i - 1] === ch) || tail[1] === ch;
            emit(head + tail.slice(1), doubled ? 0.5 : ch === "'" ? 0.4 : 0.9);
            if (tail.length > 1 && tail[1] !== ch) emit(head + tail[1] + ch + tail.slice(2), 0.6);
            for (const r of SPELL_LETTERS) if (r !== ch) emit(head + r + tail.slice(1), r === "'" ? 1.2 : spellReplaceCost(ch, r));
        }
        for (const r of SPELL_LETTERS) {
            const doubled = (i > 0 && w[i - 1] === r) || tail[0] === r;
            emit(head + r + tail, r === "'" ? 0.3 : doubled ? 0.5 : 0.9);
        }
    }
}

// A candidate counts if the dictionary has it as typed (lower case) or as a capitalised name ("paris" -> "Paris").
// NOSUGGEST words (the dictionary's own list of slurs and the like) are never offered.
// The table lookup comes first because almost every candidate is not a word, and checkExact would also run the
// dictionary's number rules (21st, 10th) on each miss; candidates here are letters only, so those never apply.
function spellKnownForm(c) {
    if (!c || c[0] === "'" || c[c.length - 1] === "'") return null;
    const table = spellTypo.dictionaryTable;
    if (table.has(c) && spellTypo.checkExact(c)) return spellTypo.hasFlag(c, 'NOSUGGEST') ? null : c;
    const cap = c[0].toUpperCase() + c.slice(1);
    if (table.has(cap) && spellTypo.checkExact(cap)) return spellTypo.hasFlag(cap, 'NOSUGGEST') ? null : cap;
    return null;
}

// The likely words for a misspelled `word`, best first, written in the same case pattern as the word itself.
function spellSuggest(word) {
    const lower = word.toLowerCase();
    if (lower.length > SPELL_MAX_WORD) return [];
    const best = new Map(); // dictionary form -> lowest cost
    const add = (form, cost) => {
        const prev = best.get(form);
        if (prev === undefined || cost < prev) best.set(form, cost);
    };
    const first = new Map(); // every one-edit string -> its cost, known or not (the seeds for the two-edit search)
    spellEdits1(lower, (c, cost) => {
        const prev = first.get(c);
        if (prev === undefined || cost < prev) first.set(c, cost);
    });
    first.delete(lower);
    for (const [c, cost] of first) {
        const form = spellKnownForm(c);
        if (form) add(form, cost);
    }
    // Two edits away only when one edit found little, and never for long: a budget keeps one word from holding the queue.
    if (best.size < 4 && lower.length >= 3) {
        const t0 = Date.now();
        let n = 0;
        let stop = false;
        for (const [c1, cost1] of first) {
            if (stop) break;
            spellEdits1(c1, (c2, cost2) => {
                if (stop || c2 === lower) return;
                if ((++n & 4095) === 0 && Date.now() - t0 > SPELL_ED2_BUDGET_MS) stop = true;
                // The second edit is charged a little extra so a one-edit word always outranks an equal two-edit one.
                const cost = cost1 + cost2 + 0.2;
                const form = spellKnownForm(c2);
                if (form) add(form, cost);
            });
        }
    }
    const firstCh = lower[0];
    const scored = [];
    for (const [form, cost] of best) {
        let s = cost;
        if (form[0].toLowerCase() !== firstCh) s += 0.4; // people rarely get the first letter wrong
        if (form !== form.toLowerCase() && word === lower) s += 0.3; // a name, offered for a lower-case word
        if (form.includes("'") && !word.includes("'")) s += 0.2; // "Londo's" for "London"
        s += Math.abs(form.length - word.length) * 0.05;
        scored.push([form, s]);
    }
    scored.sort((a, b) => a[1] - b[1] || a[0].localeCompare(b[0]));
    const out = [];
    const seen = new Set();
    const allCaps = word.length > 1 && word === word.toUpperCase();
    const capital = !allCaps && word[0] !== word[0].toLowerCase();
    for (const [form] of scored) {
        let w = form;
        if (allCaps) w = form.toUpperCase();
        else if (capital) w = form[0].toUpperCase() + form.slice(1);
        if (seen.has(w.toLowerCase())) continue;
        seen.add(w.toLowerCase());
        out.push(w);
        if (out.length >= SPELL_MAX_SUGG) break;
    }
    return out;
}

function spellAnswer(word) {
    let r = spellCache.get(word);
    if (!r && word.length > SPELL_MAX_ANSWER) {
        // Not a word, and the cache would keep a string of any size: answer without looking it up or remembering it.
        postMessage({ type: 'result', word, ok: false, sugg: [] });
        return;
    }
    if (!r) {
        const plain = word.replace(/’/g, "'");
        const ok = spellTypo.check(plain);
        let sugg = null;
        if (!ok) {
            sugg = spellSuggest(plain);
            if (plain !== word) sugg = sugg.map(s => s.replace(/'/g, '’')); // keep his curly apostrophe
        }
        r = { ok, sugg };
        if (spellCache.size > 2000) spellCache.clear();
        spellCache.set(word, r);
    }
    postMessage({ type: 'result', word, ok: r.ok, sugg: r.sugg });
}

// One word per turn of the worker's event loop, so an urgent word sent meanwhile is answered next.
function spellPump() {
    if (spellBusy || !spellTypo || !spellQueue.length) return;
    spellBusy = true;
    setTimeout(() => {
        spellBusy = false;
        const word = spellQueue.shift();
        spellQueued.delete(word);
        try {
            spellAnswer(word);
        } catch (e) {
            console.warn('Spelling lookup failed:', e && e.message); // not the word: it is what he typed
            postMessage({ type: 'result', word, ok: true, sugg: null }); // never leave the page waiting
        }
        spellPump();
    }, 0);
}

function spellEnqueue(word, urgent) {
    if (typeof word !== 'string' || !word) return;
    if (spellQueued.has(word)) {
        if (!urgent) return;
        spellQueue.splice(spellQueue.indexOf(word), 1);
    }
    spellQueued.add(word);
    if (urgent) spellQueue.unshift(word);
    else spellQueue.push(word);
    if (spellQueue.length > 500) spellQueued.delete(spellQueue.pop());
    spellPump();
}

async function spellLoad() {
    try {
        const get = async ext => {
            const r = await fetch(SPELL_DICT_BASE + ext, { cache: 'force-cache' });
            if (!r.ok) throw new Error('HTTP ' + r.status + ' for ' + SPELL_DICT_BASE + ext);
            return r.text();
        };
        const [aff, dic] = await Promise.all([get('.aff'), get('.dic')]);
        spellTypo = new Typo('en_US', aff, dic);
        postMessage({ type: 'ready' });
        spellPump();
    } catch (e) {
        spellFailed = true;
        postMessage({ type: 'failed', reason: String((e && e.message) || e) });
    }
}

self.onmessage = e => {
    const m = e.data || {};
    if (spellFailed) return;
    if (m.type === 'check' && Array.isArray(m.words)) for (const w of m.words) spellEnqueue(w, false);
    else if (m.type === 'urgent') spellEnqueue(m.word, true);
};

spellLoad();
