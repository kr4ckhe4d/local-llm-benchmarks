#!/usr/bin/env bash
# download (BF16 only) then chatref, each under run.sh's watchdog; stops if the download fails.
D="$(cd "$(dirname "$0")" && pwd)"
ARGS="--only BF16/" "$D/run.sh" download > "$D/download2.log" 2>&1
grep -q "DONE download rc=0" "$D/download2.log" || { echo "download failed"; exit 1; }
"$D/run.sh" chatref > "$D/chatref.log" 2>&1
grep -q "DONE chatref rc=0" "$D/chatref.log" && modal volume get qwen4-bf16-kld chat-ref-bf16.json "$D/../qwen4-q6-quality/" --force
echo "all done"
