#!/usr/bin/env bash
# Her face in The City's pill (CL-185, R-SCR-82, C69): runs every test the face fix's independent auditor wrote or changed, and writes
# one results file. Purpose: the one way to run the face fix's tests, for the builder and for the audit.
# Owner: maintainer. Version 1.1.0, 2026-11-15 (1.1.0: his two screens only, 1707x987 and 3840x1000; 1.0.0: first version), written by the independent auditor before the build. Builders never change it.
#
# Usage (Git Bash, from anywhere):
#   bash scripts/city/hookup/run_face_tests.sh <label> [--port 8404] [--cdp 9591] [--quick]
#     <label>   names the results file: scripts/city/hookup/results-face-<label>.txt
#     --port    her private look server, already running (default 8404). Never 8340, her live server. This script never starts or
#               stops a server: if the port does not answer, the run fails.
#     --cdp     the private headless Chrome's debugging port (default 9591, keep within 9590-9599). Each test file starts its own Chrome
#               there with a profile in the system's temporary folder (never his Chrome) and stops it.
#     --quick   the normal in-page passes (bridges off, bridges on) take the fast path (T9 and T84 only, no T18) instead of about 10 minutes each.
# What it runs: The City's in-page checks T9, T18, T84 with the bridges off and with &bridges=1, at 1707x987 and at 3840x1000 (his two
# screens, never more), and T84 again with reduced motion emulated at 1707x987 (scripts/city/hookup/face_inpage.mjs), then the mic bridge test file (tests/test_city_bridge_mic.mjs, A29b, A29d, A29e).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
LABEL="${1:-run}"
[ $# -gt 0 ] && shift
PORT=8404
CDP=9591
QUICK=""
while [ $# -gt 0 ]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --cdp) CDP="$2"; shift 2 ;;
        --quick) QUICK="--quick"; shift ;;
        *) echo "unknown option: $1"; exit 2 ;;
    esac
done
if [ "$PORT" = "8340" ]; then
    echo "Refused: 8340 is her live server. The face tests use a private look server only."
    exit 2
fi
OUT="$HERE/results-face-$LABEL.txt"
export HOOKUP_PORT="$PORT" HOOKUP_CDP="$CDP"
cd "$ROOT" || exit 2

answers() { [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/city/home/")" = "200" ]; }
START="$(date '+%Y-%m-%d %H%M')"
TMPD="$(mktemp -d)"
{
    echo "# Her face in the pill (CL-185): test results, label \"$LABEL\""
    echo "# Started $START. Look server http://127.0.0.1:$PORT, Chrome debugging port $CDP${QUICK:+, quick}."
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

run_node scripts/city/hookup/face_inpage.mjs $QUICK
run_node tests/test_city_bridge_mic.mjs

P=$(grep -c '^PASS ' "$OUT")
F=$(grep -c '^FAIL ' "$OUT")
S=$(grep -c '^SKIP ' "$OUT")
echo "TOTAL: $P passed, $F failed, $S skipped (finished $(date '+%Y-%m-%d %H%M'))" >> "$OUT"
rm -rf "$TMPD"
echo "Results: $OUT"
tail -1 "$OUT"
[ "$F" = "0" ]
