# Check T63 (SPEC 1.9.8, CL-168): probes the REAL width of every source file named in clips4k.json
# (ffprobe, not the cut script's own note) and writes results-srcwidths.json for the page test.
# Usage: python -I srcwidths.py [--json clips4k.json] [--out file]
"""Probe the real width of every source file named in clips4k.json."""

import json
import os
import subprocess
import sys

FF = (
    os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages")
    + r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)
FP = FF.replace("ffmpeg.exe", "ffprobe.exe")
HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
js = os.path.join(HERE, "clips4k.json")
out = os.path.join(HERE, "results-srcwidths.json")
while a:
    x = a.pop(0)
    if x == "--json":
        js = a.pop(0)
    elif x == "--out":
        out = a.pop(0)
res = {}
for k, v in json.load(open(js)).items():
    if not v.get("source"):
        continue
    p = v["source"]
    w = 0
    grid = None
    if os.path.exists(p):
        o = subprocess.run(
            [
                FP,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width",
                "-of",
                "csv=p=0",
                p,
            ],
            capture_output=True,
            text=True,
        ).stdout.split()
        try:
            w = int(o[0].split(",")[0])
        except Exception:
            w = 0
        grid = None
        if p.lower().endswith(
            (".heic", ".heif")
            # a phone photo is stored as 512 px tiles; ffprobe's stream width is one tile, the
            # picture
            # is the tile grid
        ):
            g = subprocess.run(
                [FP, "-v", "error", "-show_stream_groups", "-of", "json", p],
                capture_output=True,
                text=True,
            ).stdout
            try:
                for sg in json.loads(g).get("stream_groups", []):
                    for c in sg.get("components", []):
                        if (
                            "width" in c
                            and "height" in c
                            and (
                                not grid or int(c["width"]) * int(c["height"]) > grid[0] * grid[1]
                            )
                        ):
                            grid = [
                                int(c["width"]),
                                int(c["height"]),
                            ]  # the largest grid (the photo, not its preview)
            except Exception:
                grid = None
            if grid:
                w = min(
                    grid
                )  # the narrower side, so the width counts whichever way the photo is turned
    res[k] = {"source": p, "width": w}
    if grid:
        res[k]["tile_grid"] = grid
    print(k, w, p, flush=True)
json.dump(res, open(out, "w"), indent=1)
