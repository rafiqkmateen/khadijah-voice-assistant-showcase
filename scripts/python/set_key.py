r"""Type a key once and keep it in the Windows credential store (decision D4).

Usage: .venv\Scripts\python.exe scripts\python\set_key.py anthropic_api_key
       .venv\Scripts\python.exe scripts\python\set_key.py --calendar-file <the Google key file>

The key is asked for at a hidden prompt. It is never printed, never written to a file and never
taken from the command line. Names: see SECRET_KEYS and SECRET_LISTS in util/config_loader.py.
A list name (google_calendar_urls, broker_keys) takes all its entries on one line,
with a comma or space between.

--calendar-file reads the calendar's Google key file once, checks it is a service-account key,
asks Google to accept it, and only then keeps it in the credential store (in pieces, because it
is too long for one entry). The file itself is not changed, moved or deleted.

Exit codes: 0 saved, 1 nothing was typed, 2 no such name, 3 Google refused the key file, 4 the file
is not a service-account key, 5 the typed line does not fit the credential store, 6 the key
could not be put in the credential store, 7 the credential store refused it and what was saved
before is lost, or may be, or only a part of what was typed was kept: give it again. After 1 to 6
nothing was saved and nothing was changed.
"""
import getpass
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from util import config_loader, list_pieces, personal  # noqa: E402

CALENDAR_KEY_NAME = "google_service_account"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"


def ask_google(info):
    """Ask Google to sign the key in. Raises when Google, the package or the network says no."""
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_info(info, scopes=[CALENDAR_SCOPE])
    creds.refresh(Request())


def read_calendar_key(path):
    """Return the key file as a dict, or None if it is missing or not a service-account key."""
    try:
        info = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or info.get("type") != "service_account":
        return None
    if not info.get("client_email") or not info.get("private_key"):
        return None
    return info


def say_not_followed(exc):
    """Say why the personal folder cannot be followed (nothing was asked of the store): 6."""
    print(f"Not possible: {exc}. Nothing was changed.")
    return 6


def store_calendar_key(path, check=ask_google):
    """Read, test and store the calendar key: 0 saved, 3, 4, 6 or 7 as in the list at the top."""
    info = read_calendar_key(path)
    if info is None:
        print("That file is missing or is not a Google service-account key. Nothing was saved.")
        return 4
    try:
        check(info)
    except Exception as exc:  # only the type name is shown: Google's text could carry details
        print(f"Google did not accept the key ({exc.__class__.__name__}). Nothing was saved.")
        return 3
    try:
        config_loader.store_big_secret(CALENDAR_KEY_NAME, json.dumps(info))
    except personal.PersonalError as exc:
        return say_not_followed(exc)
    except list_pieces.EarlierLineLostError as exc:  # its words never hold the key
        print(f"Not saved: {exc}. Run this command again.")
        return 7
    except Exception as exc:  # Windows raises its own kind; the store is as it was before
        print(f"The Windows credential store refused the key ({exc.__class__.__name__}).")
        print("A calendar key saved before is still whole. Run this command again.")
        return 7
    print("Google accepted the key. Saved it in the Windows credential store.")
    print(f"Now share your calendar with {info['client_email']}")
    print("and choose 'Make changes to events'.")
    return 0


def store_typed_key(name, ask):
    """Ask for one key and store it: 0 saved, 1, 5, 6 or 7 as in the list at the top."""
    value = ask(f"Type the {name} (nothing shows as you type): ").strip()
    if not value:
        print("Nothing was typed, so nothing was saved.")
        return 1
    try:
        config_loader.store_secret(name, value)
    except ValueError as exc:  # the loader's own words, which never hold what was typed
        print(f"Not possible: {exc}. Nothing was saved.")
        return 5
    except personal.PersonalError as exc:
        return say_not_followed(exc)
    except list_pieces.EarlierLineLostError as exc:  # its words never hold what was typed either
        print(f"Not possible: {exc}.")
        return 7
    except Exception as exc:  # Windows raises its own kind; its text could carry details
        print(f"{name} could not be put in the Windows credential store "
              f"({exc.__class__.__name__}). Nothing was changed.")
        return 6
    print(f"Saved {name} in the Windows credential store.")
    return 0


def main(argv, ask=getpass.getpass, check=ask_google):
    """Store one key and return the exit code: the list is at the top."""
    if len(argv) == 2 and argv[0] == "--calendar-file":
        return store_calendar_key(argv[1], check)
    names = config_loader.SECRET_KEYS + config_loader.SECRET_LISTS
    if len(argv) != 1 or argv[0] not in names:
        print("Name one key: " + ", ".join(names))
        print("Or the calendar's Google key file: --calendar-file <the file>")
        return 2
    return store_typed_key(argv[0], ask)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
