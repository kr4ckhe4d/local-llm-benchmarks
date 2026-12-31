#!/bin/bash
# the new preset through the router itself (../radiance-213/router-live.sh), asked for by an old name first; then from it to the default Qwen4 and back
D=$(cd "$(dirname "$0")" && pwd); O=$D/router-20261231; M=qwen4-35B-A3B-radiance-iq8r-256k
"$D/../radiance-213/router-live.sh" $M "$O" qwen4-35B-A3B-radiance-iq8r-128k
python3 - <<'PY' | tee "$O/switch.txt"
import json, time, urllib.request
for m in ("qwen4-35B-A3B-radiance-iq6r-256k", "qwen4-35B-A3B-radiance-iq8r-256k"):
    b = {"model": m, "messages": [{"role": "user", "content": "What is 17*23? Answer with the number only."}], "max_tokens": 12288, "temperature": 0, "reasoning_effort": "none"}; t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
    print(f"changed to {m}: {r['choices'][0]['message']['content']!r} after {time.time() - t:.1f} s", flush=True)
PY
