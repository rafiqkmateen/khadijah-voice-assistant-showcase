// Opening a node and the dock hooks (the stage router and the group views went with the old home page, 2026-11-19).
// The DOCK is how a card sits in the stage: #card-panel and #debate-panel are children of #stage, placed by her-cards-dock-place.css beside the
// node list, so the same cards.js code that used to open a card beside a 3D node now fills the stage. These functions are the
// hooks card-system.js and cards.js call (cardOpened, unanchorCard, panelHold, panelRelease).

// ---- Opening a node ----
// What a click on a node does everywhere in the shell: go to its group, have Khadijah say its name (routes/ws.py "announce"), open
// its card exactly as before. The node's card then reports back through cardOpened().
function shOpenNode(n) {
    if (!n) return;
    const sid = shSectionOfNode(n);
    if (sid && shState.section !== sid) shGo(sid, n.id);
    openNode(n);
    announceNode(n);
    shLogEvent(`Opened ${n.label}`, sid);
}

// ---- The hooks (called by name from card-system.js and cards.js, each typeof-guarded there) ----
function shSetOpen(nodeId) {
    const n = shNode(nodeId);
    if (!n) return;
    const sid = shSectionOfNode(n);
    if (sid && shState.section !== sid) shGo(sid, n.id, { keepDocked: true });
    if (shState.node !== n.id) {
        shState.node = n.id;
        shBus.emit('node', { node: n.id });
    }
}
function shClearOpen() {
    if (!must('card-panel').hidden || !debatePanel.hidden) return; // the other dock is still open
    if (shState.node !== null) {
        shState.node = null;
        shBus.emit('node', { node: null });
    }
}
// One node at a time in the stage: a card closes an open Great Debate panel, and the panel closes an open card.
function cardOpened(logoId) {
    if (!debatePanel.hidden) closeDebate();
    shSetOpen(logoId);
}
function unanchorCard() {
    shClearOpen();
}
function panelHold(kind, nodeId) {
    if (kind === 'debate') {
        if (!must('card-panel').hidden) closeCard();
        shSetOpen(nodeId);
    } else if (kind === 'work') {
        shState.working = nodeId;
        shBus.emit('node', { node: shState.node });
    }
}
function panelRelease(kind) {
    if (kind === 'debate') shClearOpen();
    else if (kind === 'work') {
        shState.working = null;
        shBus.emit('node', { node: shState.node });
    }
}

// A group's view and the router removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.
