#!/usr/bin/env bash
# runs kld.sh per model as its Modal reference arrives; ends when the chatref job (PID $1) has ended
D=$(cd "$(dirname "$0")" && pwd); P=$1
for w in q38 inkling; do
  until [[ -s $D/chat-ref-bf16-$w.json ]]; do kill -0 $P 2>/dev/null || { [[ -s $D/chat-ref-bf16-$w.json ]] || { echo "== no reference for $w"; continue 2; }; }; sleep 15; done
  $D/kld.sh $w
done
echo "== kld chain done $(date -u +%T)"
