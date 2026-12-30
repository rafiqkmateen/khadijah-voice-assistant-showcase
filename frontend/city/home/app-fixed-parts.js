// The City page script, the fixed parts and their boxes: what nothing may touch. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- nothing touches (SPEC C22): the fixed parts and their boxes
const FIXED = ['#menu button', '#sys', '#sysB', '#pill', '#cbHerWarn', '#place', '#homeHead', '#today', '#bar', '#panel', '#title'];
let fixedCache = { t: -1e9, list: [] };
function fixedBoxes() {
  const now = performance.now(); if (now - fixedCache.t < 250) return fixedCache.list;
  const list = [];
  for (const sel of FIXED) for (const e of document.querySelectorAll(sel)) {
    if (sel === '#panel' && !e.classList.contains('open')) continue;
    if (sel === '#title' && !document.body.classList.contains('intro')) continue;
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    let op = 1; for (let q = e; q && q !== document.body; q = q.parentElement) op *= +getComputedStyle(q).opacity;
    if (op < .05 && sel !== '#panel') continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    list.push({ sel, r });
  }
  return (fixedCache = { t: now, list }).list;
}
function hitsFixed(x, y, w, h, skip) {
  const g = 6;
  for (const b of fixedBoxes()) { if (skip && skip.includes(b.sel)) continue; const r = b.r;
    if (x < r.right + g && x + w > r.left - g && y < r.bottom + g && y + h > r.top - g) return b.sel; }
  return null;
}

