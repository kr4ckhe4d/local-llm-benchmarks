#!/usr/bin/env bash
# huihui-ai/Huihui-Qwen4-35B-A3B-abliterated (BF16, abliterated layers 3-31) to Radiance 2.9.0 IQ8R, 2026-12-12:
# the IQ8R recipe StillDeadcode's router container uses (data-free rotated int8, HC mixing weights E4M3, bf16 vision
# tower), with RadixArk's DFlash2 drafter bundled (--draft-model), so it serves like qwen4-35B-A3B-radiance-iq8r-128k.
# The huihui repo has no tokenizer-compat/ (which the converter auto-discovers); it is copied in from
# Qwen/Qwen4-35B-A3B@c93e56b8. Quantisers run on the CPU (RTN needs no GPU); the router is stopped for the run (RAM)
# and restarted on exit, with a MemAvailable watchdog as in benchmarks/inkling-radiance/convert/convert-u6.sh.
set -u
REPO=$HOME/code/local-llm-benchmarks
SRC=${SRC:-/mnt/fast/hf}; CK=Huihui-Qwen4-35B-A3B-abliterated
OUT=${OUT:-$HOME/radiance-models/huihui-qwen4-iq8r}; IMG=${IMG:-stilldeadcode/radiance:2.9.0}
RD=$HOME/code/radiance/data/recipes   # Radiance 2.9.0 (acd90986), the image's version
# the drafter's rules first (dflash.*: rotated int8, its 2-bit draft head), then the IQ8R target recipe
mkdir -p $OUT
[[ -d $SRC/$CK/tokenizer-compat ]] || cp -r $SRC/qwen4-tokcompat/tokenizer-compat $SRC/$CK/
n=$(ls $SRC/$CK/model-*-of-00033.safetensors 2>/dev/null | wc -l); (( n == 33 )) || { echo "only $n of 33 shards"; exit 1; }
( while sleep 1; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then
    echo "MemAvailable ${a}kB, killing rad-convert" >&2; docker kill rad-convert >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f rad-convert >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
cp $RD/qwen4-35b-a3b-df2.recipe $RD/qwen4-35b-a3b-iq8r.recipe $OUT/
echo "== convert $(date -u +%T) $IMG"
docker run --rm --name rad-convert --memory 22g --memory-swap 22g \
  -v $SRC:/src:ro -v $OUT:/out -v $RD:/r:ro --entrypoint /opt/radiance/bin/rad-convert \
  $IMG /src/$CK -o /out/huihui-qwen4-35b-a3b-iq8r-df2.rad --recipe /r/qwen4-35b-a3b-df2.recipe --recipe /r/qwen4-35b-a3b-iq8r.recipe \
  --draft-model /src/Qwen4-35B-A3B-Dflash2 --max-ctx 200000 ${EXTRA:-}
echo "== exit $? $(date -u +%T)"; ls -la $OUT
