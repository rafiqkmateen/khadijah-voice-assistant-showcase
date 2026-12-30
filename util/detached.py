"""Open a web address or start a program for the person, outside the server's process tree.

Stop, Restart and a second start end the server and every process below it (start-assistant.bat
runs taskkill /T; services/killswitch.py ends the server's children). So what the assistant opens
for the person (their browser, the WhatsApp pairing page, another app) is started by a short-lived
Python in between that exits at once: the program then has no living parent in the server's tree,
and Stop, Restart and a second start leave it open (R-INS-79). The assistant's own helpers (the
WhatsApp bridge, the voice server, the search browser) never use this: they stay children, so
Stop still ends them.

Everything goes as an argument list, never through a shell, so a web address keeps its & and %.
The caller waits for the go-between's exit code: a program that could not be started still
raises, and a browser that could not be opened is still reported.
"""

import subprocess
import sys

WAIT_S = 30  # seconds the go-between gets to start the program
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# The go-between's code for a program: argv[1:] is the program and its arguments. Exit 0 when
# it was started, 2 when Windows could not start it.
_START_CODE = (
    "import subprocess, sys\n"
    "try:\n"
    "    subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,\n"
    "                     stderr=subprocess.DEVNULL)\n"
    "except OSError:\n"
    "    sys.exit(2)\n"
)
# The go-between's code for a web address (argv[1]): exit 1 when webbrowser.open says no
# browser could be started (it returns False, it does not raise).
_URL_CODE = "import sys, webbrowser\nsys.exit(0 if webbrowser.open(sys.argv[1]) else 1)\n"


def _go_between(code, args):
    """Run code in a short-lived Python with args; return its exit code once it has ended."""
    done = subprocess.run(
        [sys.executable, "-I", "-c", code, *args], stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW,
        timeout=WAIT_S, check=False)
    return done.returncode


def start(args):
    """Start a program (an argument list) outside the server's tree.

    Raises OSError when it could not be started (not found, refused, or no answer in time).
    """
    try:
        code = _go_between(_START_CODE, [str(a) for a in args])
    except subprocess.TimeoutExpired as e:
        raise OSError("the program did not start in time") from e
    if code != 0:
        raise OSError(f"the program could not be started (code {code})")


def open_url(url):
    """Open a web address in the person's default browser outside the server's tree.

    True when a browser was started; False when none could be (as webbrowser.open says).
    """
    try:
        return _go_between(_URL_CODE, [str(url)]) == 0
    except (OSError, subprocess.SubprocessError):
        return False
