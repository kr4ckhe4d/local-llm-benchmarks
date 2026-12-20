#!/usr/bin/env bash
# Stream each GGUF back from barracuda and check it against AtomicChat's SHA256SUMS.
T='llm-models\muse-glimmer\Muse-Glimmer-1.5-30B-Uncensored-GGUF'
for f in Muse-Glimmer-1.5-30B-Uncensored-LoRA.gguf mmproj-Muse-Glimmer-1.5-30B-Uncensored-BF16.gguf Muse-Glimmer-1.5-30B-Uncensored-Q8_0.gguf; do
  want=$(grep " $f\$" ~/hf-src/glimmer-uncensored/SHA256SUMS | cut -d' ' -f1)
  got=$(smbclient -N //192.168.4.162/barracuda -c "cd $T; get $f -" 2>/dev/null | sha256sum | cut -d' ' -f1)
  [[ $want == "$got" ]] && echo "OK  $f" || echo "BAD $f $got"
done
