"""Turn litmap-<W>x<H>.json into night tag spots.

A spot is a share of the open pane (left, top) for each tag, per screen class.
Usage: python pickspots.py   (reads litmap-1707x987.json and litmap-3840x1000.json, prints the
FXNIGHT table for frontend/city/home/parts/tag-spots.js)
A dot may sit only where the page's own layout can put it (the same arithmetic as updateLabels),
only where the real night picture stayed lit at all 16 moments of the loop, apart from the other
dots, and spread over the pane.
"""

import itertools
import json
import math
import sys

# lit at least this many of the 16 moments (the page check, T66, allows two dark moments in twelve)
MINCNT = 13
LIMIT = 48  # the page check (T66) wants a patch mean of at least this at every moment
DOT_DX = 14  # dot x = tag x + 14
SEP_X, SEP_Y = 280, 130  # two dots at least this far apart in x or in y (tags are about 240 by 55)


def reach(o, W, H, dx, dy):
    """Return (sx, sy) shares if the layout can put a dot at (dx, dy), else None."""
    th, stem = o["th"], o["stem"]
    pinH = th + 4 + stem + 8
    aL = o["aL"]
    x = dx - DOT_DX
    span = max(0, W - 470 - aL - 230)
    if x < aL or x > aL + span:
        return None
    yMax = (H - 352 if x < 930 else H - 130) - pinH
    b = o["bar"]
    if b["w"] and b["r"] > x - 10 and b["l"] < x + 240:
        yMax = min(yMax, b["t"] - 16 - pinH)
    y = dy - (th + 4 + stem)
    if y < 132 or y > yMax or yMax <= 132:
        return None
    return round((x - aL) / span, 3) if span else 0, round((y - 132) / (yMax - 132), 3)


def pick(o, W, H):
    """Pick the best spots for one view's tags."""
    n = len(o["tags"])
    cands = []
    for j, y in enumerate(o["ys"]):
        for i, x in enumerate(o["xs"]):
            if o["cnt"][j][i] < MINCNT or o["av"][j][i] < LIMIT + 8:
                continue
            r = reach(o, W, H, x, y)
            if r:
                cands.append((o["cnt"][j][i] * 1000 + min(o["av"][j][i], 90), x, y, r))
    cands.sort(reverse=True)
    kept = []  # thin the list so the best few are not all in one bright blob
    for c in cands:
        if all(abs(c[1] - k[1]) >= 72 or abs(c[2] - k[2]) >= 72 for k in kept):
            kept.append(c)
    cands = kept[:45]
    if len(cands) < n:
        return None, f"only {len(cands)} usable spots for {n} tags"
    best = None
    for combo in itertools.combinations(cands, n):
        ok = all(
            abs(a[1] - b[1]) >= SEP_X or abs(a[2] - b[2]) >= SEP_Y
            for a, b in itertools.combinations(combo, 2)
        )
        if not ok:
            continue
        xs = [c[1] for c in combo]
        ys = [c[2] for c in combo]
        if n >= 3 and (max(xs) - min(xs) < 200 or max(ys) - min(ys) < 140):
            continue
        lit = min(c[0] for c in combo)
        dist = min(
            [math.hypot(a[1] - b[1], a[2] - b[2]) for a, b in itertools.combinations(combo, 2)]
            or [999]
        )
        score = (lit, min(dist, 600))
        if best is None or score > best[0]:
            best = (score, combo)
    if not best:
        return None, "no spread of spots that are lit all loop"
    return best, ""


def main():
    """Print the night spot table."""
    out = {}
    for cls, f in (("n", "litmap-1707x987.json"), ("w", "litmap-3840x1000.json")):
        d = json.load(open(f, encoding="utf-8"))
        for v, o in d["views"].items():
            best, why = pick(o, d["W"], d["H"])
            if not best:
                print(f"{v} {cls}: NONE ({why})", file=sys.stderr)
                continue
            (score, combo) = best
            print(
                f"{v} {cls}: lit-score {score[0]:.0f} apart {score[1]:.0f} dots",
                [(c[1], c[2]) for c in combo],
                file=sys.stderr,
            )
            out.setdefault(v, {})[cls] = [list(c[3]) for c in combo]
    print(json.dumps(out))


main()
