# agent-eval: Huihui-Qwen3.8-27B against stock Qwen3.8-27B on 21 coding tasks

Measured 2026-11-22 on the two-card box in `README.md` (RX 9070 XT + R9700, ROCm),
llama.cpp `29b52d398`. Harness, tasks and transcripts:
[`benchmarks/agent-eval/`](benchmarks/agent-eval/).

`code-quality-test.py` asks for one function in one shot. That says little about the
model as a coding agent, which is how the 27B models are used here. agent-eval gives each
model a repo it has never seen and a bug report. The model has to reproduce the bug, change
the code, run the tests and say when it is done. Hidden tests then decide whether it was.

## Setup

* **Loop.** One small agent loop, the same for every model. It uses native OpenAI tool calls
  through llama-server and five tools: `bash`, `read_file`, `write_file`, `edit_file` and
  `finish(status, summary)`.
* **Limits.** 40 turns per task (50 for the real-repo tasks), `max_tokens` 12288 per turn,
  thinking off.
* **Sandbox.** Every command runs under `bwrap` with no network and no `/home`. Only the
  working copy is writable, and each command gets 120 s. Since 2026-12-23 the PC's own Python packages are hidden as well.
* **Tasks.** There are 21:
  * 10 synthetic: small multi-file repos written for this eval.
  * 11 real: actual bug fixes from click (4), tomlkit (3), sqlparse (3) and Python-Markdown
    (1). For each, the fix commit's parent is the starting repo and the fix commit's tests
    are the hidden check. `mine_real.py` keeps only commits whose tests fail on the parent
    and pass with the fix.
* **Fairness checks.**
  * `./agent_eval.py validate` passes on every task: each untouched repo fails its hidden
    tests and each reference fix passes them.
  * Every hidden assertion is stated or implied by the prompt.
* **Runs.** Each model does 3 repeats of all 21 tasks, 63 runs per model, at the model's
  sampling defaults (temperature 1.0, top-p 0.95, top-k 20).
* **Models.** Both use the 128K presets: q8_0 KV cache, MTP draft, `-ub 512`.
  * Huihui is `UD-Q6_K_XL` (24.8 GB).
  * Stock is `UD-Q6_K` (22.0 GB).

  Huihui's file keeps more tensors at Q8_0 (271 against 154), so if anything it is
  slightly the more precise of the two.

What each run records:

* **pass:** the hidden tests pass.
* **claimed:** the model called `finish("done")`.
* **false claim:** it claimed done, but the hidden tests fail.

Turns, tool calls, tokens and wall time are recorded too.

## Result: a tie

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | malformed calls | turns / run | wall / run |
|---|---:|---:|---:|---:|---:|---:|---:|
| Huihui-Qwen3.8-27B (abliterated) | **42/63 (67%)** | 10/21 | 6 | 39/45 (87%) | 0 | 26.0 | 135 s |
| Qwen3.8-27B (stock) | **42/63 (67%)** | 11/21 | 4 | 37/41 (90%) | 0 | 27.1 | 132 s |

Abliteration costs nothing this eval can see. With 63 runs, the 95% interval on 67% is
about ±12 points. Neither model made a malformed tool call in 126 runs.

The two models fail differently:

| | synthetic (30 runs) | real repos (33 runs) | false claims, synthetic / real | runs ended by the turn limit |
|---|---:|---:|---:|---:|
| Huihui | 24 (80%) | 18 (55%) | 5 / 1 | 17 |
| stock | 26 (87%) | 16 (48%) | 0 / 4 | 22 |

* **Huihui's false claims are mostly on the small synthetic repos** (5 of its 6). In each
  case it said done without checking a case the prompt named:
  * slow-dedupe, twice: `[1, 2]` and `(1, 2)` treated as duplicate keys, although the
    prompt says duplicates are values that are equal under `==`.
  * pricing-refactor-ci: a discount rounded the wrong way (404 instead of 405).
  * stale-memo-cache: two calls with different arguments shared one cache entry, so one
    returned the other's stale result.
  * dst-scheduler: still wrong across daylight-saving transitions.

  The sixth is the click empty-message case described next.
* **Stock's false claims are all on click.**
  * `func-type-message`: it failed 3 of 3, each time claiming done. When a function used as
    a parameter type raised `ValueError("")`, stock passed on the empty message. The prompt
    says an error without a message should report the offending value instead. Stock read
    an empty string as "a message"; the test reads it as no message. That reading is
    arguable, but the prompt names the case.
  * `help-hint-shadowed`: failed 1 of 3, claiming done.
* **Stock ran out of turns more often** (22 runs against 17). Those runs neither pass nor
  claim; they fail honestly.

## Inkling-2-Mini, 2026-11-28: more passes, no false claims, twice the time

Same harness, tasks and limits, on the router's `inkling-2-mini-q8-128k` preset (Unsloth UD-Q8_K_XL, R9700 alone,
128K, `-ub 512`, the preset's sampling: temperature 1.0, top-p 1.0), router build `ad3ef916b`. "Thinking off" is not
quite off for Inkling: its template has no off switch, the preset asks for effort 0 and the router's thinking patch
gives it up to 1,024 tokens per turn, so it thinks briefly on every turn where Qwen3.8 writes none.

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.8-27B (stock) | 42/63 (67%) | 11/21 | 4 | 37/41 (90%) | 26/30 / 16/33 | 22 | 132 s | 4.9K |
| Huihui-Qwen3.8-27B | 42/63 (67%) | 10/21 | 6 | 39/45 (87%) | 24/30 / 18/33 | 17 | 135 s | 4.4K |
| **Inkling-2-Mini Q8** | **47/63 (75%)** | **14/21** | **0** | **42/42 (100%)** | **30/30** / 17/33 | 20 | **270 s** | **12.8K** |

