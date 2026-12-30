// The node list the page draws. Node ids match the server's names (webull-main, webull-crypto, ibkr-tracker,
// portfolio-status) because a portfolio click posts /graph/query/<id>. `type` decides which card opens (NODE_OPEN in cards.js).
// `logo` is the ONE logo registry: { files: [paths] (several = cycles), light: true (light disc), badge: 'TEXT' (the letters
// the card header chip shows when the picture file is missing: a true word of at most 5 letters, its own on every card). That chip (card-system.js) reads it through logoOf()
// in core.js. A node with no logo (the TBU ones) gets none.
const GRAPH = {
  "nodes": [
    { "id": "ibkr-tracker", "label": "IBKR Tracker", "group": "Financial Engines", "color": "#00ff66", "val": 6, "type": "broker", "excerpt": "Your Interactive Brokers account, only to look at.", "logo": { "files": ["/city/home/logos/ibkr-tracker.png"], "badge": "IBKR" } },
    { "id": "webull-main", "label": "Webull Main", "group": "Financial Engines", "color": "#00ff66", "val": 6, "type": "broker", "excerpt": "Shows your main Webull account: balances and positions.", "logo": { "files": ["/city/home/logos/webull-main.png"], "light": true, "badge": "WEB" } },
    { "id": "webull-crypto", "label": "Webull Crypto", "group": "Financial Engines", "color": "#00ff66", "val": 6, "type": "broker", "excerpt": "Shows your Webull crypto account: balances and positions.", "logo": { "files": ["/city/home/logos/webull-crypto.png"], "light": true, "badge": "COIN" } },
    { "id": "reverse-engineer", "label": "Reverse Engineer", "group": "Market Research", "color": "#ffffff", "val": 6, "type": "reverseengineer", "excerpt": "Looks at a website, a program or an app and explains how it is built. It never runs the program.", "logo": { "files": ["/city/home/logos/reverse-engineer.png"], "badge": "TECH" } },
    { "id": "server-info", "label": "Server Info", "group": "System Applications", "color": "#ff2244", "val": 6, "type": "serverlog", "excerpt": "A live list of what the assistant is doing: replies, voice and connections.", "logo": { "files": ["/city/home/logos/server-info.png"], "badge": "LOG" } },
    { "id": "storage-auditor", "label": "Local Storage Auditor", "group": "System Applications", "color": "#ff2244", "val": 5, "type": "storage", "excerpt": "Shows how full your disk is, and cleans only what you tick.", "logo": { "files": ["/city/home/logos/storage-auditor.svg"], "badge": "DISK" } },
    { "id": "philly-sports", "label": "Sports Teams", "group": "Personal Core", "color": "#0099ff", "val": 7, "type": "sports", "excerpt": "Scores and schedules for your teams.", "logo": { "files": ["/city/home/logos/phi-eagles.png"], "badge": "TEAM" } },
    { "id": "portfolio-status", "label": "Stock Portfolio Status", "group": "Financial Engines", "color": "#00ff66", "val": 9, "type": "portfolio", "excerpt": "Adds up your accounts in one report.", "logo": { "files": ["/city/home/logos/portfolio-status.svg"], "badge": "STOCK" } },
    { "id": "claude-usage", "label": "Claude Usage", "group": "AI", "color": "#ff8800", "val": 7, "type": "claude", "excerpt": "Claude plan limits and credits from your latest snapshot, plus Khadijah's live API spend.", "logo": { "files": ["/city/home/logos/claude-usage.png"], "badge": "PLAN" } },
    { "id": "google-news", "label": "Google News", "group": "Google", "color": "#ff33aa", "val": 6, "type": "googlenews", "excerpt": "Top stories from Google News; each headline opens its article in a new tab.", "logo": { "files": ["/city/home/logos/google-news.png"], "light": true, "badge": "NEWS" } },
    { "id": "tbu-2", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-3", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "cartagena-digest", "label": "Local News", "group": "City", "color": "#ffd700", "val": 7, "type": "digest", "excerpt": "Your city's weather, alerts, headlines, local events and an exchange rate.", "logo": { "files": ["/city/home/logos/cartagena-digest.svg"], "badge": "LOCAL" } },
    { "id": "in-theaters", "label": "In Theaters", "group": "City", "color": "#ffd700", "val": 6, "type": "cinema", "excerpt": "Films showing now.", "logo": { "files": ["/city/home/logos/cinecolombia-mark.png"], "badge": "FILM" } },
    { "id": "coming-soon", "label": "Coming Soon", "group": "City", "color": "#ffd700", "val": 6, "type": "comingsoon", "excerpt": "Films coming soon, by release date.", "logo": { "files": ["/city/home/logos/cinecolombia-mark.png"], "badge": "SOON" } },
    { "id": "tbu-6", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-8", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-9", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-10", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-11", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-12", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-13", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-14", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-15", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "tbu-16", "label": "TBU", "group": "TBU", "color": "#888888", "val": 4, "type": "tbu", "excerpt": "Reserved." },
    { "id": "drs-companion", "label": "DRS Companion", "group": "Drone Ops & Editing", "color": "#00e5cc", "val": 6, "type": "companion", "excerpt": "Opens DRS Companion on this PC, through its Desktop shortcut.", "logo": { "files": ["/city/home/logos/drs-companion.png"], "badge": "DRS" } },
    { "id": "mission-planner", "label": "Mission Planner", "group": "Drone Ops & Editing", "color": "#00e5cc", "val": 6, "type": "missionplanner", "excerpt": "Plans a drone flight on a map and saves it as a file for the DJI controller, then imports footage with a confirm step and files it by mission.", "logo": { "files": ["/city/home/logos/mission-planner.png"], "badge": "DRONE", "keepColor": true } },
    { "id": "local-llm", "label": "LLM", "group": "Market Research", "color": "#ffffff", "val": 6, "type": "research", "excerpt": "A written report on running an AI model on your own computer, with a button that looks for what is new.", "logo": { "files": ["/city/home/logos/local-llm.svg"], "badge": "LLM" } },
    { "id": "great-debate", "label": "Great Debate", "group": "Market Research", "color": "#ffffff", "val": 6, "type": "debate", "excerpt": "Two voices, a builder and a skeptic, argue your plan until they agree.", "logo": { "files": ["/city/home/logos/great-debate.svg"], "badge": "TALK" } },
    { "id": "gemini-usage", "label": "Gemini Usage", "group": "AI", "color": "#ff8800", "val": 6, "type": "gemini", "excerpt": "Gemini app plan limits read from Google's usage page after you sign in, plus Khadijah's own Gemini calls.", "logo": { "files": ["/city/home/logos/gemini-usage.svg"], "badge": "AI" } },
    { "id": "flush-resources", "label": "Flush System Resources", "group": "System Applications", "color": "#ff2244", "val": 6, "type": "flush", "excerpt": "Lists the background programs it would close and the memory that frees, then closes them after you say go.", "logo": { "files": ["/city/home/logos/flush-resources.png"], "badge": "FLUSH" } },
    { "id": "network-doctor", "label": "Network Doctor", "group": "System Applications", "color": "#ff2244", "val": 6, "type": "netdoctor", "excerpt": "Checks your wired or Wi-Fi connection and says in plain words what is wrong and what to check first. The card looks, and when the check finds something one of the program's six small fixes can solve, it shows a fix button. Pressing the button is your yes, and the fix can be undone with an undo button where the program can put it back, also after the card closes.", "logo": { "files": ["/city/home/logos/network-doctor.svg"], "badge": "NET" } },
    { "id": "khadijah-github", "label": "Khadijah's GitHub", "group": "System Applications", "color": "#ff2244", "val": 5, "type": "link", "url": "", "excerpt": "Opens Khadijah's own page on GitHub in a new browser tab. A plain link: no card, no account, nothing sent to her server.", "logo": { "files": ["/city/home/logos/khadijah-github.svg"], "badge": "CODE" } }
  ],
  "links": [
    { "source": "portfolio-status", "target": "ibkr-tracker" }, { "source": "portfolio-status", "target": "webull-main" }, { "source": "portfolio-status", "target": "webull-crypto" },
    { "source": "portfolio-status", "target": "philly-sports" }, { "source": "portfolio-status", "target": "claude-usage" },
    { "source": "claude-usage", "target": "google-news" }, { "source": "claude-usage", "target": "tbu-2" }, { "source": "claude-usage", "target": "tbu-3" },
    { "source": "philly-sports", "target": "cartagena-digest" },
    { "source": "cartagena-digest", "target": "in-theaters" }, { "source": "in-theaters", "target": "coming-soon" }, { "source": "coming-soon", "target": "tbu-6" },
    { "source": "tbu-8", "target": "tbu-9" }, { "source": "tbu-9", "target": "tbu-10" },
    { "source": "tbu-11", "target": "tbu-12" }, { "source": "tbu-12", "target": "local-llm" }, { "source": "local-llm", "target": "great-debate" },
    { "source": "portfolio-status", "target": "tbu-11" },
    { "source": "tbu-13", "target": "tbu-14" }, { "source": "tbu-14", "target": "tbu-15" }, { "source": "tbu-15", "target": "tbu-16" }, { "source": "drs-companion", "target": "mission-planner" },
    { "source": "great-debate", "target": "tbu-13" }, { "source": "google-news", "target": "tbu-15" },
    { "source": "great-debate", "target": "reverse-engineer" },
    { "source": "storage-auditor", "target": "tbu-16" }, { "source": "cartagena-digest", "target": "mission-planner" }, { "source": "webull-crypto", "target": "tbu-14" },
    { "source": "ibkr-tracker", "target": "webull-main" }, { "source": "webull-main", "target": "webull-crypto" }, { "source": "server-info", "target": "storage-auditor" },
    { "source": "network-doctor", "target": "server-info" }, { "source": "in-theaters", "target": "philly-sports" }, { "source": "claude-usage", "target": "gemini-usage" }, { "source": "storage-auditor", "target": "flush-resources" }
  ]
};

// The menu sections the new shell shows, one per group above, in this order (the TBU group has no section). `id` is the short name the
// shell uses in code; `tone` is the softer colour that section gives the screen (the accent, cards and lines), the group's own `color`
// above staying the bright one. The group colour itself is still written only in the nodes' `color` (groupColor() in core.js).
const GROUP_SECTIONS = [
    { id: 'financial', group: 'Financial Engines', tone: '#4fd98a' },
    { id: 'research', group: 'Market Research', tone: '#d4dce4' },
    { id: 'system', group: 'System Applications', tone: '#c2455a' },
    { id: 'personal', group: 'Personal Core', tone: '#4da8ff' },
    { id: 'claude', group: 'AI', tone: '#f09a3e' },
    { id: 'google', group: 'Google', tone: '#ee5fb7' },
    { id: 'cartagena', group: 'City', tone: '#e8c64a' },
    { id: 'drone', group: 'Drone Ops & Editing', tone: '#3fd6c0' }
];

// The words his settings file saves for these (config.json "page_words", handed over as window.PAGE_WORDS by
// template-config.js, separation batch 6): the city section's name ("city_section"), a node's excerpt
// ("node_excerpts", by node id) and a node's name ("node_labels", by node id, separation fix 4). Without them the
// plain words above stay.
(function () {
  const words = (typeof globalThis !== 'undefined' && globalThis.PAGE_WORDS) || {};
  const text = v => (typeof v === 'string' && v.trim() ? v.trim() : '');
  const city = text(words.city_section), excerpts = words.node_excerpts || {}, labels = words.node_labels || {};
  GRAPH.nodes.forEach(n => {
    if (city && n.group === 'City') n.group = city;
    if (text(excerpts[n.id])) n.excerpt = text(excerpts[n.id]);
    if (text(labels[n.id])) n.label = text(labels[n.id]);
  });
  if (city) GROUP_SECTIONS.forEach(s => { if (s.id === 'cartagena') s.group = city; });
})();
