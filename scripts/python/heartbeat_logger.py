"""Heartbeat logger for the random-reboot investigation (22-OCT-26 onward).

Writes one CSV row every INTERVAL seconds to logs\\heartbeat_YYYYMMDD.csv and forces it to disk, so after a
hard reset the last row is within one interval of the freeze. Each row holds: how late the tick was
(a stalled system shows as a gap or a big drift), CPU and memory load, seconds since the last keyboard or
mouse input, and how many keyboards, mice and other HID devices Windows can see right now.
A device snapshot (Bluetooth, keyboard, mouse, HID, USB status from PowerShell) runs in its own thread once a
minute and logs to logs\\devices_YYYYMMDD.log only when something changes, plus how long the query took.

Every 30 seconds a second thread reads GPU load, video memory and the laptop's thermal-zone temperature from
the Windows performance counters (they do not wake the GPU) into logs\\gpu_YYYYMMDD.csv, with how long the query
took; a failed or timed-out query is logged to devices_YYYYMMDD.log.

A clean stop writes a STOP row. A START row follows every start. A START with no STOP before it means the
previous run ended without warning (reboot or power loss). Standard library only.

On battery the graphics, temperature and device checks run every five minutes (CL-341).
Ten minutes after it starts, then once a day, it permanently removes its own dated files
(heartbeat_, gpu_ .csv; devices_, heartbeat_errors_ .log) older than 30 days by the name's
date, except those of an unexpected shutdown's day and the day before. The shutdown days come
from the System log and data\\shutdown-notice.json; if either cannot be read it removes nothing.
A state file that does not exist yet leaves the System log to stand alone.
It changes nothing else.
The sign-in task that starts it is added by shutdown_notice.py install.

Run:  pythonw scripts\\python\\heartbeat_logger.py        (background, no window)
      py -3.12 scripts\\python\\heartbeat_logger.py --once   (print one row and exit)
"""
import argparse
import csv
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
import winreg
from ctypes import wintypes
from datetime import date, datetime, timedelta
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
STATE_FILE = Path(__file__).resolve().parents[2] / "data" / "shutdown-notice.json"
BATTERY_EVERY = 300  # seconds between graphics and device checks while on battery
KEEP_DAYS = 30
CLEANUP_FIRST = 600  # seconds after the start before the first clean-up
CLEANUP_EVERY = 86400
DATED = re.compile(r"(?:heartbeat|gpu)_([0-9]{8})\.csv"
                   r"|(?:devices|heartbeat_errors)_([0-9]{8})\.log")
PS_SHUTDOWN_DAYS = (
    "$ErrorActionPreference = 'Stop'\n"
    "try { $ev = @(Get-WinEvent -FilterHashtable @{LogName = 'System'; ProviderName = 'EventLog';"
    " Id = 6008} -ErrorAction Stop) }\n"
    "catch { if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { $ev = @() }"
    " else { throw } }\n"
    "$days = @(foreach ($e in $ev) { $b = $e.Properties[7].Value\n"
    "  if ($b -is [byte[]] -and $b.Length -ge 8) {\n"
    "    '{0:D4}-{1:D2}-{2:D2}' -f [BitConverter]::ToUInt16($b, 0),"
    " [BitConverter]::ToUInt16($b, 2), [BitConverter]::ToUInt16($b, 6)\n"
    "  } else { $e.TimeCreated.ToString('yyyy-MM-dd') } })\n"
    "ConvertTo-Json -InputObject $days -Compress\n")
FIELDS = ["time", "event", "uptime_s", "drift_s", "cpu_pct", "mem_pct", "input_idle_s",
          "kbd", "mouse", "hid", "ac", "batt_pct"]
GPU_FIELDS = ["time", "gpu_pct", "vram_mb", "vram_pct", "zone_temp_c", "query_s"]
SNAPSHOT_EVERY = 60
SNAPSHOT_TIMEOUT = 30
GPU_EVERY = 30
GPU_TIMEOUT = 45
PS_QUERY = ("Get-PnpDevice -PresentOnly -Class Bluetooth,Keyboard,Mouse,HIDClass,USB | "
            "Select-Object Class,FriendlyName,Status | ConvertTo-Json -Compress")
