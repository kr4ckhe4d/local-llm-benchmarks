# Huihui Qwen4-35B-A3B and Inkling 2 Mini abliterated on the router (2026-12-12)

Two more abliterated models from huihui-ai, installed next to the huihui Qwen3.8-27B: Qwen4-35B-A3B on Radiance
(converted here from the BF16 release) and Inkling 2 Mini on llama.cpp (Q8_0 quantized here from the BF16 GGUF).
The BF16 sources are kept on barracuda, not on this PC.

**Download:** the huihui Qwen4 IQ8R is on Hugging Face as
[kr4ckhe4d/huihui-qwen4-35b-a3b-abliterated-iq8r-dflash2-radiance](https://huggingface.co/kr4ckhe4d/huihui-qwen4-35b-a3b-abliterated-iq8r-dflash2-radiance)
(uploaded 2026-12-13, with its recipes and a config to run it). All the quants built here: the [landing page](https://huggingface.co/spaces/kr4ckhe4d/research).

| Preset | Engine | File | Cards | Decode |
|---|---|---|---|---:|
| `huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-128k` (alias `huihui-qwen4-128k`) | Radiance 2.9.0 | IQ8R + DFlash2, 54.19 GiB | both (tp 2) | 293.5 tok/s |
| `huihui-inkling-2-mini-abliterated-q8-128k` (removed 2026-12-12 for the Radiance build, [huihui-radiance.md](huihui-radiance.md); alias `huihui-inkling-128k`) | llama.cpp (fork `router`) | Q8_0 + BF16 mmproj, 27.8 GB | both (1:6) | 52.0 tok/s |

Decode: [engine-bench.py](benchmarks/radiance-q6/engine-bench.py) through the router, 4 prompts x 512 tokens, two
runs, greedy, thinking off ([decode.log](benchmarks/huihui-qwen4/decode.log),
[inkling-q8-decode.log](benchmarks/huihui-qwen4/inkling-q8-decode.log)). Both answer `17*23` correctly and name a
red and a blue 64x64 image. No KLD measured: there is no local BF16 reference any more, and the stock models'
numbers (below) are what the same recipes give.

## Huihui Qwen4-35B-A3B on Radiance (IQ8R)

[huihui-ai/Huihui-Qwen4-35B-A3B-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen4-35B-A3B-abliterated):
Qwen4-35B-A3B with refusals ablated in layers 3-31. The upload is 114 GB because it is the full BF16 checkpoint,
56.8B parameters, exactly as many as Qwen's own: 32.2B routed experts, 20.5B in the per-layer n-gram (PLE)
embedding tables, 1.5B attention/GDN, 0.9B MTP layer, 1.0B embedding and lm_head, 0.45B vision tower. "35B" leaves
out the n-gram tables. Its `abliterated-patch-all/` folder (21 GB, a kit to apply the ablation to the stock model at
a chosen strength) was not downloaded.

Conversion ([convert.sh](benchmarks/huihui-qwen4/convert.sh), log `convert.log`): Radiance 2.9.0's `rad-convert`
with the drafter recipe and then StillDeadcode's IQ8R recipe (`qwen4-35b-a3b-df2.recipe`,
`qwen4-35b-a3b-iq8r.recipe`), RadixArk's DFlash2 drafter bundled with `--draft-model`, `tokenizer-compat/` copied in
from Qwen/Qwen4-35B-A3B (the huihui repo lacks it). This is the router's stock IQ8R recipe: data-free rotated int8
(round to nearest), so it runs on the CPU and a GPU would not speed it up: 29 minutes, 54.19 GiB, the same size as
the stock container. The IQ8R recipe alone stops on the drafter's weights; the drafter recipe goes first. The 31
`mtp.*` tensors are not written (with DFlash2 bundled the container drafts with it instead).

Serving: [radiance/huihui-qwen4-35B-A3B-iq8r.yaml](radiance/huihui-qwen4-35B-A3B-iq8r.yaml), the stock IQ8R
config with the new file. 293.5 tok/s against ~309 for the stock IQ8R: the drafter was trained on stock Qwen4.
The n-gram table Radiance copies to the NVMe at first load came out byte-identical to the stock Qwen4 one (the
ablation does not touch it), so it is a hard link to that copy (20 GB saved).

The faster IQ6R (366 tok/s on the stock model) needs GPTQ calibration recorded on the BF16 model, which does not fit
this PC (114 GB); an MI300X droplet could do it, or the stock model's published Hessians could be reused. Not done.

## Huihui Inkling 2 Mini on llama.cpp (Q8_0)

[huihui-ai/Huihui-Inkling-2-Mini-abliterated-GGUF](https://huggingface.co/huihui-ai/Huihui-Inkling-2-Mini-abliterated-GGUF)
(291 GB of GGUFs). Downloaded: the ggml-org BF16 (52.2 GB) and the BF16 mmproj, both matching the repo's sha256.
`llama-quantize ... Q8_0`: 33 s, 26.5 GiB (8.53 bpw).

128K does not fit the R9700 alone: weights and KV cache load, the 3.8 GB compute buffer does not. On both cards
llama.cpp's layer split goes wrong for Inkling: it splits the layer range as if there were about twice the 20 blocks,
so `-ts 1,2` asks for 18 GB on the 16 GB 9070 XT and `-ts 2,1` for 25.6 GB. `-ts 1,5` fits the weights but not the
9070 XT's 6.6 GB compute buffer (this build lacks `GGML_OP_REL_BIAS`, which lives on `inkling2-strata-ideas` and
made a 128K context fit at `-ub 512` there). `-ts 1,6` (same as 1,7) loads at 128K, `-ub 512`: 29.6 GB on the R9700,
14.8 GB on the 9070 XT. The preset names both cards with `device` since ROCm 10.2 lists the iGPU as ROCm2.

## Backups on barracuda

SMB share `//192.168.4.162/barracuda`, folder `llm-models/`, BF16 sources only (built quants and .rad files are not
kept there: they can be remade). Each upload checked file by file (path and size), with SHA256SUMS:

| Folder | What |
|---|---|
| `huihui/Qwen4-35B-A3B-abliterated-bf16` | the Qwen4 BF16 release (+ tokenizer-compat), deleted here |
| `huihui/Inkling-2-Mini-abliterated-gguf-bf16` | the Inkling BF16 GGUF and mmproj, BF16 deleted here |
| `sources/gemma4-12b-src`, `radiance/gemma4-12b` (BF16 .rad), `sources/inkling-src`, `hf-cache/*` | other BF16 sources moved off this PC |
