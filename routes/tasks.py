"""Task toggling, adding, editing, deleting and restoring in Tasks.md."""

import asyncio
import re

from fastapi import APIRouter, Request
from fastapi.responses import Response

from routes.security import same_origin_local
from services.tasks import (
    add_task_sync,
    clean_task_text,
    delete_task_sync,
    edit_task_sync,
    refresh_tasks,
    restore_task_sync,
    tick_task_sync,
)
import settings


router = APIRouter()

_NEW_ID = re.compile(r"[0-9a-f]{32}")  # an id made by the page for one Add


@router.post("/api/tasks/toggle")
async def tasks_toggle(request: Request):
    """Ticks one open task in Tasks.md (`- [ ]` -> `- [x]`, atomic rewrite, line endings kept) and returns
    the refreshed list. Review #10: the page posted here from the start but the route never existed."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        body = await request.json()
    except ValueError:
        return Response(status_code=400)
    if not isinstance(body, dict):
        return Response(status_code=400)
    wanted = str(body.get("task") or "").strip()
    if not wanted or not settings.TASKS_DIR:
        return Response(status_code=400)
    try:  # the same locked write as every other Tasks.md change, so a spoken edit at that moment is kept
        found = await asyncio.to_thread(tick_task_sync, wanted)
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return Response(status_code=500)
    if not found:
        return Response(status_code=404)
    print(f"  Task done: {wanted[:60]}", flush=True)
    return {"ok": True, "tasks": refresh_tasks()}


@router.post("/api/tasks/add")
async def tasks_add(request: Request):
    """Adds one open task to the end of Tasks.md (`- [ ] text`, the file's own line endings kept, written whole through
    a temp file) and returns the refreshed list. The Tasks screen's Add box posts here. The tasks folder is created when
    it does not exist yet, so a first task works on a fresh install. With the page's own id in the Idempotency-Key
    header, the same Add sent twice is written once and both are answered with the list."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        body = await request.json()
    except ValueError:
        return Response(status_code=400)
    if not isinstance(body, dict):
        return Response(status_code=400)
    text = clean_task_text(body.get("task"))
    if not text or not settings.TASKS_DIR:
        return Response(status_code=400)
    new_id = request.headers.get("Idempotency-Key")
    if new_id is not None and not _NEW_ID.fullmatch(new_id):
        return Response(status_code=400)
    try:
        await asyncio.to_thread(add_task_sync, text, new_id)
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return Response(status_code=500)
    print(f"  Task added: {text[:60]}", flush=True)
    return {"ok": True, "tasks": refresh_tasks()}


async def _task_body(request):
    """The request's JSON object, or None when it is not one."""
    try:
        body = await request.json()
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


@router.post("/api/tasks/edit")
async def tasks_edit(request: Request):
    """Changes the text of one open task in Tasks.md ({task, new}). Same safe rewrite as the tick; the box and line ending stay."""
    if not same_origin_local(request):
        return Response(status_code=403)
    body = await _task_body(request)
    if body is None:
        return Response(status_code=400)
    old = str(body.get("task") or "").strip()
    new = clean_task_text(body.get("new"))
    if not old or not new or not settings.TASKS_DIR:
        return Response(status_code=400)
    try:
        found = await asyncio.to_thread(edit_task_sync, old, new)
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return Response(status_code=500)
    if not found:
        return Response(status_code=404)
    print(f"  Task edited: {new[:60]}", flush=True)
    return {"ok": True, "tasks": refresh_tasks()}


@router.post("/api/tasks/delete")
async def tasks_delete(request: Request):
    """Removes one open task line from Tasks.md ({task}) and answers with the line number it had, so the page can offer Undo."""
    if not same_origin_local(request):
        return Response(status_code=403)
    body = await _task_body(request)
    if body is None:
        return Response(status_code=400)
    wanted = str(body.get("task") or "").strip()
    if not wanted or not settings.TASKS_DIR:
        return Response(status_code=400)
    try:
        index = await asyncio.to_thread(delete_task_sync, wanted)
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return Response(status_code=500)
    if index is None:
        return Response(status_code=404)
    print(f"  Task deleted: {wanted[:60]}", flush=True)
    return {"ok": True, "index": index, "tasks": refresh_tasks()}


@router.post("/api/tasks/restore")
async def tasks_restore(request: Request):
    """Undo of a delete ({task, index}): the line goes back where it was."""
    if not same_origin_local(request):
        return Response(status_code=403)
    body = await _task_body(request)
    if body is None:
        return Response(status_code=400)
    text = str(
        body.get("task") or ""
    ).strip()  # exactly the text that was deleted: no cap, no respacing
    index = body.get("index")
    if (
        not text
        or "\n" in text
        or "\r" in text
        or not settings.TASKS_DIR
        or isinstance(index, bool)
        or not isinstance(index, int)
        or index < 0
    ):
        return Response(status_code=400)
    try:
        await asyncio.to_thread(restore_task_sync, text, index)
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return Response(status_code=500)
    print(f"  Task restored: {text[:60]}", flush=True)
    return {"ok": True, "tasks": refresh_tasks()}
