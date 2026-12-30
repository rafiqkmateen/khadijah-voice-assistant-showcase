"""Health audit and start-up ready signal for the disc and the staggered fade-in (services/health.py)."""

from fastapi import APIRouter, Request, Response

from routes.security import same_origin_local
from services import health

router = APIRouter()


@router.get("/api/health")
async def api_health(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    return await health.snapshot()


@router.get("/api/ready")
async def api_ready(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    return health.ready()
