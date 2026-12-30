"""Finding and stopping Windows processes.

They are found by listening port, by program file, by parent, by console-window command line. Of
one process the browser profile on its command line can be asked.
"""

import asyncio
import contextlib
import logging
import os
import re
import subprocess
import threading

from util.logutil import warn_once
from util.psutil_opt import psutil

log = logging.getLogger("assistant.processes")

# Set by STOP and RESTART (services/killswitch.py) before they end anything. Their children are ended on purpose then, so the
# face, speech and WhatsApp watchdogs stay quiet instead of printing "restarting in N s" for a program that was stopped.
shutting_down = threading.Event()
NOBODY = ("0.0.0.0:0", "[::]:0")  # netstat's other end of a port that only listens
# Chrome takes any of the three marks in front of an argument's name, and any capitals
PROFILE_ARGUMENT = re.compile(r"(?:--|-|/)user-data-dir(?:=(.*))?", re.IGNORECASE | re.DOTALL)


def listening_pids(port):
    """Return the ids of the processes with a TCP socket listening on `port`, at any address."""
    return {pid for _, pid in _listeners(port)}


def listeners_for(host, port):
    """Return the processes listening on `port` as two sets: those at address `host`, the others.

    One that listens on every address (0.0.0.0) is among the others. Both come from one look.
    """
    lines = _listeners(port)
    there = {pid for near, pid in lines if near == host}
    return there, {pid for _, pid in lines} - there


def _listeners(port):
    """Return an (address, process id) for each TCP socket that listens on `port`.

    psutil first: no text parsing, so a Spanish Windows works. netstat is only the fallback, and
    it is matched by its all-zero foreign address, not by the word LISTENING (finding 37).
    """
    if psutil is not None:
        try:
            return [
                (c.laddr.ip, c.pid)
                for c in psutil.net_connections(kind="tcp")
                if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port and c.pid
            ]
        except (psutil.Error, OSError) as e:
            warn_once(log, "listing listening ports with psutil", e)
    end = ":%d" % port
    return [(near.removesuffix(end), pid) for near, far, pid in _netstat()
            if near.endswith(end) and far in NOBODY]


def connected_pids(port):
    """Return the ids of the processes with an established connection to or from `port`.

    Both ends of a connection on this laptop count. A port that only listens gives none. psutil
    first; netstat's words are in Windows' own language, so there every line that has another end
    and a process counts.
    """
    if psutil is not None:
        try:
            return {
                line.pid
                for line in psutil.net_connections(kind="tcp")
                if line.status == psutil.CONN_ESTABLISHED and line.pid
                and port in (line.laddr.port, line.raddr.port)
            }
        except (psutil.Error, OSError) as e:
            warn_once(log, "listing connections with psutil", e)
    end = ":%d" % port
    return {
        pid for near, far, pid in _netstat()
        if pid and far not in NOBODY and (near.endswith(end) or far.endswith(end))
    }


def _netstat():
    """Return netstat's TCP lines as (this end, the other end, process id); none if it fails."""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                             timeout=20).stdout
    except (OSError, subprocess.SubprocessError) as e:
        warn_once(log, "netstat port query", e)
        return []
    lines = [line.split() for line in out.splitlines()]
    return [(p[1], p[2], int(p[4])) for p in lines
            if len(p) >= 5 and p[0].upper() == "TCP" and p[4].isdigit()]


def running(pids, program):
    """Return those of `pids` whose program file is `program`, capitals or not.

    A process that has gone, or that cannot be read, is left out.
    """
    if psutil is None:
        return set(pids) & ps_pids(
            "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq '%s' } | "
            "ForEach-Object { $_.ProcessId }" % program.replace("'", "''")
        )
    wanted, found = os.path.normcase(program), set()
    for pid in pids:
        with contextlib.suppress(psutil.Error, OSError):
            if os.path.normcase(psutil.Process(pid).exe()) == wanted:
                found.add(pid)
    return found


def profile_folder(pid):
    """Return the browser profile folder on a process's command line (--user-data-dir).

    "" when the line can be read and names none. None when it cannot be read: the process has
    gone, Windows refuses or gives an empty line, or there is no psutil. PowerShell is not asked
    in its place: that may take longer than a read waits.
    """
    if psutil is None:
        return None
    try:
        line = psutil.Process(pid).cmdline()
    except (psutil.Error, OSError):
        return None
    if not line:
        return None
    given = [found[1] or "" for found in map(PROFILE_ARGUMENT.fullmatch, line[1:]) if found]
    return given[-1].strip('" ') if given else ""  # of several, Chrome uses the last


def ps_pids(script):
    """PIDs printed by a short PowerShell query; an empty set if it fails."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError) as e:
        warn_once(log, "PowerShell process query", e)
        return set()
    return {int(x) for x in out.split() if x.isdigit()}


def child_pids(parent):
    """Processes started directly by `parent` (for this server: the WhatsApp bridge, Playwright, market script)."""
    return ps_pids(
        "Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq %d } | "
        "ForEach-Object { $_.ProcessId }" % parent
    )


def window_pids(pattern):
    """cmd.exe processes whose command line matches the pattern. Other terminals are never matched."""
    return ps_pids(
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'cmd.exe' -and "
        "$_.CommandLine -match '%s' } | ForEach-Object { $_.ProcessId }" % pattern.replace("'", "''")
    )


def kill_tree(pid):
    """Ends `pid` and its children. A failure is logged, not raised: the master off switch must go on to the next process."""
    if pid and pid > 4:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e:
            warn_once(log, "taskkill", e)


async def stop_tree(proc, kill):
    """End `proc` and its children with `kill`, then wait up to 3 s until it has gone.

    The whole tree, because terminate() on Windows ends only the one process. Nothing happens
    when it was never started or has already ended.
    """
    if proc and proc.poll() is None:
        await asyncio.to_thread(kill, proc.pid)
        for _ in range(30):
            if proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
