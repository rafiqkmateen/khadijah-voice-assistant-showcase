// Fixed tag spots for a section view (moved here from app.js, audit 2026-12-19 H1). A section holds its tags still: each tag
// has a spot given as shares (left, top) of the open pane, and tagSpotXY turns a spot into the pixel spot of the tag's top left
// with the page's own layout arithmetic. tagSpots picks the spots for a section: its night list when that has room for every
// tag (the first n), else the smallest day list with room, else spots worked out here in pixels so no tag sits on another. From
// some window widths on, a section has a list of its own (FXOWN) in place of the night or day list.
// Loaded before app.js (index.html). Pure functions: no page element is read here; app.js passes the layout in.
'use strict';
// scattered fixed spots over the whole open pane (left, top as shares of it), by how many tags a section has; a triangle for three, a spread for five; six = the five kept as they were plus one low on the left for Khadijah's GitHub (CL-211); seven = the six kept plus one (audit 2026-12-19 H1) // hookup-D
const FXSPOTS = { 1: [[.45, .3]], 2: [[.04, .1], [.92, .7]], 3: [[.03, .05], [.96, .12], [.5, .85]], 5: [[.02, .04], [.36, .38], [.70, .06], [.97, .56], [.55, .92]], 6: [[.02, .04], [.36, .38], [.70, .06], [.97, .56], [.55, .92], [.02, .8]], 7: [[.02, .04], [.36, .38], [.70, .06], [.97, .56], [.55, .92], [.02, .8], [.78, .3]] };
// a short window (place name beside the menu): two staggered rows, spaced by the widest tag (fix pass 2026-11-15); six adds one between the rows on the left (CL-211); seven (audit 2026-12-19 H1) // hookup-D
const FXSPOTS_S = { 1: [[.5, .5]], 2: [[.04, .08], [.96, .92]], 3: [[0, 0], [.5, 1], [1, .1]], 5: [[0, 0], [.25, 1], [.5, .08], [.75, .92], [1, 0]], 6: [[0, 0], [.25, 1], [.5, .08], [.75, .92], [1, 0], [0, .5]], 7: [[0, 0], [.25, 1], [.5, .08], [.75, .92], [1, 0], [0, .5], [1, .5]] };
// night views only (CL-169, scripts\city\pickspots.py from scripts\city\litmap.mjs): each tag's spot (left, top shares of the open pane) chosen so the real picture under its dot stays lit through the loop; s = a short window (place name beside the menu, fix pass 2026-11-15, from a lit map at 1333 by 633 and 1333 by 687); n = laptop, w = 49-inch // hookup-D row4 (CL-187: the Drone night tags up and apart, clear of the typing bar; in n both picked again on 2026-12-24 for the page height of his laptop, 932 px: lower and almost level, each on a lit part of the film with clear room at 932, 987 and 1019; in w spot 2 picked again the same day at 3840x945, lit at 40 of 48 moments and in 85 of 100 frames of the film, and spot 1 on 2026-12-25, on the lit rail of the walkway, lit at 44 of 48 and in 90 of 100); System's spots 1 and 3 in n and 1, 2 and 5 in w picked again on 2026-12-24 and 25 on its night film of 2026-12-12 (a server room), off the dark racks and the dark clothes of the woman in it, spot 3 in n on the glass wall at the left with its tag clear of her head all through the film, all lit at 48 of 48 moments at 1707x932 and 3840x945; Market Research's spot 1 in n and w and spot 3 in w picked again on 2026-12-25 on its night film (a man at three screens), off the dark desk onto the lit window behind the screens, lit at 48 of 48 moments, and both in w again on 2026-12-26, clear of three lines of her reply, lit at 48 of 48; the AI view's seven (2026-12-23, plan item 60) stand on the two roads and the crossing of its night film of 2026-12-10: in w (picked again on 2026-12-26, clear of her reply) three are on the left road, three on the right, Gemini's among them, and one on the crossing; in n spot 1 is on the left road, 2 on the crossing, 3 on the right road, then (the right road has room for one tag) two more on the left road and two on the crossing; in s the right road is out of reach, so left road and crossing only, spots 2 and 5 exchanged on 2026-12-26 to clear her reply; all measured lit on that film's frames, n and s at 11 of 12 moments of the loop or more, w at 40 of 48 or more at 3840x945; in n spots 2 and 7 were moved a few px on 2026-12-24, so that they hold at 932 too, and spot 5 on 2026-12-26, clear of three lines of her reply; tests/test_tag_spots.mjs holds the zones for w and n, so a new film needs new spots
const FXNIGHT = {"research":{"s":[[0.72,0.12],[0,0],[0.98,0.6]],"n":[[0.998,0.785],[0.332,0.108],[0.75,0.6]],"w":[[0.45,0.77],[0.428,0.044],[0.64,0.74]]},"system":{"s":[[0,0.1],[0.06,0.6],[0.57,0.6],[1,0.1],[1,0.6]],"n":[[0.889,0.846],[0.45,0.1],[0.275,0.5],[0.567,0.724],[0.81,0.42]],"w":[[0.725,0.079],[0.67,0.524],[0.472,0.042],[0.33,0.268],[0.746,0.579]]},"claude":{"s":[[0.38,0.475],[0.85,0.6],[0,0.1],[1,1],[0.51,0.85],[0,0.85],[0.93,0.8]],"n":[[0.02,0.25],[0.614,1],[1,0.5],[0.16,1],[1,0.795],[0.3,0.575],[0.9,0.69]],"w":[[0.12,0.075],[0.8,0.6],[0.91,0.42],[0.27,0.95],[0.9,0.725],[0.6,0.78],[0.22,0.5]]},"drone":{"s":[[0,0.96],[1,0.48]],"n":[[0.98,0.468],[0.522,0.758]],"w":[[0.674,0.421],[0.794,0.57]]},"personal":{"s":[[0.66,0.7]],"n":[[0.45,0.8]],"w":[[0.96,0.16]]}};
// Picked on 2026-12-27, each lit at 42 of 48 moments or more: Market Research and Drone in s (at 633 and 687 high, clear of two lines of her reply);
// Personal Core in n (from 1707 wide) and w, clear of the three heads on its night film, and in s under the heads, lit at 48 of 48.
// A section's own spots, by day or by night, from a window width on (px, the widest first), checked on its films on 2026-12-26 and 27.
// Such a list stands in only for one of the same length, so every other count of tags keeps its place; never in a short window.
const FXTHREE = [[.03, .05], [.96, .12], [.58, .78]]; // the shared three, the third clear of three lines of her reply
const FXOWN = {
  'system day': [[2665, [[.02, .04], [.36, .38], [.95, .06], [.97, .56], [.55, .8]]], [2041, [[.02, .04], [.36, .38], [.70, .06], [.97, .56], [.55, .8]]]],
  'system night': [[3781, FXNIGHT.system.w], [2500, [[.6, .78], [.56, .46], [.48, .16], [.32, 0], [.41, .72]]], [2041, [[.68, .78], [.6, .56], [.42, .28], [.36, 0], [.36, .7]]]],
  'research night': [[2601, FXNIGHT.research.w], [2041, [[.29, .82], [.332, .108], [.75, .6]]]], 'personal night': [[2601, FXNIGHT.personal.w], [2041, [[.65, .7]]]],
  'city day': [[2041, FXTHREE]], // the city section of a copy made by Setup, which is never at night
  'research day': [[2041, FXTHREE]], 'cartagena day': [[2041, FXTHREE]], 'cartagena night': [[2041, FXTHREE]],
  'claude night': [[2041, FXNIGHT.claude.w]],
};
// What a film shows, in its own px (left, top, right, bottom), measured over its whole loop on 2026-12-27: the heads a name keeps clear
// of, and the ground that is lit (48 or more of 255 at 27 of 30 moments or more). Another film needs new boxes.
const FXFILM = { 'personal-night': {
  heads: [[1265, 190, 1605, 445], [1770, 195, 1995, 460], [2175, 215, 2380, 460]],
  lit: [[2512, 120, 3088, 400], [3600, 144, 3776, 344], [408, 48, 584, 200], [840, 184, 1048, 312], [1848, 664, 2016, 744], [2168, 488, 2400, 528], [2400, 464, 2504, 640], [2576, 464, 2688, 544], [2632, 56, 2952, 120], [1616, 576, 1688, 608]] },
  // the woman of the server room, at 60 moments; its five names keep the spots picked for them, and only one that lies on her head steps aside (keep)
  'system-night': { keep: true, heads: [[1985, 140, 2165, 310]],
    lit: [[1584, 728, 2016, 1080], [1584, 0, 1824, 264], [1576, 304, 1704, 720], [1752, 304, 1880, 712], [1432, 304, 1528, 712], [1432, 0, 1544, 280], [1824, 136, 2000, 272], [1928, 304, 1984, 712], [1224, 40, 1272, 488], [1824, 0, 2264, 40], [1432, 728, 1536, 888], [1192, 536, 1288, 688], [1904, 40, 2040, 120], [1336, 120, 1368, 456], [2152, 584, 2232, 696]] } };
