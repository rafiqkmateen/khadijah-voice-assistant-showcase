// The City bridge: machine readout. Fills The City's top readout (#sysV: CPU, RAM, GPU, VIDEO MEM, TEMP, C: FREE) with her
// real numbers from GET /api/hud/machine, the same endpoint, 5 s poll, formats and warning colours as her own MACHINE readout
// (frontend\hud-telemetry.js). Version 2.0.0, 2026-11-15 (2.0.0, City hookup CL-182, R-SCR-77 and R-SCR-81: RAM and VIDEO MEM
// as used/total GB and percent, amber and red after three high reads in a row, two dashes when the laptop cannot be read, never
// City's sample numbers; 1.1.0, integration: City's sample readout switches itself off while the numbers are live, so no watcher
// overwrites City's writes; 1.0.0: first version). Owner: the owner. Notes: frontend\city\NOTES-machine.md.
//
// City's drawSys (frontend\city\home\app.js) draws no sample while the bridges are on (its herOn) and asks
// CityBridge.machine.isLive() before each 5 s sample draw. The bridge writes #sysV itself: her numbers when they arrive, two
// dashes for every value when her server is unreachable or has no readings. It keeps polling quietly and the numbers come back
// on a later poll.
//
// Plain browser script, no modules. Load after The City's own script, then call CityBridge.machine.attach(window).
(function () {
    'use strict';
    var CB = (window.CityBridge = window.CityBridge || {});
    var API = '/api/hud/machine';
    var POLL_MS = 5000; // her server samples every 5 s (services\telemetry.py)
    var TIMEOUT_MS = 8000; // as hud-telemetry.js
    var HOLD = 3; // hud-telemetry.js HUD_HOLD: a value sits over a line for three reads in a row before its colour moves up
    var RANK = { '': 0, warn: 1, bad: 2 };
    var NAMES = ['CPU', 'RAM', 'GPU', 'VIDEO MEM', 'TEMP', 'C: FREE'];

    var st = null; // { page, el, timer, busy, live, streak: {}, level: {} }

    var num = function (x) { return typeof x === 'number' && isFinite(x); };
    var cell = function (name, value, level) {
        return '<span>' + name + '<b' + (level ? ' class="' + level + '"' : '') + '>' + value + '</b></span>';
    };
    var tenth = function (x) { return String(Math.round(x * 10) / 10); }; // 18.4, 6 (her server sends one decimal)
    var gb = function (mb) { return (mb / 1024).toFixed(1); };

    // Every value two dashes: the laptop cannot be read (hud-telemetry.js: the dashes are the failure display).
    var DASHES = NAMES.map(function (n) { return cell(n, '--'); }).join('');

    // hud-telemetry.js hudGrade: value against [warn, bad], with the three-read hold going up and none coming down.
    function grade(s, id, value, warn, bad) {
        var want = !num(value) ? '' : value >= bad ? 'bad' : value >= warn ? 'warn' : '';
        if (!s) return '';
        var have = s.level[id] || '';
        if (RANK[want] > RANK[have]) {
            s.streak[id] = (s.streak[id] || 0) + 1;
            if (s.streak[id] < HOLD) return have;
        }
        s.streak[id] = 0;
        s.level[id] = want;
        return want;
    }

    // Her /api/hud/machine reply -> City's readout markup, or null when there is nothing real. `s` carries the colour levels (none:
    // every value in its plain colour).
    function format(d, s) {
        if (!d || d.ok !== true) return null;
        var gpu = num(d.vram_used_mb) && num(d.vram_total_mb) && d.vram_total_mb > 0; // her readout's test for a graphics card
        var ram = num(d.mem_used_gb) && num(d.mem_total_gb) && d.mem_total_gb > 0 && num(d.mem_pct);
        var vp = gpu ? (d.vram_used_mb / d.vram_total_mb) * 100 : null;
        return (
            cell('CPU', num(d.cpu_pct) ? Math.round(d.cpu_pct) + '%' : '--', grade(s, 'cpu', d.cpu_pct, 70, 85)) +
            cell('RAM', ram ? tenth(d.mem_used_gb) + '/' + tenth(d.mem_total_gb) + ' GB · ' + Math.round(d.mem_pct) + '%' : '--', grade(s, 'ram', ram ? d.mem_pct : null, 70, 85)) +
            cell('GPU', gpu ? (num(d.gpu_pct) ? Math.round(d.gpu_pct) + '%' : '--') : 'N/A', grade(s, 'gpu', gpu ? d.gpu_pct : null, 75, 90)) +
            cell('VIDEO MEM', gpu ? gb(d.vram_used_mb) + '/' + gb(d.vram_total_mb) + ' GB · ' + Math.round(vp) + '%' : 'N/A', grade(s, 'vram', vp, 75, 90)) +
            cell('TEMP', gpu ? (num(d.gpu_temp_c) ? Math.round((d.gpu_temp_c * 9) / 5 + 32) + '°F' : '--') : 'N/A') +
            cell('C: FREE', num(d.disk_c_free_gb) ? Math.round(d.disk_c_free_gb) + ' GB' : '--')
        );
    }

    function show(s, html) {
        s.live = html; // null: the laptop cannot be read
        var want = html || DASHES;
        if (s.el.innerHTML !== want) s.el.innerHTML = want;
    }

    function tick() {
        var s = st;
        if (!s) return Promise.resolve();
        if (s.busy) return s.busy; // a poll never overlaps the last one
        if (s.page.document && s.page.document.hidden) return Promise.resolve(); // none while the tab is hidden
        var ctl = s.page.AbortController ? new s.page.AbortController() : null;
        var to = ctl ? s.page.setTimeout(function () { ctl.abort(); }, TIMEOUT_MS) : 0;
        var req;
        try {
            req = Promise.resolve(s.page.fetch(API, { cache: 'no-store', credentials: 'same-origin', signal: ctl ? ctl.signal : undefined }));
        } catch (e) {
            req = Promise.reject(e);
        }
        s.busy = req
            .then(function (r) { return r && r.ok ? r.json() : null; })
            .then(function (d) { return st === s ? format(d, s) : null; }, function () { return null; })
            .then(function (html) {
                if (st !== s) return; // detached meanwhile
                show(s, html);
            })
            .then(null, function () {}) // never let a stray error reach the page
            .then(function () { s.busy = null; if (ctl) s.page.clearTimeout(to); });
        return s.busy;
    }

    CB.machine = {
        attach: function (page) {
            this.detach();
            var el = page && page.document && page.document.getElementById('sysV');
            if (!el) return false;
            st = { page: page, el: el, timer: 0, busy: null, live: null, streak: {}, level: {} };
            if (!el.innerHTML || /sample/i.test(el.innerHTML)) el.innerHTML = DASHES; // never City's sample numbers, not even at load
            st.timer = page.setInterval(tick, POLL_MS);
            tick();
            return true;
        },
        detach: function () {
            if (!st) return;
            var s = st;
            st = null;
            s.page.clearInterval(s.timer);
            if (s.live) {
                s.live = null;
                try { if (typeof s.page.drawSys === 'function') s.page.drawSys(); } catch (e) { /* City's readout is City's business */ }
            }
        },
        // City's drawSys asks this before each sample draw: true while her real numbers are on the readout.
        isLive: function () { return !!(st && st.live); },
        _format: function (d) { return format(d, null); }, // for the test: plain colours
        _tick: tick, // for the test
    };
})();