PS_GPU = ("Get-Counter '\\GPU Engine(*)\\Utilization Percentage','\\GPU Adapter Memory(*)\\Dedicated Usage',"
          "'\\Thermal Zone Information(*)\\Temperature' -ErrorAction SilentlyContinue | "
          "ForEach-Object { $_.CounterSamples } | Select-Object Path,CookedValue | ConvertTo-Json -Compress")

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class RAWINPUTDEVICELIST(ctypes.Structure):
    _fields_ = [("hDevice", wintypes.HANDLE), ("dwType", wintypes.DWORD)]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlags", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


k32.GetTickCount64.restype = ctypes.c_ulonglong
u32.GetRawInputDeviceList.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
u32.GetRawInputDeviceList.restype = wintypes.UINT


def cpu_times():
    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    return tuple((f.dwHighDateTime << 32) | f.dwLowDateTime for f in (idle, kernel, user))


def cpu_pct(prev, now):
    d_idle, d_kernel, d_user = (n - p for n, p in zip(now, prev))
    total = d_kernel + d_user
    return round(100.0 * (1 - d_idle / total), 1) if total else 0.0


def mem_pct():
    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(m)
    k32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.dwMemoryLoad


def input_idle_s():
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    u32.GetLastInputInfo(ctypes.byref(info))
    return round(((k32.GetTickCount() & 0xFFFFFFFF) - info.dwTime) & 0xFFFFFFFF) / 1000.0


def raw_input_counts():
    """(keyboards, mice, other HID) as Windows lists them right now; -1 each if the call fails."""
    size = ctypes.sizeof(RAWINPUTDEVICELIST)
    n = wintypes.UINT(0)
    if u32.GetRawInputDeviceList(None, ctypes.byref(n), size) == 0xFFFFFFFF or n.value == 0:
        return -1, -1, -1
    arr = (RAWINPUTDEVICELIST * n.value)()
    got = u32.GetRawInputDeviceList(arr, ctypes.byref(n), size)
    if got == 0xFFFFFFFF:
        return -1, -1, -1
    kinds = [arr[i].dwType for i in range(got)]
    return kinds.count(1), kinds.count(0), kinds.count(2)


def power():
    p = SYSTEM_POWER_STATUS()
    k32.GetSystemPowerStatus(ctypes.byref(p))
    return p.ACLineStatus, p.BatteryLifePercent


def day_file(prefix, ext):
    return LOG_DIR / f"{prefix}_{datetime.now():%Y%m%d}.{ext}"


def append_csv(prefix, fields, row):
    path = day_file(prefix, "csv")
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow(row)
        f.flush()
        os.fsync(f.fileno())


def append_row(row):
    append_csv("heartbeat", FIELDS, row)


def append_text(prefix, ext, line):
    with open(day_file(prefix, ext), "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")
        f.flush()
        os.fsync(f.fileno())


def make_row(event, drift, cpu):
    kbd, mouse, hid = raw_input_counts()
    ac, batt = power()
    return {"time": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "event": event,
            "uptime_s": k32.GetTickCount64() // 1000, "drift_s": round(drift, 2), "cpu_pct": cpu,
            "mem_pct": mem_pct(), "input_idle_s": input_idle_s(), "kbd": kbd, "mouse": mouse,
            "hid": hid, "ac": ac, "batt_pct": batt}


