#!/usr/bin/env bash
# The City hookup (CL-182): runs every test the independent auditor wrote or changed for the hookup, and writes one results file.
# Purpose: the one way to run the hookup's tests, for the builders (each against its own look server) and for the final audit.
# Owner: maintainer. Version 1.0.0, 2026-11-15, written by the independent auditor before the build. Builders never change it.
#
# Usage (Git Bash, from anywhere):
#   bash scripts/city/hookup/run_hookup_tests.sh <label> [--port 8399] [--cdp 9570] [--quick] [--only node|pytest|inpage]
#     <label>   names the results file: scripts/city/hookup/results-hookup-<label>.txt
#     --port    her private look server (A 8401, B 8402, D 8403; never 8340, her live server). Started here from this copy of the
#               project if it does not answer, and stopped again at the end; one already running is left as it is.
#     --cdp     the private headless Chrome's debugging port (A 9561, B 9562, D 9563). Each test file starts its own Chrome there
#               with a profile in the system's temporary folder (never his Chrome) and stops it, unless one is already listening.
#     --quick   leaves out the two slow in-page passes (T18 and T19, which run The City's T1 to T13 first: about 10 minutes each).
#     --only    runs one kind of test only.
# What it runs: the harness's control checks (they must pass on any build), the three bridge test files, the machine bridge test
# (rewritten in part), the static pytest checks, the rewritten calendar check, and The City's in-page checks T9, T18, T19, T75 to T83.
# Nothing here writes her Tasks.md, her calendar or WhatsApp: the live-page tests answer every request inside the page.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
LABEL="${1:-run}"
[ $# -gt 0 ] && shift
PORT=8399
CDP=9570
QUICK=""
ONLY=""
while [ $# -gt 0 ]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --cdp) CDP="$2"; shift 2 ;;
        --quick) QUICK="--quick"; shift ;;
        --only) ONLY="$2"; shift 2 ;;
        *) echo "unknown option: $1"; exit 2 ;;
    esac
done
if [ "$PORT" = "8340" ]; then
    echo "Refused: 8340 is her live server. The hookup tests use a private look server only."
    exit 2
fi
OUT="$HERE/results-hookup-$LABEL.txt"
# Her Python: HOOKUP_PY if set, else this copy's .venv, else the main checkout's (a builder's worktree has no .venv of its own)
PY="${HOOKUP_PY:-$ROOT/.venv/Scripts/python.exe}"
if [ ! -x "$PY" ]; then
    COMMON="$(cd "$ROOT" && git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"
    [ -n "$COMMON" ] && PY="$(dirname "$COMMON")/.venv/Scripts/python.exe"
fi
export HOOKUP_PORT="$PORT" HOOKUP_CDP="$CDP"
cd "$ROOT" || exit 2

answers() { [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/city/home/")" = "200" ]; }
SRV=""
cleanup() { if [ -n "$SRV" ]; then kill "$SRV" 2>/dev/null; fi; }
trap cleanup EXIT
if ! answers; then
    "$PY" "$ROOT/scripts/city/hookup/testserver.py" --port "$PORT" >/dev/null 2>&1 &
    SRV=$!
    for _ in $(seq 1 60); do answers && break; sleep 0.5; done
fi

START="$(date '+%Y-%m-%d %H%M')"
TMPD="$(mktemp -d)"
{
    echo "# The City hookup (CL-182): test results, label \"$LABEL\""
    echo "# Started $START. Look server http://127.0.0.1:$PORT (started here: $([ -n "$SRV" ] && echo yes || echo no)), Chrome debugging port $CDP."
    echo "# Copy: $ROOT, commit $(git rev-parse --short HEAD 2>/dev/null), $(git status --porcelain -- frontend/city tests scripts/city/hookup 2>/dev/null | wc -l | tr -d ' ') changed or new files under frontend/city, tests, scripts/city/hookup."
    answers || echo "FAIL runner: the look server on port $PORT does not answer"
} > "$OUT"

# one node test file: its PASS / FAIL lines go in under its name; a crash or an empty run is a FAIL, never a silent zero
run_node() {
    local file="$1" log="$TMPD/$(basename "$1").log"
    echo "== $file" >> "$OUT"
    node "$@" > "$log" 2>&1
    local rc=$?
    grep -E '^(PASS|FAIL|SKIP) ' "$log" | sed -E "s#^(PASS|FAIL|SKIP) #\1 $(basename "$file" .mjs): #" >> "$OUT"
    local n
    n=$(grep -cE '^(PASS|FAIL) ' "$log")
    if [ "$n" = "0" ]; then
        echo "FAIL $(basename "$file" .mjs): no results (exit $rc): $(tail -3 "$log" | tr '\n' ' ' | cut -c1-300)" >> "$OUT"
    elif [ $rc -ne 0 ] && ! grep -qE '^FAIL ' "$log"; then
        echo "FAIL $(basename "$file" .mjs): ended with exit $rc: $(tail -3 "$log" | tr '\n' ' ' | cut -c1-300)" >> "$OUT"
    fi
}
run_pytest() {
    local log="$TMPD/pytest.log"
    echo "== pytest $*" >> "$OUT"
    "$PY" -m pytest -q -rA -p no:cacheprovider "$@" > "$log" 2>&1
    local rc=$?
    grep -E '^(PASSED|FAILED|ERROR|SKIPPED)' "$log" | sed -e 's/^PASSED /PASS /' -e 's/^FAILED /FAIL /' -e 's/^ERROR /FAIL error: /' -e 's/^SKIPPED /SKIP /' >> "$OUT"
    if ! grep -qE '^(PASSED|FAILED|ERROR)' "$log"; then
        echo "FAIL pytest: no results (exit $rc): $(tail -3 "$log" | tr '\n' ' ' | cut -c1-300)" >> "$OUT"
    fi
}

if [ -z "$ONLY" ] || [ "$ONLY" = "node" ]; then
    run_node tests/test_city_hookup_harness.mjs
    run_node tests/test_city_bridge_mic.mjs
    run_node tests/test_city_bridge_frame.mjs
    run_node tests/test_city_bridge_cards.mjs
    run_node tests/test_city_bridge_machine.mjs
fi
if [ -z "$ONLY" ] || [ "$ONLY" = "pytest" ]; then
    run_pytest tests/test_city_hookup_joins.py "tests/test_city_bridge_calendar.py::test_an_event_that_ends_at_midnight_stays_in_its_own_day"
fi
if [ -z "$ONLY" ] || [ "$ONLY" = "inpage" ]; then
    run_node scripts/city/hookup/run_inpage.mjs $QUICK
fi

P=$(grep -c '^PASS ' "$OUT")
F=$(grep -c '^FAIL ' "$OUT")
S=$(grep -c '^SKIP ' "$OUT")
echo "TOTAL: $P passed, $F failed, $S skipped (finished $(date '+%Y-%m-%d %H%M'))" >> "$OUT"
rm -rf "$TMPD"
echo "Results: $OUT"
tail -1 "$OUT"
[ "$F" = "0" ]
