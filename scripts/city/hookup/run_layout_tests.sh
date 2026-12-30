#!/usr/bin/env bash
# The event line at the lower left and the cards to the right margin (CL-188, CL-189; R-SCR-63, R-SCR-83, R-SCR-84; C70): runs every
# test the layout fix's independent auditor wrote or changed, and writes one results file.
# Purpose: the one way to run the layout fix's tests, for the builder and for the audit.
# Owner: maintainer. Version 1.1.0, 2026-11-15 (1.1.0: his two screens only, 1707x987 and 3840x1000; 1.0.0: first version), written by the independent auditor before the build. Builders never change it.
#
# Usage (Git Bash, from anywhere):
#   bash scripts/city/hookup/run_layout_tests.sh <label> [--port 8404] [--cdp 9592] [--quick]
#     <label>   names the results file: scripts/city/hookup/results-layout-<label>.txt
#     --port    her private look server, already running (default 8404). Never 8340, her live server. This script never starts or
#               stops a server: if the port does not answer, the run fails.
#     --cdp     the private headless Chrome's debugging port (default 9592, keep within 9590-9599). Each test file starts its own Chrome
#               there with a profile in the system's temporary folder (never his Chrome) and stops it.
#     --quick   leaves out the slow in-page passes (T30, T31, T40, T51, T52, a few minutes each).
# What it runs, all with &bridges=1: The City's in-page checks T9, T81, T85, T86 at 1707x987 and 3840x1000 (his
# two screens, never more), at 1200 and at 2200, and T30, T31, T32, T40, T51, T52 at the same sizes and hours (scripts/city/hookup/layout_inpage.mjs); then
# tests/test_city_bridge_frame.mjs and tests/test_city_bridge_cards.mjs.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
LABEL="${1:-run}"
[ $# -gt 0 ] && shift
PORT=8404
CDP=9592
EXTRA=""
while [ $# -gt 0 ]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --cdp) CDP="$2"; shift 2 ;;
        --quick) EXTRA="$EXTRA --quick"; shift ;;
        *) echo "unknown option: $1"; exit 2 ;;
    esac
done
if [ "$PORT" = "8340" ]; then
    echo "Refused: 8340 is her live server. The layout tests use a private look server only."
    exit 2
fi
OUT="$HERE/results-layout-$LABEL.txt"
export HOOKUP_PORT="$PORT" HOOKUP_CDP="$CDP"
cd "$ROOT" || exit 2

answers() { [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/city/home/")" = "200" ]; }
START="$(date '+%Y-%m-%d %H%M')"
TMPD="$(mktemp -d)"
{
    echo "# The event line and the cards (CL-188, CL-189): test results, label \"$LABEL\""
    echo "# Started $START. Look server http://127.0.0.1:$PORT, Chrome debugging port $CDP${EXTRA:+,$EXTRA}."
    echo "# Copy: $ROOT, commit $(git rev-parse --short HEAD 2>/dev/null), $(git status --porcelain -- frontend/city tests scripts/city/hookup 2>/dev/null | wc -l | tr -d ' ') changed or new files under frontend/city, tests, scripts/city/hookup."
} > "$OUT"
if ! answers; then
    echo "FAIL runner: the look server on port $PORT does not answer (this script never starts one)" >> "$OUT"
    echo "TOTAL: 0 passed, 1 failed, 0 skipped (finished $(date '+%Y-%m-%d %H%M'))" >> "$OUT"
    echo "Results: $OUT"; tail -1 "$OUT"; exit 1
fi

# one node test file: its PASS / FAIL / SKIP lines go in under its name; a crash or an empty run is a FAIL, never a silent zero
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

# shellcheck disable=SC2086
run_node scripts/city/hookup/layout_inpage.mjs $EXTRA
run_node tests/test_city_bridge_frame.mjs
run_node tests/test_city_bridge_cards.mjs

P=$(grep -c '^PASS ' "$OUT")
F=$(grep -c '^FAIL ' "$OUT")
S=$(grep -c '^SKIP ' "$OUT")
echo "TOTAL: $P passed, $F failed, $S skipped (finished $(date '+%Y-%m-%d %H%M'))" >> "$OUT"
rm -rf "$TMPD"
echo "Results: $OUT"
tail -1 "$OUT"
[ "$F" = "0" ]
