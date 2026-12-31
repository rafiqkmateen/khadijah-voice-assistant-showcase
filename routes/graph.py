"""Graph-node endpoints: portfolio report per node, debug Chrome status, the Sample Cinema cards, the poster pictures and
the sports card."""

import asyncio
import re
import time

from fastapi import APIRouter, Request
from fastapi.responses import Response

import appstate
from appstate import market_cache, market_state
from services import chrome_debug
from services.cinema import get_showings
from services.coming_soon import get_coming_soon
from services.llm_watch import get_llm_watch
from services.robot_check import read_with_person
import features
from market import card_runs
from market.runner import (
    MarketRun,
    cache_market_report,
    kill_process_tree,
    market_debug_chrome_ready,
    market_script_for,
    missing_script_note,
    run_market_script,
)
from market.sanitizer import market_report_or_error
from routes.security import same_origin_local
from services.sports import sports_card_data
from settings import MARKET_CACHE_SECONDS, MARKET_MIN_INTERVAL_SECONDS, PROJECT_ROOT
from util import tool_cards


router = APIRouter()

RELEASE_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")  # a film release's id on the cinema's picture server


GRAPH_QUERY_TIMEFRAME = "today"

# The only server-side node knowledge: which graph node ids are brokers (the clickable, report-producing ones) and the
# account each one runs the script for (--account <value>); portfolio-status runs every account. The page draws its
# nodes from frontend/city/home/parts/graph-nodes.js. Nothing else is mapped, so an unknown node
# can't start a run. Cached under its
# own key, so one node's report is never shown for another. A card from your own tools may name
# an account a tool added (market/card_runs.py): it runs that tool's script.
NODE_ACCOUNT = {
    "webull-main": "stock",
    "webull-crypto": "crypto",
    "ibkr-tracker": "ibkr",
    "portfolio-status": "all",
}


@router.get("/cdp/status")
async def cdp_status():
    """Is the debug Chrome port accepting connections?"""
    return {"port": chrome_debug.PORT, "open": await asyncio.to_thread(chrome_debug.port_open)}


@router.post("/graph/query/{node_id}")
async def graph_query(node_id: str, request: Request):
    """Runs the portfolio script (same guards, cache and sanitizer as the voice query) and returns the cleaned
    report HTML for the page's sandboxed iframe. Only the clicked node's account is queried."""
    if not same_origin_local(request):
        return Response(status_code=403)
    account = NODE_ACCOUNT.get(node_id)
    own_card = account is None  # else a card from your own tools folder may name one
    if own_card:
        account = tool_cards.account(PROJECT_ROOT, node_id)
    if account is None:
        return Response(status_code=404)
    # Money switched off in config.json (or the node's own conf file missing): no script, no Chrome.
    off = "Financial Engines is switched off."
    if own_card:  # not in features.NODE_GROUP: gated by money and its account's file only
        needed = tool_cards.money_gated(PROJECT_ROOT, node_id) and not features.enabled("money")
        note = off if needed else tool_cards.missing_note(account)
        if note:
            return {"ok": False, "html": "", "note": note}
    elif not features.node_enabled(node_id):
        return {"ok": False, "html": "", "note": off}
    cache_key = f"{GRAPH_QUERY_TIMEFRAME}|{account}"

    def result(ok, html="", note=""):
        return {"ok": ok, "html": html, "note": note}

    now = time.time()
    cached = market_cache.get(cache_key)
    if cached and now - cached[0] < MARKET_CACHE_SECONDS and "data unavailable" not in cached[1]:
        return result(True, cached[1], "cached")
    script_account = None if account == "all" else account
    added = card_runs.script_for(account)  # a tool's own script: card_runs asks for its browser
    missing = missing_script_note(added or market_script_for(script_account))
    if missing:
        return result(False, note=missing)
    if market_state["running"]:
        return result(False, note="A check is already running.")
    if now - market_state["last_run"] < MARKET_MIN_INTERVAL_SECONDS:
        return result(False, note="Please wait a moment before checking again.")

    market_state["running"] = True
    run = MarketRun()
    try:
        # stock/crypto are pure read-only API calls now -- no browser involved, so the debug
        # Chrome readiness check (needed for ibkr/all, which still go through Playwright) is
        # skipped for them (07-OCT-26).
        if not added and account not in ("stock", "crypto"):

            said = []

            async def keep(line):
                said.append(line)

            if await market_debug_chrome_ready(keep):
                return result(False, note=said[-1])
        market_state["last_run"] = time.time()
        try:
            work, last = (card_runs.run, account) if added else (run_market_script, script_account)
            raw, code = await asyncio.to_thread(work, GRAPH_QUERY_TIMEFRAME, run, last)
        except asyncio.CancelledError:
            run.cancelled = True
            await asyncio.to_thread(kill_process_tree, run.proc)
            raise
    finally:
        market_state["running"] = False

    if code == "no-browser":  # the script was not started: `raw` is the reason
        return result(False, note=raw)
    if code != 0:
        return result(
            False, note="The portfolio check timed out." if code == "timeout" else "The portfolio check didn't work."
        )
    report_html, ok = market_report_or_error(raw)
    if not ok:
        return result(True, report_html, "failed-output")
    cache_market_report(cache_key, report_html)
    return result(True, report_html)


@router.post("/graph/cinema")
async def graph_cinema(request: Request):
    """The subtitled Sample Cinema showings still to come (cached; one page read at a time). A POST because a read opens a
    tab in the debug Chrome: the foreign-origin check in security.py covers every non-GET."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await read_with_person(get_showings, appstate.cinema)


@router.post("/graph/llm-watch")
async def graph_llm_watch(request: Request):
    """The Local LLM node's "Check for new items": the latest items of the fixed feed list (cached 15 minutes; one read
    at a time). A POST for the same reason as /graph/cinema: the foreign-origin check in security.py covers every non-GET."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await get_llm_watch()


@router.get("/graph/poster/{release_id}")
async def graph_poster(release_id: str):
    """One poster picture, from the copy the last In Theaters or Coming Soon read downloaded. Only a stored id is served."""
    entry = None
    if RELEASE_ID.fullmatch(release_id):
        entry = appstate.cinema.posters.get(release_id) or appstate.coming_soon.posters.get(release_id)
    if entry is None:
        return Response(status_code=404)
    content_type, data = entry
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, max-age=1800"})


@router.post("/graph/coming-soon")
async def graph_coming_soon(request: Request):
    """The films coming soon at Sample Cinema, filtered to the chosen genres (cached; one page read at a time). A POST for the
    same reason as /graph/cinema: a read opens tabs in the debug Chrome."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await read_with_person(get_coming_soon, appstate.coming_soon)


@router.get("/graph/sports")
async def graph_sports():
    """Schedule, latest score and standings for the saved teams in play (kept for a minute).

    services/sports.py picks the team list; it is handed the saved time zone, "" when none is.
    """
    return await sports_card_data(features.location()["timezone"])
