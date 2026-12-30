// The few names her card code expects from files The City does not load. Purpose: her real cards (card-system.js, cards.js,
// companion-card.js, mission-planner-card.js, shell-core.js) run inside The City's window. Owner: the owner. Version 1.0.0, 2026-11-15.
//
// The City does not load ws-client.js (bridge-chat.js owns the page's one socket: her server evicts a second one), control-bar.js
// (City has its own typing bar), core-status.js (City has its own figure of her) or tasks-agenda.js (City has its own Calendar
// and Tasks cards; its calState would clash with City's). Their names that the card code calls are given here, routed to the
// bridges. Load after core.js and shell-seams.js, before card-system.js.

// core-status.js: her name, read by shell-core.js shTitle() (the tab's title).
let assistantName = ((window.CITY_TEMPLATE || window.CITY_SETUP || {}).assistant) || 'Khadijah'; // the template (template.js) names its own

// ws-client.js: the socket's message handlers by type. face-live.js adds its own at load; boot.js hands each one to
// CityBridge.chat.on(type, fn) before the socket opens.
const WS_HANDLERS = {
    market_report: data => {
        if (typeof showMarketReport === 'function') showMarketReport(data.html, data.id); // cards.js
    }
};

// ws-client.js: send one message on the page's socket, through the chat bridge. false when it is not open.
function wsSend(obj) {
    const chat = window.CityBridge && window.CityBridge.chat;
    return !!(chat && typeof chat.send === 'function' && chat.send(obj));
}

// control-bar.js: her yes/no box (a card asks before it changes something on this PC). The browser's own box stands in.
function ask(title, text) {
    let yes = false;
    try {
        yes = window.confirm(title + (text ? '\n\n' + text : ''));
    } catch (e) {
        yes = false;
    }
    return Promise.resolve(yes);
}

// tasks-agenda.js: a date as YYYY-MM-DD on this PC's clock (the Mission Planner's date box).
const calKey = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
