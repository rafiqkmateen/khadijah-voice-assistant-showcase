r"""Shutdown notice for this laptop (R-SDN-01 to R-SDN-09, CL-341).

At sign-in a scheduled task runs this script with windowless, isolated Python. It reads the
Windows System log for event 6008 (an unexpected shutdown) and, for each shutdown not yet told,
shows one Windows notification that stays until dismissed: when the laptop stopped, asleep or
awake, charger or battery, blue screen, power button held ("not known" where Windows recorded
nothing). It also leaves the notice in data\shutdown-notice.json, which only this script writes,
for the assistant to send by WhatsApp at her next start (services\shutdown_send.py, which writes
only data\shutdown-sent.json). Standard library only; it needs nothing of the assistant.

Run:  pythonw -I scripts\python\shutdown_notice.py run        (what the sign-in task runs)
      python scripts\python\shutdown_notice.py dry-run         (print the text; shows and
                                                                 writes nothing)
      python scripts\python\shutdown_notice.py install         (adds both sign-in tasks and
                                                                 starts the health logger)
      python scripts\python\shutdown_notice.py uninstall       (takes both tasks off)
"""

import base64
import csv
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
STATE_FILE = ROOT / "data" / "shutdown-notice.json"
SENT_NAME = "shutdown-sent.json"  # the assistant's file beside the state file; read here only
LOG_DIR = ROOT / "logs"
LOGGER_SCRIPT = ROOT / "scripts" / "python" / "heartbeat_logger.py"
NOTICE_TASK = "Khadijah shutdown notice"
LOGGER_TASK = "Khadijah health logger"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
NOT_KNOWN = "not known"
TITLE = "Laptop stopped without warning"
FIRST_RUN_DAYS = 7
READ_DAYS = 31  # how far back the event log is read
MATCH_41 = timedelta(minutes=10)  # an event 41 belongs to a 6008 logged this close to it
LOG_ROW_NEAR = 120  # seconds: a health-log row this close to the stop gives charger or battery
KEEP_PENDING, KEEP_QUEUED, KEEP_TOLD = 20, 100, 500
# PowerShell's own app id: its notifications stay in the notification list after it exits.
APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
MARKS = re.compile("[‎‏‪-‮⁦-⁩]")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

PS_EVENTS = r"""
$ErrorActionPreference = 'Stop'
$since = (Get-Date).AddDays(-__DAYS__)
function Read-Log($filter) {
    try { @(Get-WinEvent -FilterHashtable $filter -ErrorAction Stop) }
    catch { if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { @() } else { throw } }
}
$out = New-Object System.Collections.ArrayList
$f = @{LogName = 'System'; ProviderName = 'EventLog'; Id = 6008; StartTime = $since}
foreach ($e in (Read-Log $f)) {
    $p = @($e.Properties | ForEach-Object {
        $v = $_.Value; if ($v -is [byte[]]) { , ([int[]]$v) } else { [string]$v } })
    $t = $e.TimeCreated.ToString('yyyy-MM-ddTHH:mm:sszzz')
    [void]$out.Add(@{id = 6008; time = $t; props = $p})
}
$f = @{LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-Power'; Id = 41;
       StartTime = $since}
foreach ($e in (Read-Log $f)) {
    $d = @{}
    foreach ($n in ([xml]$e.ToXml()).Event.EventData.Data) { $d[$n.Name] = [string]$n.'#text' }
    $t = $e.TimeCreated.ToString('yyyy-MM-ddTHH:mm:sszzz')
    [void]$out.Add(@{id = 41; time = $t; data = $d})
}
$json = ConvertTo-Json -InputObject @($out) -Depth 5 -Compress
[regex]::Replace($json, '[^\x00-\x7F]', { param($m) '\u{0:x4}' -f [int][char]$m.Value })
"""

PS_TOAST = (  # a type literal may not run over two lines, so these two are joined
    "$ErrorActionPreference = 'Stop'\n"
    "$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,"
    " ContentType = WindowsRuntime]\n"
    "$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument,"
    " ContentType = WindowsRuntime]\n") + r"""
$xml = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__XML__'))
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xml)
$app = '__APP__'
$manager = [Windows.UI.Notifications.ToastNotificationManager]
$notifier = $manager::CreateToastNotifier($app)
$setting = $null
try { $setting = $notifier.get_Setting() } catch { }  # "Element not found" before its first one
if ($null -ne $setting -and $setting -ne [Windows.UI.Notifications.NotificationSetting]::Enabled) {
    Write-Output "Windows notifications are off for it: $setting"; exit 2
}
$toast = [Windows.UI.Notifications.ToastNotification]::new($doc)
$toast.Tag = '__TAG__'
$toast.Group = 'shutdown'
$notifier.Show($toast)
Start-Sleep -Seconds 2
if (@($manager::History.GetHistory($app) | Where-Object { $_.Tag -eq '__TAG__' }).Count) { exit 0 }
Write-Output 'Windows did not keep the notification in the list'
exit 3
"""


