"""The closed Settings door (R-PRV-51).

The Setup window never opens from here: Settings opens from the SETTINGS button or icon. This
route takes nothing from the request and starts no program. It says where Settings opens, with
the saved assistant name (settings.ASSISTANT_NAME), read at each call.
"""

from fastapi import APIRouter, Request

router = APIRouter()

CLOSED = {"ok": False, "note": "Settings opens from {name}'s SETTINGS button or icon."}


@router.post("/api/settings/open")
async def settings_open(request: Request):
    """Say where Settings opens; start nothing."""
    import settings

    return dict(CLOSED, note=CLOSED["note"].replace("{name}", settings.ASSISTANT_NAME))
