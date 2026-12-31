// What each node opens. card-system.js is the machinery (openPanel, showCard, the timers); this file is one function per
// card and the NODE_OPEN table that maps a node's `type` (graph-nodes.js) to its function. The DRS Companion card is companion-card.js, the Adobe Premiere Pro card premiere-card.js. The Google News card is google-news-card.js.
// The other card files (cards-*.js, page-settings.js) are loaded before this one, each holding one job's cards.

// A link node (type "link", its http or https address in the node's own "url") opens that outside page in a new tab straight away:
// no card, no request to her server, her page stays where it is. noopener: the new tab gets no handle back to her page.
// One that cannot be opened says so (linkDead, app-click-and-talk.js; a test that loads only the card files lacks it).
function openLink(n) {
    if (!n) return;
    try {
        if (linkOpens(n.url)) {
            window.open(n.url, '_blank', 'noopener');
            return;
        }
    } catch (e) {
        /* the browser refused it: the words below */
    }
    if (typeof linkDead === 'function') linkDead(n);
}

// ===== Which node opens what =====

const NODE_OPEN = {
    link: openLink,
    sports: openSports,
    storage: openStorage,
    digest: openLocalNews,
    debate: openDebate,
    netdoctor: openNetworkDoctor,
    claude: openClaude,
    gemini: openGemini,
    claudereset: openRestartClaude,
    flush: openFlush,
    broker: openBroker,
    portfolio: openBroker,
    googlenews: openGoogleNews,
    serverlog: openServerLog,
    research: openLocalLLM,
    cinema: openCinema,
    comingsoon: openComingSoon,
    companion: openCompanion,
    premiere: openPremiere,
    missionplanner: openMissionPlanner,
    reverseengineer: openReverseEngineer
};
function openNode(n) {
    (NODE_OPEN[n.type] || openInfo)(n);
}

// Runs as the files load, so it sits last: every card file above is in place first.
startReadyRefreshes();