# ---- reading the events ----------------------------------------------------------------


def _q(text):
    """Quote text for PowerShell in single quotes."""
    return "'" + str(text).replace("'", "''") + "'"


def _powershell(script, timeout):
    """Run PowerShell with no window; return the finished process."""
    script = "$ProgressPreference = 'SilentlyContinue'\n" + script  # no progress records
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-EncodedCommand", encoded],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=NO_WINDOW)


def read_events(days=READ_DAYS):
    """Return the 6008 and Kernel-Power 41 records of the last ``days`` days; raise on failure."""
    proc = _powershell(PS_EVENTS.replace("__DAYS__", str(int(days))), 120)
    if proc.returncode != 0:
        raise RuntimeError(f"the event log could not be read: {proc.stderr.strip()[:300]}")
    data = json.loads(proc.stdout.strip() or "[]")
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise RuntimeError("the event log read gave no list")
    return data


def _when(text):
    """Return the local time of an ISO time text, its offset dropped (None if unreadable)."""
    try:
        return datetime.fromisoformat(str(text)[:19])
    except ValueError:
        return None


def _key(text, logged):
    """Name a record by its logged time in UTC, so a new time zone does not rename it."""
    try:
        full = datetime.fromisoformat(str(text))
    except ValueError:
        full = logged
    if full.tzinfo is not None:
        full = full.astimezone(timezone.utc).replace(tzinfo=None)
    return full.isoformat(timespec="seconds")


def _systemtime(raw):
    """Return the time in the first SYSTEMTIME of the event's binary part, or None."""
    try:
        y, mo, _, d, h, mi, s, ms = struct.unpack("<8H", bytes(raw[:16]))
        when = datetime(y, mo, d, h, mi, s, ms * 1000)
    except (TypeError, ValueError, struct.error, OverflowError):
        return None
    return when if 2000 <= when.year <= 2100 else None


def _from_text(time_text, date_text):
    """Return the stop time from the event's own time and date text, whatever the locale."""
    time_text = MARKS.sub("", str(time_text)).strip()
    date_text = MARKS.sub("", str(date_text)).strip()
    nums = [int(n) for n in re.findall(r"\d+", date_text)]
    t = re.match(r"(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?\s*([AaPp])?", time_text)
    if len(nums) != 3 or not t:
        return None
    if len(re.findall(r"\d+", date_text)[0]) == 4:
        y, mo, d = nums
    elif "/" in date_text and nums[0] <= 12:
        mo, d, y = nums
    else:
        d, mo, y = nums
    h, mi, s = int(t.group(1)), int(t.group(2)), int(t.group(3) or 0)
    if t.group(4):
        h = h % 12 + (12 if t.group(4).lower() == "p" else 0)
    try:
        return datetime(y, mo, d, h, mi, s)
    except ValueError:
        return None


def stopped_at(props):
    """Return when the laptop stopped, from a 6008 event's properties, or None."""
    props = list(props or [])
    if len(props) > 7 and isinstance(props[7], (list, bytes, bytearray)):
        found = _systemtime(props[7])
        if found:
            return found
    return _from_text(props[0], props[1]) if len(props) >= 2 else None


def _flag(value):
    """Return True, False or None for an event value such as "true", "0" or "4"."""
    text = str(value).strip().lower() if value is not None else ""
    if text in ("true", "false"):
        return text == "true"
    try:
        return int(text) != 0
    except ValueError:
        return None


def facts(data):
    """Return asleep, blue screen and power button held from a Kernel-Power 41's data."""
    data = data or {}
    states = [_flag(data.get(k)) for k in ("ConnectedStandbyInProgress", "SleepInProgress")]
    if True in states:
        asleep = "asleep"
    elif False in states:
        asleep = "awake"
    else:
        asleep = NOT_KNOWN
    blue = _flag(data.get("BugcheckCode"))
    held = _flag(data.get("LongPowerButtonPressDetected"))
    return {"asleep": asleep,
            "blue_screen": NOT_KNOWN if blue is None else ("yes" if blue else "no"),
            "button_held": NOT_KNOWN if held is None else ("yes" if held else "no")}


