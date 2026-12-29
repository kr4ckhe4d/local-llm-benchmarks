#!/usr/bin/env bash
D=$(cd "$(dirname "$0")" && pwd); ~/.local/share/uv/tools/aider-chat/bin/python $D/../header-odds.py "$1"; docker logs hh-odds 2>&1 | grep -i -E 'left the|^W|^E' | cut -c1-260 | tail -6
