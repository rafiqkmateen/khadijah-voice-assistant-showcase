// ===== Network Doctor =====

// Network Doctor: opening the card runs its read-only check (about 35 s) and shows what it found in plain words; Check again runs it again.
// The card has two tabs to the WAI-ARIA tabs pattern, Today (this check) and Week (the past week), each with its own
// verdict; Today is chosen when the card opens and after Check again, which sits outside both panels (R-NDR-45).
function netDoctorBox(d, again) {
    const box = el('section', 'card-team');
    netDoctorBox.drawn = (netDoctorBox.drawn || 0) + 1; // ids stay unique however often the card is drawn
    const ids = { tab: 'nd-tab-' + netDoctorBox.drawn + '-', panel: 'nd-panel-' + netDoctorBox.drawn + '-' };
    const tabList = el('div', 'card-nd-tabs');
    tabList.setAttribute('role', 'tablist');
    tabList.setAttribute('aria-label', 'Network Doctor');
    const today = el('div', 'card-nd-panel');
    const week = el('div', 'card-nd-panel');
    const devices = el('div', 'card-nd-panel');
    const tabs = [
        ['today', 'Today', today],
        ['week', 'Week', week],
        ['devices', 'Devices', devices]
    ].map(([key, name, panel]) => {
        const t = el('button', 'card-nd-tab', name);
        t.type = 'button';
        t.id = ids.tab + key;
        t.setAttribute('role', 'tab');
        t.setAttribute('aria-controls', ids.panel + key);
        panel.id = ids.panel + key;
        panel.setAttribute('role', 'tabpanel');
        panel.setAttribute('aria-labelledby', t.id);
        panel.tabIndex = 0;
        tabList.append(t);
        return { t, panel };
    });
    const choose = (at, focus) => {
        tabs.forEach(({ t, panel }, i) => {
            const on = i === at;
            t.setAttribute('aria-selected', on ? 'true' : 'false');
            t.tabIndex = on ? 0 : -1;
            panel.hidden = !on;
        });
        if (focus) tabs[at].t.focus();
    };
    tabs.forEach(({ t }, i) => {
        t.addEventListener('click', () => choose(i, false));
        // Left and Right move between the tabs and take the focus along.
        t.addEventListener('keydown', e => {
            const n = tabs.length;
            const to = { ArrowLeft: (i + n - 1) % n, ArrowRight: (i + 1) % n }[e.key];
            if (to === undefined) return;
            e.preventDefault();
            choose(to, true);
        });
    });
    choose(0, false);
    const num = (x, unit, digits) => (typeof x === 'number' ? x.toFixed(digits) + ' ' + unit : 'not read');
    // A row, then the one plain sentence the answer gives for it (coloured Good, Watch or Bad).
    // "quiet" leaves the sentence out when the line above already said the same words, so they show once.
    const row = (where, label, value, key, cls, quiet) => {
        where.append(cardRow(label, value, cls));
        const line = d.lines && d.lines[key];
        if (line && !quiet) where.append(el('div', 'card-dim card-nd-line card-nd-' + line.level, line.sentence));
    };
    const verdict = (where, word, sentence) => {
        if (!word) return;
        where.append(el('div', 'card-nd-verdict card-nd-' + word.toLowerCase(), word));
        where.append(el('div', 'card-txt', sentence));
    };

    // ----- Today: this check alone.
    // The verdict is the connection's. A new device makes the menu and the tag blink red, so the card says why above it.
    const newDevice = el('div', 'card-nd-warn', 'A new device is on your network. See the Devices tab.');
    const showNewDevice = s => (newDevice.hidden = !(s && s.ok && s.alert));
    showNewDevice(d.saved_devices);
    today.append(newDevice);
    verdict(today, d.verdict_today, d.sentence_today);
    // The tool's finding in its own words, with no heading, unless the Today sentence already says it (R-NDR-12). Its
    // first step shows only with a problem the tool itself found, never empty or over a healthy check.
    const finding = d.finding_today && d.finding_today !== d.sentence_today ? d.finding_today : '';
    if (finding) today.append(el('div', 'card-txt', finding));
    if (d.check_first_shown) today.append(el('div', 'card-dim', 'Check first: ' + d.check_first));
    // The tool's sign-in, clock and place notes, each its headline and reason in its own words (R-NDR-31). A headline
    // the card already says is not drawn twice.
    (d.notes || []).forEach(n => {
        if (n.headline !== finding && n.headline !== d.sentence_today) today.append(el('div', 'card-nd-note', n.headline));
        today.append(el('div', 'card-dim card-nd-why', n.why));
    });
    // A fix the tool says fits what it found: one block each, and the press is his yes (R-NDR-21 to R-NDR-26).
    (d.fixes || []).forEach(f => today.append(netDoctorFixBlock(f)));
    // A fix the tool can still put back, listed by the check, so Undo outlasts the card that made the fix (R-NDR-27 to R-NDR-29).
    (d.undos || []).forEach(u => today.append(netDoctorUndoBlock(u)));
    today.append(el('div', 'card-div', 'On demand: right now (' + (d.kind || 'unknown') + ')'));
    // On Wi-Fi with Location off, Windows hides the signal, band and channel; the tool's words say so (change list 33).
    if (d.wifi_hidden_headline) {
        today.append(el('div', 'card-nd-note', d.wifi_hidden_headline));
        today.append(el('div', 'card-dim card-nd-why', d.wifi_hidden_why));
    }
    // A speed that was not measured is never shown as a number: 0 Mbps would look like a dead line.
    const measured = d.speed_measured !== false;
    row(today, 'Speed down', measured ? num(d.down_mbps, 'Mbps', 0) : 'Not measured', 'speed_down');
    const same = !!(d.lines && d.lines.speed_up && d.lines.speed_down && d.lines.speed_up.sentence === d.lines.speed_down.sentence);
    row(today, 'Speed up', measured ? num(d.up_mbps, 'Mbps', 0) : 'Not measured', 'speed_up', '', same);
    if (!measured && d.speed_note) today.append(el('div', 'card-dim', d.speed_note));
    if (measured && d.speed_from) today.append(el('div', 'card-dim', 'The speed is from ' + d.speed_from + '.'));
    if (measured && d.speed_tool_line) today.append(el('div', 'card-dim', d.speed_tool_line));
    // Where the internet leaves from, so a VPN on the router shows as a place that is not where he is (ND-248).
    if (d.exit_line) today.append(el('div', 'card-dim', d.exit_line));
    // The first download number looked wrong, so the tool ran a second test: show both pairs and which tool gave each,
    // so one odd number is never the answer (R-NDR-32). An unfinished second test shows no numbers, never 0 Mbps.
    const rc = d.speed_recheck;
    if (rc) {
        today.append(el('div', 'card-nd-note', rc.headline));
        if (rc.why) today.append(el('div', 'card-dim card-nd-why', rc.why));
        const pair = (label, tool, down, up) => {
            if (typeof down !== 'number' || typeof up !== 'number') return;
            const who = tool ? ' (' + tool + ')' : '';
            today.append(el('div', 'card-dim', label + who + ': ' + num(down, 'Mbps', 0) + ' down, ' + num(up, 'Mbps', 0) + ' up'));
        };
        pair('First test', rc.first_tool, rc.first_down, rc.first_up);
        if (rc.finished) pair('Second test', rc.second_tool, rc.second_down, rc.second_up);
    }
    row(today, 'Reply time to the internet', num(d.internet_ms, 'ms', 0), 'reply_time');
    row(today, 'Packets lost', num(d.internet_loss_pct, '%', 1), 'packets_lost');
    // A press inside the hold measured nothing; the tool says how long to wait and when to come back.
    if (d.speed_too_soon_note) today.append(el('div', 'card-nd-warn', d.speed_too_soon_note));

    // ----- Week: the past week alone. The 2000-style pattern note sits right under its verdict, once (R-NDR-19).
    verdict(week, d.verdict_week, d.sentence_week);
    if (d.drop_pattern) week.append(el('div', 'card-nd-note', d.drop_pattern));
    // Drops and unknown devices show even when neither the weekly check nor the alerts was chosen (R-NDR-45). Each
    // is its label and value only: the Week sentence already says them, so no fact is said twice (R-NDR-12, CL-302).
    week.append(cardRow('Drops', String(d.drop_count) + ' (' + d.brief_blips + ' blips under 5 seconds)'));
    // An older Network Doctor gives no count, and with its warnings off the count says nothing: say which (audit 1).
    const watchWords = { old: 'Update Network Doctor', off: 'Warnings off' }[d.devices_watch];
    let unknownRow = cardRow('Unknown devices', watchWords || String(d.unknown_device_count), !watchWords && d.unknown_device_count ? 'card-alert' : '');
    week.append(unknownRow);
    (d.advice || []).forEach(a => week.append(el('div', 'card-dim', a)));
    // Only the parts chosen at install come through (R-NDR-17).
    const h = d.history;
    if (h && h.weekly) {
        week.append(el('div', 'card-div', 'Weekly check'));
        if (h.weekly.rows.length) h.weekly.rows.forEach(r => week.append(cardRow(r.when, r.down_mbps + ' Mbps down, ' + r.up_mbps + ' up, ' + r.ping_ms + ' ms reply')));
        else week.append(el('div', 'card-dim', h.weekly.note));
    }
    if (h && h.alerts) {
        week.append(el('div', 'card-div', 'Alerts'));
        if (h.alerts.items.length) h.alerts.items.forEach(a => week.append(cardRow(a.when + ' ' + a.kind, a.message)));
        else week.append(el('div', 'card-dim', h.alerts.note));
    }

    // ----- Devices: the list Network Doctor last saved (merge-mapper requirement 24).
    // Opening the card tells the node's alert at once, and after Trust or Rescan the Week row follows the new list
    // (audit 3). The Week sentence and the Today verdict stay as the check said until Check again.
    if (d.saved_devices && typeof ndAlertFrom === 'function') ndAlertFrom(d.saved_devices);
    netDoctorDevicesPanel(devices, d.saved_devices, r => {
        showNewDevice(r);
        if (watchWords || !r.fresh || typeof r.red_count !== 'number') return;
        const fresh = cardRow('Unknown devices', String(r.red_count), r.red_count ? 'card-alert' : '');
        unknownRow.replaceWith(fresh);
        unknownRow = fresh;
    });

    box.append(tabList, today, week, devices, cardButton('Check again', again));
    return box;
}

