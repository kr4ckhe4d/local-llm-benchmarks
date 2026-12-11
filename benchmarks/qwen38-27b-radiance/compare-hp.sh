#!/usr/bin/env bash
# Qwen3.8-27B: Radiance (StillDeadcode/qwen3.8-27b-iq8r-dflash, the published .rad, int8 W8A8 + DFlash2 drafter +
# vision) against llama.cpp (the router preset qwen3.8-27B-q8-128k: unsloth Q8_0 + its MTP head, q8_0 KV, 128K, both
# cards), measured by ../radiance-q6/engine-bench.py from the client, greedy, thinking off ({"enable_thinking": false}).
#   llama:     the preset's settings on both cards; -np 1 single-stream tests, -np 4 for 1/2/4 streams
#   rad-tp2:   both cards (tp 2), 128K, bf16 KV, drafter on
#   rad-tp1:   R9700 alone, 128K, int8 KV (bf16 does not leave room at 128K), drafter on
#   rad-tp2-hp: both cards, int8 KV, host-pool-mib HP (default 4096): some weights in pinned RAM so the 16 GB card leaves room for KV
# KLD_REF=ref.json: score each arm with chat-kld.py (top-20) against that reference instead of timing it.
# ARMS (default "llama rad-tp2 rad-tp1"). Stops the router first, restarts it on exit. MemAvailable watchdog.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen38-27b-radiance; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py; KW='{"enable_thinking": false}'
LM=$HOME/llama.cpp/models; RAD=$HOME/radiance-models/qwen38-27b; F=qwen3.8-27b-iq8r-dflash.rad; PORT=8099; SRV=""; CTX=${CTX:-131072}
TPL=$REPO/templates/qwen38-late-system.jinja
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    [[ -n $SRV ]] && kill -9 $SRV; docker kill radiance-bench >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; docker rm -f radiance-bench >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in 0000:07:00.0 0000:03:00.0; do printf "%s:%dMiB " $c $(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used)/1048576 )); done; }
LFLAGS="--load-mode dio -ngl 99 -c $CTX -ub 512 -b 2048 -fa on -ctk q8_0 -ctv q8_0 --spec-type draft-mtp --chat-template-file $TPL --jinja"

llama() {  # np tests
  local np=$1 tests=$2
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  $HOME/llama.cpp/build/bin/llama-server -m $LM/Qwen3.8-27B-Q8_0.gguf $LFLAGS -np $np --port $PORT > $O/server-llama-np$np.log 2>&1 & SRV=$!
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "== llama -np $np $(date -u +%T); VRAM $(vram)"
  kill -0 $SRV 2>/dev/null || { echo "   llama did not load:"; tail -4 $O/server-llama-np$np.log; SRV=""; return; }
  python3 $EB --host http://127.0.0.1:$PORT --model qwen --kwargs "$KW" --tests $tests --json $O/llama-np$np.json 2>&1
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
}

radiance() {  # name gpus tp extra-yaml
  local name=$1 gpus=$2 tp=$3 extra=$4 y=$O/$1.radiance.yaml
  cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 512}
models:
  qwen38-27b:
    model: /models/$F
    tp: $tp
    max-model-len: $CTX
    max-num-seqs: 4
    prefix-cache-mib: 0
    vision-tower-placement: ram
$extra
YAML
  echo "== $name: gpus $gpus tp $tp $(date -u +%T)"
  docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=$gpus -v $RAD:/models:ro -v $y:/etc/radiance/radiance.yaml:ro \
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
    python3 $EB --host http://127.0.0.1:8060 --model qwen38-27b --kwargs "$KW" --tests decode,prefill,depth,conc \
      --json $O/$name.json 2>&1
    docker logs radiance-bench > $O/server-$name.log 2>&1
  else echo "radiance did not come up"; grep -E "^E|STOPPED" $O/server-$name.log | head -8 | cut -c1-300; fi
  docker rm -f radiance-bench >/dev/null 2>&1; sleep 2
}

for arm in ${ARMS:-rad-tp2-hp}; do
  case $arm in
    llama) if [[ -n ${KLD_REF:-} ]]; then
             FLAGS="-ngl 99 -np 1 -c 8192 -fa on --load-mode dio --chat-template-file $TPL --jinja" K=20 TEMPLATE_KWARGS="$KW" \
               python3 $REPO/benchmarks/chat-kld.py run qwen3.8-27B-Q8_0-llama Qwen3.8-27B-Q8_0.gguf $O/kld-llama.json --ref $KLD_REF 2>&1 | tail -2
             python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-llama.json
           else llama 1 decode,prefill,depth; llama 4 conc; fi ;;
    rad-tp2) radiance $arm 0,1 2 "    kv-cache-dtype: bf16" ;;
    rad-tp1) radiance $arm 1 1 "    kv-cache-dtype: i8" ;;
    rad-tp2-hp) radiance $arm 0,1 2 "    kv-cache-dtype: i8
    host-pool-mib: ${HP:-4096}" ;;
  esac
done
