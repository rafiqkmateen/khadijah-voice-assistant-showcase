# Remakes Drone's day clip (his San Andres flight, DJI_20260804112528_0013_D.MP4) so its loop
# starts over without a ghost. The old loop ran 2 to 12 s with a 31-frame dissolve: the end
# (mid-tilt) and the start (another tilt angle, other swimmers) were laid over each other for about
# 1.5 s, doubling the swimmers and the slide. This one:
# - uses only the hover between the camera's two tilts, source frames 270 to 558 (4.5 to 9.3 s),
# every frame at 30 fps (half speed, as before), D-Log M graded as before;
# - holds the picture still with a moving window: every frame is mapped onto frame 270 (camera path
# from stab.py, saved in sa_stab_all.npy), so the cliff and the slide do not drift; the window is
# 3780 px of the 3840-wide frame (about 5900 px of the 6K source), so nothing is enlarged;
# - at the wrap, the last frame is registered directly onto the first (the small drift the chained
# path leaves, a few px) and that correction is eased in over the last 2 s, so the land and the
# slide line up exactly where the loop starts over; - mixes only the last 2 frames with the first 2
# (1/3 and 2/3), so moving swimmers can never show twice for more than 1/15 s; the cliff and slide
# are already in register, so they do not double at all.
# Writes into --out: c4k-drone-day-loop.mp4, c4k-drone-src.mp4 (all frames, 1920x540),
# c4k-drone-day-loop.jpg, drone-frames.json and drone-entry.json (the clips4k.json entry,
# written by hand under the lock). Usage: python cut_drone_day.py --out <folder> [--preview]
# Needs frame_count.py beside it.
"""Remake Drone's day clip so its loop starts over without a ghost."""

import json
import os
import subprocess
import sys

import cv2
import numpy as np
from frame_count import count_frames

FF = (
    r"C:\Users\you\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)
FP = FF.replace("ffmpeg.exe", "ffprobe.exe")
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = r"C:\Users\you\projects\khadijah\scripts\city"  # dlogm.cube lives here (read only)
SRC = r"C:\Users\you\Media to work on\San Andres\DJI_20260804112528_0013_D.MP4"
A, B = 270, int(os.environ.get("DRONE_B", 558))  # first and last source frame (59.94 fps)
SW, SH = 6016, 3384  # the source after its rotation flag
K = SW / 3840  # 3840-scale px -> source px
XA, YA, WW = (
    30.0,
    480.0,
    3780.0,
    # the window in frame-270 coordinates (3840 scale): 30 px margin each side, same band as the
    # old
    # cut (top row 480)
)
X = 2  # frames mixed at the wrap
RAMP = 60  # frames over which the wrap correction is eased in
GRADE = (
    "lut3d=file=dlogm.cube:interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,"
    "format=yuv444p,eq=contrast=1.06:saturation=1.12:gamma=0.97,unsharp=5:5:0.5"
)
a = sys.argv[1:]
OUT = None
PREVIEW = False
while a:
    k = a.pop(0)
    if k == "--out":
        OUT = a.pop(0)
    elif k == "--preview":
        PREVIEW = True
OUT = os.path.abspath(OUT)
os.makedirs(
    OUT, exist_ok=True
)  # absolute: the encoders run in the tools folder (for the cube file)
r = np.load(os.path.join(HERE, "sa_stab_all.npy"))
idx = {int(row[0]): row for row in r}


def Mof(i):
    """Return the camera matrix of picture i."""
    a_, b_, tx, ty = idx[i][1:5]
    return np.array([[a_, -b_, tx], [b_, a_, ty], [0, 0, 1]])


N = B - A + 1


def T_of(i, corr=np.eye(3), scale=1.0):
    """Return the matrix from strip pixels to source pixels for picture i."""
    # strip px (3840/scale wide) -> source px
    S = np.array([[WW / 3840 * scale, 0, XA], [0, WW / 3840 * scale, YA], [0, 0, 1]])
    return np.diag([K, K, 1]) @ np.linalg.inv(Mof(i)) @ S @ corr


# ---- 1. the wrap correction: register the last frame's strip onto the first's (gray, 960 wide)
def grab(i, w=1504, h=846):
    """Read picture i from the source."""
    o = subprocess.run(
        [
            FF,
            "-v",
            "error",
            "-i",
            SRC,
            "-vf",
            f"select='eq(n\\,{i})',scale={w}:{h}:flags=area",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ],
        capture_output=True,
    ).stdout
    return np.frombuffer(o, np.uint8).reshape(h, w)


def small_strip(i, corr=np.eye(3)):
    """Return picture i as a small strip."""
    T = np.diag([1504 / SW, 846 / SH, 1]) @ T_of(i, corr, 4.0)
    return cv2.warpPerspective(
        grab(i), T, (960, 270), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    ).astype(np.float32)


sa, sb = small_strip(A), small_strip(B)
mask = np.zeros((270, 960), np.uint8)
mask[:170] = 255  # land, cliff and slide (the water moves)
Wc = np.eye(3, dtype=np.float32)
cc, Wc = cv2.findTransformECC(
    cv2.GaussianBlur(sa, (3, 3), 0),
    cv2.GaussianBlur(sb, (3, 3), 0),
    Wc,
    cv2.MOTION_HOMOGRAPHY,
    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-7),
    mask,
    3,
)
C = Wc.astype(np.float64)
C = np.diag([4, 4, 1]) @ C @ np.diag([0.25, 0.25, 1])  # into 3840-wide strip px
sb2 = small_strip(
    B, np.diag([0.25, 0.25, 1]) @ C @ np.diag([4, 4, 1])
)  # the same correction in 960-wide strip px
print(
    "wrap correction (strip px): shift",
    C[:2, 2].round(2),
    "ecc",
    round(float(cc), 4),
    "land diff before",
    round(float(np.abs(sb - sa)[:170].mean()), 2),
    "after",
    round(float(np.abs(sb2 - sa)[10:160, 10:-10].mean()), 2),
    flush=True,
)


