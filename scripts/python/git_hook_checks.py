r"""The checks git runs before a commit (lifted from the earlier app, trimmed to this project).

The launcher in .git/hooks calls this file:
  pre-commit   .venv/Scripts/python.exe scripts/python/git_hook_checks.py pre-commit
  pre-push     .venv/Scripts/python.exe scripts/python/git_hook_checks.py pre-push <remote> <url>

Before a commit: scripts/python/check_docs.py is clean, and ruff is clean on the Python files in
the commit. A failed check prints why on the error stream and exits 1, and git then refuses the
commit. This file has no switch to skip it; git's own --no-verify would, and CLAUDE.md says never
to use it. The hooks live in .git/hooks, which a clone does not carry: write them again with
`.venv\\Scripts\\python.exe scripts\\python\\git_hook_checks.py install`, which writes nothing when
git is set to take its hooks from another folder.
Before a push: only `main` goes, only to the private repository, and the documents and the
secret scan are clean. Left out: the earlier app's showcase-repo, Prettier and reference-sync
checks.
Known limit: check_docs.py and ruff read the files on disk, so a staged file that differs from its
disk copy is judged by the disk copy. Git runs the commit hook for a plain commit only (a merge,
cherry-pick, rebase or revert skips it).
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO_SLUG = "your-name/your-repository"  # the one place a push may go: your own repository
PRIVATE_REPO = REPO_SLUG + "-private"  # built here so the installer's swap above holds
# The whole address must be GitHub's web address (with or without .git) or its ordinary SSH one.
PUSH_URL = re.compile(
    r"(?:https://github\.com/|git@github\.com:)" + re.escape(PRIVATE_REPO) + r"(?:\.git)?"
)
BATCH = 100  # file names per command line, so one never grows past what Windows allows


def _run(cmd, cwd):
    return subprocess.run(
        cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def staged_python_files(repo):
    """Return the Python files in the commit (added, copied, modified, renamed)."""
    out = _run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"], repo).stdout
    return [p for p in out.split("\0") if p.endswith(".py")]


def ruff_problems(repo, files):
    """Return one problem line per ruff finding in `files`; [] when clean."""
    problems = []
    for start in range(0, len(files), BATCH):
        done = _run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--output-format",
                "concise",
                *files[start : start + BATCH],
            ],
            repo,
        )
        if done.returncode != 0:
            problems += [
                line
                for line in done.stdout.splitlines()
                if line.strip() and not line.startswith("Found ")
            ] or [f"ruff failed: {done.stderr.strip()[:200]}"]
    return problems


def docs_problems(root):
    """Return the findings of check_docs.py for the project at `root`; [] when clean."""
    done = _run([sys.executable, str(Path(root) / "scripts" / "python" / "check_docs.py")], root)
    if done.returncode == 0:
        return []
    return [line for line in done.stdout.splitlines() if line.strip() and line != "DONE"] or [
        f"check_docs.py failed: {done.stderr.strip()[:200]}"
    ]


def secret_problems(root):
    """Return the findings of scan_secrets.py for the project at `root`; [] when clean."""
    done = _run([sys.executable, str(Path(root) / "scripts" / "python" / "scan_secrets.py")], root)
    if done.returncode == 0:
        return []
    return [line for line in (done.stdout + done.stderr).splitlines() if line.strip()][:20] or [
        "scan_secrets.py failed"
    ]


def push_problems(ref_lines, url, docs, secrets):
    """Return every reason the push is refused; [] lets it through.

    `ref_lines` are the lines git gives a pre-push hook: local ref and id, remote ref and id.
    `docs` and `secrets` are the findings of the document check and the secret scan.
    """
    problems = []
    if not PUSH_URL.fullmatch(url):
        problems.append(f"Pushes go only to {PRIVATE_REPO} on GitHub, not to {url}.")
    for line in ref_lines:
        parts = line.split()
        if parts and (parts[0] != "refs/heads/main" or parts[2:3] != ["refs/heads/main"]):
            problems.append(f"Only main is pushed, not {parts[0]}.")
    return problems + list(docs) + list(secrets)


def pre_push(repo, url, ref_lines):
    """Return every reason the push is refused, running the document check and the secret scan."""
    return push_problems(ref_lines, url, docs_problems(repo), secret_problems(repo))


def pre_commit(repo):
    """Return every reason the commit is refused; [] lets it through."""
    return docs_problems(repo) + ruff_problems(repo, staged_python_files(repo))


def other_hooks_folder(repo):
    """Return the folder git takes its hooks from when that is not repo/.git/hooks, else None."""
    done = _run(["git", "rev-parse", "--git-path", "hooks"], repo)
    used = done.stdout.strip()
    if done.returncode != 0 or not used:
        return None
    if (Path(repo) / used).resolve() == (Path(repo) / ".git" / "hooks").resolve():
        return None
    return used


def write_launchers(repo):
    """Write the pre-commit launcher into repo/.git/hooks (a clone does not carry it)."""
    hooks = Path(repo) / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    launcher = (
        "#!/bin/sh\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'exec ".venv/Scripts/python.exe" "scripts/python/git_hook_checks.py" pre-commit\n'
    )
    (hooks / "pre-commit").write_text(launcher, encoding="utf-8", newline="\n")
    push_launcher = (
        "#!/bin/sh\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'exec ".venv/Scripts/python.exe" "scripts/python/git_hook_checks.py" pre-push "$@"\n'
    )
    (hooks / "pre-push").write_text(push_launcher, encoding="utf-8", newline="\n")


def main(argv):
    """Run the named check; print the reasons to the error stream and return the exit code."""
    if argv[:1] == ["install"]:
        other = other_hooks_folder(ROOT)
        if other:
            print(
                f"Nothing was written: git takes its hooks from {other}, "
                "so hooks in .git/hooks would never run.",
                file=sys.stderr,
            )
            return 1
        write_launchers(ROOT)
        print(f"Wrote the pre-commit and pre-push hooks in {ROOT / '.git' / 'hooks'}")
        return 0
    if argv[:1] == ["pre-push"]:
        url = argv[2] if len(argv) > 2 else ""
        problems = pre_push(ROOT, url, [ln for ln in sys.stdin.read().splitlines() if ln.strip()])
        what = "push"
    elif argv[:1] == ["pre-commit"]:
        problems = pre_commit(ROOT)
        what = "commit"
    else:
        print("usage: git_hook_checks.py pre-commit | pre-push | install", file=sys.stderr)
        return 2
    if problems:
        print(f"The {what} was refused:", file=sys.stderr)
        print("\n".join(f"  {p}" for p in problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
