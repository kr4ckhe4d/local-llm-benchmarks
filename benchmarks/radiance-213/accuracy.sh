#!/bin/bash
# HOOK (LABEL PORT OUTDIR, MODEL KW REF TEMPLATE_KWARGS in the environment, set by run.sh): is a faster setup still the same model, and does everything else work?
#   law      drafting leaves the model's own probabilities alone (law-check.py; only where the setup drafts)
#   the rest are ../qwen4-speed/check-hooks.sh's: kld (against the model's BF16, both cards, as served), write, vision, needle, think, soak ...
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd)
for c in ${CHECKS:-kld law write vision needle think}; do echo "-- $c $(date +%T)"
  if [ $c = law ]; then python3 "$D/law-check.py" "$port" "$MODEL" ${LAW_N:-1500} 2>&1 | tee "$o/law-$name.txt"; else CHECKS=$c "$D/../qwen4-speed/check-hooks.sh" "$name" "$port" "$o"; fi; done
