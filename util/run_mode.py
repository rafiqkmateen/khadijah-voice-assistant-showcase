r"""Test isolation: where a run's data lives, which ports it uses, which key store it reads.

Separation plan step 3b. With none of the overrides set, nothing changes: her own `data` folder,
port 8340 and her four helper ports, the credential store named "Khadijah".

  KHADIJAH_DATA_DIR         an absolute folder that holds the settings file, notes and every file
                            under settings.DATA_DIR (command line: server.py --data-dir)
  KHADIJAH_PORT             the server's port; her helper ports follow as port+1 .. port+4
                            (command line: server.py --port). Her own five ports are refused
  KHADIJAH_TEST_MODE=1      test mode: every credential-store name gets KHADIJAH_TEST_KEY_PREFIX
                            in front, and test mode with no prefix stops the run (RunModeError);
                            it never falls back to the real store

An override that cannot be used stops the run with RunModeError; nothing is created or guessed.
Standard library only.
"""

import os

ENV_DATA_DIR = "KHADIJAH_DATA_DIR"
ENV_PORT = "KHADIJAH_PORT"
ENV_TEST_MODE = "KHADIJAH_TEST_MODE"
ENV_KEY_PREFIX = "KHADIJAH_TEST_KEY_PREFIX"

HER_PORTS = frozenset({8340, 3101, 3102, 3104, 9322})
# her helper ports follow the server's port by these steps
_HELPER_STEPS = {3101: 1, 3102: 2, 9322: 3, 3104: 4}
_INSTALL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class RunModeError(RuntimeError):
    """An override cannot be used: stop rather than run against the wrong place."""


def test_mode():
    """Return True when the run is a test run (KHADIJAH_TEST_MODE=1)."""
    return os.environ.get(ENV_TEST_MODE, "") == "1"


def _is_install(folder):
    return os.path.normcase(os.path.abspath(str(folder))) == os.path.normcase(_INSTALL)


def data_dir(folder, default=None):
    """Return the data folder of the install in `folder`: the override for this install, else `default`."""
    raw = os.environ.get(ENV_DATA_DIR)
    if raw is not None and _is_install(folder):
        raw = raw.strip()
        if not raw or not os.path.isabs(raw):
            raise RunModeError(f'{ENV_DATA_DIR} must be an absolute folder, got "{raw}"')
        return os.path.normpath(raw)
    return default if default is not None else os.path.join(os.path.abspath(str(folder)), "data")


def _port_override():
    raw = os.environ.get(ENV_PORT)
    if raw is None:
        return None
    try:
        port = int(raw.strip())
    except ValueError:
        raise RunModeError(f'{ENV_PORT} must be a number, got "{raw}"') from None
    span = {port + step for step in _HELPER_STEPS.values()} | {port}
    if port < 1024 or max(span) > 65535 or span & HER_PORTS:
        raise RunModeError(f"{ENV_PORT}={port} is not allowed: below 1024, above 65530, or on her own ports")
    return port


def server_port(default):
    """Return the server's port: the override, else `default`."""
    return _port_override() or default


def helper_port(default):
    """Return a helper port (WhatsApp, voice, hidden browser, face): server port plus its step, else `default`."""
    port = _port_override()
    return default if port is None else port + _HELPER_STEPS[default]


def key_service(name):
    """Return the credential-store name to use for `name` ("Khadijah"): prefixed in test mode, which needs a prefix."""
    if not test_mode():
        return name
    prefix = os.environ.get(ENV_KEY_PREFIX, "").strip()
    if not prefix:
        raise RunModeError(f"test mode needs {ENV_KEY_PREFIX}: it never uses the real key store")
    return prefix + name

