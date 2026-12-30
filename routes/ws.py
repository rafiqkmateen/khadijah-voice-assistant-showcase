"""The /ws WebSocket: one active page, replies as cancellable tasks."""

import asyncio
import re
import time
import uuid

from fastapi import APIRouter, WebSocket

from appstate import (
    GREETED_SESSIONS,
    conversations,
    market_render_events,
    page_nodes,
    page_sections,
    routing,
    tavily_told,
    wa_queue,
)
import appstate
from services import face_live, patch_notice
from services.chat import run_reply
from util import clock_style
from util.errors import WS_CLOSED, WS_GONE
from llm.routing import active_badge, expire_idle_model, stale_badge
from services.replies import send_reply
from services.tasks import send_tasks
from routes.security import ws_origin_allowed
from services.whatsapp import wa_send
import settings


router = APIRouter()


async def announce_node(ws, reply_id, node_id):
    """A node was chosen on the page: say "<name> activated" in the voice, no model call, then close the reply out."""
    try:
        node = next((n for n in page_nodes if n["id"] == node_id), None)
        if node and node["label"]:
            await send_reply(ws, reply_id, f"{node['label']} activated.")
    finally:
        try:
            await ws.send_json({"type": "done", "id": reply_id})
        except WS_GONE:
            pass


NARRATE_MAX_CHARS = 160
FIRST_MOMENT_SECONDS = 0.05  # how long after its first step a reply can be cancelled
MODEL_IDLE_CHECK_SECONDS = 5  # how often an open page is checked for a model that has timed out


async def watch_idle_model(ws):
    """While this page is connected, send it the default badge after the quiet time (R-MOD-04)."""
    try:
        while True:
            await asyncio.sleep(MODEL_IDLE_CHECK_SECONDS)
            badge = stale_badge(time.time())
            if badge:
                await ws.send_json({"type": "model", **badge})
                routing["shown"] = badge["model"]
    except WS_GONE:
        pass


async def narrate_line(ws, reply_id, text):
    """A short line about what the page just put on screen ("Calendar. Four events this month."), spoken in the voice with no
    model call, then the reply is closed out. The page composes it from counts and names only, never from message text."""
    try:
        await send_reply(ws, reply_id, text)
    finally:
        try:
            await ws.send_json({"type": "done", "id": reply_id})
        except WS_GONE:
            pass


def opened_at(ws):
    """When this page says it was opened, in milliseconds; None when it does not say, or says something else."""
    told = ws.query_params.get("opened", "")
    return int(told) if re.fullmatch(r"[0-9]{1,15}", told) else None


def came_before(opened, holder):
    """True when a page opened at `opened` is older than the one that has the slot. Unknown on either side: False."""
    held = holder.get("opened") if holder else None
    if opened is None or held is None or held > time.time() * 1000:  # ahead of now: the clock was set back since
        return False
    return opened < held


async def read_page(ws, conn, frames):
    """Queue every message of this page, also while live_link is busy with an earlier one, so that
    its leaving is heard at once, gives up its place and stops the answer being made for it.
    What ended the reading is queued last."""
    try:
        while True:
            try:
                frames.put_nowait(await ws.receive_json())
            except ValueError:  # a frame that is not JSON (json.JSONDecodeError): drop it, keep the page connected
                print("  Ignored a WebSocket frame that is not valid JSON", flush=True)
    except BaseException as ended:  # a cancel too: with no last item live_link would wait for ever
        if isinstance(ended, WS_CLOSED):
            conn["left"] = True
            if appstate.active_conn is conn:  # never the place of a newer page
                appstate.active_conn = None
        frames.put_nowait(ended)
        if not isinstance(ended, Exception):
            raise
        if isinstance(ended, WS_CLOSED):  # what is still in the queue is carried out all the same
            await conn["cancel"]()