def total_vram_mb():
    """Largest video memory size Windows records for any display adapter, in MB (0 if unreadable)."""
    best = 0
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                        v = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                    size = int.from_bytes(v, "little") if isinstance(v, bytes) else int(v)
                    best = max(best, size // (1024 * 1024))
                except (OSError, ValueError, TypeError):
                    continue
    except OSError:
        return 0
    return best


def gpu_sample(total_mb):
    """One reading: busiest GPU engine %, most video memory in use (MB and % of total), hottest thermal zone."""
    started = time.time()
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS_GPU],
                         capture_output=True, text=True, timeout=GPU_TIMEOUT, creationflags=0x08000000)
    data = json.loads(out.stdout or "[]")
    if isinstance(data, dict):
        data = [data]
    engines, vram, temps = {}, 0.0, []
    for d in data:
        path = d["Path"].lower()
        value = float(d["CookedValue"])
        inst = path[path.find("(") + 1:path.rfind(")")]
        if "\\gpu engine(" in path:
            luid = inst[inst.find("luid_"):].split("_phys")[0]
            key = (luid, inst[inst.find("_eng_"):])
            engines[key] = engines.get(key, 0.0) + value
        elif "\\gpu adapter memory(" in path:
            vram = max(vram, value)
        elif "\\thermal zone information(" in path:
            temps.append(value - 273.15)
    vram_mb = round(vram / (1024 * 1024))
    return {"time": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
            "gpu_pct": round(min(100.0, max(engines.values(), default=0.0)), 1),
            "vram_mb": vram_mb, "vram_pct": round(100.0 * vram_mb / total_mb, 1) if total_mb else "",
            "zone_temp_c": round(max(temps), 1) if temps else "", "query_s": round(time.time() - started, 1)}


def pace(normal):
    """Seconds to the next check: BATTERY_EVERY on battery, else the normal interval."""
    try:
        on_battery = power()[0] == 0
    except Exception:  # an unreadable power state keeps the normal pace
        on_battery = False
    return BATTERY_EVERY if on_battery else normal


def gpu_loop(stop, total_mb):
    while not stop.is_set():
        try:
            append_csv("gpu", GPU_FIELDS, gpu_sample(total_mb))
        except subprocess.TimeoutExpired:
            append_text("devices", "log", f"GPU QUERY TIMEOUT after {GPU_TIMEOUT}s (system stalling?)")
        except Exception as e:
            append_text("devices", "log", f"GPU QUERY ERROR {type(e).__name__}: {e}")
        stop.wait(pace(GPU_EVERY))


def snapshot_loop(stop):
    previous = None
    while not stop.is_set():
        started = time.time()
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS_QUERY],
                                 capture_output=True, text=True, timeout=SNAPSHOT_TIMEOUT,
                                 creationflags=0x08000000)
            data = json.loads(out.stdout or "[]")
            if isinstance(data, dict):
                data = [data]
            current = {f"{d.get('Class')}|{d.get('FriendlyName')}": d.get("Status") for d in data}
            took = time.time() - started
            if previous is None:
                append_text("devices", "log", f"FIRST SNAPSHOT ({len(current)} devices, {took:.1f}s)")
                for k in sorted(current):
                    append_text("devices", "log", f"  {current[k]:8} {k}")
            else:
                for k in sorted(set(previous) | set(current)):
                    if previous.get(k) != current.get(k):
                        append_text("devices", "log",
                                    f"CHANGE {k}: {previous.get(k, 'absent')} -> {current.get(k, 'absent')}")
                if took > 10:
                    append_text("devices", "log", f"SLOW QUERY {took:.1f}s (system may be stalling)")
            previous = current
        except subprocess.TimeoutExpired:
            append_text("devices", "log", f"QUERY TIMEOUT after {SNAPSHOT_TIMEOUT}s (system stalling?)")
        except Exception as e:
            append_text("devices", "log", f"QUERY ERROR {type(e).__name__}: {e}")
        stop.wait(pace(SNAPSHOT_EVERY))


def read_shutdown_dates():
    """Return the stop day of every unexpected shutdown (event 6008) the System log holds."""
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                          PS_SHUTDOWN_DAYS], capture_output=True, text=True, timeout=120,
                         creationflags=0x08000000)
    if out.returncode != 0:
        raise OSError(f"the event log could not be read: {out.stderr.strip()[:200]}")
    data = json.loads(out.stdout.strip() or "[]")
    return [date.fromisoformat(d) for d in ([data] if isinstance(data, str) else data)]


