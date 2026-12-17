#!/usr/bin/env bash
# Why the first Hyperloom test prefilled ~8K tokens at 3.0K tok/s when 2.8 did 8.3K: the stock 2.9.0 image, router
# config (tp 2, table on NVMe), with and without RADIANCE_HC_QUANT_E4M3, prefill only. Each arm: radbench's
# repeated-notes prompt twice, then two ~8K wikitext slices (engine-bench.py's prompt). Stops the router, restarts it.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/hyperloom-radiance; O=$D/calib-$(date +%Y%m%d-%H%M); mkdir -p $O
M=$HOME/radiance-models/iq6r; NG=/mnt/fast/radiance-ngram; CK=$HOME/radiance-models/checkpoints; P=8060; N=radiance-calib
cleanup() { docker rm -f $N >/dev/null 2>&1; $REPO/switch-model.sh router >/dev/null 2>&1; echo "== done, router restarted"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in ${ARMS:-e4m3 bf16}; do
  sed -e "s/port: 8071/port: $P/" -e '/^    profile-ops/d' > $O/$arm.yaml <<YAML
server: {host: 127.0.0.1, port: 8071}
memory: {gpu-headroom-mib: 512}
models:
  qwen4-iq6r:
    model: $M/qwen4-35b-a3b-iq6r-mtp-ple8.rad
    tp: 2
    host-pool-mib: 6656
    ngram-placement: disk=$NG
    vision-tower-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 4
    max-model-len: 131072
    prefix-cache-mib: 0
    checkpoint-dir: $CK
    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on
YAML
  env=(); [[ $arm == e4m3 ]] && env=(-e RADIANCE_HC_QUANT_E4M3=1)
  docker run -d --name $N --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
    --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=0,1 "${env[@]}" -v $M:$M:ro -v $NG:$NG:ro -v $CK:$CK -v $O/$arm.yaml:/etc/radiance/radiance.yaml:ro \
    stilldeadcode/radiance:2.9.0 --config /etc/radiance/radiance.yaml >/dev/null
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$P/v1/models >/dev/null && break; sleep 1; done
  echo "== $arm up after ${i}s"
  python3 - $P <<'PY'
import json, pathlib, random, sys, time, urllib.request
P = sys.argv[1]; S = pathlib.Path.home() / "code/local-llm-benchmarks/benchmarks/hyperloom-radiance/scripts"
notes = " ".join(i["prompt"] for i in json.loads((S / "chat-ref-bf16.json").read_text())["items"])
wiki = (pathlib.Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.test.raw").read_text()
def ttft(text):
    body = {"model": "qwen4-iq6r", "messages": [{"role": "user", "content": text}], "max_tokens": 1, "temperature": 0,
            "stream": True, "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": False},
            "reasoning_effort": "none"}
    req = urllib.request.Request(f"http://127.0.0.1:{P}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.perf_counter(); first = None; n = 0
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                ev = json.loads(line[5:]); first = first or (time.perf_counter() if ev.get("choices") else None)
                n = (ev.get("usage") or {}).get("prompt_tokens") or n
    return n, n / ((first or time.perf_counter()) - t0)
for name in ("notes", "notes", "wiki", "wiki"):
    nonce = f"[{random.getrandbits(64):x}] "
    if name == "notes":
        text = nonce + "Summarise the following notes in one paragraph.\n\n" + (notes + "\n") * 14
    else:
        s = random.randrange(0, len(wiki) - 32000); text = nonce + "Read the text, then summarise it in one paragraph.\n\n" + wiki[s:s + 32000]
    n, tps = ttft(text); print(f"   prefill {name:5s} {n:5d} tok  {tps:6.0f} tok/s", flush=True)
PY
  docker logs $N > $O/server-$arm.log 2>&1; docker rm -f $N >/dev/null; sleep 3
done
