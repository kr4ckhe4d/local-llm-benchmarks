#!/usr/bin/env python3
"""The test setups (one yaml each, in the form the router's presets have): the uncensored Qwen4's preset of 2026-12-24 with the changes its first line names."""
import copy
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent; NEW = "/mnt/fast/radiance-models/huihui-qwen4"
old = yaml.safe_load((HERE / "preset-20261224.yaml").read_text()); reg = yaml.safe_load((HERE / "../../radiance/qwen4-35B-A3B-iq6r.yaml").resolve().read_text())
(NAME, entry), = old["models"].items(); (_, r), = reg["models"].items()
MTP = {k: r[k] for k in ("num-speculative-tokens", "draft-window", "draft-depth", "draft-depth-load", "draft-coupling", "draft-hybrid")}  # the regular preset's drafting
HC = reg["router-env"]


def arm(fn, note, change, env=None, memory=None, image="radiance:qwen4-deep-chains"):
    e = copy.deepcopy(entry); e.pop("checkpoint-dir")
    e.update({"checkpoint-slots": 128, "prefix-resume": "nearest", "draft-hybrid": "off", **change}); e = {k: v for k, v in e.items() if v is not None}
    conf = {"router-image": image, **({"router-env": env} if env else {}), "server": old["server"], "memory": memory or old["memory"], "models": {NAME: e}}
    (HERE / f"{fn}.yaml").write_text(f"# {note}\n" + yaml.safe_dump(conf, sort_keys=False, width=100000, default_flow_style=None))


arm("df", "the uncensored IQ8R as it is (DFlash2) on the engine image of the regular Qwen4, snapshots in RAM", {"draft-coupling": "on"})
arm("mtp", "the same weights with Qwen4's own drafter (assemble.py), drafting as the regular preset does", {"model": f"{NEW}/huihui-qwen4-35b-a3b-iq8r-mtp.rad", **MTP}, env=HC)
IQ6 = {"model": f"{NEW}/huihui-qwen4-35b-a3b-iq6r-mtp.rad", **MTP}
arm("iq6", "the regular 6-bit file with the matrices the uncensoring changed at 8 bits (build.sh iq6r), memory as the regular preset has it plus 1 GiB of host pool", {**IQ6, "placement": None, "host-pool-mib": 10752}, env=HC, memory=reg["memory"])
arm("iq6-fill", "the same, with the R9700 filled further than the 9070 XT (card-headroom-mib)", {**IQ6, "host-pool-mib": 10752}, env=HC)
