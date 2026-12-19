#!/bin/bash
# HOOK for split-test.sh: teacher-forced top-20 KLD of this arm along REF's answers (../../chat-kld.py).
name=$1 port=$2 o=$3; B=$(dirname $0)/../..
PORT=$port K=20 FORCE_TEMP=0 python3 $B/chat-kld.py run $name external $o/kld-$name.json --ref $REF 2>&1 | tail -2
python3 $B/chat-kld.py cmp $REF $o/kld-$name.json
