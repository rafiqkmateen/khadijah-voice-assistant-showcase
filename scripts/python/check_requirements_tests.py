"""Check requirements against tests, and code tests against real test files.

Documentation plan, section 3.4, and change list CL-128 and CL-150:

1. Every requirement in docs/project/requirements.md is named by at least one test in
   docs/project/test-cases.md, and every test names a requirement that exists.
2. Every row in test-cases.md whose method is T (a code test; "T, D" and "t" count too) is
   named by a real test: its ID is written in the docstring of a test function
   (``def test_...``) that is not skipped, not expected to fail and checks something, or of a
   test class holding such a test. A file's own docstring, a comment, a string inside a test,
   a skipped, expected-to-fail or empty test (``pass``, ``...``, a bare ``return`` or
   ``assert True``), a test that skips itself, or a helper does not count. The ID may be
   written alone ("T-BRF-03a"), as a range ("T-SAF-23 to T-SAF-30", "T-GDE-01 to 04") or as a
   short list ("T-SRT-09, 10"). A range stays inside one group and covers the rows whose
   numbers lie between its two ends; a short list ends at a number followed by more words.
   An ID must stand on its own: "XT-AAA-01" is not T-AAA-01.
3. Rows not yet named by a test wait on docs/project/code-tests-waiting.md, one
   "- T-XXX-01" line each (a note in brackets may follow); any other line that starts like one
   is reported. A waiting row is
   not reported, but the list may not hide anything: a row that is now named, or is not a code
   test, must come off it; only rows in MAY_WAIT may be on it, each once; and it may not hold
   more than MOST_WAITING rows. A test in tests/test_requirements_tests.py holds MOST_WAITING to
   the list's real length, so the number comes down as rows come off and the list can only
   shrink.
"""

import ast
import re
import sys
from pathlib import Path

REQUIREMENT_LINE = re.compile(r"^- (R-[A-Z]+-\d+)\b", re.MULTILINE)
TEST_ROW = re.compile(r"^\|[ \t]*[Tt]-[A-Z0-9]+-\d+[a-z]{0,2}[ \t]*\|([^|]*)\|", re.MULTILINE)
REQUIREMENT_ID = re.compile(r"R-[A-Z]+-\d+")

# A whole test row: its ID (any spaces around it, "t" or "T") and its whole method column.
CASE_ROW = re.compile(
    r"^\|[ \t]*([Tt]-[A-Z0-9]+-\d+[a-z]{0,2})[ \t]*\|[^|\n]*\|([^|\n]*)\|", re.MULTILINE
)
_LEFT = r"(?<![A-Za-z0-9-])"  # an ID may not be the tail of a longer word ("XT-AAA-01")
_ID = r"T-([A-Z0-9]+)-(\d+[a-z]{0,2})"
_END = r"(?![A-Za-z0-9])"  # an ID may not run on into a longer one
# What may follow a number in a short list: the end of the line, punctuation, "and" or "or".
_LIST_STOP = r"(?=[^\S\n]*(?:$|\n|[,.;:!?)\]]|(?:and|or)\b))"
SINGLE = re.compile(_LEFT + _ID + _END)
RANGE = re.compile(_LEFT + _ID + r" to (?:T-([A-Z0-9]+)-)?(\d+[a-z]{0,2})" + _END)
SHORT_LIST = re.compile(_LEFT + _ID + r"((?:, ?\d+[a-z]{0,2}" + _END + _LIST_STOP + r")+)")
# A waiting row: the bare ID, or the ID and a note in brackets ("- T-AAA-02 (CL-1)").
WAITING_LINE = re.compile(
    r"^- (T-[A-Z0-9]+-\d+[a-z]{0,2})(?:[ \t]+\([^()\n]*\))?[ \t]*$", re.MULTILINE
)
WAITING_LIKE = re.compile(r"^[ \t]*[-*+][ \t]*[Tt]-.*$", re.MULTILINE)
WAITING_PAGE = "code-tests-waiting.md"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# The most rows the waiting page may hold. Lower it each time rows come off; never raise it
# without a change-list row and the owner's word.
MOST_WAITING = 0
# The rows that may wait. The page emptied on 2026-11-14; none may be put on without a
# change-list row and the owner's word, so one row cannot be swapped for another.
MAY_WAIT = frozenset()  # none are left (2026-11-14): the list can only stay empty


