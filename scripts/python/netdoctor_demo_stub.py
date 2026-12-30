r"""Serve the real Network Doctor page with made-up data, for the demo rehearsal.

Purpose: let the demo's crop, captions and clicks be tried on real frames without a speed test.
Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).

Run it::

    python scripts\python\netdoctor_demo_stub.py QUICK_JSON [PORT]

``QUICK_JSON`` is the output of ``netdoctor check --quick --json`` (the shape of the real
answer). Every speed, device and address is replaced by an invented value, so nothing real is
served. The page file is read from the plain Network Doctor folder.
"""

from __future__ import annotations

import http.server
import json
import sys
import time
from pathlib import Path

PAGE_FILE = Path(r"C:\Users\you\projects\network-doctor\internal\web\index.html")
DEVICES = [
    {
        "name": "Example TV",
        "maker": "example maker",
        "ip": "192.0.2.20",
        "mac": "02:00:00:00:00:20",
        "known": True,
    },
    {
        "name": "",
        "maker": "unknown",
        "ip": "192.0.2.47",
        "mac": "02:00:00:00:00:47",
        "known": False,
    },
]
SETTINGS = [{"area": "DNS", "finding": "Example finding.", "effect": "Nothing to change."}] * 5


def made_up(real: dict) -> dict:
    """Return the real answer's shape with every value that could be private replaced."""
    rep = dict(real)
    rd = dict(rep["reading"])
    rd.update({"down_mbps": 612.0, "up_mbps": 41.0, "router_ms": 3, "internet_ms": 14})
    rep["reading"] = rd
    rep["devices"], rep["settings"], rep["procs"] = DEVICES, SETTINGS, []
    rep["bandwidth_advice"] = ["No program is using much of the line."]
    rep["link_advice"], rep["notes"] = None, None
    return rep


def handler(page: bytes, body: bytes, delay: float) -> type[http.server.BaseHTTPRequestHandler]:
    """Build the request handler that serves the page and the delayed made-up answer."""

    class Handler(http.server.BaseHTTPRequestHandler):
        """Serve the page at the root and the made-up answer at /api/check."""

        def do_GET(self) -> None:  # noqa: N802 (name fixed by the base class)
            """Answer one request."""
            if self.path.startswith("/api/check"):
                time.sleep(delay)
                data, kind = body, "application/json"
            else:
                data, kind = page, "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            """Keep the console quiet."""

    return Handler


def main(argv: list[str]) -> int:
    """Serve until stopped."""
    if len(argv) < 2:
        print(__doc__)
        return 2
    real = json.loads(Path(argv[1]).read_text(encoding="utf-8-sig"))
    port = int(argv[2]) if len(argv) > 2 else 8777
    page = PAGE_FILE.read_bytes()
    body = json.dumps(made_up(real)).encode("utf-8")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler(page, body, 4.0))
    print("stub page on http://127.0.0.1:%d/ (made-up data)" % port, flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