// Devices tab: the router at the root, every other device under it, red rows marked; names are text only. Trust and
// Rescan run the device look only, then the tab redraws from the answer and the node's alert follows it.
function netDoctorDevicesPanel(panel, saved, onNew) {
    const s = saved || { note: 'No saved device list yet.' };
    const msg = el('div', 'card-dim', '');
    const post = async (url, json) => {
        msg.textContent = 'Looking at the network...';
        let r = null;
        try {
            r = await getJSON(url, { method: 'POST', json });
        } catch (e) {}
        if (r && r.ok && Array.isArray(r.devices)) {
            netDoctorDevicesPanel(panel, r, onNew);
            if (typeof ndAlertFrom === 'function') ndAlertFrom(r);
            if (onNew) onNew(r);
        } else msg.textContent = (r && r.note) || 'Could not reach the server.'; // the list and alert stay
    };
    const copy = mac => {
        const b = cardButton('Copy MAC', async () => {
            try {
                await navigator.clipboard.writeText(mac);
                msg.textContent = 'Copied.';
            } catch (e) {
                const i = el('input', 'card-nd-copy'); // clipboard refused: the address, selected, to copy by hand
                i.readOnly = true;
                i.value = mac;
                b.after(i);
                i.select();
            }
        });
        return b;
    };
    const out = [];
    const list = s.ok && Array.isArray(s.devices) ? s.devices : [];
    if (!s.ok) out.push(el('div', 'card-txt', s.note || 'The saved device list could not be read.'));
    else if (!s.fresh) out.push(el('div', 'card-nd-warn', 'Last checked ' + s.checked + '. Over 2 hours old, so nothing blinks.'));
    if (s.ok && s.note) out.push(el('div', 'card-dim', s.note));
    if (s.ok) {
        const gw = list.find(x => x.router);
        const root = el('li', 'card-root');
        const kids = el('ul');
        root.append(el('span', 'card-dot'), el('span', '', 'Router ' + (gw ? gw.ip : '') + ' '));
        if (gw && gw.mac) root.append(copy(gw.mac));
        list.filter(x => !x.router).forEach(x => {
            const li = el('li', x.red ? 'card-alert' : '');
            const name = x.this_computer ? 'This computer' : x.label || x.name || x.maker || 'Device';
            li.append(el('span', 'card-dot'), el('span', '', name + ' '), el('em', '', x.ip + ' ' + x.mac + ' '));
            if (x.mac) li.append(copy(x.mac));
            if (x.mac && !x.this_computer && x.state !== 'mine') {
                const nm = el('input', 'card-nd-name');
                nm.maxLength = 40;
                nm.setAttribute('placeholder', 'Name (optional)');
                nm.setAttribute('aria-label', 'Name for ' + (x.ip || 'this device') + ' (optional)');
                li.append(nm, cardButton('Trust', () => post('/api/network-doctor/trust', { mac: x.mac, name: nm.value })));
            }
            kids.append(li);
        });
        root.append(kids);
        const tree = el('ul', 'card-tree');
        tree.append(root);
        out.push(tree);
        if (/^http:\/\/[\w.:-]+\/$/.test(s.router_page)) {
            const a = el('a', 'card-link card-nd-router', 'Open the router page'); // the router's own address, from the saved list
            a.href = s.router_page;
            a.target = '_blank';
            a.rel = 'noopener';
            out.push(a);
        }
    }
    panel.replaceChildren(...out, cardButton('Rescan', () => post('/api/network-doctor/rescan')), msg);
}