def shutdown_days(state_file, live_read):
    """Shutdown days from the live event log and the notice's state file, or None.

    None (remove nothing) when the live read fails or the state file cannot be read or has
    the wrong shape. A state file that does not exist yet leaves the live read to stand alone.
    """
    try:
        live = {d.date() if isinstance(d, datetime) else d for d in live_read()}
        if not all(isinstance(d, date) for d in live):
            return None
    except Exception:
        return None
    try:
        raw = Path(state_file).read_text(encoding="utf-8")
    except FileNotFoundError:
        return live
    except (OSError, UnicodeDecodeError):
        return None
    try:
        saved = {date.fromisoformat(d) for d in json.loads(raw)["shutdown_days"]}
    except (ValueError, KeyError, TypeError):
        return None
    return live | saved


def clean_up(folder, today, keep_days):
    """Permanently remove this logger's own dated files older than KEEP_DAYS, by exact name.

    Only plain files directly in ``folder``; a shutdown's day and the day before stay. With
    keep_days None nothing is removed. Returns the names removed.
    """
    if keep_days is None:
        return []
    folder = Path(folder)
    cutoff = today - timedelta(days=KEEP_DAYS)
    removed = []
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return []
    for entry in entries:
        found = DATED.fullmatch(entry.name)
        if not found:
            continue
        digits = found.group(1) or found.group(2)
        try:
            day = date(int(digits[:4]), int(digits[4:6]), int(digits[6:]))
        except ValueError:
            continue
        if day >= cutoff or day in keep_days or day + timedelta(days=1) in keep_days:
            continue
        if not entry.is_file(follow_symlinks=False):
            continue
        try:
            (folder / entry.name).unlink()
            removed.append(entry.name)
        except OSError:
            continue
    return removed


def cleanup_loop(stop):
    """Clean up CLEANUP_FIRST seconds after the start, then once a day."""
    if stop.wait(CLEANUP_FIRST):
        return
    while True:
        try:
            days = shutdown_days(STATE_FILE, read_shutdown_dates)
            if days is None:
                append_text("devices", "log",
                            "CLEAN-UP SKIPPED: the shutdown record could not be read")
            else:
                removed = clean_up(LOG_DIR, date.today(), days)
                if removed:
                    append_text("devices", "log", f"CLEAN-UP removed {len(removed)} files"
                                f" older than {KEEP_DAYS} days")
        except Exception as e:
            append_text("heartbeat_errors", "log", f"CLEAN-UP {type(e).__name__}: {e}")
        if stop.wait(CLEANUP_EVERY):
            return


def single_instance():
    k32.CreateMutexW(None, False, "Local\\KhadijahHeartbeatLogger")
    return ctypes.get_last_error() != 183


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=10.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--duration", type=float, default=0.0, help="stop cleanly after this many seconds (tests)")
    args = ap.parse_args()
    LOG_DIR.mkdir(exist_ok=True)

    if args.once:
        print(json.dumps(make_row("ONCE", 0.0, 0.0), indent=1))
        total = total_vram_mb()
        try:
            print(json.dumps({"total_vram_mb": total, **gpu_sample(total)}, indent=1))
        except Exception as e:
            print(f"GPU reading failed: {type(e).__name__}: {e}")
        return
    if not single_instance():
        print("already running", file=sys.stderr)
        return

    stop = threading.Event()
    threading.Thread(target=snapshot_loop, args=(stop,), daemon=True).start()
    threading.Thread(target=gpu_loop, args=(stop, total_vram_mb()), daemon=True).start()
    threading.Thread(target=cleanup_loop, args=(stop,), daemon=True).start()
    cpu_prev = cpu_times()
    append_row(make_row("START", 0.0, 0.0))
    last = began = time.time()
    try:
        while not args.duration or time.time() - began < args.duration:
            time.sleep(args.interval)
            now = time.time()
            try:
                cpu_now = cpu_times()
                append_row(make_row("", now - last - args.interval, cpu_pct(cpu_prev, cpu_now)))
                cpu_prev = cpu_now
            except Exception as e:
                append_text("heartbeat_errors", "log", f"{type(e).__name__}: {e}")
            last = now
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        append_row(make_row("STOP", 0.0, 0.0))


if __name__ == "__main__":
    main()
