#!/usr/bin/env bash
# Inkling 2 Mini: Radiance (gostar77 int8 + DSpark .rad) against llama.cpp (unsloth UD-Q8_K_XL, the router build), measured
# by ../radiance-q6/engine-bench.py from the client, greedy, reasoning_effort 0 (the router preset's default).
#   llama:     the router preset's settings on the R9700 alone (ROCm device 1): 128K, f16 KV, -ub 512, no drafter
#              (none exists for Inkling in llama.cpp); -np 1 for the single-stream tests, -np 4 for 1/2/4 streams.
#   rad-tp1:   R9700 alone, 128K, bf16 KV, DSpark drafter up to 7 on an adaptive window (the model card's serve flags)
#   rad-tp1-nd: the same without the drafter (num-speculative-tokens 0), like for like with llama.cpp
#   rad-tp2:   both cards (tp 2, tp-wire exact as the card measured), drafter on
#   i8p-*:     the gostar77 int8 + DSpark build on 2.8.0 with a patched inkling2 plugin (kr4ckhe4d/radiance branch
#              inkling-dspark-ignore: the DSpark refusal turned into a warning, the drafter left unread), so no drafter.
#              PLUGIN mounts that .so over the image's; SMOKE=1 asks two questions instead of timing.
# IMAGE overrides the container image (the DSpark build needs stilldeadcode/radiance:2.3.0: 2.4.0 dropped that drafter).
# KLD_REF=chat-ref.json: score each arm with chat-kld.py (top-20) against that reference instead of timing it.
# ARMS (default "llama rad-tp1 rad-tp1-nd rad-tp2"). Stops the router first, restarts it on exit.
# MemAvailable watchdog: kills the server under 3 GiB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/inkling-radiance; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py; KW=${KW:-'{"reasoning_effort": 0}'}  # the PR #586 image wants a string: KW='{"reasoning_effort": "none"}' EFFORT=none
M=$HOME/llama.cpp/models/Inkling-2-Mini/Inkling-2-Mini-UD-Q8_K_XL.gguf
RAD=$HOME/radiance-models/inkling-i8; RADF=inkling2-mini-i8-vl-dspark.rad; IQ4=$HOME/radiance-models/inkling-iq4r; U6=/mnt/fast/radiance-models/inkling-u6; U6F=inkling2-mini-i8-u6e-dflash2.rad  # text-only file, deleted 2026-12-12 (the router serves the -vl one); PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    [[ -n $SRV ]] && kill -9 $SRV; docker kill radiance-bench >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; docker rm -f radiance-bench >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in 0000:07:00.0 0000:03:00.0; do printf "%s:%dMiB " $c $(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used)/1048576 )); done; }
echo "== llama $M, radiance $RAD/$RADF, out $O"

llama() {  # np tests
  local np=$1 tests=$2
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  HIP_VISIBLE_DEVICES=1 $HOME/llama.cpp/build/bin/llama-server -m $M --load-mode dio -ngl 99 --fit off -c 131072 -fa on \
    -ctk f16 -ctv f16 -ub 512 -np $np --port $PORT > $O/server-llama-np$np.log 2>&1 & SRV=$!
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "== llama -np $np $(date -u +%T); VRAM $(vram)"
  kill -0 $SRV 2>/dev/null || { echo "   llama did not load:"; tail -4 $O/server-llama-np$np.log; SRV=""; return; }
  python3 $EB --host http://127.0.0.1:$PORT --model inkling --kwargs "$KW" --tests $tests --json $O/llama-np$np.json 2>&1
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
}

