# Huihui Inkling 2 Mini and Qwen3.8-27B abliterated on Radiance (2026-12-12)

The two remaining huihui abliterated models, converted to Radiance 2.9.0 here the way the router's stock builds of the
same models were made. The llama.cpp presets they were measured against were removed the same day (only the Radiance
versions stay; their names route to them, so `-q6-256k` now stops at 128K). With the huihui Qwen4 IQ8R
([huihui-qwen4-inkling.md](huihui-qwen4-inkling.md)) every huihui model now has a Radiance preset. Every abliterated
preset's name says so since the same day; the older names are aliases.

**Since 2026-12-25** the router serves the Inkling with Radiance 2.13.0 and coupled drafts: 203 tok/s on coding turns instead of 160, and a follow-up starts in 0.26 s instead of 0.50
([below](#inkling-faster-203-toks-on-coding-turns-up-from-160-2026-12-25)).

**Download:** both files are on Hugging Face (uploaded 2026-12-13), each with its recipe and a config to run it:
[huihui Inkling u6e](https://huggingface.co/kr4ckhe4d/huihui-inkling-2-mini-abliterated-i8-u6e-dflash2-radiance) and
[huihui Qwen3.8-27B IQ8R](https://huggingface.co/kr4ckhe4d/huihui-qwen3.8-27b-abliterated-iq8r-dflash2-radiance). All the quants built here: the [landing page](https://huggingface.co/spaces/kr4ckhe4d/research).

| Preset | Build | Cards | Decode | KLD vs its BF16 | Same top token |
|---|---|---|---:|---:|---:|
| `huihui-inkling-2-mini-abliterated-radiance-u6e-128k` | int8 attention, 6-bit experts, DFlash2, vision; 22.07 GB | both | **238.6 tok/s** | 0.00266 ± 0.00009 | 98.23% |
| `huihui-inkling-2-mini-abliterated-q8-128k` (llama.cpp, removed) | Q8_0 + mmproj | both (1:6) | 52.0 tok/s | 0.00189 ± 0.00007 | 98.63% |
| `huihui-qwen3.8-27B-abliterated-radiance-iq8r-128k` | IQ8R rounded to nearest, DFlash2, vision; 30.9 GB | R9700 | **91.9 tok/s** | 0.00037 ± 0.00001 | 99.51% |
| `huihui-qwen3.8-27B-abliterated-q6-128k` (llama.cpp, removed) | UD-Q6_K_XL | R9700 | ~52 tok/s | 0.00058 ± 0.00002 | 99.39% |

For scale, the stock builds against the stock BF16s on the same test ([radiance-inkling.md](radiance-inkling.md),
[radiance-qwen38-27b.md](radiance-qwen38-27b.md)): Inkling u6e 0.0027 at 230.9 tok/s, UD-Q8_K_XL 0.00135; Qwen3.8
IQ8R (GPTQ) 0.00030 at 92.6 tok/s on the R9700.

- **Inkling:** the huihui build matches the stock one in speed (238.6 against 230.9) and quality (0.00266 against
  0.0027): huihui's checkpoint has the release's exact layout, the converter reported the same quantisation error
  for every rule (experts 2.240e-02 / 2.229e-02, attention 6.3e-03), and the stock drafter still fits. Against the
  llama.cpp Q8_0 it is 4.6x faster for 1.4x the drift. (huihui's Q8_0 is a plain Q8_0; the stock comparison was
  unsloth's UD-Q8_K_XL, hence 0.00189 against 0.00135.)
- **Qwen3.8:** closer to its BF16 than huihui's own Q6 GGUF, and 1.8x faster. StillDeadcode's recipe fits the int8
  trunk by GPTQ against calibration Hessians that are not published, and the 55 GB BF16 does not fit these cards to
  record new ones, so every GPTQ rule became round to nearest (same codes, groups, scales and Hadamard rotation).
  That costs about 0.00007 of KLD against the stock build's GPTQ: at int8 with the rotation, rounding is nearly as
  good. Speed is the stock build's (91.9 against 92.6).

## How

[benchmarks/huihui-radiance/](benchmarks/huihui-radiance/):

- `convert.sh inkling`: huihui-ai/Huihui-Inkling-2-Mini-abliterated (the release format: NVFP4 / MXFP8 experts) with
  [inkling-u6e.recipe](benchmarks/huihui-radiance/inkling-u6e.recipe) (the stock build's
  `trial-u6.recipe`: trellis GPTQ with no calibration, on both GPUs) and incoai's DFlash2, then `--add-vision` from
  the same checkpoint. 22 minutes, as the stock run. The `tiktoken/` folder and the drafter were restored from the
  stock sources on barracuda (huihui's repo lacks the folder).
- `convert.sh q38`: huihui-ai/Huihui-Qwen3.8-27B-abliterated BF16 safetensors with
  [q38-27b-iq8r-rtn.recipe](benchmarks/huihui-radiance/q38-27b-iq8r-rtn.recipe) and z-lab's DFlash2, on the CPU,
  22 minutes. Its 2-bit drafter head shows a 0.43 relative error, as every IQ8R build's does (the engine rescores
  its top 32 against the real head).
- Serving: [radiance/huihui-inkling2-mini-u6e.yaml](radiance/huihui-inkling2-mini-u6e.yaml) and
  `radiance/huihui-qwen38-27B-iq8r.yaml`, the stock configs with the new files (own GDN checkpoint folder for
  Qwen3.8). The Qwen3.8 preset was removed on 2026-12-19 (yaml in git history); its .rad and recipe are on barracuda
  `llm-models/huihui/Qwen3.8-27B-abliterated-radiance-iq8r/`.
- Decode: [engine-bench.py](benchmarks/radiance-q6/engine-bench.py) through the router, 4 prompts x 512 tokens, two
  runs, greedy, thinking off. Both answer `17*23` and name a red and a blue image.
- Quality: [chat-kld.py](benchmarks/chat-kld.py), the usual 32 chat prompts, top-20, against references made from
  huihui's own BF16 GGUFs on a Modal H200 ([chatref.sh](benchmarks/huihui-radiance/chatref.sh), $1.46 for both),
  scored here by [kld.sh](benchmarks/huihui-radiance/kld.sh): the Radiance builds as the router serves them, the GGUFs
  on llama.cpp with f16 KV.

## Router notes

- **Radiance presets answer an alias only if their yaml lists it.** The router forwards the requested model name as
  given and `radiance-child.py` renames only the yaml's model id to the preset name, so `huihui-qwen4-128k` and the
  other short aliases of the huihui Radiance presets returned 404 until each preset's router aliases were copied into
  its yaml's `aliases:` (the stock presets already did this).
- The router starts each Radiance child on a port of its own; the yaml's `port` is not used. kld.sh finds the child's
  port by its `--alias`.

## Inkling faster: 203 tok/s on coding turns, up from 160 (2026-12-25)

The quicker setup found for the stock Inkling ([radiance-inkling.md](radiance-inkling.md#faster-205-toks-on-coding-turns-up-from-161-2026-12-25): Radiance 2.13.0 with a small change made here, drafts
coupled to the model's own draws, the drafter's window kept between turns) gains as much on this build. Same model file, both cards, 256K window, 192 saved coding turns a setup.

**On the router since 2026-12-25** under the same name ([huihui-inkling2-mini-u6e.yaml](radiance/huihui-inkling2-mini-u6e.yaml)). The setup before it is kept as [hink-now.yaml](benchmarks/radiance-213/hink-now.yaml).

| | setup of 2026-12-12 | **new setup** |
|---|---:|---:|
| Writing, coding turns | 160 tok/s | **203 tok/s** (+27%, 95% interval 20 to 34) |
| First token of a follow-up turn, average | 0.50 s | **0.26 s** |
| First token of a new conversation (~21K tokens) | 2.61 s | 2.46 s |
| KLD against huihui's BF16 | 0.0027 | 0.0029 |
| Same top token as BF16 | 98.2% | 98.2% |
| Standard test, greedy, short prompts | 218 tok/s | 244 tok/s |
| Locked RAM | 28.9 GiB | 29.9 GiB |

Checked like the stock build ([how](radiance-inkling.md#checks)): drafting leaves the odds of every word alone (p = 0.22), the odds stated while writing agree with those of reading the text back (KLD 0.0022), and
an image, two tool calls in one reply and the four thinking levels work. It finds all five facts hidden in 120K and in 242K tokens, and wrote for twelve minutes of mixed coding traffic (322 requests)
without an error or a freeze. Through the router ([results](benchmarks/radiance-213/router-20261225/huihui-inkling-2-mini-abliterated-radiance-u6e-256k/)) it answers to its old names, loads
in 7 s and writes 200 tok/s on coding turns and 244 in the standard test.

Near the end of the window (250K tokens) it writes 87 tok/s, like the stock build's new setup (88; that one's old setup 79). Its own old setup was not measured there.

The coding tasks of [agent-eval.md](agent-eval.md) were not run on it.

## Files

Built files are kept here (`/mnt/fast/radiance-models/huihui-inkling-u6/`, `~/radiance-models/huihui-qwen38-27b/`) and on
Hugging Face (links above), not on barracuda.
The sources are on barracuda (`llm-models/huihui/Qwen3.8-27B-abliterated-bf16`, `Inkling-2-Mini-abliterated-src`,
each with SHA256SUMS) and deleted here.