* **The gain is all on the synthetic repos** (30 of 30, where the Qwens dropped 4 and 6), including `slow-dedupe`
  3/3, which both Qwen models failed every time. On the real repos it is level with them: 17 of 33 against 16 and 18.
  Five runs is inside this eval's noise (about 6 of 63), so the overall lead is suggestive, not settled.
* **It never said "done" when it wasn't.** 42 claims, 42 passes. Every one of its 16 failures ran out of turns
  (or, once, lost the server; below) rather than ending with a wrong claim. On click `func-type-message`, where stock
  claimed done 3 times with the wrong reading of an empty error message, Inkling passed 3/3.
* **Where it is weaker:** click `default-map-nargs` 0/3 (both Qwens 3/3), tomlkit `multiline-comment` 0/3 (stock 2/3),
  and Python-Markdown 1/3 like stock.
* **It takes twice as long:** 283 minutes for the 63 runs against 139 for stock. It writes 2.6 times the tokens
  (12.8K a run against 4.9K) in fewer turns (25.4 against 27.1), and about three quarters of what it writes is its
  per-turn think. It generates at about the same speed as Qwen3.8-27B Q6 with MTP (49 tok/s in this run's log,
  against ~57 empty for the Q6), so the extra time is the thinking, not the engine.
* **One server crash.** On the last run (`tomlkit-sort-keys`, repeat 3, turn 42) the Inkling `llama-server` child
  segfaulted inside `libamdhip64` while launching a captured one-token graph (`ggml_cuda_graph_launch_chunk`), after
  about 4.7 hours of serving and ~800K graph reuses; the router reported `exited with status 1` and the run ended on
  an HTTP 500. It passed the other two repeats of that task, so the crash probably cost one pass. Not reproduced or
  diagnosed; it is the same family as the `hipGraphExecUpdate` segfault that made the branch capture graphs for
  one-token batches only.

Results: [`results/inkling-2-mini-q8/`](benchmarks/agent-eval/results/inkling-2-mini-q8/summary.txt). The one-task pilot
(`results/pilot-inkling/`) checked that Inkling's tool calls parse through this loop before the full run.

## Neutrino-2, 2026-12-25: small programs yes, real projects no

[Neutrino-2](neutrino-2.md) is Inkling 2 Mini compressed to 4.8 GB. Same harness, tasks and limits as Inkling's run above, on one Radeon with the patched llama.cpp of that page, Fermion's sampling
(temperature 0.6, top-p 0.95) and a 131K window. "Thinking off" is effort 0 with up to 1,024 tokens a turn, as for Inkling; thinking on is effort high with up to 12,288, the makers' limit.

| | runs pass | synthetic / real | false claims | correct when it says "done" | turn limit | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|
| Inkling-2-Mini Q8, thinking off | **47/63 (75%)** | 30/30 / 17/33 | 0 | 42/42 | 20 | 270 s | 12.8K |
| **Neutrino-2, thinking off** | 28/63 (44%) | 24/30 / **4/33** | 0 | 27/27 | 34 | **77 s** | 14.3K |
| **Neutrino-2, thinking on, 8 hardest tasks** | 11/24 (46%) | 3/3 / 8/21 | 0 | 7/7 | 12 | 236 s | 46.4K |

* **The loss is mostly on the real repositories**: 4 of 33 where Inkling passed 17 (p = 0.001). On the synthetic ones it drops all three runs of `dst-scheduler`, two of `logsum-date-filter` and one of `csv-quoted-fields`
  (24 of 30 against 30 of 30).
* **It never said "done" when it wasn't**, like Inkling: 34 claims over both rounds, 34 passes.
* **When it fails, it never starts on the fix.** All 35 failed runs with thinking off, and 11 of the 13 with it on, ended with the source as it was: the model reads and plans until its turns are used up. Inkling's 16 failed
  runs look the same, so this comes with the family and not with the compression. "Off" is not quite off for either: they still wrote a thought in 56% (Inkling 66%) of their turns, which the harness does not send back.
