// The page on any window and any screen: its frame (R-INS-118, laid out by fit-screen.css) and the nodes in the room the frame
// leaves (R-INS-119, placed here). Loaded after the page's own scripts and before the one that starts them.
// What an app needs to use the two files: the grid's parts by id (#fitTop around #pill and #topmid with #sys; #fitSide around #menu,
// #place and #homeHead; #fitArea; #fitCards around the page's cards; #fitFoot around #fitLog, #cmd and #fitButtons), its event line
// put in #fitLog and its buttons in #fitButtons, and no script or style of its own that places them; a layer for the nodes in the card area's own cell (fit-screen.css), and one
// call of fitScreen.nodes for each set of nodes put in it. No section, card or name of any app is known here.
'use strict';
// How nodes are placed: a set is a list of groups, a group a list of names. Groups stand in columns, each group's names under one
// another and staggered. When they do not all fit, every space closes up together (ease 1 to 0), with as many columns as serve
// best; a long group is folded into two or more; only then does the layer scroll. Every size is measured, none is assumed.
//   ext(w, h, ease)  how far a node reaches from its own point (left, right, top, bottom), for a name of w by h px
//   stacks           how many columns the app likes, while there is room
//   loose            each group is one name, scattered: neighbours are staggered too
//   spots            the app's own spots, one a name, as shares of the room: used while they fit with nothing touching
//   clear            px at the right the app likes to keep free, while there is room
const fitPlan = (() => {
  const SCROLLBAR = 16, mix = (tight, roomy, ease) => tight + (roomy - tight) * ease;
  const spaces = e => ({ side: mix(8, 28, e), end: mix(8, 24, e), row: mix(6, 22, e), gap: mix(12, 48, e), col: mix(12, 40, e), zig: mix(14, 48, e) });
  const total = (list, of) => list.reduce((sum, q) => sum + of(q), 0), most = (list, of) => Math.max(0, ...list.map(of));

  // one group, folded so that no column of it has more than `rows` names; `turn` staggers a loose name by its place in the column
  function block(sizes, rows, S, o, ease, turn) {
    const cols = [];
    for (let i = 0; i < sizes.length; i += rows) {
      const list = sizes.slice(i, i + rows).map((s, j) => ({ ...o.ext(s.w, s.h, ease), dx: o.loose ? (turn % 2) * S.zig : sizes.length === 1 ? S.zig / 2 : (j % 2) * S.zig }));
      const l = most(list, e => e.l), w = l + most(list, e => e.dx + e.r), h = total(list, e => e.t + e.b) + S.row * (list.length - 1);
      cols.push({ list, l, w, h });
    }
    return { cols, w: total(cols, c => c.w) + S.col * (cols.length - 1), h: most(cols, c => c.h) };
  }
  // every group in one of n columns, each to the shortest so far
  function pack(sets, n, rows, o, ease) {
    const S = spaces(ease), cols = Array.from({ length: n }, () => ({ blocks: [], h: 0, w: 0, load: 0 })), name = most(sets.flat(), s => s.h);
    sets.forEach((sizes, i) => {
      if (!sizes.length) return;
      const c = cols.reduce((a, b) => (b.load < a.load ? b : a)), b = block(sizes, rows, S, o, ease, c.blocks.length);
      c.h += b.h + (c.blocks.length ? S.gap : 0); c.load += b.h + 2 * S.row + name; // a group counts one row more than its names 
      c.w = Math.max(c.w, b.w); c.blocks.push({ ...b, i });
    });
    return { S, cols, ease, w: total(cols, c => c.w) + S.col * (n - 1) + 2 * S.side, h: most(cols, c => c.h) + 2 * S.end };
  }
  // the points: columns spread over the width, one gap shared by every column, no larger than a few names
  function spread(sets, p, W, H, o) {
    const S = p.S, n = p.cols.length, at = sets.map(() => []), gapX = n > 1 ? (W - 2 * S.side - total(p.cols, c => c.w)) / (n - 1) : 0;
    const cap = 4.5 * most(sets.flat(), s => s.h), room = p.cols.filter(c => c.blocks.length > 1).map(c => (H - 2 * S.end - total(c.blocks, b => b.h)) / (c.blocks.length - 1));
    const gap = Math.max(S.gap, Math.min(cap, ...room));
    let x = S.side, bottom = 0;
    p.cols.forEach((c, k) => {
      const high = total(c.blocks, b => b.h) + gap * (c.blocks.length - 1), spare = Math.max(0, H - 2 * S.end - high);
      let y = S.end + (o.loose && k % 2 ? Math.min(spare, (c.blocks[0].h + gap) / 2) : 0);
      for (const b of c.blocks) {
        let bx = x;
        for (const q of b.cols) { let qy = y; for (const e of q.list) { at[b.i].push({ x: Math.round(bx + q.l + e.dx), y: Math.round(qy + e.t) }); qy += e.t + e.b + S.row; } bx += q.w + S.col; }
        y += b.h + gap;
      }
      bottom = Math.max(bottom, y - gap); x += c.w + gapX;
    });
    return { at, high: Math.ceil(bottom + spaces(0).end), ease: p.ease };
  }
  // the app's own spots, or null when a name would leave the room or come near another
  function onSpots(sets, W, H, o) {
    const S = spaces(1), all = sets.flat(); if (!o.spots || o.spots.length !== all.length) return null;
    const boxes = [], points = all.map((s, i) => {
      const e = o.ext(s.w, s.h, 1), x = Math.round(mix(S.side + e.l, W - S.side - e.r, o.spots[i][0])), y = Math.round(mix(S.end + e.t, H - S.end - e.b, o.spots[i][1]));
      boxes.push([x - e.l, y - e.t, x + e.r, y + e.b]); return { x, y };
    });
    const near = (a, b) => a[0] < b[2] + S.row && b[0] < a[2] + S.row && a[1] < b[3] + S.row && b[1] < a[3] + S.row;
    if (boxes.some((a, i) => a[0] < 0 || a[1] < 0 || a[2] > W || a[3] > H || boxes.some((b, j) => j > i && near(a, b)))) return null;
    let i = 0; return { at: sets.map(g => g.map(() => points[i++])), high: most(boxes, b => b[3]), ease: 1, spots: true };
  }
  return (W, H, sets, o) => {
    const filled = sets.filter(g => g.length), longest = most(filled, g => g.length);
    if (!filled.length) return { at: sets.map(() => []), high: 0, ease: 1, scrolls: false };
    const like = o.stacks || Math.ceil(filled.length / 2), clear = Math.min(o.clear || 0, W);
    const folds = [...new Set(Array.from({ length: longest }, (_, k) => Math.ceil(longest / (k + 1))))], tries = [];
    for (const rows of folds) for (let n = 1; n <= filled.length; n++) tries.push([rows, n]);
    const roomy = w => { // every space at its best: the least folded, then the number of columns nearest to the app's own
      for (const rows of folds) {
        const good = tries.filter(q => q[0] === rows).map(q => pack(sets, q[1], rows, o, 1)).filter(p => p.w <= w && p.h <= H);
        if (good.length) return spread(sets, good.reduce((a, b) => (Math.abs(b.cols.length - like) <= Math.abs(a.cols.length - like) ? b : a)), w, H, o);
      }
      return null;
    };
    for (const w of clear ? [W - clear, W] : [W]) { const p = onSpots(sets, w, H, o) || roomy(w); if (p) return { ...p, scrolls: false }; }
    let best = null; // the spaces close up, as little as they can
    for (const [rows, n] of tries) {
      const fits = e => { const p = pack(sets, n, rows, o, e); return p.w <= W && p.h <= H ? p : null; };
      let p = fits(0); if (!p) continue;
      for (let lo = 0, hi = 1, k = 0; k < 7; k++) { const e = (lo + hi) / 2, q = fits(e); if (q) { p = q; lo = e; } else hi = e; }
      if (!best || p.ease > best.ease + .02) best = p;
    }
    if (best) return { ...spread(sets, best, W, H, o), scrolls: false };
    const wide = W - SCROLLBAR; // no room even so: the shortest way, and the layer scrolls
    for (const [rows, n] of tries) { const p = pack(sets, n, rows, o, 0); if ((n === 1 && rows === longest) || p.w <= wide) if (!best || p.h < best.h - 1) best = p; }
    return { ...spread(sets, best, wide, 0, o), scrolls: true };
  };
})();

