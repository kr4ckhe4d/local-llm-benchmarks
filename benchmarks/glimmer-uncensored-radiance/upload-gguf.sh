#!/usr/bin/env bash
# Copy AtomicChat's Muse Glimmer 1.5 Uncensored GGUF release (as downloaded) to barracuda.
S=~/hf-src/glimmer-uncensored; T='llm-models\muse-glimmer\Muse-Glimmer-1.5-30B-Uncensored-GGUF'
smbclient -N //192.168.4.162/barracuda -c "mkdir llm-models\\muse-glimmer; mkdir $T; cd $T; lcd $S; prompt off; put SHA256SUMS; put README.md; put Muse-Glimmer-1.5-30B-Uncensored-LoRA.gguf; put mmproj-Muse-Glimmer-1.5-30B-Uncensored-BF16.gguf; put Muse-Glimmer-1.5-30B-Uncensored-Q8_0.gguf"
echo "== upload exit $? $(date -u +%T)"
smbclient -N //192.168.4.162/barracuda -c "ls $T\\*"
