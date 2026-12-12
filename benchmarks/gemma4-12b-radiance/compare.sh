#!/usr/bin/env bash
# Gemma 4 12B: Radiance (gemma4-12b-i8g / -bf16 .rad converted here, convert.sh) against llama.cpp (the router preset
# gemma4-12B-bf16-vision-256k: ggml-org BF16 + BF16 MTP head, f16 KV, 256K, R9700 alone), measured by
# ../radiance-q6/engine-bench.py from the client, greedy, thinking off ({"enable_thinking": false}).
#   llama:          the preset's settings on the R9700 (ROCm device 1); -np 1 single-stream tests, -np 4 for 1/2/4 streams
#   rad-i8g:        R9700 alone, int8, 256K, bf16 KV, the assistant drafter (Radiance's defaults for it)
#   rad-i8g-nd:     the same with the drafter off
#   rad-bf16:       R9700 alone, the bf16 .rad, drafter on
# KLD_REF=ref.json: score each arm with chat-kld.py (top-20) against that reference instead of timing it.
# ARMS (default "llama rad-i8g rad-i8g-nd rad-bf16"). Stops the router first, restarts it on exit.
# MemAvailable watchdog: kills the server under 3 GiB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/gemma4-12b-radiance; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py; KW='{"enable_thinking": false}'
LM=$HOME/llama.cpp/models; RAD=$HOME/radiance-models/gemma4-12b; PORT=8099; SRV=""; CTX=${CTX:-262144}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    [[ -n $SRV ]] && kill -9 $SRV; docker kill radiance-bench >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; docker rm -f radiance-bench >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in 0000:07:00.0 0000:03:00.0; do printf "%s:%dMiB " $c $(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used)/1048576 )); done; }
LFLAGS="--load-mode dio -ngl 99 --fit off -c $CTX -fa on -ctk f16 -ctv f16 --repeat-penalty 1.05"

llama() {  # np tests
  local np=$1 tests=$2
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  HIP_VISIBLE_DEVICES=1 $HOME/llama.cpp/build/bin/llama-server -m $LM/gemma-4-12B-it-BF16.gguf \
    --model-draft $LM/mtp-gemma-4-12B-it-BF16.gguf --spec-type draft-mtp $LFLAGS -np $np --port $PORT > $O/server-llama-np$np.log 2>&1 & SRV=$!
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "== llama -np $np $(date -u +%T); VRAM $(vram)"
  kill -0 $SRV 2>/dev/null || { echo "   llama did not load:"; tail -4 $O/server-llama-np$np.log; SRV=""; return; }
  python3 $EB --host http://127.0.0.1:$PORT --model gemma --kwargs "$KW" --tests $tests --json $O/llama-np$np.json 2>&1
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
}

radiance() {  # name file extra-yaml
  local name=$1 f=$2 extra=$3 y=$O/$1.radiance.yaml
  cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 768}
models:
  gemma4-12b:
    model: /models/$f
    tp: ${TP:-1}
    kv-cache-dtype: bf16
    max-model-len: $CTX
    max-num-seqs: 4
    prefix-cache-mib: 0
$extra
YAML
  echo "== $name: $f $(date -u +%T)"
  docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=${GPUS:-1} -v $RAD:/models:ro -v $y:/etc/radiance/radiance.yaml:ro \
    ${IMAGE:-stilldeadcode/radiance:latest} --config /etc/radiance/radiance.yaml >/dev/null
  local ok=0; for i in $(seq 1200); do
    curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && { ok=1; break; }
    docker ps -q -f name=radiance-bench | grep -q . || break; sleep 1; done
  echo "   up after ${i}s (ok=$ok); VRAM $(vram); locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  docker logs radiance-bench > $O/server-$name.log 2>&1
  if (( ok )) && [[ -n ${KLD_REF:-} ]]; then
    PORT=8060 K=20 FORCE_TEMP=0 TEMPLATE_KWARGS="$KW" python3 $REPO/benchmarks/chat-kld.py run $name external $O/kld-$name.json \
      --ref $KLD_REF 2>&1 | tail -2
    python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-$name.json
  elif (( ok )); then
    python3 $EB --host http://127.0.0.1:8060 --model gemma4-12b --kwargs "$KW" --tests decode,prefill,depth,conc \
      --json $O/$name.json 2>&1
    docker logs radiance-bench > $O/server-$name.log 2>&1
  else echo "radiance did not come up"; grep -E "^E" $O/server-$name.log | head -8 | cut -c1-300; fi
  docker rm -f radiance-bench >/dev/null 2>&1; sleep 2
}

for arm in ${ARMS:-llama rad-i8g rad-i8g-nd rad-bf16}; do
  case $arm in
    llama) if [[ -n ${KLD_REF:-} ]]; then
             HIP_VISIBLE_DEVICES=1 K=20 TEMPLATE_KWARGS="$KW" python3 $REPO/benchmarks/chat-kld.py run gemma4-12B-BF16-llama-mtp \
               gemma-4-12B-it-BF16.gguf $O/kld-llama.json --ref $KLD_REF 2>&1 | tail -2
             python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-llama.json
           else llama 1 decode,prefill,depth; llama 4 conc; fi ;;
    rad-i8g) radiance $arm gemma4-12b-i8g.rad "" ;;
    rad-i8g-nd) radiance $arm gemma4-12b-i8g.rad "    num-speculative-tokens: 0" ;;
    rad-bf16) radiance $arm gemma4-12b-bf16.rad "" ;;
    # both cards (2026-12-12): does 256K bf16 KV fit when each rank holds the same share, with the 16 GB card one of them?
    rad-i8g-tp2) TP=2 GPUS=0,1 radiance $arm gemma4-12b-i8g.rad "    tp-wire: exact" ;;
  esac
done
