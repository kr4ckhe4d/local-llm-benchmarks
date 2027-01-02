#!/usr/bin/env python3
"""The recipe of the router's 6-bit Qwen4-35B-A3B for Agnes 3.1 Flash: make-recipe.py qwen4-served.recipe agnes-iq6r.recipe
(qwen4-served.recipe: rad-info --recipe of qwen4-35b-a3b-iq6r-mtp-ple8.rad, gostar77's file)

Flash is Qwen4-35B-A3B fine-tuned, with its layers 16-19 run three times (Flash 16-19, 20-23, 24-27), so Qwen4's layers 20-39 are Flash's 28-47 and the
MTP block is 48, not 40. The experts kept at BF16 (outsized inputs, picked on Qwen4) and the MTP rules move to the matching layers; the calibration is Flash's own (calib.sh).
"""
import re, sys
def to(l): return [l] if l < 16 else [l, l + 4, l + 8] if l < 20 else [l + 8]
out = []
for s in open(sys.argv[1]):
    s = re.sub(r"calib=\S+", "calib=$CALIB", s)
    m = re.match(r"blk\.(\d+)\.(.*)", s, re.S)
    if m: out += [f"blk.{x}.{m[2]}" for x in to(int(m[1]))]
    else: out.append(s)
open(sys.argv[2], "w").writelines(out)
