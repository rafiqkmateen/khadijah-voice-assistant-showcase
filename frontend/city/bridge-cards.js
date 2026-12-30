// The City hookup: cards and facts (Builder D). Purpose: her cards keep their own open time in The City, her report moves the view,
// the menu wears her marks, the top strip's date follows the laptop, the strip takes more rows on a narrow window, her own Google
// account and date order from her hello, the open card stays clear of the event line and the buttons, and her card's keys stay in
// her card. Owner: the owner. Version 1.5.0, 2026-12-07 (1.5.0: CL-357, fit() is exported and measures the batteries on the strip too; 1.4.0, 2026-11-25: the AI entry's mark says whose limit it is and shows the higher one; 1.3.0: CL-283 round two, the tile also says how many devices are
// unrecognized, from her scan's count on the item; 1.2.0: CL-283, the device alert item's one alert on its menu entry, pin and
// System tile until no unrecognized device is left; 1.1.0, 2026-11-16, comments only: the event line sits at the lower left,
// under the menu; 1.0.0, 2026-11-15: CL-182, plan items 22 to 28, 31; 0.0.1: empty starter).
// Joins sheet: CityBridge.cards { holdFor(cardId), readout(), fit() }; the event line and the lights are CityBridge.frame's (Builder B),
// called here only when they are there. Load after The City's own script and her card code; boot.js calls attach(window).
(function () {
    'use strict';
    window.CityBridge = window.CityBridge || {};

    // Her own card times (frontend\card-system.js), read from her file when it is loaded, else the same numbers. Her files and
    // City's script are plain scripts in one page, so their top-level names are reached by name (her policy allows no eval).
    const num = (v, dflt) => (typeof v === 'number' ? v : dflt);
    const CARD_TIME = () => num(typeof CARD_MS !== 'undefined' ? CARD_MS : null, 60000);
    const REPORT_TIME = () => num(typeof REPORT_CARD_MS !== 'undefined' ? REPORT_CARD_MS : null, 600000);
    const CINEMA_TIME = () => num(typeof CINEMA_CARD_MS !== 'undefined' ? CINEMA_CARD_MS : null, 180000);
    const NETDOC_TIME = () => num(typeof NETDOCTOR_CARD_MS !== 'undefined' ? NETDOCTOR_CARD_MS : null, 180000);
    const DEBATE_TIME = () => num(typeof DEBATE_CARD_MS !== 'undefined' ? DEBATE_CARD_MS : null, 300000);
    const LABELS = ['CPU', 'RAM', 'GPU', 'VIDEO MEM', 'TEMP', 'C: FREE'];
    const WD = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
    const MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
    const MONTH = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

    let st = null; // { page, doc, order, timers, offs, obs, net, work }

    const byId = id => (st ? st.doc.getElementById(id) : null);
    const open = id => { const e = byId(id); return !!e && !e.hidden; };
    const frame = (verb, arg) => { // Builder B's event line and lights, when they are there
        try { const f = window.CityBridge.frame; if (f && typeof f[verb] === 'function') f[verb](arg); } catch (e) { /* B's business */ }
    };
    // City's and her top-level names this bridge reads (a name a script has not declared yet reads as null)
    const NAMES = {
        NODES: () => (typeof NODES !== 'undefined' ? NODES : null),
        VIEW_OF_GROUP: () => (typeof VIEW_OF_GROUP !== 'undefined' ? VIEW_OF_GROUP : null),
        GRAPH: () => (typeof GRAPH !== 'undefined' ? GRAPH : null),
        cur: () => (typeof cur !== 'undefined' ? cur : null),
        goView: () => (typeof goView !== 'undefined' ? goView : null),
        appConfig: () => (typeof appConfig !== 'undefined' ? appConfig : null),
        ndNode: () => (typeof ndNode !== 'undefined' ? ndNode : null),
        shState: () => (typeof shState !== 'undefined' ? shState : null),
        shBus: () => (typeof shBus !== 'undefined' ? shBus : null)
    };
    const city = name => { try { return NAMES[name](); } catch (e) { return null; } };
    const viewOfNode = id => {
        const nodes = city('NODES'), vog = city('VIEW_OF_GROUP');
        const n = nodes && nodes[id];
        const v = n && typeof vog === 'function' ? vog(n.group) : null;
        return v ? v.id : null;
    };

    // ---- the laptop's date order (her hello's date_order; core.js appConfig.dateOrder)
    const order = () => {
        if (st && st.order) return st.order;
        const ac = city('appConfig');
        return ac && ['mdy', 'dmy', 'ymd'].includes(ac.dateOrder) ? ac.dateOrder : 'mdy';
    };
    function dateText(d, kind) {
        if (!st || !(d instanceof Date)) return null;
        const o = order(), day = d.getDate(), y = d.getFullYear(), wd = WD[d.getDay()], wdT = wd[0] + wd.slice(1).toLowerCase();
        if (kind === 'day') { // the calendar's day heading: weekday, then the date in the laptop's order, with the year
            const m = MONTH[d.getMonth()];
            return wdT + ' ' + (o === 'dmy' ? day + ' ' + m + ' ' + y : o === 'ymd' ? y + ' ' + m + ' ' + day : m + ' ' + day + ', ' + y);
        }
        if (kind === 'short') { // a row of the calendar's list: weekday, day and month
            const m = MON[d.getMonth()][0] + MON[d.getMonth()].slice(1).toLowerCase();
            return wdT + ' ' + (o === 'dmy' ? day + ' ' + m : m + ' ' + day);
        }
        const m = MON[d.getMonth()]; // the strip: SUN NOV 15 2026, SUN 15 NOV 2026 or SUN 2026 NOV 15
        return { wd, rest: o === 'dmy' ? day + ' ' + m + ' ' + y : o === 'ymd' ? y + ' ' + m + ' ' + day : m + ' ' + day + ' ' + y };
    }
    // City's tickClock hands the date here while the bridge is attached.
    function clock(el, d) {
        if (!st || !el) return false;
        const t = dateText(d || new Date(), 'strip'), key = t.wd + '|' + t.rest;
        if (el.dataset.hk !== key) {
            el.dataset.hk = key;
            el.textContent = t.wd + ' ' + t.rest;
            fit();
        }
        return true;
    }

    // ---- the strip on a narrow window: when it does not fit on one row, it takes more
    function fits() {
        const sys = byId('sys'), tm = byId('topmid'), pill = byId('pill');
        if (!sys) return true;
        const s = sys.getBoundingClientRect();
        if (sys.scrollWidth > sys.clientWidth + 1) return false;
        if (tm) { const t = tm.getBoundingClientRect(); if (s.left < t.left - 1 || s.right > t.right + 1) return false; }
        if (pill) { const p = pill.getBoundingClientRect(); if (s.right > p.left - 8) return false; }
        for (const e of sys.querySelectorAll('#sysV > span, #sysB > span, #clkT, #clkD')) {
            const r = e.getBoundingClientRect();
            if (r.width && (r.left < s.left - 1 || r.right > s.right + 1)) return false;
        }
        return true;
    }
    function fit() {
        const sys = byId('sys');
        if (!sys) return;
        // too narrow for one row (R-SCR-89): every value, battery and the date stay, on as many rows as they take (fit-screen.css)
        sys.classList.toggle('hk-d4', false);
        if (!fits()) sys.classList.toggle('hk-d4', true);
    }

    // ---- the menu's marks (her shell-menu.js and shell-engine.js): Claude's percentage in red near its limit; the Network
    // Doctor item's alert (menu entry, pin, System tile) on a new device not trusted; a pulsing dot on the section whose card is fetching its report.
    const menuBtn = v => (v ? st.doc.querySelector('#menu button[data-v="' + v + '"]') : null);
    function marks() {
        if (!st) return;
        const graph = city('GRAPH'), menu = byId('menu');
        if (!menu || !graph || !Array.isArray(graph.nodes)) return;
        // Claude and Gemini: node.limit, node.limitPct and node.limitWho are set by her cards.js refreshClaudeLimit and
        // refreshGeminiLimit; a section shows the highest of its hot nodes, with whose it is ("Gemini 95%")
        const pcts = {}, who = {};
        for (const n of graph.nodes) {
            if (!n.limit) continue;
            const v = viewOfNode(n.id);
            if (!v) continue;
            const p = typeof n.limitPct === 'number' ? n.limitPct : null;
            if (!(v in pcts) || (p !== null && (pcts[v] === null || p > pcts[v]))) { pcts[v] = p; who[v] = n.limitWho || ''; }
        }
        for (const b of menu.querySelectorAll('button[data-v]')) {
            const v = b.dataset.v, name = b.querySelector('b') || b;
            let tag = b.querySelector('.hk-pct');
            if (v in pcts) {
                const amount = typeof pcts[v] === 'number' ? pcts[v] + '%' : '!';
                const text = (who[v] ? who[v] + ' ' : '') + amount;
                if (!tag) { tag = st.doc.createElement('span'); tag.className = 'hk-pct'; name.appendChild(tag); }
                if (tag.textContent !== text) tag.textContent = text;
                if (!b.dataset.hkTitle) b.dataset.hkTitle = b.title || '';
                b.title = (b.dataset.hkTitle ? b.dataset.hkTitle + ': ' : '') + (who[v] ? who[v] + ' ' : '') + 'plan limit at ' + amount;
            } else if (tag) {
                tag.remove();
                b.title = b.dataset.hkTitle || '';
            }
        }
        // the item's alert (R-NET-04, CL-283): her cards.js sets ndNode.alert while the fresh saved device list holds a red device; every place
        // that draws the item or its section wears the one alert class (hookup-cards.css) until none is left. Seeing it never ends it.
        const net = city('ndNode'), on = !!(net && net.alert), sysV = net ? viewOfNode(net.id) : null;
        if (on !== st.net) { // the event line hears of it once, when it starts
            st.net = on;
            if (on) frame('event', 'Network Doctor: a new device is not trusted');
        }
        const want = new Set();
        if (on) {
            if (menuBtn(sysV)) want.add(menuBtn(sysV)); // the item's section in the menu
            for (const p of st.doc.querySelectorAll('#hpins .hpin[data-node]')) if (p.dataset.node === net.id) want.add(p);
            for (const t of st.doc.querySelectorAll('#labels .pin > .tag[data-node]')) if (t.dataset.node === net.id) want.add(t.parentElement); // its pin in its section's view
            const panel = byId('panel'); // the item's tile, while City's panel shows the item's section
            if (panel && panel.classList.contains('open') && panel.dataset.section === sysV) {
                for (const t of panel.querySelectorAll('.tile[data-node]')) if (t.dataset.node === net.id) want.add(t);
            }
        }
        for (const e of st.doc.querySelectorAll('.hk-alert')) if (!want.has(e)) e.classList.remove('hk-alert');
        for (const e of want) if (!e.classList.contains('hk-alert')) e.classList.add('hk-alert');
        // the count on the item's tile, from the same list (her cards.js ndNode.redCount); written only when it changes
        const n = on ? Math.max(1, Math.round(+net.redCount) || 1) : 0, words = n ? n + ' unrecognized' : '';
        for (const c of st.doc.querySelectorAll('.hk-count')) {
            const t = c.closest('.tile');
            if (!words || !t || !want.has(t)) c.remove();
        }
        for (const t of want) {
            if (!t.classList.contains('tile')) continue;
            const box = t.querySelector('div') || t;
            let c = box.querySelector('.hk-count');
            if (!c) { c = st.doc.createElement('span'); c.className = 'hk-count'; box.appendChild(c); }
            if (c.textContent !== words) c.textContent = words;
        }
        // a report fetching: her panelHold('work', id) sets shState.working
        const sh = city('shState'), wv = sh && sh.working ? viewOfNode(sh.working) : null;
        if (wv !== st.work) {
            for (const d of menu.querySelectorAll('.hk-work')) d.remove();
            const b = menuBtn(wv);
            if (b) { const d = st.doc.createElement('i'); d.className = 'hk-work'; d.setAttribute('aria-hidden', 'true'); (b.querySelector('b') || b).appendChild(d); }
            st.work = wv;
        }
    }

    // ---- her report: the view moves to the report's own section as it opens (a spoken portfolio check goes to Financial Engines)
    function report(d) {
        const m = /^node-(.+)$/.exec(String((d && d.id) || ''));
        const v = viewOfNode(m ? m[1] : 'portfolio-status');
        const panel = byId('panel'), goView = city('goView');
        if (panel && panel.classList.contains('open') && typeof st.page.closePanel === 'function') st.page.closePanel(); // City's own card makes way, as for any node
        if (v && typeof goView === 'function') goView(v);
        frame('event', 'Report opened');
        frame('light', 'gold');
    }

    // ---- her hello: her chosen Google account (Open Google News) and the laptop's date order, as her ws-client.js did
    function hello(d) {
        if (!st || !d) return;
        const ac = city('appConfig');
        if (ac && typeof d.google_news_authuser === 'string') ac.googleNewsAuthuser = d.google_news_authuser;
        if (['mdy', 'dmy', 'ymd'].includes(d.date_order)) { st.order = d.date_order; if (ac) ac.dateOrder = d.date_order; }
        const el = byId('clkD');
        if (el) clock(el, new Date());
    }

    // ---- keys inside her card: arrows and Space are the card's (the Mission Planner's map and list); Escape while typing in it
    // (the Great Debate) does not close it. Her card's own handlers still get the key; only City's page-wide ones do not.
    function keys(e) {
        const a = st && st.doc.activeElement;
        if (!a || !a.closest || !a.closest('#card-panel, #debate-panel')) return;
        const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || a.isContentEditable;
        if (e.key === 'Escape') { if (typing) e.stopImmediatePropagation(); return; }
        if (e.key === ' ' || e.code === 'Space' || /^Arrow/.test(e.key)) e.stopImmediatePropagation();
    }

    function attach(page) {
        detach();
        page = page || window;
        if (!page.document || !page.document.getElementById('sys')) return false;
        st = { page, doc: page.document, order: null, timers: [], offs: [], obs: [], net: false, work: null };
        const chat = window.CityBridge.chat;
        if (chat && typeof chat.on === 'function') {
            st.offs.push(chat.on('hello', hello));
            st.offs.push(chat.on('market_report', report));
        }
        const onResize = () => fit();
        page.addEventListener('resize', onResize);
        st.offs.push(() => page.removeEventListener('resize', onResize));
        st.doc.addEventListener('keydown', keys);
        st.offs.push(() => st.doc.removeEventListener('keydown', keys));
        if (page.MutationObserver) {
            const sv = byId('sysV');
            if (sv) { const o = new page.MutationObserver(fit); o.observe(sv, { childList: true, subtree: true, characterData: true }); st.obs.push(o); }
        }
        const bus = city('shBus');
        if (bus && typeof bus.on === 'function') { bus.on('flag', marks); bus.on('node', marks); }
        st.timers.push(page.setInterval(marks, 400));
        st.timers.push(page.setInterval(fit, 2000));
        const el = byId('clkD');
        if (el) clock(el, new Date());
        fit();
        marks();
        return true;
    }
    function detach() {
        if (!st) return;
        const s = st;
        s.timers.forEach(t => s.page.clearInterval(t));
        s.obs.forEach(o => o.disconnect());
        s.offs.forEach(f => { try { if (typeof f === 'function') f(); } catch (e) { /* gone */ } });
        st = null;
    }

    window.CityBridge.cards = {
        attach,
        detach,
        // a card's own open time in ms (card-system.js): 1 minute; 3 for the cinema and Network Doctor; 5 for the Great Debate; 10 for a report
        holdFor(cardId) {
            const k = String(cardId || '');
            if (k === 'report' || /^node-/.test(k)) return REPORT_TIME();
            if (k === 'in-theaters' || k === 'coming-soon') return CINEMA_TIME();
            if (k === 'network-doctor') return NETDOC_TIME();
            if (k === 'great-debate') return DEBATE_TIME();
            return CARD_TIME();
        },
        // the six strip values as shown, for example "RAM 18.4/33.5 GB · 55%"
        readout() {
            const sv = st ? byId('sysV') : document.getElementById('sysV');
            if (!sv) return [];
            return [...sv.children].filter(c => c.querySelector('b')).map(c => {
                const v = c.querySelector('b').textContent.trim(), l = c.textContent.replace(/\s+/g, ' ').trim();
                const label = LABELS.find(x => l.startsWith(x)) || l.slice(0, l.length - v.length).trim();
                return label + ' ' + v;
            });
        },
        // City's idle timer asks this: her card or the Great Debate panel is open, so it keeps its own time (R-SCR-69)
        holding() { return !!st && (open('card-panel') || open('debate-panel')); },
        clock,
        dateText,
        fit, // the strip's narrow-window fit, asked again when the batteries change (bridge-her.js)
        _fit: fit
    };
})();
