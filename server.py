"""
Assistant V2 — Voice AI Server
Launcher. The application lives in app.py (create_app) and the modules it wires together; see Guide section 2.
Start with: py -3.12 server.py
"""

import argparse
import logging
import os
import signal

from util import logging_setup

# After Ctrl+C or Ctrl+Break: how long an open request may still take. Without a limit one clip that
# the page has stopped reading holds her open for good. File work that a request began runs in a
# thread and is still waited for, to its end: see main().
STOP_WAIT_SECONDS = 10


def read_flags(argv=None):
    """Turn --data-dir, --port and --test-key-prefix into the run-mode overrides (util.run_mode).

    Called before anything reads settings. With none of them, nothing changes.
    """
    parser = argparse.ArgumentParser(description="Khadijah server")
    parser.add_argument("--data-dir", help="absolute folder for the settings file, notes and other data")
    parser.add_argument("--port", help="the server's port (her helper ports follow as port+1 to port+4)")
    parser.add_argument("--test-key-prefix", help="test mode: prefix for every credential-store name")
    args, _unused = parser.parse_known_args(argv)
    if args.data_dir is not None:
        os.environ["KHADIJAH_DATA_DIR"] = args.data_dir
    if args.port is not None:
        os.environ["KHADIJAH_PORT"] = args.port
    if args.test_key_prefix is not None:
        os.environ["KHADIJAH_TEST_MODE"] = "1"
        os.environ["KHADIJAH_TEST_KEY_PREFIX"] = args.test_key_prefix


def main():
    read_flags()
    logging_setup.install()  # first, so everything printed from here on lands in logs\assistant_server.log
    import uvicorn
    from app import create_app
    import features
    from settings import SERVER_PORT

    class _QuietPolling(logging.Filter):
        """Drops uvicorn access-log lines for routine background polls (08-OCT-26, the
        owner's call - the terminal was filling up with these every few seconds). Real requests,
        commands, and errors still log normally; only this high-frequency, low-value
        poll is silenced."""

        _quiet = (
            '"GET /api/hud/machine ',  # the HUD readout asks every 5 s while the page is open (09-OCT-26)
        )

        def filter(self, record):
            msg = record.getMessage()
            return not any(q in msg for q in self._quiet)

    logging.getLogger("uvicorn.access").addFilter(_QuietPolling())

    print("=" * 50, flush=True)
    print(f"  {features.assistant_name()} V2 Server", flush=True)  # settings.load() has not run yet here
    print(f"  http://localhost:{SERVER_PORT}", flush=True)
    print("=" * 50, flush=True)
    try:
        app = create_app()
    except RuntimeError as e:  # setup not finished (no key, no or broken config.json): plain words, no traceback
        print(f"Setup is not finished: {e}", flush=True)
        raise SystemExit(1)
    if hasattr(signal, "SIGBREAK"):
        # Ctrl+Break then ends her as Ctrl+C does. Windows' own way ends her at once and would cut off
        # a thread that is still moving or deleting files.
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    # 127.0.0.1 is this PC only: nothing else on the Wi-Fi can reach it
    uvicorn.run(
        app, host="127.0.0.1", port=SERVER_PORT, timeout_graceful_shutdown=STOP_WAIT_SECONDS
    )


if __name__ == "__main__":
    main()