def compare(requirements_text: str, tests_text: str) -> list[str]:
    """Return one sentence per mismatch between the two documents (empty if they agree)."""
    required = REQUIREMENT_LINE.findall(requirements_text)
    covered = {i for cell in TEST_ROW.findall(tests_text) for i in REQUIREMENT_ID.findall(cell)}
    problems = [f"{i} has no test" for i in required if i not in covered]
    problems += [f"{i} is named by a test but is unknown" for i in sorted(covered - set(required))]
    return problems


def _rows(cases_text: str) -> list[tuple[str, str]]:
    """Return (ID, method column) for every test row, in document order."""
    return [("T" + test_id[1:], method) for test_id, method in CASE_ROW.findall(cases_text)]


def _is_code_test(method: str) -> bool:
    """Tell whether a method column names T, alone or among others ("T, D"), in any case."""
    return "T" in {word.upper() for word in re.findall(r"[A-Za-z]+", method)}


def _row_key(number: str) -> tuple[int, str]:
    """Return a row number as (number, letter), so "17a" sorts after "16" and before "18"."""
    digits = number.rstrip("abcdefghijklmnopqrstuvwxyz")
    return int(digits), number[len(digits) :]


def _named(text: str, order: list[str]) -> set[str]:
    """Return the test IDs one file names, ranges and short lists opened out."""
    known = set(order)
    names = {f"T-{group}-{num}" for group, num in SINGLE.findall(text)}
    for group, first, end_group, last in RANGE.findall(text):
        if end_group and end_group != group:
            continue  # a range across two groups names only its two ends
        low, high = _row_key(first), _row_key(last)
        if f"T-{group}-{first}" not in known or f"T-{group}-{last}" not in known or low > high:
            continue
        prefix = f"T-{group}-"
        names.update(
            test_id
            for test_id in order
            if test_id.startswith(prefix) and low <= _row_key(test_id[len(prefix) :]) <= high
        )
    for group, first, rest in SHORT_LIST.findall(text):
        names.update(f"T-{group}-{num.strip()}" for num in rest.split(",") if num.strip())
    return names


def _call_name(node: ast.AST) -> str:
    """Return the last part of a name or attribute ("pytest.mark.skip" gives "skip")."""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def _always(node: ast.AST, value: bool) -> bool:
    """Tell whether an expression is a constant that is always true (or always false)."""
    return isinstance(node, ast.Constant) and bool(node.value) is value


def _is_skip_mark(mark: ast.AST) -> bool:
    """Tell whether a mark skips its test or expects it to fail, whatever the machine."""
    name = _call_name(mark)
    if name in ("skip", "xfail"):
        return True
    args = mark.args if isinstance(mark, ast.Call) else []
    if name in ("skipif", "skipIf"):
        return not isinstance(mark, ast.Call) or bool(args and _always(args[0], True))
    if name == "skipUnless":
        return bool(args and _always(args[0], False))
    return False


def _is_skipped(node: ast.AST) -> bool:
    """Tell whether a test, class or file is skipped or expected to fail by a mark."""
    if any(_is_skip_mark(mark) for mark in getattr(node, "decorator_list", [])):
        return True
    for statement in getattr(node, "body", []):
        if isinstance(statement, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "pytestmark"
            for target in statement.targets
        ):
            value = statement.value
            marks = value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value]
            if any(_is_skip_mark(mark) for mark in marks):
                return True
    return False


def _does_nothing(statement: ast.stmt) -> bool:
    """Tell whether a statement checks nothing: a docstring, pass, ..., return or assert True."""
    if isinstance(statement, ast.Pass):
        return True
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant):
        return True  # a docstring, or a bare ``...``
    if isinstance(statement, ast.Return):
        return statement.value is None or isinstance(statement.value, ast.Constant)
    return isinstance(statement, ast.Assert) and _always(statement.test, True)


def _does_something(node: ast.AST) -> bool:
    """Tell whether a test checks something and does not skip itself on every run."""
    for statement in node.body:
        if isinstance(statement, ast.Expr) and _call_name(statement.value) in (
            "skip",
            "xfail",
            "skipTest",
        ):
            return False  # a test that always skips itself
    return not all(_does_nothing(statement) for statement in node.body)


