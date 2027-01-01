// ===== Reverse Engineer =====

// A website teardown read from the real page in the shared debug Chrome (services/rea.py): paste a URL, tear it
// down, get a stack list (each line tied to the evidence that produced it), a rebuild recipe and what the read
// can't show. Voice can run the same job ("tear down <site>"); this card also shows whatever that run produced
// (GET /api/rea/last), so opening the node after a spoken teardown doesn't lose the result.
function reaStackList(stack) {
    const ul = el('ul', 'card-tree');
    if (!stack.length) {
        ul.append(el('li', '', 'No known platform or tracker signature matched.'));
        return ul;
    }
    stack.forEach(s => {
        const li = el('li', '');
        li.append(el('b', '', s.name + ' '), el('em', '', '— ' + s.evidence));
        ul.append(li);
    });
    return ul;
}

function reaReport(result) {
    const box = el('section', 'card-team card-noline');
    box.append(el('div', 'card-div', 'Stack detected'));
    box.append(reaStackList(result.stack));
    box.append(el('div', 'card-div', 'Rebuild recipe'));
    box.append(el('p', 'card-txt', result.rebuild_recipe));
    box.append(el('div', 'card-div', "What the evidence can't show"));
    box.append(el('p', 'card-dim', result.caveats));
    return box;
}

// A program or app report (Markdown) as headings, bold labels, lists and wrapped code. Every piece goes in as text,
// never as HTML: the report quotes words from the thing that was read.
function reaMarkdown(markdown) {
    const box = el('div');
    let list = null;
    let code = null;
    const rich = (tag, cls, text) => {
        const node = el(tag, cls);
        const bold = text.match(/^\*\*(.+?)\*\*(.*)$/);
        if (bold) node.append(el('b', '', bold[1]), bold[2]);
        else node.textContent = text;
        return node;
    };
    String(markdown || '').split(/\r?\n/).forEach(line => {
        if (line.startsWith('```')) {
            list = null;
            code = code ? null : box.appendChild(el('pre'));
        } else if (code) {
            code.append(line + '\n');
        } else {
            const item = line.match(/^(\s*)- (.*)$/);
            if (item) {
                list = list || box.appendChild(el('ul'));
                list.append(rich('li', item[1] ? 'rea-sub' : '', item[2]));
                return;
            }
            list = null;
            if (line.startsWith('## ')) box.append(el('div', 'card-div', line.slice(3)));
            else if (line.trim()) box.append(rich('p', '', line));
        }
    });
    return box;
}

async function openReverseEngineer() {
    const tk = openPanel('Reverse Engineer', 'Loading...', 'reverse-engineer', { wide: true });
    const input = el('input', 'card-input card-field');
    input.type = 'text';
    input.placeholder = 'Website address, or a program name or path';
    input.setAttribute('aria-label', 'Website, program or app to read');
    const resultBox = el('div');
    let asked = false; // once Read is pressed, the saved teardown is no longer wanted
    const go = cardButton('Read', async () => {
        const url = input.value.trim();
        if (!url) return;
        asked = true;
        go.disabled = true;
        resultBox.replaceChildren(el('div', 'card-dim card-loading', `Reading ${url}... a website takes about 30 s, a program up to a few minutes.`));
        try {
            const d = await getJSON('/api/rea/run', { method: 'POST', json: { url, scope: 'full' }, timeoutMs: 0 });
            if (d.ok && d.program) {
                const report = el('div', 'rea-report');
                report.append(
                    el('div', 'card-txt', d.result.summary_line),
                    el('div', 'card-dim', 'Saved: ' + d.result.report_file),
                    reaMarkdown(d.result.report_markdown)
                );
                resultBox.replaceChildren(report);
            } else {
                resultBox.replaceChildren(d.ok ? reaReport(d.result) : el('div', 'card-dim', d.note || 'The read failed.'));
            }
        } catch (e) {
            resultBox.replaceChildren(el('div', 'card-dim', 'The teardown failed.'));
        }
        if (tk === cardToken) go.disabled = false;
    });
    const wrap = el('div');
    wrap.append(input, go, resultBox);
    showCard(tk, wrap);
    const last = await getJSON('/api/rea/last').catch(() => null); // only a convenience
    if (tk === cardToken && !asked && last && last.ok && last.result) {
        // a cleaned address may be another page, so it is never left in the box for Read to open
        input.value = last.cleaned ? '' : last.url || '';
        resultBox.replaceChildren(el('div', 'card-txt', `Last teardown: ${last.url}`));
        if (last.cleaned) resultBox.append(el('div', 'card-dim', 'The box is empty because part of this address was left out for safety. Type it again to read the page again.'));
        resultBox.append(reaReport(last.result));
    }
}

