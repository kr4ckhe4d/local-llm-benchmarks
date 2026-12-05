#!/usr/bin/env bash
# Start run-test.sh once the pi-lanka-village loop has met its goal (or pi has exited).
V=$HOME/code/pi-lanka-village
until [[ -f $V/.ai/GOAL_MET ]] || ! pgrep -x pi >/dev/null; do sleep 30; done
echo "loop ended $(date -u +%FT%TZ): $( [[ -f $V/.ai/GOAL_MET ]] && echo GOAL_MET || echo pi exited)"
sleep 240   # let the final report turn finish
exec $(dirname "$0")/run-test.sh
