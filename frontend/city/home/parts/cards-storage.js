// ===== Local Storage Auditor =====

const diskLineText = disk =>
    `Disk ${fmtBytes(disk.used)} of ${fmtBytes(disk.total)} used (${Math.round((disk.used / disk.total) * 100)}%) · ${fmtBytes(disk.free)} free`;

async function openStorage() {
    const tk = openPanel('Local Storage Auditor', 'Reading the disk...', 'storage-auditor');
    try {
        const d = await getJSON('/maint/audit');
        const box = el('section', 'card-team');
        const diskLine = el('div', 'card-txt', diskLineText(d.disk));
        const diskBar = el('div', 'card-bar');
        const diskFill = el('i');
        diskFill.style.width = Math.round((d.disk.used / d.disk.total) * 100) + '%';
        diskBar.append(diskFill);
        box.append(diskLine, diskBar);
        if (d.screenshots) {
            box.append(el('div', 'card-div', 'Screenshots folder'));
            box.append(
                cardRow(
                    'Pictures\\Screenshots',
                    `${d.screenshots.files} file${d.screenshots.files === 1 ? '' : 's'} · ${fmtBytes(d.screenshots.bytes)}${d.screenshots.partial ? ' (partial)' : ''}`
                )
            );
        }
        box.append(el('div', 'card-div', 'Storage cleaner'));
        box.append(
            el('div', 'card-dim', 'Looks first and lists what it would remove. Nothing is deleted until you tick items and confirm.')
        );
        box.append(
            cardButton('Scan for junk', () => openStorageCleaner(tk)),
            cardButton('What was cleaned', () => openCleanHistory(tk))
        );
        showCard(tk, box);
    } catch (e) {
        noteCard(tk, 'Audit failed.');
    }
}

// ===== The Storage cleaner (services/cleaner.py) =====

// Two steps: a scan that only lists what could go, then a clean of the ticked items by id from that same list (the page never
// sends a path). While either runs the card shows the loading placeholder, which is what holds the auto-close timer back.

const cleanerNav = tk => {
    const nav = el('div', 'clean-nav');
    nav.append(
        cardButton('Scan again', () => openStorageCleaner(tk)),
        cardButton('What was cleaned', () => openCleanHistory(tk)),
        cardButton('Back to the audit', openStorage)
    );
    return nav;
};

function showCleanerNote(tk, text) {
    const box = el('section', 'card-team');
    box.append(el('div', 'card-dim', text), cleanerNav(tk));
    showCard(tk, box);
}

async function openStorageCleaner(tk) {
    showCard(tk, el('div', 'card-dim card-loading', 'Scanning for junk... this can take up to two minutes. Nothing is deleted.'));
    try {
        const s = await getJSON('/api/cleaner/scan', { method: 'POST', json: {} });
        if (s.ok) paintCleanPreview(tk, s);
        else showCleanerNote(tk, s.note || 'The scan failed.');
    } catch (e) {
        showCleanerNote(tk, 'The scan failed.');
    }
}

function paintCleanPreview(tk, s) {
    const box = el('section', 'card-team');
    box.append(el('div', 'card-txt', diskLineText(s.disk)));
    const total = el('div', 'clean-total');
    const action = el('div', 'clean-action');
    box.append(total, action); // the count and the button stay at the top, not below a long list
    const entries = [];
    s.modules.forEach(m => {
        box.append(el('div', 'card-div', `${m.title} · ${fmtBytes(m.bytes)}`));
        if (!m.items.length) {
            box.append(el('div', 'card-dim', 'Nothing to clean here.'));
            return;
        }
        box.append(el('div', 'card-dim', m.about));
        m.items.forEach(it => {
            const row = el('label', 'clean-item');
            const cb = document.createElement('input');
            cb.type = 'checkbox';
            cb.checked = !!it.select;
            cb.addEventListener('change', refresh);
            const name = el('span', 'clean-name', it.label);
            name.title = it.label;
            row.append(cb, name, el('span', 'clean-size', it.bytes ? fmtBytes(it.bytes) : ''));
            const where = it.files > 1 ? `${it.where} · ${it.files} files` : it.where;
            box.append(row, el('div', 'clean-sub', `${where}. ${it.note}`));
            entries.push({ cb, it });
        });
    });
    const ticked = () => entries.filter(e => e.cb.checked);
    // Any change of a tick puts the button back, so a confirmation always counts what is ticked now.
    function paintAction(confirming) {
        const t = ticked();
        if (!confirming) {
            const go = el('button', 'card-purge', 'CLEAN TICKED ITEMS');
            go.type = 'button';
            go.disabled = !t.length;
            go.addEventListener('click', () => paintAction(true));
            action.replaceChildren(go);
            return;
        }
        const yes = el('button', 'card-purge', `DELETE ${t.length} ITEM${t.length === 1 ? '' : 'S'} PERMANENTLY`);
        yes.type = 'button';
        yes.addEventListener('click', () =>
            runClean(
                tk,
                s.scan,
                t.map(e => e.it.id)
            )
        );
        action.replaceChildren(
            el('div', 'clean-confirm', 'This cannot be undone.'),
            yes,
            cardButton('Cancel', () => paintAction(false))
        );
    }
    function refresh() {
        const t = ticked();
        total.textContent = t.length ? `${t.length} ticked · ${fmtBytes(t.reduce((n, e) => n + e.it.bytes, 0))}` : 'Nothing ticked.';
        paintAction(false);
    }
    (s.warnings || []).forEach(w => box.append(el('div', 'card-dim', w)));
    box.append(el('div', 'card-dim', `Edit ${s.rules_file} to offer other app folders or protect paths, then scan again.`));
    box.append(cleanerNav(tk));
    refresh();
    showCard(tk, box);
}

