#!/usr/bin/env bash
# (Generic copy of qwen4-bf16-kld/run.sh: SCRIPT picks the Modal script, APP its app name, OUTDIR where the .modal.out goes.)
# Runs one step of modal_kld.py under a watchdog, detached from Claude:
#   setsid nohup benchmarks/qwen4-bf16-kld/run.sh download > benchmarks/qwen4-bf16-kld/download.log 2>&1 &
#   setsid nohup benchmarks/qwen4-bf16-kld/run.sh base     > benchmarks/qwen4-bf16-kld/base.log 2>&1 &
#
# Watchdog, every 60 s while the step runs:
#   - spend: Modal metered cost this month minus the value at start; over CAP dollars -> `modal app stop`
#   - stall: once a container is running, no new output for STALL seconds -> `modal app stop`
#   - waiting for an H200 is free (billing starts with the container), so queueing is left alone up to WAIT_MAX
# The GPU function also has its own hard timeout (45 min) inside Modal.
# base retries `modal run` (RETRIES times, RETRY_SLEEP apart) only when it ended before llama-perplexity started,
# i.e. no H200 was granted; a real failure is not retried.
set -u
STEP=${1:?download|base|check|chatref}  # ARGS: extra arguments for the step, e.g. ARGS="--only BF16/"
D="$(cd "$(dirname "$0")" && pwd)"
APP=${APP:-qwen4-bf16-kld}
case $STEP in
  download) CAP=${CAP:-1.50}; STALL=${STALL:-1200}; RETRIES=${RETRIES:-1} ;;
  base|check) CAP=${CAP:-6.00}; STALL=${STALL:-600};  RETRIES=${RETRIES:-12} ;;
  chatref) CAP=${CAP:-4.00}; STALL=${STALL:-900}; RETRIES=${RETRIES:-12} ;;
  *) echo "unknown step $STEP"; exit 2 ;;
esac
WAIT_MAX=${WAIT_MAX:-21600}; RETRY_SLEEP=${RETRY_SLEEP:-600}
OUT=${OUTDIR:-$D}/$STEP.modal.out

spent() { modal billing summary --json 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin)["metered_cost"])'; }
tasks() { modal app list --json 2>/dev/null | python3 -c '
import json,sys
n=0
for a in json.load(sys.stdin):
  if (a.get("Description") or a.get("description"))=="'$APP'" and str(a.get("State") or a.get("state") or "").lower() not in ("stopped",""):
    n+=int(a.get("Tasks") or a.get("tasks") or 0)
print(n)'; }
stop_app() { echo "WATCHDOG $(date -u +%T): $*"; modal app stop "$APP" 2>&1 | tail -1; }
ts() { date -u +%FT%TZ; }

START=$(spent); echo "$(ts) start $STEP, Modal metered this month \$$START, cap +\$$CAP"
for try in $(seq 1 "$RETRIES"); do
  echo "$(ts) attempt $try/$RETRIES"
  : > "$OUT"
  ( cd "$D" && exec modal run "${SCRIPT:-modal_kld.py}::$STEP" ${ARGS:-} ) >> "$OUT" 2>&1 &
  PID=$!
  t0=$(date +%s); running_since=0; last_size=0; last_change=$(date +%s)
  while kill -0 $PID 2>/dev/null; do
    sleep 60
    now=$(date +%s); size=$(stat -c %s "$OUT")
    if (( size != last_size )); then last_size=$size; last_change=$now; fi
    n=$(tasks); s=$(spent); used=$(python3 -c "print(round($s-$START,2))")
    (( n > 0 && running_since == 0 )) && running_since=$now && echo "$(ts) container running"
    echo "$(ts) tasks=$n spent_this_run=\$$used last_output=$((now-last_change))s ago"
    if python3 -c "import sys; sys.exit(0 if $s-$START > $CAP else 1)"; then
      stop_app "spend \$$used over cap \$$CAP"; break
    fi
    if (( running_since > 0 && now - last_change > STALL )); then
      stop_app "no output for $((now-last_change)) s with a container running"; break
    fi
    if (( running_since == 0 && now - t0 > WAIT_MAX )); then
      stop_app "no container after $((now-t0)) s of waiting"; break
    fi
  done
  wait $PID; rc=$?
  echo "$(ts) modal run exited rc=$rc"
  tail -5 "$OUT"
  if [[ $STEP == base || $STEP == check || $STEP == chatref ]] && (( rc != 0 )) && ! grep -q 'run: /llama' "$OUT" && (( try < RETRIES )); then
    echo "$(ts) no H200 run started; retrying in $RETRY_SLEEP s"; sleep "$RETRY_SLEEP"; continue
  fi
  break
done
sleep 20
echo "$(ts) end: tasks=$(tasks), Modal metered this month \$$(spent) (start \$$START)"
[[ $(tasks) == 0 ]] || stop_app "container still listed at exit"
echo "DONE $STEP rc=$rc"
