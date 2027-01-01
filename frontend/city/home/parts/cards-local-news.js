// ===== Local News =====

// Source key -> the heading shown above its headlines, in display order (17-OCT-26 rework: real local
// sources alongside the Google News sweep already covered by d.bullets). The headings are his settings file's
// (config.json "page_words" "local_source_labels", window.PAGE_WORDS, separation batch 6); without them every source
// the server sends, headed by its own key in plain words (the first feed's key as "Local news").
function localSourceLabels(sources) {
    const saved = ((typeof globalThis !== 'undefined' && globalThis.PAGE_WORDS) || {}).local_source_labels;
    const pairs = saved && typeof saved === 'object' ? Object.entries(saved).filter(([, v]) => typeof v === 'string' && v.trim()) : [];
    if (pairs.length) return pairs.map(([k, v]) => [k, v.trim()]);
    return Object.keys(sources || {}).map(k => [k, k === 'el_bolivarense' ? 'Local news' : (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, ' ')]);
}

// The dollar's recent trend, drawn as a line instead of spelled out in block characters. The old
// version was a string of ▁▂▃▄▅▆▇█ built on the server: whenever most days sat near the top of the
// range -- six days of a barely-moving peso, say -- it came out as a solid white smear rather than a
// chart (the owner, 23-OCT-26: "what is that white stuff"). The server already sends the raw daily rates
// as rate_history, so the card draws them itself and the oldest and newest rate sit either side of
// the line, which is what makes it readable at a glance rather than a shape with no numbers on it.
const FX_SPARK_W = 132; // the drawing's own width in pixels
const FX_SPARK_H = 22;
const FX_SPARK_PAD = 2; // keeps the end dot and the line's peaks off the edges
function fxSparkline(history) {
    const rates = (history || []).map(h => h && h.rate).filter(r => typeof r === 'number');
    if (rates.length < 2) return null; // one day is not a trend, so nothing is drawn
    const lo = Math.min(...rates);
    const hi = Math.max(...rates);
    const span = hi - lo || 1;
    const x = i => FX_SPARK_PAD + (i * (FX_SPARK_W - FX_SPARK_PAD * 2)) / (rates.length - 1);
    const y = r => FX_SPARK_PAD + (1 - (r - lo) / span) * (FX_SPARK_H - FX_SPARK_PAD * 2);
    const svgEl = tag => document.createElementNS('http://www.w3.org/2000/svg', tag);

    const first = rates[0];
    const last = rates[rates.length - 1];
    // The movement is worked out from the same rounded numbers the row shows, so the pesos and the percent never disagree.
    const shownFirst = Math.round(first);
    const shownLast = Math.round(last);
    const move = shownLast - shownFirst;
    const pct = shownFirst ? (Math.abs(move) / shownFirst) * 100 : 0;
    const size = pct < 1 ? 'less than 1%' : `about ${Math.round(pct)}%`;
    const pesos = Math.abs(move) === 1 ? 'peso' : 'pesos';
    const verdict = move === 0 ? 'no change' : `${move > 0 ? 'up' : 'down'} ${Math.abs(move).toLocaleString()} ${pesos}, ${size}`;
    const svg = svgEl('svg');
    svg.setAttribute('viewBox', `0 0 ${FX_SPARK_W} ${FX_SPARK_H}`);
    svg.setAttribute('width', FX_SPARK_W);
    svg.setAttribute('height', FX_SPARK_H);
    svg.setAttribute('class', 'fx-spark');
    svg.setAttribute('role', 'img');
    svg.setAttribute(
        'aria-label',
        `The dollar over ${rates.length} days: ${verdict}, ` +
            `${shownFirst.toLocaleString()} to ${shownLast.toLocaleString()} pesos`
    );

    const line = svgEl('polyline');
    line.setAttribute('class', 'fx-spark-line');
    line.setAttribute('points', rates.map((r, i) => `${x(i).toFixed(1)},${y(r).toFixed(1)}`).join(' '));
    svg.append(line);

    const dot = svgEl('circle');
    dot.setAttribute('class', 'fx-spark-dot');
    dot.setAttribute('cx', x(rates.length - 1).toFixed(1));
    dot.setAttribute('cy', y(last).toFixed(1));
    dot.setAttribute('r', 2.2);
    svg.append(dot);

    const row = el('div', 'fx-spark-row');
    // Words on every part, so the row reads "Past 14 days 3,221 [line] now 3,316 up 95 pesos, about 3%" and not
    // two bare numbers and a count (the owner, 17-NOV-26: "it doesn't make sense").
    row.append(el('span', 'fx-spark-end', `Past ${rates.length} days ${Math.round(first).toLocaleString()}`));
    row.append(svg);
    row.append(el('span', 'fx-spark-end', `now ${Math.round(last).toLocaleString()}`));
    row.append(el('span', 'fx-spark-days', verdict));
    return row;
}

