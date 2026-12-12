#!/usr/bin/env bash
# Score the four huihui builds against their BF16 references (chatref.sh, Modal H200) with chat-kld.py, top-20, as
# ../qwen38-27b-radiance/compare.sh and ../inkling-radiance/compare.sh scored the stock builds.
#   Radiance arms: the router presets as served (loaded through the router, then scored on the child's own port).
#   llama.cpp arms: the GGUF files on the router build, f16 KV, 8K context (chat-kld.py's defaults), router stopped.
# ./kld.sh [q38|inkling ...]   (default both); results kld-<arm>.json, summary kld.log
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/huihui-radiance; CK=$REPO/benchmarks/chat-kld.py
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1' EXIT
router_up() { curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || { $REPO/switch-model.sh router nothink >/dev/null 2>&1
  for i in $(seq 60); do curl -sf -m2 http://127.0.0.1:8090/health >/dev/null && break; sleep 2; done; }; }
rad() {  # arm preset (unused) kwargs ref
  router_up
  curl -s -m 900 http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' \
    -d "{\"model\":\"$2\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"max_tokens\":16}" >/dev/null
  # the router starts the child on a port of its own (the yaml's port is not used): find it by the preset name
  local port; port=$(ps -eo args | grep 'radiance-child.py' | grep -- "--alias $2 " | grep -o -- '--port [0-9]*' | awk '{print $2}' | head -1)
  echo "== $1 (router preset $2, child port $port)"
  PORT=$port K=20 FORCE_TEMP=0 TEMPLATE_KWARGS="$4" python3 $CK run $1 external $D/kld-$1.json --ref $5 2>&1 | tail -1
  python3 $CK cmp $5 $D/kld-$1.json
}
llama() {  # arm file kwargs ref extra-flags
  $REPO/switch-model.sh stop >/dev/null 2>&1; sleep 3
  echo "== $1 ($2)"
  EXTRA="$5" K=20 TEMPLATE_KWARGS="$3" python3 $CK run $1 $2 $D/kld-$1.json --ref $4 2>&1 | tail -1
  python3 $CK cmp $4 $D/kld-$1.json
}
for w in ${@:-q38 inkling}; do case $w in
q38) R=$D/chat-ref-bf16-q38.json; KW='{"enable_thinking": false}'
     llama q38-q6-llama Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf "$KW" $R \
       "--chat-template-file $REPO/templates/qwen38-late-system.jinja --jinja"
     rad q38-iq8r-rtn-radiance huihui-qwen3.8-27B-abliterated-radiance-iq8r-128k 8061 "$KW" $R ;;
inkling) R=$D/chat-ref-bf16-inkling.json; KW='{"reasoning_effort": 0}'
     llama inkling-q8-llama Huihui-Inkling-2-Mini-abliterated-Q8_0.gguf "$KW" $R "-dev ROCm0,ROCm1 -ts 1,6"
     rad inkling-u6e-radiance huihui-inkling-2-mini-abliterated-radiance-u6e-128k 8060 "$KW" $R ;;
esac; done 2>&1 | tee -a $D/kld.log