def _shutdowns(records):
    """Return each 6008 as a dict (key, stop, exact, facts), oldest stop first."""
    kp = [(_when(r.get("time")), r.get("data")) for r in records
          if isinstance(r, dict) and r.get("id") == 41]
    found = []
    for r in records:
        if not isinstance(r, dict) or r.get("id") != 6008:
            continue
        logged = _when(r.get("time"))
        if logged is None:
            continue
        stop = stopped_at(r.get("props"))
        near = [(abs(t - logged), d) for t, d in kp
                if t is not None and abs(t - logged) <= MATCH_41 and (stop is None or t >= stop)]
        data = min(near, key=lambda pair: pair[0])[1] if near else None
        found.append({"key": _key(r.get("time"), logged), "stop": stop or logged,
                      "exact": stop is not None, "facts": facts(data)})
    return sorted(found, key=lambda s: s["stop"])


# ---- charger or battery -----------------------------------------------------------------


def _power_from_log(stop, log_dir):
    best = None
    days = {(stop - timedelta(seconds=LOG_ROW_NEAR)).date(),
            (stop + timedelta(seconds=LOG_ROW_NEAR)).date()}
    for day in days:
        path = Path(log_dir) / f"heartbeat_{day:%Y%m%d}.csv"
        try:
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        except (OSError, csv.Error, UnicodeDecodeError):
            continue
        for row in rows:
            try:
                t = datetime.strptime(row.get("time") or "", "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if row.get("event") == "START" or not 0 <= (stop - t).total_seconds() <= LOG_ROW_NEAR:
                continue
            if best is None or t > best[0]:
                best = (t, (row.get("ac") or "").strip())
    if best is None:
        return None
    return {"1": "charger", "0": "battery"}.get(best[1])


def _power_from_report(stop, xml):
    if not xml:
        return None
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    best = None
    for entry in root.iter():
        if not str(entry.tag).endswith("UsageEntry"):
            continue
        start = _when(entry.get("LocalTimestamp"))
        if start is None or start > stop:
            continue
        try:  # 100-nanosecond ticks; an entry that ended well before the stop says nothing
            if start + timedelta(seconds=int(entry.get("Duration")) / 1e7 + 600) < stop:
                continue
        except (TypeError, ValueError, OverflowError):
            pass
        if best is None or start > best[0]:
            best = (start, entry.get("Ac"))
    return {"1": "charger", "0": "battery"}.get(best[1]) if best else None


def battery_report():
    """Return Windows' battery report as XML bytes (None if it gave none)."""
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "battery.xml"
        subprocess.run(["powercfg", "/batteryreport", "/xml", "/output", str(out)],
                       capture_output=True, timeout=60, creationflags=NO_WINDOW)
        return out.read_bytes() if out.is_file() else None


def power_at(stop, log_dir, report):
    """Charger, battery or not known at ``stop``: the health log first, then the report."""
    found = _power_from_log(stop, log_dir)
    if found:
        return found
    try:
        return _power_from_report(stop, report()) or NOT_KNOWN
    except Exception:  # boundary: a failed report only means "not known"
        return NOT_KNOWN


# ---- the notice -------------------------------------------------------------------------


def notice_text(stop, facts_, power, others=0, exact=True):
    """Return the notice: a first line with the time, a second with the facts."""
    when = f"{DAYS[stop.weekday()]} {stop.day} {MONTHS[stop.month - 1]} {stop.year}"
    first = (f"The laptop stopped without warning at {stop:%H:%M} on {when}." if exact else
             f"The laptop stopped without warning before {stop:%H:%M} on {when}.")
    if others:
        first += (f" It also stopped {others} other time{'s' if others > 1 else ''}"
                  " since the last notice.")
    asleep = {"asleep": "It was asleep.", "awake": "It was awake."}.get(
        facts_.get("asleep"), "Asleep or awake: not known.")
    on = {"battery": "It was on battery.", "charger": "It was on the charger."}.get(
        power, "Charger or battery: not known.")
    second = (f"{asleep} {on} Blue screen: {facts_.get('blue_screen', NOT_KNOWN)}."
              f" Power button held: {facts_.get('button_held', NOT_KNOWN)}.")
    return f"{first}\n{second}"


def toast_xml(title, text):
    """Return the notification's XML: a reminder with a Dismiss button, so it stays."""
    lines = str(text).split("\n")
    body = [lines[0], " ".join(lines[1:])] if len(lines) > 1 else lines
    texts = "".join(f"<text>{escape(t)}</text>" for t in [title, *body])
    return ('<toast scenario="reminder"><visual><binding template="ToastGeneric">'
            f"{texts}</binding></visual><actions>"
            '<action content="Dismiss" arguments="dismiss" activationType="system"/>'
            "</actions></toast>")


def show_toast(title, text):
    """Show the notification; True only when it is then found in the notification list."""
    xml = base64.b64encode(toast_xml(title, text).encode("utf-8")).decode("ascii")
    tag = f"sd{int(time.time()) % 10**8}"  # short: older Windows allow 16 characters
    script = PS_TOAST.replace("__XML__", xml).replace("__APP__", APP_ID).replace("__TAG__", tag)
    return _powershell(script, 60).returncode == 0


# ---- the state file ---------------------------------------------------------------------


def _write_json(path, data):
    """Write JSON through a temporary file and a rename, so a reader never sees half."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(5):  # a reader holding the file open makes the rename fail briefly
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.2)


def _load_state(path):
    """Return (state, first run). A missing or unreadable file is a first run."""
    fresh = {"told": [], "shutdown_days": [], "pending": [], "queued": []}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fresh, True
    if not isinstance(data, dict):
        return fresh, True
    for name in fresh:
        value = data.get(name)
        fresh[name] = value if isinstance(value, list) else []
    fresh["pending"] = [p for p in fresh["pending"] if isinstance(p, dict)
                        and isinstance(p.get("id"), str) and isinstance(p.get("text"), str)]
    return fresh, False


def _sent_ids(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return {s for s in data.get("sent", []) if isinstance(s, str)}
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


def run(state_file=STATE_FILE, read_events=read_events, show=show_toast, power_of=None,
        now=None):
    """Tell each shutdown not yet told, once; write the state file on every run."""
    now = now or datetime.now()
    if power_of is None:
        def power_of(stopped):
            return power_at(stopped, LOG_DIR, battery_report)
    shutdowns = _shutdowns(read_events())  # a failed read raises: nothing is written
    state_file = Path(state_file)
    state, first = _load_state(state_file)
    told = list(state["told"])
    days = set(state["shutdown_days"]) | {s["stop"].date().isoformat() for s in shutdowns}
    new = [s for s in shutdowns if s["key"] not in told]
    if first:  # only the newest of the last seven days; the rest are taken as told
        new = [s for s in new if now - s["stop"] <= timedelta(days=FIRST_RUN_DAYS)][-1:]
        told += [s["key"] for s in shutdowns if s not in new]
    sent = _sent_ids(state_file.with_name(SENT_NAME))
    pending = [p for p in state["pending"] if p["id"] not in sent]
    queued = list(state["queued"])
    if new:
        newest, keys = new[-1], [s["key"] for s in new]
        text = notice_text(newest["stop"], newest["facts"], power_of(newest["stop"]),
                           others=len(new) - 1, exact=newest["exact"])
        notice_id = "sd-" + re.sub(r"\D", "", newest["key"])
        if notice_id not in queued:  # one WhatsApp copy per notice, however often it is shown
            pending = [p for p in pending if not set(p.get("keys") or [p["id"]]) <= set(keys)]
            pending.append({"id": notice_id, "text": text, "keys": keys})
            queued.append(notice_id)
        try:
            shown = bool(show(TITLE, text))
        except Exception:  # boundary: a failed show is tried again at the next sign-in
            shown = False
        if shown:
            told += keys
    _write_json(state_file, {"told": told[-KEEP_TOLD:], "shutdown_days": sorted(days),
                             "pending": pending[-KEEP_PENDING:],
                             "queued": queued[-KEEP_QUEUED:]})


# ---- the sign-in tasks ------------------------------------------------------------------


def _pythonw():
    return Path(sys.executable).with_name("pythonw.exe")


def _common(script, args=""):
    """Return the action, sign-in trigger and limited principal both tasks share."""
    arg = f'-I "{script}"' + (f" {args}" if args else "")
    return (f"$a = New-ScheduledTaskAction -Execute {_q(_pythonw())} -Argument {_q(arg)}"
            f" -WorkingDirectory {_q(ROOT)}\n"
            '$t = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\\$env:USERNAME"\n'
            '$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\\$env:USERNAME"'
            " -LogonType Interactive -RunLevel Limited\n")


def notice_task_script():
    """PowerShell that adds the notice task: a minute after sign-in, on battery too."""
    return (_common(Path(__file__).resolve(), "run")
            + "$t.Delay = 'PT1M'\n"
            "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries"
            " -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew"
            " -ExecutionTimeLimit (New-TimeSpan -Minutes 10)\n"
            f"Register-ScheduledTask -TaskName {_q(NOTICE_TASK)} -Action $a -Trigger $t"
            " -Principal $p -Settings $s -Force | Out-Null\n")


def logger_task_script():
    """PowerShell that adds the logger task: at sign-in, on battery, no time limit, one copy."""
    return (_common(LOGGER_SCRIPT)
            + "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries"
            " -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 3"
            " -RestartInterval (New-TimeSpan -Minutes 1)\n"
            "$s.ExecutionTimeLimit = 'PT0S'\n"
            f"Register-ScheduledTask -TaskName {_q(LOGGER_TASK)} -Action $a -Trigger $t"
            " -Principal $p -Settings $s -Force | Out-Null\n")


def install_script():
    """PowerShell that adds both tasks or neither, then starts the logger."""
    names = f"@({_q(NOTICE_TASK)}, {_q(LOGGER_TASK)})"
    return (
        "$ErrorActionPreference = 'Stop'\n"
        "$old = @{}\n"
        f"foreach ($n in {names}) {{\n"
        "    if (Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) {\n"
        "        $old[$n] = Export-ScheduledTask -TaskName $n }\n}\n"
        "$done = @()\n"
        "try {\n"
        + notice_task_script() + f"$done += {_q(NOTICE_TASK)}\n"
        + logger_task_script() + f"$done += {_q(LOGGER_TASK)}\n"
        "} catch {\n"
        "    $why = $_.Exception.Message\n"
        "    foreach ($n in $done) {\n"
        "        try {\n"
        "            if ($old.ContainsKey($n)) {\n"
        "                Register-ScheduledTask -TaskName $n -Xml $old[$n] -Force | Out-Null\n"
        "            } else { Unregister-ScheduledTask -TaskName $n -Confirm:$false }\n"
        "        } catch { Write-Output \"Could not put back '$n': $($_.Exception.Message)\" }\n"
        "    }\n"
        "    Write-Output \"Windows refused to add the sign-in tasks; nothing changed. $why\"\n"
        "    Write-Output 'A sign-in task can need an administrator PowerShell window. Open"
        " one yourself and run the same command again.'\n"
        "    exit 1\n"
        "}\n"
        f"Start-ScheduledTask -TaskName {_q(LOGGER_TASK)}\n"
        "Write-Output 'Added both sign-in tasks and started the health logger.'\n"
        "exit 0\n")


def uninstall_script():
    """PowerShell that takes both tasks off; fine if they are already gone."""
    out = "$ErrorActionPreference = 'Stop'\n"
    for name in (NOTICE_TASK, LOGGER_TASK):
        out += (f"if (Get-ScheduledTask -TaskName {_q(name)} -ErrorAction SilentlyContinue)"
                f" {{ Stop-ScheduledTask -TaskName {_q(name)};"
                f" Unregister-ScheduledTask -TaskName {_q(name)} -Confirm:$false }}\n")
    return out + "Write-Output 'Both sign-in tasks are off.'\nexit 0\n"


def _shell(script):
    """Run a PowerShell script with no window, print what it said, return its exit code."""
    proc = _powershell(script, 120)
    for text in (proc.stdout, proc.stderr):
        if text.strip():
            print(text.strip())
    return proc.returncode


def _hand_over(shell, script):
    try:
        code = shell(script)
    except Exception as e:  # boundary: say what failed, plainly
        print(f"PowerShell could not be run: {type(e).__name__}: {e}")
        return 1
    return 0 if code in (None, 0) else 1


def dry_run():
    """Print what the newest shutdowns would say; shows nothing and writes nothing."""
    shutdowns = _shutdowns(read_events())
    print(f"{len(shutdowns)} unexpected shutdowns in the last {READ_DAYS} days.")
    for s in shutdowns[-3:]:
        power = power_at(s["stop"], LOG_DIR, battery_report)
        print(f"\n[{s['key']}]\n{notice_text(s['stop'], s['facts'], power, exact=s['exact'])}")


def _log_failure(e):
    try:
        LOG_DIR.mkdir(exist_ok=True)
        with open(LOG_DIR / "shutdown_notice.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {type(e).__name__}: {e}\n")
    except OSError:
        pass


def main(argv=None, shell=None):
    """Run a command (run, dry-run, install, uninstall); return the exit code."""
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else "run"
    shell = shell or _shell
    if command == "install":
        return _hand_over(shell, install_script())
    if command == "uninstall":
        return _hand_over(shell, uninstall_script())
    if command == "dry-run":
        dry_run()
        return 0
    if command == "run":
        try:
            run()
        except Exception as e:  # boundary: no window to show it in, so it goes to a log
            _log_failure(e)
            return 1
        return 0
    print("Use: shutdown_notice.py run | dry-run | install | uninstall")
    return 2


if __name__ == "__main__":
    sys.exit(main())
