#!/usr/bin/env bash
D=$(cd "$(dirname "$0")" && pwd)
for v in "" -plain -plain-short; do FORCE_TEMP=0 PROMPTS=radiance/name-odds-prompts$v.json python3 $D/../name-odds.py score 8061 "$1, template${v:- as published}"; done
