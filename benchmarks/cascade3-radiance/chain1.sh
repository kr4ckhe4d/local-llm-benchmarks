#!/usr/bin/env bash
# KLD of the calibrated IQ4R-V4 build at tp1 / tp2, then speed: llama.cpp Q8_0 (router layout) vs Radiance builds.
cd "$(dirname "$0")"
OUT=$PWD/run-kld ARMS="rad-iq4r-v4-tp1 rad-iq4r-v4-tp2" KLD_REF=$PWD/chat-ref-q8-k20.json CTX=16384 ./compare.sh
OUT=$PWD/run-speed ARMS="llama-q8 rad-iq4r-v4-tp2 rad-iq4r-v4-tp1 rad-w4i8-tp2" ./compare.sh
