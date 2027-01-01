r"""Watch her and write down what is going on when she stops by herself (CL-096).

She stopped with no shutdown line in her log on 2026-11-02, 2026-11-10 and 2026-11-11. This watcher
asks whether her port answers every few seconds. While she is up it keeps a picture of her: her
program number, when she started, and the chain of programs that started her (for example the
console window she runs in). When she stops answering it writes one line to logs\her_stops.log
with that picture, which of those programs still exist, the last lines of her own log, Windows
events around the time, the programs that started in the last minutes, and whether the internet
answers. When she answers again it writes how long she was down.

Read-only: it never stops, starts or changes anything. It only writes its own log. Standard
library only.

Run:  pythonw scripts\python\watch_her.py        (background, no window)
      .venv\Scripts\python.exe scripts\python\watch_her.py --once    (print one picture and exit)
"""

import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "logs" / "her_stops.log"
HER_LOG = ROOT / "logs" / "assistant_server.log"
PORT = 8340
EVERY = 5  # seconds between looks
HEALTH_EVERY = 12  # a full health call once a minute; other looks only test the port
FAIL_AFTER = 2  # missed looks in a row before it counts as a stop
REFRESH_EVERY = 300  # seconds between fresh pictures while she is up
NO_WINDOW = 0x08000000

CHAIN_SCRIPT = (
    "$ErrorActionPreference='SilentlyContinue'; $p=%PID%; $o=@(); "
    "for($i=0;$i -lt 8 -and $p;$i++){ "
    '$x=Get-CimInstance Win32_Process -Filter "ProcessId=$p"; if(-not $x){break}; '
    "$c=[string]$x.CommandLine; if($c.Length -gt 200){$c=$c.Substring(0,200)}; "
    "$o+=[pscustomobject]@{pid=[int]$x.ProcessId;name=[string]$x.Name;"
    "parent=[int]$x.ParentProcessId;started=$x.CreationDate.ToString('s');cmd=$c}; "
    "$p=$x.ParentProcessId }; ConvertTo-Json -InputObject @($o) -Compress"
)
ALIVE_SCRIPT = (
    "$ErrorActionPreference='SilentlyContinue'; $r=@{}; "
    "foreach($i in %PIDS%){ $r[[string]$i]=[bool](Get-Process -Id $i) }; "
    "ConvertTo-Json -InputObject $r -Compress"
)
EVENTS_SCRIPT = (
    "$ErrorActionPreference='SilentlyContinue'; $s=(Get-Date).AddSeconds(-%BACK%); $o=@(); "
    "foreach($q in @("
    "@{LogName='Application';Level=1,2,3;StartTime=$s},"
    "@{LogName='Application';ProviderName='Microsoft-Windows-RestartManager';StartTime=$s},"
    "@{LogName='System';ProviderName='Microsoft-Windows-Kernel-Power','User32',"
    "'Microsoft-Windows-Kernel-General';StartTime=$s},"
    "@{LogName='Microsoft-Windows-CodeIntegrity/Operational';StartTime=$s})){ "
    "$o+=@(Get-WinEvent -FilterHashtable $q -MaxEvents 12 | ForEach-Object { "
    '$m=([string]$_.Message -split "`n")[0]; if($m.Length -gt 160){$m=$m.Substring(0,160)}; '
    "[pscustomobject]@{t=$_.TimeCreated.ToString('s');log=$_.LogName;id=$_.Id;"
    "from=$_.ProviderName;msg=$m} }) }; ConvertTo-Json -InputObject @($o) -Compress"
)
NEW_SCRIPT = (
    "$ErrorActionPreference='SilentlyContinue'; $s=(Get-Date).AddSeconds(-%BACK%); "
    "$o=@(Get-CimInstance Win32_Process | Where-Object { $_.CreationDate -gt $s } | "
    "ForEach-Object { $c=[string]$_.CommandLine; if($c.Length -gt 160){$c=$c.Substring(0,160)}; "
    "[pscustomobject]@{started=$_.CreationDate.ToString('s');pid=[int]$_.ProcessId;"
    "name=[string]$_.Name;parent=[int]$_.ParentProcessId;cmd=$c} }); "
    "ConvertTo-Json -InputObject @($o) -Compress"
)


def listener_pid(netstat_text, port):
    """Return the program number listening on this port from `netstat -ano` text, or None."""
    for line in netstat_text.splitlines():
        parts = line.split()
        # A listener has no far end. The state word is in Windows' language, and may be two words.
        if len(parts) < 5 or parts[0] != "TCP" or parts[2] not in ("0.0.0.0:0", "[::]:0"):
            continue
        if parts[1].rsplit(":", 1)[-1] == str(port):
            return int(parts[-1])
    return None


