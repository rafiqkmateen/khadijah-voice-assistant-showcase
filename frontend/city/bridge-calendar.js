// The City bridge: Calendar card. Feeds The City's Calendar card (its month grid, "Coming up" list, New event, Change event and
// Delete) from her real calendar, through the same server routes her own Calendar screen uses (frontend\tasks-agenda.js):
//   GET  /api/calendar/month?year=&month=   one month of events, read live (her calLoadMonth)
//   POST /api/calendar/refresh              drop the kept copy and ask Google again (her calRefresh)
//   POST /api/calendar/event                new event (her form's JSON shape, and new_id: its id, made here)
//   POST /api/calendar/event/update         change event, by her event id
//   POST /api/calendar/event/delete         delete event, by her event id
//   POST /api/calendar/event/brief          a short text on one event, by her event id (changes nothing)
//
// City keeps drawing everything (its look, its form, its own checks, the two-press Delete). The bridge only supplies the events
// (City's CAL_EV) and does the server work when City hands it a save, a delete, a refresh or a month to read, through the small
// hook City gets for it (`calLive`, see tests\test_city_bridge_calendar.patch.txt). Until her server answers once, calLive stays
// null and no event is shown: City's sample events are put away as the bridge attaches (never shown as hers, audit fix
// 2026-11-15) and City's card says it is reading. City asks for a read at once when Calendar opens (readNow); otherwise the
// bridge retries quietly every minute. Detach puts City's sample back.
//
// Plain browser script, no modules. Load after The City's own script, then call CityBridge.calendar.attach(window).
(function () {
    'use strict';
    var CB = (window.CityBridge = window.CityBridge || {});
    var MONTH = '/api/calendar/month';
    var REFRESH = '/api/calendar/refresh';
    var ADD = '/api/calendar/event';
    var UPDATE = '/api/calendar/event/update';
    var DELETE = '/api/calendar/event/delete';
    var BRIEF = '/api/calendar/event/brief';
    var RELOAD_MS = 5 * 60 * 1000; // her month is read again once it is five minutes old (tasks-agenda.js CAL_RELOAD_MS)
    var CHECK_MS = 60 * 1000; // checked each minute, as hers; also the quiet retry while her server is unreachable
    var TIMEOUT_MS = 20000; // as her api() helper
    var BRIEF_MS = 60000; // a brief alone: her server asks Google and then an AI, which has 20 s of its own
    var FAIL = 'The calendar could not be changed. Try again.'; // her form's line when the server gives no note
    var NOT_LOADED = 'The calendar could not be loaded.'; // any failed read (R-SCR-79); City's card takes it from here too
    var ADDED = 'The first event was added. Save now adds this one as another event.'; // for a new form of the same day that started empty
    // For the new form itself, once its event is known to be in the calendar (R-SCR-79): by its title, if that fits. NAME_MAX: measured at
    // 1707 x 932, that many of the widest letter fill one row of the form's line, and the whole line then takes two rows at most.
    var NAME_MAX = 24;
    var added = function (name) { return (name && name.length <= NAME_MAX ? name : 'The event') + ' was added. Save now changes it to these words.'; };
    var SAVED = 'The first change was saved. This one is not saved yet.';
    var STILL = 'Still saving the change before this one. Press again in a moment.'; // pressed while a change is on its way
    var SAVING = 'This is being saved now.'; // pressed again on what is on its way itself
    var NO_BRIEF = 'The brief did not come back. Try again.'; // no answer at all, or one without a note
    var NO_ANSWER = 'No answer came. It may be saved: check the day before saving again.';
    var NO_ANSWER_DELETE = 'No answer came. It may be deleted: check the day before trying again.';
    // Her server's notes (services\google_calendar.py) that mean that a change was not made: it was never sent to Google, or Google
    // turned it down. A 4xx status means the same. Any other refusal, or one not known here, leaves it open whether it was made.
    var TURNED_DOWN = /^(Calendar is turned off|Google Calendar is not connected|config\.json could not be read|No calendar to use|The Google (key|sign-in package)|Google did not accept|Google asked for a pause)/;
    var LABEL = {}; // her event line's words for a change she confirmed (tasks-agenda.js finish)
    LABEL[ADD] = 'Calendar event added';
    LABEL[UPDATE] = 'Calendar event changed';
    LABEL[DELETE] = 'Calendar event deleted';
    // The event line is Builder B's (CityBridge.frame.event); a line goes there only when it is on the page.
    var event = function (text) {
        try { var f = window.CityBridge && window.CityBridge.frame; if (text && f && typeof f.event === 'function') f.event(text); } catch (e) { /* B's business */ }
    };

    // months: read since the last refresh; old: read before it, kept until a refresh works, and longer for a far month that this refresh
    // did not bring (readAll); readAt: when a month was last read well, 'hhmm'; oldTime: that time, for the months kept longer;
    // failedAt: the last read failed, when; failedGen: in which refresh (gen);
    // away: Google's own note, when her server answered without Google's events; part: the events it sent all the same, of her other
    // calendars, for a month never read; readNo: the running number (seq) of the read a month came from. All go by month, 'YYYY-MM'.
    // saved: by event id, a change her server has confirmed and no read has shown yet, in her event shape.
    // sending: the one change on its way { key: its form, path, id: its event }; held: the Delete button pressed meanwhile; kept: the
    // words of a change on its way, by its event, or refused, by its form { vals, was: its event as it was then, fresh, sent: for the
    // unanswered change of a new event, the event as that would make it, may: as in unsure, asked: that event as it was sent, without its id, next: the words
    // that wait behind these }, for when that form is opened again (words), or a second new form of that day is saved or put away (back).
    // unsure: by event id, the event as each change of it that got no answer would make it, since the last yes: it may be any of these.
    // silent: by event id, a new event that got no answer, as `asked` in kept, until a read shows whether it is there (found).
    // due: a change of his own has not been followed by a whole read yet (show).
    // fresh: the event of the open new form, from its first Save on, else null { id: made here, so that Google knows the same event sent
    // twice; first: what was sent first with it and may be stored { sent, name }; made: it is in the calendar; maybe: no answer came }.
    // The id goes wherever the words go: a form that starts empty is another event (words), one that gets words back has theirs.
    var st = null; // { page, sample, months: {'YYYY-MM': [her events]}, old, readAt, oldTime, part, failedAt: {'YYYY-MM': ms}, failedGen, away, readNo, seq, saved, sending, held, kept, unsure, fresh, due, info, gen, loading: {}, loadedAt, timer, live }

    var pad = function (n) { return (n < 10 ? '0' : '') + n; };
    var dayKey = function (d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); };
    var monthKey = function (y, m) { return y + '-' + pad(m + 1); };
    var shiftDay = function (k, n) { var p = k.split('-'); return dayKey(new Date(+p[0], +p[1] - 1, +p[2] + n)); };
    var hhmm = function (t) { return /^\d\d:\d\d$/.test(t || '') ? t.replace(':', '') : ''; }; // "09:30" -> "0930"
    var hhmmOf = function (d) { return pad(d.getHours()) + pad(d.getMinutes()); };
    var colon = function (t) { return /^\d{4}$/.test(t || '') ? t.slice(0, 2) + ':' + t.slice(2) : ''; }; // "0930" -> "09:30"

    // City's own state lives in its script's top-level bindings (CAL_EV, calState, cur), which a later script in the same page
    // reaches by name; window.calLive and window.calPanel are plain page properties.
    function cityReady(page) {
        return typeof CAL_EV !== 'undefined' && typeof calState !== 'undefined' && typeof page.calPanel === 'function' &&
            'calLive' in page && !!page.document.getElementById('panel');
    }
    function setEvents(list) { CAL_EV = list; }
    function panelEl() { return st.page.document.getElementById('panel'); }
    function calendarOpen() { var p = panelEl(); return p.classList.contains('open') && p.dataset.tool === 'calendar'; }
    function redraw() {
        if (calendarOpen()) return st.page.calPanel();
        // Tasks lists this week's events under her tasks: those rows alone are drawn again, never a task that is being typed or changed
        var p = panelEl();
        if (p.classList.contains('open') && p.dataset.tool === 'tasks' && typeof st.page.tasksWeek === 'function') st.page.tasksWeek();
    }
    function homeAgain() {
        if (typeof cur !== 'undefined' && cur && cur.view && cur.view.home && typeof st.page.buildToday === 'function') st.page.buildToday();
    }

    // One of her events (services\calendar_shape.py) -> one City event. A timed event that ends at exactly midnight stays in its
    // own day, as her grid does (calByDay); City keeps its end as 2400 so its form saves it unchanged, and shows it as 0000
    // (R-SCR-79, City's calRow). `ro`: Google cannot change it; `rep`: it repeats; `link`: it came from a read-only link, which
    // gives a title and a time only (services\calendar_agenda.py): no `location` key at all.
    function toCity(ev, n, editable) {
        var a = ev.start_date || '';
        if (!/^\d{4}-\d\d-\d\d$/.test(a)) return null;
        var b = /^\d{4}-\d\d-\d\d$/.test(ev.end_date || '') ? ev.end_date : a;
        var t0 = ev.all_day ? '' : hhmm(ev.start_time), t1 = ev.all_day ? '' : hhmm(ev.end_time);
        if (t0 && t1 === '0000' && b > a) { b = shiftDay(b, -1); t1 = '2400'; }
        if (b < a) b = a;
        return {
            id: ev.id ? String(ev.id) : 'her-' + n, herId: ev.id ? String(ev.id) : '', date: a, end: b, t0: t0, t1: t0 ? t1 : '',
            title: String(ev.summary || ''), where: String(ev.location || ''), notes: String(ev.description || ''),
            ro: !(editable && ev.editable && ev.id), rep: !!ev.recurring, link: !('location' in ev)
        };
    }

    var monthOf = function (ev) { return String(ev.start_date || '').slice(0, 7); }; // the month it starts in

    // Every month read so far, as City's event list. An event with an id stands once: a change just confirmed (st.saved) goes before
    // any read, else the month read last has the say. The month it starts in may also speak against it: read later and without the
    // event, that month says it was moved or deleted elsewhere. No other month may, as Google leaves an event that ends at midnight
    // out of the next month. Two months are read side by side: if he moves the event on his phone at that very moment, the last
    // answer wins, and the next refresh puts it right. An event without an id is known by its start and its title.
    function rebuild() {
        var seen = {}, out = [], n = 0, all = Object.assign({}, st.part, st.old, st.months), last = {};
        var no = function (k) { return st.months[k] || st.old[k] ? st.readNo[k] : 0; };
        var add = function (ev, k) { // k: the month whose state says whether it can be changed
            var tag = ev.id || '|' + (ev.start_iso || ev.start_date) + '|' + (ev.summary || '');
            if (seen[tag]) return;
            seen[tag] = 1;
            var e = toCity(ev, n++, st.info.google === 'ok' && !st.away[k]);
            if (e) out.push(e);
        };
        var months = Object.keys(all).sort();
        months.forEach(function (k) {
            all[k].forEach(function (ev) { if (ev.id && (!last[ev.id] || no(k) > no(last[ev.id]))) last[ev.id] = k; });
        });
        Object.keys(st.saved).forEach(function (id) { add(st.saved[id], monthOf(st.saved[id])); });
        months.forEach(function (k) {
            all[k].forEach(function (ev) { if (!ev.id || (last[ev.id] === k && no(monthOf(ev)) <= no(k))) add(ev, k); });
        });
        setEvents(out);
    }

    // Takes an event out of all that is known, so that no older copy of it can come back when the next read fails.
    function forget(id) {
        [st.months, st.old, st.part].forEach(function (read) {
            Object.keys(read).forEach(function (k) { read[k] = read[k].filter(function (x) { return String(x.id || '') !== id; }); });
        });
        delete st.saved[id];
    }

    // A read after "No answer came" that brings the event of the open new form is its yes: the form says so in the same step, before a
    // Save can be pressed on it. An older copy of the event (st.old) proves nothing about a change that was not answered.
    // The first read that brings an event whose change got no answer before it was ever read says what it was then (was).
    function found() {
        var f = st.fresh, ev = null;
        Object.keys(st.kept).forEach(function (id) { var k = st.kept[id]; if (k.sent && !k.was) k.was = asItIs(id); });
        Object.keys(st.silent).forEach(function (id) {
            var asked = st.silent[id], there = Object.keys(st.months).some(function (k) { return st.months[k].some(function (x) { return String(x.id || '') === id; }); });
            if (there) letGo(asked, id);
            if (there || st.months[JSON.parse(asked).start_date.slice(0, 7)]) delete st.silent[id];
        });
        if (!f || !f.maybe || st.sending || !calState.form || calState.form.id) return;
        Object.keys(st.months).forEach(function (k) { ev = ev || st.months[k].find(function (x) { return String(x.id || '') === f.id; }); });
        if (!ev) return;
        f.made = true;
        f.maybe = false;
        tell(added(String(ev.summary || '')));
    }

    // An event as it was sent, without its id: two of them are the same text when every field is the same.
    function asks(sent, id) { return sent.replace(id, ''); }
    // He typed a refused event again and that one is in the calendar: the refused words do not come back, as one more Save of them would
    // add a twin. Words that differ in any field stay, also those that wait behind the ones let go.
    // id: the event that is there, whose own words are not meant.
    function letGo(asked, id) {
        var rest = function (k) {
            if (!k) return null;
            k.next = rest(k.next);
            return k.asked === asked && !(k.fresh && k.fresh.id === id) ? k.next : k;
        };
        Object.keys(st.kept).forEach(function (key) {
            var left = rest(st.kept[key]);
            if (left) st.kept[key] = left; else delete st.kept[key];
        });
    }

    // The same event was sent as another one and got no answer: whether these words are to come back is not known yet.
    function mayBeThere(k) {
        return Object.keys(st.silent).some(function (id) { return st.silent[id] === k.asked && !(k.fresh && k.fresh.id === id); });
    }

    // What is known of one month: 'reading' (never read, its first answer is awaited), 'failed' (never read, its last read failed),
    // 'read', or 'old' (read before, but the last refresh of it failed). With nothing attached City shows its sample: 'read'.
    function monthState(y, m) {
        if (!st) return 'read';
        if (!st.live) return st.failed ? 'failed' : 'reading';
        var k = monthKey(y, m), bad = !!st.failedAt[k];
        if (st.months[k] || st.old[k]) return bad ? 'old' : 'read';
        return bad ? 'failed' : 'reading';
    }
    // "Coming up" lists what is left of this month and the next, whichever month is shown: the worse of the two.
    function thisAndNext() {
        var now = new Date(), nx = new Date(now.getFullYear(), now.getMonth() + 1, 1);
        return [[now.getFullYear(), now.getMonth()], [nx.getFullYear(), nx.getMonth()]];
    }
    function comingState() {
        var two = thisAndNext().map(function (w) { return monthState(w[0], w[1]); });
        return ['failed', 'reading', 'old'].find(function (s) { return two.indexOf(s) >= 0; }) || 'read';
    }

    // The card's foot, for a month. The heading already says a month never read could not be loaded: the foot does not
    // say it again, it has only what the heading does not (Google's own note, or that "Coming up" is from before).
    function note(y, m) {
        if (!st) return '';
        var s = monthState(y, m), away = st.away[monthKey(y, m)];
        if (s === 'old') return (away || NOT_LOADED) + ' The refresh failed; these events are from the last good read.';
        return [s === 'failed' ? away : googleNote(), comingState() === 'old' ? 'Coming up: the last refresh failed.' : ''].filter(Boolean).join(' ');
    }
    function googleNote() {
        var i = st.info;
        if (!i.google) return ''; // no month read yet
        if (i.google === 'off') return 'Google Calendar is not connected, so events can be read but not changed.';
        return 'Your Google Calendar' + (i.calendar ? ' (' + i.calendar + ')' : '') + '. Saving, changing and deleting here change it there.' + (i.note ? ' ' + i.note : ''); // an extra calendar that could not be read is named
    }

    // opts: json (sent as a POST), or method; wait: how long, when not TIMEOUT_MS
    function call(path, opts) {
        var page = st.page, ctrl = page.AbortController ? new page.AbortController() : null;
        var timer = ctrl ? page.setTimeout(function () { ctrl.abort(); }, (opts && opts.wait) || TIMEOUT_MS) : null;
        var init = { method: opts && opts.json ? 'POST' : (opts && opts.method) || 'GET' };
        if (ctrl) init.signal = ctrl.signal;
        if (opts && opts.json) { init.headers = { 'Content-Type': 'application/json' }; init.body = JSON.stringify(opts.json); }
        return page.fetch(path, init).then(function (res) {
            return res.json().catch(function () { return {}; }).then(function (body) {
                if (!res.ok || !body || body.ok === false) { var err = new Error('status ' + res.status); err.body = body; err.status = res.status; throw err; }
                return body;
            });
        }).finally(function () { if (timer) page.clearTimeout(timer); });
    }

    // An answer that is cut off, or without what her server always sends (a list of events, and how Google is), is a failed read and
    // never a month with nothing in it. A step of its own before the answer is used, so that it ends as every other failed read does.
    function checked(d) {
        if (!Array.isArray(d.events) || ['ok', 'off', 'error'].indexOf(d.google) < 0) throw new Error('not a month');
        return d;
    }

    function readMonth(y, m, gen) {
        var k = monthKey(y, m);
        if (st.loading[k]) return st.loading[k];
        var p = call(MONTH + '?year=' + y + '&month=' + (m + 1)).then(checked).then(function (d) {
            if (!st || gen !== st.gen) return false;
            var events = d.events;
            if (d.google === 'error') { // Google's own events are missing: not a read of the month (R-SCR-79)
                st.failedAt[k] = Date.now();
                st.failedGen[k] = gen;
                st.away[k] = d.note || 'Google Calendar could not be reached.';
                if (!st.old[k]) st.part[k] = events;
                return true;
            }
            var now = new Date();
            if (!Object.keys(st.old).length && !Object.keys(st.months).length) calState.updated = hhmmOf(now); // the first good read
            st.months[k] = events;
            st.readNo[k] = ++st.seq;
            st.readAt[k] = hhmmOf(now);
            delete st.oldTime[k];
            // a confirmed change ends here: this read holds the event, or is of the month it starts in and says it is gone
            Object.keys(st.saved).forEach(function (id) {
                if (monthOf(st.saved[id]) === k || events.some(function (x) { return String(x.id || '') === id; })) delete st.saved[id];
            });
            delete st.part[k];
            delete st.away[k];
            delete st.failedAt[k];
            if (!st.info.google || (y === now.getFullYear() && m === now.getMonth())) {
                st.info = { google: d.google, calendar: d.calendar || '', note: d.note || '' };
            }
            return true;
        }, function (e) {
            if (st && gen === st.gen) { st.failedAt[k] = Date.now(); st.failedGen[k] = gen; delete st.away[k]; }
            throw e;
        }).finally(function () { if (st && st.loading[k] === p) delete st.loading[k]; });
        st.loading[k] = p;
        return p;
    }

    // This month, the next (so "Coming up" reaches past the month's end) and the one on screen; `fresh` asks for all of it anew and
    // keeps what was read until the answers are in, so a refresh that fails takes nothing off the card. A far month that he stepped to
    // while it ran is not among them: it keeps what it has while its own read runs, when that failed in this refresh, or while it is on
    // the screen, and is asked for once more. Once he has left it the next full read lets it go.
    // `background`: a read nobody on the screen asked for (the five-minute read, her agenda push); if it finds the calendar
    // changed, City blinks the Calendar menu entry (its own menuChanged, which blinks only while the card is closed), as hers does.
    // Sorted, and without City's made-up ids: the same events in another order are not a change. Only the months of that read (want)
    // count: any other month read before is let go by the next full read, and that is not a change either.
    var sig = function (want) {
        return CAL_EV.filter(function (e) {
            return want.some(function (w) { var k = monthKey(w[0], w[1]); return e.date < k + '-99' && e.end >= k; });
        }).map(function (e) { return e.herId + e.date + e.t0 + e.title; }).sort().join('|');
    };
    // What the card says beside her events. A failed read redraws the card only when this changes, not on every failure.
    function says() { return [monthState(calState.y, calState.m), comingState(), note(calState.y, calState.m)].join('|'); }
    function blink(changed, background) {
        if (background && changed() && typeof st.page.menuChanged === 'function') st.page.menuChanged('calendar');
    }
    function readAll(fresh, background, again) {
        var want = thisAndNext().concat([[calState.y, calState.m]]), said = says();
        var before = st.live ? sig(want) : null, changed = function () { return before !== null && before !== sig(want); };
        if (fresh) { st.gen++; st.old = Object.assign({}, st.old, st.months); st.months = {}; st.loading = {}; }
        var now = new Date(), gen = st.gen;
        // every month is waited for, so one that fails does not hide what another one brought
        return Promise.all(want.map(function (w) {
            return readMonth(w[0], w[1], gen).then(function () { return null; }, function (e) { return e; });
        })).then(function (errors) {
            if (!st || gen !== st.gen) return false;
            var error = errors.find(Boolean);
            if (error) {
                readFailed(said, changed, background, again);
                throw error;
            }
            st.failed = false;
            st.loadedAt = Date.now();
            // Google not reached for one of them: what was read before stays, and so does its time
            var away = want.some(function (w) { return st.failedAt[monthKey(w[0], w[1])]; });
            if (!away) {
                var stay = Object.keys(Object.assign({}, st.old, st.part, st.failedAt)).filter(function (k) {
                    return !st.months[k] && (st.loading[k] || (st.failedAt[k] && st.failedGen[k] === gen) || k === monthKey(calState.y, calState.m));
                });
                ['old', 'part', 'failedAt', 'away'].forEach(function (what) {
                    var left = {};
                    stay.forEach(function (k) { if (st[what][k]) left[k] = st[what][k]; });
                    st[what] = left;
                });
                st.oldTime = {};
                Object.keys(st.old).forEach(function (k) { st.oldTime[k] = st.readAt[k]; });
                calState.updated = hhmmOf(now);
            }
            rebuild();
            found();
            goLive();
            blink(changed, background);
            // a confirmed change that still waits: its month was not among these, so it is asked for once
            if (!away) Object.keys(st.saved).forEach(function (id) { var p = monthOf(st.saved[id]).split('-'); api.want(+p[0], +p[1] - 1, true); });
            var news = says() !== said;
            if (st.due || arrived(said)) show();
            if (!away && calendarOpen()) api.want(calState.y, calState.m, true); // a far month: its one more try
            if (!away) st.due = false;
            homeAgain();
            if (away && news && !again) quietly(readAll(false, background, true)); // once more, as after a failed read
            return true;
        });
    }

    // Any failed read, as her tasks-agenda.js calLoadMonth: an error answer, no answer at all, or no answer within TIMEOUT_MS (the
    // read is cut off): City's card says it could not be loaded (R-SCR-79), never "reading" for ever. The quiet one-minute retry
    // goes on, and the first good read puts her calendar back. Once her calendar is in, a month read before keeps its events and
    // the time of that read, the foot says the refresh failed, and nothing can be added to it until a read works again.
    // The first time that a read fails it is tried once more at once (`again`), so one lost answer does not leave the card as it was
    // for minutes. After a second failure it is asked again each minute from the time that the last answered read is five minutes old
    // (each minute from the start if none was ever answered). An answer without Google's events counts as answered here: the next
    // full read is five minutes after it.
    function readFailed(said, changed, background, again) {
        if (!st.live) st.failed = true;
        else { rebuild(); found(); blink(changed, background); }
        var other = changed(), news = says() !== said;
        if (inForm() ? st.due || arrived(said) : other || news) show();
        if (other) homeAgain();
        if (st.live && news && !again) quietly(readAll(false, background, true));
    }

    function quietly(p) { return p.catch(function () { return false; }); } // her server unreachable: City stays as it is

    // Whether an event can be added in a month: only when Google can be changed and that month is read, so not while its first read
    // or its last refresh is missing (it would look saved and could not be shown).
    function addable(y, m) { return !!st && st.info.google === 'ok' && monthState(y, m) === 'read'; }

    // The hook City calls (window.calLive). Present only while her calendar is live. Its note and canAdd are those of the month on
    // screen, worked out as City asks, so one month's failure never stays beside another month that reads well. canAddOn goes by the
    // day itself ('YYYY-MM-DD'), which can be of another month than the one on screen ("Coming up"). The day of the open new form that
    // was sent once can always be clicked, to check it: that form stays, and its id with it.
    var api = {
        get note() { return note(calState.y, calState.m); },
        // when a far month kept longer than the others was read (oldTime), 'hhmm'; of any other month the card's own time holds
        timeOf: function (y, m) { return st ? st.oldTime[monthKey(y, m)] : ''; },
        noteOf: note, // the same for the month in the heading, which can be another one past midnight (calMonth)
        get canAdd() { return addable(calState.y, calState.m); },
        canAddOn: function (day) {
            var p = String(day || '').split('-'), f = calState.form;
            return addable(+p[0], +p[1] - 1) || !!(day && st && st.fresh && f && !f.id && f.date === day);
        },
        // City asks for the month on screen each time it has drawn it. A month that just failed is left alone for a minute, or the
        // redraw after a failure would ask her server again at once, over and over; it is read again when he moves back to it after
        // that, or by the next full read. `now`: without that wait, for the one more try after a full read (readAll).
        want: function (y, m, now) {
            var k = monthKey(y, m);
            if (!st || st.months[k] || st.loading[k]) return;
            if (!now && st.failedAt[k] && Date.now() - st.failedAt[k] < CHECK_MS) return;
            var gen = st.gen, said = says();
            quietly(readMonth(y, m, gen).then(function (ok) {
                if (!ok || !st || gen !== st.gen) return;
                rebuild();
                found();
                if (((calState.y === y && calState.m === m) || says() !== said) && arrived(said)) show();
            }, function (e) {
                if (st && gen === st.gen && says() !== said && arrived(said)) show();
                throw e;
            }));
        },
        refresh: function (btn) {
            if (!st) return;
            btn.disabled = true;
            quietly(call(REFRESH, { method: 'POST' })).then(function () { return quietly(readAll(true)); }).then(function () {
                if (btn.isConnected) btn.disabled = false; // still the same button: the card is not drawn again while the form is open
            });
        },
        // With an id it is always a change of that event, also when the event has left the list since the form was opened (its month
        // is no longer among those read): sent as a new event it would stand in his calendar twice. A no of her server shows in the form.
        // A new form is a new event, sent with an id of its own, until that is known to be in the calendar; from then on it is a change.
        save: function (id, rec, form) {
            var all = !rec.t0, endD = rec.end || rec.date, endT = rec.t1;
            if (!all && endT === '2400') { endD = shiftDay(endD, 1); endT = '0000'; }
            var json = {
                title: rec.title, all_day: all, start_date: rec.date, start_time: all ? '' : colon(rec.t0),
                end_date: endD, end_time: all ? '' : colon(endT), location: rec.where || '', description: rec.notes || ''
            };
            var fresh = id ? null : st.fresh || { id: newId(), first: null, made: false, maybe: false };
            var change = Object.assign({ id: id || fresh.id }, json), known = eventOf(change.id);
            var changed = function () { // a new event shows only once it is read, a change at once
                forget(change.id);
                st.saved[change.id] = Object.assign({ summary: json.title, editable: true, recurring: !!(known && known.rep) }, change);
                rebuild();
            };
            if (id || fresh.made) send(UPDATE, change, form, rec.title, changed, fresh);
            else send(ADD, Object.assign({ new_id: fresh.id }, json), form, rec.title, changed, fresh, change);
        },
        // Pressed while another change is on its way, the button goes on saying "Press again to delete" until that one has ended.
        remove: function (id, btn) {
            if (st.sending) { st.page.clearTimeout(calState.armT); st.held = btn; }
            send(DELETE, { id: id }, btn.closest('form'), (eventOf(id) || {}).title, function () { forget(id); rebuild(); });
        },
        // "Brief me" on a saved event: her server reads the event itself, so only its id goes. It never fails: what comes is
        // { event: in City's shape, text, note, sent, notes, tasks }, or { note } alone when there is no event to show.
        brief: function (id) {
            return call(BRIEF, { json: { id: id }, wait: BRIEF_MS }).then(function (d) {
                var ev = toCity(d.event, 0, true);
                if (!ev) throw new Error('not an event');
                return { event: ev, text: d.brief || '', note: d.note || '', sent: !!d.sent, notes: d.notes || [], tasks: d.tasks || [] };
            }).catch(function (e) { return { note: (e && e.body && e.body.note) || NO_BRIEF }; });
        },
        // City asks for the words a form starts with when it is opened anew. While a change of that event is on its way they are the
        // words sent: with the old day in it, one more Save would undo the change. Of a refused change they come back once, with the
        // line that says so, and only while its event still is what it was then (if a new event was not read by then, that is not known),
        // or what an earlier change of his own that got no answer turns out to have made of it.
        // If their event was added, that line says what Save will do: a form never changes an event that he was not told of in it.
        // While a new form is being saved, the refused words of another event of that day wait: its answer goes to the open form of that day.
        words: function (key) {
            st.fresh = null;
            var k = st.kept[key];
            if (!k) return null;
            if (st.sending && st.sending.id === key) return Object.assign({}, k.vals);
            if ((st.sending && st.sending.key === key) || mayBeThere(k)) return null;
            delete st.kept[key];
            if (k.next) st.kept[key] = k.next;
            var now = asItIs(k.fresh ? k.fresh.id : key);
            if (k.sent === now || (!(k.fresh && !k.was) && k.was !== now && k.may.indexOf(now) < 0)) return k.next ? api.words(key) : null;
            st.fresh = k.fresh || null;
            return Object.assign({}, k.vals, st.fresh && st.fresh.made ? { err: changes(st.fresh) } : null);
        },
        // A new form was saved or put away: refused words that waited behind it come back in a form of their own, with their own id. Only on a
        // card drawn without a form, or calKeep would read the boxes of the old one into it; never over another form or the list of a day; and
        // never for an event's own form, which he would have just put away.
        back: function (key) {
            if (key.indexOf('new:') || !st.kept[key] || !calendarOpen() || calState.form || calState.pick) return;
            var vals = api.words(key);
            if (!vals) return;
            calState.form = { id: null, date: key.slice(4), vals: vals };
            st.page.calPanel();
        }
    };

    function goLive() {
        if (!st.live) { st.live = true; st.page.calLive = api; }
    }

    // an id for a new event, as Google takes it (small letters a to v and digits): 32 characters 0-9 and a-f
    function newId() {
        return Array.prototype.map.call(st.page.crypto.getRandomValues(new Uint8Array(16)), function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join('');
    }

    // a form that is on the screen, not one that waits behind the list of a day
    function inForm() { return calState.form && !calBehind(calState.form); }
    // which form is open, in the words of City's data-key
    function openForm() { var f = calState.form; return f && (f.id || 'new:' + f.date); }
    function listed(id) { return CAL_EV.find(function (x) { return x.id === id; }); }
    function eventOf(id) { return listed(id) || (calState.form && calState.form.ev); }
    // without `ro`: that Google is away for a while is no change of the event
    function asItIs(id) { var e = listed(id); return e ? JSON.stringify(Object.assign({}, e, { ro: false })) : ''; }
    function changes(fresh) { return added((listed(fresh.id) || { title: fresh.first.name }).title); } // by the title it has now

    // Writes the red line of the open form. It is kept with the form's words, so it outlives a redraw.
    function tell(line) {
        var f = calState.form, el = panelEl().querySelector('.calForm');
        if (el && el.dataset.key === openForm()) el.querySelector('.err').textContent = line;
        if (f && f.vals) f.vals.err = line;
    }
    // Draws the whole card, or the days, the count and the foot alone while a form is open: at the yes, at the reads after a change of his
    // own until one of them is whole (st.due), and when a month that had nothing to show was read or could not be (arrived). No other read
    // draws anything while a form is open.
    function show() {
        if (inForm() && calendarOpen()) st.page.calMonth(); else redraw();
    }
    // A read may draw: no form is on the screen, or the month there was being read or had failed (said: says() before) and that changed.
    function arrived(said) { return !inForm() || (/^(reading|failed)/.test(said) && says() !== said); }
    function readAfter() { st.due = true; quietly(readAll(true)); }

    // A save or delete: her server first, one at a time; a press meanwhile sends nothing and the form says so. The form closes and
    // the month is read again only when the server says yes, as her form does (tasks-agenda.js finish), and only if nothing was
    // changed in it since: else it stays with those words, and says that they are not saved. After a delete it always closes.
    // On a no, the form stays with her server's line under it. A form of another event opened while the answer was awaited stays
    // as it is; a no then goes to the event line, with the title. No answer at all is not a no, nor is a refusal that leaves it open
    // whether the change was made (TURNED_DOWN): it may have been.
    // fresh: the event of a new form (st.fresh). If its id is already there (409) it was added before, so these words are its change: it is
    // sent at once, in this same save, when they are the words first sent; else the form says so first, and the next Save sends it (R-SCR-79).
    // onOk: what follows the yes to a change. last: what was sent last; id: the event it is about.
    function send(path, json, form, title, onOk, fresh, change) {
        if (!st) return;
        var own = st, mine = openForm(), now = st.page.calKeep();
        if (st.sending) {
            tell(path !== DELETE && st.sending.path !== DELETE && st.sending.key === mine && !now.typed ? SAVING : STILL);
            return;
        }
        var buttons = Array.prototype.slice.call(form.querySelectorAll('button'));
        var words = Object.assign({}, now, { err: '', typed: false }), text = st.page.calWords(words);
        calState.base = text;
        now.typed = false;
        tell('');
        if (fresh) st.fresh = fresh;
        var last = path, id = json.id || fresh.id, sent = JSON.stringify(change), begun = path === ADD && !fresh.first, was = asItIs(id);
        var made = JSON.stringify(toCity(Object.assign({ summary: title, editable: true, recurring: !!(eventOf(id) || {}).rep }, change || json), 0, true));
        var may = (st.unsure[id] || []).filter(function (x) { return x !== made; }); // what earlier silences may have made of it
        var asked = asks(sent || JSON.stringify(json), id); // the event alone, to compare with refused words that wait (letGo)
        if (begun) fresh.first = { sent: sent, name: title };
        st.sending = { key: mine, path: path, id: id };
        delete st.kept[id];
        if (path === UPDATE) st.kept[id] = { vals: words };
        buttons.forEach(function (b) { b.disabled = true; });
        // the change has ended: true if a Delete pressed meanwhile now waits for its one more press
        var over = function () {
            var held = st.held, v;
            st.sending = st.held = null;
            delete st.kept[id];
            buttons.forEach(function (b) { b.disabled = false; });
            v = st.page.calKeep();
            if (v && (v.err === STILL || v.err === SAVING)) tell(st.fresh && st.fresh.made ? changes(st.fresh) : '');
            if (!held || !held.isConnected || !calState.armed) return false;
            st.page.calArm(held);
            return true;
        };
        // the form of this change is open: the one it was sent from or, for the change of a new event, that event's own by now
        var here = function () { var k = openForm(); return k === mine || (!!fresh && last === UPDATE && k === id); };
        call(path, { json: json }).catch(function (e) {
            if (st !== own || path !== ADD || e.status !== 409) throw e;
            fresh.made = true;
            if (sent !== fresh.first.sent) throw e;
            last = UPDATE;
            st.kept[id] = { vals: words };
            return call(UPDATE, { json: change });
        }).then(function () {
            if (st !== own) return;
            var waits = over();
            delete st.unsure[id];
            if (fresh) { fresh.made = true; fresh.maybe = false; }
            if (last !== ADD) onOk();
            if (path !== DELETE) letGo(asked, id);
            delete st.silent[id];
            event(LABEL[path]);
            if (here()) {
                var typed = path !== DELETE && !!(calState.form.vals && calState.form.vals.typed);
                if (typed) tell(!fresh || openForm() === id ? SAVED : st.fresh === fresh ? added(title) : ADDED);
                else if (path === DELETE || !(waits || calState.form.brief)) calState.form = null; // a brief on it stays, with its list of what was sent
            }
            show();
            api.back(mine);
            homeAgain();
            readAfter();
        }, function (e) {
            if (st !== own) return;
            over();
            var status = (e && e.status) || 0, taken = last === ADD && status === 409; // taken: added before, and not changed to these words
            var del = path === DELETE, own4xx = status >= 400 && status < 500 && status !== 409, said = (e && e.body && e.body.note) || '';
            var none = !taken && !own4xx && !TURNED_DOWN.test(said), open = here(), v = open && calState.form.vals;
            var gone = !!fresh && last === UPDATE && status === 404; // deleted elsewhere: its id is let go, so one more Save adds it anew
            var its = open && (!fresh || openForm() === id || st.fresh === fresh); // else it is a second new form of that day: another event
            if (none && last === UPDATE) st.unsure[id] = may.concat(made);
            if (fresh && none) {
                fresh.maybe = true;
                // the first words or these may be there by now: no title can be named, and no words count as the ones first sent
                if (last === ADD && sent !== fresh.first.sent) fresh.first = { sent: '', name: '' };
                if (path === ADD && fresh.first.sent) st.silent[id] = asked; else delete st.silent[id]; // of other words it is not known which are there
            } else if (begun && last === ADD && !taken) fresh.first = null; // a sure no: these words are nowhere
            else if (last !== path) fresh.made = false; // its change was refused, and the form says only that: a Save asks by the id again
            if (gone && st.fresh === fresh) st.fresh = null;
            // what the card knows by now all the same: the event is in the calendar
            var there = taken ? added(fresh.first.name) : none && last !== path ? added(title) : '';
            var why = none ? (del ? NO_ANSWER_DELETE : NO_ANSWER) : said || FAIL, what = del ? 'deleted' : 'saved';
            var called = function (name) { return '"' + (name || title || 'No title') + '"'; }; // whole: the card and the event line wrap and scroll
            var back = Object.assign({}, words, { err: there || why });
            // Else the form has other words by now, or is of another event that has the same words: the line names the event, as one more
            // Save there would not send that event again.
            var same = del || (its && v && st.page.calWords(v) === text);
            if (open && !same && !none && !(v && v.typed)) { // or none: an empty form of the same day, opened since, takes the words back
                var f = panelEl().querySelector('.calForm');
                if (f) f.remove(); // or its empty boxes would be read again as it is drawn (calKeep)
                calState.form.vals = back;
                if (!calState.form.id) st.fresh = gone ? null : fresh;
                if (st.fresh && st.fresh.made) there = changes(fresh);
                same = true;
                if (calendarOpen()) st.page.calPanel();
            }
            if (open && there && st.fresh === fresh) { same = true; tell(there); }
            else if (open) tell(same ? why : none ? 'No answer came for ' + called() + '. It may be saved: check the day.'
                // a refused correction, told in a second new form: the event itself stands in the calendar; the event line has the reason
                : fresh && fresh.made && !its && !there && !gone ? called() + ' was not saved. '
                    + called((listed(id) || { title: fresh.first.name }).title || 'New event') + ' is already in the calendar.'
                : called() + ' was not saved: ' + why);
            // The event line cuts a row off after about 45 letters. The newest row stands on top: the reason is read under the title.
            // It has the reason too when the form's line says that the event is there, or when the form waits behind a brief or the list of a day. When
            // the event is there no form will show the reason, so that it is written whole, in rows of 45 letters.
            if (!open || !inForm() || calState.form.brief || !calendarOpen() || !(same || none) || (there && !none && !taken)) {
                if (!none) ((fresh && fresh.made && why.match(/\S.{0,44}(?!\S)|\S{45}/g)) || [why]).reverse().forEach(event);
                event(none ? called() + ' may be ' + what + ': check the day.' : called() + ' was not ' + what + ':');
            }
            // a new event that may be saved is not handed back to an empty form: the day is checked first
            // A second new form with words of its own keeps them: the refused ones wait until it is saved or put away.
            if ((!open || (!its && !same)) && !del && !(none && fresh)) st.kept[mine] = { vals: back, was: gone ? '' : was, may: may, fresh: gone ? null : fresh, asked: asked, next: st.kept[mine] };
            // the change of a new event waits for that event's own form, as the change of any event does (was: not read yet as it was sent)
            // It waits there too when a second new form of that day is open: only its own form on the screen has the words already.
            if (none && fresh && last === UPDATE && !its) st.kept[id] = { vals: back, was: was || asItIs(id), may: may, sent: made };
            if (none || taken) readAfter(); // so that it can be seen, if it was made
        });
    }

    // Each minute: retry while her server has not answered yet; after midnight mark the new day (a view of the month that was
    // current follows into the new current month, as her calCheckDay does); read the month again once it is five minutes old.
    function tick() {
        if (!st) return;
        if (!st.live) { quietly(readAll(false)); return; }
        var now = new Date(), today = dayKey(now);
        if (today !== st.day) {
            var p = st.day.split('-');
            if (today.slice(0, 7) !== st.day.slice(0, 7)) st.loadedAt = 0; // "Coming up" now reaches into a month not read yet
            st.day = today;
            if (calState.y === +p[0] && calState.m === +p[1] - 1) { calState.y = now.getFullYear(); calState.m = now.getMonth(); calState.pick = null; }
            // not while a form is on the screen; one behind the list of a day is drawn with it, or by itself once that day is put away
            if (!panelEl().querySelector('.calForm')) redraw();
        }
        if (!inForm() && Date.now() - st.loadedAt >= RELOAD_MS) quietly(readAll(true, true));
    }

    CB.calendar = {
        attach: function (page) {
            if (st) this.detach();
            page = page || window;
            if (!cityReady(page)) return false; // not The City, or City without the calLive hook: leave it alone
            st = { page: page, sample: CAL_EV, months: {}, old: {}, readAt: {}, oldTime: {}, part: {}, failedAt: {}, failedGen: {}, away: {}, readNo: {}, seq: 0, saved: {}, info: { google: '', calendar: '', note: '' }, gen: 0, loading: {},
                loadedAt: 0, timer: page.setInterval(tick, CHECK_MS), sending: null, held: null, kept: {}, unsure: {}, silent: {}, fresh: null, due: false, live: false, unsub: null, day: dayKey(new Date()) };
            setEvents([]); // City's sample events are never shown as hers; they come back on detach
            redraw();
            // Her server pushes "agenda" over the page's one socket (owned by the chat bridge; never a socket of our own). As in her
            // renderAgenda, a push reads the month again once it is five minutes old.
            var chat = window.CityBridge && window.CityBridge.chat;
            if (chat && typeof chat.on === 'function') {
                st.unsub = chat.on('agenda', function () {
                    if (st && st.live && !inForm() && Date.now() - st.loadedAt > RELOAD_MS) quietly(readAll(true, true));
                });
            }
            quietly(readAll(false));
            return true;
        },
        // attached, her first answer not in yet (City shows "reading" and no events)
        waiting: function () { return !!st && !st.live; },
        // still not read, and her server's last read failed (City says it could not be loaded)
        failed: function () { return !!st && !st.live && !!st.failed; },
        // what is known of a month, or, with no month given, of "Coming up" (monthState, comingState)
        state: function (y, m) { return y === undefined ? comingState() : monthState(y, m); },
        NOT_LOADED: NOT_LOADED,
        // City's Calendar card opened before her first answer: read now instead of on the next minute (a read already on its way is reused)
        readNow: function () { if (st && !st.live) quietly(readAll(false)); },
        detach: function () {
            if (!st) return;
            var s = st;
            s.page.clearInterval(s.timer);
            if (typeof s.unsub === 'function') s.unsub();
            s.page.calLive = null;
            st = null;
            setEvents(s.sample);
            calState.form = null;
            if (s.page.document.getElementById('panel').dataset.tool === 'calendar' && s.page.document.getElementById('panel').classList.contains('open')) s.page.calPanel();
        }
    };
})();
