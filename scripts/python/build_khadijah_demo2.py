r"""Build the second Khadijah demo: the City demo with the Network Doctor part cut in.

Purpose: copy the finished City parts (read only), make the one new Network Doctor part from the
raw take, join them (old parts are not re-encoded) and write the 2560 by 1440 master and the
1080p copy into the job folder. The City folder is never written.
Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).

Run it::

    python scripts\python\build_khadijah_demo2.py JOB_DIR RAW.mp4 A_START CLICK RESULT END

Times are seconds in the raw take: the Home and the list are shown from A_START to CLICK as they
happened, the speed-test wait from CLICK to RESULT at 8 times speed with a label, the answer from
RESULT to END. The pill's round picture in the raw take shows her face, which the video never
shows; it is covered by her planet, cut from the City footage (the dusk part) at the same spot
in the same window, and the standby or talking state follows the raw take (talking from the
click, plus ``TALK_LAG`` seconds). Each planet clip is played forward then backward and
looped, so the picture never jumps.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

CITY_BUILD = Path(r"C:\Users\you\Claude finished work\demo-video\city\build")
PARTS = [
    "part_en1.mp4",
    "part_en2.mp4",
    "part_en3.mp4",
    "part_es.mp4",
    "part_pt.mp4",
    "part_close.mp4",
]
FONT = "C\\:/Windows/Fonts/segoeuib.ttf"
SPEED = 8.0
TALK_LAG = 1.8  # seconds after the click when the pill turns to talking in the raw take
PATCH = (2075, 18, 100)  # x, y, size of the square that holds her round picture
STANDBY_FROM, STANDBY_LEN = 55.5, 3.0  # in part_en2: the planet at standby
TALKING_FROM, TALKING_LEN = 43.2, 8.5  # in part_en2: the planet talking
CAPTION_A = "Network Doctor is built into her. One click runs a full check."
LABEL = "This check took %d seconds. Shown at 8 times speed."
CAPTION_B = "It answers first, then shows the numbers and the drops."
ENCODE = [
    "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "40M",
    "-maxrate", "60M", "-pix_fmt", "yuv420p", "-r", "30",
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
]  # fmt: skip


def run(args: list[str], label: str, cwd: Path) -> None:
    """Run ffmpeg quietly; stop with a plain message when it fails."""
    print("RUN", label, flush=True)
    done = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        sys.exit("FAILED %s: %s" % (label, done.stderr.strip()[:500]))


def duration(path: Path) -> float:
    """Return a file's length in seconds."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return float(out.strip())


def caption(name: str, size: int, y: str, start: float, end: float) -> str:
    """Return one drawtext filter: white text in a dark box, shown between two times."""
    return (
        "drawtext=fontfile='%s':textfile=%s:fontsize=%d:fontcolor=white:box=1:boxcolor=black@0.55:"
        "boxborderw=22:x=340:y=%s:enable='between(t,%.2f,%.2f)'"
    ) % (FONT, name, size, y, start, end)


def main(argv: list[str]) -> int:
    """Build the finished files; return 0 when all were made."""
    if len(argv) != 7:
        print(__doc__)
        return 2
    job, raw = Path(argv[1]), argv[2]
    a_start, click, result, end = (float(v) for v in argv[3:7])
    work = job / "build"
    work.mkdir(exist_ok=True)
    for name in PARTS:
        shutil.copyfile(CITY_BUILD / name, work / name)  # a copy; the City folder is only read
    a_len, b_len, c_len = click - a_start, (result - click) / SPEED, end - result
    total = a_len + b_len + c_len
    talk_at = a_len + TALK_LAG / SPEED
    texts = {
        "capA.txt": CAPTION_A,
        "label.txt": LABEL % round(result - click),
        "capB.txt": CAPTION_B,
    }
    for name, text in texts.items():
        (work / name).write_text(text, encoding="utf-8")
    x, y, size = PATCH
    en2 = str(work / "part_en2.mp4")
    for name, start, length in (
        ("patch_standby.mkv", STANDBY_FROM, STANDBY_LEN),
        ("patch_talking.mkv", TALKING_FROM, TALKING_LEN),
    ):
        run(
            ["-ss", str(start), "-t", str(length), "-i", en2,
             "-vf", "crop=%d:%d:%d:%d,split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0"
             % (size, size, x, y),
             "-an", "-c:v", "ffv1", name],
            name,
            work,
        )  # fmt: skip
    mask = "a='255*clip((%.1f-hypot(X-%d,Y-%d))*1.5,0,1)'" % (size / 2 - 1.5, size // 2, size // 2)
    graph = (
        "[0:v]setpts=PTS-STARTPTS,fps=30[a];"
        "[1:v]setpts=(PTS-STARTPTS)/%g,fps=30[b];"
        "[2:v]setpts=PTS-STARTPTS,fps=30[c];"
        "[a][b][c]concat=n=3:v=1:a=0[base];"
        "[3:v]trim=duration=%.3f,setpts=PTS-STARTPTS,fps=30[s];"
        "[4:v]trim=duration=%.3f,setpts=PTS-STARTPTS,fps=30[t];"
        "[s][t]concat=n=2:v=1:a=0,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':%s[patch];"
        "[base][patch]overlay=%d:%d:format=auto,"
        "%s,%s,%s,format=yuv420p[v]"
    ) % (
        SPEED, talk_at, total - talk_at + 1, mask, x, y,
        caption("capA.txt", 46, "900", 0.3, a_len + b_len - 0.2),
        caption("label.txt", 40, "985", a_len + 0.2, a_len + b_len - 0.1),
        caption("capB.txt", 46, "900", a_len + b_len + 0.3, total - 0.4),
    )  # fmt: skip
    nd = work / "part_nd.mp4"
    run(
        [
            "-ss", str(a_start), "-to", str(click), "-i", raw,
            "-ss", str(click), "-to", str(result), "-i", raw,
            "-ss", str(result), "-to", str(end), "-i", raw,
            "-stream_loop", "-1", "-i", str(work / "patch_standby.mkv"),
            "-stream_loop", "-1", "-i", str(work / "patch_talking.mkv"),
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-filter_complex", graph, "-map", "[v]", "-map", "5:a", "-t", "%.4f" % total,
            *ENCODE, str(nd),
        ],
        "new part",
        work,
    )  # fmt: skip
    start = duration(work / PARTS[0])
    length = duration(nd)
    (job / "nd-part.json").write_text(
        json.dumps({"start": start, "length": length, "raw": raw}, indent=2), encoding="utf-8"
    )
    order = [PARTS[0], "part_nd.mp4", *PARTS[1:]]
    listing = work / "list_demo2.txt"
    listing.write_text("".join("file '%s'\n" % n for n in order), encoding="utf-8")
    master = job / "Khadijah-demo-2-2560x1440.mp4"
    run(
        ["-f", "concat", "-safe", "0", "-i", listing.name, "-c", "copy", str(master)],
        "master",
        work,
    )
    copy = job / "Khadijah-demo-2-1080p.mp4"
    run(
        [
            "-i", str(master), "-vf", "scale=1920:1080", "-c:v", "h264_nvenc", "-preset", "p5",
            "-rc", "vbr", "-cq", "21", "-b:v", "12M", "-pix_fmt", "yuv420p", "-c:a", "copy",
            str(copy),
        ],
        "1080p copy",
        work,
    )  # fmt: skip
    print("DONE: new part %.2f s at %.2f s; master %.1f s" % (length, start, duration(master)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
