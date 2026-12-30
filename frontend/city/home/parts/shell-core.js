// The shell's spine: which section is on the stage, which menu labels blink, the newest events, and the small bus the shell files
// talk through. Nothing here draws. The cards, the voice and the socket stay in the files they were in; this file only keeps the
// shell's own state and READS theirs (speech-input.js owns the Mic).
// Owns: shBus, shState, SH_SECTIONS and the verbs shGo(), shLogEvent().

// ---- A tiny bus: shBus.on('nav', fn), shBus.emit('nav', payload). A failing handler never stops the others. ----
const shSubs = {};
const shBus = {
    on(evt, fn) {
        (shSubs[evt] = shSubs[evt] || []).push(fn);
    },
    off(evt, fn) {
        shSubs[evt] = (shSubs[evt] || []).filter(f => f !== fn);
    },
    emit(evt, payload) {
        (shSubs[evt] || []).slice().forEach(fn => {
            try {
                fn(payload);
            } catch (e) {
                console.warn(`Shell handler for "${evt}" threw:`, e);
            }
        });
    }
};

// ---- The sections: Home, one per group (graph-nodes.js GROUP_SECTIONS), then the three tools ----
const SH_TOOLS = [
    { id: 'calendar', label: 'Calendar', kind: 'tool' },
    { id: 'tasks', label: 'Tasks', kind: 'tool' },
    { id: 'whatsapp', label: 'WhatsApp', kind: 'tool' }
];
const SH_SECTIONS = [{ id: 'home', label: 'Home', kind: 'home' }]
    .concat(GROUP_SECTIONS.map(g => ({ id: g.id, label: g.group, kind: 'group', group: g.group, tone: g.tone })))
    .concat(SH_TOOLS);

const shSection = id => SH_SECTIONS.find(s => s.id === id) || null;
const shNodesOf = id => {
    const s = shSection(id);
    return s && s.kind === 'group' ? GRAPH.nodes.filter(n => n.group === s.group) : [];
};
const shNode = id => GRAPH.nodes.find(n => n.id === id) || null;
const shSectionOfNode = n => {
    const g = n && GROUP_SECTIONS.find(x => x.group === n.group);
    return g ? g.id : null;
};

const shState = {
    section: 'home',
    node: null, // the node whose card (or the Great Debate panel) is open in the stage
    working: null, // the node whose card is fetching right now (cards.js panelHold 'work'); its list dot pulses
    alerts: {}, // section id -> true while its menu label blinks
    events: [], // newest first: { t: Date, text, section }
    panelOpen: true
};

const SH_ACCENT_DEFAULT = '139, 147, 255'; // Home, Calendar, Tasks and WhatsApp wear the default indigo
const SH_MAX_EVENTS = 50;

// Closes whatever the stage holds open when the section changes (the card, the Great Debate panel).
function shCloseDocked() {
    if (!must('card-panel').hidden) closeCard();
    if (!debatePanel.hidden) closeDebate();
}

// Goes to a section. nodeId (a group section only) marks the node being opened, so the list shows it. Opening the node's card is the
// caller's job (shOpenNode), because a card also opens by voice and from the broker reports.
// opts.keepDocked: a card that just opened asked for its section, so it must not be closed on the way in.
function shGo(sectionId, nodeId, opts = {}) {
    const sec = shSection(sectionId);
    if (!sec) return;
    const changed = shState.section !== sectionId;
    if (changed && !opts.keepDocked) shCloseDocked();
    shState.section = sectionId;
    shState.node = nodeId || (changed ? null : shState.node);
    if (shState.alerts[sectionId]) {
        shState.alerts[sectionId] = false;
        shBus.emit('alert', { section: sectionId, on: false });
    }
    const tone = sec.tone ? hexRgb(sec.tone).join(', ') : SH_ACCENT_DEFAULT;
    document.documentElement.style.setProperty('--accent-rgb', tone);
    document.title = shTitle();
    shBus.emit('nav', { section: sectionId, node: shState.node, changed });
}

// The tab's title: her name, and the section's name once it is not Home.
function shTitle() {
    const sec = shSection(shState.section);
    return !sec || shState.section === 'home' ? assistantName : `${assistantName} · ${sec.label}`;
}

// shAlert() (the old menu's blinking) removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.

function shLogEvent(text, sectionId) {
    const e = { t: new Date(), text, section: sectionId || null };
    shState.events.unshift(e);
    if (shState.events.length > SH_MAX_EVENTS) shState.events.length = SH_MAX_EVENTS;
    shBus.emit('event', e);
}

const shPad2 = n => (n < 10 ? '0' : '') + n;
const shClock = d => `${shPad2(d.getHours())}${shPad2(d.getMinutes())}`; // military time: 1805, midnight 0000
const shClamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

// shVoice(), shWatchVoice() and shData removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.
