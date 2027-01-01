# Makes a night clip of The City from one of the owner's own cuts as a there-and-back loop (Market
# Research night, 2026-11-15). Why there-and-back: the shot moves one way only (the drone sinks and
# pushes toward the Pandora tower, so the near towers slide against the bay behind them), so no
# later moment ever matches an earlier one and any dissolve at the wrap doubles the picture (a
# ghost). Needs market_stab.npy (the camera path, made by stab.py) next to it.
# Played forward and then backward, the loop wraps on the very picture it started from: nothing is
# laid over anything else. The turns ease in and out over R seconds (speed falls to zero and rises
# again), so there is no bounce; between turns the footage runs at its real speed. In the eased
# turns a frame between two pictures is a mix of the two NEIGHBOURING pictures (1/30 s apart, a
# pixel or two of movement), never of two distant moments.
# The sources hold each picture twice (59.94 fps files of 29.97 fps footage): only one copy of each
# picture is used. The 3840x1080 strip is a window at full source size (never enlarged) that moves
# up and down to keep the subject in place. Writes into --out: c4k-<key>-loop.mp4 (shown),
# c4k-<key>-src.mp4 (all frames at 1920x540, for the dots and checks), c4k-<key>-loop.jpg (poster)
# and <key>-frames.json (frame map). The clips4k.json entry is printed, not written.
# Usage: python cut_pingpong.py <key> --out <folder> [--preview <folder>]
# Needs frame_count.py beside it.
"""Make a night clip of The City from one of the owner's cuts as a there-and-back loop."""

import json
import math
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np
from frame_count import count_frames

FF = (
    os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages")
    + r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)
FP = FF.replace("ffmpeg.exe", "ffprobe.exe")
HERE = os.path.dirname(os.path.abspath(__file__))
# his own graded cuts: a light finish only, blacks stay black
GRADE = "eq=contrast=1.05:gamma=0.94:saturation=1.05,unsharp=5:5:0.3"
CFG = {
    # p0, p1: first and last picture used (picture = one distinct frame); R: seconds of each eased
    # turn path: camera path file (stab.py) whose vertical shift the window follows; anchor: the
    # point (picture-p0 px) kept at strip row 'row'
    "research": dict(
        src=os.path.expanduser(r"~\Media to work on\market.mp4"),
        off=0,
        p0=0,
        p1=176,
        R=1.6,
        path="market_stab.npy",
        anchor=(1930, 1190),
        row=930,
        how="his Panama cut (the Pandora tower), the 5.9 s before the camera tilts up, one "
        "copy of each picture, real speed; played forward then back with eased turns, "
        "so the wrap lands on the same picture (no dissolve); full-size window that "
        "rides up and down with the tower",
    ),
    # Drone night (CL-187, the owner 2026-11-16): 24 s of Circle.mp4, real speed, there and back.
    # keys: (seconds of his film, window top row in source px); the window only moves up and down.
    "drone-night": dict(
        src=os.path.expanduser(r"~\Media to work on\Circle.mp4"),
        off=0,
        p0=0,
        p1=719,
        R=2.0,
        keys=[(0, 740), (2, 840), (4, 980), (5.5, 1080), (12, 1080), (17, 1000), (24, 1000)],
        grade="hqdn3d=1.5:1.2:2:2",
        mbps=18,
        how="his Circle cut (the lit hilltop building with the castle tower), all 24 s, one copy "
        "of each picture, real speed; played forward then back with eased turns, so the wrap "
        "lands on the same picture (no dissolve, no whip); full-size window that moves up and "
        "down with the building; light noise clean-up only",
    ),
}
a = sys.argv[1:]
KEY = a.pop(0)
LOOP_KEY = {"research": "research-night"}.get(KEY, KEY)  # the Home clip names say day or night
OUT = None
PREVIEW = None
while a:
    k = a.pop(0)
    if k == "--out":
        OUT = a.pop(0)
    elif k == "--preview":
        PREVIEW = a.pop(0)
C = CFG[KEY]
GR = C.get("grade", GRADE)  # this clip's own finish, else the shared one
SRC = C["src"]
D = C["p1"] - C["p0"]
Rf = (
    int(round(C["R"] * 30 / 2)) * 2
)  # frames of each turn, even, so each turn covers a whole number of pictures
assert D > Rf, "stretch shorter than its two turns"


# ---- 1. positions: the forward half, s_j in pictures from p0, for j = 0..J (s_J = D)
def s_of(j):
    """Return the picture position for frame j."""
    if j <= Rf:
        return (j - Rf / math.pi * math.sin(math.pi * j / Rf)) / 2
    Cn = D - Rf  # frames at real speed (one picture per frame)
    if j <= Rf + Cn:
        return Rf / 2 + (j - Rf)
    jj = 2 * Rf + Cn - j
    return D - (jj - Rf / math.pi * math.sin(math.pi * jj / Rf)) / 2


