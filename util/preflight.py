r"""Preflight harness: real calls against the running system, not mocks, not unit tests.

Run with the server already started in another window (works from any folder):
    C:\Users\you\projects\khadijah\.venv\Scripts\python.exe C:\Users\you\projects\khadijah\util\preflight.py

Checks, in order, each a tick or a cross:
  1. config.json loads (the one place it is read: config_loader.py).
  2. The server is up and serving: GET /api/ready returns 200.
  3. The WebSocket connects and greets: ws://127.0.0.1:<port>/ws sends a "hello" frame.
  4. A real chat round trip: a plain question gets back a non-empty spoken reply with no "error" frame.
     This is also the API-key-and-model check - config.json's key and model are exercised for real,
     because llm/client.py and llm/routing.py are the same code a real conversation uses.
  5. Remember-and-recall round trip: "remember that ..." writes a real note (services/notes.py,
     save_capture), and a follow-up question retrieves it in the very next reply. The test note is
     deleted afterward - a test that leaves its own debris in the notes folder is not a clean test.
  6. Served files match disk: /city/home/parts/core.js, byte for byte, matches the file on disk
     (frontend/city/home/parts/core.js, The City's copy since 2026-11-19). A stale served copy
     is the most common cause of "I fixed it but nothing changed".
  7. config.json is not reachable from the browser: GET /config.json and GET /static/config.json both
     fail. This one must fail loudly if it doesn't - it holds live API keys.
  8. A foreign Origin is refused: a WebSocket connection with Origin: http://evil.example is rejected
     by routes/security.py's ws_origin_allowed(), not accepted.

Ends with one line: "N pass, N fail, N warn." Exits non-zero on any failure.
"""

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

try:
    from websockets.sync.client import connect as ws_connect
    from websockets.exceptions import ConnectionClosed, InvalidStatus, InvalidHandshake
except ImportError:
    print("Missing dependency: websockets (already in requirements.lock - run pip install -r requirements.lock)")
    sys.exit(1)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the project folder, so imports work from anywhere

PASS, FAIL, WARN = [], [], []


def ok(name, detail=""):
    PASS.append(name)
    print(f"  [PASS] {name}" + (f" - {detail}" if detail else ""), flush=True)


def bad(name, detail=""):
    FAIL.append(name)
    print(f"  [FAIL] {name}" + (f" - {detail}" if detail else ""), flush=True)


def warn(name, detail=""):
    WARN.append(name)
    print(f"  [WARN] {name}" + (f" - {detail}" if detail else ""), flush=True)


def http_get(url, origin=None):
    req = urllib.request.Request(url, method="GET")
    if origin:
        req.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except urllib.error.URLError as e:
        return None, str(e.reason).encode()


# --- 1. config.json loads --------------------------------------------------
try:
    from util.config_loader import load_config

    load_config()
    ok("config.json loads")
except RuntimeError as e:
    bad("config.json loads", str(e))
    print("\nCannot continue without a working config.json. 0 pass, 1 fail, 0 warn.", flush=True)
    sys.exit(1)

import features  # noqa: E402
from settings import FRONTEND_DIR, SERVER_PORT  # noqa: E402  (after config.json check)

ASSISTANT_NAME = features.assistant_name()  # the name the server greets with, read from config.json

BASE_HTTP = f"http://127.0.0.1:{SERVER_PORT}"
BASE_WS = f"ws://127.0.0.1:{SERVER_PORT}/ws"
ORIGIN = f"http://127.0.0.1:{SERVER_PORT}"

# --- 2. server is up ---------------------------------------------------------
status, _ = http_get(f"{BASE_HTTP}/api/ready")
if status == 200:
    ok("server up", "GET /api/ready -> 200")
else:
    bad("server up", f"GET /api/ready -> {status}; start the server first (start-assistant.bat)")
    n = len(PASS)
    print(f"\n{len(PASS)} pass, {len(FAIL)} fail, {len(WARN)} warn.", flush=True)
    sys.exit(1)


def recv_until(ws, want_types, timeout=30, collect_text=False):
    """Read frames until one of want_types arrives (returned), or timeout. Collects any "response"
    text seen along the way when collect_text is True."""
    deadline = time.time() + timeout
    text = []
    while time.time() < deadline:
        try:
            raw = ws.recv(timeout=max(0.1, deadline - time.time()))
        except TimeoutError:
            break
        try:
            frame = json.loads(raw)
        except ValueError:
            continue
        if collect_text and frame.get("type") == "response" and frame.get("text"):
            text.append(frame["text"])
        if frame.get("type") in want_types:
            return frame, "".join(text)
    return None, "".join(text)


# --- 3. websocket connects and greets ---------------------------------------
try:
    ws = ws_connect(BASE_WS, origin=ORIGIN, open_timeout=10)
