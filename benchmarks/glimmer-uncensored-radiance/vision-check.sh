#!/usr/bin/env bash
# Image check for the IQ4R-V4 + int8 head on both cards with the vision tower in RAM (run-iq4r yaml). Router stopped, restarted on exit.
trap 'docker rm -f radiance-bench >/dev/null 2>&1; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || /home/nipuna/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
/home/nipuna/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
docker run -d --name radiance-bench --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  -e ROCR_VISIBLE_DEVICES=0,1 -v /mnt/fast/radiance-models/glimmer-uncensored:/models:ro -v /home/nipuna/code/local-llm-benchmarks/benchmarks/glimmer-uncensored-radiance/run-iq4r/rad-iq4r-v4h8-tp2-vr-ad.radiance.yaml:/etc/radiance/radiance.yaml:ro \
  stilldeadcode/radiance:2.9.0 --config /etc/radiance/radiance.yaml >/dev/null
for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && break; sleep 1; done
python3 - <<'PY'
import base64, json, time, urllib.request
img = base64.b64encode(open("/home/nipuna/code/local-llm-benchmarks/benchmarks/vision-probe.png", "rb").read()).decode()
body = {"model": "glimmer", "max_tokens": 12000, "temperature": 0, "reasoning_effort": "low",
        "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}},
          {"type": "text", "text": "Read the code at the top, name the three shapes left to right with their colours, and answer the sum."}]}]}
t = time.time()
r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8060/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300))
print(f"{time.time()-t:.1f} s:", r["choices"][0]["message"]["content"])
PY
