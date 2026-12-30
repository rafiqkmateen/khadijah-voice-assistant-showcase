"""Check the guide's features page against the menu (R-GDE-01 to 04).

The page lists everything she can do. This check fails when the page is missing, when Welcome or
the contents do not point to it, when a row has an empty cell, when a row says its feature is
planned, parked or switched off or starts a reserved menu place, when a menu node that is not
reserved has no row, or when a row names a guide page that does not exist.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # run as a script, Python does not look in the program folder
    sys.path.insert(0, str(ROOT))
from util import personal  # noqa: E402

PAGE = "01a-what-she-can-do.md"
LINK = re.compile(r"\]\(([^)#]+\.md)")
NODE = re.compile(r'"label":\s*"([^"]+)"[^\n]*?"type":\s*"([^"]+)"')


# Words that mark a row as not working today (R-GDE-02): the page lists only what works now.
NOT_TODAY = re.compile(
    r"\b(planned|parked|not yet (?:built|working|available)|coming later|in a later version"
    r"|switched off for now|switched off|disabled|reserved)\b",
    re.IGNORECASE,
)


def node_labels(graph_text: str) -> list[str]:
    """Return the label of every menu node that is not reserved (type tbu)."""
    return [label for label, kind in NODE.findall(graph_text) if kind != "tbu"]


def reserved_labels(graph_text: str) -> set[str]:
    """Return the labels of the reserved menu places (type tbu), which start nothing yet."""
    return {label for label, kind in NODE.findall(graph_text) if kind == "tbu"}


def feature_rows(page_text: str) -> list[list[str]]:
    """Return the cells of every table row of the page, leaving out headers and rules."""
    rows = []
    for line in page_text.splitlines():
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] != "What it does":
            rows.append(cells)
    return rows


def guide_folder(root: Path) -> Path:
    """Return your folder's saved guide if it holds the features page, else docs/guide."""
    mine = personal.resolve(root, f"guide/{PAGE}")
    return Path(mine).parent if mine else Path(root) / "docs" / "guide"


def check(root: Path) -> list[str]:
    """Return one sentence per problem found (empty when the page is right)."""
    guide = guide_folder(root)
    page = guide / PAGE
    if not page.exists():
        return [f"the features page is missing ({PAGE})"]
    problems = []
    if PAGE not in (guide / "01-welcome.md").read_text(encoding="utf-8"):
        problems.append("the Welcome page does not link to the features page")
    contents = LINK.findall((guide / "index.md").read_text(encoding="utf-8"))
    if contents[:2] != ["01-welcome.md", PAGE]:
        problems.append("the contents do not list the features page right after Welcome")
    rows = feature_rows(page.read_text(encoding="utf-8"))
    graph_file = root / "frontend" / "city" / "home" / "parts" / "graph-nodes.js"
    graph = graph_file.read_text(encoding="utf-8")
    reserved = reserved_labels(graph)
    for cells in rows:
        if len(cells) != 3 or not all(cells):
            problems.append(f"empty cell or wrong cell count in the row: {' | '.join(cells)[:60]}")
            continue
        if NOT_TODAY.search(cells[0] + " " + cells[1]) or any(
            re.search(rf"\b{re.escape(label)}\b", cells[1]) for label in reserved
        ):
            name = cells[0][:40]
            problems.append(f"the row '{name}' names a planned, parked or switched off feature")
        for target in LINK.findall(cells[2]):
            if not (guide / target).exists():
                name = cells[0][:40]
                problems.append(f"the row '{name}' names a page that does not exist: {target}")
    started = " ".join(cells[1] for cells in rows if len(cells) == 3)
    problems += [f"{label} has no row on the features page" for label in node_labels(graph)
                 if label not in started]
    return problems


def card_ids(features_text: str) -> list[str]:
    """Return the id of every gated menu card named in features.py (NODE_GROUP)."""
    block = re.search(r"NODE_GROUP\s*=\s*\{(.*?)^\}", features_text, re.S | re.M)
    return re.findall(r'"([a-z0-9-]+)"\s*:', block.group(1)) if block else []


def check_pictures(root: Path) -> list[str]:
    """Return one sentence per card with no shown, current picture and no stated reason."""
    guide = guide_folder(root)
    map_file = guide / "images" / "picture-map.json"
    if not map_file.exists():
        return ["the picture map is missing (docs/guide/images/picture-map.json)"]
    entries = json.loads(map_file.read_text(encoding="utf-8"))
    pages = " ".join(p.read_text(encoding="utf-8") for p in guide.glob("*.md"))
    ids = card_ids((root / "features.py").read_text(encoding="utf-8"))
    problems = []
    for name in dict.fromkeys(ids + [key for key in entries if key not in ids]):
        entry = entries.get(name)
        if entry is None:
            problems.append(f"{name} is not in the picture map")
            continue
        picture = entry.get("picture")
        if not picture:
            if not entry.get("reason"):
                problems.append(f"{name} has no picture")
            continue
        if not (guide / "images" / picture).exists():
            problems.append(f"{name}: the picture {picture} does not exist")
        elif f"images/{picture}" not in pages:
            problems.append(f"{name}: the picture {picture} is not shown on any guide page")
        elif entry.get("stale"):
            problems.append(f"{name}'s picture is out of date and must be retaken")
    return problems


def main(argv: list[str]) -> int:
    """Check the project's features page; return 0 when it is right."""
    root = Path(argv[0]) if argv else ROOT
    problems = check(root) + check_pictures(root)
    for problem in problems:
        print(problem)
    print(f"features page check: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