const FXSTEM = 34; // length of the stem on a fixed section tag, px

// The pixel spot (top left of the tag) for spot sp = [left share, top share]. g is the layout: W, H, aL (the open pane's left
// edge), th (tag height), tw (widest tag), cramped (a short window), yT (under the readout), place {top, right}, bar {left,
// right, top, width}, text (the ground of her reply at its full height, a box, or nothing). The same arithmetic the page has used since the fix pass of 2026-11-15.
function tagSpotXY(sp, g) {
  const th = g.th, aL = g.aL, W = g.W, H = g.H, pr = g.place, bar = g.bar;
  if (g.cramped) {
    const x = Math.round(aL + sp[0] * Math.max(0, W - 452 - aL - g.tw));
    // above the place name; a tag wholly right of it may come down to the typing bar
    const yM = x > pr.right + 12 ? Math.min(H - 130, bar.width ? bar.top - 16 : H) - (th + 4 + FXSTEM + 8) : pr.top - 6 - (th + 4 + FXSTEM + 12);
    return { x, y: Math.round(g.yT + sp[1] * Math.max(0, yM - g.yT)) };
  }
  const x = Math.round(aL + sp[0] * Math.max(0, W - 470 - aL - 230));
  const pinH = th + 4 + FXSTEM + 8;
  let yMax = (x < 930 ? H - 352 : H - 130) - pinH; if (bar.width && bar.right > x - 10 && bar.left < x + 240) yMax = Math.min(yMax, bar.top - 16 - pinH);
  return { x, y: Math.round(132 + sp[1] * Math.max(0, yMax - 132)) };
}

