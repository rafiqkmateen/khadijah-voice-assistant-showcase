"""Secret scan: refuse any file Git would save that holds a filled-in key or token.

Lifted from the secret-shaped-string scan in the clean copy's packager, with one change: the
key-and-value pattern also accepts a quoted JSON name (``"token": "..."``). A finding names the
file and line only; the matched text is never printed or kept.
"""
import re
import subprocess
import sys
from pathlib import Path

# A name that holds a secret: api_key, app_secret, client_secret, GITHUB_TOKEN, password ...
_NAME = r"[A-Za-z0-9_-]*(?:api[_-]?key|apikey|[_-]key|secret|token|passw(?:or)?d|pwd)[\w-]*"
# A value that looks made up: no spaces, not a path or web address, with letters and digits.
_VALUE = r"""(?=[^"'\s]*\d)(?=[^"'\s]*[A-Za-z])[^"'\s/\\]{12,}"""
# A long made-up value with no digits: letters and dashes with some small letters, or letters,
# dashes and underscores with a run of five consonants no word of a setting name has.
_WORDY_VALUE = (
    r"(?:(?=[A-Za-z-]*[a-z])[A-Za-z-]{20,}"
    r"|(?=[A-Za-z_-]*[B-DF-HJ-NP-TV-Zb-df-hj-np-tv-z]{5})[A-Za-z_-]{20,})"
)
# A name that holds a password, whose value may be short.
_PASSWORD_NAME = r"[A-Za-z0-9_-]*(?:passw(?:or)?d|pwd)[\w-]*"
# A short password: six or more characters with a letter and a digit or symbol, not a page
# selector ("#pwd-field", ".pwd").
_SHORT_VALUE = r"""(?![#.])(?=[^"'\s]*[A-Za-z])(?=[^"'\s]*[\d!@#^&*~?])[^"'\s/\\]{6,}"""
# One character of an unquoted value: no space, quote, bracket, comma or semicolon.
_BARE = r"""[^\s"'`()\[\]{}<>,;\\]"""
# An unquoted value: not a $ or % reference or a web address, with a letter and a digit or symbol.
_BARE_VALUE = rf"(?![$%])(?![A-Za-z][\w+.-]*://)(?={_BARE}*[A-Za-z])(?={_BARE}*[\d!@#^&*~])"
# A file whose name alone says it holds a saved sign-in token.
SECRET_FILE_NAMES = ("token.json",)