radiance() {  # name gpus tp extra-yaml [image] [dir] [file]
  local name=$1 gpus=$2 tp=$3 extra=$4 img=${5:-${IMAGE:-stilldeadcode/radiance:latest}} RAD=${6:-$RAD} RADF=${7:-$RADF}
  local y=$O/$1.radiance.yaml pm=()
  [[ -n ${PLUGIN:-} ]] && pm=(-v $PLUGIN:/opt/radiance/share/radiance/architectures/inkling2.so:ro)
  cat > $y <<EOF
server: {host: 0.0.0.0, port: 8060, kernels: libr4d}
memory: {gpu-headroom-mib: 768}
models:
  inkling2-mini:
    model: /models/$RADF
    tp: $tp
    kv-cache-dtype: bf16
    max-model-len: 131072
    max-num-seqs: 4
${VTP-    vision-tower-placement: ram}
    prefix-cache-mib: 0
$extra
EOF
  echo "== $name: $img, $RADF $(date -u +%T)"
  docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=$gpus "${pm[@]}" -v $RAD:/models:ro -v $y:/etc/radiance/radiance.yaml:ro \
    $img --config /etc/radiance/radiance.yaml >/dev/null
  local ok=0; for i in $(seq 1200); do
    curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && { ok=1; break; }
    docker ps -q -f name=radiance-bench | grep -q . || break; sleep 1; done
  echo "   up after ${i}s (ok=$ok); VRAM $(vram); locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  docker logs radiance-bench > $O/server-$name.log 2>&1
  if (( ok )) && [[ -n ${SMOKE:-} ]]; then
    # SMOKE_VARIANTS: JSON objects merged into each request, one line each (default: $KW as chat_template_kwargs, as
    # engine-bench sends it; EFFORT=x sends a top-level reasoning_effort string instead)
    while IFS= read -r v; do [[ -z $v ]] && continue; echo "   variant $v"
    for q in "What is 17 times 23? Answer with the number only." "Name the capital of Australia and one fact about it, in one sentence."; do
      curl -s -m 300 http://127.0.0.1:8060/v1/chat/completions -H 'Content-Type: application/json' -d "$(python3 -c 'import json,sys; b={"model":"inkling2-mini","messages":[{"role":"user","content":sys.argv[1]}],"max_tokens":200,"temperature":0}; b.update(json.loads(sys.argv[2])); print(json.dumps(b))' "$q" "$v")" \
        | python3 -c 'import json,sys; r=sys.stdin.read(); d=json.loads(r) if r.strip().startswith("{") else {}; m=(d.get("choices") or [{}])[0].get("message"); print("   ->", repr((m.get("content") or "")[:300]), d.get("usage",{}).get("completion_tokens"), "reasoning chars", len(m.get("reasoning_content") or ""), repr((m.get("reasoning_content") or "")[:120])) if m else print("   !! no reply:", r[:600])'
    done; done <<< "${SMOKE_VARIANTS:-$(python3 -c 'import json,sys; e=sys.argv[1]; print(json.dumps({"reasoning_effort": e} if e else {"chat_template_kwargs": json.loads(sys.argv[2])}))' "${EFFORT:-}" "$KW")}"
    docker logs radiance-bench > $O/server-$name.log 2>&1
  elif (( ok )) && [[ -n ${KLD_REF:-} ]]; then
    PORT=8060 K=20 FORCE_TEMP=0 TEMPLATE_KWARGS="$KW" python3 $REPO/benchmarks/chat-kld.py run $name external $O/kld-$name.json \
      --ref $KLD_REF 2>&1 | tail -2
    python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-$name.json
  elif (( ok )); then
    python3 $EB --host http://127.0.0.1:8060 --model inkling2-mini --kwargs "$KW" --tests decode,prefill,depth,conc \
      --json $O/$name.json 2>&1
    docker logs radiance-bench > $O/server-$name.log 2>&1
  else echo "radiance did not come up"; grep -E "^E" $O/server-$name.log | head -8 | cut -c1-300; fi
  docker rm -f radiance-bench >/dev/null 2>&1; sleep 2
}

DRAFT="    num-speculative-tokens: 7
    draft-window: adaptive"