// The point of the film (in the film's own pixels) under the point x, y of the screen. box is where the film stands on the page
// (its getBoundingClientRect), vw and vh its own size; the film fills the box, cut and centered (object-fit: cover). scale =
// screen pixels to one film pixel, so a patch of n screen pixels is n / scale film pixels. The page's checks read the light here.
function filmPoint(x, y, box, vw, vh) {
  const scale = Math.max(box.width / vw, box.height / vh);
  return { x: (x - box.left - box.width / 2) / scale + vw / 2, y: (y - box.top - box.height / 2) / scale + vh / 2, scale };
}

// The boxes a pinned tag covers at pixel spot p: the tag, and the stem with its dot under the tag's left end.
function tagSpotBoxes(p, g) {
  const w = g.tw || 200, top = p.y + g.th;
  return [[p.x, p.y, p.x + w, top], [p.x + 7, top, p.x + 21, top + 4 + FXSTEM + 7]];
}
function tagSpotsClash(a, b, gap) {
  return a.some(r => b.some(q => r[0] < q[2] + gap && q[0] < r[2] + gap && r[1] < q[3] + gap && q[1] < r[3] + gap));
}

// Spots for n tags worked out in pixels: start from the largest list (kept as it is), then add, one at a time, the share-grid
// spot whose tag touches no tag already placed (and, where it can, no stem either) and lies farthest from them. Where none is
// free, the spot that covers the fewest others is taken, so a tag is never put on top of another while any room is left.
function tagSpotsFree(n, start, g) {
  const out = start.slice(0, n), at = out.map(sp => tagSpotXY(sp, g)), boxes = at.map(p => tagSpotBoxes(p, g));
  const grid = []; for (let j = 0; j <= 20; j++) for (let i = 0; i <= 40; i++) grid.push([i / 40, j / 20]);
  while (out.length < n) {
    let best = null, bestScore = -Infinity;
    for (const sp of grid) {
      const p = tagSpotXY(sp, g), b = tagSpotBoxes(p, g);
      const tags = boxes.filter(o => tagSpotsClash([b[0]], [o[0]], 4)).length;
      const stems = boxes.filter(o => tagSpotsClash(b, o, 2)).length;
      const far = at.length ? Math.min(...at.map(q => Math.hypot(q.x - p.x, q.y - p.y))) : 0;
      const score = -tags * 1e6 - stems * 1e4 + far;
      if (score > bestScore) { bestScore = score; best = [sp, p, b]; }
    }
    out.push(best[0]); at.push(best[1]); boxes.push(best[2]);
  }
  return out;
}

