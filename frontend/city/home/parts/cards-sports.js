// ===== Sports =====

// "zone" is the public list's saved city zone; his answer has none, so his times stay in the browser's own zone (fmtWhen).
// A live score the server could not refresh carries "as_of" (the saved time, ISO UTC): it is written like the game times.
function sportsGame(label, g, zone) {
    // a time in that zone, in fmtWhen's look: 11/26 1600, midnight 0000, or 11/26 4:00 PM on the 12-hour clock
    const sportsWhen = iso => {
        if (!zone) return fmtWhen(iso);
        try {
            const d = new Date(iso);
            if (isNaN(d)) return '';
            const opts = { timeZone: zone, month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' };
            const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', opts).formatToParts(d).map(x => [x.type, x.value]));
            const h = Number(p.hour) % 24;
            const mm = p.minute.padStart(2, '0');
            const hhmm = (window.CITY_TEMPLATE || window.CITY_SETUP || {}).hour24 === false
                ? `${h % 12 || 12}:${mm} ${h < 12 ? 'AM' : 'PM'}`
                : String(h).padStart(2, '0') + mm;
            return `${p.month}/${p.day} ${hhmm}`;
        } catch (e) {
            return fmtWhen(iso); // a zone this browser does not know
        }
    };
    const r = el('div', 'card-game');
    r.append(el('span', 'card-lbl', label));
    if (!g) {
        r.append(el('span', 'card-dim', '-'));
        return r;
    }
    const asOf = g.state === 'in' && typeof g.as_of === 'string' && g.as_of ? ` · as of ${sportsWhen(g.as_of)}` : '';
    const txt =
        g.state === 'pre'
            ? `${g.opp} · ${sportsWhen(g.date)}`
            : `${g.score}${g.result ? ' ' + g.result : ''} · ${g.state === 'in' ? 'LIVE ' : ''}${g.status}${asOf}`; // the score already names both teams
    const cls = 'card-txt' + (g.result ? ' card-' + g.result.toLowerCase() : '') + (g.state === 'in' ? ' card-live' : '');
    r.append(el('span', cls, txt));
    return r;
}

// One card for both answers of the server: his teams, or the public list's. Only the public list's answer has "notice" as
// text (blank, or why the scores are not the newest); it shows once, above the teams.
async function openSports() {
    const tk = openPanel(nodeTitle('philly-sports'), 'Loading live scores...', 'philly-sports');
    try {
        const d = await getJSON('/graph/sports');
        // no list is chosen; an error body has no "teams" and falls to the line at the end
        if (d.ok === false && Array.isArray(d.teams)) return noteCard(tk, d.note || 'No teams are chosen yet for this card.');
        const notice = typeof d.notice === 'string' ? d.notice.trim() : null; // null: his answer
        if (!d.teams.length && notice !== null) return noteCard(tk, `${notice} None of your teams has a game in progress or in the next 14 days.`.trim());
        if (!d.teams.length) return noteCard(tk, pageWord('sports_empty') || 'No team has a game in progress or in the next 14 days.'); // his words: "page_words" "sports_empty"
        const zone = typeof d.timezone === 'string' ? d.timezone : '';
        const boxes = d.teams.map(t => {
            const box = el('section', 'card-team');
            box.append(el('h4', '', t.name));
            if (t.error) box.append(el('div', 'card-dim', t.error));
            box.append(sportsGame('Last', t.last, zone), sportsGame('Next', t.next, zone));
            if (t.division) {
                box.append(el('div', 'card-div', t.division.name));
                t.division.rows.forEach(r => box.append(cardRow(r.team, r.record, r.me ? 'card-me' : '')));
            }
            return box;
        });
        if (notice) boxes.unshift(el('div', 'card-dim', notice));
        showCard(tk, ...boxes);
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}

