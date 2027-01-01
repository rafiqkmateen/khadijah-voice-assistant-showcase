r"""Join the plain Network Doctor demo takes into the three finished files.

Purpose: cut the page take and the terminal take, show the speed-test wait sped up (--wait-speed),
hold each answer long enough to read, put the opening and closing cards and the captions on,
drop all sound, and write the 4K, 1080p and small copies.
Owner: the owner. Version 0.4.0 (0.4.0: --fix cuts in the fix list take, 2026-11-18; 0.3.0: the
wait speed is a setting, 8 times for the 48-second cut, and the label follows it, his go
2026-11-18; 0.2.0: the wait is shown at double speed and labelled, the answers are held
longer, after the auditor's look at the frames; 0.1.0: first version, 2026-11-18).

Run it::

    python scripts\python\build_netdoctor_demo.py DEMO_DIR PAGE.mp4 PAGE_START CLICK RESULT \
        PAGE_END TERM.mp4 TERM_START TERM_END TEST_COUNT [--tag NAME] [--wait-speed 8] \
        [--fix FIX.mp4 START RESULT END]

All times are seconds in the raw takes: the page take is shown from PAGE_START to CLICK as it
happened, from CLICK to RESULT (the wait for the speed test) sped up by --wait-speed (default 2,
the finished cut used 8), and from RESULT
to PAGE_END with the last picture held a little longer. The cards and the count are written
into ``DEMO_DIR`` as ``closing-card.txt`` and ``test-count.txt`` so the check script can
compare them. Nothing is uploaded.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

FONT = "C\\:/Windows/Fonts/segoeui.ttf"
BOLD = "C\\:/Windows/Fonts/segoeuib.ttf"
NAVY = "0x0b1620"
OPENING_SECONDS, CLOSING_SECONDS = 4.0, 5.0
ENCODE = ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-an"]
SCALE = "scale=3840:2160:flags=lanczos,setsar=1,fps=30,format=yuv420p"


def text(
    value: str, size: int, y: str, bold: bool = False, enable: str = "", box: bool = False
) -> str:
    """Return one drawtext filter, centred, white, with an optional dark box behind it."""
    parts = [
        "drawtext=fontfile='%s'" % (BOLD if bold else FONT),
        "text='%s'" % value,
        "fontsize=%d" % size,
        "fontcolor=white",
        "x=(w-text_w)/2",
        "y=%s" % y,
    ]
    if box:
        parts += ["box=1", "boxcolor=black@0.6", "boxborderw=28"]
    if enable:
        parts.append("enable='%s'" % enable)
    return ":".join(parts)


def card(lines: list[tuple[str, int, bool]], seconds: float) -> list[str]:
    """Return ffmpeg input arguments for a plain card with centred lines."""
    ys = ["h*0.38", "h*0.52", "h*0.62"]
    drawn = ",".join(text(t, s, ys[i], b) for i, (t, s, b) in enumerate(lines))
    source = "color=c=%s:s=3840x2160:d=%s:r=30,%s" % (NAVY, seconds, drawn)
    return ["-f", "lavfi", "-i", source]


def segment(path: str, start: float, end: float) -> list[str]:
    """Return the input arguments for one trimmed raw take."""
    return ["-ss", str(start), "-to", str(end), "-i", path]


def main() -> int:
    """Build the three files."""
    ap = argparse.ArgumentParser()
    ap.add_argument("demo")
    ap.add_argument("page")
    for name in ("page_start", "click", "result", "page_end"):
        ap.add_argument(name, type=float)
    ap.add_argument("term")
    ap.add_argument("term_start", type=float)
    ap.add_argument("term_end", type=float)
    ap.add_argument("count")
    ap.add_argument("--tag", default="Network-Doctor-demo")
    ap.add_argument("--wait-speed", type=float, default=2.0)
    ap.add_argument("--page-hold", type=float, default=4.5)
    ap.add_argument("--term-hold", type=float, default=10.0)
    ap.add_argument("--fix", nargs=4, metavar=("TAKE.mp4", "START", "RESULT", "END"))
    ap.add_argument("--fix-hold", type=float, default=8.0)
    a = ap.parse_args()
    demo = Path(a.demo)
    opening = card(
        [
            ("Network Doctor", 150, True),
            ("Designed and directed by Rafiq, Built with Claude", 64, False),
        ],
        OPENING_SECONDS,
    )
    closing_lines = [
        ("Network Doctor", 130, True),
        ("Free, open source, MIT licence.", 64, False),
        ("%s automated tests pass." % a.count, 64, False),
    ]
    closing = card(closing_lines, CLOSING_SECONDS)
    (demo / "closing-card.txt").write_text("\n".join(t for t, _, _ in closing_lines), "utf-8")
    (demo / "test-count.txt").write_text(a.count, "utf-8")
    cap1 = text("One click runs a full check.", 72, "h-260", box=True)
    cap2 = text("It answers first, then shows the numbers.", 72, "h-260", box=True)
    cap3 = text("The same answer in a terminal. On Windows, Mac and Linux.", 72, "h-260", box=True)
    shown = "double speed" if a.wait_speed == 2 else "%g times speed" % a.wait_speed
    waited = a.result - a.click
    note = text(
        "The speed test takes about %.0f seconds. Shown at %s." % (waited, shown), 52, "h-420"
    )
    fix_inputs: list[str] = []
    fix_graph = ""
    fix_labels = ""
    if a.fix:
        fpath = a.fix[0]
        fstart, fresult, fend = (float(v) for v in a.fix[1:])
        cap4 = text(
            "It lists the fixes it can make. Nothing changes until you say yes.",
            72,
            "h-260",
            box=True,
        )
        note2 = text(
            "Reading the settings takes about %.0f seconds. Shown at %s."
            % (fresult - fstart, shown),
            52,
            "h-420",
        )
        fix_inputs = segment(fpath, fstart, fresult) + segment(fpath, fresult, fend)
        fix_graph = (
            "[6:v]%s,setpts=PTS/%s,fps=30,%s,%s[f1];"
            "[7:v]%s,tpad=stop_mode=clone:stop_duration=%s,%s[f2];"
            % (SCALE, a.wait_speed, cap4, note2, SCALE, a.fix_hold, cap4)
        )
        fix_labels = "[f1][f2]"
    graph = (
        "[0:v]format=yuv420p[o];"
        "[1:v]%s,%s[a];"
        "[2:v]%s,setpts=PTS/%s,fps=30,%s,%s[b];"
        "[3:v]%s,tpad=stop_mode=clone:stop_duration=%s,%s[c];"
        "[4:v]%s,tpad=stop_mode=clone:stop_duration=%s,%s[d];"
        "[5:v]format=yuv420p[e];"
        "%s[o][a][b][c][d]%s[e]concat=n=%d:v=1:a=0[v]"
        % (
            SCALE,
            cap1,
            SCALE,
            a.wait_speed,
            cap1,
            note,
            SCALE,
            a.page_hold,
            cap2,
            SCALE,
            a.term_hold,
            cap3,
            fix_graph,
            fix_labels,
            6 + (2 if a.fix else 0),
        )
    )
    args = (
        ["ffmpeg", "-v", "error", "-y"]
        + opening
        + segment(a.page, a.page_start, a.click)
        + segment(a.page, a.click, a.result)
        + segment(a.page, a.result, a.page_end)
        + segment(a.term, a.term_start, a.term_end)
        + closing
        + fix_inputs
        + ["-filter_complex", graph, "-map", "[v]"]
    )
    big = demo / ("%s-4K.mp4" % a.tag)
    subprocess.run(args + ENCODE + [str(big)], check=True)
    small_args = ["ffmpeg", "-v", "error", "-y", "-i", str(big), "-an"]
    full = demo / ("%s-1080p.mp4" % a.tag)
    subprocess.run(
        small_args
        + ["-vf", "scale=1920:1080", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p"]
        + [str(full)],
        check=True,
    )
    tiny = demo / ("%s-small.mp4" % a.tag)
    subprocess.run(
        small_args
        + ["-vf", "scale=1280:720", "-c:v", "libx264", "-crf", "28", "-pix_fmt", "yuv420p"]
        + [str(tiny)],
        check=True,
    )
    print("wrote", big.name, full.name, tiny.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
