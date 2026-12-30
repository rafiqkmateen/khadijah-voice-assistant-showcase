"""Load test: load every compiled file in the environment, as Windows Smart App Control would.

Smart App Control blocks a compiled file (.pyd or .dll) when it is loaded, not when it is
installed. This script loads each one the way Python would and reports those that fail
(requirement R-QUA-05). Extension modules are imported by their package name, so their
neighbouring files are found; a library built for another chip is skipped, not failed.
"""
import argparse
import ctypes
import importlib
import os
import struct
import sys
import sysconfig
import traceback
from pathlib import Path

COMPILED_SUFFIXES = {".pyd", ".dll"}
MACHINE_AMD64 = 0x8664
POLICY_WORDS = ("4551", "application control", "blocked")


def compiled_files(folder: Path) -> list[Path]:
    """Return every compiled file under ``folder``."""
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in COMPILED_SUFFIXES)


def machine_of(path: Path) -> int | None:
    """Return the chip number in a Windows program header, or None if there is no header."""
    try:
        with path.open("rb") as handle:
            head = handle.read(0x40)
            if head[:2] != b"MZ":
                return None
            handle.seek(struct.unpack("<I", head[0x3C:0x40])[0])
            block = handle.read(6)
    except (OSError, struct.error):
        return None
    if block[:4] != b"PE\0\0":
        return None
    return struct.unpack("<H", block[4:6])[0]


def is_policy_block(reason: str) -> bool:
    """Return True when Windows' message says a security policy refused the file."""
    lowered = reason.lower()
    return any(word in lowered for word in POLICY_WORDS)


def importer_of(error: ImportError, folder: Path) -> str | None:
    """Return the last Python module under ``folder`` running when ``error`` was raised."""
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        try:
            parts = Path(frame.filename).relative_to(folder).with_suffix("").parts
        except ValueError:
            continue
        if parts and Path(frame.filename).suffix == ".py":
            return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
    return None


def try_load(path: Path, folder: Path) -> str | None:
    """Load one file; return None if it loaded, or the reason it was refused."""
    try:
        if path.suffix.lower() == ".pyd":
            parts = path.relative_to(folder).parts
            name = ".".join(parts[:-1] + (parts[-1].split(".")[0],))
            try:
                importlib.import_module(name)
            except SystemError:
                # A plain library with a .pyd name (pycryptodome's) has a stub entry point that
                # fails on import. The system can still be asked to load the file itself.
                with os.add_dll_directory(str(path.parent)):
                    ctypes.WinDLL(str(path))
            except ImportError as error:
                # A file only its importer can load fails alone: load that importer, then retry.
                importer = importer_of(error, folder) if "circular import" in str(error) else None
                if importer is None:
                    raise
                importlib.import_module(importer)
                importlib.import_module(name)
        else:
            with os.add_dll_directory(str(path.parent)):
                ctypes.WinDLL(str(path))
    except (OSError, ImportError) as error:
        return str(error)
    return None


def classify(path: Path, folder: Path) -> tuple[str, str]:
    """Return (outcome, reason): outcome is loaded, skipped, blocked or failed."""
    if "tests" in path.relative_to(folder).parts[:-1]:
        return "skipped", "a package's own test file"
    reason = try_load(path, folder)
    if reason is None:
        return "loaded", ""
    if is_policy_block(reason):
        return "blocked", reason
    machine = machine_of(path)
    if machine is not None and machine != MACHINE_AMD64:
        return "skipped", "built for another chip"
    return "failed", reason


def main(argv: list[str]) -> int:
    """Load every compiled file in the environment; return 0 if none was blocked or failed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path(sysconfig.get_paths()["purelib"]))
    args = parser.parse_args(argv)
    sys.path.insert(0, str(args.folder))
    counts = {"loaded": 0, "skipped": 0, "blocked": 0, "failed": 0}
    for path in compiled_files(args.folder):
        outcome, reason = classify(path, args.folder)
        counts[outcome] += 1
        if outcome in ("blocked", "failed"):
            print(f"{outcome.upper()}  {path.relative_to(args.folder)}  ({reason})")
    print("load test: " + ", ".join(f"{n} {k}" for k, n in counts.items()))
    return 1 if counts["blocked"] or counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
