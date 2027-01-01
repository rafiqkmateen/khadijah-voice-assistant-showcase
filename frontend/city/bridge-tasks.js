// The City bridge: Tasks card. Feeds The City's Tasks card (index.html tasksPanel, SPEC C33) with her real open tasks and sends
// every tick, edit, delete, Undo and Add to her real endpoints, exactly as her own card does (frontend\tasks-agenda.js,
// frontend\shell-tools.js): POST /api/tasks/toggle {task}, /edit {task, new}, /delete {task} -> {index}, /restore {task, index},
// /add {task}. Each answer carries her refreshed list ({ok, tasks}); the card is redrawn from that list, never guessed. What he is
// typing in the Add box or in an open edit box stays through such a redraw (keepTyping).
//
// Her list reaches a page only over her WebSocket (message {type:'tasks', tasks:[...]}, services\tasks.py send_tasks). There is
// no GET for it, and her server keeps one socket per browser, owned by the chat bridge, so this bridge never opens one: on attach it
// subscribes with CityBridge.chat.on('tasks', ...) (load bridge-chat.js first, and attach this bridge before CityBridge.chat.attach
// so the list her server sends the moment the socket opens is not missed). Lines that start with the calendar mark
// are her calendar items, not tasks: they are left out here, and City's own week rows (weekEvents over CAL_EV, fed by the calendar
// bridge) show the events under the list.
//
// City asks this bridge, through its small tasksReal() switch (see NOTES-tasks.md), whether the card is hers: while attached, City
// drops its Sample badge and note, hands the card's wiring to CityBridge.tasks.wire(panel) instead of its sample tasksWire(), and
// its typed "add a task" command to CityBridge.tasks.add(text). On attach the sample list is switched off (City's TASKS emptied);
// detach() puts City's sample back.
//
// Plain browser script, no modules. Load after The City's own script (same window), then call CityBridge.tasks.attach(window).
/* global TASKS:writable, taskUndo:writable, TASK_MAX, cur */
(function () {
    'use strict';
    var CB = (window.CityBridge = window.CityBridge || {});
    var CAL = '\u{1F4C5}'; // her calendar lines start with this mark (services\tasks.py CALENDAR_PREFIX)
    var MAX = 400; // her server's limit (services\tasks.py TASK_MAX_CHARS)
    var TIMEOUT_MS = 20000; // as her api() (frontend\core.js)
    var UNDO_MS = 10000; // as hers: the Undo bar goes by itself after 10 s

    var st = null; // { page, sample, seen, sig, unsub, undoTimer, drawing, adding }

    // Her event line's words (shell-engine.js, tasks-agenda.js, shell-tools.js) go to Builder B's CityBridge.frame.event when it is there.
    var event = function (text) {
        try { var f = window.CityBridge && window.CityBridge.frame; if (f && typeof f.event === 'function') f.event(text); } catch (e) { /* B's business */ }
    };

    var mine = function (list) {
        return list.filter(function (t) { return typeof t === 'string' && t && t.indexOf(CAL) !== 0; });
    };
    var maxLen = function () { return typeof TASK_MAX === 'number' ? TASK_MAX : MAX; };
    var tidy = function (s) { return String(s || '').trim().replace(/\s+/g, ' '); };

    // an id for one Add, as her server takes it: 32 characters 0-9 and a-f
    function newId() {
        return Array.prototype.map.call(st.page.crypto.getRandomValues(new Uint8Array(16)), function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join('');
    }

    // POST one change to her server, as her api() does. Resolves with her answer when it says ok and carries the list; otherwise
    // throws, with .status set when her server answered (404 = that task is not in Tasks.md). With an `id`, her server writes the
    // same change sent twice only once (the Add box).
    function post(path, json, id) {
        var page = st.page;
        var headers = { 'Content-Type': 'application/json' };
        if (id) headers['Idempotency-Key'] = id;
        var ctrl = new page.AbortController();
        var timer = setTimeout(function () { ctrl.abort(); }, TIMEOUT_MS);
        return page.fetch(path, {
            method: 'POST',
            headers: headers,
            body: JSON.stringify(json),
            signal: ctrl.signal,
        }).then(function (res) {
            if (!res.ok) { var e = new Error('status ' + res.status); e.status = res.status; throw e; }
            return res.json();
        }).then(function (d) {
            if (!d || !d.ok || !Array.isArray(d.tasks)) throw new Error('no ok');
            return d;
        }).finally(function () { clearTimeout(timer); });
    }

    // Every Add, typed or from the box. One without a yes may still have been saved: the same words sent again keep their id,
    // so they are not written twice.
    function sendAdd(task) {
        var adding = st.adding;
        var id = adding.get(task) || newId();
        adding.set(task, id);
        return post('/api/tasks/add', { task: task }, id).then(function (d) {
            if (adding.get(task) === id) adding.delete(task);
            return d;
        });
    }

    function panelEl() { return st.page.document.getElementById('panel'); }
    function tasksOpen() { var p = panelEl(); return !!p && p.classList.contains('open') && p.dataset.tool === 'tasks'; }

    // A failed change: her words, on City's note line in the card (hers go to her status line and event row).
    function failed(text) {
        var note = tasksOpen() && panelEl().querySelector('.note');
        if (note) note.textContent = text;
    }

    function redraw(page) {
        var p = page.document.getElementById('panel');
        if (p && p.classList.contains('open') && p.dataset.tool === 'tasks') page.tasksPanel();
        if (typeof cur !== 'undefined' && cur && cur.view && cur.view.home && typeof page.buildToday === 'function') page.buildToday();
    }

    // What he is typing in the card, taken before a new list replaces TASKS: the Add form, and the row whose edit box is open (a row
    // waiting on her save is left out: it is drawn fresh from her answer). Returns the function that puts both back after the redraw,
    // the same elements, with the focus and the caret where they were.
    function keepTyping() {
        if (!tasksOpen()) return function () {};
        var p = panelEl();
        var form = p.querySelector('.fld');
        var row = p.querySelector('.tk.editing:not(.busy)');
        var task = row && TASKS[+row.dataset.i][0];
        var box = st.page.document.activeElement;
        if (box !== form.querySelector('input') && !(row && box === row.querySelector('.tkEdit'))) box = null;
        var caret = box && [box.selectionStart, box.selectionEnd, box.selectionDirection];
        return function () {
            p.querySelector('.fld').replaceWith(form);
            if (row) {
                var same = Array.from(p.querySelectorAll('.tkList .tk')).filter(function (r) { return TASKS[+r.dataset.i][0] === task; });
                var now = same.find(function (r) { return r.dataset.i === row.dataset.i; }) || same[0]; // of two with the same words, the one in its old place
                if (now) { row.dataset.i = now.dataset.i; now.replaceWith(row); } else failed('That task is no longer in Tasks.md.');
            }
            if (box && box.isConnected) { box.focus(); box.setSelectionRange(caret[0], caret[1], caret[2]); }
        };
    }

    // Her list arrived (from her socket, or in her answer to one of our changes). The first list is the baseline; a later one from
    // her that differs makes City's Tasks blink, as her menu does ("Tasks updated"); our own changes never blink (quiet).
    function receive(list, quiet) {
        if (!st || !Array.isArray(list)) return;
        var open = mine(list);
        var sig = JSON.stringify(open);
        var changed = st.seen && sig !== st.sig;
        st.seen = true;
        st.sig = sig;
        var putBack = keepTyping(); // reads the old TASKS
        // the task of an Add without a yes was in her list and has left it: the same words are a new task from now on
        st.adding.forEach(function (id, text) {
            if (TASKS.some(function (t) { return t[0] === text; }) && open.indexOf(text) < 0) st.adding.delete(text);
        });
        TASKS = open.map(function (t) { return [t, false]; });
        if (changed && !quiet && typeof st.page.menuChanged === 'function') st.page.menuChanged('tasks');
        if (changed && !quiet) event('Tasks updated');
        st.drawing = true;
        try { redraw(st.page); } finally { st.drawing = false; }
        putBack();
    }

    function onMessage(msg) {
        if (msg && msg.type === 'tasks') receive(msg.tasks);
    }

    function hideUndoLater() {
        clearTimeout(st.undoTimer);
        st.undoTimer = setTimeout(function () {
            taskUndo = null;
            var u = tasksOpen() && panelEl().querySelector('.undo');
            if (u) u.hidden = true;
        }, UNDO_MS);
        return st.undoTimer;
    }

    // The card City just drew (tasksPanel), wired to her endpoints. City calls this in place of its sample tasksWire().
    function wire(panel) {
        if (!st || !panel) return;
        var doc = st.page.document;
        var textOf = function (row) { var t = TASKS[+row.dataset.i]; return t ? t[0] : ''; };

        panel.querySelector('.body').addEventListener('click', function (e) {
            var b = e.target.closest('button[data-a]');
            if (!b) { var tr = e.target.closest('.tk:not(.editing) .tx'); if (tr) b = tr.closest('.tk').querySelector('[data-a="tick"]'); } // the words tick too, as hers
            if (!b) return;
            var row = b.closest('.tk');
            var a = b.dataset.a;
            if (!row || row.classList.contains('busy') || row.classList.contains('editing')) return;
            if (a === 'tick') tick(row, b);
            else if (a === 'del') remove(row);
            else if (a === 'edit') edit(row);
        });
        panel.querySelector('.undo button').addEventListener('click', function (e) { undo(e.currentTarget); }); // it stands under the list, not in it

        function tick(row, box) {
            var task = textOf(row);
            row.classList.add('busy'); // waiting on her save: not struck yet (R-SCR-80)
            post('/api/tasks/toggle', { task: task }).then(function (d) {
                row.classList.remove('busy');
                row.classList.add('done'); box.classList.add('on'); box.setAttribute('aria-checked', 'true'); // saved: now it is struck
                setTimeout(function () { receive(d.tasks, true); }, 400); // struck first, then it leaves, as hers
            }, function (err) {
                row.classList.remove('busy', 'done'); box.classList.remove('on'); box.setAttribute('aria-checked', 'false');
                failed(err.status === 404 ? 'That task is not in Tasks.md (calendar items cannot be ticked).' : 'Could not update Tasks.md.');
            });
        }

        function remove(row) {
            var task = textOf(row);
            row.classList.add('busy');
            post('/api/tasks/delete', { task: task }).then(function (d) {
                taskUndo = { text: task, index: d.index, timer: hideUndoLater() };
                receive(d.tasks, true);
                event('Task deleted');
            }, function (err) {
                row.classList.remove('busy');
                failed(err.status === 404 ? 'That task is no longer in Tasks.md.' : 'Could not update Tasks.md.');
            });
        }

        function undo(btn) {
            if (!taskUndo || btn.disabled) return;
            var u = taskUndo;
            btn.disabled = true;
            post('/api/tasks/restore', { task: u.text, index: u.index }).then(function (d) {
                clearTimeout(st.undoTimer);
                taskUndo = null;
                receive(d.tasks, true);
                event('Task restored');
            }, function () {
                btn.disabled = false;
                failed('Could not restore the task to Tasks.md.');
            });
        }

        function edit(row) {
            var task = textOf(row);
            row.classList.add('editing');
            var tx = row.querySelector('.tx');
            var inp = doc.createElement('input');
            inp.className = 'tkEdit'; inp.maxLength = maxLen(); inp.value = task; inp.setAttribute('aria-label', 'Edit task');
            tx.replaceWith(inp); inp.focus(); inp.select();
            var done = false;
            var cancel = function () { if (done) return; done = true; row.classList.remove('editing'); inp.replaceWith(tx); };
            inp.addEventListener('keydown', function (k) {
                if (k.key === 'Enter') {
                    k.preventDefault();
                    var next = tidy(inp.value);
                    if (!next || next === task) return cancel();
                    done = true;
                    row.classList.add('busy');
                    post('/api/tasks/edit', { task: task, new: next }).then(function (d) { receive(d.tasks, true); }, function (err) {
                        row.classList.remove('busy', 'editing');
                        if (inp.isConnected) inp.replaceWith(tx);
                        failed(err.status === 404 ? 'That task is no longer in Tasks.md.' : 'Could not update Tasks.md.');
                    });
                } else if (k.key === 'Escape') { k.preventDefault(); k.stopPropagation(); cancel(); }
            });
            inp.addEventListener('blur', function () { if (!st || !st.drawing) cancel(); }); // a redraw takes the box out for a moment: not a click away
        }

        var form = panel.querySelector('.fld');
        form.addEventListener('submit', function (e) {
            e.preventDefault();
            var input = form.querySelector('input');
            var btn = form.querySelector('button');
            var task = tidy(input.value).slice(0, maxLen());
            if (!task || (btn && btn.disabled)) return;
            if (btn) btn.disabled = true;
            sendAdd(task).then(function (d) {
                if (tidy(input.value).slice(0, maxLen()) === task) input.value = ''; // other words typed meanwhile stay
                receive(d.tasks, true);
                event('Task added');
                var i = tasksOpen() && panelEl().querySelector('.fld input');
                if (i && !panelEl().querySelector('.tkEdit')) i.focus(); // an edit he opened meanwhile stays open
            }, function () {
                failed('Could not add the task to Tasks.md.');
            }).finally(function () { if (btn && btn.isConnected) btn.disabled = false; });
        });
    }

    // City's typed "add a task ..." command, sent to her Add.
    function add(text) {
        if (!st) return;
        var task = tidy(text).slice(0, maxLen());
        if (!task) return;
        sendAdd(task).then(function (d) { receive(d.tasks, true); event('Task added'); }, function () {
            failed('Could not add the task to Tasks.md.');
        });
    }

    function attach(page) {
        if (st) detach();
        page = page || window;
        if (typeof page.tasksPanel !== 'function' || typeof TASKS === 'undefined') return false; // not The City
        st = {
            page: page,
            sample: TASKS.map(function (t) { return t.slice(); }),
            seen: false, sig: '', unsub: null, undoTimer: null, drawing: false,
            adding: new Map(), // Adds without a yes yet: words -> id
        };
        TASKS = []; // the sample is off; her list fills it when her socket sends it
        taskUndo = null;
        var chat = page.CityBridge && page.CityBridge.chat;
        if (chat && typeof chat.on === 'function') st.unsub = chat.on('tasks', onMessage); // the one socket, the chat bridge's
        redraw(page);
        return true;
    }

    function detach() {
        if (!st) return;
        var s = st;
        st = null;
        if (typeof s.unsub === 'function') s.unsub();
        clearTimeout(s.undoTimer);
        TASKS = s.sample;
        taskUndo = null;
        redraw(s.page);
    }

    CB.tasks = {
        attach: attach,
        detach: detach,
        isLive: function () { return !!st; },
        receive: function (list) { receive(list); },
        onMessage: onMessage,
        wire: wire,
        add: add,
    };
})();
