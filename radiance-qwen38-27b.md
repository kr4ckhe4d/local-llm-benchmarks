# Radiance vs llama.cpp: Qwen3.8-27B

2026-12-11. StillDeadcode publishes a Qwen3.8-27B `.rad`,
[qwen3.8-27b-iq8r-dflash](https://huggingface.co/StillDeadcode/qwen3.8-27b-iq8r-dflash) (28.8 GiB), used here as
downloaded. Every trunk linear is int8 (GPTQ in the Hadamard domain, served W8A8), and the file carries the
[z-lab DFlash2](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2) drafter and the vision tower. The comparison is the
router's llama.cpp preset `qwen3.8-27B-q8-128k`: unsloth Q8_0 with its MTP head, q8_0 KV, split over both cards.
Scripts and output: [benchmarks/qwen38-27b-radiance](benchmarks/qwen38-27b-radiance/) (`compare.sh`, `all.sh`,
`compare-hp.sh`, `chatref.sh`).

## Speed

128K context, greedy, thinking off, timed from the client
([engine-bench.py](benchmarks/radiance-q6/engine-bench.py)). Depth = decode after a prompt of that length.

| test | llama.cpp Q8_0 + MTP, both cards | Radiance, R9700, int8 KV | Radiance, both cards, bf16 KV | Radiance, both cards, int8 KV |
|---|---:|---:|---:|---:|
| decode (tok/s) | 38.6 | **92.6** | 162.3 | 163.4 |
| prefill ~7K (tok/s) | 1,735 | 3,056 | 4,771 | 4,679 |
| prefill ~30K / ~60K (tok/s) | 1,615 / 1,408 | **2,742 / 2,379** | refused | refused |
| decode at ~7K / ~30K / ~58K | 33.8 / 29.1 / 27.9 | **53.8 / 56.7 / 53.4** | 106.0 / refused | 108.3 / refused |
| 1 / 2 / 4 streams, total | 41 / 69 / 102 | **99 / 192 / 215** | not run | not run |
| context it holds | 128K | 128K (one sequence) | ~11K | ~25K |

- **The R9700 alone decodes 2.4x faster than llama.cpp on both cards** and prefills 1.7-1.8x faster. Decode holds up
  with depth: 53 tok/s after a 60K prompt, against 28. With 4 streams it serves 2.1x the tokens.
- **The drafter is why it is fast, so speed depends on the text:** 125-131 tok/s on code and proofs, 57 on a story
  (R9700). llama.cpp ranges 30-45.
- **Both cards decode 163 tok/s but cannot be used:** Radiance gives both ranks the same layout, and the 16 GB RX 9070
  XT leaves room for 11,248 tokens of KV at bf16 and 25,504 at int8. Longer prompts are refused (HTTP 400), so those
  runs stop before the 30K point (the rows above come from their logs). A pinned host pool does not help: it holds
  MoE experts, and this dense model keeps no weights there (4 GiB pool, 0 B used).
- **128K on the R9700 needs one sequence and less headroom.** With int8 KV the card held 95,840 tokens at 4 sequences,
  126,224 at 1 sequence and 512 MiB headroom, and 131,088 at 1 sequence and 256 MiB, the router config. A second
  request waits for the first.

## Quality

[chat-kld.py](benchmarks/chat-kld.py), the usual 32 chat prompts. BF16 answers them greedily (the ggml-org BF16 GGUF on
upstream llama.cpp, one Modal H200, $0.91, thinking off, 160 tokens max), and each file is teacher-forced along those
answers, top-20.

| against BF16 | mean KLD | median | 99% | same top token |
|---|---:|---:|---:|---:|
| llama.cpp Q8_0 | 0.00023 ± 0.00001 | 0.000008 | 0.0029 | 99.72% |
| Radiance IQ8R, both cards, bf16 KV | 0.00026 ± 0.00001 | 0.000024 | 0.0030 | 99.67% |
| Radiance IQ8R, R9700, int8 KV (router) | 0.00030 ± 0.00001 | 0.000027 | 0.0032 | 99.55% |
| Radiance IQ8R, both cards, int8 KV | 0.00030 ± 0.00001 | 0.000027 | 0.0034 | 99.48% |

- **All four are within a few hundred-thousandths of BF16:** for scale, Qwen4's Q8_0 scored 0.024 and its IQ6R 0.028
  against BF16 on the same test, about 100x more. Q8_0 is marginally closer. int8 KV adds about 0.00004.
- The model card's own figure for the file is 0.00039 on 464K positions of its challenge set.

## In the router

From 2026-12-11 to 2026-12-19 as `qwen3.8-27B-radiance-iq8r-128k` (`radiance/qwen38-27B-iq8r.yaml`, started by
radiance-child.py like the Qwen4 and Gemma presets). Removed on 2026-12-19 with its .rad; the yaml is in git history. Loads in ~56 s and locks ~7 GiB of RAM.

- **llama.cpp presets removed:** the five Qwen3.8 Q8_0 presets (`-32k`, `-128k`, `-128k-nothink`, `-32k-kvf16`,
  `-32k-nomtp`) and their GGUF. Their names are aliases of the new preset. `-nothink` no longer turns thinking off by
  itself: send `enable_thinking: false` or `reasoning_effort: none`.
- **Chat template:** Radiance serves the same late-system template as the llama.cpp presets did
  (`override-chat-template`, [claude-harness.md](claude-harness.md)). A system message after the user's is answered,
  not refused.
- **Thinking caps:** Qwen3.8's template takes `low`, `medium` and `xhigh` (`high` is `xhigh`), capped at 2K, 8K and
  12K thinking tokens. `none` turns thinking off; a request with no effort thinks at `xhigh`.
- **New: vision works.** An image is described correctly; the llama.cpp presets had no mmproj.
- DeepSeek Harness (PC and Mac), Qwen Code and pi list it as one model, 128K, 32K replies, images on.
- Radiance 2.9.0 was released on 2026-12-10; these runs are on 2.8.0.
