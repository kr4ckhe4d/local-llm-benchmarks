# Qwen4 IQ8R (StillDeadcode, all-int8 RTN + DFlash2, 54.2 GiB) through ../radiance-tp2/tp2.sh: the router's IQ6R config
# (128K, bf16 KV, vision in RAM) with the model card's drafter settings. Source this, then set ARMS and run tp2.sh.
export RAD=$HOME/radiance-models/iq8r RADF=qwen4-35b-a3b-iq8r-df2.rad
export DRAFT="    num-speculative-tokens: 7
    draft-window: adaptive"
