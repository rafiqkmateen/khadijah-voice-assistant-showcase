// The City's side menu, its groups and its node tags -> her real sections and cards, with City's Home tags hidden while her card is open.
// Purpose: one bridge of The City (her home screen). Owner: the owner. Version 1.2.0, 2026-11-15 (1.2.0, integration: City's place
// title fades under her open card; 1.1.0: her card code runs in City's own window only; a frame would open a second socket;
// 1.0.0: first version). Notes: frontend\city\NOTES-menu.md.
// Test: node tests\test_city_bridge_menu.mjs
//
// City already has the seam for this. Every click on a node or a group goes through its openNode or openSection. Those hand the
// click to window.shOpenNode(node) or window.shGo(section) when they exist (her shell-views.js and shell-core.js, loaded into
// City's window). Otherwise they show City's own sample panels. So the menu itself needs no code here, and no City function is
// replaced. What this bridge adds:
//  1. The Home tags. Her shOpenNode never sets City's mark (body.panelOpen). card-system.js calls her hooks by name:
//     cardOpened() and unanchorCard(), panelHold('debate') and panelRelease('debate'). Each hook is wrapped, so hers still does its
//     own job first. Then the Home tags hide while her card or Great Debate panel is open. They come back when both are closed,
//     unless City's own #panel is open.
//     Her shState.panelOpen is NOT this signal: it is whether her right globe panel is unfolded.
//  2. shCloseCard(). City's closePanel and openPanel call it once the integrator adds the line in NOTES. City's Escape and Home
//     then close her card too, one card at a time.
//  3. announceNode(n), only if it is missing. Her shOpenNode calls it, and it lives in ws-client.js, which City must not load
//     (the chat bridge owns the one socket). It is passed on to CityBridge.chat.announce(n) when the chat bridge has one.
// Calendar, Tasks and WhatsApp are left to their own bridges.
// Until her card code is in the window, nothing is defined and City keeps its own panels. The bridge looks again every 3 s, quietly.
(function () {
    'use strict';
    window.CityBridge = window.CityBridge || {};

    const RETRY_MS = 3000;
    const HOOKS = ['cardOpened', 'unanchorCard', 'panelHold', 'panelRelease'];

    let page = null; // City's window, which also holds her card code
    let timer = null;
    let hooked = false;
    const wraps = {}; // hook name -> { w, orig, made, live }
    const mine = {}; // name -> the function this bridge set on City's window (shCloseCard, announceNode)

    const isFn = (o, k) => {
        try { return !!o && typeof o[k] === 'function'; } catch (e) { return false; }
    };
    const byId = id => {
        try { return page.document.getElementById(id); } catch (e) { return null; }
    };
    const ready = () => isFn(page, 'shOpenNode') && isFn(page, 'closeCard') && !!byId('card-panel');

    // ---- the Home tags: City's own mark, body.panelOpen ----
    const open = id => { const e = byId(id); return !!e && !e.hidden; };
    const herOpen = () => hooked && (open('card-panel') || open('debate-panel'));
    const cityPanelOpen = () => { const p = byId('panel'); return !!(p && p.classList.contains('open')); };
    const paintTags = () => {
        const cl = page.document.body.classList;
        if (herOpen()) cl.add('panelOpen');
        else if (!cityPanelOpen()) cl.remove('panelOpen');
        // City fades its place title where a card covers it, and brings it back after (app.js hushCaptions reads her dock too)
        if (isFn(page, 'hushCaptions')) { try { page.hushCaptions(); } catch (e) { /* City's caption is City's business */ } }
    };

    // ---- her hooks: hers first, then City's tags ----
    function wrapHook(k) {
        const had = isFn(page, k);
        const entry = { orig: had ? page[k] : function () {}, made: !had, live: true };
        entry.w = function () {
            const r = entry.orig.apply(this, arguments);
            if (entry.live) paintTags();
            return r;
        };
        entry.w.cityBridgeMenu = true;
        wraps[k] = entry;
        page[k] = entry.w;
    }
    function unwrapHooks() {
        for (const k of Object.keys(wraps)) {
            const e = wraps[k];
            e.live = false; // if something wrapped over ours, ours just passes through from now on
            if (page[k] === e.w) { if (e.made) delete page[k]; else page[k] = e.orig; }
            delete wraps[k];
        }
    }

    // ---- what this bridge adds to City's window ----
    const ADD = {
        shCloseCard() {
            if (!ready()) return;
            if (open('card-panel')) page.closeCard();
            if (open('debate-panel') && isFn(page, 'closeDebate')) page.closeDebate();
        },
        announceNode(n) {
            const { chat, mic } = page.CityBridge || {};
            if (!n || !chat || typeof chat.announce !== 'function') return;
            const announce = () => chat.announce(n);
            if (mic && typeof mic.cardOpens === 'function') mic.cardOpens(announce); // a half-spoken long question goes: he is told
            else announce();
        }
    };
    function addOwn() {
        for (const k of Object.keys(ADD)) {
            if (mine[k] && page[k] === mine[k]) continue;
            if (isFn(page, k)) continue; // already there (hers, or another bridge's): leave it
            mine[k] = ADD[k];
            page[k] = ADD[k];
        }
    }
    function removeOwn() {
        for (const k of Object.keys(mine)) {
            if (page[k] === mine[k]) delete page[k];
            delete mine[k];
        }
    }

    function unhook() {
        removeOwn();
        unwrapHooks();
        hooked = false;
        if (!cityPanelOpen()) page.document.body.classList.remove('panelOpen');
    }
    function ensure() {
        if (!ready()) { if (hooked) unhook(); return; }
        for (const k of HOOKS) if (!(isFn(page, k) && page[k].cityBridgeMenu)) wrapHook(k); // re-defined hooks lose our wrap
        addOwn();
        hooked = true;
        paintTags();
    }

    CityBridge.menu = {
        attach(cityWindow) {
            if (page) this.detach();
            page = cityWindow || window;
            ensure();
            timer = (isFn(page, 'setInterval') ? page.setInterval.bind(page) : setInterval)(ensure, RETRY_MS);
        },
        detach() {
            if (!page) return;
            (isFn(page, 'clearInterval') ? page.clearInterval.bind(page) : clearInterval)(timer);
            timer = null;
            unhook();
            page = null;
        }
    };
})();