async function runClean(tk, scan, ids) {
    showCard(tk, el('div', 'card-dim card-loading', 'Cleaning... items in use are left alone.'));
    try {
        const r = await getJSON('/api/cleaner/clean', { method: 'POST', json: { scan, items: ids } });
        if (r.ok) paintCleanResult(tk, r);
        else showCleanerNote(tk, r.note || 'The clean failed.');
    } catch (e) {
        showCleanerNote(tk, 'The clean failed. Scan again to see what is left.');
    }
}

function paintCleanResult(tk, r) {
    const box = el('section', 'card-team');
    box.append(el('div', 'clean-total', `Freed ${fmtBytes(r.freed)}`), el('div', 'card-txt', diskLineText(r.disk)));
    if (r.history_saved === false) {
        box.append(el('div', 'card-dim', 'The clean worked, but it could not all be added to the record.'));
    }
    r.results.forEach(x => {
        const parts = [`${x.removed} removed`];
        if (x.left) parts.push(`${x.left} left`);
        box.append(cardRow(x.label, parts.join(', ') + (x.freed ? ' · ' + fmtBytes(x.freed) : '')));
        if (x.note) box.append(el('div', 'clean-sub', x.note));
    });
    box.append(cleanerNav(tk));
    showCard(tk, box);
}

// ===== What was cleaned: the record of past cleans (kinds, counts, sizes and times only, never a file name) =====

function cleanWhen(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return '';
    const day = d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
    return `${day} · ${fmtWhen(iso).split(' ').slice(1).join(' ')}`; // fmtWhen: the clock chosen at setup
}

function cleanedText(x) {
    const size = x.bytes ? ' · ' + fmtBytes(x.bytes) : '';
    if (!x.removed) return 'Partly removed' + size; // a folder that lost some of what was in it
    return `${x.removed} item${x.removed === 1 ? '' : 's'}${x.left ? `, ${x.left} left` : ''}${size}`;
}

async function openCleanHistory(tk) {
    showCard(tk, el('div', 'card-dim card-loading', 'Reading the record...'));
    const box = el('section', 'card-team');
    try {
        const h = await getJSON('/api/cleaner/history');
        if (h.ok) {
            box.append(el('div', 'card-dim', 'A record only. Cleaned items are gone for good and cannot be brought back.'));
            if (!h.cleans.length) box.append(el('div', 'card-txt', 'No cleans recorded yet.'));
            h.cleans.forEach(c => {
                box.append(el('div', 'clean-total', `${cleanWhen(c.at)} · freed ${fmtBytes(c.freed)}`));
                c.items.forEach(x => box.append(cardRow(x.kind, cleanedText(x))));
            });
        } else box.append(el('div', 'card-dim', h.note || 'The record could not be read.'));
    } catch (e) {
        box.replaceChildren(el('div', 'card-dim', 'The record could not be read.'));
    }
    const nav = el('div', 'clean-nav');
    nav.append(cardButton('Back to the audit', openStorage));
    box.append(nav);
    showCard(tk, box);
}