// fitScreen.area is the card area; fitScreen.onArea(f) calls f now and each time its size changes, whatever the cause: the window,
// zoom, Windows scaling, a longer text beside it.
// fitScreen.nodes(layer, set) places a set of nodes in a layer now and each time the layer's room or a name changes size. set is
// what fitPlan takes, and: groups, the elements that hold the names; draw(at, ease), which puts each node on its point, in px from
// the layer's top left; cards, a selector for the page's cards that are open now, wherever they stand and whatever their size. It
// returns { off, under }: off() when the nodes leave the page; under(name) tells whether that name's node lies under an open card, so
// that the app hides it until the card moves, closes or changes size. With cards, the page's body is also told what the names need beside
// a narrow card (--fit-names, a class 'fitUnder' when there is no room for both side by side): fit-screen.css then gives the card its
// width and the layer the room that is left, and the nodes are placed again in it.
const fitScreen = (() => {
  const CARD_LEAST = 260, NAMES_MOST = .42; // px a narrow card needs to be read; the share of the width the names may keep beside it
  const area = document.getElementById('fitArea'), buttons = document.getElementById('fitButtons'), told = [], sets = [], newest = new Map(), heard = new Set();
  const watch = window.ResizeObserver && new ResizeObserver(list => {
    const changed = new Set(list.map(q => q.target));
    if (changed.has(area) || changed.has(buttons)) told.forEach(f => f());
    for (const s of [...sets]) if (changed.has(s.layer) || s.names.some(e => changed.has(e))) s.place();
  });
  if (watch) { watch.observe(area); watch.observe(buttons); }
  function share(set, names) {
    const css = document.body.style, R = area.offsetWidth, widest = () => Math.max(...names.map(e => e.offsetWidth));
    const put = (k, v) => { if (css.getPropertyValue(k) !== v) css.setProperty(k, v); };
    css.removeProperty('--fit-name-most'); // as wide as the names are by themselves, whatever they were cut down to before
    const w = widest(), e = set.ext(w, 0, 0), extra = Math.ceil(e.l + e.r - w) + 32, keep = Math.min(w + extra, Math.floor(R * NAMES_MOST));
    const under = R - keep < CARD_LEAST + 24;
    put('--fit-names', keep + 'px'); document.body.classList.toggle('fitUnder', under);
    return () => { if (!under && w + extra > keep) put('--fit-name-most', keep - extra + 'px'); }; // beside a card a longer name takes more lines
  }
  const LIT = 4; // px a lit menu row reaches out to the right: a layer that scrolls starts beside it (fit-screen.css)
  const scrolls = layer => layer.classList.contains('scrolls');
  // a layer that scrolls is a Tab stop; one that does not, or whose nodes are gone, is none and stands at its top
  function roll(layer, on) {
    layer.classList.toggle('scrolls', on);
    if (on) layer.setAttribute('tabindex', '0'); else { layer.removeAttribute('tabindex'); layer.scrollTop = 0; }
  }
  // the keyboard scrolls a layer too: Up and Down while it, or a node in it, has the focus; Page Up and Page Down from the page itself
  function listen(layer) {
    if (heard.has(layer)) return; heard.add(layer);
    layer.addEventListener('keydown', e => { if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && scrolls(layer)) e.stopPropagation(); });
    addEventListener('keydown', e => {
      if ((e.key !== 'PageUp' && e.key !== 'PageDown') || document.activeElement !== document.body || !scrolls(layer) || !layer.offsetWidth) return;
      e.preventDefault(); layer.scrollBy({ top: (e.key === 'PageUp' ? -.8 : .8) * layer.clientHeight });
    });
  }
  function nodes(layer, set) {
    const names = set.groups.flat(), s = { layer, names, place }; let was = null, reach = [];
    function place() {
      if (!layer.offsetWidth) return; // not shown now; its size changes when it is
      const shorten = set.cards && newest.get(layer) === s ? share(set, names) : null, R = area.offsetWidth || layer.offsetWidth;
      const W = layer.offsetWidth + (scrolls(layer) ? LIT : 0), H = layer.offsetHeight, held = Math.max(0, R - W); if (!H) return;
      if (shorten && held) shorten();
      const sizes = set.groups.map(g => g.map(e => ({ w: e.offsetWidth, h: e.offsetHeight })));
      const key = JSON.stringify([innerWidth, innerHeight, W, sizes]);
      // her reply or a longer line took room these nodes do not need: they hold still
      if (was && was.key === key && !was.plan.scrolls && H <= was.H && was.plan.high <= H) return;
      const plan = fitPlan(W, H, sizes, { ...set, clear: Math.max(0, (set.clear || 0) - held) }); was = { key, H, plan };
      if (newest.get(layer) === s) {
        roll(layer, plan.scrolls); layer.style.setProperty('--fit-high', plan.high + 'px');
      }
      const at = plan.at.flat(); // how far each node reaches, in px from the layer's top left
      reach = sizes.flat().map((q, i) => { const e = set.ext(q.w, q.h, plan.ease), p = at[i]; return { left: p.x - e.l, right: p.x + e.r, top: p.y - e.t, bottom: p.y + e.b }; });
      set.draw(plan.at, plan.ease);
    }
    function under(name) {
      const q = reach[names.indexOf(name)], open = q && set.cards ? [...document.querySelectorAll(set.cards)] : []; if (!open.length) return false;
      const o = layer.getBoundingClientRect(), x = o.left, y = o.top - layer.scrollTop, R = 1; // px: a name's size is a whole number, a card's edge is not
      return open.some(e => { const c = e.getBoundingClientRect(); return x + q.left < c.right - R && x + q.right > c.left + R && y + q.top < c.bottom - R && y + q.bottom > c.top + R; });
    }
    if (newest.get(layer)) layer.scrollTop = 0;
    newest.set(layer, s); sets.push(s); listen(layer);
    if (watch) { watch.observe(layer); names.forEach(e => watch.observe(e)); }
    place();
    return { under, off() {
      const i = sets.indexOf(s); if (i >= 0) sets.splice(i, 1); if (watch) names.forEach(e => watch.unobserve(e));
      if (newest.get(layer) === s) { newest.delete(layer); roll(layer, false); } // no other set has come in its place
    } };
  }
  return { area, nodes, plan: fitPlan, onArea: f => { told.push(f); f(); } };
})();
// the menu's small lines show ('lines') while the menu with all of them takes no more than AIRY of its column, the title's and a good
// deal of open room left over; a menu taller than its room draws its rows together ('tight'), and scrolls if that is not enough (city.css #menu.scrolls)
function fitMenu() {
  const AIRY = .6, m = document.getElementById('menu'), column = m && m.parentElement; if (!m) return;
  if (column) { m.classList.toggle('lines', true); m.classList.toggle('lines', m.scrollHeight <= AIRY * column.clientHeight); }
  const over = () => m.scrollHeight > m.clientHeight + 1;
  m.classList.toggle('tight', false); m.classList.toggle('tight', over()); m.classList.toggle('scrolls', over());
}
// the typing bar's hint is read whole: --fit-ask is how wide the bar must be for it
function fitAsk() {
  const q = document.querySelector('#bar input'), bar = q && q.closest('#bar'); if (!q || !q.placeholder) return;
  const c = getComputedStyle(q), pen = document.createElement('canvas').getContext('2d'); pen.font = c.font;
  const rest = bar.offsetWidth - q.clientWidth + parseFloat(c.paddingLeft) + parseFloat(c.paddingRight);
  document.getElementById('cmd').style.setProperty('--fit-ask', Math.ceil(pen.measureText(q.placeholder).width + rest + 3) + 'px');
}
// the event line: more rows than there is room for, and its box scrolls, back at the newest with each new line (fit-screen.css)
function fitLog() {
  const box = document.getElementById('fitLog'), log = box.firstElementChild; if (!log) return;
  box.classList.remove('scrolls'); box.classList.toggle('scrolls', log.scrollHeight > log.clientHeight + 1);
}
{
  const box = document.getElementById('fitLog');
  if (window.ResizeObserver && window.MutationObserver) {
    new ResizeObserver(fitLog).observe(box);
    new MutationObserver(() => { fitLog(); if (box.firstElementChild) box.firstElementChild.scrollTop = 0; }).observe(box, { childList: true, subtree: true });
    new MutationObserver(fitAsk).observe(document.getElementById('cmd'), { subtree: true, attributeFilter: ['placeholder'] });
    // a card or the title changes size after the area did: whether the title has to step aside is looked at again
    const meet = new ResizeObserver(() => { if (typeof cur !== 'undefined' && cur) hushCaptions(); });
    for (const e of [...document.getElementById('fitCards').children, document.getElementById('place'), document.getElementById('homeHead')]) meet.observe(e);
  }
}
// each new reply starts at its top (one longer than its room scrolls beside an open card: fit-screen.css)
{
  const her = document.getElementById('reply');
  if (her && window.MutationObserver) new MutationObserver(() => { her.scrollTop = 0; }).observe(her, { childList: true });
}
// 'beside' = the layout has put the title beside the menu, not under it
function fitCaptions() {
  fitMenu(); fitAsk(); fitLog();
  const right = document.getElementById('menu').getBoundingClientRect().right, more = px => document.body.style.setProperty('--fit-more', px + 'px');
  for (const id of ['place', 'homeHead']) { // worked out from the start each time, so that nothing stays from an earlier size
    const e = document.getElementById(id), stands = () => e.getBoundingClientRect().left > right; if (e.getBoundingClientRect().height <= 1) continue;
    const wraps = () => { const h = e.offsetHeight; e.classList.add('oneLine'); const one = e.offsetHeight; e.classList.remove('oneLine'); more(Math.max(0, h - one)); };
    e.classList.remove('beside'); more(0);
    e.classList.toggle('beside', stands()); wraps();
    if (!e.classList.contains('beside') && stands()) { e.classList.add('beside'); wraps(); }
  }
  // 'wide' = the buttons stand in one row, so her reply, which is above them, may reach out over them (fit-screen.css)
  const row = [...document.querySelectorAll('#fitButtons button')].map(b => Math.round(b.getBoundingClientRect().top));
  document.getElementById('cmd').classList.toggle('wide', row.every(y => y === row[0]));
  fixedCache.t = -1e9; hushCaptions();
}
fitScreen.onArea(() => { if (typeof cur !== 'undefined' && cur) fitCaptions(); });