J = 2 * Rf + (D - Rf)
fwd = [s_of(j) for j in range(J + 1)]
assert abs(fwd[-1] - D) < 1e-9 and all(b >= a_ for a_, b in zip(fwd, fwd[1:]))
P = fwd + fwd[-2:0:-1]  # there and back: wraps from P[-1] (= fwd[1]) to P[0] (= fwd[0])
seq = [
    P[-2],
    P[-1],
] + P  # X = 2 frames held back so the page's frame model (loop = frames X..N-1) holds
X = 2
N = len(seq)

# ---- 2. the window's path: top row y (source px) for every picture, keeping the anchor at strip
# row 'row'
if "keys" in C:  # the window path is given as keyframes (seconds of his film, top row)
    kt, ky = zip(*C["keys"])
    ys = np.interp(np.arange(C["p1"] - C["p0"] + 1) * 1001 / 30000, kt, ky)
else:
    r = np.load(os.path.join(HERE, C["path"]))
    idx = {int(row[0]): row for row in r}
    ys = []
    for p in range(C["p0"], C["p1"] + 1):
        a_, b_, tx, ty = idx[p][1:5]
        M = np.array([[a_, -b_, tx], [b_, a_, ty], [0, 0, 1]])
        q = np.linalg.inv(M) @ np.array(
            [C["anchor"][0], C["anchor"][1], 1.0]
        )  # where the anchor is in this picture
        ys.append(q[1] - C["row"])
    ys = np.array(ys)
g = np.exp(-(np.arange(-15, 16) ** 2) / (2 * 6.0**2))
g /= g.sum()
ys = np.convolve(np.pad(ys, 15, mode="edge"), g, "valid")  # smooth: the window glides
ys = np.clip(ys, 0, 2160 - 1080)


def y_at(s):
    """Return the window top row at picture position s."""
    i = int(math.floor(s))
    f = s - i
    j = min(i + 1, len(ys) - 1)
    return ys[i] * (1 - f) + ys[j] * f


