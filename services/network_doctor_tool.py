"""The one place that starts the Network Doctor tool, for a check, a fix or the device list.

It imports none of the other Network Doctor files. They call `network_doctor_tool.run_tool` by
its full name each time, so a stand-in put here covers all three."""

import subprocess

TIMEOUT_SECONDS = 120  # a check takes about 35 seconds, a device look well under a minute

# Windows refuses to start the program: 4551 is Smart App Control or another application control policy, 1260 is a
# group policy. Trying again never helps, so the card says what happened instead of "try again" (the owner, 17-NOV-26).
WINDOWS_BLOCKED = {4551, 1260}
BLOCKED_NOTE = (
    "Windows blocked Network Doctor's program file, so the check did not run. "
    "Windows refuses programs it does not recognize, and this one is free and not signed. "
    "To use it, turn Smart App Control off in Windows Security. "
    "Trying again will not help."
)


def was_blocked(error):
    """True when this failure to start the tool was Windows refusing the program."""
    return getattr(error, "winerror", None) in WINDOWS_BLOCKED


def run_tool(tool, args, timeout=TIMEOUT_SECONDS):
    """Run the tool with a list of arguments (no shell); give its exit code and what it printed.

    It is stopped after `timeout` seconds: a fix names its own, longer limit."""
    done = subprocess.run(
        [tool, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",  # damaged bytes still come back as text, never as None
        check=False,
    )
    return done.returncode, done.stdout