// One fix: what the setting is now, what it becomes, and a button. Pressing it is the one yes for this fix. After it
// the same button becomes Undo, for a fix the tool can put back. Windows asks for permission itself when it must.
function netDoctorFixBlock(offer) {
    const block = el('div', 'card-nd-fix');
    block.append(el('div', 'card-nd-fix-title', offer.title));
    block.append(el('div', 'card-dim', 'Now: ' + offer.now));
    block.append(el('div', 'card-dim', 'After: ' + offer.after));
    if (offer.needs_admin) block.append(el('div', 'card-dim', 'Windows will ask for permission when you press this.'));
    const result = el('div', 'card-dim card-nd-fix-result', '');
    let applied = false; // true after the fix is made and can be put back
    const press = cardButton('Do this fix', async () => {
        const action = applied ? 'undo' : 'apply';
        press.disabled = true;
        result.textContent = action === 'apply' ? 'Working on it. Windows may ask for permission...' : 'Putting it back...';
        try {
            const d = await getJSON('/api/network-doctor/fix', { method: 'POST', json: { action, name: offer.name } });
            if (!d.ok) {
                result.textContent = d.note || 'The fix did not run.';
                press.disabled = false;
                return;
            }
            if (action === 'apply') {
                const tidy = v => String(v == null ? '' : v).replace(/[.\s]+$/, '');
                result.textContent = 'Done. It was: ' + tidy(d.before) + '. Now: ' + tidy(d.after) + '. Press Check again to see the new result.';
                if (d.can_undo) {
                    applied = true;
                    press.textContent = 'Undo';
                    press.disabled = false;
                } else {
                    press.textContent = 'Done';
                }
            } else {
                applied = false;
                result.textContent = 'Put back as it was.';
                press.textContent = 'Do this fix';
                press.disabled = false;
            }
        } catch (e) {
            result.textContent = 'Could not reach the server.';
            press.disabled = false;
        }
    });
    block.append(press, result);
    return block;
}

