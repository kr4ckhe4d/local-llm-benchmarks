#!/bin/bash
# build.sh: the regular Qwen4-35B-A3B at 8 bits (StillDeadcode's IQ8R) with Qwen4's own drafter: its DFlash2 drafter is left out and the MTP block of the router's 6-bit file put in
# (../huihui-qwen4-speed/assemble.py copies every weight as it is stored and reads each one back). 2-3 minutes, 59 GB on the NVMe. The n-gram table is a hard link to the copy that is there.
# The IQ8R it reads was deleted on 2026-12-31: download StillDeadcode/qwen4-35b-a3b-iq8r-rtn from Hugging Face into ~/radiance-models/iq8r first (sha256 0d1e5635...).
set -eu
D=$(cd "$(dirname "$0")" && pwd); O=/mnt/fast/radiance-models/qwen4-iq8r; f=$O/qwen4-35b-a3b-iq8r-mtp.rad; mkdir -p "$O"
python3 "$D/../huihui-qwen4-speed/assemble.py" "$f" "$HOME/radiance-models/iq8r/qwen4-35b-a3b-iq8r-df2.rad" --drop '^dflash[.]' --drop-meta '^draft[.]' \
  --take /mnt/fast/radiance-models/qwen4/qwen4-35b-a3b-iq6r-mtp-ple8.rad '^(blk[.]40|mtp)[.]'
python3 "$D/../qwen4-speed/link-table.py" "$f"
