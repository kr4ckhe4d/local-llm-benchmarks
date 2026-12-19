# Radiance 2.10.1 against the router presets (2026-12-18)

`verify.sh` (needle.py through the router) with `stilldeadcode/radiance:2.10.1` tagged `latest`, the same presets and
prompts as `../verify-20261218-5600` (2.9.0, same evening, RAM at DDR5-5600).

- **First pass** (`failed-checkpoint-dir/run-first.log`): every Qwen4 and Qwen3.8 preset refused at startup,
  `checkpoint-dir is not a key` (2.10 removed it; snapshots are pinned RAM only, `checkpoint-slots`).
  Inkling, huihui Inkling (128K and 512K) and Gemma 4 loaded and passed: their JSONs here, decode 172.5 / 137.7,
  176.1 / 139.7, 100.4 (512K at 131K) and 154.2 / 113.3 tok/s, a few percent above 2.9.0.
- **Second pass**, `checkpoint-dir` replaced by `checkpoint-slots: 32` (`run.log`): Qwen3.8-27B and huihui Qwen3.8
  pass at 2.9.0 speed. **Qwen4 IQ6R (128K, 512K, 1M) is refused**: "26 device band(s) resolved to no kernel",
  `moe_gemm_q_gated N=512 K=2048 ... dtype=i8a8h -> does not read 'blk.0.ffn_gate_up_exps.0.weight' encoded
  trellis:codes=u6`. **Qwen4 IQ8R (stock, huihui 128K and 512K) loads but writes garbage** ("FERemesemes..."),
  recall 0/5, 149 tok/s.
- `latest` was retagged to 2.9.0 and the yamls restored (`checkpoint-dir`); IQ6R and IQ8R checked again on 2.9.0:
  5/5, 362.9 and 286.5 tok/s.
