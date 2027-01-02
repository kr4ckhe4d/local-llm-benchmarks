# Usage: agnes_fixcfg.py SRC_DIR DST_DIR  -- renamed-config view of an Agnes checkpoint (Radiance knows only qwen4 names)
import json, os, sys
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
for f in os.listdir(src):
    if f != "config.json" and not os.path.exists(os.path.join(dst, f)):
        os.symlink(os.path.relpath(os.path.join(src, f), dst), os.path.join(dst, f))
c = json.load(open(os.path.join(src, "config.json"))); c.pop("auto_map", None)
s = json.dumps(c, indent=1)
for a, b in (("AgnesMoeForConditionalGeneration", "Qwen4MoeForConditionalGeneration"), ("agnes_moe_text", "qwen4_moe_text"),
             ("agnes_moe_vision", "qwen4_moe_vision"), ("agnes_moe", "qwen4_moe"),
             ("agnes_delta_attention", "linear_attention"), ("agnes_global_attention", "full_attention")):
    s = s.replace('"%s"' % a, '"%s"' % b)
left = [l for l in s.splitlines() if "agnes" in l.lower()]
assert not left, left
open(os.path.join(dst, "config.json"), "w").write(s)
print("ok", dst)