// A short window's shared list, with every tag that would stand in the ground of her reply raised until it is clear. A tag that
// would then touch another one keeps its place, and so does one with no room above the reply.
function tagSpotsOffReply(list, g) {
  if (!g.text) return list;
  const out = list.slice(), boxes = sp => tagSpotBoxes(tagSpotXY(sp, g), g);
  const text = [g.text];
  const inReply = sp => tagSpotsClash(boxes(sp), text, 9); // 4 px clear, and the dot's ring, which reaches 4 px below these boxes
  out.forEach((sp, i) => {
    if (!inReply(sp)) return;
    let top = sp[1]; while (top > 0 && inReply([sp[0], top])) top = Math.max(0, Math.round(top * 100 - 1) / 100);
    const up = [sp[0], top];
    if (!inReply(up) && !out.some((o, j) => j !== i && tagSpotsClash(boxes(up), boxes(o), 4))) out[i] = up;
  });
  return out;
}

// A name's dot on such a film, in the page's px: `at`, her own spot, when it is on lit ground and its boxes are clear there, else the nearest clear point on lit
// ground, or null. M is how the film lies on the page ({ s, tx, ty }, layout in app.js), boxes(dot) what the name covers, clear(boxes)
// tells whether the page has room for it there. A head is kept clear by HEAD_CLEAR px. With keep, `at` stands wherever it touches no head.
const HEAD_CLEAR = 12.5; // 12, and what rounding a tag's size can take
function tagSpotOffHeads(at, film, M, boxes, clear, keep) {
  const on = q => [M.tx + q[0] * M.s, M.ty + q[1] * M.s, M.tx + q[2] * M.s, M.ty + q[3] * M.s], heads = film.heads.map(on), lit = film.lit.map(on);
  const good = dot => { const b = boxes(dot); return !tagSpotsClash(b, heads, HEAD_CLEAR) && clear(b); };
  if (keep ? !tagSpotsClash(boxes(at), heads, 0) : lit.some(z => at.x >= z[0] && at.x <= z[2] && at.y >= z[1] && at.y <= z[3]) && good(at)) return at;
  let best = null, near = Infinity; const steps = (a, b, n = keep ? Math.max(8, Math.ceil((b - a) / 12)) : 8) => Array.from({ length: n + 1 }, (_, i) => Math.round(a + (b - a) * i / n));
  for (const [l, t, r, b] of lit) for (const x of steps(l + 2, r - 2)) for (const y of steps(t + 2, b - 2)) {
    const far = Math.hypot(x - at.x, y - at.y); if (far < near && good({ x, y })) { near = far; best = { x, y }; }
  }
  return best;
}

// The spots for the n tags of a section: night (true on a night picture) uses the view's night list for this screen class
// ('s' short window, 'n' laptop, 'w' wide) when it has at least n spots (the first n); else the smallest day list with at least
// n spots (the first n); else spots worked out for this layout g. The view's own list for this window width (FXOWN) stands in for
// a list of the same length. Always n spots, so no tag wraps onto another's spot.
function tagSpots(viewId, cls, n, night, g) {
  const nightList = (FXNIGHT[viewId] || {})[cls], T = cls === 's' ? FXSPOTS_S : FXSPOTS, sizes = Object.keys(T).map(Number).sort((a, b) => a - b);
  const list = night && Array.isArray(nightList) && nightList.length >= n ? nightList : T[sizes.find(k => k >= n)];
  if (!list) return tagSpotsFree(n, T[sizes[sizes.length - 1]], g);
  const own = cls === 's' ? null : (FXOWN[`${viewId} ${night ? 'night' : 'day'}`] || []).find(([from, spots]) => g.W >= from && spots.length === list.length);
  const spots = (own ? own[1] : list).slice(0, n);
  return cls === 's' && list !== nightList ? tagSpotsOffReply(spots, g) : spots;
}
