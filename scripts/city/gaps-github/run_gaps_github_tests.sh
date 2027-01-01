#!/usr/bin/env bash
# Runs the live checks for the Khadijah's GitHub name and the even gaps on Home (CL-211, CL-213) and writes one results file.
# Purpose: the one way to run tests/test_city_github_gaps.mjs; tests/test_city_github_gaps.py reads the newest results file.
# Owner: the owner. Version 1.0.0, 2026-11-16, written by the independent auditor before the build. Builders never change it.
# Usage (Git Bash): bash scripts/city/gaps-github/run_gaps_github_tests.sh <label> [--port 8399] [--cdp 9572]
#   Needs the look server already answering on the port (default 8399). Never 8340. This script never starts or stops a server.
#   A label starting with "before" marks a run made before the build on purpose (expected to fail); the reader leaves it out.
set -uo pipefail  # so a failed check still fails the run through tee
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
LABEL="${1:-run}"
[ $# -gt 0 ] && shift
PORT=8399
CDP=9572
while [ $# -gt 0 ]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --cdp) CDP="$2"; shift 2 ;;
        *) echo "unknown option: $1"; exit 2 ;;
    esac
done
if [ "$PORT" = "8340" ]; then echo "Refused: 8340 is her live server."; exit 2; fi
OUT="$HERE/results-gaps-github-$LABEL.txt"
export HOOKUP_PORT="$PORT" HOOKUP_CDP="$CDP"
cd "$ROOT" || exit 2
{
    echo "# results-gaps-github-$LABEL, commit $(git rev-parse --short HEAD), $(date +%Y-%m-%dT%H:%M:%S)"
    node tests/test_city_github_gaps.mjs 2>&1
} | tee "$OUT"
