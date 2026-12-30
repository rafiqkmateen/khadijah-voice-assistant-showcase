"""Helpers for the background asyncio tasks."""

import logging

log = logging.getLogger("assistant.tasks")


def task_done(task):
    """Done-callback for the background loops: if one stops with an error, the log says so (finding 27)."""
    if not task.cancelled() and task.exception() is not None:
        log.error("background task %s stopped", task.get_name(), exc_info=task.exception())
