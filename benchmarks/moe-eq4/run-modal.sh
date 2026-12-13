#!/usr/bin/env bash
# Runs modal_eq4.py::battery under a watchdog, detached from Claude:
#   setsid nohup ./run-modal.sh [--limit 6 --seeds 1] > battery.log 2>&1 &
# Every 60 s: Modal metered cost this month minus the value at start; over CAP dollars -> `modal app stop`.
# Once a container runs, no new output for STALL seconds -> `modal app stop`. Waiting for an H200 is free.
set -u
cd "$(dirname "$0")"
APP=moe-eq4 CAP=${CAP:-10.00} STALL=${STALL:-900} WAIT_MAX=${WAIT_MAX:-14400}
OUT=battery.modal.out
spent() { modal billing summary --json 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin)["metered_cost"])'; }
tasks() { modal app list --json 2>/dev/null | python3 -c '
import json,sys
n=0
for a in json.load(sys.stdin):
  if (a.get("Description") or a.get("description"))=="'$APP'" and str(a.get("State") or a.get("state") or "").lower() not in ("stopped",""):
    n+=int(a.get("Tasks") or a.get("tasks") or 0)
print(n)'; }
ts() { date -u +%FT%TZ; }
START=$(spent); echo "$(ts) start battery $*, Modal metered this month \$$START, cap +\$$CAP"
: > "$OUT"
modal run modal_eq4.py::battery "$@" >> "$OUT" 2>&1 &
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
    echo "WATCHDOG: spend \$$used over cap"; modal app stop $APP; break
  fi
  if (( running_since > 0 && now - last_change > STALL )); then
    echo "WATCHDOG: no output for $((now-last_change)) s"; modal app stop $APP; break
  fi
  if (( running_since == 0 && now - t0 > WAIT_MAX )); then
    echo "WATCHDOG: no container after $((now-t0)) s"; modal app stop $APP; break
  fi
done
wait $PID; echo "$(ts) modal run exit $?, spent this run \$$(python3 -c "print(round($(spent)-$START,2))")"
