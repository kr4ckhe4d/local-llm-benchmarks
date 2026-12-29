#!/usr/bin/env bash
# Tests of the Radiance builds of huihui's Glimmer, set up as the router serves its Glimmer (both cards, 256K). Usage: test.sh ref | serve
# serve reads RADF (the .rad, its sidecar beside it; default the first build), OUT (results folder, default run) and TESTS (default all but kld4, a quick
# look at the accuracy with four prompts at once)
#   ref    huihui's own Q8_0 on llama.cpp, both cards: the reference for the accuracy check
#   serve  Radiance: accuracy (KLD) first, then speed, picture + tools, the 24 questions, saved coding turns (three passes)
set -u
B=$(cd "$(dirname "$0")/../.." && pwd); D=$B/huihui-glimmer/radiance; O=$D/${OUT:-run}; mkdir -p $O; KW='{"reasoning_effort": "low"}'
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
case $1 in
  ref) K=20 TEMPLATE_KWARGS="$KW" EXTRA="-dev ROCm0,ROCm1 -sm layer" python3 $B/chat-kld.py run huihui-glimmer-Q8_0 ${Q8:?} $D/chat-ref-q8-k20.json ;;
  serve)
    RADF=${RADF:-/mnt/fast/radiance-models/huihui-glimmer/huihui-glimmer-iq4r-v4.rad}; T=" ${TESTS:-kld speed vision refusals replay} "
    sed "s#^    model: .*#    model: $RADF#; s#^    weight-sidecar: .*#    weight-sidecar: ${RADF%.rad}-fast-heads.sidecar.rad#" $D/huihui-glimmer.yaml > $O/config.yaml
    H=http://127.0.0.1:8061; trap 'docker logs hh-test > $O/server.log 2>&1; docker rm -f hh-test >/dev/null 2>&1; rm -f $B/huihui-glimmer/.vt.py; echo "== stopped $(date +%T)"' EXIT
    docker run -d --name hh-test --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
      --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" -e ROCR_VISIBLE_DEVICES=0,1 -v /mnt/fast:/mnt/fast:ro -v $HOME/radiance-models:$HOME/radiance-models:ro \
      -v $O/config.yaml:/etc/radiance/radiance.yaml:ro radiance:glimmer-whole-runs --config /etc/radiance/radiance.yaml >/dev/null
    for i in $(seq 300); do curl -sf -m2 $H/health >/dev/null && break; docker ps -q -f name=hh-test | grep -q . || { echo "FAILED to start"; docker logs hh-test 2>&1 | grep -E '^E' | head; exit 1; }; sleep 1; done
    echo "== up after ${i}s $(date +%T)"
    export PORT=8061 K=20 FORCE_TEMP=0 TEMPLATE_KWARGS="$KW"
    if [[ $T == *" kld4 "* ]]; then PARALLEL=4 python3 $B/chat-kld.py run huihui-glimmer-radiance-IQ4R-V4 external $O/kld4.json --ref $D/chat-ref-q8-k20.json 2>&1 | tail -1; python3 $B/chat-kld.py cmp $D/chat-ref-q8-k20.json $O/kld4.json | tee $O/kld4.txt; fi
    if [[ $T == *" kld "* ]]; then python3 $B/chat-kld.py run huihui-glimmer-radiance-IQ4R-V4 external $O/kld.json --ref $D/chat-ref-q8-k20.json 2>&1 | tail -1; python3 $B/chat-kld.py cmp $D/chat-ref-q8-k20.json $O/kld.json | tee $O/kld.txt; fi
    [[ $T == *" speed "* ]] && python3 $B/radiance-q6/engine-bench.py --host $H --model huihui-glimmer --kwargs "$KW" --tests decode,prefill,depth --depths 2048,32768,65536 --json $O/speed.json 2>&1 | tee $O/speed.txt
    [[ $T == *" vision "* ]] && sed "s#http://127.0.0.1:8090#$H#" $B/glimmer-1.5/vision-tools.py > $B/huihui-glimmer/.vt.py && python3 $B/huihui-glimmer/.vt.py huihui-glimmer 2>&1 | tee $O/vision-tools.txt
    [[ $T == *" refusals "* ]] && python3 $B/huihui-glimmer/refusals-think.py $H huihui-glimmer $O/refusals.json 2>&1 | tee $O/refusals.txt
    [[ $T == *" replay "* ]] && for r in 1 2 3; do python3 $B/mistral5-nano/radiance/replay-bench.py --host $H --model huihui-glimmer --turns 6 --max-tokens 800 --rep $r --json $O/replay-$r.json 2>&1 | tail -4 | tee -a $O/replay.txt; done ;;
esac
echo "TEST $1 finished $(date +%T)"
