#!/bin/bash
# Hyperloom on Radiance (Qwen4-35B-A3B IQ6R, both cards): container setup and session launch.
#   launch.sh container   start the hyperloom-radiance container and install Hyperloom in it (idempotent)
#   launch.sh test        one entrypoint run by hand (the gate calibration): stops the router, restarts it after
#   launch.sh run HOURS   launch a session, detached; stop the router first (switch-model.sh stop)
# The container runs with --init, so a finished session is reaped (a `tail` PID 1 left zombies that fooled kill -0).
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
REPO=$HOME/code/Hyperloom; RAD=$HOME/code/radiance; DATA=/mnt/fast/hyperloom
M=$HOME/radiance-models/iq6r; CK=$HOME/radiance-models/checkpoints; NG=/mnt/fast/radiance-ngram
C=hyperloom-radiance; LLB=$HOME/code/local-llm-benchmarks
ex() { docker exec -e ROCR_VISIBLE_DEVICES=0,1 "$C" "$@"; }

container() {
    if ! docker ps -q -f name="^$C$" | grep -q .; then
        docker rm -f "$C" >/dev/null 2>&1 || true
        CA=/etc/ssl/certs/ca-certificates.crt
        docker run -d --name "$C" --init --network host --ipc host \
            --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
            --group-add "$(getent group video | cut -d: -f3)" --group-add "$(getent group render | cut -d: -f3)" \
            --ulimit memlock=-1 --shm-size 16g \
            -e ROCR_VISIBLE_DEVICES=0,1 -e SSL_CERT_FILE=/etc/hyperloom/host-ca.pem \
            -e NODE_EXTRA_CA_CERTS=/etc/hyperloom/host-ca.pem -e PATH=/opt/hl/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
            -v "$CA:/etc/hyperloom/host-ca.pem:ro" \
            -v "$REPO:$REPO" -v "$DATA:$DATA" -v "$RAD:$RAD:ro" -v "$D/scripts:$D/scripts:ro" \
            -v "$M:$M:ro" -v "$CK:$CK" -v "$NG:$NG:ro" \
            -w "$REPO" hyperloom-radiance sleep infinity > /dev/null
    fi
    if ! ex test -x /opt/hl/bin/hyperloom; then
        ex python3 -m venv /opt/hl
        ex /opt/hl/bin/pip install -q -e "$REPO[llm,forge]"
    fi
    ex sh -c 'cd '"$REPO"' && python -c "import hyperloom, claude_agent_sdk; print(\"hyperloom ok\")"'
}

case "${1:-}" in
    container) container ;;
    test)
        container
        "$LLB/switch-model.sh" stop > /dev/null; sleep 3
        trap '"$LLB/switch-model.sh" router > /dev/null 2>&1; echo "router restarted"' EXIT
        O=$DATA/radiance-manual/$(date -u +%Y%m%dT%H%M%S); ex mkdir -p "$O"
        ex env FRAMEWORK_REPO_PATH="$RAD" RESULT_DIR="$O" TP=2 PROFILE="${PROFILE:-0}" bash "$D/scripts/custom_r9700.sh"
        ex cat "$O/inferencex_result.json" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["output_throughput"], json.dumps(d["quality_gate"]))'
        ;;
    run)
        H=${2:?hours}
        container
        if ex pgrep -f "hyperloom run" > /dev/null; then echo "a session is already running"; exit 1; fi
        "$LLB/switch-model.sh" stop > /dev/null; sleep 3
        L=$DATA/run-launches/radiance-$(date -u +%Y%m%dT%H%M%S).log
        # the image the tests run in, named for Hyperloom's recipe pins (it cannot see its own digest from inside)
        IMG=$(docker image inspect hyperloom-radiance --format '{{.Id}}')
        ex sh -c "mkdir -p $DATA/run-launches && cd $REPO && export HYPERLOOM_ALLOW_SAME_ARCH_CARDS=1 HYPERLOOM_ACTIVE_IMAGE_REF=hyperloom-radiance \
            HYPERLOOM_ACTIVE_IMAGE_DIGEST=$IMG && setsid nohup hyperloom run --workload scriptable \
            --framework custom --framework-path $RAD --benchmark-scripts-dir $D/scripts --model $M \
            --gpu-type r9700 --tp 2 --precision fp8 --max-hours $H > $L 2>&1 < /dev/null &"
        echo "launched, log $L (in the container)"
        # the session's folder, from its launch line
        S=; for _ in $(seq 120); do
            S=$(ex sh -c "grep -o 'session_dir=[^ ]*' $L 2>/dev/null | head -1 | cut -d= -f2") && [[ -n $S ]] && break; sleep 2; done
        [[ -z $S ]] && { echo "no session_dir in the log yet:"; ex tail -20 "$L"; exit 1; }
        echo "session $S"
        for _ in $(seq 60); do ex test -f "$S/MB-manifest.json" && break; sleep 2; done   # the Inspector needs it
        # the Inspector for the LAN viewer (viewer/server.py on :8765 proxies 127.0.0.1:8764), as root in here
        ex pkill -f "hyperloom inspect" 2>/dev/null || true
        ex sh -c "cd $REPO && setsid nohup hyperloom inspect --session-dir $S --host 127.0.0.1 --port 8764 \
            > /tmp/inspect.log 2>&1 < /dev/null &"
        # restart the router once no `hyperloom run` is left (the container's --init reaps it, so pgrep is exact)
        W=$HOME/.local/share/hyperloom-watch/radiance-router-watch.log
        setsid nohup bash -c "sleep 120; while docker exec $C pgrep -f 'hyperloom run' > /dev/null 2>&1; do sleep 60; done
            echo \"\$(date -Is) session ended, restarting the router\"; $LLB/switch-model.sh router" > "$W" 2>&1 < /dev/null &
        echo "router watcher: $W; viewer: http://192.168.4.94:8765/"
        ;;
    *) sed -n 2,6p "$0"; exit 2 ;;
esac
