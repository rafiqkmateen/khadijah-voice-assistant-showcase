"""Network Doctor route: run its read-only check, and the fix he presses a button for, for the card. The work is in
services/network_doctor.py and services/network_doctor_fix.py; this file only
guards the request the way every local route is guarded (same origin) and checks the feature is switched on."""

import asyncio

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

import features
from routes.security import same_origin_local
from services import network_doctor, network_doctor_devices, network_doctor_fix

router = APIRouter()

SYSTEM_OFF = {
    "ok": False,
    "note": "The System Applications cards are switched off.",
}  # features.py: the Network Doctor node is off


@router.post(
    "/api/network-doctor/check"
)  # POST: a check measures speed, so it is an action and not a read
async def check(request: Request):
    """Run one check and give the card its readings."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("network-doctor"):
        return SYSTEM_OFF
    return await asyncio.to_thread(network_doctor.run_check)


@router.post(
    "/api/network-doctor/fix"
)  # POST: a fix changes a setting, and runs only for his press on the card
async def fix(request: Request):
    """Run one of the six fixes for one press, or undo it; refuse anything else."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("network-doctor"):
        return SYSTEM_OFF
    try:
        body = await request.json()
    except ValueError:
        body = None
    body = body if isinstance(body, dict) else {}
    result = await asyncio.to_thread(
        network_doctor_fix.run_fix, body.get("action"), body.get("name")
    )
    if result.get("refused"):
        return JSONResponse(result, status_code=400)
    return result


@router.get("/api/network-doctor/devices")  # GET: reads the saved device list, runs nothing
async def devices(request: Request):
    """Give the Devices tab and the node's alert the saved device list."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("network-doctor"):
        return SYSTEM_OFF
    return await asyncio.to_thread(network_doctor_devices.read_saved)


@router.post("/api/network-doctor/rescan")  # POST: runs `devices --json`, the device look only
async def rescan(request: Request):
    """Look at the devices again and give the new saved list."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("network-doctor"):
        return SYSTEM_OFF
    return await asyncio.to_thread(network_doctor_devices.rescan)


@router.post("/api/network-doctor/trust")  # POST: marks one device in the saved list as known
async def trust(request: Request):
    """Trust one device from the saved list by its address and a typed name; refuse the rest."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("network-doctor"):
        return SYSTEM_OFF
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return JSONResponse(
            {"ok": False, "refused": True, "note": "The request could not be read."},
            status_code=400,
        )
    result = await asyncio.to_thread(
        network_doctor_devices.trust, body.get("mac"), body.get("name")
    )
    if result.get("refused"):
        return JSONResponse(result, status_code=400)
    return result
