r"""Private look server for The City hookup.

Her security, pages, static files and city routes on port 8399 (or --port N).

No socket, no background loops, nothing that writes her data.
It asks no AI: a made-up key, in this process only, meets the app's start-up check, and the
real key store is never read.
Run from the project folder with her .venv:
    .venv\Scripts\python.exe scripts\city\hookup\testserver.py
"""

import os
import sys
from pathlib import Path

os.environ["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"  # never his real key store
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402

from routes import city, pages  # noqa: E402
from routes.security import install_security  # noqa: E402
from util.config_loader import load_config  # noqa: E402
from util.runtime import init_runtime, rt  # noqa: E402


def make():
    """Build the private app."""
    load_config()["gemini_api_key"] = "made-up-key-for-the-look-server"  # in this process only
    init_runtime()
    rt.gemini = None  # the made-up key can never be used: no AI is left to call
    app = FastAPI()
    install_security(app)
    app.include_router(pages.router)
    app.include_router(city.router)
    return app


if __name__ == "__main__":
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8399
    uvicorn.run(make(), host="127.0.0.1", port=port, log_level="warning")