// One undo the check lists: the setting now, what Undo puts back, and a button. Pressing it is the one yes for this
// undo; the tool refuses if the setting was changed since the fix, so an old value is never put back over a new one.
function netDoctorUndoBlock(undo) {
    const block = el('div', 'card-nd-fix');
    block.append(el('div', 'card-nd-fix-title', undo.title));
    block.append(el('div', 'card-dim', 'Now: ' + undo.now));
    block.append(el('div', 'card-dim', 'After undo: ' + undo.after));
    if (undo.needs_admin) block.append(el('div', 'card-dim', 'Windows will ask for permission when you press this.'));
    const result = el('div', 'card-dim card-nd-fix-result', '');
    const press = cardButton('Undo', async () => {
        press.disabled = true;
        result.textContent = 'Putting it back...';
        try {
            const d = await getJSON('/api/network-doctor/fix', { method: 'POST', json: { action: 'undo', name: undo.name } });
            if (!d.ok) {
                result.textContent = d.note || 'The undo did not run.';
                press.disabled = false;
                return;
            }
            result.textContent = 'Put back as it was. Press Check again to see the new result.';
            press.textContent = 'Done';
        } catch (e) {
            result.textContent = 'Could not reach the server.';
            press.disabled = false;
        }
    });
    block.append(press, result);
    return block;
}

async function openNetworkDoctor() {
    const tk = openPanel('Network Doctor', 'Checking your connection... about 35 seconds.', 'network-doctor', {
        closeMs: NETDOCTOR_CARD_MS
    });
    const run = async () => {
        try {
            const d = await getJSON('/api/network-doctor/check', { method: 'POST', timeoutMs: 0 });
            if (tk !== cardToken) return;
            if (!d.ok) return noteCard(tk, d.note || 'Network Doctor is not available.');
            showCard(tk, netDoctorBox(d, run));
        } catch (e) {
            noteCard(tk, 'Could not reach the server.');
        }
    };
    await run();
}

