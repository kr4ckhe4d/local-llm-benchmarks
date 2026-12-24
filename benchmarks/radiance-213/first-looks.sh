#!/bin/bash
# today's three presets in full, then one short pass over every other setup of Inkling and Gemma (the uncensored Inkling has the same engine and drafter, so only the best of them is run on it)
cd "$(dirname "$0")" || exit 1
./run.sh run-now ink-now gem-now hink-now
REPS=1 SHORT=1 CHECKS=none ./run.sh run-look ink-now ink-eng ink-ker ink-fix ink-cpl ink-cplu ink-sfx ink-all gem-now gem-eng gem-sfx gem-d2 gem-d5 gem-cpl3 gem-cpl5 gem-cpl7 gem-all7 gem-all12
