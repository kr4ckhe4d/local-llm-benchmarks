#!/usr/bin/env bash
# Muse Glimmer 1.5 30B Uncensored (AtomicChat GGUF): llama.cpp against Radiance builds converted here (convert.sh),
# measured by ../radiance-q6/engine-bench.py from the client, greedy, reasoning effort low (Glimmer has no off level).
#   llama-q8-df:    AtomicChat Q8_0 + Meta's DFlash-2 drafter GGUF (15 drafted, as the router's Glimmer preset), both cards
#                   split by layers (Q8_0 + KV does not fit the R9700 alone; DFlash-2 asserts with the tensor split)
#   llama-q4-df:    AtomicChat Q4_K_M + the same drafter on the R9700 alone, as the router's Glimmer preset runs Meta's INT4
#   llama-q8-ts:    Q8_0, both cards, tensor split even, no drafter
# Radiance 2.9.0 cannot compile Meta's 1.5 chat template ("is sameas false"): muse15-radiance.jinja is it with only that syntax
# fixed, set by override-chat-template and copied next to the .rad files.
#   rad-<build>-tp1 / -tp2 [-kv8][-ad][-nd]: a .rad from $RAD on the R9700 alone / both cards, Meta's DFlash2 drafter on;
#                   kv8: int8 KV cache, ad: draft-window adaptive, nd: drafter off. Build w4a8h8 = w4a8 + int8 lm_head sidecar.
# EXTRA_YAML: more model keys (indented 4) for every Radiance arm. ARMS lists the arms. Stops the router first, restarts it on exit. MemAvailable watchdog kills the server under 3 GiB.
# KLD_REF=ref.json: score each arm with chat-kld.py (top-20) against that reference instead of timing it.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/glimmer-uncensored-radiance; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py; KW='{"reasoning_effort": "low"}'
SRC=$HOME/hf-src/glimmer-uncensored; DF=$HOME/llama.cpp/models/muse-glimmer-1.5/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
RAD=${RAD:-/mnt/fast/radiance-models/glimmer-uncensored}; PORT=8099; SRV=""; CTX=${CTX:-131072}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    [[ -n $SRV ]] && kill -9 $SRV; docker kill radiance-bench >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; docker rm -f radiance-bench >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in 0000:07:00.0 0000:03:00.0; do printf "%s:%dMiB " $c $(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used)/1048576 )); done; }
LFLAGS="--load-mode dio -ngl 99 --fit off -c $CTX -fa on --jinja"

llama() {  # name np tests extra-flags...
  local name=$1 np=$2 tests=$3; shift 3
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  $HOME/llama.cpp/build/bin/llama-server -m $SRC/Muse-Glimmer-1.5-30B-Uncensored-${LQ:-Q8_0}.gguf $LFLAGS -np $np --port $PORT "$@" \
    > $O/server-$name-np$np.log 2>&1 & SRV=$!
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "== $name -np $np $(date -u +%T); VRAM $(vram)"
  kill -0 $SRV 2>/dev/null || { echo "   llama did not load:"; tail -4 $O/server-$name-np$np.log; SRV=""; return; }
  python3 $EB --host http://127.0.0.1:$PORT --model glimmer --kwargs "$KW" --tests $tests --json $O/$name-np$np.json 2>&1
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
}

radiance() {  # name file tp gpus extra-yaml
  local name=$1 f=$2 tp=$3 gpus=$4 extra=$5 y=$O/$1.radiance.yaml
  cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 768}
models:
  glimmer:
    model: /models/$f
    tp: $tp
    kv-cache-dtype: ${KVD:-bf16}
    max-model-len: $CTX
    max-num-seqs: 4
    prefix-cache-mib: 0
    override-chat-template: /models/muse15-radiance.jinja
$extra
${EXTRA_YAML:-}
YAML
  echo "== $name: $f tp $tp $(date -u +%T)"
  docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=$gpus -v $RAD:/models:ro -v $y:/etc/radiance/radiance.yaml:ro \
    ${IMAGE:-stilldeadcode/radiance:2.9.0} --config /etc/radiance/radiance.yaml >/dev/null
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
    python3 $EB --host http://127.0.0.1:8060 --model glimmer --kwargs "$KW" --tests ${TESTS:-decode,prefill,depth,conc} \
      --json $O/$name.json 2>&1
    docker logs radiance-bench > $O/server-$name.log 2>&1
  else echo "radiance did not come up"; grep -E "^E|error|rror:" $O/server-$name.log | head -8 | cut -c1-300; fi
  docker rm -f radiance-bench >/dev/null 2>&1; sleep 2
}

for arm in ${ARMS:?set ARMS}; do
  case $arm in
    llama-q4-df) LQ=Q4_K_M llama $arm 1 ${TESTS:-decode,prefill,depth} -dev ROCm1 --model-draft $DF --spec-type draft-dflash2 --spec-draft-n-max 15
                 [[ -z ${TESTS:-} ]] && LQ=Q4_K_M llama $arm 4 conc -dev ROCm1 --model-draft $DF --spec-type draft-dflash2 --spec-draft-n-max 15 ;;
    llama-q8-df) llama $arm 1 ${TESTS:-decode,prefill,depth} --model-draft $DF --spec-type draft-dflash2 --spec-draft-n-max 15 -sm layer -dev ROCm0,ROCm1
                 [[ -z ${TESTS:-} ]] && llama $arm 4 conc --model-draft $DF --spec-type draft-dflash2 --spec-draft-n-max 15 -sm layer -dev ROCm0,ROCm1 ;;
    llama-q8-ts) llama $arm 1 ${TESTS:-decode,prefill,depth} -sm tensor -ts 1,1 -dev ROCm0,ROCm1
                 [[ -z ${TESTS:-} ]] && llama $arm 4 conc -sm tensor -ts 1,1 -dev ROCm0,ROCm1 ;;
    rad-*)
      # suffixes, in this order: -kv8 (kv-cache-dtype i8), -vr (vision tower in host RAM), -ad (draft-window adaptive), -nd (drafter off)
      b=${arm#rad-}; nd=""; KVD=bf16
      [[ $b == *-nd ]] && { nd="    num-speculative-tokens: 0"; b=${b%-nd}; }
      [[ $b == *-ad ]] && { nd="$nd
    draft-window: adaptive"; b=${b%-ad}; }
      [[ $b == *-vr ]] && { nd="$nd
    vision-tower-placement: ram"; b=${b%-vr}; }
      [[ $b == *-kv8 ]] && { KVD=i8; b=${b%-kv8}; }
      tp=${b##*-tp}; b=${b%-tp*}
      # <build>h8 (w4a8h8, iq4r-v4h8): the container with its bf16 lm_head swapped for int8 by a rad-sidecar (head-i8.recipe)
      [[ $b == *h8 ]] && { b=${b%h8}; nd="$nd
    weight-sidecar: /models/glimmer-unc-$b-head-i8.sidecar.rad"; }
      if [[ $tp == 1 ]]; then radiance $arm glimmer-unc-$b.rad 1 1 "$nd"; else radiance $arm glimmer-unc-$b.rad 2 0,1 "    tp-wire: exact
$nd"; fi ;;
  esac
done
