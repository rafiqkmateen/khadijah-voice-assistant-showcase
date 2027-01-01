"""/ (a redirect to The City, her only page), boot id, the page's start-up settings (/api/features) and favicon."""

import os
import uuid

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

import features
from routes.security import same_origin_local
from settings import DATA_DIR, FRONTEND_DIR, PROJECT_ROOT


router = APIRouter()

# Her old home page was removed on 2026-11-19: there is no /static file server and no way back to it. The City
# (/city/home/) serves every file it uses itself (routes\city.py).
_NO_CACHE = {"Cache-Control": "no-cache"}


@router.get("/")
async def serve_index():
    return RedirectResponse("/city/home/", status_code=307, headers=_NO_CACHE)  # 307: temporary, never cached


BOOT_ID = uuid.uuid4().hex  # new on every server start; the page compares it to refresh itself once after a restart


@router.get("/api/boot")
async def boot_id():
    return {"boot": BOOT_ID}


@router.get("/api/features")
async def api_features(request: Request):
    """What the page reads once at start-up: the assistant's name, the place, which groups are on, the node ids to leave
    out, the names to show, the units and the person's screens (features.public_view()). It holds no key or path."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return features.public_view()


def head_icon():
    """The head picture when the tab and app window show it, else None (The City's own robot).

    R-INS-88, as the desktop icons read it: data\\app_icon.txt holding "robot" keeps the robot,
    anything else is the head. A Setup puts the head at the top of the install; Git holds none there, so a fresh
    source tree keeps the robot.
    """
    try:
        with open(os.path.join(DATA_DIR, "app_icon.txt"), encoding="utf-8-sig") as f:
            pick = f.read(64).strip()
    except (OSError, ValueError):
        pick = ""
    head = os.path.join(PROJECT_ROOT, "assistant.ico")
    return head if pick != "robot" and os.path.isfile(head) else None


@router.get("/favicon.ico", include_in_schema=False)
async def serve_favicon():
    """The same icon as the page's own link, for a browser that asks for /favicon.ico by itself.

    The robot is The City's own copy, frontend/city/home/assistant.ico (moved there 2026-11-19).
    """
    icon = head_icon() or os.path.join(FRONTEND_DIR, "city", "home", "assistant.ico")
    return FileResponse(icon, media_type="image/x-icon", headers=_NO_CACHE)
