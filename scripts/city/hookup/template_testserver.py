r"""Private look server for the personal assistant template, with a plain settings file.

Same as testserver.py (her security, pages, static files and city routes; no socket, nothing that
writes her data), but every setting comes from the file named here: the program's data folder is a
new scratch folder holding a copy of it, with the media folder named here as its
"home_media_live_dir". There is no personal folder and the key store is an empty one, so his own
settings, clips, tools and keys are never read; the server stops if any of that is not so.
Run from the project folder with her .venv:
    .venv\Scripts\python.exe scripts\city\hookup\template_testserver.py --config FILE --media DIR
        [--port 8399]
Never 8340: that is her own server.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def scratch_data(config, media):
    """Copy the plain settings into a new scratch data folder that names the media folder."""
    with open(config, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg["home_media_live_dir"] = os.path.abspath(media)
    folder = tempfile.mkdtemp(prefix="template-look-")
    with open(os.path.join(folder, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    return folder


def same(one, other):
    """Return True when two paths name the same place."""
    return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


def main():
    """Parse the options, point every setting at the scratch folder, and serve."""
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--config", required=True, help=r"a plain config.json (not his data\config.json)"
    )
    ap.add_argument("--media", required=True, help="the media folder (may be empty or missing)")
    ap.add_argument("--port", type=int, default=8399)
    args = ap.parse_args()
    if args.port == 8340:
        sys.exit("8340 is her own server; use a private port such as 8399.")

    from util import personal  # only the paths: it reads no settings as it loads

    if same(args.config, personal.settings_path(str(ROOT))):
        sys.exit("That is the real settings file; name a plain one.")
    folder = scratch_data(args.config, args.media)
    # set before any other part of the program is loaded: they read these as they load
    os.environ[personal.ENV_DATA_DIR] = folder
    os.environ[personal.ENV_PERSONAL_DIR] = ""  # none, so no tools folder either
    os.environ["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"

    import settings
    from util import config_loader

    plain = os.path.join(folder, "config.json")
    if not (same(personal.settings_path(str(ROOT)), plain)
            and same(config_loader.CONFIG_PATH, plain)
            and same(settings.DATA_DIR, folder)
            and same(settings.HOME_MEDIA_DIR, args.media)
            and not personal.tools_folder(str(ROOT))):
        sys.exit("The settings do not all come from the scratch folder: not started.")
    import uvicorn
    from fastapi import FastAPI

    from routes import city, pages
    from routes.security import install_security

    # not init_runtime(): it makes the AI clients, which need a real key, and the page uses none
    settings.load()
    app = FastAPI()
    install_security(app)
    app.include_router(pages.router)
    app.include_router(city.router)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
