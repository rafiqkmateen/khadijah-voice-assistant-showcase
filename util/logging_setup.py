"""Console log mirroring: everything printed also goes to a rotating file for the dashboard's live log cards.
Nothing happens on import; install() is called once, first thing in server.py main()."""

import logging
import os
import re
import sys
import threading
import time
from logging.handlers import RotatingFileHandler

def __getattr__(name):
    """SERVER_LOG_PATH and LOG_DIR, read from settings only when asked for: importing this module
    reads no settings, so the warnings settings gives on first read land in the log (install() first)."""
    if name in ("SERVER_LOG_PATH", "LOG_DIR"):
        from settings import ASSISTANT_LOG  # one definition: the dashboard's log cards read it too

        return ASSISTANT_LOG if name == "SERVER_LOG_PATH" else os.path.dirname(ASSISTANT_LOG)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


LOG_MAX_BYTES = (
    5 * 1024 * 1024
)  # review finding 29: 5 MB per file, 3 older files kept, then the oldest is dropped
LOG_BACKUPS = 3
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

_file_log = logging.getLogger("assistant.file")
_file_log.propagate = False
_file_log.setLevel(logging.INFO)


class _Tee:
    """Keeps a stream (stdout/stderr) working as before and also writes every complete line to the rotating log,
    with a timestamp and without colour codes. A partial line is held until its newline arrives."""

    def __init__(self, stream, tag):
        self._stream = stream
        self._tag = tag
        self._pending = ""
        self._lock = threading.Lock()

    def write(self, data):
        written = self._stream.write(data)
        try:
            with self._lock:
                self._pending += data
                *lines, self._pending = self._pending.split("\n")
                if (
                    len(self._pending) > 8192
                ):  # no newline in sight (progress bars): write it out as a line
                    lines.append(self._pending)
                    self._pending = ""
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            for line in lines:
                line = _ANSI_RE.sub("", line).rstrip("\r")
                if line.strip():
                    _file_log.info("%s %s %s", stamp, self._tag, line)
        except Exception:  # kept on purpose (row 9): the last resort, printing must never fail because the log file did
            pass
        return written

    def flush(self):
        self._stream.flush()

    def isatty(self):
        return self._stream.isatty()

    def fileno(self):
        return self._stream.fileno()

    def __getattr__(self, name):
        return getattr(self._stream, name)


INFO_LOGGERS = (
    "assistant.whatsapp",
    "assistant.claude_restart",
    "assistant.flush",
    "assistant.tools",  # each of your own tools loaded (util.personal.load_tools)
)  # loggers whose info lines are kept: the log would otherwise hold only warnings


def _worth_keeping(record):
    """False for Windows' "the other side hung up" (error 10054) as asyncio reports it when the page
    drops a film or a link: hundreds of these buried real faults. Every other fault stays."""
    fault = record.exc_info[1] if record.exc_info else None
    hung_up = isinstance(fault, ConnectionResetError) and getattr(fault, "winerror", 0) == 10054
    return not (hung_up and "_call_connection_lost" in record.getMessage())


def raise_info_loggers():
    """Keep the info lines of INFO_LOGGERS (WhatsApp: incoming, delivered, translated, voice note). The log reads them
    for the lines around "Session replaced"; every other logger stays at warnings and errors."""
    for name in INFO_LOGGERS:
        logging.getLogger(name).setLevel(logging.INFO)


def install():
    """Mirror stdout/stderr to the rotating log and route warnings to stderr (so they land in the same file).

    Settings are first read here; what that read prints (a tool that differs from the program's own, a
    setting it could not use) is held and written out once the log is in place, so it lands there too."""
    import contextlib
    import io

    held_out, held_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(held_out), contextlib.redirect_stderr(held_err):
        from settings import ASSISTANT_LOG as server_log_path
    log_dir = os.path.dirname(server_log_path)
    os.makedirs(log_dir, exist_ok=True)
    logging.raiseExceptions = (
        False  # a failed log write must never print into the stream that feeds the log
    )
    handler = RotatingFileHandler(
        server_log_path, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(message)s"))
    _file_log.addHandler(handler)
    for stream in (sys.stdout, sys.stderr):
        try:
            # A console that cannot show a character (cp1252 and a task written in Arabic or with an emoji) prints "?"
            # in its place instead of raising out of print(), which used to turn a saved task into a 500.
            stream.reconfigure(errors="replace")
        except (
            AttributeError,
            ValueError,
            OSError,
        ):  # a stream with no reconfigure(), or one already closed
            pass
    sys.stdout = _Tee(sys.stdout, "O")
    sys.stderr = _Tee(sys.stderr, "E")
    # Warnings from logging.getLogger("assistant...") print to stderr, so they land in the same file with a level and a timestamp.
    logging.basicConfig(
        level=logging.WARNING, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s"
    )
    raise_info_loggers()
    logging.getLogger("asyncio").addFilter(_worth_keeping)  # the same function is added only once
    sys.stdout.write(held_out.getvalue())
    sys.stderr.write(held_err.getvalue())