def corr_of(i):
    """Return the correction for picture i, eased in over the ramp."""
    w = min(1.0, max(0.0, (i - (B - RAMP)) / RAMP))
    w = w * w * (3 - 2 * w)
    return np.eye(3) + w * (C - np.eye(3))


# ---- 2. render every frame: decode 6K 16-bit RGB, map the window, write the plain clip and the
# loop (last X mixed with the first X)
fmap = [
    {
        "k": n,
        "src_frame": A + n,
        "corr": round(float(min(1, max(0, (A + n - (B - RAMP)) / RAMP))), 3),
    }
    for n in range(N)
]
if PREVIEW:
    for i in (A, A + 1, A + N // 2, B - 1, B):
        cv2.imwrite(
            os.path.join(OUT, f"pv_{i}.png"),
            small_strip(i, np.diag([0.25, 0.25, 1]) @ corr_of(i) @ np.diag([4, 4, 1])).astype(
                np.uint8
            ),
        )
    sys.exit(0)
dec = subprocess.Popen(
    [
        FF,
        "-v",
        "error",
        "-i",
        SRC,
        "-vf",
        f"select='between(n\\,{A}\\,{B})',scale=in_color_matrix=bt709:flags=bicubic,format=rgb48le",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb48le",
        "-",
    ],
    stdout=subprocess.PIPE,
)
tag = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
inp = ["-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", "3840x1080", "-r", "30", "-i", "-"]
loop = os.path.join(OUT, "c4k-drone-day-loop.mp4")
srcf = os.path.join(OUT, "c4k-drone-src.mp4")
eL = subprocess.Popen(
    [FF, "-v", "error", "-y"]
    + inp
    + [
        "-vf",
        GRADE + ",format=yuv420p",
        "-an",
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
    stdin=subprocess.PIPE,
    cwd=TOOLS,
)
eS = subprocess.Popen(
    [FF, "-v", "error", "-y"]
    + inp
    + [
        "-vf",
        GRADE + ",scale=1920:540:flags=area,format=yuv420p",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "16",
    ]
    + tag
    + [srcf],
    stdin=subprocess.PIPE,
    cwd=TOOLS,
)
fb = SW * SH * 6
head = []
n = 0
while True:
    b = dec.stdout.read(fb)
    if len(b) < fb:
        break
    img = np.frombuffer(b, np.uint16).reshape(SH, SW, 3)
    i = A + n
    out = cv2.warpPerspective(
        img,
        T_of(i, corr_of(i)),
        (3840, 1080),
        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REFLECT,
    )
    eS.stdin.write(out.tobytes())
    if n < X:
        head.append(out.astype(np.float32))
    if n >= X:
        if n >= N - X:  # the wrap: mix toward the first frames, 1/3 then 2/3
            w = (n - (N - X) + 1) / (X + 1)
            out = np.clip(
                out.astype(np.float32) * (1 - w) + head[n - (N - X)] * w + 0.5, 0, 65535
            ).astype(np.uint16)
        eL.stdin.write(out.tobytes())
    n += 1
    if n % 40 == 0:
        print("frame", n, "of", N, flush=True)
for e in (eL, eS):
    e.stdin.close()
    e.wait()
assert n == N, (n, N)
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
        os.path.join(OUT, "c4k-drone-day-loop.jpg"),
    ],
    check=True,
)


lf, sf = count_frames(FP, loop), count_frames(FP, srcf)
json.dump(
    {
        "note": "Drone day: one row per frame of the plain clip (-src); src_frame = frame of "
        "his 59.94 fps file (every frame, shown at 30 fps = half speed); corr = share "
        "of the wrap correction eased in; the loop file is frames X..N-1 with its last "
        "X frames mixed 1/3 and 2/3 toward frames 0 and 1, then it starts again at "
        "frame X",
        "X": X,
        "N": N,
        "wrap_correction_strip_px": C.round(6).tolist(),
        "frames": fmap,
    },
    open(os.path.join(OUT, "drone-frames.json"), "w"),
    indent=0,
)
entry = {
    "srcw": 3384,
    "file": "c4k-drone-day-loop.mp4",
    "src": "c4k-drone-src.mp4",
    "source": SRC,
    "start": round(A / (60000 / 1001), 3),
    "seconds": round(N / (60000 / 1001), 3),
    "grade": "dlog",
    "w": 3840,
    "h": 1080,
    "fps": 30,
    "n": N,
    "xfFrames": X,
    "loopFrames": lf,
    "wrap": "short-mix",
    "how": "his San Andres hover between the two tilts (source 4.5 to 9.3 s), every frame at "
    "half speed; the picture held still on frame 270 by a moving window; the last frame "
    "registered onto the first and that small correction eased in over 2 s; only 2 "
    "frames mixed at the wrap (tools/cut_drone_day.py)",
}
json.dump(entry, open(os.path.join(OUT, "drone-entry.json"), "w"), indent=1)
print("drone", N, "frames, loop", lf, "src", sf, flush=True)
