#!/bin/bash
# build.sh iq8r | iq6r: the uncensored Qwen4-35B-A3B (huihui's, ../huihui-qwen4/convert.sh) with Qwen4's own drafter, put together from files that exist (assemble.py); 2-3 minutes, 59 or 54 GB
#   iq8r  the 8-bit conversion of 2026-12-12 with the DFlash2 drafter taken out and the MTP block of the regular model's 6-bit file put in
#   iq6r  the regular model's 6-bit file with only the matrices the uncensoring changed taken from the 8-bit conversion. Those are the ones that write into the residual stream
#         in layers 3 to 31 (attn_output, ssm_out, ffn_down_shexp and every expert's ffn_down); all others are the same in both models, byte for byte (changed.py).
#         22 experts of those layers are kept at BF16 in the 6-bit file: theirs come at BF16 from the uncensored release (fetch-bf16.py)
set -eu
D=$(cd "$(dirname "$0")" && pwd); N=/mnt/fast/radiance-models; O=$N/huihui-qwen4; REG=$N/qwen4/qwen4-35b-a3b-iq6r-mtp-ple8.rad; DF2=$HOME/radiance-models/huihui-qwen4-iq8r/huihui-qwen4-35b-a3b-iq8r-df2.rad; mkdir -p "$O"
case $1 in
iq8r) f=$O/huihui-qwen4-35b-a3b-iq8r-mtp.rad; python3 "$D/assemble.py" "$f" "$DF2" --drop '^dflash[.]' --drop-meta '^draft[.]' --take "$REG" '^(blk[.]40|mtp)[.]' ;;
iq6r) f=$O/huihui-qwen4-35b-a3b-iq6r-mtp.rad; [ -d "$O/bf16-experts" ] || python3 "$D/fetch-bf16.py" "$O/bf16-experts"
  python3 "$D/assemble.py" "$f" "$REG" --raw "$O/bf16-experts" --take "$DF2" '^blk[.]([3-9]|1[0-9]|2[0-9]|3[01])[.](attn_output|ssm_out|ffn_down_shexp|ffn_down_exps[.][0-9]+)[.]weight$' ;;
*) echo "build.sh iq8r | iq6r"; exit 2 ;;
esac
python3 "$D/../qwen4-speed/link-table.py" "$f"
