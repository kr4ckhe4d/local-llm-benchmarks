#!/usr/bin/env bash
# chain7.sh AGENT_EVAL_PID: one Qwen4 run sat in 2-minute command time-outs with the cards idle, so rounds 2 and 3 run beside round 1 under their own label.
# The first process is stopped once round 1 is complete, then the rounds are put together and the summary is written by agent_eval itself.
cd "$(dirname "$0")/../agent-eval"; L=qwen4-35B-A3B-iq6r-fast; M=qwen4-35B-A3B-radiance-iq6r-512k; A="./agent_eval.py run --host http://127.0.0.1:8090 --model $M"
python3 $A --label $L-part2 --repeats 2 --resume > ../agnes-31-flash/run/agent-eval-qwen4-part2.log 2>&1 & B=$!
while kill -0 $1 2>/dev/null && (( $(wc -l < results/$L/results.jsonl) < 21 )); do sleep 0.5; done
kill $1 2>/dev/null; echo "round 1 complete $(date +%T)"; wait $B; echo "rounds 2 and 3 complete $(date +%T)"
python3 - $L <<'P'
import json, pathlib, sys
R = pathlib.Path("results"); a, b = R / sys.argv[1], R / (sys.argv[1] + "-part2")
rows = [m for m in map(json.loads, (a / "results.jsonl").read_text().splitlines()) if m["repeat"] == 1]; assert len(rows) == 21, len(rows)
for f in (a / "runs").glob("*-r[23].json"): f.unlink()
for m in map(json.loads, (b / "results.jsonl").read_text().splitlines()):
    d = json.loads((b / "runs" / f"{m['task']}-r{m['repeat']}.json").read_text()); m["repeat"] += 1; d["metrics"] = m; rows.append(m)
    (a / "runs" / f"{m['task']}-r{m['repeat']}.json").write_text(json.dumps(d, indent=1))
assert len({(m["task"], m["repeat"]) for m in rows}) == 63, len(rows)
(a / "results.jsonl").write_text("".join(json.dumps(m) + "\n" for m in rows)); print("merged", len(rows))
P
[ $? = 0 ] && python3 $A --label $L --repeats 3 --resume | grep -E "runs pass|wall" | tail -2 || echo "FAILED: merge"; echo "== chain7 over $(date +%T)"
