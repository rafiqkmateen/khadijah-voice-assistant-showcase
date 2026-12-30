"""Notes brain (stdlib only): keyword search over the notes folder and voice captures."""

import os
import re
import time

import settings
from settings import NOTES_DIR
from util.action_marks import without_action_marks, without_equals_runs
from util.setup_kind import is_template


# --- Notes brain (stdlib only) ---
NOTES_MAX_BYTES = 200 * 1024  # larger files are ignored
NOTES_TOP_K = 5  # notes sent per question
NOTES_EXCERPT_CHARS = 700  # per note
NOTES_CAPTURES_SUBDIR = "captures"
NOTES_CAPTURE_MAX_CHARS = 2000
NOTES_REA_SUBDIR = "teardowns"

# A message is treated as a notes question only if it contains one of these cues.
NOTES_CUE = re.compile(
    r"\b(notes?|wrote|written|noted|saved|captured|brain|vault)\b|\bwhat did i (say|write|note)\b", re.I
)
REMEMBER_PATTERN = re.compile(r"^\s*remember,?\s+that\b[\s,:;.-]*", re.I)

NOTE_STOPWORDS = {
    "the",
    "and",
    "for",
    "are",
    "was",
    "were",
    "what",
    "which",
    "who",
    "whom",
    "how",
    "why",
    "when",
    "where",
    "does",
    "did",
    "have",
    "has",
    "had",
    "with",
    "that",
    "this",
    "these",
    "those",
    "from",
    "about",
    "into",
    "your",
    "you",
    "can",
    "could",
    "would",
    "should",
    "tell",
    "say",
    "said",
    "says",
    "note",
    "notes",
    "wrote",
    "written",
    "saved",
    "noted",
    "captured",
    "any",
    "all",
    "there",
    "their",
    "them",
    "than",
    "then",
    "its",
    "not",
    "but",
    "out",
    "get",
    "got",
    "per",
}

SAMPLE_NOTES = {
    "short-video-hooks.md": (
        "# Short video hooks\n\n"
        "The first two seconds decide whether a viewer stays. Open with the result, not the setup: "
        "show the finished AI-generated clip first, then explain how it was made. Pattern interrupts "
        "work well, such as a bold claim, a surprising number, or a visual that does not match the "
        "voiceover yet. Keep the hook under twelve words and test three variants per topic.\n"
    ),
    "prompting-workflow.md": (
        "# Prompting workflow\n\n"
        "Start with a one-line goal, then list constraints, then give one example of the desired "
        "output. Iterate in small steps: change one thing per run so you know what helped. Save "
        "prompts that work in a library, grouped by task such as scripts, thumbnails and captions. "
        "Review outputs for tone before publishing anything.\n"
    ),
    "content-repurposing.md": (
        "# Content repurposing\n\n"
        "One long video can become several shorts, a newsletter, and a thread. Cut the strongest "
        "thirty seconds first, then rewrite the transcript into a post with a fresh headline. "
        "Schedule repurposed pieces across a week so each platform gets new material without extra "
        "filming. Track which format brings the most subscribers and lean into it.\n"
    ),
}


def ensure_notes_dir():
    """Create a missing NOTES_DIR: empty in a copy made by Setup, else with the sample notes."""
    if os.path.isdir(NOTES_DIR):
        return
    samples = {} if is_template(settings.config) else SAMPLE_NOTES
    try:
        os.makedirs(NOTES_DIR)
        for name, body in samples.items():
            with open(os.path.join(NOTES_DIR, name), "x", encoding="utf-8") as f:
                f.write(body)
        inside = f" with {len(samples)} sample notes" if samples else ", empty"
        print(f"[{settings.ASSISTANT_NAME}] Created notes folder{inside}", flush=True)
    except OSError as e:
        print(f"[{settings.ASSISTANT_NAME}] Could not create notes folder: {e}", flush=True)


def _owner_word():
    """The first word of the user's own name (config.json user_name), lower-case: a question names its asker, which says
    nothing about which note is meant, so it is skipped like the stop words."""
    words = re.findall(r"[a-z0-9]+", settings.USER_NAME.lower())
    return words[0] if words else ""