// The credit the travel guide's licence asks for, under the list made of it (R-CTG-26).
function activitiesCredit(credit) {
    const line = el('div', 'card-bullets-credit');
    const link = (words, url) => {
        const a = el('a', '', words);
        a.href = url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        return a;
    };
    line.append('From ', link('Wikivoyage', credit.page_url), ' and its contributors, shortened. Licence: ');
    line.append(link(credit.license, credit.license_url));
    return line;
}

async function openCartagena() {
    const tk = openPanel(nodeTitle('cartagena-digest'), 'Gathering news and COP rates...', 'cartagena-digest');
    try {
        const d = await getJSON('/digest/cartagena');
        if (!d.ok) return noteCard(tk, d.note || 'Digest unavailable.');
        const box = el('section', 'card-team');
        box.dataset.asWritten = ''; // headlines: not renamed
        if (d.weather) {
            const w = d.weather;
            const parts = [w.temp, w.condition, w.humidity && 'humidity ' + w.humidity, w.precip && 'precipitation ' + w.precip];
            box.append(el('div', 'card-txt', 'Weather: ' + parts.filter(Boolean).join(', '))); // what the service left out is not named
        }
        const rate = d.bullets.find(b => /\bCOP\b/.test(b)) || d.bullets.find(b => /\b1 [A-Z]{3} = [\d.,]+ [A-Z]{3}\b/.test(b)); // any currency
        if (rate) box.append(el('div', 'card-txt', rate));
        const spark = fxSparkline(d.rate_history);
        if (spark) box.append(spark);
        // why the city record cannot be used (a long file name in it may break anywhere), and why the saved water, power and gas page gave no notice
        for (const words of [d.record_note, d.utility_note].filter(Boolean)) {
            const note = el('div', 'card-txt', words);
            note.style.overflowWrap = 'anywhere';
            box.append(note);
        }
        if (d.alerts && d.alerts.length) bulletSection(box, 'Alerts', d.alerts);
        // five news lines at most, but never a festival line cut off (the same words as FESTIVAL_RE in services/digest.py)
        const rest = d.bullets.filter(b => b !== rate).filter((b, i) => i < 5 || /festival|fiesta|feria|carnival|carnaval/i.test(b));
        if (rest.length) bulletSection(box, 'Today', rest);
        localSourceLabels(d.sources).forEach(([key, label]) => {
            const items = (d.sources || {})[key];
            if (items && items.length) bulletSection(box, label, items.slice(0, 5));
        });
        if (d.activities && d.activities.length) bulletSection(box, 'Beyond El Centro', d.activities);
        else if (d.activities_note) box.append(el('div', 'card-div', 'Beyond El Centro'));
        if (d.activities_credit) box.append(activitiesCredit(d.activities_credit));
        if (d.activities_note) box.append(el('div', 'card-txt', d.activities_note)); // why the list is empty, or an older one
        showCard(tk, box);
    } catch (e) {
        noteCard(tk, 'Digest unavailable.');
    }
}