SECRET_PATTERNS = [
    ("an Anthropic API key (starts with sk-ant-)", re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}")),
    ("an AWS-style access key (AKIA...)", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("an OpenAI-style API key (sk-...)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("a Tavily API key (tvly-...)", re.compile(r"\btvly-[A-Za-z0-9_-]{20,}")),
    ("a Grok API key (xai-...)", re.compile(r"(?<![A-Za-z0-9])xai-[A-Za-z0-9_-]{20,}")),
    (
        "a Meta API key (LLM_<digits>_...)",
        re.compile(r"(?<![A-Za-z0-9])LLM_\d{6,}_[A-Za-z0-9_-]{8,}"),
    ),
    ("a Google or Gemini API key (AIza...)",re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("a Google client secret (GOCSPX-...)", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}")),
    (
        "a GitHub token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})"),
    ),
    ("a Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("a private key block", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
    (
        "an api_key/secret/token/password value that is actually filled in",
        re.compile(rf"""(?i)(?<![A-Za-z0-9])({_NAME})["']?\s*[:=]\s*["']({_VALUE})["']"""),
    ),
    (
        "an unquoted api_key/secret/token/password value in a settings line",
        re.compile(
            rf"(?im)^[ \t]*(?:export[ \t]+)?({_NAME})[ \t]*[:=][ \t]*"
            r"((?=[\w./+=-]*\d)(?=[\w./+=-]*[A-Za-z])[\w./+=-]{12,})[ \t]*$"
        ),
    ),
    ("a live payment key (sk_live_...)", re.compile(r"\b[sr]k_live_[0-9A-Za-z]{16,}")),
    ("a Google refresh token (1//0...)", re.compile(r"(?<![\w/])1//0[0-9A-Za-z_-]{20,}")),
    (
        "a Bearer token",
        re.compile(r"(?i)\bbearer[ \t]+((?=[\w.~+/-]*\d)(?=[\w.~+/-]*[A-Za-z])[\w.~+/-]{16,}=*)"),
    ),
    (
        "a key inside a web address",
        re.compile(
            rf"(?i)[?&;]({_NAME}|key)=((?=[\w.~%+-]*\d)(?=[\w.~%+-]*[A-Za-z])[\w.~%+-]{{12,}})"
        ),
    ),
    (
        "an api_key/secret/token/password value that is actually filled in",
        re.compile(rf"""(?<![A-Za-z0-9])((?i:{_NAME}))["']?\s*[:=]\s*["']({_WORDY_VALUE})["']"""),
    ),
    (
        "a password that is actually filled in",
        re.compile(
            rf"""(?i)(?<![A-Za-z0-9])({_PASSWORD_NAME})["']?\s*[:=]\s*["']({_SHORT_VALUE})["']"""
        ),
    ),
    (
        "an unquoted api_key/secret/token/password value in a settings line",
        re.compile(
            rf"(?im)^[ \t]*(?:export[ \t]+)?({_NAME})[ \t]*[:=][ \t]*"
            rf"({_BARE_VALUE}{_BARE}{{12,}})[ \t]*$"
        ),
    ),
    (
        "an unquoted password in a settings line",
        re.compile(
            rf"(?im)^[ \t]*(?:export[ \t]+)?({_PASSWORD_NAME})[ \t]*[:=][ \t]*"
            rf"({_BARE_VALUE}{_BARE}{{6,}})[ \t]*$"
        ),
    ),
]

# Binary files are not read as text.
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".ico", ".wav", ".mp3", ".mp4", ".webm", ".mkv", ".zip",
    ".gif", ".bmp", ".woff", ".woff2", ".ttf", ".eot", ".pdf", ".exe", ".dll", ".so", ".pyc",
}

# Words that mark an example value, so example settings and documents do not trip the scan.
PLACEHOLDER_MARKERS = ("your_", "your-", "example", "xxxx", "placeholder", "changeme", "<", "{{")


def _looks_like_placeholder(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def secret_file_name(name: str) -> bool:
    """Return True when a file's name alone says it holds a saved sign-in token."""
    return Path(name).name.lower() in SECRET_FILE_NAMES


def scan_file(path: Path) -> list[str]:
    """Return one plain-English finding per secret-shaped string in the file (empty if clean)."""
    if secret_file_name(path.name):
        return [f"{path}:1 looks like a saved sign-in token file ({path.name})"]
    if path.suffix.lower() in BINARY_SUFFIXES:
        return []
    try:
        data = path.read_bytes()
    except OSError:
        return []
    # A file that is not plain UTF-8 is still read: PowerShell 5.1 writes UTF-16, and one odd
    # byte must not hide a key. The shapes searched for are plain letters, so a byte read as a
    # stand-in character costs nothing.
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", errors="replace")
    elif b"\x00" in data:  # UTF-16 with no marker: the plain letters stay once the zeros go
        text = data.replace(b"\x00", b"").decode("utf-8", errors="replace")
    else:
        text = data.decode("utf-8-sig", errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # Windows line ends, as a text read
    findings = []
    reported_lines = set()
    for description, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            if _looks_like_placeholder(match.group(0)):
                continue
            if match.lastindex and match.lastindex >= 2 and not match.group(2).strip():
                continue
            line_no = text.count("\n", 0, match.start()) + 1
            if line_no in reported_lines:
                continue
            reported_lines.add(line_no)
            findings.append(f"{path}:{line_no} looks like {description}")
    return findings


def saved_files(root: Path) -> list[Path]:
    """Every file Git would save: tracked or new, and not ignored."""
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"],
        cwd=root, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return [root / name for name in out.split("\0") if name and (root / name).is_file()]


def scan_tree(root: Path) -> list[str]:
    """Scan every file Git would save under ``root``."""
    findings = []
    for path in saved_files(root):
        findings.extend(scan_file(path))
    return findings


def main(argv: list[str]) -> int:
    """Scan the project and return 0 when clean, 1 when anything was found."""
    root = Path(argv[0]) if argv else Path(__file__).resolve().parents[2]
    findings = scan_tree(root)
    for finding in findings:
        print(finding)
    print(f"secret scan: {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
