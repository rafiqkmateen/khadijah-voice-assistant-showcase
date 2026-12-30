"""Application factory. Importing this module has no side effects: create_app() builds the FastAPI app, and the
lifespan does the start-up work (background loops) and the shutdown."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from routes import (
    calendar_api,
    city,
    claude_restart,
    companion,
    digest,
    flush,
    graph,
    health,
    hud,
    maintenance,
    mic_ear,
    missions,
    network_doctor,
    news,
    pages,
    premiere,
    rea,
    stt,
    tasks,
    whatsapp,
    ws,
)
from util.runtime import init_runtime, rt
from routes.security import install_security
from services import lifecycle
from services.news_follow import google_news_follow_from_config
from services.notes import ensure_notes_dir
from services.tasks import refresh_data
from util import personal
import settings

log = logging.getLogger("assistant.app")


def seed_google_news_follow():
    """Makes data/google-news-follow.json from the setup answers (config.json "google_news") when it is missing or the
    answers changed. The Google News card works without it, so nothing here may block or stop the start-up."""
    try:
        google_news_follow_from_config(settings.config)
    except Exception as e:  # kept on purpose: the last resort, a card's follow file must never stop the server starting
        log.warning(
            "Google News follow file was not made (%s); the card shows an empty Following page", type(e).__name__
        )


@asynccontextmanager
async def lifespan(_app):
    """services.lifecycle owns the background loops; this starts them and, on the way out, stops them and waits for
    them (review finding 109). The shared HTTP client is closed last, because the loops being stopped may still be
    using it."""
    ensure_notes_dir()
    await asyncio.to_thread(seed_google_news_follow)  # a small file write, kept off the event loop
    refresh_data()
    await lifecycle.startup()
    try:
        yield
    finally:
        try:
            await lifecycle.shutdown()
        finally:
            await rt.http_client.aclose()


def create_app():
    init_runtime()
    app = FastAPI(lifespan=lifespan)
    install_security(app)
    app.include_router(ws.router)
    app.include_router(pages.router)
    app.include_router(maintenance.router)
    app.include_router(health.router)
    app.include_router(hud.router)
    app.include_router(graph.router)
    app.include_router(stt.router)
    app.include_router(tasks.router)
    app.include_router(calendar_api.router)
    app.include_router(whatsapp.router)
    app.include_router(news.router)
    app.include_router(digest.router)
    app.include_router(missions.router)
    app.include_router(network_doctor.router)
    app.include_router(rea.router)
    app.include_router(claude_restart.router)
    app.include_router(flush.router)
    app.include_router(companion.router)
    app.include_router(premiere.router)
    app.include_router(city.router)
    app.include_router(mic_ear.router)
    include_tools(app)
    return app


def include_tools(app):
    """Your own tools (util.personal.load_tools), after the program's routes. A tool may add its own routes with an
    optional setup(app). A tool whose setup() fails is skipped with a message and its routes taken off again; nothing
    here stops the server. Returns the names of the tools in use."""
    try:
        loaded, _skipped = personal.load_tools(settings.PROJECT_ROOT)
    except Exception as e:  # kept on purpose: your tools must never stop the server starting
        log.warning("Your tools were not loaded (%s: %s)", type(e).__name__, e)
        return []
    ready = []
    for name, tool in loaded.items():
        setup = getattr(tool, "setup", None)
        before = len(app.router.routes)
        try:
            if callable(setup):
                setup(app)
        except Exception as e:  # kept on purpose: one tool's failure must not stop the server
            del app.router.routes[before:]
            log.warning("Tool %s skipped: its setup failed (%s: %s)", name, type(e).__name__, e)
            continue
        ready.append(name)
    return ready