# ---- 3. render the forward half once (the back half is the same frames in reverse)
def pictures():
    """Yield the source's distinct pictures."""
    sel = (
        f"select='eq(mod(n\\,2)\\,{C['off']})"
        f"*gte(n\\,{2 * C['p0'] + C['off']})"
        f"*lte(n\\,{2 * C['p1'] + C['off']})'"
    )
    pr = subprocess.Popen(
        [
            FF,
            "-v",
            "error",
            "-i",
            SRC,
            "-vf",
            f"{sel},format=rgb24",
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        stdout=subprocess.PIPE,
    )
    n = 3840 * 2160 * 3
    while True:
        b = pr.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(2160, 3840, 3)


def crop(img, y):
    """Return the 3840x1080 window of a picture at row y."""
    M = np.float32([[1, 0, 0], [0, 1, -y]])
    return cv2.warpAffine(
        img, M, (3840, 1080), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
    )


work = os.path.join(OUT or PREVIEW, f"_{KEY}_work")
os.makedirs(work, exist_ok=True)
it = pictures()
buf = {}
nxt = 0


def pic(i):
    """Return picture i, reading ahead as needed."""
    global nxt
    while i not in buf:
        buf[nxt] = next(it)
        nxt += 1
        for k in [k for k in buf if k < i - 1]:
            del buf[k]
    return buf[i]


want = None
if PREVIEW:
    want = {0, Rf // 2, Rf, J // 2, J - Rf, J - Rf // 2, J}
    if "keys" in C:  # a long film: one look about every two seconds
        want |= set(range(0, J + 1, 60))
for j, s in enumerate(fwd):
    if want is not None and j not in want:
        continue
    i = int(math.floor(s))
    f = s - i
    if f < 1e-6:
        img = crop(pic(i), y_at(s))
    else:
        img = np.clip(
            crop(pic(i), y_at(s)).astype(np.float32) * (1 - f)
            + crop(pic(i + 1), y_at(s)).astype(np.float32) * f
            + 0.5,
            0,
            255,
        ).astype(np.uint8)
    cv2.imwrite(
        os.path.join(work, f"f{j:04d}.png"),
        cv2.cvtColor(img, cv2.COLOR_RGB2BGR),
        [cv2.IMWRITE_PNG_COMPRESSION, 1],
    )
    if j % 40 == 0:
        print("frame", j, "of", J, flush=True)
fmap = [
    {
        "k": n,
        "pic": round(C["p0"] + s, 3),
        "src_frame": round(2 * (C["p0"] + s) + C["off"], 2),
        "y0": round(float(y_at(s)), 2),
    }
    for n, s in enumerate(seq)
]
if PREVIEW:
    json.dump(
        {"J": J, "Rf": Rf, "N": N, "frames": fmap},
        open(os.path.join(PREVIEW, f"{KEY}-frames.json"), "w"),
    )
    print("preview", sorted(want))
    sys.exit(0)


# ---- 4. encode: the whole sequence (N frames) graded, then the loop (frames X..N-1) and the plain
# 1920x540 segment
def fidx(s):  # which forward frame holds position s
    """Return which forward frame holds position s."""
    return fwd.index(s)


order = [fwd.index(s) if s in fwd else None for s in seq]
assert None not in order
full = os.path.join(OUT, f"c4k-{KEY}-full.mp4")
tag = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
enc = subprocess.Popen(
    [
        FF,
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "3840x1080",
        "-r",
        "30",
        "-i",
        "-",
        "-vf",
        f"scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv444p,{GR},format=yuv420p",
    ]
    + tag
    + ["-c:v", "libx264", "-preset", "slow", "-crf", "12", full],
    stdin=subprocess.PIPE,
)
for n, j in enumerate(order):
    enc.stdin.write(cv2.imread(os.path.join(work, f"f{j:04d}.png")).tobytes())
enc.stdin.close()
enc.wait()
loop = os.path.join(OUT, f"c4k-{LOOP_KEY}-loop.mp4")
if "mbps" in C:  # the clip asks for an overall rate: two passes, peaks capped
    m = C["mbps"]
    rate = ["-b:v", f"{m}M", "-maxrate", f"{round(m * 1.45)}M", "-bufsize", f"{m * 2}M"]
    plog = os.path.join(OUT, f"_{KEY}_pass")
    base = (
        [FF, "-v", "error", "-y", "-i", full, "-vf", f"select='gte(n\\,{X})',setpts=N/(30*TB)"]
        + ["-an", "-r", "30", "-c:v", "libx264", "-preset", "slow", "-g", "30"]
        + rate
        + ["-passlogfile", plog]
        + tag
    )
    subprocess.run(base + ["-pass", "1", "-f", "null", os.devnull], check=True)
    subprocess.run(base + ["-pass", "2", "-movflags", "+faststart", loop], check=True)
    for f_ in os.listdir(OUT):
        if f_.startswith(f"_{KEY}_pass"):
            os.remove(os.path.join(OUT, f_))
else:
    subprocess.run(
        [
            FF,
            "-v",
            "error",
            "-y",
            "-i",
            full,
            "-vf",
            f"select='gte(n\\,{X})',setpts=N/(30*TB)",
            "-an",
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "19",
            "-g",
            "30",
            "-movflags",
            "+faststart",
        ]
        + tag
        + [loop],
        check=True,
    )
subprocess.run(
    [
        FF,
        "-v",
        "error",
        "-y",
        "-i",
        full,
        "-an",
        "-vf",
        "scale=1920:540:flags=area",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "16",
    ]
    + tag
    + [os.path.join(OUT, f"c4k-{KEY}-src.mp4")],
    check=True,
)
subprocess.run(
    [
        FF,
        "-v",
        "error",
        "-y",
        "-ss",
        "2",
        "-i",
        loop,
        "-frames:v",
        "1",
        "-q:v",
        "3",
        os.path.join(OUT, f"c4k-{LOOP_KEY}-loop.jpg"),
    ],
    check=True,
)
os.remove(full)
shutil.rmtree(work)


lf = count_frames(FP, loop)
sf = count_frames(FP, os.path.join(OUT, f"c4k-{KEY}-src.mp4"))
json.dump(
    {
        "note": f"{KEY}: one row per frame of the full sequence (the -src file); "
        "pic = picture position from the start of his cut (fractional = a mix of the two "
        "neighbouring pictures, only in the eased turns); src_frame = frame number in his "
        "59.94 fps file; y0 = window top row (source px, window 3840x1080 at full size); "
        "the loop file is frames X..N-1 (there and back), then it starts again at frame X, "
        "the same picture",
        "X": X,
        "N": N,
        "J": J,
        "Rf": Rf,
        "frames": fmap,
    },
    open(os.path.join(OUT, f"{KEY}-frames.json"), "w"),
    indent=0,
)
pw = subprocess.run(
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
        SRC,
    ],
    capture_output=True,
    text=True,
).stdout.split()
entry = {
    "srcw": int(pw[0].split(",")[0]),
    "file": f"c4k-{LOOP_KEY}-loop.mp4",
    "src": f"c4k-{KEY}-src.mp4",
    "source": SRC,
    "start": round((2 * C["p0"] + C["off"]) / (60000 / 1001), 3),
    "seconds": round(2 * D / (60000 / 1001), 3),
    "grade": "nightreal",
    "w": 3840,
    "h": 1080,
    "fps": 30,
    "n": N,
    "xfFrames": X,
    "loopFrames": lf,
    "wrap": "pingpong",
    "how": C["how"] + " (tools/cut_pingpong.py)",
}
json.dump(entry, open(os.path.join(OUT, f"{KEY}-entry.json"), "w"), indent=1)
print(KEY, "sequence", N, "frames, loop", lf, "src", sf, flush=True)
