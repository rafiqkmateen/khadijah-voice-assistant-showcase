# Measure dropped video frames per City clip on the look server (port 8399 only, never her live
# server on 8340), in a private Chrome whose profile lives outside the repo, at the two screens
# only: 1707x987 (the laptop) and 3840x1000 (the 49-inch). Each clip is opened the way the page
# opens it (?view=<view>&hour=12 or 22), left to settle, then the video's own counters
# (getVideoPlaybackQuality) are read before and after a fixed stretch of playing.
# Writes scripts/city/results-dropped-<label>.json. Run it the same way before and after a change,
# with nothing else heavy running (no encodes), and compare the two files.
# Usage: .venv\Scripts\python.exe scripts\city\dropped_frames.py --label before
#        [--profile <folder outside the repo>] [--seconds 15] [--clips a,b]
#        [--screens 1707x987,3840x1000]
# Purpose: the before/after measure for change list CL-186.
# Owner: the owner. Version 1.0.0, 2026-11-16
# (written by the independent auditor).
"""Measure dropped frames per City clip on port 8399."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 8399  # the look server; 8340 is her live server and is refused
DEBUG = 9571  # its own debug port (runtests.mjs uses 9555)
SCREENS = ["1707x987", "3840x1000"]
# clip -> (view, hour) as the page picks it: day clips at 1200, night clips at 2200.
# home-golden is in TRACKS4K but no view plays it, so the page cannot measure it.
CLIPS = {
    "home-day": ("home", 12),
    "home-night": ("home", 22),
    "financial-day": ("financial", 12),
    "financial": ("financial", 22),
    "research-day": ("research", 12),
    "research": ("research", 22),
    "system": ("system", 12),
    "system-night": ("system", 22),
    "personal": ("personal", 12),
    "personal-night": ("personal", 22),
    "claude": ("claude", 12),
    "claude-night": ("claude", 22),
    "google": ("google", 12),
    "google-night": ("google", 22),
    "cartagena-day": ("cartagena", 12),
    "cartagena-night": ("cartagena", 22),
    "drone": ("drone", 12),
    "drone-night": ("drone", 22),
}


def _default_profile():
    return os.path.join(tempfile.gettempdir(), "khadijah-dropped-frames-chrome")


class Page:
    """A tiny Chrome DevTools connection to one page."""

    def __init__(self, ws):
        """Hold the socket."""
        self.ws, self.n = ws, 0

    async def send(self, method, params=None):
        """Send one DevTools command and return its result."""
        self.n += 1
        i = self.n
        await self.ws.send(json.dumps({"id": i, "method": method, "params": params or {}}))
        while True:
            m = json.loads(await self.ws.recv())
            if m.get("id") == i:
                return m.get("result", {})

    async def js(self, expr):
        """Evaluate JavaScript in the page and return its value."""
        r = await self.send(
            "Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}
        )
        return r.get("result", {}).get("value")


def _check_port():
    if PORT == 8340:
        sys.exit("refused: 8340 is her live server")
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/city/home/", timeout=5)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"the look server on {PORT} is not answering: {e}")


GPU_JS = (
    "(()=>{const g=document.createElement('canvas').getContext('webgl');"
    "const e=g&&g.getExtension('WEBGL_debug_renderer_info');"
    "return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'unknown'})()"
)


def _start_chrome(profile):
    prof = os.path.abspath(profile)
    if prof.lower().startswith(REPO.lower()):
        sys.exit("refused: the Chrome profile must live outside the repo")
    os.makedirs(prof, exist_ok=True)
    p = subprocess.Popen(
        [
            CHROME,
            f"--user-data-dir={prof}",
            f"--remote-debugging-port={DEBUG}",
            "--no-first-run",
            "--no-default-browser-check",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
            "--disable-background-media-suspend",
            "--force_high_performance_gpu",  # the NVIDIA card, never the built-in AMD chip
            "--window-size=1707,987",
            "--new-window",
            "about:blank",
        ]
    )
    for _ in range(60):
        try:
            tabs = json.load(
                urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}/json/list", timeout=2)
            )
            pages = [t for t in tabs if t["type"] == "page"]
            if pages:
                ver = json.load(
                    urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}/json/version", timeout=2)
                )
                return p, pages[0]["webSocketDebuggerUrl"], ver.get("Browser")
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
    p.kill()
    sys.exit("private Chrome did not start")


async def _size(pg, screen):
    w, h = map(int, screen.split("x"))
    await pg.send("Page.bringToFront")
    await pg.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    await pg.send(
        "Emulation.setDeviceMetricsOverride",
        {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False},
    )


async def _measure_clip(pg, clip, seconds):
    view, hour = CLIPS[clip]
    await pg.send(
        "Page.navigate", {"url": f"http://127.0.0.1:{PORT}/city/home/?view={view}&hour={hour}"}
    )
    t0, st = time.time(), None
    while time.time() - t0 < 40:
        await asyncio.sleep(0.5)
        st = await pg.js("window.__state ? JSON.stringify(window.__state()) : null")
        st = json.loads(st) if st else None
        if st and st["clip"] == clip and st["rs"] >= 3 and st["op"] > 0.99:
            break
    else:
        return {"error": f"never settled on {clip}: {st}"}
    await asyncio.sleep(3)
    q = (
        "(() => { const v = cur.video, q = v.getVideoPlaybackQuality();"
        " return JSON.stringify({clip: cur.c.clip, file: (v.currentSrc || '').split('/').pop(),"
        " dropped: q.droppedVideoFrames, total: q.totalVideoFrames, t: performance.now(),"
        " shown: window.__dfShown || 0, rate: v.playbackRate, paused: v.paused}); })()"
    )
    await pg.js(
        "(() => { window.__dfShown = 0; const v = cur.video; const f = () => { window.__dfShown++;"
        " v.requestVideoFrameCallback(f); }; v.requestVideoFrameCallback(f); return 1; })()"
    )
    a = json.loads(await pg.js(q))
    await asyncio.sleep(seconds)
    b = json.loads(await pg.js(q))
    total = b["total"] - a["total"]
    dropped = b["dropped"] - a["dropped"]
    secs = (b["t"] - a["t"]) / 1000
    return {
        "file": b["file"],
        "dropped": dropped,
        "total": total,
        "share": round(dropped / total, 4) if total else 1.0,
        "shown": b["shown"] - a["shown"],
        "expected": round(secs * 30 * b["rate"]),
        "seconds": round(secs, 2),
        "same_clip": a["clip"] == b["clip"] == clip,
        "paused": b["paused"],
    }


async def _run(args):
    _check_port()
    proc, ws_url, browser = _start_chrome(args.profile)
    out = {
        "label": args.label,
        "when": time.strftime("%Y-%m-%d %H:%M"),
        "screens": {},
        "mode": {
            "chrome": "headed private window",
            "browser": browser,
            "port": PORT,
            "seconds": args.seconds,
            "emulated": True,
            "settle": 3,
        },
    }
    try:
        async with websockets.connect(ws_url, max_size=None) as ws:
            pg = Page(ws)
            out["gpu"] = await pg.js(GPU_JS)
            print("gpu", out["gpu"], flush=True)
            if "NVIDIA" not in str(out["gpu"]):
                sys.exit(f"refused: Chrome is not drawing on the NVIDIA card ({out['gpu']})")
            for screen in args.screens:
                await _size(pg, screen)
                rows = out["screens"][screen] = {}
                for clip in args.clips:
                    rows[clip] = await _measure_clip(pg, clip, args.seconds)
                    print(screen, clip, rows[clip], flush=True)
            try:
                await pg.send("Browser.close")
            except Exception:  # noqa: BLE001
                pass
    finally:
        time.sleep(1)
        if proc.poll() is None:
            proc.kill()
    path = os.path.join(HERE, f"results-dropped-{args.label}.json")
    json.dump(out, open(path, "w"), indent=1)
    print("wrote", path)


def page_self_check(only, w, h, profile=None, timeout=600):
    """Run the page's own checks (?test=1&only=<ids>) on 8399 at one screen; return the rows."""
    _check_port()
    proc, ws_url, _ = _start_chrome(profile or _default_profile())

    async def go():
        async with websockets.connect(ws_url, max_size=None) as ws:
            pg = Page(ws)
            await _size(pg, f"{w}x{h}")
            await pg.send(
                "Page.navigate",
                {"url": f"http://127.0.0.1:{PORT}/city/home/?test=1&nodrift=1&only={only}"},
            )
            t0, T = time.time(), None
            while time.time() - t0 < timeout:
                await asyncio.sleep(3)
                T = json.loads(await pg.js("JSON.stringify(window.__test || null)") or "null")
                if T and T.get("done"):
                    break
            try:
                await pg.send("Browser.close")
            except Exception:  # noqa: BLE001
                pass
            return [
                {"t": r["t"], "pass": r["pass"], "detail": r.get("detail")}
                for r in (T or {}).get("results", [])
            ]

    try:
        return asyncio.run(go())
    finally:
        time.sleep(1)
        if proc.poll() is None:
            proc.kill()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--profile", default=_default_profile())
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--clips", default=",".join(CLIPS))
    ap.add_argument("--screens", default=",".join(SCREENS))
    a = ap.parse_args()
    a.clips, a.screens = a.clips.split(","), a.screens.split(",")
    bad = [s for s in a.screens if s not in SCREENS] + [c for c in a.clips if c not in CLIPS]
    if bad:
        sys.exit(f"not allowed: {bad} (two screens only; clips the page plays)")
    asyncio.run(_run(a))
