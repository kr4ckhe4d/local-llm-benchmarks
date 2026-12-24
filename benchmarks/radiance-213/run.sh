#!/bin/bash
# run.sh OUT ARM [ARM ...]: one server per setup (ARM.yaml in this folder), started the way the router starts a preset, each timed with measure.sh (REPS, SHORT, CHECKS there).
# The router must be off and is left off. A setup that ends early does not stop the others. The arm's first part names the model (ink, hink, gem): its name on the server,
# its BF16 reference (REF) and the template settings that reference was made with (KW, TEMPLATE_KWARGS).
D=$(cd "$(dirname "$0")" && pwd); B=$D/..; O=$(realpath -m "$1"); shift; mkdir -p "$O"
for a in "$@"; do echo "=== $a $(date +%T)"
  case $a in ink-*) M=inkling2-mini KW='{"reasoning_effort": 0}' REF=$B/inkling-radiance/chat-ref-bf16.json ;; hink-*) M=huihui-inkling2-mini KW='{"reasoning_effort": 0}' REF=$B/huihui-radiance/chat-ref-bf16-inkling.json ;;
    gem-*) M=gemma4-12b KW='{"enable_thinking": false}' REF=$B/gemma4-12b-radiance/chat-ref-bf16-k20.json ;; *) echo "which model?"; continue ;; esac
  export KW REF TEMPLATE_KWARGS=$KW
  YAML=../benchmarks/radiance-213/$a MODEL=$M LABEL=$a HOOK=${HOOK:-$D/measure.sh} OUT=$O/$a "$B/agent-eval/run-radiance-preset.sh"; sleep 2; done
echo "=== all done $(date +%T)"
