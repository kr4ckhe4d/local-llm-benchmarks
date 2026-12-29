#!/usr/bin/env bash
# tools-hook.sh LABEL: the tool-name test, 420 replies, on the server odds.sh started (port 8061)
D=$(cd "$(dirname "$0")" && pwd); HOST=http://127.0.0.1:8061 python3 $D/../tool-names.py huihui-glimmer $D/router-20261230/tool-names-${1// /-}.json 10
