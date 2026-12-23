#!/bin/bash
# HOOK for speed-sweep.py: how much each card reads from RAM while NemoChonk writes (8 replies; the engine's own counters)
D=$(cd "$(dirname "$0")" && pwd); python3 $D/replay-bench.py --host http://127.0.0.1:$2 --turns 1 --rep 2 --reads | tail -1
