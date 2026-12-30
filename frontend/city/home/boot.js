// Attaches The City's bridges to her real code, in the order they need. Purpose: the last script on her page. Owner: the owner.
// Version 1.1.0, 2026-11-15 (1.1.0: frame, cards and mic bridges attach, City hookup). The bridges are frontend/city/bridge-*.js (served at /city/bridge/); their notes are NOTES-*.md.
//
// Order: every bridge that listens on her socket through CityBridge.chat.on attaches first, so nothing the server sends as the
// socket opens (hello, tasks, agenda) is missed. bridge-chat.js attaches last: it opens the page's ONE socket.
// City's own checks (?test=1) run on City's sample data, so the bridges stay off unless &bridges=1 is given.
(function () {
    'use strict';
    const Q = new URLSearchParams(location.search);
    if (location.protocol === 'file:') return;
    if (Q.get('test') === '1' && Q.get('bridges') !== '1') return;
    const CB = window.CityBridge || {};
    const attach = name => {
        try {
            if (CB[name] && typeof CB[name].attach === 'function') CB[name].attach(window);
        } catch (e) {
            console.warn(`The City's ${name} bridge did not attach:`, e);
        }
    };
    ['frame', 'her', 'tasks', 'calendar', 'whatsapp', 'home', 'machine', 'menu', 'cards', 'mic'].forEach(attach);
    // Her card code's own socket handlers (her-seams.js WS_HANDLERS, face-live.js adds one) listen through the chat bridge.
    if (CB.chat && typeof CB.chat.on === 'function' && typeof WS_HANDLERS === 'object') {
        for (const type of Object.keys(WS_HANDLERS)) CB.chat.on(type, data => WS_HANDLERS[type](data));
    }
    attach('chat');
})();
