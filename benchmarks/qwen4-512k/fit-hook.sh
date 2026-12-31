#!/bin/bash
# HOOK: what Radiance reserved: its KV, host pool and expert lines
grep -iE "kv cache|kv:|host.pool|short of|session|expert.*(resident|tier)|room|checkpoint|error|refus" "$3/child.log" | sed -E 's/\x1b\[[0-9;]*m//g' | sort -u | cut -c1-330 | head -${LINES_MAX:-22}