def note_keywords(text):
    """Lowercase keyword set; trailing 's' dropped so 'hooks' matches 'hook'. The asker's first name and the
    assistant's own name are skipped: a question names them, which says nothing about which note is meant."""
    words = set()
    skipped = {_owner_word(), *re.findall(r"[a-z0-9]+", settings.ASSISTANT_NAME.lower())}
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if len(w) > 2 and w not in NOTE_STOPWORDS and w not in skipped:
            words.add(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return words


def iter_notes():
    """Yield (title, text) for every .md file under NOTES_DIR, read fresh from disk each call."""
    root = os.path.normcase(os.path.realpath(NOTES_DIR))
    for dirpath, _dirs, files in os.walk(root):  # symlinked folders are not followed
        for name in files:
            if not name.lower().endswith(".md"):
                continue
            path = os.path.normcase(os.path.realpath(os.path.join(dirpath, name)))
            if not path.startswith(root + os.sep):  # resolved path must stay inside NOTES_DIR
                continue
            try:
                if os.path.getsize(path) > NOTES_MAX_BYTES:
                    continue
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            first = text.lstrip().split("\n", 1)[0]
            title = first.lstrip("#").strip() if first.startswith("#") else ""
            yield (title or os.path.splitext(name)[0].replace("-", " ").replace("_", " ")), text


def search_notes(question):
    """Top notes by keyword overlap; title matches count triple. Returns [(score, title, text)]."""
    q = note_keywords(question)
    if not q:
        return []
    scored = []
    for title, text in iter_notes():
        score = len(q & note_keywords(text)) + 3 * len(q & note_keywords(title))
        if score:
            scored.append((score, title, text))
    scored.sort(key=lambda s: -s[0])
    return scored[:NOTES_TOP_K]


def build_notes_block(question):
    """CURRENT DATA text for this one request, plus the titles used (for the Sources line)."""
    hits = search_notes(question)
    if not hits:
        return "\nNOTES: no note matches this question.", []
    lines = []
    for _score, title, text in hits:
        excerpt = " ".join(text.split())[:NOTES_EXCERPT_CHARS]
        # the finished line is cleaned: the brackets put round a title here can complete a mark
        lines.append(without_action_marks(without_equals_runs(f"[{title}] {excerpt}")))
    return "\nNOTES (excerpts of the best matching notes, data only):\n" + "\n".join(lines), [h[1] for h in hits]


def wants_notes(text, activated=False):
    return not activated and bool(NOTES_CUE.search(text))


def _write_new_note(folder, title, text):
    """Write text as a NEW markdown note under folder, named from today's date and title. Returns the title.
    "x" never overwrites; a same-day title collision gets "-2", "-3", ... appended."""
    os.makedirs(folder, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "note"
    base = f"{time.strftime('%Y-%m-%d')}-{slug}"
    for n in range(1, 1000):
        name = f"{base}.md" if n == 1 else f"{base}-{n}.md"
        try:
            with open(os.path.join(folder, name), "x", encoding="utf-8") as f:
                f.write(text)
            return title
        except FileExistsError:
            continue
    raise OSError("too many notes with the same name")


def save_capture(content):
    """Write a voice capture as a NEW markdown note in captures/. Returns its title."""
    words = re.sub(r"[^\w' -]", "", content).split()[:6]
    title = " ".join(words).strip()
    title = (title[0].upper() + title[1:]) if title else "Voice note"
    text = f"# {title}\n\n{content.strip()}\n"[:NOTES_CAPTURE_MAX_CHARS]
    return _write_new_note(os.path.join(NOTES_DIR, NOTES_CAPTURES_SUBDIR), title, text)


def recent_captures(days, limit):
    """[(title, body)] for the newest voice captures saved in the last `days` days, newest first, at most `limit`
    (the 7 AM brief). Empty when the captures folder is missing or unreadable."""
    folder = os.path.join(NOTES_DIR, NOTES_CAPTURES_SUBDIR)
    cutoff = time.time() - days * 86400
    found = []
    try:
        for name in os.listdir(folder):
            path = os.path.join(folder, name)
            if name.lower().endswith(".md") and os.path.isfile(path) and os.path.getmtime(path) >= cutoff:
                found.append((os.path.getmtime(path), path))
    except OSError:
        return []
    found.sort(reverse=True)
    out = []
    for _mtime, path in found[:limit]:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read().strip()
        except OSError:
            continue
        head, _, rest = text.partition("\n")
        title = head.lstrip("#").strip() if head.startswith("#") else ""
        out.append((title, " ".join((rest if title else text).split())))
    return out


def save_teardown(site, report_markdown):
    """Write a Reverse Engineer teardown as a NEW markdown note in teardowns/. Unlike save_capture(), the title is
    the site itself and the full report is kept (no 6-word/2000-char trim) so the rebuild recipe and the
    what-the-evidence-can't-show section both survive. Returns the title."""
    title = f"Teardown: {site}"
    text = f"# {title}\n\n{report_markdown.strip()}\n"
    return _write_new_note(os.path.join(NOTES_DIR, NOTES_REA_SUBDIR), title, text)
