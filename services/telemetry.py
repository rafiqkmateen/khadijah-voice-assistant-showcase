"""Machine telemetry for the top-centre HUD readout (12-OCT-26). Feeds frontend/hud-telemetry.js: CPU, memory, GPU
load/VRAM/temp and free space on C:. A daemon thread samples every MACHINE_SAMPLE_SECONDS and the
route only hands back the latest sample, so a request never blocks on psutil or nvidia-smi. Read-only. psutil is optional
(pip install psutil): without it the route says so and the HUD shows "--". nvidia-smi is optional too: no NVIDIA
tool/driver -> the GPU fields are null."""

import logging
import os
import subprocess
import threading
import time

from appstate import machine
from util.logutil import warn_once
from util.psutil_opt import psutil

log = logging.getLogger("assistant.telemetry")

MACHINE_SAMPLE_SECONDS = 5
_machine_lock = threading.Lock()


def _nvidia_smi():
    """(gpu_pct, vram_used_mb, vram_total_mb, temp_c), or None when nvidia-smi isn't available."""
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        parts = [p.strip() for p in out.stdout.strip().splitlines()[0].split(",")]
        return int(float(parts[0])), int(float(parts[1])), int(float(parts[2])), int(float(parts[3]))
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):  # no nvidia-smi is normal: not logged
        return None


def _disk_c_free_gb():
    try:
        return round(psutil.disk_usage("C:\\" if os.name == "nt" else os.sep).free / 1e9, 1)
    except OSError:
        return None


def _machine_sample():
    cpu = psutil.cpu_percent(interval=None)
    vm = psutil.virtual_memory()
    gpu = _nvidia_smi()
    return {
        "ok": True,
        "t": time.time(),
        "cpu_pct": round(cpu),
        "mem_pct": round(vm.percent),
        "mem_used_gb": round(vm.used / 1e9, 1),
        "mem_total_gb": round(vm.total / 1e9, 1),
        "gpu_pct": gpu[0] if gpu else None,
        "vram_used_mb": gpu[1] if gpu else None,
        "vram_total_mb": gpu[2] if gpu else None,
        "gpu_temp_c": gpu[3] if gpu else None,
        "disk_c_free_gb": _disk_c_free_gb(),
    }


def machine_loop():
    if psutil is None:
        with _machine_lock:
            machine.update(ok=False, note="psutil not installed (pip install psutil)")
        return
    psutil.cpu_percent(interval=None)  # prime the deltas; the first real sample comes one interval later
    while True:
        time.sleep(MACHINE_SAMPLE_SECONDS)
        try:
            sample = _machine_sample()
            with _machine_lock:
                machine.clear()
                machine.update(sample)
        except (psutil.Error, OSError, ValueError, KeyError, ZeroDivisionError) as exc:
            warn_once(log, "machine telemetry sample", exc)
            with _machine_lock:
                machine.update(ok=False, note=f"sample failed ({type(exc).__name__})")


def machine_snapshot():
    with _machine_lock:
        return dict(machine)
