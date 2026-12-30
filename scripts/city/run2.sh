# Runs the City's tests at his two screens (his laptop 1707x987 and his 49-inch 3840x1000), results in tools/results-<W>x<H>.txt
cd "$(dirname "$0")"
for s in 1707x987 3840x1000; do
  W=${s%x*} H=${s#*x} node runtests.mjs > "results-$s.txt" 2>&1
  head -1 "results-$s.txt" | sed "s/^/$s /"
  grep FAIL "results-$s.txt"
done
true
