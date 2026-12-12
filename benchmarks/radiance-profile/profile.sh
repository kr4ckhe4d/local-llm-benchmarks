#!/usr/bin/env bash
# Where a Qwen4 IQ6R decode token's time goes in Radiance (--profile-ops), to compare against the llama.cpp
# qwen4-decode trace (qwen4-llama-decode.md). Each arm loads twice: unprofiled (engine-bench decode, 4 prompts x 512
# tokens, greedy, thinking off) for the real speed, then with --profile-ops for the per-op table, which Radiance
# prints at shutdown (docker stop sends SIGTERM). Profiled speeds are not real speeds: timing syncs every launch.
#   tp1-nd:     R9700 alone, no drafter -- the same setup as the llama.cpp trace (R9700, plain decode)
#   tp2-router: the router's config (both cards, host pool 6.5 GiB, MTP drafter up to 6, n-gram table on NVMe)
# Arms ending -e4m3 set RADIANCE_HC_QUANT_E4M3=1: the hyper-connection mixing matrices (bf16 in the IQ6R, 8 MiB a
# connection, ~640 MiB a decode step) quantised to E4M3 rows at load, read by hc_write_read_e4m3. kld-* arms score the
# router config with ../chat-kld.py (top-20) against the Qwen4 BF16 chat reference (../qwen4-q6-quality).
# PROF_ONLY=1 skips the unprofiled loads. Stops the router first, restarts it on exit.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-profile; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py; IMG=${IMAGE:-stilldeadcode/radiance:2.9.0}
M=$HOME/radiance-models/iq6r; NG=/mnt/fast/radiance-ngram; CK=$HOME/radiance-models/checkpoints
cleanup() { docker rm -f radiance-prof >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3

REF=$REPO/benchmarks/qwen4-q6-quality/chat-ref-bf16.json
run() {  # name gpus tp extra-yaml profile(0/1) [kld]
  local name=$1 gpus=$2 tp=$3 extra=$4 prof=$5 kld=${6:-0} tag=$1; (( prof )) && tag=$1-prof
  local env=(); [[ $name == *-e4m3 ]] && env=(-e RADIANCE_HC_QUANT_E4M3=1)
  local y=$O/$tag.yaml
  cat > $y <<YML
server: {host: 127.0.0.1, port: 8060}
memory: {gpu-headroom-mib: 512}
models:
  qwen4-iq6r:
    model: $M/qwen4-35b-a3b-iq6r-mtp-ple8.rad
    tp: $tp
    ngram-placement: disk=$NG
    vision-tower-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 1
    max-model-len: 32768
    prefix-cache-mib: 0
    checkpoint-dir: $CK
$extra
YML
  (( prof )) && echo "    profile-ops: true" >> $y
  echo "== $tag $(date -u +%T)"
  docker run -d --name radiance-prof --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=$gpus -e RADIANCE_PROFILE_EVERY=1000000 "${env[@]}" \
    -v $M:$M:ro -v $NG:$NG:ro -v $CK:$CK -v $y:/etc/radiance/radiance.yaml:ro \
    $IMG --config /etc/radiance/radiance.yaml >/dev/null
  local ok=0; for i in $(seq 900); do
    curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && { ok=1; break; }
    docker ps -q -f name=radiance-prof | grep -q . || break; sleep 1; done
  echo "   up after ${i}s (ok=$ok)"
  if (( ok && kld )); then
    PORT=8060 K=20 FORCE_TEMP=0 python3 $REPO/benchmarks/chat-kld.py run $tag external $O/kld-$tag.json --ref $REF 2>&1 | tail -1
    python3 $REPO/benchmarks/chat-kld.py cmp $REF $O/kld-$tag.json
  elif (( ok )); then
    python3 $EB --host http://127.0.0.1:8060 --model qwen4-iq6r --tests decode --runs 1 --json $O/$tag.json 2>&1 | tail -1
  fi
  docker stop -t 120 radiance-prof >/dev/null; docker logs radiance-prof > $O/server-$tag.log 2>&1; docker rm -f radiance-prof >/dev/null
  grep -c 'per-op timing' $O/server-$tag.log | sed 's/^/   profile tables: /'
}
ND="    num-speculative-tokens: 0"
DR="    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on"
for arm in ${ARMS:-tp1-nd tp2-router}; do
  case $arm in
    tp1-nd-e4m3) run $arm 1 1 "$ND" 0; run $arm 1 1 "$ND" 1 ;;
    tp2-router-e4m3) run $arm 0,1 2 "$DR
    host-pool-mib: 6656" 0 ;;
    kld-router|kld-router-e4m3) run $arm 0,1 2 "$DR
    host-pool-mib: 6656" 0 1 ;;
    tp1-nd) (( ${PROF_ONLY:-0} )) || run $arm 1 1 "$ND" 0; run $arm 1 1 "$ND" 1 ;;
    tp2-router) (( ${PROF_ONLY:-0} )) || run $arm 0,1 2 "$DR
    host-pool-mib: 6656" 0; run $arm 0,1 2 "$DR
    host-pool-mib: 6656" 1 ;;
  esac
done
