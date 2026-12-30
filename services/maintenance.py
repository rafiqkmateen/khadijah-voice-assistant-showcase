"""Housekeeping: the read-only Local Storage Auditor. The Storage cleaner that deletes
is services/cleaner.py. The routes are in routes/maintenance.py."""

import asyncio
import logging
import os
import shutil
import time

from appstate import audit_cache
from util.fsutil import dir_stats

log = logging.getLogger("assistant.maintenance")


# ---------------------------------------------------------------- Local Storage Auditor (read-only)


def _screenshots_folder():
    """Size and file count of Pictures\\Screenshots, read-only; None when the folder is not there."""
    folder = os.path.join(os.environ.get("USERPROFILE", ""), "Pictures", "Screenshots")
    if not os.path.isdir(folder):
        return None
    size, files, _newest, partial = dir_stats(folder, time.time() + 5)
    return {"bytes": size, "files": files, "partial": partial}


def _audit_sync():
    """Disk used and free, and the Screenshots folder. The earlier app also listed its largest AppData folders; that
    list is gone (change-list entry CL-009), because the cleaner shows only what may be deleted."""
    du = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    return {
        "ok": True,
        "screenshots": _screenshots_folder(),
        "disk": {"total": du.total, "used": du.used, "free": du.free},
    }


async def audit_cached():
    """The audit, reusing a result younger than 5 minutes."""
    if audit_cache.data and time.time() - audit_cache.t < 300:
        return audit_cache.data
    data = await asyncio.to_thread(_audit_sync)
    audit_cache.t, audit_cache.data = time.time(), data
    return data
