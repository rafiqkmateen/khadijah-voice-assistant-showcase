"""Spoken portfolio status: cache, guards, script run and report delivery. No model call."""

import asyncio
import os
import time
import uuid

from fastapi import WebSocket

from appstate import conversations, market_cache, market_render_events, market_state
from market.runner import (
    MarketRun,
    cache_market_report,
    kill_process_tree,
    market_debug_chrome_ready,
    run_market_script,
)
from market.sanitizer import market_report_or_error
from settings import (
    MARKET_CACHE_SECONDS,
    MARKET_MIN_INTERVAL_SECONDS,
    MARKET_RENDER_WAIT_SECONDS,
)
from services.replies import send_reply
import settings


async def market_by_voice(
    session_id: str, user_text: str, ws: WebSocket, reply_id=None, timeframe="today", refresh=False
):
    """Spoken portfolio status from a local script or a short-lived memory cache. No model call.
    timeframe and refresh come from process_market_intent. With settings.MARKET_PAGE_READ off only the
    Webull accounts are checked, and the line said first tells so."""
    history_line = "(portfolio report shown)"

    async def send_line(spoken, shown=None):
        await send_reply(ws, reply_id, spoken, shown)

    def finish(assistant_line, source, code, chars, status="-"):
        history = conversations[session_id]
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": assistant_line})
        print(
            f"  Market query: timeframe={timeframe}, source={source}, exit={code}, chars={chars}, status={status}",
            flush=True,
        )

    run_id = uuid.uuid4().hex

    async def send_report(report_html):
        """Report goes to the page only: never to a model, never into the history."""
        await ws.send_json({"type": "market_report", "html": report_html, "id": run_id})

    now = time.time()
    cached = market_cache.get(timeframe)
    if cached and not refresh and now - cached[0] < MARKET_CACHE_SECONDS:
        age = int(now - cached[0])
        minutes = age // 60
        ago = "less than a minute ago" if age < 60 else f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        await send_line(f"Showing the report from a check made {ago}.")
        await send_report(cached[1])
        finish(history_line, "cache", "none", len(cached[1]), "ok")
        return

    script = settings.MARKET_SCRIPT if settings.MARKET_PAGE_READ else settings.WEBULL_CARD_SCRIPT
    if not os.path.isfile(script):
        await send_line("I can't find the portfolio script.")
        finish("I can't find the portfolio script.", "script", f"missing {os.path.basename(script)}", 0)
        return
    if market_state["running"]:
        await send_line("Still checking.")
        finish("Still checking.", "none", "busy", 0)
        return
    if now - market_state["last_run"] < MARKET_MIN_INTERVAL_SECONDS:
        await send_line("Please give me a moment before checking again.")
        finish("Please give me a moment before checking again.", "none", "too-soon", 0)
        return

    market_state["running"] = True  # claimed before any await, so only one run at a time (pre-flight included)
    run = MarketRun()
    try:
        chrome_problem = await market_debug_chrome_ready(send_line)  # cancelled: stops silently, guard freed below
        if chrome_problem:
            finish("Debug Chrome unavailable.", "none", "none", 0, chrome_problem)
            return
        market_state["last_run"] = time.time()  # the 20-second gap starts when the script actually runs
        if settings.MARKET_PAGE_READ:
            await send_line(f"Checking your live portfolios for {timeframe}. Please hold on a moment...")
        else:
            await send_line(
                f"Checking your Webull accounts for {timeframe}. Interactive Brokers is not included. "
                "Please hold on a moment..."
            )
        try:
            raw, code = await asyncio.to_thread(run_market_script, timeframe, run, None, refresh)
        except asyncio.CancelledError:  # Escape, HUD click or a newer message: stop the script, say nothing
            run.cancelled = True
            await asyncio.to_thread(kill_process_tree, run.proc)  # taskkill can take seconds
            raise
    finally:
        market_state["running"] = False

    if code == "no-browser":  # the script was not started: `raw` is the reason
        await send_line(raw)
        finish(raw, "none", "none", 0, code)
        return
    if code == "timeout":
        line = "The portfolio check timed out."
        await send_line(line)
        finish(line, "script", code, 0, "failed-output")
        return
    line = "The portfolio check didn't work."
    if code != 0:
        await send_line(line)
        finish(line, "script", code, 0, "failed-output")
        return
    report_html, ok = market_report_or_error(raw)
    if not ok:  # error-looking output is a failure even with exit code 0; never cached
        await send_report(report_html)
        await send_line(line)
        finish(line, "script", code, 0, "failed-output")
        return
    cache_market_report(timeframe, report_html)
    rendered = asyncio.Event()
    market_render_events[run_id] = rendered
    try:
        await send_report(report_html)
        try:
            await asyncio.wait_for(rendered.wait(), MARKET_RENDER_WAIT_SECONDS)
        except asyncio.TimeoutError:
            pass  # no confirmation: say the line anyway
        await send_line(settings.market_completion_line())
    finally:
        market_render_events.pop(run_id, None)
    finish(history_line, "script", code, len(report_html), "ok")