for arm in ${ARMS:-llama rad-tp1 rad-tp1-nd rad-tp2}; do
  case $arm in
    llama) if [[ -n ${KLD_REF:-} ]]; then
             HIP_VISIBLE_DEVICES=1 K=20 TEMPLATE_KWARGS="$KW" python3 $REPO/benchmarks/chat-kld.py run inkling-UD-Q8_K_XL \
               Inkling-2-Mini/Inkling-2-Mini-UD-Q8_K_XL.gguf $O/kld-llama.json --ref $KLD_REF 2>&1 | tail -2
             python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-llama.json
           else llama 1 decode,prefill,depth; llama 4 conc; fi ;;
    rad-tp1) radiance $arm 1 1 "$DRAFT" ;;
    rad-tp1-nd) radiance $arm 1 1 "    num-speculative-tokens: 0" ;;
    rad-tp2) radiance $arm 0,1 2 "$DRAFT
    tp-wire: exact" ;;
    # the DSpark int8 build on the last release that serves its drafter
    i8-23-tp1) radiance $arm 1 1 "$DRAFT" stilldeadcode/radiance:2.3.0 ;;
    i8-23-tp1-nd) radiance $arm 1 1 "    num-speculative-tokens: 0" stilldeadcode/radiance:2.3.0 ;;
    i8-23-tp2) radiance $arm 0,1 2 "$DRAFT
    tp-wire: exact" stilldeadcode/radiance:2.3.0 ;;
    # the same int8 build on 2.8.0 with the patched plugin (no drafter)
    i8p-tp1) PLUGIN=${PLUGIN:-$HOME/radiance-models/plugins/inkling2-dspark-ignore/inkling2.so} radiance $arm 1 1 "    num-speculative-tokens: 0" ;;
    i8p-tp2) PLUGIN=${PLUGIN:-$HOME/radiance-models/plugins/inkling2-dspark-ignore/inkling2.so} radiance $arm 0,1 2 "    num-speculative-tokens: 0" ;;
    # the same int8 build on a local image of Codeberg PR #586 (2026-11-23, dspark-build/build.sh), the tree the
    # model card names (int8 attention, NVFP4 experts, DSpark); DS_IMAGE=radiance:dspark-17b556d9 refuses the file
    ds-tp1) radiance $arm 1 1 "$DRAFT" ${DS_IMAGE:-radiance:dspark-pr586} ;;
    ds-tp1-nd) radiance $arm 1 1 "    num-speculative-tokens: 0" ${DS_IMAGE:-radiance:dspark-pr586} ;;
    ds-tp2) radiance $arm 0,1 2 "$DRAFT
    tp-wire: exact" ${DS_IMAGE:-radiance:dspark-pr586} ;;
    # int8 attention + 6-bit IQR experts (uncalibrated) + DFlash2, converted here for the current release
    # (convert/convert-u6.sh, 2026-12-12); text only, so no vision-tower-placement (VTP=)
    u6-tp1) VTP= radiance $arm 1 1 "$DRAFT" "" $U6 $U6F ;;
    u6-tp1-nd) VTP= radiance $arm 1 1 "    num-speculative-tokens: 0" "" $U6 $U6F ;;
    u6-tp2) VTP= radiance $arm 0,1 2 "$DRAFT
    tp-wire: exact" "" $U6 $U6F ;;
    # StillDeadcode's IQ4R-V4 with incoai's DFlash2 drafter, on the current release
    iq4-tp1) radiance $arm 1 1 "$DRAFT" "" $IQ4 inkling-2-mini-iq4r-v4.rad ;;
    iq4-tp1-nd) radiance $arm 1 1 "    num-speculative-tokens: 0" "" $IQ4 inkling-2-mini-iq4r-v4.rad ;;
    iq4-tp2) radiance $arm 0,1 2 "$DRAFT" "" $IQ4 inkling-2-mini-iq4r-v4.rad ;;
  esac
done
