# Share of each clip's frames in which every tag sits inside the part of the picture that each
# screen shows (CL-167).
"""Measure how often every tag sits inside the part of the picture a screen shows."""

import json
import sys

s = open("tracks-4k.js").read()
a = json.loads(s.split("const TRACKS4K = ", 1)[1].rstrip().rstrip(";"))
for k in sys.argv[1:]:
    for aid, p in a[k]["pts"].items():
        n = len(p) // 2
        r = []
        for W, H in [(1707, 987), (3840, 1000)]:
            sc = max(W / 3840, H / 1080)
            vx0 = (3840 - W / sc) / 2
            vy0 = (1080 - H / sc) / 2
            r.append(
                round(
                    100
                    * sum(
                        1
                        for i in range(n)
                        if vx0 <= p[2 * i] <= 3840 - vx0 and vy0 <= p[2 * i + 1] <= 1080 - vy0
                    )
                    / n
                )
            )
        print(k, aid, r, p[0:2], p[n : n + 2], p[-2:])