except (OSError, InvalidHandshake, ConnectionClosed) as e:
    bad("websocket connects", str(e))
    print(f"\n{len(PASS)} pass, {len(FAIL) + 1} fail, {len(WARN)} warn.", flush=True)
    sys.exit(1)

hello, _ = recv_until(ws, {"hello"}, timeout=10)
if hello and hello.get("name") == ASSISTANT_NAME:
    ok("websocket greets", f'"hello" names {ASSISTANT_NAME}')
else:
    bad("websocket greets", f"no hello frame naming {ASSISTANT_NAME} within 10s - got {hello}")

# --- 4. real chat round trip (also the API-key-and-model check) ------------
probe_id = uuid.uuid4().hex
ws.send(json.dumps({"id": probe_id, "text": "In one short sentence, what is two plus two?"}))
frame, reply_text = recv_until(ws, {"done", "error"}, timeout=45, collect_text=True)
if frame and frame.get("type") == "error":
    bad("chat round trip", f"server returned an error frame: {frame.get('text') or frame}")
elif frame and frame.get("type") == "done" and reply_text.strip():
    ok("chat round trip", f"reply: {reply_text.strip()[:80]!r}")
else:
    bad("chat round trip", "no non-empty reply within 45s - check the configured API key and model in config.json")

# --- 5. remember-and-recall round trip --------------------------------------
from services.notes import NOTES_CAPTURES_SUBDIR  # noqa: E402
from settings import NOTES_DIR  # noqa: E402

token = f"preflight-check-{uuid.uuid4().hex[:8]}"
remember_id = uuid.uuid4().hex
ws.send(json.dumps({"id": remember_id, "text": f"remember that the token for today's preflight check is {token}"}))
_frame, remember_reply = recv_until(ws, {"done", "error"}, timeout=30, collect_text=True)

captures_dir = os.path.join(NOTES_DIR, NOTES_CAPTURES_SUBDIR)
written = None
if os.path.isdir(captures_dir):
    for name in os.listdir(captures_dir):
        path = os.path.join(captures_dir, name)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                if token in f.read():
                    written = path
                    break
        except OSError:
            continue

if not written:
    bad("remember writes a note", "no captures/*.md file contains the token after the remember command")
else:
    ok("remember writes a note", os.path.basename(written))
    recall_id = uuid.uuid4().hex
    ws.send(json.dumps({"id": recall_id, "text": "what did I note about today's preflight check"}))
    _frame, recall_reply = recv_until(ws, {"done", "error"}, timeout=30, collect_text=True)
    if token in recall_reply:
        ok("recall retrieves it", "token found in the very next reply")
    else:
        bad("recall retrieves it", f"token not in reply: {recall_reply.strip()[:120]!r}")
    try:
        os.remove(written)
    except OSError as e:
        warn("test note cleanup", f"could not delete {written}: {e}")

ws.close()

# --- 6. served files match disk ---------------------------------------------
for rel in ("city/home/parts/core.js",):  # The City's page files, served at /city/home/
    disk_path = os.path.join(FRONTEND_DIR, *rel.split("/"))
    try:
        with open(disk_path, "rb") as f:
            disk_hash = hashlib.sha256(f.read()).hexdigest()
    except OSError as e:
        bad(f"served matches disk: {rel}", f"cannot read {disk_path}: {e}")
        continue
    status, body = http_get(f"{BASE_HTTP}/{rel}")
    if status != 200:
        bad(f"served matches disk: {rel}", f"GET /{rel} -> {status}")
        continue
    served_hash = hashlib.sha256(body).hexdigest()
    if served_hash == disk_hash:
        ok(f"served matches disk: {rel}")
    else:
        bad(f"served matches disk: {rel}", "served bytes differ from the file on disk - restart the server")

# --- 7. config.json not reachable from the browser --------------------------
for path in ("/config.json", "/static/config.json"):
    status, _ = http_get(f"{BASE_HTTP}{path}")
    if status is None or status >= 400:
        ok(f"config.json unreachable: {path}", f"-> {status}")
    else:
        bad(f"config.json unreachable: {path}", f"-> {status} (it must not be servable)")

# --- 8. a foreign Origin is refused -----------------------------------------
try:
    bad_ws = ws_connect(BASE_WS, origin="http://evil.example", open_timeout=5)
    bad_ws.close()
    bad("foreign origin refused", "the server accepted a WebSocket with a foreign Origin")
except (OSError, InvalidHandshake, InvalidStatus, ConnectionClosed):
    ok("foreign origin refused", "connection was rejected, as it must be")

# --- summary ------------------------------------------------------------------
print(f"\n{len(PASS)} pass, {len(FAIL)} fail, {len(WARN)} warn.", flush=True)
sys.exit(1 if FAIL else 0)
