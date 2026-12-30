# Takes the look-at-every-view pictures for the fixed-tags build at both screens (private headless Chrome on 9555 already running).
cd "$(dirname "$0")"
for s in 1707x987 3840x1000; do
  W=${s%x*}; H=${s#*x}
  args=()
  for v in home financial research system personal claude google cartagena drone; do
    for h in 12 22; do args+=("$v-$h=view=$v&hour=$h&notitle=1&nodrift=1"); done
  done
  NOSPAWN=1 W=$W H=$H WAIT=6500 node shoot.mjs "../previews/fixed-tags-$s" "${args[@]}"
done
echo SHOTS-DONE
