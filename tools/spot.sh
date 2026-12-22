#!/bin/bash
# Screenshot spots: tools/spot.sh name:x,z,heading,cam ...  (runs tools/exp.sh)
args=()
for s in "$@"; do
  n=${s%%:*}; v=${s#*:}; IFS=, read -r x z h c <<< "$v"
  args+=("$n=(async()=>{const R=__ride;R.place($x,$z,$h);R.setCam($c);await new Promise(r=>setTimeout(r,2500));return JSON.stringify(R.renderOnce(30))})()")
done
exec "$(dirname "$0")/exp.sh" "${args[@]}"
