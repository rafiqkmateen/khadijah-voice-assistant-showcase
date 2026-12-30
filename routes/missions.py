"""Mission Planner routes: create/list drone missions, remember the last-used import folder, preview an import
from a watched folder (matched by GPS-and-date, or by date alone when a file has no GPS tag), confirm it (this is
the only call that moves a file), set a mission's flight path, and plan flights ahead of time: report on a flight,
save a mission's flights and export each as a file for the drone (CL-037). Nothing here ever deletes a file or
writes outside the mission's folder.

Every call that uses the missions list can have to wait for it, so all of them run beside the main
loop (asyncio.to_thread). The four that save for a press (create, remember the folder, path,
flights) go through missions.save: they wait a few seconds for an import or another save, and are
then refused with nothing saved, then or later.

Gated on the "mission-planner" node (features.node_enabled)."""

import asyncio
import json
import math

import features
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from routes.schemas import (
    MissionCreate,
    MissionFlightReport,
    MissionFlights,
    MissionImport,
    MissionImportConfirm,
    MissionImportFolder,
    MissionPath,
)
from routes.security import same_origin_local
from services import flight_plan, missions

router = APIRouter()

VIDEO_OFF = {
    "ok": False,
    "error": "Drone is switched off.",
}  # features.py: the Mission Planner node is off


def _finite(text):
    """A JSON number as a float, refused when it is too large to be finite (1e400)."""
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("A number must be finite.")
    return value


def _not_a_number(text):
    """Refuse NaN, Infinity and -Infinity, which Python's reader would otherwise accept."""
    raise ValueError(f"{text} is not a number.")


MAX_BODY_DEPTH = 32  # a flight is about 6 levels deep; anything far deeper is refused


def _too_deep(data, limit=MAX_BODY_DEPTH):
    """True when lists and objects nest deeper than `limit` (checked without recursion)."""
    stack = [(data, 1)]
    while stack:
        value, depth = stack.pop()
        if isinstance(value, (dict, list)):
            if depth > limit:
                return True
            items = value.values() if isinstance(value, dict) else value
            stack.extend((item, depth + 1) for item in items)
    return False


async def _body(request, model):
    """The parsed body, or None when it is not a JSON object. An empty body counts as {} (every field is optional).

    A number that is not finite is refused here, so it never reaches the planner or a reply, and so is a
    body nested so deep that reading, copying or saving it would run out of stack.
    """
    raw = await request.body()
    if not raw.strip():
        return model()
    try:
        data = json.loads(raw, parse_float=_finite, parse_constant=_not_a_number)
        if _too_deep(data):
            return None
        return model.model_validate(data)
    except (ValueError, RecursionError):
        # not JSON, not a JSON object (pydantic's ValidationError is a ValueError), or nested too deep
        return None


@router.get("/api/missions")
async def missions_list(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    return await asyncio.to_thread(missions.list_missions)


@router.post("/api/missions")
async def missions_create(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionCreate)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    return await missions.save(missions.create_mission, body.name, body.date, body.lat, body.lon)


@router.get("/api/missions/import-folder")
async def missions_import_folder_get(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    return await asyncio.to_thread(missions.get_import_folder)


@router.post("/api/missions/import-folder")
async def missions_import_folder_set(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionImportFolder)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    return await missions.save(missions.set_import_folder, body.folder)


@router.post("/api/missions/import")
async def missions_import_preview(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionImport)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    folder = str(body.folder or "").strip()
    if not folder:
        remembered = await asyncio.to_thread(missions.get_import_folder)
        if not remembered["ok"]:
            return remembered  # the missions list could not be read
        folder = remembered["folder"]
    return await missions.preview(str(body.mission_id or ""), folder)


@router.post("/api/missions/import/confirm")
async def missions_import_confirm(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionImportConfirm)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    files = body.files if isinstance(body.files, list) else []
    return await missions.confirm(str(body.mission_id or ""), str(body.folder or ""), files)


@router.post("/api/missions/{mission_id}/path")
async def missions_set_path(mission_id: str, request: Request):
    """Replaces this mission's flight path wholesale (the Mission Planner card's "Add path point" / "Clear
    path" controls send the whole accumulated list of {lat, lon} waypoints each time)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionPath)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    points = body.points if isinstance(body.points, list) else []
    return await missions.save(missions.set_path, mission_id, points)


@router.post("/api/missions/flight-report")
async def missions_flight_report(request: Request):
    """The report for a flight the page is planning: distance, time, problems and warnings. Saves nothing."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionFlightReport)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    if not isinstance(body.flight, dict):
        return {"ok": False, "error": "Send one flight."}
    try:
        return {"ok": True, "report": flight_plan.report(body.flight)}
    except (KeyError, TypeError, AttributeError):
        return {"ok": False, "error": "That is not a flight the planner can read."}


@router.post("/api/missions/flight-split")
async def missions_flight_split(request: Request):
    """Splits a long flight into flights of at most 50 waypoints, each starting where the last ended."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionFlightReport)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    if not isinstance(body.flight, dict):
        return {"ok": False, "error": "Send one flight."}
    try:
        return {"ok": True, "flights": flight_plan.split_flight(body.flight)}
    except (KeyError, TypeError, AttributeError):
        return {"ok": False, "error": "That is not a flight the planner can read."}


@router.post("/api/missions/{mission_id}/flights")
async def missions_set_flights(mission_id: str, request: Request):
    """Replaces this mission's planned flights wholesale: the explicit save (R-MSN-07)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    body = await _body(request, MissionFlights)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    try:
        return await missions.save(missions.set_flights, mission_id, body.flights)
    except (KeyError, TypeError, AttributeError):
        return {"ok": False, "error": "Those are not flights the planner can read."}


@router.post("/api/missions/{mission_id}/export")
async def missions_export(mission_id: str, request: Request):
    """Writes each flight of the mission as its own file inside the mission's folder (R-MSN-22 to 24)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("mission-planner"):
        return VIDEO_OFF
    return await asyncio.to_thread(missions.export_flights, mission_id)
