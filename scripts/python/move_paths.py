r"""Rewrite every mention of her old folder to her new folder.

It changes her own text files and her environment launchers.

Run from the NEW folder after the copy:
    .venv\Scripts\python.exe scripts\python\move_paths.py --old <old folder> --new <new folder>
Add --dry-run to list what would change and write nothing.

History is left as written: the archive folder, the changelog, the change list, logs and
backup copies.
"""

import argparse
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git", ".venv", ".venv-voice", "node_modules", "logs", "__pycache__",
    ".pytest_cache", ".ruff_cache", "Missions",
}
SKIP_UNDER = ("docs/archive/", ".cache/chrome-profile/", "whatsapp-baileys/auth_state/")
HISTORY = {"CHANGELOG.md", "docs/project/change-list.md"}
TEXT_ENDINGS = {
    ".md", ".py", ".ps1", ".bat", ".cmd", ".json", ".txt", ".js", ".mjs", ".css", ".html",
    ".toml", ".cfg", ".ini", ".yml", ".yaml", ".sh", "",
}


def patterns(old, new):
    """Return the old folder in each spelling a file may use, with what replaces it."""
    old_parts, new_parts = Path(old).parts, Path(new).parts
    drive_old, rest_old = old_parts[0].rstrip("\\"), old_parts[1:]
    drive_new, rest_new = new_parts[0].rstrip("\\"), new_parts[1:]
    out = []
    for sep in ("\\\\\\\\", "\\\\", "\\", "/"):
        old_s = drive_old + sep + sep.join(rest_old)
        new_s = drive_new + sep + sep.join(rest_new)
        out.append((re.compile(re.escape(old_s) + r"(?![-\w])", re.IGNORECASE), new_s))
    # the name Claude gives its notes folder for a project: the path with dashes for separators
    dash_old = drive_old.replace(":", "-") + "-" + "-".join(rest_old)
    dash_new = drive_new.replace(":", "-") + "-" + "-".join(rest_new)
    out.append((re.compile(re.escape(dash_old) + r"(?![-\w])"), dash_new))
    return out


def text_files(root):
    """Yield each text file of hers that the rewrite may change, with its relative path."""
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]) or path.is_dir():
            continue
        history = rel in HISTORY or ".bak" in path.name
        if rel.startswith(SKIP_UNDER) or history or path.suffix.lower() == ".log":
            continue
        if "_log" in path.stem:
            continue
        if path.suffix.lower() not in TEXT_ENDINGS or path.stat().st_size > 3_000_000:
            continue
        yield path, rel


def rewrite_text(root, pats, dry):
    """Rewrite the old folder in her text files; return (file, mentions) for each change."""
    changed = []
    for path, rel in text_files(root):
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        new_text, n = text, 0
        for pat, repl in pats:
            new_text, k = pat.subn(lambda m, r=repl: r, new_text)
            n += k
        if n:
            changed.append((rel, n))
            if not dry:
                path.write_bytes(new_text.encode("utf-8"))
    return changed


def rewrite_launchers(root, old, new, dry):
    """Point the small .exe starters of each environment at the new folder.

    They hold the full path of the environment's python.exe.
    """
    done, old_b, new_b = [], old.encode(), new.encode()
    pat = re.compile(rb"#!\"?" + re.escape(old_b) + rb"(?=\\\.venv)", re.IGNORECASE)
    for env in (".venv", ".venv-voice"):
        scripts = root / env / "Scripts"
        if not scripts.is_dir():
            continue
        n = 0
        for exe in scripts.glob("*.exe"):
            if exe.name.lower().startswith("python"):
                continue
            data = exe.read_bytes()
            fixed, k = pat.subn(lambda m: m.group(0)[: len(m.group(0)) - len(old_b)] + new_b, data)
            if k:
                n += 1
                if not dry:
                    exe.write_bytes(fixed)
        cfg = root / env / "pyvenv.cfg"
        if cfg.is_file():
            text = cfg.read_text(encoding="utf-8")
            fixed = re.sub(re.escape(old) + r"(?![-\w])", lambda m: new, text, flags=re.IGNORECASE)
            if fixed != text and not dry:
                cfg.write_text(fixed, encoding="utf-8")
        for act in scripts.glob("activate*"):
            raw = act.read_bytes()
            old_pat = re.escape(old_b) + rb"(?![-\w])"
            fixed = re.sub(old_pat, lambda m: new_b, raw, flags=re.IGNORECASE)
            if fixed != raw and not dry:
                act.write_bytes(fixed)
        done.append((env, n))
    return done


def main():
    """Run the rewrite from the command line."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--root", default=None, help="the folder to rewrite (default: --new)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = Path(a.root or a.new)
    if not (root / "server.py").is_file():
        sys.exit(f"{root} does not look like her folder (no server.py)")
    changed = rewrite_text(root, patterns(a.old, a.new), a.dry_run)
    for rel, n in changed:
        print(f"  {n:3d}  {rel}")
    verb = "would change" if a.dry_run else "changed"
    print(f"{verb} {len(changed)} text files, {sum(n for _, n in changed)} mentions")
    for env, n in rewrite_launchers(root, a.old, a.new, a.dry_run):
        print(f"{env}: {n} starters {'would be ' if a.dry_run else ''}pointed at the new folder")


if __name__ == "__main__":
    main()
