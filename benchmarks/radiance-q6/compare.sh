#!/usr/bin/env bash
# Radiance vs llama.cpp on ONE R9700 (ROCm device 1), Qwen4-35B-A3B at ~6 bits, measured by engine-bench.py from the
# client. Successor of the 2026-12-07 IQ4 run (benchmarks/radiance, deleted; numbers in photon-scout/notes/background.md).
#   llama.cpp (fork, router build): UD-Q6_K_XL, f16 KV, MTP 2 drafts (the preset), -c LLAMA_CTX (default 81920, the
#     same as Radiance; 131072 does not fit on the R9700 alone with the MTP context), -np 1 for the single-stream
#     tests, then -np 4 for 1/2/4 streams.
#   Radiance: gostar77 IQ6R, native MTP, E4M3 PLE table in host RAM (-mtp-ple8), bf16 KV, 4 sequences.
#     radiance2: num-speculative-tokens 2, fixed (like for like with llama.cpp)
#     radiance6: the model card's serve flags (up to 6 drafts, adaptive depth, coupling)
# ARMS (default "radiance2 radiance6 branch"; "upstream" also works). RAD_CTX sets Radiance's max-model-len.
# Stops the router first and restarts it on exit. MemAvailable watchdog: kills the server under 3 GiB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-q6; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
M=$(ls $HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/*00001-of-*.gguf)
RAD=$HOME/radiance-models/iq6r; RADF=qwen4-35b-a3b-iq6r-mtp-ple8.rad; PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    pkill -9 -f "llama-server .*--port $PORT"; docker kill radiance-bench >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; docker rm -f radiance-bench >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
echo "== llama model $M, radiance $RAD/$RADF, out $O"

llama() {  # name bindir np ctx tests
  local name=$1 bin=$2 np=$3 ctx=$4 tests=$5
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  HIP_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU \
    -ngl 99 --fit off -c $ctx -fa on -ctk f16 -ctv f16 -ub 1024 -b 2048 -np $np --spec-type draft-mtp --spec-draft-n-max 2 \
    --port $PORT > $O/server-$name-np$np.log 2>&1 & SRV=$!
  for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "== $name -np $np -c $ctx $(date -u +%T)"
  kill -0 $SRV 2>/dev/null || { echo "   $name did not load:"; tail -4 $O/server-$name-np$np.log; SRV=""; return; }
  python3 $D/engine-bench.py --host http://127.0.0.1:$PORT --model qwen4 --tests $tests --json $O/$name-np$np.json 2>&1
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
}

radiance() {  # name, extra yaml lines
  local name=$1 extra=$2 y=$O/$1.radiance.yaml
  cat > $y <<EOF
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 768}
models:
  qwen4-iq6r:
    model: /models/$RADF
    tp: 1
    ngram-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 4
    max-model-len: ${RAD_CTX:-81920}
    prefix-cache-mib: 0          # host RAM is the limit: 19 GiB pinned n-gram table + pools + 4 GiB spare on a 30 GB PC
    checkpoint-slots: 0
$extra
EOF
  echo "== $name $(date -u +%T)"
  docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=1 -v $RAD:/models:ro -v $y:/etc/radiance/radiance.yaml:ro \
    stilldeadcode/radiance:latest --config /etc/radiance/radiance.yaml >/dev/null
  local ok=0; for i in $(seq 1200); do
    curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && { ok=1; break; }
    docker ps -q -f name=radiance-bench | grep -q . || break; sleep 1; done
  echo "   up after ${i}s (ok=$ok)"
  docker logs radiance-bench > $O/server-$name.log 2>&1
  if (( ok )); then
    python3 $D/engine-bench.py --host http://127.0.0.1:8060 --model qwen4-iq6r --tests decode,prefill,depth,conc \
      --json $O/$name.json 2>&1
    docker logs radiance-bench > $O/server-$name.log 2>&1
  else echo "radiance did not come up"; tail -30 $O/server-$name.log; fi
  docker rm -f radiance-bench >/dev/null 2>&1
}

for arm in ${ARMS:-radiance2 radiance6 branch}; do
  case $arm in
    branch|upstream)
      bin=$HOME/llama.cpp/build/bin; [[ $arm == upstream ]] && bin=/mnt/fast/q8-ab/upstream/build/bin
      llama $arm $bin 1 ${LLAMA_CTX:-81920} decode,prefill,depth
      llama $arm $bin 4 ${LLAMA_CTX:-81920} conc ;;
    radiance2) radiance radiance2 "    num-speculative-tokens: 2" ;;
    radiance6) radiance radiance6 "    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on" ;;
  esac
done