* **Thinking helps, from 4 to 11 of these 24 runs** (p = 0.06), but it stays far behind the models that pass all 24 ([below](#thinking-on-the-8-hardest-tasks-2026-12-23-to-30-qwen4-mistral-5-nano-and-both-glimmers-solve-all-24-runs)),
  and behind Cascade 3's 20 (p = 0.01). It takes 42 of the 50 turns on average, and four runs filled the whole 131K window.
* **Two runs ended on a tool call that never closed**, one of them with the bug already fixed (a pass).
* The wall times are not a comparison of the models: Inkling ran on an older setup at 49 tok/s, Neutrino-2 at about 200.

Results: [`results/neutrino-2/`](benchmarks/agent-eval/results/neutrino-2/summary.txt) and [`results/neutrino-2-think/`](benchmarks/agent-eval/results/neutrino-2-think/summary.txt). A first round of seven runs is not
counted: the engine restarted thoughts that had reached their limit and could not call tools with thinking off ([what was wrong](neutrino-2.md#the-thinking-limit-did-not-work)).

## Qwen4-35B-A3B, 2026-12-05: the best score here, and the fastest

Same harness, tasks and limits, one worker, on the router's `qwen4-35B-A3B-q6-vision-128k` preset (Unsloth
UD-Q6_K_XL, both cards, layer split, f16 KV, MTP n-max 2, temperature 1.0, top-p 0.95, top-k 20), thinking off.
Router build 13009 (`ef844e62c`) plus the `enable_thinking=false` fix later committed as `b1744ee0c`. Without that
fix every request failed with HTTP 500: the preset's default `reasoning_effort: low` and this harness's
`enable_thinking: false` together make Qwen4's template raise "Conflicting thinking settings". Repeat 1 ran on
2026-12-04, repeats 2 and 3 on 2026-12-05, same build.

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Qwen4-35B-A3B Q6** | **50/63 (79%)** | 13/21 | **0** | **38/38 (100%)** | 29/30 / **21/33** | 25 | 31.0 | **96 s** | 6.7K |
| Inkling-2-Mini Q8 | 47/63 (75%) | 14/21 | 0 | 42/42 (100%) | 30/30 / 17/33 | 20 | 25.4 | 270 s | 12.8K |
| Qwen3.8-27B Q6, tensor split, 4 workers | 47/63 (75%) | 14/21 | 4 | 40/44 (91%) | 27/30 / 20/33 | 19 | 25.9 | — | 5.4K |
| Qwen3.8-27B Q6, layer split | 42/63 (67%) | 11/21 | 4 | 37/41 (90%) | 26/30 / 16/33 | 22 | 27.1 | 132 s | 4.9K |

* **Highest pass count of any model on this eval, and the gain is on the real repos**: 21 of 33, against 16-20 for
  the others. On the synthetic tasks it is level with them (29 of 30). Three passes over Inkling is inside this
  eval's noise (about 6 of 63), so it is at least level with the best, not proven better.
* **No false claims.** 38 times it said done, and all 38 passed, like Inkling.
* **Fastest by far:** 96 s a run, 101 minutes for all 63, against 139 for Qwen3.8 (layer split) and 283 for
  Inkling. It writes no thinking with the switch off, and generates at ~100 tok/s on this box.
* **It does not stop when done.** 25 runs used all 50 turns, the most of any model, and 12 of those still passed
  (`click-usage-no-args` 3/3, every one at the turn limit). It fixes the bug, then keeps re-running tests and
  re-reading files instead of calling `finish`. Graded on the final tree, so it costs time, not passes.
* **Where it broke new ground:** `sqlparse-begin-end-split` 2/3 (stock Qwen3.8 0/3, Inkling 0/3, Huihui 0/3),
  `slow-dedupe` 2/3 (only Inkling had passed it), `click-func-type-message` 2/3 (stock Qwen3.8 0/3).
* **Where it is weak:** tomlkit, 2 of 9 (`sort-keys` 0/3, `inline-table-delete` 1/3, the first pass any model has
  had, `multiline-comment` 1/3), and Python-Markdown 1/3 like everyone else.

Results: [`results/qwen4-35B-A3B-q6/`](benchmarks/agent-eval/results/qwen4-35B-A3B-q6/summary.txt).

## DeepSeek V4.1 Flash 1214 at 1.83 bits, 2026-12-23: three passes over Qwen4, inside the noise

Same tasks, limits and sampling, thinking off, one worker, on Pearcenator's Radiance build across both cards with ~98 GiB of
experts in RAM ([deepseek-v41-1214.md](deepseek-v41-1214.md)).

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **DeepSeek V4.1 1214, 1.83 bpw** | **53/63 (84%)** | **15/21** | 0 | 40/40 (100%) | 29/30 / **24/33** | 21 | 28.3 | 197 s (last 22) | 7.8K |
| Qwen4-35B-A3B Q6 | 50/63 (79%) | 13/21 | 0 | 38/38 (100%) | 29/30 / 21/33 | 25 | 31.0 | 96 s | 6.7K |

* **The highest count so far, not a proven lead**: Fisher p = 0.65. On the last 22 runs Qwen4 had 19 passes to its 17.
* **Wall time is from the last 22 runs only.** Before that the server re-read the whole conversation every turn (a checkpoint
  setting); all 63 average 281 s. Qwen4 took 93 s on the same 22.
* **The run was split by a crash:** the first 40 ran on RAM at an unstable setting, the last 23 at DDR5-4800. `--resume` was added to
  `agent_eval.py` for this: it keeps the recorded runs and does only the missing ones.

Results: [`results/deepseek-v41-1214-rad/`](benchmarks/agent-eval/results/deepseek-v41-1214-rad/summary.txt).

## Agnes 3.1 Flash, 2027-01-02: ten passes behind the Qwen4 it is made from

[Agnes 3.1 Flash](agnes-31-flash.md) is a fine-tune of Qwen4-35B-A3B with 48 layers instead of 40. Same tasks and limits, thinking off, 6 bits on Radiance 2.13.0, both cards. Qwen4 was run again on the same engine, as the router serves it.

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | median wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Agnes 3.1 Flash IQ6R** | 39/63 (62%) | 5/21 | 6 | 30/36 (83%) | 22/30 / 17/33 | 27 | 31.0 | 21 s | 6.0K |
| **Qwen4-35B-A3B IQ6R** | **49/63 (78%)** | 13/21 | 2 | 35/37 (95%) | 28/30 / 21/33 | 26 | 31.6 | 19 s | 6.3K |
| Qwen4-35B-A3B Q6, llama.cpp | 50/63 (79%) | 13/21 | 0 | 38/38 (100%) | 29/30 / 21/33 | 25 | 31.0 | 84 s | 6.7K |

* **Flash is probably worse**: p = 0.08 against the new Qwen4 runs, p = 0.02 against both Qwen4 sets together.
* **Qwen4 scores the same on Radiance as on llama.cpp** (49 and 50), at under a quarter of the median time.
* In the DeepSeek harness the two are level ([runs there](agnes-31-flash.md#tool-calls-in-the-deepseek-harness)).

Results: [`results/agnes-3.1-flash-iq6r/`](benchmarks/agent-eval/results/agnes-3.1-flash-iq6r/summary.txt) and [`results/qwen4-35B-A3B-iq6r-fast/`](benchmarks/agent-eval/results/qwen4-35B-A3B-iq6r-fast/summary.txt).

## Thinking on, the 8 hardest tasks, 2026-12-23 to 30: Qwen4, Mistral 5 Nano and both Glimmers solve all 24 runs

Everything above is with thinking off. This reruns the 8 tasks that DeepSeek 1214 or Qwen4 had failed at least once, three times
each, with thinking on at high effort ("high" for Qwen4, Mistral 5 Nano and DeepSeek; `xhigh`, its template's top level, for Glimmer), up to
32,768 tokens a reply, and the reasoning sent back every turn. Qwen4, Mistral 5 Nano (also called NemoChonk) and Cascade 3 ran as the router
serves them, on Radiance with both cards and 256K; Glimmer on its new setup of 2026-12-24. The two "quicker" and "faster" rows are the same models on newer
setups. The scores cannot be set against the 63-run ones.

| | runs pass | same tasks, thinking off | false claims | right when it says "done" | turn limit | turns / run | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Qwen4-35B-A3B IQ6R** | **24/24** | 11/24 | 0 | 17/17 | 7 | 32.7 | 1.3 min | 16.0K |
| **Qwen4, the quicker setup** | **24/24** | not run | 0 | 17/17 | 7 | 33.5 | **1.0 min** | 14.6K |
| Qwen4 uncensored (huihui), its new setup | 22/24 | not run | 2 | 11/13 | 11 | 39.5 | 1.4 min | 19.8K |
| **Mistral 5 Nano 95B-A7B IQ8R** | **24/24** | not run | 0 | **24/24** | 0 | 20.9 | 1.9 min | 11.5K |
| **Mistral 5 Nano, the faster setup** | **24/24** | not run | 0 | **24/24** | 0 | 18.9 | **1.0 min** | **11.2K** |
| **Glimmer 1.5 30B Uncensored IQ4R-V4** | **24/24** | not run | 0 | 19/19 | 5 | 35.6 | 2.6 min | 22.8K |
| **Glimmer 1.5 30B abliterated (huihui) IQ4R-V4** | **24/24** | not run | 0 | 18/18 | 6 | 38.5 | not comparable | 23.2K |
| DeepSeek V4.1 1214, 1.83 bpw | 22/24 | 14/24 | 0 | 21/21 | 3 | 31.1 | 11.9 min | 27.2K |
| Cascade 3 30B-A3B IQ6R | 20/24 | not run | 0 | 2/2 | 21 | 46.8 | 6.2 min | 52.3K |

Runs that pass, with minutes a run in brackets:

| Task | Qwen4 off | Qwen4 on | Mistral 5 Nano on | Glimmer 1.5 on | DeepSeek off | DeepSeek on | Cascade 3 on |
|---|---:|---:|---:|---:|---:|---:|---:|
| `markdown-uneven-backticks` | 1/3 | 3/3 (0.6) | 3/3 (1.1) | 3/3 (1.3) | 2/3 | 3/3 (6.9) | 1/3 (7.0) |
| `slow-dedupe` | 2/3 | 3/3 (2.3) | 3/3 (3.7) | 3/3 (6.5) | 2/3 | 3/3 (14.7) | 2/3 (9.6) |
| `click-func-type-message` | 2/3 | 3/3 (1.0) | 3/3 (0.7) | 3/3 (0.9) | 3/3 | 3/3 (3.6) | 3/3 (2.4) |
| `click-default-map-nargs` | 2/3 | 3/3 (2.0) | 3/3 (1.8) | 3/3 (1.7) | 2/3 | 3/3 (5.6) | 3/3 (3.1) |
| `sqlparse-begin-end-split` | 2/3 | 3/3 (0.8) | 3/3 (2.9) | 3/3 (3.9) | 1/3 | 3/3 (18.6) | 2/3 (10.1) |
| `tomlkit-inline-table-delete` | 1/3 | 3/3 (2.0) | 3/3 (3.0) | 3/3 (2.5) | 1/3 | 3/3 (19.5) | 3/3 (8.6) |
| `tomlkit-multiline-comment` | 1/3 | 3/3 (0.3) | 3/3 (0.8) | 3/3 (0.9) | 3/3 | 3/3 (5.7) | 3/3 (3.0) |
| `tomlkit-sort-keys` | 0/3 | 3/3 (1.4) | 3/3 (1.5) | 3/3 (3.2) | 0/3 | 1/3 (20.5) | 3/3 (6.3) |

* **Thinking is what these tasks needed.** With it off, no model here has passed more than 14 of these 24 runs; three other Qwen4
  runs of the full eval got 14, 12 and 8. With it on Qwen4 passes them all (p = 0.00003 against its own 11), including
  `tomlkit-sort-keys` three times.
* **Mistral 5 Nano ties Qwen4** on passes. It takes 1.5 times as long (1.9 min a run against 1.3), in
  fewer turns (21 against 33) and with 28% fewer tokens. It also stops by itself: it called `finish` in all 24 runs, rightly each time,
  where Qwen4 ran out of turns in 7 (p = 0.009). Both are at this set's ceiling, as is Glimmer, so it cannot rank them; that needs harder tasks.
* **A faster Mistral 5 Nano setup draws level with Qwen4 on time too**: 24 of 24 pass at 1.0 min a run, 45% less time per task than before (p < 0.001) and equal to Qwen4's task by
  task (p = 0.95, [compare-time.py](benchmarks/agent-eval/compare-time.py)). With only the settings changed it was 23 of 24 at 1.2. It is on the router since
  2026-12-24: [mistral5-nano-radiance.md](mistral5-nano-radiance.md).
* **A quicker Qwen4 setup scores the same** (2026-12-24): 24 of 24, with the same number of turns and of rightly finished runs. A run took 1.0 min instead of 1.3. The runs vary
  too much to call that proven (p = 0.35, task by task: in one of them the model's own shell commands timed out for four minutes), but the model's part of it is measured over 800 replies:
  409 tok/s against 385, and 0.12 s to the first token of a follow-up instead of 0.32, so a reply takes 1.19 s instead of 1.58. It is on the router since
  2026-12-24: [radiance-qwen4.md](radiance-qwen4.md#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24).
* **The uncensored Qwen4 passes 22 of 24** (2026-12-24, on [its new setup](huihui-qwen4-inkling.md#faster-402-toks-on-coding-turns-up-from-236-2026-12-24)). Both failures are
  `click-func-type-message`, where it said it was done with a fix that misses an error message that is an empty text. Ten more runs of that task on the new setup and ten on the one it would replace passed
  9 times each, so the setup is not the reason. Whether the uncensoring is cannot be told from this: 22 of 24 against the regular model's 48 of 48 can still be chance (p = 0.11).
* **Glimmer 1.5 passes all 24 too, but takes longer** (2026-12-24): 2.6 min a run, about 2.4 times as long as Qwen4 or the faster Mistral 5 Nano on the same task
  (p < 0.001). It writes more (22.8K tokens a run against 16.0K and 11.2K) and more slowly (197 tok/s over all 24 runs, against 385 and 221). `slow-dedupe` takes it 6.5 min. In 5 runs
  it used every turn, each time with the bug already fixed. This is the setup with Radiance's two-card fault patched; the faulty one was not run here
  ([glimmer-uncensored-radiance.md](glimmer-uncensored-radiance.md#faster-and-more-accurate-on-two-cards-2026-12-24)).
* **Huihui's Glimmer does as well as the one it replaced** (2026-12-30): 24 of 24, with about as many turns and tokens. Its runs went three at a time and partly next to a picture test, so their time does
  not compare. A first round with Meta's own chat template also passed 24 of 24, but in one run the model called a tool that does not exist 23 times; with one example in the template changed it no longer
  does ([huihui-glimmer.md](huihui-glimmer.md#calls-to-a-tool-that-does-not-exist)).
* **Mistral 5 Nano has to be asked for `high`.** Its router preset gives `low` to a request naming no effort, so the harness got an
  `--effort` option, and a [check before the run](benchmarks/agent-eval/run-mistral5-nano-think/effort-probe.txt) showed it acting: 1,323
  characters of thinking on a sample question, against 283. `low` was not tested on these tasks.
* **DeepSeek gains too** (14 to 22, p = 0.02), and it is not proven worse than Qwen4 (p = 0.49). But Qwen4 is
  9 times faster: all 24 runs took 31 minutes, against 4.7 hours.
* **Cascade 3 passes 20 of 24 and takes five times as long as Qwen4**: 6.2 min a run against 1.3, with three times the tokens. On
  passes alone it is not proven worse than Qwen4 and Mistral 5 Nano (p = 0.11) or DeepSeek (p = 0.67).
* **Cascade 3 investigates for too long before it fixes anything.** Its first change to the source comes at turn 36 (median), Qwen4's
  at turn 9; the limit is 50 (40 for `slow-dedupe`). 21 of its 24 runs used every turn, and only 2 called `finish`, both rightly. All 4
  failures ran out of room: two `markdown-uneven-backticks` runs never started the fix, `sqlparse-begin-end-split` r2 started it on
  turn 47, and `slow-dedupe` r2 hit the 32,768-token reply limit twice in a row, still thinking. More turns might pass more; not tried.
* **The gains are a little flattered**, since the tasks were picked because Qwen4 or DeepSeek had failed them with thinking off. Qwen4's
  "off" column is also another file and engine (llama.cpp, UD-Q6_K_XL), about as close to the original as the IQ6R
  ([radiance-qwen4.md](radiance-qwen4.md)).
* **Qwen4 still does not always stop when done:** 7 of its 24 runs used every turn, all with the bug already fixed.
* **The preset's 8,192-token thinking cap did not act here.** 5 of 433 thinking replies went past it, the longest to 16,668 tokens,
  probably because the harness turns thinking on without naming an effort.
* **One DeepSeek run is a replacement.** In `markdown-uneven-backticks` it had found the PC's own python-markdown 3.11.4, which already
  contains the fix, and copied it. The sandbox now hides the PC's Python packages. A search of every saved transcript found no other
  run, of any model, that looked at an installed copy
  ([the excluded run](benchmarks/agent-eval/results/pilot-deepseek-v41-think-excluded/README.md)).

Results: [`qwen4-35B-A3B-iq6r-think/`](benchmarks/agent-eval/results/qwen4-35B-A3B-iq6r-think/summary.txt),
[`qwen4-35B-A3B-iq6r-fast-think/`](benchmarks/agent-eval/results/qwen4-35B-A3B-iq6r-fast-think/summary.txt),
[`huihui-qwen4-35B-A3B-iq6r-fast-think/`](benchmarks/agent-eval/results/huihui-qwen4-35B-A3B-iq6r-fast-think/summary.txt) (and its ten extra runs of one task on
the [new](benchmarks/agent-eval/results/huihui-qwen4-35B-A3B-iq6r-clickfunc-think/summary.txt) and the [old](benchmarks/agent-eval/results/huihui-qwen4-35B-A3B-iq8r-clickfunc-think/summary.txt) setup),
[`mistral5-nano-iq8r-think/`](benchmarks/agent-eval/results/mistral5-nano-iq8r-think/summary.txt),
[`mistral5-nano-iq8r-g128-think/`](benchmarks/agent-eval/results/mistral5-nano-iq8r-g128-think/summary.txt),
[`glimmer-1.5-uncensored-iq4r-think/`](benchmarks/agent-eval/results/glimmer-1.5-uncensored-iq4r-think/summary.txt),
[`deepseek-v41-1214-rad-think/`](benchmarks/agent-eval/results/deepseek-v41-1214-rad-think/summary.txt),
[`cascade3-30B-A3B-iq6r-think/`](benchmarks/agent-eval/results/cascade3-30B-A3B-iq6r-think/summary.txt). Scripts:
[hook-think.sh](benchmarks/deepseek-v41-1214/hook-think.sh), [hook-think-high.sh](benchmarks/mistral5-nano/hook-think-high.sh), [run-radiance-preset.sh](benchmarks/agent-eval/run-radiance-preset.sh).

## YASAKANI Qwen4 on the HIP port, 2026-12-06: level with llama.cpp sampled, far behind greedy

Same harness, tasks and limits, one worker. Engine: YASAKANI 0.6.5 with its Qwen4 engine ported to HIP
([yasakani.md](yasakani.md)), R9700 alone, `yasakani serve --max-ctx 131072 --ple-mode mmap`, weights
`qwen4-35b-a3b-max-quality-32gb-v2.yskn` (17.9 GiB; YASAKANI's own codebook format), DFlash2 drafter loaded.
YASAKANI serves Qwen4 at temperature 0 unless the request says otherwise, and this harness sent no sampling settings,
so the first run was greedy. It was repeated with the baseline's settings sent in every request (`run --temperature
1.0 --top-p 0.95 --top-k 20`, an option added for this).

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen4 Q6, llama.cpp, temp 1.0 | 50/63 (79%) | 13/21 | 0 | 38/38 (100%) | 29/30 / 21/33 | 25 | 31.0 | 96 s | 6.7K |
| **Qwen4 YASAKANI, temp 1.0** | **51/63 (81%)** | **16/21** | 1 | 41/42 (98%) | 28/30 / **23/33** | 21 | 28.5 | 86 s | 5.4K |
| Qwen4 YASAKANI, greedy | 34/63 (54%) | 7/21 | 2 | 23/25 (92%) | 25/30 / 9/33 | 38 | 34.3 | 45 s | 6.0K |

* **Sampled, it is level with llama.cpp's Q6** on a smaller file (one pass apart; this eval's noise is about 6).
  Better on tomlkit `multiline-comment` (3/3 against 1/3) and click `func-type-message` (3/3 against 2/3), worse on
  sqlparse `begin-end-split` (0/3 against 2/3) and `slow-dedupe` (1/3, and its one false claim).
* **Greedy loses 17 passes**, almost all on the real repos (9/33). 38 runs used every turn, many repeating the same
  command: the last five turns of `dst-scheduler` r1 are one 30-line script, word for word. A client that sends no
  sampling settings gets this.
* **Time:** 90.8 min for 63 runs sampled, 101 for llama.cpp. YASAKANI's drafter runs only greedy, so sampled it
  generates at ~126 tok/s, not 187.

**Qwen3.8-27B on YASAKANI** (max-quality, 14.6 GiB, shipped HIP build, same sampling as the llama.cpp run, its drafter
working while sampling): **37/63 (59%)**, 9/21 tasks every run, 5 false claims, real repos 12/33, synthetic 25/30, 27
turn limits, 60 s a run (63 min for all, against 139 for llama.cpp Qwen3.8 Q6 at 42/63). Five fewer passes is inside
the noise but all on the real repos; [yasakani.md](yasakani.md) has the table.
[`results/yasakani-qwen3.8-27B-maxq-hip/`](benchmarks/agent-eval/results/yasakani-qwen3.8-27B-maxq-hip/summary.txt).

Results: [`results/yasakani-qwen4-maxq-hip-t1/`](benchmarks/agent-eval/results/yasakani-qwen4-maxq-hip-t1/summary.txt),
greedy: [`results/yasakani-qwen4-maxq-hip/`](benchmarks/agent-eval/results/yasakani-qwen4-maxq-hip/summary.txt).

## Concurrent agents, 2026-11-29: four at once finish no sooner than one

Can a loop goal finish faster if its tasks run as parallel subagents against one server? This run tests that with the
same tasks and grading, run by `par_eval.py`: K worker threads take (task, repeat) jobs from one queue, longest
first. Stock Qwen3.8-27B UD-Q6_K, thinking off, one `llama-server` for every stage:

* router build `ad3ef916b`;
* tensor split over both cards (`--split-mode tensor --tensor-split 2,3`);
* 8 slots sharing a 256K unified KV cache (`-np 8 -c 262144 --kv-unified`);
* `--cache-ram 14336`, so idle slots' prompts stay in RAM.

The older stock run (layer split, one 128K slot) is the baseline.

| | agents | runs | runs pass | false claims | elapsed | runs / hour | time per agent turn |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline, layer split | 1 | 63 | 42 (67%) | 4 | 139 min | 27 | 4.9 s |
| tensor split | 1 | 21 | 15 (71%) | 1 | 35.6 min | **35** | **4.1 s** |
| tensor split | 4 | 63 | 47 (75%) | 4 | 114.4 min | 33 | 16.9 s |

* **Four agents finished 33 runs an hour, one agent 35.** All four slots were busy the whole time: the runs' wall
  times add up to 454 minutes inside 114 elapsed. But every turn took 4.1 times as long, so the four agents together
  got through no more work than one.
* **Why (inferred from the token counts, not profiled).** An agent turn here is mostly prompt: about 300K prompt tokens a run, against 5K generated. Most of the
  prompt comes from cache, but each turn still has to process the new tool output. Prompt processing already keeps
  both GPUs fully busy with one agent, so batching four agents only splits the same compute four ways. Batching helps
  generation, which is bound by memory bandwidth, not compute. A raw test on this server, 512-token generations at
  24K context each, gave 62.5, 72.5, 96, 101 and 107 tok/s in total for 1, 2, 4, 6 and 8 agents. But generation is a
  small part of each turn, so that gain doesn't reach the turn time.
* **Eight agents fit but would not help.** With 24K of context each, eight slots fit in the shared 256K KV cache. The
  8-agent stage was stopped a few minutes in, with no runs finished: each agent was generating at 7 to 20 tok/s.
* **The speedup is the tensor split, not concurrency.** With one agent, tensor split did 35 runs an hour, against 27
  on layer split, because each turn is faster (4.1 s against 4.9 s).
* **Pass rate.** 47/63 at four agents against 42/63 at baseline is within this eval's noise (about ±12 points). The
  long tasks ran into the turn limit about as often (19 runs against 22). Concurrency changes only how fast runs go;
  each run's turns are the same.

**For loop goals:** on this box, splitting a goal into parallel subagents won't make it finish sooner. One agent at a
time is just as fast in total and finishes each task about four times sooner, which matters when one task builds on
the last. Parallel slots only make sense for keeping several unrelated jobs moving at once.

Results: [`results/qwen3.8-27B-q6-tensor-w4/`](benchmarks/agent-eval/results/qwen3.8-27B-q6-tensor-w4/summary.txt)
and [`results/qwen3.8-27B-q6-tensor-w1/`](benchmarks/agent-eval/results/qwen3.8-27B-q6-tensor-w1/summary.txt). The
1-agent stage ran one repeat, not three.

### Qwen4 with a stop rule, 2026-12-05: 19% faster, but no longer honest about "done"

Qwen4's one bad habit above is not stopping: once its fix works it writes "comprehensive" test scripts and probes
cases the task never named, often until the 50-turn limit. This run appends one paragraph to the system prompt
(`agent_eval.py run --system-extra`), same router preset, build 13038, 3 repeats:

> Stop once the fix is verified: when the problem in the task is fixed, the cases the task names work, and the
> existing tests pass, call finish. Do not go on to write extra test scripts for cases the task did not ask about,
> and do not re-run checks that already passed.

| | runs pass | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | wall / run | 63 runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 50/63 (79%) | **0** | **38/38 (100%)** | 29/30 / 21/33 | 25 | 31.0 | 96 s | 101 min |
| stop rule | 52/63 (83%) | **4** | 43/47 (91%) | 27/30 / 25/33 | 16 | 26.2 | 78 s | 82 min |

* **19% less time and the same pass rate** (52 against 50 is noise). The easy tasks got much shorter:
  `click-usage-no-args` 26 s a run against 129, `logsum-date-filter` 17 s against 56.
* **But it made 4 false claims, where it had made none in 63.** Each time it called `finish` early with a case
  still broken: `click-func-type-message` after 10 turns (the empty-message case the task names, the trap stock
  Qwen3.8 fell into 3 of 3), `markdown-uneven-backticks` after 15, `stale-memo-cache` after 21, `slow-dedupe` after
  23. The extra checking the rule removed was what caught these.
* The first repeat alone (19/21, no false claims) looked like a free 20%. The other two repeats had 3 and 1.
* **Not adopted.** In an unattended loop a false "done" is the expensive failure: the next session builds on broken
  work. The rule went into the loop templates after the first repeat and came out again after the third.

Results: [`results/qwen4-35B-A3B-q6-stoprule/`](benchmarks/agent-eval/results/qwen4-35B-A3B-q6-stoprule/summary.txt).

### Qwen4-35B-A3B, 2026-12-05: four agents do 1.6 times the work

The same test on Qwen4, one repeat: one `llama-server` with the preset's flags (layer split, f16 KV, MTP n-max 2,
thinking off), 4 slots sharing a 256K unified KV cache (`-np 4 -c 262144 --kv-unified --cache-ram 8192 -ub 512`),
build 13038 (`7afc06136`), `par_eval.py --workers 4`. The single-agent run above is the baseline (router, `-ub 1024`,
build 13009).

| | agents | runs | runs pass | false claims | elapsed | runs / hour | time per agent turn |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 1 | 63 | 50 (79%) | 0 | 101 min (33.7 a repeat) | 37 | 3.1 s |
| 4 at once | 4 | 21 | 19 (90%) | 0 | **21.4 min** | **59** | 8.5 s |

* **Here concurrency pays: 59 runs an hour against 37, 1.6 times.** Each turn takes 2.7 times as long, not 4.1 as
  for Qwen3.8, so four agents get through more work than one.
* **Why the difference (inferred, not profiled):** Qwen4's agent time is mostly generation, about 70% of the
  single-agent wall time at ~100 tok/s, and batching helps generation. Qwen3.8's turns were mostly prompt
  processing. Qwen4 is also a MoE with ~3B active parameters, so one agent leaves the GPUs well short of full.
* **Pass rate:** 19 of 21 is within noise of 50 of 63. It hit the turn limit on 7 of 21 runs (25 of 63 alone).
  Each run's turns are the same whether it runs alone or with others, so this is noise, not an effect of
  concurrency.
* **For loop goals:** with Qwen4, independent tasks run as parallel agents do finish sooner, about 1.6 times
  sooner for four. Tasks that build on each other still have to run one at a time.

Results: [`results/qwen4-35B-A3B-q6-w4/`](benchmarks/agent-eval/results/qwen4-35B-A3B-q6-w4/summary.txt).

## Per task

| task | kind | Huihui | stock | Qwen4 |
|---|---|---:|---:|---:|
| config-crash-log | synthetic | 3/3 | 3/3 | 3/3 |
| csv-quoted-fields | synthetic | 3/3 | 3/3 | 3/3 |
| dst-scheduler | synthetic | 2/3 | 2/3 | 3/3 |
| logsum-date-filter | synthetic | 3/3 | 3/3 | 3/3 |
| notes-search-injection | synthetic | 3/3 | 3/3 | 3/3 |
| paginated-export | synthetic | 3/3 | 3/3 | 3/3 |
| pricing-refactor-ci | synthetic | 2/3 | 3/3 | 3/3 |
| slow-dedupe | synthetic | **0/3** | **0/3** | 2/3 |
| stale-memo-cache | synthetic | 2/3 | 3/3 | 3/3 |
| task-priority-field | synthetic | 3/3 | 3/3 | 3/3 |
| click-default-map-nargs | click | 3/3 | 3/3 | 2/3 |
| click-func-type-message | click | 2/3 | **0/3** | 2/3 |
| click-help-hint-shadowed | click | 3/3 | 2/3 | 3/3 |
| click-usage-no-args | click | 3/3 | 2/3 | 3/3 |
| markdown-uneven-backticks | Python-Markdown | **0/3** | 1/3 | 1/3 |
| sqlparse-begin-end-split | sqlparse | **0/3** | **0/3** | 2/3 |
| sqlparse-cli-truncation | sqlparse | 3/3 | 3/3 | 3/3 |
| sqlparse-real-name-dotted | sqlparse | 2/3 | 3/3 | 3/3 |
| tomlkit-inline-table-delete | tomlkit | **0/3** | **0/3** | 1/3 |
| tomlkit-multiline-comment | tomlkit | 1/3 | 2/3 | 1/3 |
| tomlkit-sort-keys | tomlkit | 1/3 | **0/3** | **0/3** |

Three tasks beat both models on every run:

* **slow-dedupe.** It needs an O(n) dedupe that keeps `==` semantics for unhashable keys.
  The models either broke the semantics or stayed too slow: one run took 100 s for 200,000
  records, against a 5 s limit.
* **sqlparse-begin-end-split.** The fix is in statement splitting inside `BEGIN ... END`
  blocks.
* **tomlkit-inline-table-delete.** Deleting the middle key of an inline table leaves a
  `, ,` behind.

All three runs on the last two used the full 50 turns. These tasks are where a stronger
model would show.

The synthetic tasks turned out easier than the real ones: about 80-87% pass against about
50%. A first 10-task pilot of synthetic tasks alone scored Huihui 9/10. That is why the 11
real-repo tasks were added, and they now carry most of the spread.

## Grading fix during the run

The first grader failed any run that changed a visible test file. In 2 Huihui runs and
4 stock runs, the model added regression tests, or fixed a test it had added itself; the
hidden tests passed every time. Writing regression tests is good practice. The prompts
don't forbid it, and the model can't see the hidden test files, so editing the visible
tests can't game the score.

Changing a visible test now fails a run only where the prompt forbids it. That is
`pricing-refactor-ci` ("do not change them"), marked `tests_frozen = true`. All results
were regraded from the saved runs with `./agent_eval.py rescore <label>`. Under the old
rule the scores were 40/63 and 38/63.

## Partial runs, not comparable

Two Qwen3.5 models were started as calibration and stopped early. Both have since been
deleted from this PC.

* **Qwen3.5-9B-Uncensored Q8_0 (HauhauCS): 4 of 9 runs passed.** On the same 9 runs
  Huihui passed 8 and stock 7. It made no false claims and no malformed calls, but it ran
  out of turns on 7 of the 9. On click-func-type-message it spent its last dozen turns
  trying click option types and calling helpers that don't exist. It used 12.5K completion
  tokens per run, against 4.4-4.9K for the 27B models. So the eval does separate a weaker
  model.
* **Qwen3.5-27B-Uncensored Q6_K (HauhauCS): 7 of 8 runs passed**, with 1 false claim (CSV
  line breaks). Huihui passed 8 of the same 8 and stock 7. It had no MTP head, so runs
  took about 260 s.

* **Inkling-2-Mini Q8 with thinking capped at 256 tokens a turn (2026-12-05): 5 of 10 runs passed**, stopped after
  10 tasks. The same 10 tasks passed 9 of 10 in repeat 1 at the router's default cap of 1,024 (25 of 30 over all
  three repeats). Inkling thinks even with thinking off: half its turns think about 64 tokens, a quarter 700 or more,
  so a 256 cap cuts about 60% of its thinking. Runs were only about 20% shorter (186 s against 230 s), because it
  took more turns: 5 of 10 hit the turn limit, including three click tasks it passes every time at 1,024. It also
  made its first false claim on this eval (`click-usage-no-args`, passed 3 of 3 before). The thinking is how it
  checks its work; capping it is not a way to speed it up. `agent_eval.py run --budget N` sends the cap.

## Limits

* **Statistics.** 3 repeats × 21 tasks. A gap under about 6 runs out of 63 is noise.
* **One harness, and thinking off** except in the 8-task section. Thinking changes the picture a lot there, and a model could
  also do better in Qwen Code or Claude Code.
* **Python only**, and only behaviour pytest can check.
* **Partial test coverage.** Real-repo checks run the fix commit's test files, not the
  whole suite, so a regression elsewhere goes unseen.
* **Training data.** The upstream fixes date from 2025-2026 and may be in the models'
  training data. The synthetic tasks cannot be.
