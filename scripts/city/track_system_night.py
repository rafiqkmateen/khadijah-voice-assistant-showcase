# Writes System's night tracks into ../tracks-4k.js (CL-170). At night every System tag sits on a
# fixed spot on the screen (SPEC C52, C62), so its track is where its dot sits in the 3840x1080
# clip at his laptop's 1707x987 (cover, centred): one place for every frame of the full sequence (N
# frames, the loop is frames xf..N-1, see tools/system-night-frames.json). Only the system-night
# entry is replaced.
# Usage: python track_system_night.py <pickspots_system output .json>
"""Write System's night tracks into tracks-4k.js."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "frontend", "city", "home", "tracks-4k.js")
p = json.load(open(sys.argv[1], encoding="utf-8-sig"))
fm = json.load(open(os.path.join(HERE, "system-night-frames.json")))
N, X = fm["N"], fm["X"]
s = open(OUT, encoding="utf-8").read()
head, body = s.split("const TRACKS4K = ", 1)
T = json.loads(body.rstrip().rstrip(";"))
T["system-night"] = {
    "file": "c4k-system-night-loop.mp4",
    "fps": 30,
    "i0": 0,
    "i1": N - 1,
    "w": 3840,
    "h": 1080,
    "loop": "xf",
    "xf": X,
    "pts": {
        tid: [v for _ in range(N) for v in pt] for tid, pt in zip(p["tags"], p["clip_points_1707"])
    },
}
open(OUT, "w", encoding="utf-8").write(
    head + "const TRACKS4K = " + json.dumps(T, separators=(",", ":")) + ";\n"
)
print(
    "system-night",
    N,
    "frames,",
    len(p["tags"]),
    "tags:",
    dict(zip(p["tags"], p["clip_points_1707"])),
)