@router.websocket("/ws")
async def live_link(ws: WebSocket):
    # Browsers do not apply same-origin to WebSockets: without this, any page open in Chrome could connect,
    # evict the dashboard, read WhatsApp text and send replies as the person (review #1, CRITICAL).
    if not ws_origin_allowed(ws):
        await ws.close(code=1008)
        return
    await ws.accept()
    # After a restart every open tab reconnects, in any order: an older one must not push out a newer one (R-MIC-15).
    opened = opened_at(ws)
    if came_before(opened, appstate.active_conn):
        print("Older page refused: a newer one is open", flush=True)
        try:
            await ws.send_json({"type": "replaced"})
            await ws.close(code=4000)
        except WS_GONE:
            pass
        return
    session_id = uuid.uuid4().hex  # per-connection key; never shared with another page
    print(f"[{settings.ASSISTANT_NAME}] Client connected", flush=True)

    current = None
    current_id = None
    begun = 0.0
    stopping = None

    async def start(reply_id, work):
        """Begin a reply. For a page that has left or was replaced it gets its first moment only: enough to save."""
        nonlocal current, current_id
        current_id = reply_id
        current = asyncio.create_task(work)
        asyncio.get_running_loop().call_soon(first_step_taken)  # runs right after that step
        if conn["left"] or conn["replaced"]:  # the cancel for that was made already: this reply came too late for it
            await cancel_current()

    def first_step_taken():
        """Count the first moment from here: the step itself can block for longer than that."""
        nonlocal begun
        begun = time.monotonic()

    async def cancel_current(only_id=None, newer_page=False):
        """Stop the reply being made and wait until it has ended.

        A newer page does not wait for a stop that was already under way (the portfolio script can take seconds):
        whoever began that stop still waits for its end.
        The next frame can be here already when a reply is started. A cancel then would drop it before its
        first step, or before a thread has taken up the task it is to write, and what he typed would be lost.
        """
        nonlocal stopping
        reply = current if only_id is None or only_id == current_id else None
        if reply and not reply.done():
            await asyncio.sleep(0)  # with this it has taken its first step, and `begun` is known
            left = begun + FIRST_MOMENT_SECONDS - time.monotonic()
            await asyncio.wait({reply}, timeout=max(0, left))
        face_live.cancel_reply(only_id, ws)  # her live face's pictures go with the reply, even when its speech was all sent already
        if reply and not reply.done():
            if stopping is not reply:  # read_page can ask for it meanwhile: a second cancel would cut its ending short
                stopping = reply
                reply.cancel()
            elif newer_page:
                return
            await asyncio.wait({reply})

    # Only one active page: this one wins from here on and the previous one is retired.
    conn = {"ws": ws, "cancel": cancel_current, "replaced": False, "left": False, "opened": opened}
    old, appstate.active_conn = appstate.active_conn, conn  # claim the slot before any await
    frames = asyncio.Queue()
    reader = asyncio.create_task(read_page(ws, conn, frames))
    watcher = None
    try:
        if old:
            old["replaced"] = True
            print("Session replaced", flush=True)
            try:
                await old["ws"].send_json({"type": "replaced"})
            except WS_GONE:
                pass
            await old["cancel"](newer_page=True)  # cancel any reply task of the old page
            try:
                await old["ws"].close(code=4000)
            except WS_GONE:
                pass

        try:
            expire_idle_model(time.time())  # never greet a page with a pick that has timed out
            badge = active_badge()
            await ws.send_json(
                {
                    "type": "hello",
                    "name": settings.ASSISTANT_NAME,
                    "google_news_authuser": str(settings.config.get("google_news_authuser") or "").strip(),
                    "date_order": clock_style.current().order,  # "mdy", "dmy" or "ymd": how this PC writes dates (util/clock_style.py)
                    **badge,
                }
            )
            routing["shown"] = badge["model"]
            watcher = asyncio.create_task(watch_idle_model(ws))
            await send_tasks(ws)
            if wa_queue:
                for queued in wa_queue:
                    await ws.send_json(queued)
                wa_queue.clear()
            waiting = patch_notice.pending_notice()  # CL-051: an update ended while no page was open
            if waiting:
                await ws.send_json({"type": "patch_notice", "spoken": waiting["spoken"], "detail": waiting.get("detail", "")})
        except WS_CLOSED:  # it left meanwhile: what it had already sent is still carried out below
            pass
        while True:
            frame = await frames.get()
            if isinstance(frame, BaseException):  # what ended the reading: the page left, or an error
                if conn["replaced"] and isinstance(frame, WS_GONE):  # this side closed it: an end like any other
                    break
                raise frame
            # a replaced page's waiting frames are carried out too, like those of one that left (R-MIC-15)
            if not isinstance(frame, dict):  # valid JSON but not an object: every message the page sends is one
                continue
            kind = frame.get("type")
            if kind == "cancel":
                await cancel_current(frame.get("id"))
                continue
            if kind == "face_wanted":  # the page says whether it can use live pictures of her (face-live.js)
                wanted = bool(frame.get("on"))
                if conn.get("face") is not wanted:  # a change only: the log then shows which side held which value
                    print(f"  Face: the page now says it {'wants' if wanted else 'does not want'} pictures of her", flush=True)
                conn["face"] = wanted
                continue
            if kind == "face_stop":  # the page gave up on the pictures for this reply and plays the loop
                face_live.cancel_reply(frame.get("id"), ws)
                continue
            if kind == "nodes":  # all this page drew; graph-nodes.js stays the one registry
                if appstate.active_conn and appstate.active_conn is not conn:  # it left, and another page has her now
                    continue
                page_nodes.clear()
                for item in frame.get("nodes") or []:
                    if isinstance(item, dict) and item.get("id"):
                        page_nodes.append(
                            {
                                "id": str(item.get("id"))[:60],
                                "label": str(item.get("label") or "")[:60],
                                "voice": bool(item.get("voice", True)),
                            }
                        )
                page_sections.clear()
                for item in frame.get("sections") or []:
                    if isinstance(item, dict) and item.get("id") and item.get("label"):
                        page_sections.append({"id": str(item.get("id"))[:30], "label": str(item.get("label"))[:60]})
                continue
            if kind == "announce":  # a node was chosen: Khadijah says its name and "activated"
                await cancel_current()
                await start(frame.get("id"), announce_node(ws, frame.get("id"), str(frame.get("nodeId") or "")))
                continue
            if kind == "narrate":  # the shell's narration of what is on screen; never goes to a model
                line = " ".join(str(frame.get("text") or "").split())[:NARRATE_MAX_CHARS]
                if line:
                    await cancel_current()
                    await start(frame.get("id"), narrate_line(ws, frame.get("id"), line))
                continue
            if kind == "patch_notice_seen":  # the page has shown (and spoken) the update notice: it is not sent again
                patch_notice.clear_notice()
                continue
            if kind == "market_rendered":  # the page says the portfolio report is on screen
                render_event = market_render_events.get(str(frame.get("id")))
                if render_event:
                    render_event.set()
                continue
            if kind == "wa_reply":  # typed reply to a WhatsApp card; never goes to a model
                sent = await wa_send(str(frame.get("chatId") or ""), frame.get("text"))
                try:
                    await ws.send_json(
                        {
                            "type": "wa_sent",
                            "ok": sent,
                            "chatId": frame.get("chatId"),
                            "text": str(frame.get("text") or "")[:1000],
                        }
                    )
                except WS_GONE:  # it left meanwhile: what it sent after this one is still carried out
                    pass
                continue
            user_text = str(frame.get("text") or "").strip()
            if not user_text:
                continue

            print(f"  Heard:  {user_text}", flush=True)
            await cancel_current()  # new speech supersedes an unfinished reply
            await start(frame.get("id"), run_reply(session_id, user_text, ws, frame.get("id")))

    except WS_CLOSED:  # the page left, or a newer page closed this one
        pass
    finally:
        if watcher:
            watcher.cancel()
        reader.cancel()
        # read_page gave the place up if the page left; this is for every other end, and before the waits below.
        if appstate.active_conn is conn:  # a replaced page must not clear the newer one
            appstate.active_conn = None
        await asyncio.wait({reader})
        await cancel_current()
        conversations.pop(session_id, None)  # this connection's own history only
        GREETED_SESSIONS.discard(session_id)  # the set would otherwise grow by one id per page load
        tavily_told["sessions"].discard(session_id)  # same for the once-per-session Tavily notice
