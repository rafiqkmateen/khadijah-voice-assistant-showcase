"""The one place that starts the Network Doctor tool, for a check, a fix or the device list.

It imports none of the other Network Doctor files. They call `network_doctor_tool.run_tool` by
its full name each time, so a stand-in put here covers all three."""

import subprocess

TIMEOUT_SECONDS = 120  # a check takes about 35 seconds, a device look well under a minute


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
