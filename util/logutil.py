"""Small logging helper shared by server.py and the services (review finding 28)."""

_seen = set()


def _first(key):
    """Tell whether `key` is new, and remember it."""
    if key in _seen:
        return False
    _seen.add(key)
    return True


def log_once(logger, key, message, *args):
    """Log a warning the first time `key` is seen; never pass a key, a header or an exception."""
    if _first(key):
        logger.warning(message + "; repeats are not logged", *args)


def warn_once(logger, where, exc):
    """Log a failure with its traceback the first time this place raises this error type, then stay quiet.
    A fault that repeats every few seconds is reported once instead of filling the log."""
    if not _first((where, type(exc).__name__)):
        return
    logger.warning("%s failed (%s); repeats of this error are not logged", where, type(exc).__name__, exc_info=exc)
