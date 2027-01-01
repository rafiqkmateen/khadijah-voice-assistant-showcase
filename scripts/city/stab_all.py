# Camera path of a source by KLT point tracking (distinct pictures only), chained neighbour to
# neighbour with similarity fits; points are re-seeded inside a region that rides with the scene.
# Writes <out>.npy rows [pic, a, b, tx, ty, npts]: M = [[a,-b,tx],[b,a,ty]] maps this picture's
# full-size px to picture p0's full-size px.
# Usage: python stab.py <src> <offset> <p0> <p1> <x0 y0 x1 y1 region in p0 full px> <out.npy>
"""Find a source's camera path by point tracking."""

import os
import subprocess
import sys

import cv2
import numpy as np

FF = (
    os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages")
    + r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)
src, off, p0, p1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
X0, Y0, X1, Y1 = [int(v) / 2 for v in sys.argv[5:9]]
out = sys.argv[9]
W, H = 1920, 1080
p = subprocess.Popen(
    [
        FF,
        "-v",
        "error",
        "-i",
        src,
        "-vf",
        (f"select='eq(mod(n\\,2)\\,{off})'," if off >= 0 else "") + f"scale={W}:{H}:flags=area",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ],
    stdout=subprocess.PIPE,
)


def to3(M):
    """Return a 2x3 matrix as 3x3."""
    return np.vstack([M, [0, 0, 1]])


acc = np.eye(3)  # this picture (half px) -> picture p0 (half px)
prev = None
pts = None
rows = []
i = 0
lk = dict(
    winSize=(21, 21),
    maxLevel=4,
    criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
)
while True:
    b = p.stdout.read(W * H)
    if len(b) < W * H:
        break
    if i < p0:
        i += 1
        continue
    if i > p1:
        break
    g = cv2.GaussianBlur(np.frombuffer(b, np.uint8).reshape(H, W), (3, 3), 0)
    n = 0
    if prev is not None and pts is not None and len(pts) >= 8:
        nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, **lk)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(g, prev, nxt, None, **lk)
        ok = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm(back - pts, axis=2)[:, 0] < 0.5)
        A, B = nxt[ok].reshape(-1, 2), pts[ok].reshape(-1, 2)
        M, inl = cv2.estimateAffinePartial2D(
            A, B, method=cv2.RANSAC, ransacReprojThreshold=0.7, maxIters=4000
        )
        if M is not None:
            acc = acc @ to3(M)
            n = int(inl.sum())
            pts = A[inl[:, 0] == 1].reshape(-1, 1, 2)
        else:
            pts = None
    # re-seed: points inside the region of picture p0, mapped into this picture
    if pts is None or len(pts) < 400:
        inv = np.linalg.inv(acc)
        c = np.float32([[X0, Y0], [X1, Y0], [X1, Y1], [X0, Y1]]) @ inv[:2, :2].T + inv[:2, 2]
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, c.astype(np.int32), 255)
        f = cv2.goodFeaturesToTrack(g, 1500, 0.01, 8, mask=m)
        pts = f if pts is None else np.vstack([pts, f]) if f is not None else pts
    rows.append([i, acc[0, 0], acc[1, 0], acc[0, 2] * 2, acc[1, 2] * 2, n])
    prev = g
    i += 1
p.kill()
r = np.array(rows)
np.save(out, r)
for row in r[::30]:
    print(
        f"pic {int(row[0]):4d}  scale {np.hypot(row[1], row[2]):.4f}  "
        f"rot {np.degrees(np.arctan2(row[2], row[1])):+.3f}  "
        f"tx {row[3]:8.1f}  ty {row[4]:8.1f}  pts {int(row[5])}"
    )
print("min pts", int(r[1:, 5].min()))
