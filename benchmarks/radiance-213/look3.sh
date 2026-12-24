#!/bin/bash
# after look2.sh (its pid as the argument): the image with the exact cap takes the final name, then Inkling's coupled setups, two passes each
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 2; done
docker tag radiance:coupled-drafts-cap radiance:coupled-drafts && docker rmi radiance:coupled-drafts-cap
REPS="1 2" SHORT=1 CHECKS=none ./run.sh run-look ink-cpl ink-s10 ink-s20 ink-s30 ink-win ink-ker
