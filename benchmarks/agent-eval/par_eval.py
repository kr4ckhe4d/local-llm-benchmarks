#!/usr/bin/env python3
"""agent-eval with K agents at once against one server: how many concurrent agents a box can carry.

    python3 par_eval.py --host http://127.0.0.1:8099 --label <label> --workers 4 --repeats 3

Same tasks, tool loop, sandbox and grading as agent_eval.py (its run_one, load_task and write_summary are used as
they are); only the scheduling differs. The (task, repeat) jobs go into one queue, longest first (by the median wall
time of the earlier results, so the long tasks do not all end up last), and K worker threads take jobs from it. Each
run is saved as agent_eval.py saves it. The summary gets two extra header lines: the worker count and the elapsed
wall-clock time, which is what concurrency changes (the summary's own "wall" is the sum of the runs' times).
"""
import argparse, json, statistics, threading, time
from datetime import datetime
from queue import Empty, Queue

import agent_eval as ae


def task_order(tasks):
    # longest first, from earlier full runs; unknown tasks go first
    walls = {}
    for f in ae.RESULTS.glob("*/results.jsonl"):
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                walls.setdefault(r["task"], []).append(r["wall_s"])
    return sorted(tasks, key=lambda t: -statistics.median(walls[t]) if t in walls else -1e9)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="http://127.0.0.1:8099")
    ap.add_argument("--model", help="router preset name (omit for a pinned server)")
    ap.add_argument("--label", required=True)
    ap.add_argument("--workers", type=int, required=True)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--tasks", nargs="*")
    a = ap.parse_args()

    tasks = a.tasks or ae.all_tasks()
    out = ae.RESULTS / a.label
    (out / "runs").mkdir(parents=True, exist_ok=True)
    q = Queue()
    for rep in range(1, a.repeats + 1):
        for tid in task_order(tasks):
            q.put((rep, tid))
    rows, lock = [], threading.Lock()

    def worker(k):
        while True:
            try:
                rep, tid = q.get_nowait()
            except Empty:
                return
            log = []
            m = ae.run_one(ae.load_task(tid), a.host, a.model, a.think, log)
            m["repeat"] = rep
            m["worker"] = k
            with lock:
                rows.append(m)
                (out / "runs" / f"{tid}-r{rep}.json").write_text(json.dumps({"metrics": m, "log": log}, indent=1))
                with open(out / "results.jsonl", "a") as f:
                    f.write(json.dumps(m) + "\n")
                print(f"w{k} r{rep} {tid:28} {'PASS' if m['pass'] else 'fail'} | end={m['end']} turns={m['turns']} "
                      f"bad={m['bad_calls']} {m['wall_s']}s{' | FALSE CLAIM' if m['false_claim'] else ''}", flush=True)

    t0 = time.time()
    th = [threading.Thread(target=worker, args=(k,)) for k in range(a.workers)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    elapsed = time.time() - t0

    info = ae.server_info(a.host)
    head = [f"# agent-eval -- agentic coding tasks, hidden tests, sandboxed tool loop, thinking {'on' if a.think else 'off'}",
            f"# model : {a.model or info.get('model_path') or '?'}",
            f"# ctx   : {info.get('ctx') or '?'}",
            f"# host  : {a.host} {info.get('build') or ''}".rstrip(),
            f"# date  : {datetime.now().isoformat(timespec='seconds')}",
            f"# repeats: {a.repeats}",
            f"# workers: {a.workers}",
            f"# elapsed: {elapsed / 60:.1f} min"]
    ae.write_summary(a.label, out, rows, tasks, head)


if __name__ == "__main__":
    main()
