#!/usr/bin/env bash
D=$(cd "$(dirname "$0")" && pwd); P=~/.local/share/uv/tools/aider-chat/bin/python; time $P $D/../headers.py sample 8061 "$1"
for f in $ALSO; do $P $D/../headers.py score 8061 "$1" $D/$f; done
