# Huihui Qwen4-35B-A3B and Inkling 2 Mini abliterated on the router (2026-12-12)

Two more abliterated models from huihui-ai, installed next to the huihui Qwen3.8-27B: Qwen4-35B-A3B on Radiance
(converted here from the BF16 release) and Inkling 2 Mini on llama.cpp (Q8_0 quantized here from the BF16 GGUF).
The BF16 sources are kept on barracuda, not on this PC.

**Download:** the huihui Qwen4 IQ8R is on Hugging Face as
[kr4ckhe4d/huihui-qwen4-35b-a3b-abliterated-iq8r-dflash2-radiance](https://huggingface.co/kr4ckhe4d/huihui-qwen4-35b-a3b-abliterated-iq8r-dflash2-radiance)
(uploaded 2026-12-13, with its recipes and a config to run it). All the quants built here: the [landing page](https://huggingface.co/spaces/kr4ckhe4d/research).

| Preset | Engine | File | Cards | Decode |
|---|---|---|---|---:|
| `huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-512k` (512K [since 2026-12-31](radiance-256k.md#qwen4-back-to-512k-2026-12-31), 256K before; since 2026-12-25, [below](#faster-402-toks-on-coding-turns-up-from-236-2026-12-24)) | Radiance 2.13.0, changed | IQ6R with the ablated matrices at 8 bits + Qwen4's own MTP drafter, 53.5 GB | both (tp 2) | 369 tok/s |
| `huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-128k` (alias `huihui-qwen4-128k`; replaced 2026-12-25 by the row above, which answers to both names) | Radiance 2.9.0 | IQ8R + DFlash2, 54.19 GiB | both (tp 2) | 293.5 tok/s |
| `huihui-inkling-2-mini-abliterated-q8-128k` (removed 2026-12-12 for the Radiance build, [huihui-radiance.md](huihui-radiance.md); alias `huihui-inkling-128k`) | llama.cpp (fork `router`) | Q8_0 + BF16 mmproj, 27.8 GB | both (1:6) | 52.0 tok/s |

Decode: [engine-bench.py](benchmarks/radiance-q6/engine-bench.py) through the router, 4 prompts x 512 tokens, two
runs, greedy, thinking off ([decode.log](benchmarks/huihui-qwen4/decode.log),
[inkling-q8-decode.log](benchmarks/huihui-qwen4/inkling-q8-decode.log)). Both answer `17*23` correctly and name a
red and a blue 64x64 image. The Qwen4's KLD was measured on 2026-12-24 ([below](#checks)): 0.031 against its own BF16.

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

Serving, until 2026-12-25: [preset-20261224.yaml](benchmarks/huihui-qwen4-speed/preset-20261224.yaml), the stock IQ8R
config with the new file. 293.5 tok/s against ~309 for the stock IQ8R: the drafter was trained on stock Qwen4.
The n-gram table Radiance copies to the NVMe at first load came out byte-identical to the stock Qwen4 one (the
ablation does not touch it), so it is a hard link to that copy (20 GB saved).

A 6-bit version looked like it needed a calibration recorded on the BF16 model, which does not fit this PC (114 GB). It did not: see the next section.

## Faster: 402 tok/s on coding turns, up from 236 (2026-12-24)

After the regular Qwen4 got a [quicker setup](radiance-qwen4.md#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24), the user asked for the same on this one. It gains far
more here: 1.7 times the writing speed, where the regular model gained 5%. This setup had more left to gain. It ran at 8 bits throughout, and it drafted with RadixArk's DFlash2, a drafter trained on the
regular model, which gets half as many tokens accepted per step as Qwen4's own.

**On the router since 2026-12-25** as `huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k` ([huihui-qwen4-35B-A3B-iq6r.yaml](radiance/huihui-qwen4-35B-A3B-iq6r.yaml)). The names of the setup before it
are its aliases, and that setup is kept, model file included ([preset-20261224.yaml](benchmarks/huihui-qwen4-speed/preset-20261224.yaml)).

| | setup of 2026-12-12 (IQ8R) | **new setup (IQ6R)** |
|---|---:|---:|
| Writing, coding turns | 236 tok/s | **402 tok/s** (+71%, 95% interval 61 to 81) |
| Tokens a step (accepted drafts included) | 2.02 | 3.81 |
| One step | 8.6 ms | 9.5 ms |
| First token of a follow-up turn, average (median) | 0.71 s (0.62) | **0.16 s** (0.15) |
| A whole follow-up reply (about 240 tokens) | 1.79 s | **0.82 s** |
| Follow-ups that waited over a second | 15 of 152 | **0 of 152** |
| First token of a new conversation (~19K tokens) | 2.71 s | **1.51 s** |
| ... of a long one (~65K tokens) | 9.13 s | **5.82 s** |
| Coding with thinking on, the 8 hardest tasks x3 ([agent-eval.md](agent-eval.md)) | not run | 22 of 24 |
| ... ten more runs of the one task it failed twice | 9 of 10 | 9 of 10 |
| KLD against its own BF16 (lower is closer) | 0.0307 ± 0.0022 | 0.0304 ± 0.0021 |
| Same top token as BF16 | 95.7% | 95.9% |
| Standard test, greedy, short prompts | 313 tok/s | **369 tok/s** |
| ... at 30K / 110K tokens | 281 / 188 | 322 / 305 |
| Reading a 30K / 110K-token prompt | 8.2K / 7.8K tok/s | **12.4K / 9.4K tok/s** |
| Four requests at once, total | 534 tok/s | 558 tok/s |
| Loading | 75 s | **8 s** |
| Locked RAM | 34.9 GiB | 37.1 GiB |
| VRAM, R9700 / RX 9070 XT | 22.5 / 15.2 GiB | **14.5** / 15.2 GiB |
| Model file | 58.2 GB, SATA SSD | 53.5 GB, NVMe |

How it was measured: the waits, the writing and the steps come from [replay-bench.py](benchmarks/mistral5-nano/radiance/replay-bench.py), which sends saved agent-eval conversations
again, 192 replies a setup: Mistral 5 Nano's on the 8 hardest tasks in three passes, Qwen4's own, and Cascade 3's long ones (26K to 103K tokens), with thinking at effort `high` and the preset's own
sampling ([table.py](benchmarks/huihui-qwen4-speed/table.py) puts them together and resamples the conversations for the interval). The standard test is
[engine-bench.py](benchmarks/radiance-q6/engine-bench.py), one run each, so differences of 5 to 10% in it are mostly noise. Everything on both cards with the 256K window, on one evening, without
the router, in [benchmarks/huihui-qwen4-speed/](benchmarks/huihui-qwen4-speed/).

### Where it comes from

The same coding turns for each row (Mistral's conversations only, six replies of up to 800 tokens each, 144 in three passes; without the longer sessions the speeds are a little lower than above), one
change after the other:

| Change | Writing, tok/s | tokens a step | one step | follow-up's first token | new conversation |
|---|---:|---:|---:|---:|---:|
| the setup of 2026-12-12: IQ8R + DFlash2 on Radiance 2.9.0 | 227 | 1.95 | 8.6 ms | 0.70 s | 2.71 s |
| Radiance 2.13.0 with the two changes made for the regular Qwen4 | 238 | 2.07 | 8.7 ms | 0.47 s | 2.31 s |
| + Qwen4's own drafter | 345 | 3.44 | 10.0 ms | 0.29 s | 2.21 s |
| **+ the unchanged weights at 6 bits** | **391** | 3.71 | 9.5 ms | 0.16 s | 1.51 s |

- **The newer engine** (Radiance 2.13.0 with the two small changes made for the regular Qwen4) mostly shortens the waits.
- **Its own drafter** is the largest step. The 8-bit conversion of 2026-12-12 had left Qwen4's MTP block out in favour of DFlash2. It was copied from the regular model's 6-bit file, which has
  Qwen's updated version of it, together with the drafting settings of the regular preset (up to 15 drafts a step, for as long as it is sure).
- **6 bits instead of 8** for most weights means less to read per token, and less of the model has to stay in RAM next to the cards.

### A 6-bit file without a calibration

The section above says a 6-bit version needs a calibration on the 114 GB original, which this PC cannot hold. It turned out that most of it can be taken over from the regular model. Both 8-bit files came
from the same recipe, which looks at nothing but the weights, so weights that are equal in the two models have equal bytes there. Compared that way ([changed.py](benchmarks/huihui-qwen4-speed/changed.py)),
the uncensoring changed 7,482 of 21,608 matrices, all of them in layers 3 to 31, and only the ones that write into the model's main stream: `attn_output`, `ssm_out`, `ffn_down_shexp` and the experts' `ffn_down`.
Everything else is the regular model, byte for byte.

So the new file is the regular model's calibrated 6-bit file with the changed matrices put in at 8 bits, from the conversion of 2026-12-12. Radiance lets the matrices of one expert differ in format. The 6-bit
file keeps 38 outlier experts at BF16; 22 of them are in the changed layers, and theirs were fetched from huihui's release at BF16. [build.sh](benchmarks/huihui-qwen4-speed/build.sh) puts the file together
in about three minutes and reads every matrix back to compare it with its source.

### Checks

Everything on both cards with the router's settings.

- **Accuracy:** [chat-kld.py](benchmarks/chat-kld.py) with the usual 32 chat prompts, against the answers of huihui's own BF16 release ([ref.sh](benchmarks/huihui-qwen4-speed/ref.sh): llama.cpp on a rented
  H200, about $0.60 of Modal's free credit). This model had no such reference before, so the old setup's figure is new as well.

  | against huihui's BF16, 4,356 positions | mean KLD | median | same top token |
  |---|---:|---:|---:|
  | the setup of 2026-12-12 (IQ8R) | 0.0307 ± 0.0022 | 0.0003 | 95.7% |
  | **the new setup (IQ6R)** | **0.0304 ± 0.0021** | 0.0003 | 95.9% |
  | the regular Qwen4 (IQ6R), for scale | 0.1063 ± 0.0054 | 0.0011 | 92.6% |

  New minus old, position by position: -0.0003 ± 0.0017, so no difference. The last row is how far the uncensoring moved the model: over three times what either format costs.

- **Still uncensored:** both setups turn down 1 of 24 mild questions about politics, adult writing and mischief, the regular model 11 ([refusals.py](benchmarks/huihui-qwen4-speed/refusals.py), greedy, thinking off).
- **Writing with drafts gives the same probabilities as reading the text back:** 0.0228 ± 0.0012 apart, 96.6% the same top token, as for the regular model (0.024).
- An image is described correctly, two tool calls at once and the answer after them work, and so do the thinking levels (off, low, medium, high).
- **Recall:** all five hidden facts found at 120K and at 240K tokens.
- **Through the router** (2026-12-25, [results](benchmarks/huihui-qwen4-speed/router-20261225/)): asked for by its old name, it loads and answers in 10 s. 379 tok/s on three sets of saved coding turns, 0.16 s to
  the first token of a follow-up, 372 tok/s in the standard test, 300 tok/s at 241K tokens with all five facts found. Image, tool calls and thinking levels as above. Changing between it and the regular Qwen4
  takes 9 s, unloading and loading included ([switch.txt](benchmarks/radiance-213/router-20261225/switch.txt)).
- **Stability:** no freeze in 12 minutes of mixed traffic, one to four sessions at once (622 requests, 116K tokens written, no errors). The longest silence inside a reply was 0.29 s. The regular model ran for
  40 minutes on the same image with the same settings.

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