def _is_real_test(node: ast.AST) -> bool:
    """Tell whether a node is a test function that is not skipped and does something."""
    return (
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
        and not _is_skipped(node)
        and _does_something(node)
    )


def _test_docstrings(text: str) -> str:
    """Return the docstrings that may name rows: each real test's, and its class's."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ""
    if _is_skipped(tree):
        return ""  # a file-wide skip mark
    found: list[str] = []
    for node in tree.body:
        if _is_real_test(node):
            found.append(ast.get_docstring(node) or "")
        elif isinstance(node, ast.ClassDef) and not _is_skipped(node):
            tests = [item for item in node.body if _is_real_test(item)]
            if tests:
                found.append(ast.get_docstring(node) or "")
                found += [ast.get_docstring(item) or "" for item in tests]
    return "\n".join(
        found
    )  # the file's own docstring never counts: it may name rows no test checks


def check_named(cases_text: str, test_files: dict[str, str], waiting: list[str]) -> list[str]:
    """Return one sentence per code-test row no real test names, or per wrong waiting row."""
    rows = _rows(cases_text)
    order = [test_id for test_id, _ in rows]
    code_rows = [test_id for test_id, method in rows if _is_code_test(method)]
    named: set[str] = set()
    for text in test_files.values():
        named |= _named(_test_docstrings(text), order)
    waiting_set = set(waiting)
    problems = [
        f"{i} is a code test but no test file names it"
        for i in code_rows
        if i not in named and i not in waiting_set
    ]
    code_set = set(code_rows)
    for i in waiting:
        if i not in code_set:
            problems.append(f"{i} is on the waiting list but is not a code test")
        elif i in named:
            problems.append(f"{i} is on the waiting list but a test file names it: take it off")
    return problems


def check_waiting_allowed(waiting: list[str], allowed: frozenset = MAY_WAIT) -> list[str]:
    """Return a sentence per waiting row that was not waiting before, or is listed twice."""
    rows = list(dict.fromkeys(waiting))
    problems = [
        f"{i} is on the waiting list but was not waiting before: rows may only come off"
        for i in rows
        if i not in allowed
    ]
    problems += [f"{i} is on the waiting list twice" for i in rows if waiting.count(i) > 1]
    return problems


def check_waiting_size(waiting: list[str], most: int = MOST_WAITING) -> list[str]:
    """Return a sentence when the waiting list holds more rows than it may."""
    if len(waiting) > most:
        return [
            f"the waiting list has {len(waiting)} rows but may hold at most {most}:"
            " it may only shrink"
        ]
    return []


def read_waiting(page_text: str) -> list[str]:
    """Return the IDs listed one per line ("- T-XXX-01", or with a note in brackets)."""
    return WAITING_LINE.findall(page_text)


def odd_waiting_lines(page_text: str) -> list[str]:
    """Return each line that starts like a waiting row but is not one, so none is passed over."""
    return [
        line.strip()
        for line in WAITING_LIKE.findall(page_text)
        if not WAITING_LINE.fullmatch(line.strip())
    ]


def main(argv: list[str]) -> int:
    """Check the project's documents and test files; return 0 when they agree."""
    root = Path(argv[0]) if argv else PROJECT_ROOT
    project = root / "docs" / "project"
    requirements = (project / "requirements.md").read_text(encoding="utf-8")
    tests = (project / "test-cases.md").read_text(encoding="utf-8")
    waiting_page = project / WAITING_PAGE
    waiting, odd = [], []
    if waiting_page.exists():
        page_text = waiting_page.read_text(encoding="utf-8")
        waiting, odd = read_waiting(page_text), odd_waiting_lines(page_text)
    files = {
        str(path): path.read_text(encoding="utf-8", errors="replace")
        for path in sorted((root / "tests").rglob("*.py"))
    }
    problems = compare(requirements, tests) + check_named(tests, files, waiting)
    if root.resolve() == PROJECT_ROOT:  # MAY_WAIT and MOST_WAITING describe this project's page
        problems += check_waiting_allowed(waiting)
        problems += check_waiting_size(waiting)
    problems += [f"the waiting page has a line the check cannot read: {line}" for line in odd]
    for problem in problems:
        print(problem)
    print(f"requirements-to-tests check: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