def tail_lines(path, count, block=65536):
    """Return the last lines of a file, reading only its end; an empty list if it is missing."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            data = b""
            while size > 0 and data.count(b"\n") <= count:
                step = min(block, size)
                size -= step
                handle.seek(size)
                data = handle.read(step) + data
    except OSError:
        return []
    return data.decode("utf-8", errors="replace").splitlines()[-count:]


def line_writer(path):
    """Return a function that appends one record as one JSON line and forces it to disk."""
    path = Path(path)

    def write(record):
        record = {"time": datetime.now().isoformat(timespec="seconds"), **record}
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()

    return write


def _powershell(script, timeout=25):
    """Run a read-only PowerShell query and return what it printed as data, or None."""
    try:
        done = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            creationflags=NO_WINDOW,
            check=False,
        )
        return json.loads(done.stdout) if done.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def snapshot():
    """Take a picture of her while she is up: her program number and what started her."""
    try:
        text = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=NO_WINDOW,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        text = ""
    pid = listener_pid(text, PORT)
    chain = _powershell(CHAIN_SCRIPT.replace("%PID%", str(pid))) if pid else None
    return {"pid": pid, "chain": chain or []}


def collect(since, snap):
    """Read what can be read after she stopped, as a record for the log."""
    back = int(time.time() - since) + 90
    pids = [item["pid"] for item in snap.get("chain", [])]
    alive = {}
    if pids:
        alive = _powershell(ALIVE_SCRIPT.replace("%PIDS%", "@(" + ",".join(map(str, pids)) + ")"))
    try:
        stamp = datetime.fromtimestamp(HER_LOG.stat().st_mtime).isoformat(timespec="seconds")
    except OSError:
        stamp = None
    try:
        socket.getaddrinfo("example.com", 443)
        internet = "names resolve"
    except OSError as error:
        internet = f"names do not resolve ({error})"
    return {
        "chain_alive": alive,
        "her_log_last_write": stamp,
        "her_log_tail": tail_lines(HER_LOG, 30),
        "windows_events": _powershell(EVENTS_SCRIPT.replace("%BACK%", str(back)), timeout=40),
        "programs_started_since": _powershell(NEW_SCRIPT.replace("%BACK%", str(back)), timeout=40),
        "internet": internet,
    }


class Watcher:
    """Look at her once per tick and decide what to write. Everything it touches is passed in."""

    def __init__(
        self,
        probe,
        snapshot,
        collect,
        write,
        clock,
        fail_after=FAIL_AFTER,
        refresh_every=REFRESH_EVERY,
    ):
        """Keep the pieces: a probe, a picture-taker, an evidence-reader, a writer and a clock."""
        self.probe, self.snapshot, self.collect = probe, snapshot, collect
        self.write, self.clock = write, clock
        self.fail_after, self.refresh_every = fail_after, refresh_every
        self.state = None  # None: not seen yet; True: up; False: stopped
        self.misses = 0
        self.last_good = None
        self.picture = {}
        self.picture_at = 0.0
        self.down_since = None

    def tick(self):
        """Look once and write a record if something changed."""
        now = self.clock()
        if self.probe():
            self._answered(now)
        else:
            self._missed(now)

    def _answered(self, now):
        previous = self.state
        self.misses = 0
        self.last_good = now
        self.state = True
        if previous is not True or now - self.picture_at >= self.refresh_every:
            self.picture, self.picture_at = self.snapshot(), now
        if previous is None:
            self.write({"kind": "watching", "snapshot": self.picture})
        elif previous is False:
            down = round(now - self.down_since)
            self.write({"kind": "back", "down_s": down, "snapshot": self.picture})
            self.down_since = None

    def _missed(self, now):
        self.misses += 1
        if self.misses < self.fail_after:
            return
        if self.state is None:
            self.state = False
            self.down_since = now
            self.write({"kind": "not running at start"})
        elif self.state is True:
            self.state = False
            self.down_since = now
            self.write(
                {
                    "kind": "stopped",
                    "last_answered": self.last_good,
                    "noticed": now,
                    "snapshot": self.picture,
                    "evidence": self.collect(self.last_good, self.picture),
                }
            )


def make_probe():
    """Return a probe: true when her port accepts a connection (health page each minute)."""
    counter = {"n": 0}

    def probe():
        counter["n"] += 1
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=3):
                pass
            if counter["n"] % HEALTH_EVERY == 0:
                url = f"http://127.0.0.1:{PORT}/api/health"
                with urllib.request.urlopen(url, timeout=5) as reply:
                    return reply.status == 200
            return True
        except (OSError, ValueError):
            return False

    return probe


def main(argv):
    """Run the watcher until it is stopped, or print one picture with --once."""
    parser = argparse.ArgumentParser(description="Write down what happens when she stops.")
    parser.add_argument("--once", action="store_true", help="print one picture of her and exit")
    args = parser.parse_args(argv)
    if args.once:
        print(json.dumps(snapshot(), indent=2))
        return 0
    watcher = Watcher(make_probe(), snapshot, collect, line_writer(LOG), time.time)
    while True:
        watcher.tick()
        time.sleep(EVERY)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
