# Qwen4 decode in llama.cpp: porting what YASAKANI showed (plan and log, from 2026-12-06)

**Status: started 2026-12-06. 67.0 -> 107.8 tok/s (+60.9%) without a drafter so far: small-K matmuls on RDNA4 (+7.6%), hyper-connection combine fusion (+2.7%), hyper-connection mix in two kernels (+9.0% with its follow-ups), reused q8_1 inputs (+1.8%), shared-expert gate fusion (+2.6%), GDN input fusions (+2.0%), GDN convolution step with the norms (+2.3%; +4.1% with MTP), GDN gated norm with ssm_out's q8_1 input (+1.6%; +2.0% with MTP), the hyper-connection mix writing the next matmul's q8_1 input (+1.6%; +1.2% with MTP), step 1's small-K mode limited to rows one warp covers in one pass (+5.8%; MTP unchanged), the attention layers' pooled indexer-key update in one kernel (+2.8%; +2.1% with MTP), the shared expert's gate+up+GLU fused at 3 columns and a looser q8_1 cache key (MTP +1.5%), the down matmuls' q8_1 input written by the gate+up kernel (+1.1%; +0.5% with MTP), the hyper-connection combine folded into the next mix's down kernel (+1.8%; +0.9% with MTP), the mix's down kernel on all CUs at 1 token (+1.1%; MTP unchanged), sparse flash attention on RDNA4 for long chats
(+13.0% at 64K; +11.6% at 64K and +14.0% at 124K with MTP; prefill at 124K +47%), the shared expert run as a 9th expert in the routed experts' kernels (+5.5%; +2.4% with MTP), the attention output gate in one kernel (+0.6%; +0.3% with MTP); for Q8_0 models step 18's fusion in an all-Q8_0 form (Q8_0 on both cards +2.3%; +2.7% with MTP); for unsloth's smaller quants step 18 with mixed expert types and the hyper-connection mix with a Q6_K up (UD-Q4_K_XL +6.3%, UD-IQ4_XS +27%: on one R9700 upstream 70.2 -> 116.5). Since `2d776ea57` all of it runs on RDNA4 only (other GPUs keep upstream's code) and the env switches are one, `GGML_CUDA_RDNA4_OFF`. Router preset with MTP 93.4 -> 123.0 tok/s (+31.7%) from this branch, 125.9 after the 2026-12-06 rebase onto upstream's MTP fixes, 129.4 with steps 18 and 19. The live router serves this branch since 2026-12-06. Output as close to a Q8_0 reference as the unfused path (KLD 0.0249 vs 0.0253).** Results are added as each step lands.

## Summary: problem, solution, what was done

Every speed is tok/s, from an A/B on the same build (old path against new path, alternating runs).
**Plain** = `llama-bench` tg256 on the R9700 alone, no drafter. **MTP** = the daily 128K router preset (both cards,
MTP n-max 2, f16 KV, 4 prompts x 512 tokens). The per-step gains multiply up to the totals: plain **67.0 -> 107.8
(+60.9%)**, MTP **93.4 -> 123.0 (+31.7%)** through step 16, then 125.9 after the rebase onto upstream's MTP fixes
and **129.4** with steps 18 and 19. Launches a decode token: **2,403 -> 829 (-65%)**; a 3-token verify pass
(`llama-bench -p 3`): 1,451 after step 11 -> **939**. Step 17 is for long chats: at 64K tokens of
context plain decode goes 76.4 -> **86.4**, the MTP preset 104.4 -> **116.5**, and at 124K 91.3 -> **104.0** (prefill
there 2,278 -> 3,347).

| step | problem | solution | plain | MTP | launches a token | output |
|---|---|---|---:|---:|---:|---|
| 1 | small-K matmuls (K = 256/512) ran at 131-196 GB/s: a whole 8-warp block per row, mostly idle lanes | allow mmvq's one-row-per-warp `small_k` mode on RDNA4 (net of two shapes it slowed, fixed in step 11) | 67.0 -> 72.1 **+7.6%** | 93.4 -> 95.9 **+2.7%** (steps 1+2) | 2,403 | same greedy text |
| 2 | the hyper-connection combine fusion never matched the current graph | register the 3-node form `sigmoid -> scale -> hc_post` (in upstream since `a8fd0643e`) | 72.1 -> 74.1 **+2.7%** | (with step 1) | 2,243 | bit-identical |
| 3 | 2-8 column matmuls (MTP verify) got 1 warp and 1 row per block on RDNA4: 200-277 GB/s | the generic warp/row counts, small_k at any column count | 74.2 -> 74.3 (pp3 159.0 -> 165.2, **+3.9%**) | 95.9 -> 98.6 **+2.9%** | 2,243 | verify sums reordered (KLD inside the floor) |
| 4 | each of 80 hyper-connection mixes a token took 8 launches and ~30 µs | two kernels (down: norm + down/inject matmul + scale; up: silu + up matmul + hc_pre), 1024-thread blocks at 3 tokens, int8 activations rounded like `quantize_q8_1` | 74.4 -> 81.1 **+9.0%** | 99.0 -> 104.2 **+5.3%** | 1,763 | KLD vs Q8_0 0.0249 (unfused 0.0253) |
| 5 | each matmul quantized its input again, even when the previous one read the same tensor | per-graph cache of q8_1 copies (8 slots, dropped on any overlapping write) | 81.0 -> 82.5 **+1.8%** | 104.5 -> 105.9 **+1.3%** | 1,673 | bit-identical |
| 6 | the shared expert's gate (matmul, sigmoid, mul, add) was 4 small kernels a layer | one kernel repeating each op's arithmetic | 82.2 -> 84.4 **+2.6%** | 105.7 -> 107.7 **+1.9%** | 1,553 | bit-identical |
| 7 | the GDN layer inputs (q norm, k norm, alpha/beta gate) were 5 small kernels a layer | two kernels: the q/k norms, then add + softplus*A + sigmoid | 84.3 -> 86.0 **+2.0%** | 107.5 -> 109.8 **+2.1%** | 1,463 | bit-identical |
| 8 | the GDN convolution step was 4 launches in plain decode and 5 in the MTP server's rollback graph | one kernel: window in registers, conv + silu, state update, q/k norms; both graph forms | 85.9 -> 87.9 **+2.3%** | 109.8 -> 114.4 **+4.1%** | 1,373 | bit-identical |
| 9 | the GDN layer end (norm*w, sigmoid gate, then ssm_out's own quantize) was 3 launches a layer | one kernel that also writes ssm_out's q8_1 input into the step 5 cache | 87.8 -> 89.3 **+1.6%** | 113.8 -> 116.1 **+2.0%** | 1,313 | bit-identical |
| 10 | every layer's first quantized matmul (GDN qkv, routed experts, attention q) quantized the hyper-connection output again: 80 launches a token | the HC up kernel (now 32 columns a block, one q8_1 group) writes that q8_1 copy itself | 89.0 -> 90.5 **+1.6%** | 115.8 -> 117.2 **+1.2%** | 1,233 | bit-identical |
| 11 | step 1's `small_k` also caught rows that take a warp 2-4 passes: expert gate+up 25.1 -> 31.6 µs, shared-expert down 5.2 -> 12.1 µs | `small_k` only where one warp covers the row in one pass | 90.3 -> 95.5 **+5.8%** | 117.1 -> 117.0 (0) | 1,233 | bit-identical |
| 12 | each attention layer's indexer-key cache update (write the raw key, average the 4 pool members, scale, norm, rope, write the pooled key) was 12 launches of 1-2 µs | one 128-thread kernel for the whole chain, rotation rounded as `rope_multi` + `set_rows` round it | 95.5 -> 98.2 **+2.8%** | 116.9 -> 119.4 **+2.1%** | 1,123 | bit-identical |
| 13 | in 3-token verify passes the shared expert ran gate, up and GLU as 3 kernels (the fused path allowed 1 column), and quantized its input again because the q8_1 cache key compared shapes (`[2048, 3]` vs the routed experts' `[2048, 1, 3]`) | fused gate+up+GLU at 2-4 columns; cache slots match by first byte, row length, row count and row stride | 98.4 -> 98.3 (0; pp3 201.7 -> 205.2, **+1.7%**) | 119.5 -> 121.3 **+1.5%** | 1,123 (3-token pass: -78 fusion, -39 cache, to 1,234) | bit-identical |
| 14 | every MoE layer quantized the GLU output of both expert kinds in its own `quantize_q8_1` before the down matmul: 80 launches a token and 80 a 3-token pass | the gate+up kernel writes that q8_1 copy: each stored row is counted into its 32-row group, the warp that completes a group quantizes it | 98.2 -> 99.3 **+1.1%** (pp3 205.3 -> 206.5, +0.6%) | 121.3 -> 121.9 **+0.5%** | 1,043 (3-token pass 1,154) | bit-identical |
| 15 | the hyper-connection combine (`sigmoid -> scale -> hc_post`, step 2) was still its own launch before each of the 80 mixes a token, and the mix's down kernel then read its output back | the down kernel computes the combine itself; it writes only scratch memory and the up kernel copies the new streams and the down+inject rows to the graph (the graph often puts them in the post weights' memory) | 99.3 -> 101.1 **+1.8%** (pp3 206.9 -> 208.6, +0.9%) | 121.9 -> 123.0 **+0.9%** | 965 (3-token pass 1,076) | bit-identical |
| 16 | at 1 token the mix's down kernel ran 33 blocks of 1024 threads on a 64-CU card: 2.26 MB in 7.9 µs (~290 GB/s) | 65 blocks of 512 threads (4 rows each, the same 4 warps a row) at 1 token | 101.0 -> 102.1 **+1.1%** (pp3 unchanged) | 122.9 -> 122.9 (0) | 965 | bit-identical |
| 17 | at depth the 10 attention layers read the whole KV cache, though each token keeps 2,051 positions: 2.2 ms of a token at 64K | llama.cpp's sparse flash attention (gather only the kept positions) on RDNA4: the 1-token tile kernel from 8K cells, new 2- and 4-query WMMA tiles for verify passes and the 8-query tile for prefill from 16K-32K | 0 empty; 64K: 76.4 -> 86.4 **+13.0%** | 0 empty; 64K: 104.4 -> 116.5 **+11.6%**, 124K: 91.3 -> 104.0 **+14.0%** | 965 (+1 at depth) | same accuracy as dense against an f32 reference (rounding path changes) |
| 18 | each MoE layer still ran the routed and the shared expert as separate launches: gate+up and down twice, then the weighted sum and the shared expert's gate, 6 a layer | the shared expert (Q8_0) rides as a 9th channel in the routed experts' (Q6_K) gate+up and down kernels with its own unfused block layout, and one kernel does the weighted sum and the gated add; 1 to 3 tokens | 101.7 -> 107.3 **+5.5%** (pp3 210.1 -> 216.8, **+3.2%**) | 125.8 -> 128.9 **+2.4%** | 849 (3-token pass 959) | bit-identical |
| 19 | each of the 10 attention layers ended in 3 launches before `attn_output`: a copy of the gate out of `Qcur_full`, the fused sigmoid*mul, and the matmul's own `quantize_q8_1` | one kernel gathers the gate, applies sigmoid and multiply, and writes the result and its q8_1 copy into the step 5 cache; 1 to 8 tokens | 107.1 -> 107.8 **+0.6%** (pp3 212.6 -> 214.0, +0.7%) | 129.0 -> 129.4 **+0.3%** | 829 (3-token pass 939) | bit-identical |
| 20 (Q8_0 only) | with Q8_0 routed experts step 18 did not apply: upstream's same-type shared-expert fusion ran instead, 7 launches a MoE layer, and the step 14 q8_1 hand-offs missed | step 18's launches for all-Q8_0 blocks: the shared expert as a routed channel in gate+up (now with the q8_1 copy) and a mixed channel in down; the matcher also takes the graph order upstream's fusion leaves | Q8_0, both cards: 84.7 -> 86.6 **+2.3%** (pp3 184.1 -> 189.9, +3.2%) | Q8_0: 121.3 -> 124.5 **+2.7%** | Q8_0: 1,186 -> 1,030 (3-token pass 1,124 -> 968); Q6 unchanged | bit-identical |
| 21 (Q3-Q5 quants) | unsloth's smaller quants pair Q4_K/Q5_K/IQ4_XS gate+up with a Q5_K/Q6_K/Q4_K down; step 18 took one routed type, so it never fired there | step 18 with gate/up and down each Q4_K, Q5_K, Q6_K or IQ4_XS (all 8 warps a row at one token on RDNA4, like Q8_0) | UD-Q4_K_XL: 104.6 -> 111.2 **+6.3%** (pp3 +3.3%) | UD-Q4_K_XL: 135.0 -> 137.9 **+2.1%** | UD-Q4_K_XL: 1,127 -> 1,010 | bit-identical |
| 22 (IQ4_XS, IQ2_M) | those files store the hyper-connection up matmul as Q6_K; step 4's mix kernels took Q8_0 only, so the whole HC fusion was off | the up kernel also reads Q6_K rows of one block (each lane's 8 weights unpacked to int8, d*scale as the factor) | UD-IQ4_XS (with 21): 91.5 -> 116.5 **+27%** (pp3 204 -> 243) | UD-IQ4_XS: 119.6 -> 139.7 **+17%** | UD-IQ4_XS: 1,765 -> 1,010 | KLD vs upstream 0.025 (the rounding floor) |
| 23 (huihui Qwen3.8) | Qwen3.8's GDN layer end is step 9's pattern with `silu(z)` instead of `sigmoid(z)`, and its graph puts the z projection between the norm and the gate, so step 9 never matched: rms_norm*w, silu*mul and `quantize_q8_1` a layer | step 9's kernel with a silu variant; the fusion runs the z matmul first when the graph placed it inside the pattern | huihui: 23.83 -> 23.98 **+0.6%** (pp3 +0.6%) | huihui, 23-25 together: 46.4 -> 47.2 **+1.6%** | huihui: -96 | bit-identical |
| 24 (mixed gate/up) | unsloth gives gate and up different types in 27 of huihui's 64 FFN layers (Q6_K/Q8_0, Q8_0/Q6_K, Q5_K/Q6_K, ...); upstream's gate+up+GLU fusion wants one type, so those layers ran 3 launches | one mmvq kernel runs each matrix's K loop with its own type (Q4_K, Q5_K, Q6_K and Q8_0 share RDNA4's block shape), 1-4 columns; it stands aside where either matmul would take few-row MMQ on its own (Q5_K at 3 tokens) | huihui: 23.73 -> 23.98 **+1.1%** (pp3 +0.3%) | (with 23) | huihui: -54 | bit-identical |
| 25 (dense norms) | each of huihui's 129 rms_norm*w a token fed a quantized matmul that quantized the norm's output again | the norm kernel also writes that q8_1 copy into the step 5 cache when a quantized matmul reads it next | huihui: 23.82 -> 23.98 **+0.7%** (pp3 +0.7%) | (with 23) | huihui: 1,176 -> 870 (3-token pass 1,563 -> 1,276) with 23-24 | bit-identical |

What was done in each step, in short (details in the log below):

1. **Small-K matmuls.** *Problem:* the trace showed HC up (K = 256) at 131 GB/s and expert down (K = 512) at
   196 GB/s, ~2.7 ms a token. *Solution:* `should_use_small_k` had RDNA switched off; it is now on for RDNA4 at one
   token, one row per warp (`mmvq.cu`, 12 lines). *Done:* HC up 17.1 -> 5.8 µs, expert down 35.1 -> 17.0 µs a call.
2. **HC combine fusion.** *Problem:* an existing fusion expected `scale -> sigmoid -> scale -> hc_post`, but the
   graph now starts at the sigmoid, so 160 extra launches a token ran. *Solution and done:* the 3-node form is
   matched; all 80 combines a token use the fused kernel. Upstream merged the same fusion on 2026-12-07
   (`a8fd0643e`, #33707); since the rebase that day this branch uses upstream's.
3. **Verify-pass matmuls.** *Problem:* MTP's 3-token passes ran HC down-inject at ~200 GB/s and ssm_out at ~277.
   *Solution and done:* RDNA4 takes the generic table for 2-8 columns.
4. **HC mix in two kernels.** *Problem:* 8 launches per mix, 80 mixes a token. *Solution:* a down kernel and an up
   kernel. *Done in three rounds:* loads issued in the order they are used (RDNA4 retires loads in order); 33 blocks
   of 1024 threads at 3 tokens (4x less L2 traffic); activations rounded as q8_1 does, with dp4a, which brought the
   KLD against a Q8_0 reference back to the unfused level.
5. **q8_1 reuse.** *Problem:* 90 redundant quantize launches a token. *Solution and done:* a small cache keyed on
   pointer, type, shape, strides and stream, cleared at each graph evaluation.
6. **Shared-expert gate.** *Problem:* 4 tiny kernels at the end of every MoE layer; llama.cpp's own shared-expert
   fusion needs one weight type for both expert kinds (Q6_K and Q8_0 here). *Solution and done:* one block per
   token that repeats `mul_mat_vec_f`'s reduction, the sigmoid, and the separately rounded mul and add.
7. **GDN inputs.** *Problem:* 5 small kernels between the convolution and `gated_delta_net` in 30 layers.
   *Solution and done:* `qwen4_qk_l2norm` (both norms) and `qwen4_gdn_gate_beta` (gate and beta).
8. **GDN convolution.** *Problem:* concat, state copy, conv, silu and the norm kernel in every GDN layer; and the MTP
   server builds a different graph, so a fusion that matched only in `llama-bench` gave nothing on the daily preset.
   *Solution:* one kernel for both forms, launched after the in-between state copies have run, reading the history
   from the persistent cache. *Done:* found with server-side logging; checked with KLD and a greedy-text compare of
   the server preset.
9. **GDN output.** *Problem:* `rms_norm`*w, the sigmoid gate and the `quantize_q8_1` before `ssm_out`, 3 launches in
   each of 30 layers. *Solution:* one warp per 128-wide row does all three; the q8_1 copy goes into a q8_1 cache slot
   that the matmul then finds. *Done:* the cache got a reserve/commit pair, because the graph loop drops any slot
   whose input a fused kernel writes, and that would include the slot this kernel just filled.
10. **HC output's q8_1 copy.** *Problem:* the output of every hyper-connection mix feeds the layer's first quantized
    matmul, which ran its own `quantize_q8_1` (80 launches a token). *Solution:* the up kernel takes 32 columns a block
    instead of 16, so a block holds a whole q8_1 group, and one warp rounds them as `quantize_q8_1` does. *Done:* a
    scan ahead finds that matmul (past the f32 MoE router) and reserves its cache slot.
11. **small_k too wide.** *Problem:* comparing traces showed step 1 had made two shapes slower, hidden behind its
    net gain. *Solution and done:* a one-line condition (`blocks_per_row_x <= blocks_per_iter_1warp`). Plain decode
    only: the MTP preset spends its time in 3-token passes, which take another path.
12. **Pooled indexer key.** *Problem:* the 10 attention layers keep a cache of indexer keys and, every 4 tokens, a
    pooled key (mean of 4 rows, rms_norm * w, rope). Even when no pool completes, the graph runs the whole chain: fill,
    concat, set_rows, get_rows, a copy, 3 adds, scale, rms_norm, rope, set_rows. *Solution:* one kernel writes the raw
    rows, then one warp per new pool does the rest. *Done:* a first version differed in 1 of ~2,500 pooled keys by one
    f16 ulp, found by running both paths on a shadow copy of the cache; hipcc had folded the f16 store into the
    rope's fma (`v_fma_mixlo_f16`, one rounding instead of two). An empty asm barrier keeps the f32 rounding.
13. **Shared expert at 3 columns.** *Problem:* the MTP preset's time goes to 3-token passes, where the shared expert
    still ran gate matmul, up matmul, GLU and a second quantize of its input. *Solution:* the existing fused
    gate+up+GLU `mul_mat_vec_q` already loops over columns; only the host limited it to one. The q8_1 cache now treats
    two views as the same input when their rows sit at the same addresses. *Done:* -117 launches a 3-token pass.
14. **Down-matmul input.** *Problem:* 80 `quantize_q8_1` launches a token between the gate+up and down matmuls. A
    q8_1 group is 32 output rows, which many blocks compute, so no block can quantize alone. *Solution:* completion
    counters: after storing, each lane fences and adds 1 to its group's counter; the warp that sees 31 reads the group
    back and quantizes it into the down matmul's q8_1 cache slot. *Done:* the launches go, but the chain (store,
    fence, atomic, fence, reload) adds 0.6-2.3 µs to each gate+up kernel, so the net is smaller than the launch count
    suggests.
15. **Combine inside the mix.** *Problem:* `hc_post` (new streams = sublayer output x post weight + old streams) ran
    as its own 1.4 µs launch before each mix. *Solution:* every down block needs all 8,192 stream values anyway, so it
    rebuilds them from the sublayer output and the old streams. *Done:* a first version fired in 9 of 377 mixes: the
    graph puts the combine's output, or the mix's down+inject rows, in the memory of the post weights that every
    block reads. The down kernel now writes only scratch memory and the up kernel, which runs after it, copies to the
    graph tensors.
16. **Down kernel on all CUs.** *Problem:* at 1 token the down kernel's 33 blocks used half the card. *Solution and
    done:* 65 blocks of 512 threads at 1 token: 7.9 -> 6.7 µs a call (2 rows a block was slower: 6.9-7.2 µs). The MTP
    preset runs 3-token passes, which keep the old shape, so it is unchanged.
17. **Sparse attention at depth.** *Problem:* decode slows from 101 tok/s empty to 76 at 64K; the trace puts 2.2 ms
    of that in the 10 QSA attention layers, whose kernel scans the whole cache and skips the -inf cells. *Solution:*
    llama.cpp already has a sparse path (compact the mask to a list of kept positions, then gather only those), but
    on AMD it was enabled for GCN only. *Done:* enabled on RDNA4 for head size 256 in all three kernel shapes (the
    1-token tile kernel; for 2-4 token verify passes new 2- and 4-query WMMA tiles, since WMMA needs 16+ columns; the
    existing 8-query tile for prefill). Checked against an f32 non-flash reference 110K tokens deep: sparse is as close
    to it as dense is.
18. **The shared expert as a 9th expert.** *Problem:* after steps 6 and 14 a MoE layer was 6 launches after the
    router: routed gate+up, routed down, the weighted sum, shared gate+up, shared down, the shared expert's gate. The
    existing fusion that puts the shared expert into the routed kernels needs both to have the same weight type, and
    here the routed experts are Q6_K and the shared one Q8_0. *Solution:* the last channel (block row) of the routed
    gate+up and down kernels runs the shared expert with its own type and with the block layout its unfused matmul
    has (at 1 token 8 warps per row like the routed ones; at 2-3 tokens 4 warps x 2 rows, so those launches get a 4th
    warp that the routed blocks leave idle), writing to scratch; then one kernel does the weighted sum of the 8 and adds
    the sigmoid-gated shared expert. *Done:* 3 launches instead of 6 in 39 of 40 layers (layer 0's shared expert comes
    after the next layer's PLE nodes in the graph). Bit-identical, after writing the shared channel's Q8_0 dot product
    as an explicit `fma`: left to the compiler, some unrolled (token, row) instances contracted differently than in
    the unfused kernel and the 3-token path drifted (KLD 0.0186).
19. **The attention output gate.** *Problem:* Qwen4's attention is gated: the q projection also gives a gate, and the
    attention result is multiplied by its sigmoid before `attn_output`. That was 3 launches in each of the 10 attention
    layers: a CONT copying the gate out of the strided q projection, the (already fused) sigmoid*mul, and
    `attn_output`'s own `quantize_q8_1`. *Solution:* step 9's pattern, one kernel that reads the gate from the strided
    view, does the same sigmoid and multiply, writes the f32 result and the q8_1 copy the matmul then finds in the
    cache. *Done:* 20 launches fewer a token and a 3-token pass; bit-identical. Small, as expected: the three kernels
    were 4.4 µs a layer.
20. **Step 18 for all-Q8_0 models.** *Problem:* on unsloth's Q8_0 (both cards) step 18 never fired: it was written
    for Q6_K routed experts. With both expert kinds Q8_0, upstream's shared-expert fusion runs instead, and a MoE layer
    is 7 launches: gate+up for both, two `quantize_q8_1`, routed down, weighted sum, shared down, gate. Upstream's
    `graph_optimize` also moves the shared gate/up/GLU up behind the routed ones, so step 18's matcher did not see its
    pattern. *Solution:* the same 3 launches with Q8_0 everywhere. In gate+up the shared expert is a routed channel, as
    upstream's fusion already runs it, now writing the q8_1 copy. In down it is the mixed channel step 18 uses, reading
    q8_1 channel 8. The matcher takes both graph orders. *Done:* 156 launches fewer a token and a 3-token pass (39
    layers x 4), `quantize_q8_1` 87 -> 9 a token; bit-identical. Q6 runs the same code as before.
21. **Step 18 for mixed expert types.** *Problem:* a sweep over unsloth's smaller quants (log below) found step 18
    idle on all of them: their routed gate+up and down have different types (UD-Q4_K_XL: Q4_K or Q5_K gate+up with
    Q6_K or Q5_K down; UD-IQ4_XS: IQ4_XS with Q4_K). *Solution:* gate+up and down each take Q4_K, Q5_K, Q6_K or
    IQ4_XS. At one token RDNA4 gives all four 8 warps a row, like the Q8_0 shared expert, and the same `small_k`
    choices (no for gate+up at K = 2048, yes for the down at K = 512), so step 18's layout argument holds. The host
    code is now one launcher per gate+up type and one per down type. IQ3_S and the IQ2 types (1 warp a row) stay out.
    *Done:* UD-Q4_K_XL +6.3% plain, 117 launches fewer; bit-identical.
22. **The hyper-connection mix with a Q6_K up.** *Problem:* UD-IQ4_XS and UD-IQ2_M store `hc_attn_up` /
    `hc_ffn_up` (K = 256) as Q6_K, and step 4's matcher wanted Q8_0, so on those files the whole hyper-connection
    fusion and everything built on it (steps 10, 15, 16) was off: 1,765 launches a token, upstream's arithmetic at one
    token (KLD against upstream exactly the base floor). *Solution:* a K = 256 row is one Q6_K block and each lane of the
    up kernel holds 8 consecutive weights, all in one 16-value scale group, so a loader unpacks them to int8
    (q6 - 32) and folds `d * scale` into the factor of the existing int8 dot product. *Done:* with step 21, UD-IQ4_XS
    91.5 -> 116.5 plain on one R9700 (upstream 70.2), 1,010 launches a token.

Every bit-identical step has an env switch (`GGML_CUDA_*=0`) and was checked with KLD 0.000000 at `-ub 1` and
`-ub 3`, the same drafts accepted (303/415), and a test-backend-ops case against the CPU. (llama-perplexity stores the
base run's log-probs as 16-bit values, so even an identical build reads 99.9% KLD ~0.00005 and PPL(Q)/PPL(base)
~1.002 against its own base: 0.000051 / 0.000047 at `-ub 1` / `-ub 3` in every bit-identical Q6 log at 512 x 8. Identity shows
as the same PPL(Q) and statistics as the switch-off build in `--kl-divergence` mode, with the same text and drafts.)

**Other models.** On the huihui Qwen3.8-27B (dense GDN hybrid) steps 5, 13 and 19 fire: +1.6% decode, +0.7% 3-token passes, 272 launches a token fewer. Steps 23-25 port the rest (GDN out with silu, gate+up+GLU with mixed types, norms writing the next matmul's q8_1 input): another +2.2% decode (23.46 -> 23.98), +1.6% with MTP (46.4 -> 47.2), 1,176 -> 870 launches a token, bit-identical. The model is bandwidth-bound, so that is about half of what is left (section [Other models](#other-models-huihui-qwen38-27b-2026-12-12) at the end).

## The improvements in pictures

### Speed after each step

Each bar is the new arm of that step's A/B run (the numbers in the table above).

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#2563eb, #1e3a8a"}}}}%%
xychart-beta
    title "Plain decode: tok/s after each step (R9700 alone, no drafter)"
    x-axis ["start", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
    y-axis "tok/s" 60 --> 110
    bar [67.0, 72.1, 74.1, 74.3, 81.1, 82.5, 84.4, 86.0, 87.9, 89.3, 90.5, 95.5, 98.2, 98.3, 99.3, 101.1, 102.1, 102.1, 107.3, 107.8]
    line [67.0, 72.1, 74.1, 74.3, 81.1, 82.5, 84.4, 86.0, 87.9, 89.3, 90.5, 95.5, 98.2, 98.3, 99.3, 101.1, 102.1, 102.1, 107.3, 107.8]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#16a34a, #14532d"}}}}%%
xychart-beta
    title "Daily router preset with MTP: tok/s after each step (both cards, 128K)"
    x-axis ["start", "1+2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "rebase", "17", "18", "19"]
    y-axis "tok/s" 85 --> 130
    bar [93.4, 95.9, 98.6, 104.2, 105.9, 107.7, 109.8, 114.4, 116.1, 117.2, 117.0, 119.4, 121.3, 121.9, 123.0, 123.0, 125.9, 125.9, 128.9, 129.4]
    line [93.4, 95.9, 98.6, 104.2, 105.9, 107.7, 109.8, 114.4, 116.1, 117.2, 117.0, 119.4, 121.3, 121.9, 123.0, 123.0, 125.9, 125.9, 128.9, 129.4]
```

Step 17 (sparse attention) changes nothing at an empty context (its bars repeat step 16 and the rebase); its gain
is in long chats, below. "rebase" is the MTP preset after the rebase onto upstream's MTP fixes (no change here).

Step 11 is flat with MTP and step 13 is flat without it: the MTP preset spends its time in 3-token verify passes,
plain decode in 1-token passes, and those two steps each changed only one of them.

### Long chats (step 17)

Generation speed at each context size, the daily 128K preset with MTP (dense = `GGML_CUDA_FA_SPARSE_RDNA=0`, same
build). Bars: sparse; red line: dense.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#15803d, #dc2626"}}}}%%
xychart-beta
    title "MTP preset: tok/s by tokens in context (dense vs sparse attention)"
    x-axis ["65", "16.9K", "34.5K", "69.7K", "123.9K"]
    y-axis "tok/s" 80 --> 140
    bar [134.9, 123.6, 120.0, 116.5, 104.0]
    line [134.6, 123.8, 117.1, 104.4, 91.3]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#475569, #dc2626"}}}}%%
xychart-beta
    title "Prefill tok/s of the whole prompt (bars: sparse, red line: dense)"
    x-axis ["16.9K", "34.5K", "69.7K", "123.9K"]
    y-axis "tok/s" 0 --> 4000
    bar [3781, 3524, 3495, 3347]
    line [3834, 3474, 2874, 2278]
```

How a QSA attention layer reads the cache. The indexer already picks the top 512 blocks of 4 cells plus the
incomplete tail; the dense kernel still walks every cell, masked or not.

```mermaid
flowchart TB
    classDef old fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef new fill:#dcfce7,stroke:#15803d,color:#111
    classDef same fill:#f1f5f9,stroke:#64748b,color:#111
    i["indexer: top 512 blocks + tail<br/>= 2,051 cells a token"]:::same --> m["mask row: 0 at kept cells,<br/>-inf at the other n_kv - 2,051"]:::same
    m --> d["dense flash attention:<br/>reads all n_kv K/V rows<br/>(65,536 at 64K: 2.2 ms a token)"]:::old
    m --> c["compact: list of kept cells<br/>(per query, or the union of 2/4/8 queries)"]:::new
    c --> g["sparse flash attention:<br/>gathers only those K/V rows"]:::new
```

### Kernel launches a decode token

A decode token is launch-bound: each launch costs ~3 µs of gap on top of its kernel, and most kernels here run 1-2 µs.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#ea580c"}}}}%%
xychart-beta
    title "Kernel launches a decode token, after each step"
    x-axis ["start", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
    y-axis "launches" 0 --> 2500
    bar [2403, 2403, 2243, 2243, 1763, 1673, 1553, 1463, 1373, 1313, 1233, 1233, 1123, 1123, 1043, 965, 965, 965, 849, 829]
```

Where a token's time goes, from the dispatch traces (`seq-base.log` at the start, `seq-narrow.log` now; the tracer
serializes kernels, so both totals are above the real 14.9 ms and 9.8 ms). Light bars: start; dark bars: now.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#cbd5e1, #334155"}}}}%%
xychart-beta
    title "One decode token, traced: ms in kernels and in gaps between launches"
    x-axis ["time in kernels", "gaps between launches"]
    y-axis "ms" 0 --> 12
    bar [11.3, 7.4]
    bar [8.2, 3.2]
```

Kernel time fell by 3.1 ms (small-K matmuls, fused hyper-connection mixes) and launch gaps by 4.3 ms (1,438 fewer
launches).

### One GDN layer and its MoE block, before and now

30 of the 40 layers look like this. Left: the kernels at the start (54 launches); right: now (16 launches); the edge
says which step changed it. Grey boxes are unchanged; a combine is now done inside the next mix's down kernel.

```mermaid
flowchart LR
    classDef old fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef new fill:#dcfce7,stroke:#15803d,color:#111
    classDef same fill:#f1f5f9,stroke:#64748b,color:#111

    B1["<b>projection</b><br/>quantize_q8_1 · qkv matmul<br/>2 launches"]:::old -->|"step 10: the HC kernel<br/>wrote the q8_1 input"| A1["qkv matmul<br/>1"]:::new
    B2["<b>convolution</b><br/>concat · state copy · ssm_conv ·<br/>rms_norm q · rms_norm k<br/>5 launches"]:::old -->|"steps 7, 8"| A2["qwen4_gdn_conv_qk<br/>1"]:::new
    B3["<b>gates</b><br/>quantize_q8_1 · alpha/beta matmul ·<br/>add · softplus · sigmoid<br/>5 launches"]:::old -->|"step 5: cached q8_1<br/>step 7: one gate kernel"| A3["alpha/beta matmul ·<br/>qwen4_gdn_gate_beta<br/>2"]:::new
    B4["<b>recurrence</b><br/>gated_delta_net<br/>1 launch"]:::same --> A4["gated_delta_net<br/>1"]:::same
    B5["<b>output</b><br/>rms_norm · sigmoid gate ·<br/>quantize_q8_1 · ssm_out matmul<br/>4 launches"]:::old -->|"step 9"| A5["qwen4_gdn_out_gate ·<br/>ssm_out matmul<br/>2"]:::new
    B6["<b>HC combine</b><br/>sigmoid · scale · hc_post<br/>3 launches"]:::old -->|"step 2: 1 launch<br/>step 15: none"| A6["inside the next<br/>hc_mix_down<br/>0"]:::new
    B7["<b>HC mix</b><br/>rms_norm · quantize · down matmul · scale ·<br/>silu · quantize · up matmul · hc_pre<br/>8 launches"]:::old -->|"step 4"| A7["hc_mix_down ·<br/>hc_mix_up_pre<br/>2"]:::new
    B8["<b>router</b><br/>router matmul · top-k<br/>2 launches"]:::same --> A8["router matmul · top-k<br/>2"]:::same
    B9["<b>routed experts</b><br/>quantize · gate+up · quantize ·<br/>down · weighted sum<br/>5 launches"]:::old -->|"steps 10, 14, 18"| A9["gate+up (8+1) · down (8+1) ·<br/>weighted sum + gated shared<br/>3"]:::new
    B10["<b>shared expert</b><br/>quantize · gate+up · quantize · down ·<br/>gate matmul · sigmoid · mul · add<br/>8 launches"]:::old -->|"steps 5, 14, 6, 18"| A10["the 9th channel of<br/>the routed kernels<br/>0"]:::new
    B11["<b>HC combine</b><br/>3 launches"]:::old -->|"steps 2, 15"| A11["inside the next<br/>hc_mix_down<br/>0"]:::new
    B12["<b>HC mix</b><br/>8 launches"]:::old -->|"step 4"| A12["hc_mix_down ·<br/>hc_mix_up_pre<br/>2"]:::new
```

The other 10 layers are attention layers (QSA with an indexer); step 12 replaced their 12-launch indexer-key cache
update with one kernel (below).

### The shared expert as a 9th expert (step 18)

A MoE layer after the router, at 1-3 tokens. Before: 6 launches. Now: 3; the shared expert's blocks run its own
weight type and block layout inside the routed experts' launches, so every value rounds as before.

```mermaid
flowchart LR
    classDef old fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef new fill:#dcfce7,stroke:#15803d,color:#111
    subgraph before["before: 6 launches"]
        direction TB
        o1["routed gate+up+GLU<br/>8 experts, Q6_K"]:::old --> o2["routed down<br/>8 experts"]:::old --> o3["weighted sum"]:::old
        o4["shared gate+up+GLU<br/>Q8_0"]:::old --> o5["shared down"]:::old --> o6["gate dot · sigmoid ·<br/>mul · add"]:::old
        o3 --> o6
    end
    subgraph after["now: 3 launches"]
        direction TB
        n1["gate+up+GLU<br/>channels 0-7: routed (Q6_K)<br/>channel 8: shared (Q8_0)"]:::new --> n2["down<br/>channels 0-7 routed, 8 shared"]:::new --> n3["weighted sum of 0-7<br/>+ sigmoid gate x channel 8"]:::new
    end
    before --> after
```

| launch | before (µs a 3-token pass, layer) | now |
|---|---|---|
| gate+up | routed 62.8 + shared 9.6 | one launch, 9 channels |
| down | routed 30.0 + shared | one launch, 9 channels |
| sums | weighted sum 2.7 + shared gate 4.2 | one launch |

### The hyper-connection mix (steps 4 and 15)

Qwen4 keeps 4 copies of the hidden state (hyper-connections). Before every sublayer they are mixed through a small
down/up projection: 80 mixes a token, ~30 µs and 8 launches each.

```mermaid
flowchart LR
    classDef k fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef f fill:#dcfce7,stroke:#15803d,color:#111
    subgraph before["before: 8 launches"]
        direction TB
        k1["rms_norm"]:::k --> k2["quantize_q8_1"]:::k --> k3["down matmul<br/>Q8_0"]:::k --> k4["scale"]:::k --> k5["silu"]:::k --> k6["quantize_q8_1"]:::k --> k7["up matmul<br/>Q8_0, K = 256"]:::k --> k8["hc_pre"]:::k
    end
    subgraph after["now: 2 launches"]
        direction TB
        d["qwen4_hc_mix_down<br/>the previous combine (step 15)<br/>norm + down/inject matmul + scale<br/>int8 dot products<br/>activations rounded<br/>as quantize_q8_1 does"]:::f --> u["qwen4_hc_mix_up_pre<br/>silu + up matmul + hc_pre<br/>+ the next matmul's<br/>q8_1 input (step 10)"]:::f
    end
    before ==> after
```

### Handing the next matmul its q8_1 input (steps 5, 9, 10, 14)

`mul_mat_vec_q` reads its input as q8_1 (int8 + scale per 32 values), so every quantized matmul used to start with a
`quantize_q8_1` launch: 453 a token at the start. Step 4's mix kernels absorbed 160 of them; the handoff below
(steps 5, 9, 10, 14) removed 280 more; 13 are left.

```mermaid
sequenceDiagram
    autonumber
    participant F as fused kernel<br/>(GDN out gate, HC mix up,<br/>gate+up matmul)
    participant C as q8_1 cache<br/>(8 slots of 256 KB)
    participant M as next matmul
    Note over F,C: host, while dispatching the fused node:<br/>scan ahead for the matmul that reads this output
    F->>C: reserve a slot keyed by that matmul's input (pending)
    Note over C: becomes valid after the fused nodes' own writes<br/>have dropped stale slots
    F->>F: compute the f32 output
    F->>C: write the q8_1 copy, rounded as quantize_q8_1 does
    M->>C: look up its input: hit
    Note over M: no quantize_q8_1 launch<br/>(step 5: a second matmul on the same input also hits)
```

In steps 9 and 10 one block of the fused kernel holds a whole 32-value group. In step 14 a group is 32 output rows
of a matmul, computed by 16-32 different blocks, so the last block to finish a group does the rounding:

```mermaid
sequenceDiagram
    participant A as block with rows 0-1
    participant B as blocks with rows 2-29
    participant L as block with rows 30-31
    participant N as counter for rows 0-31
    participant Q as q8_1 slot
    A->>A: store rows 0, 1 · fence
    A->>N: +1, +1
    B->>N: +1 ×28 (any order)
    L->>L: store rows 30, 31 · fence
    L->>N: +1, +1 → saw 31: this lane completed the group
    L->>L: fence · reload rows 0-31 (device-scope loads)
    L->>Q: warp max, round, warp sum: the q8_1 block
    L->>N: reset to 0 for the next kernel
```

### The pooled indexer key (step 12)

Each attention layer keeps an f16 cache row per token: the raw indexer key and, every 4th token, a pooled key. The
graph ran the whole chain every token:

```mermaid
flowchart LR
    classDef k fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef f fill:#dcfce7,stroke:#15803d,color:#111
    subgraph before["before: 12 launches, ~53 µs with gaps"]
        direction TB
        a1["fill"]:::k --> a2["concat"]:::k --> a3["set_rows<br/>raw key"]:::k --> a4["get_rows<br/>4 members"]:::k --> a5["copy"]:::k --> a6["add ×3"]:::k --> a7["scale<br/>÷4"]:::k --> a8["rms_norm<br/>× k_norm"]:::k --> a9["rope"]:::k --> a10["set_rows<br/>pooled key"]:::k
    end
    subgraph after["now: 1 launch, 3.5 µs"]
        b1["qwen4_kpool_update<br/>128 threads: write raw rows, sync<br/>a warp per new pool:<br/>sum, scale, norm, rope, store<br/>rope fma rounded to f32 first,<br/>as the unfused path does"]:::f
    end
    before ==> after
```

### Small-K matmuls (steps 1 and 11)

On RDNA4, `mul_mat_vec_q` gives each output row a block of 8 warps. A Q8_0 row with K = 256 is 8 q8 blocks, and the
8 warps cover 64 per pass: 7 of 8 warps idle.

```mermaid
flowchart TB
    classDef bad fill:#fee2e2,stroke:#b91c1c,color:#111
    classDef good fill:#dcfce7,stroke:#15803d,color:#111
    r["one output row, K = 256<br/>(8 Q8_0 blocks)"]
    r --> x["<b>block path</b><br/>8 warps on 1 row: 1 busy, 7 idle<br/>HC up 17.1 µs, 131 GB/s"]:::bad
    r --> y["<b>small_k (step 1)</b><br/>1 warp per row<br/>HC up 5.8 µs"]:::good
    r2["one output row, K = 2048 Q6_K<br/>(8 super-blocks, a warp covers 2 a pass)"]
    r2 --> z["<b>small_k, step 1</b><br/>1 warp, 4 passes in a row<br/>experts gate+up 31.6 µs"]:::bad
    r2 --> w["<b>block path, step 11</b><br/>4 warps, 1 pass each<br/>25.1 µs"]:::good
```

Step 11's rule: `small_k` only when one warp covers the whole row in one pass.

### How each step is checked

```mermaid
flowchart TB
    classDef g fill:#e0f2fe,stroke:#0369a1,color:#111
    t["trace one token<br/>(seq.sh, -p 3 for verify passes)"]:::g --> c["write the fused kernel<br/>with an env switch"]:::g
    c --> k["KLD switch off vs on<br/>-ub 1 and -ub 3, 512 and 4096 tokens<br/>must be 0.000000"]:::g
    k --> s["speed: llama-bench A/B,<br/>MTP preset A/B<br/>(same 303/415 drafts)"]:::g
    s --> x["greedy text of the server preset<br/>must be identical"]:::g
    x --> b["test-backend-ops case<br/>against the CPU"]:::g
    b --> r["commit, push,<br/>fast-forward the live router"]:::g
```

## Why

Plain decode (no drafter, one token at a time) of Qwen4-35B-A3B on the R9700:

| | data read per token | tok/s | share of the R9700's ~640 GB/s |
|---|---:|---:|---:|
| llama.cpp UD-Q6_K_XL, both cards ([qwen4-35B-A3B.md](qwen4-35B-A3B.md)) | ~3.3 GB (measured below) | 59.8 | ~25% |
| llama.cpp UD-Q6_K_XL, R9700 alone (`llama-bench` tg256, below) | ~3.3 GB | 66.9 | ~35% |
| YASAKANI max-quality, HIP port ([yasakani.md](yasakani.md)) | 3.03 GB | 126 | 61-65% |

llama.cpp reads about 10% more per token and runs at half the speed, so its decode is far from the memory limit. In
the YASAKANI port the limit was the cost between kernels: a dependent launch costs ~2.3 µs on this card even inside
a HIP graph, and a token took ~900 launches. llama.cpp's ROCm build already uses HIP graphs
(`GGML_HIP_GRAPHS=ON`), so graphs alone do not remove it; only fewer, fuller kernels do.

What made YASAKANI fast on this card, and whether it applies to llama.cpp:

| YASAKANI | llama.cpp today | port? |
|---|---|---|
| activation quantisation inside the matrix-vector kernel | a separate quantize kernel before each quantised matmul | yes, if the profile shows it |
| MoE W13 -> SwiGLU -> W2, router + top-8 as single launches | several ops; a top-k MoE fusion exists (check it fires for Qwen4) | yes |
| hyper-connection down/inject/up/mix as one or two kernels | generic ops per layer | yes, Qwen4-specific |
| matrix-vector kernels at 570-630 GB/s, incl. the 2048x4096 output projection | unknown on RDNA4 | check per shape |
| DFlash2 drafter, 3.2-4.2 tokens a pass (greedy only in YASAKANI) | MTP depth 2, works sampled | later: needs a Qwen4 DFlash2 GGUF |
| 4-bit RotG4 KV | f16 KV (10 attention layers: small either way) | no |
| prefill | llama.cpp is 2.5-4x faster | no |

## Plan

1. **Profile** (`benchmarks/qwen4-decode/profile.sh`): `llama-bench` tg256 without a drafter on the R9700 alone
   (`HIP_VISIBLE_DEVICES=1`, Engram table on the CPU as in the router preset), then the same under the roctracer
   `LD_PRELOAD` tool used for YASAKANI. Output: kernels per token, GPU time per token against wall time per token
   (the gap is launch and host overhead), and per-kernel time against bytes read.
2. **Pick the fusions** from that table, biggest gap first. Each one goes in the ROCm/CUDA backend
   (`ggml-cuda`), behind an env switch for A/B, on branch `qwen4-decode` of the fork (worktree `~/llama.cpp-q4dec`,
   from `router`; the router's own checkout and build are not touched).
3. **Gates for each change**: output identical to before on greedy (`llama-cli`/server text compare, 4 prompts),
   KLD unchanged where bit-identity is impossible, tok/s A/B on tg256 and on the router preset with MTP
   (`llama_bench_match.py`), and depth (16K / 64K / 124K).
4. **Keep it upstreamable** where possible: generic fusions (quantize-into-matmul, MoE chain) are useful beyond
   Qwen4; Qwen4-only ones (hyper-connections) stay on the fork unless they generalise.

Target: no-draft decode from ~60 toward ~100 tok/s on one card; with MTP from 93-106 upward by a similar share.

## Log

### 2026-12-06: baseline profile

`benchmarks/qwen4-decode/profile.sh` on build 13038 (`7afc06136`, the router build), R9700 alone, no drafter,
f16 KV, `-lm dio -lzm on -ot per_layer_token_embd=CPU` (with mmap the 30 GB of weights thrash the page cache of this
30 GiB machine: the first try ran 10 minutes at 3% GPU and was stopped). Raw: [`profile-base.log`](benchmarks/qwen4-decode/profile-base.log).

* **66.85 tok/s**, 14.96 ms a token. Under the tracer 52.7 tok/s; the tracer's per-kernel times are used, its wall time is not.
* **~2,400 kernel launches a token** (615,224 dispatches over 256 tokens), against ~900 in YASAKANI before its fusions.
* **Bytes a token: ~3.3 GB** from the GGUF (8 of 256 Q6_K experts 0.83 GB, GDN qkv+gate 0.80 GB, LM head 0.54 GB,
  ssm_out 0.27 GB, attention 0.3 GB, hyper-connections 0.37 GB, shared experts 0.14 GB, all Q8_0 except experts).
  The earlier "~2.5 GB" estimate in qwen4-35B-A3B.md was low.

| per token | time | note |
|---|---:|---|
| `mul_mat_vec_q` (453 calls) | 8.04 ms | ~3.2 GB at ~400 GB/s, 62% of peak; YASAKANI's matrix kernels run at 570-630 |
| `quantize_q8_1` (453 calls, one per matmul) | 0.53 ms | YASAKANI quantises inside the GEMV |
| ~1,500 other small kernels (unary 236, scale 173, bin_bcast 150, norms 184, HC pre/post 160, ...) | ~2.7 ms | ~1-1.7 µs each: launch-bound |
| gaps between kernels (wall - GPU time) | ~3.7 ms | ~1.5 µs a launch |

Ceiling at 600 GB/s: ~5.5 ms a token (~180 tok/s). Two levers of similar size: (1) the matrix-vector kernel from
~400 to ~600 GB/s, ~2.7 ms; (2) fusing the small ops, roughly 1,950 launches costing ~6 ms with their gaps, of
which half would be ~3 ms. Together ~15 -> ~9 ms, ~110 tok/s, near YASAKANI's 126.

### 2026-12-06: which matmuls are slow

`test-backend-ops perf` cannot answer it on this card: its Q8_0 and Q6_K cases (48-62 MB) run at ~1,250 GB/s, twice
the DRAM peak, because the repeated matrix sits in the 64 MB Infinity Cache. So `seq.sh` records one real decode token
dispatch by dispatch (after 100 tokens; [`seq-base.log`](benchmarks/qwen4-decode/seq-base.log), tracer now keeps
template arguments: type 8 = Q8_0, 14 = Q6_K). One token: 2,403 dispatches, 11.3 ms of kernels. Per layer:

| matmul | MB | µs | GB/s |
|---|---:|---:|---:|
| GDN qkv + gate (Q8_0, K = 2048) | 26.7 | 46.4 | **577** |
| experts gate+up, 8 of 256 (Q6_K, fused) | 13.8 | 24.8 | **554** |
| ssm_out (Q8_0) | 8.9 | 19.3 | 462 |
| HC down + inject (Q8_0, K = 8192) | 2.26 | 6.1 | 372 |
| **HC up (Q8_0, K = 256), twice a layer** | 2.23 | **17.0** | **131** |
| **experts down, 8 (Q6_K, K = 512)** | 6.9 | **35.0** | **196** |
| shared expert down (Q8_0, K = 512) | 1.1 | 5.2 | 212 |

The large matrices are near the limit already. **The waste is the small-K shapes**: ~2.7 ms a token for HC up (80
calls) and expert down (40), against ~0.7 ms at 550 GB/s. With K = 256 a row is 8 blocks of 32, so a wave that owns a
row leaves most lanes idle; the YASAKANI HC kernels of the same day put a lane per block and several rows per wave.
That is step 1. Then the small ops (every matmul is preceded by its own `quantize_q8_1`; each layer runs
~25 one-microsecond element-wise kernels).

### 2026-12-06: step 1, small-K matmuls on RDNA4: +7.6%

`mul_mat_vec_q` has a `small_k` mode (one row per warp when one warp covers the whole row) that
`should_use_small_k` switches off for every RDNA card (`GGML_CUDA_CC_IS_RDNA(cc)`), and the RDNA4 row table had no
case for it, so on RDNA4 a single-token row of K = 256 got the whole 8-warp block. Change (branch `qwen4-decode`,
`ggml-cuda/mmvq.cu`, 12 lines): allow it on RDNA4 for one token and give it one row per warp;
`GGML_CUDA_RDNA4_SMALL_K=0` restores the old path. It triggers only where the block would not be filled (Q8_0
K = 256, Q6_K K = 512 here); the large matrices keep the old launch.

* `test-backend-ops` MUL_MAT (195 cases) and MUL_MAT_ID (93) for Q8_0 and Q6_K: all pass against the CPU.
* `llama-bench` tg256, alternating ([`ab-small-k.log`](benchmarks/qwen4-decode/ab-small-k.log)): off 66.85 / 67.22,
  **on 72.11 / 72.04 tok/s**.
* One token ([`seq-small-k.log`](benchmarks/qwen4-decode/seq-small-k.log)): HC up 17.1 -> 5.8 µs a call, expert
  down 35.1 -> 17.0 µs, all quantised matmuls 8.04 -> 6.94 ms, all kernels 11.29 -> 10.26 ms a token.
* Not bit-identical to before (a warp sums a row instead of the block); text/KLD gate still to run. Only the
  single-token path changes, so MTP verify batches are unaffected; MTP's draft step gains.

Next: the ~2,000 small launches (each matmul's own `quantize_q8_1`, ~25 element-wise kernels a layer, HC pre/post),
then expert down (406 GB/s) and HC down (372 GB/s).

### 2026-12-06: step 2, hyper-connection combine fusion: +2.7%

One token by kind of launch (after step 1): 453 quantize + 453 matmuls, 184 RMS norms, 173 scales, 151 sigmoids,
105 adds, 80 + 80 HC pre/post, ... Each of Qwen4's 80 hyper-connection steps a token is `rms_norm -> quantize ->
matmul (down+inject) -> scale(1/4) -> silu -> quantize -> matmul (up) -> hc_pre` (8 launches, ~640 a token), and each
combine is `sigmoid -> scale(2) -> hc_post`.

`fusion.cu` already fuses `scale -> sigmoid -> scale -> hc_post` (labelled "qwen4exp hc_combine"), but the graph now
scales the combined down+inject output before taking the inject view, so the chain starts at the sigmoid and nothing
matched. Registering the three-node form (`GGML_CUDA_FUSE_HC_POST_SIGMOID=0` turns it off,
[`ab-hc-post.log`](benchmarks/qwen4-decode/ab-hc-post.log)): **72.17 / 72.09 -> 74.15 / 74.07 tok/s**, 2,403 -> 2,243
dispatches a token (exactly the 160 expected), all 80 combines on the fused kernel.

Not done: folding the `scale(1/4)` (80 launches, ~1.4%). Into the Q8_0 block scales is exact only while they stay
normal fp16; small hyper-connection weights may go subnormal. Into the matmul it would take mmvq's general fusion path.
The larger step is the whole 8-launch hyper-connection mix as one or two kernels, as YASAKANI does (~480 launches).

### 2026-12-06: checks on steps 1 and 2

* **Output** ([`gate.sh`](benchmarks/qwen4-decode/gate.sh), [`gate.log`](benchmarks/qwen4-decode/gate.log)): greedy
  chat text of the router build and of `qwen4-decode`, 4 prompts x 300 tokens, R9700 alone: **identical** on all four.
* **The router preset** (both cards, MTP n-max 2, f16 KV, 128K; [`mtp.sh`](benchmarks/qwen4-decode/mtp.sh),
  [`mtp.log`](benchmarks/qwen4-decode/mtp.log), YASAKANI's 4 bench prompts x 512 tokens, alternating):
  router build 93.1 / 93.6, **qwen4-decode 95.8 / 95.9 tok/s (+2.7%)**, same draft acceptance (302/418).
  Smaller than the +10.6% without a drafter: the small-K change only touches single-token matmuls (MTP's draft
  steps), and most of the time with MTP is in 3-token verify passes, whose matmuls take the `ncols_dst = 3` path.
  So with MTP the next lever is the verify pass: the same small-K shapes at `ncols_dst` 2-3, and the launch count,
  which is the same per pass.

### 2026-12-06: step 3, the verify path (2-8 columns) on RDNA4: +2.9% with MTP

A 3-token pass (`llama-bench -p 3`, the same matmul path as an MTP verify; [`seq-pp3.log`](benchmarks/qwen4-decode/seq-pp3.log)):
the big matrices are fine (GDN qkv+gate 484 GB/s, experts ~570-585), but the 260-row HC down-inject ran at ~200 GB/s
(11.4 µs) and ssm_out at ~277. The RDNA4 table gives 2-8 columns **one warp and one row per block**; the generic
table gives 4 warps (2 above 4 columns) and 2 rows. RDNA4 now uses the generic counts, and small_k at any column
count. Compile-time, so the A/B is against a copy of the previous build (pinned with `LD_LIBRARY_PATH`: the copy's
RUNPATH otherwise loads the live build's libraries, which made the first A/B compare the new build with itself).

* `test-backend-ops` MUL_MAT / MUL_MAT_ID Q8_0, Q6_K: pass.
* `llama-bench` ([`ab-multicol.log`](benchmarks/qwen4-decode/ab-multicol.log)): pp3 158.97 / 158.77 -> **165.13 / 165.29**; tg256 unchanged (74.2-74.3).
* Router preset with MTP ([`mtp-multicol.log`](benchmarks/qwen4-decode/mtp-multicol.log)): 95.8 / 95.9 -> **98.2 / 99.0 tok/s**.
  Draft counts on one prompt moved (302/418 -> 298/425): verify-pass sums are in a different order, so greedy output
  with MTP is no longer bit-identical to the router build (float rounding; without MTP it still is).

### 2026-12-06: step 4, the hyper-connection mix in two kernels: +7.6%

The 80 mixes a token were 11 graph nodes and 8 launches each (`rms_norm`, `quantize`, down+inject matmul, `scale`,
`silu`, `quantize`, up matmul, `hc_pre`): 19.5 µs of kernels plus ~1.5 µs of launch gap at each of 7 boundaries,
about 30 µs per mix. Commit `4b4066db5` on `qwen4-decode` matches the 11 nodes and runs two kernels
(`GGML_CUDA_FUSE_HC_MIX=0` turns it off):

* **down**: gamma*x into shared memory and the per-stream sums of squares in one pass over x, the 260 down+inject
  rows with each stream's 1/rms applied per Q8_0 block, the 1/4 scale. Writes the normalized streams for hc_pre and
  the scaled rows (the 4 inject rows feed the combine later).
* **up**: silu of the 256 down rows, the 8192 up rows (a warp per 2 embedding columns x 4 streams), hc_pre in the warp.

Three versions, one token traced each:

| version | down | up | tg256 |
|---|---:|---:|---:|
| separate path (8 launches) | 5.8 µs matmul + 13.7 µs of small kernels | | 74.4 |
| fused, loops with runtime trip counts | 21.7 µs | 6.9 µs | 73.9 (slower) |
| weights prefetched into registers first | 14.7 µs | 7.1 µs | |
| **x loaded first, then the weights; one pass over x; 8-row warps in up** | **8.6 µs** | **6.7 µs** | **80.2** |

The middle row is the lesson: on AMD, vector loads retire in order (`vmcnt`), so prefetching the weights before the
norm made the first use of x wait for every weight load from VRAM. Issue the loads in the order they are used, and
the weights arrive while the norm is computed.

* Correctness: a new whole-graph `test_qwen4_hc_mix` in test-backend-ops (the exact qwen4exp mix + combine, Q8_0,
  1-4 tokens, n_embd 2048 and 2560) passes. The separate path matches the CPU exactly (same q8 activations, integer
  dot products); the fused path keeps activations in f32 (bf16 in shared memory at 2-3 tokens, as the raw streams
  can exceed the f16 range) and differs by NMSE 3e-7 .. 1e-4, the size of the q8_1 rounding it removes.
* Speed ([`ab-hc-mix.log`](benchmarks/qwen4-decode/ab-hc-mix.log), [`seq-hc-mix.log`](benchmarks/qwen4-decode/seq-hc-mix.log)):
  tg256 **74.52 / 74.38 -> 80.19 / 80.13 tok/s**, 2,243 -> 1,763 launches a token, GPU 10.12 -> 9.73 ms.
* Router preset with MTP ([`mtp-hc-mix.log`](benchmarks/qwen4-decode/mtp-hc-mix.log)): **98.9 / 99.0 -> 101.5 / 102.1 tok/s**.
  Less than without a drafter because the 3-token down kernel is still slow (14.6 µs cache-warm against 7.1 at one token).
* Quality ([`kld.sh`](benchmarks/qwen4-decode/kld.sh); wikitext-2, `-c 512`, 8 chunks; `-ub 1` / `-ub 3` so every pass takes
  the decode or verify path). Against the usual `-ub 512` pass of the same build (PPL 7.009):

  | path | PPL | mean KLD | same top token |
  |---|---:|---:|---:|
  | router build, 1 token a pass | 6.960 | 0.0257 | 94.0% |
  | qwen4-decode unfused, 1 token a pass | 6.960 (bit-identical to router) | 0.0257 | 94.0% |
  | **qwen4-decode fused, 1 token a pass** | **7.043** | **0.0316** | **92.9%** |
  | qwen4-decode unfused, 3 tokens a pass | 7.055 | 0.0247 | 93.7% |
  | router build, 3 tokens a pass | 7.065 | 0.0260 | 93.3% |

  Run-to-run is deterministic (KLD 0.000000), yet any change of summation order (here only the batch size, in the
  untouched router build) moves this model by KLD ~0.025 and ~0.8% PPL: it amplifies rounding differences. The fused
  path's PPL is inside that spread; its KLD is ~0.006 above the others, as the only path without q8_1 activations
  in these two matmuls (the reference has them too). Without a BF16 reference the table cannot say which is closer to
  the unquantized model. It also clears steps 1 and 3: step 1 is bit-identical at one token, and step 3's verify
  path is no worse than the router build's own (7.055 against 7.065).

### 2026-12-06: the 3-token down kernel: 33 blocks of 1024 threads

At 3 tokens a pass (the MTP verify) the down kernel took 14.6 µs cache-warm against 7.1 at one token. Each of its
130 blocks read all of x and gamma (3 x 32 KB + 32 KB) to normalize before its 2 rows, so L2 traffic grew with
the token count. Commit `c7d15a3e0` runs 33 blocks of 1024 threads, 8 rows each: 4x less L2 traffic, the same
registers per thread.

* Cache-warm: down 7.1 -> 5.2 µs at one token, 14.6 -> 8.0 µs at three.
* llama-bench ([`ab-hc-mix-1024.log`](benchmarks/qwen4-decode/ab-hc-mix-1024.log)): pp3 **171.8 / 171.6 -> 176.2 / 176.2**,
  tg256 80.1 -> 80.7.
* Router preset with MTP ([`mtp-hc-mix-1024.log`](benchmarks/qwen4-decode/mtp-hc-mix-1024.log)): **102.4 / 102.9 tok/s**.

### 2026-12-06: is the fused path's output worse? Against a Q8_0 reference: only by the q8_1 rounding

Step 4's table could not say which path is closer to the real model, so the reference here is Qwen4-35B-A3B Q8_0
on both GPUs (downloaded, used, deleted). Same text, `-c 512`, 16 chunks; every Q6 run is on the R9700
([`kld-q8ref.log`](benchmarks/qwen4-decode/kld-q8ref.log)):

| Q6 path | PPL | mean KLD vs Q8_0 | same top token |
|---|---:|---:|---:|
| Q8_0 itself | 7.816 | | |
| unfused, 512 tokens a pass | 7.806 | 0.0258 | 93.7% |
| unfused, 1 token a pass | 7.767 | 0.0253 | 94.1% |
| unfused, 3 tokens a pass | 7.832 | 0.0252 | 93.8% |
| fused f32 activations, 1 token | 7.823 | 0.0279 | 93.5% |
| fused f32 activations, 3 tokens | 7.812 | 0.0280 | 92.9% |
| fused, q8_1 rounding emulated, 1 token ([log](benchmarks/qwen4-decode/kld-q8ref-q8emu.log)) | 7.852 | 0.0248 | 94.0% |
| **fused int8 (commit `5f98bb9b2`), 1 token** | **7.831** | **0.0249** | **94.0%** |
| **fused int8, 3 tokens** | **7.803** | **0.0253** | **94.1%** |

The f32 path was further from Q8_0 (+0.0026 KLD), and rounding its activations as `quantize_q8_1` does closed the
gap exactly. Keeping more precision made it worse, not better: the Q6 weights were quantized and tested against a
graph that rounds these activations, and this model amplifies any change of rounding (the ~0.025 floor above).
Matching the unfused arithmetic is the target, not f32.

### 2026-12-06: the mix kernels with q8_1-rounded activations and int8 dot products

Commit `5f98bb9b2` keeps the activations as q8_1 does (int8 and an f16-rounded scale per 32 values) and uses dp4a in
both kernels. gamma*x is rounded, which gives the same int8 as rounding the normalized stream because 1/rms is one
factor per stream, so the normalization still happens per block in the dot product.

The first int8 version was slower (3-token down 8.0 -> 14.1 µs). Three causes, found from the disassembly and by
switching parts off:

* **Branches around loads.** With `if (row < nrows) wp = load(...)` the compiler waited for each weight load inside
  its branch (`s_wait_loadcnt` after each of the 8). The padding rows now load a valid row and drop the result: the
  8 loads go out together. The up kernel had the same problem; making `n_lo` a template parameter and the loads
  unconditional took it 4.2 -> 3.5 µs at one token.
* **Rounding spread across lanes.** The 32 values of a q8 group sat in the 32 lanes of a warp, so each group needed a
  5-step shuffle reduction for its max: 24 of them per thread at 3 tokens. Batching them so their latencies
  overlapped made it worse (18 µs, register pressure). One group per thread instead: 32 consecutive values as
  float4, the max in registers, 32 int8 stored as two 16-byte writes.
* Per-stream sums of squares now go through a small shared array in a fixed order, not warp shuffles.

| cache-warm | down, 1 token | down, 3 tokens | up, 1 token | up, 3 tokens |
|---|---:|---:|---:|---:|
| f32 activations (`c7d15a3e0`) | 5.3 µs | 7.8 µs | 4.4 µs | 5.6 µs |
| int8, first version | 6.4 µs | 14.1 µs | 4.1 µs | 5.9 µs |
| **int8 (`5f98bb9b2`)** | **5.1 µs** | **8.4 µs** | **3.3 µs** | **5.4 µs** |

* Correctness: `test_qwen4_hc_mix` error vs the CPU 1e-7 .. 5e-6 (was up to 1e-4); 26/26 hc_pre and 19/19 hc_post
  tests pass.
* llama-bench ([`ab-hc-mix-int8.log`](benchmarks/qwen4-decode/ab-hc-mix-int8.log), unfused -> fused): tg256 74.0 / 74.4
  -> **81.1 / 81.0**, pp3 163.3 / 164.6 -> **176.0 / 176.1**.
* Router preset with MTP ([`mtp-hc-mix-int8.log`](benchmarks/qwen4-decode/mtp-hc-mix-int8.log)): **103.9 / 104.5 tok/s**;
  drafts accepted 303 of 415 on the proof prompt (router build: 302 of 418).
* Quality: the int8 rows in the table above.

Next: the up kernel's bandwidth (2.2 MB in 3.3 µs is ~670 GB/s cache-warm; from VRAM in the real run it is
slower), and the 453 `quantize_q8_1` launches a token left in the rest of the graph.

### 2026-12-06: at depth, with the daily 128K preset

[`depth.sh`](benchmarks/qwen4-decode/depth.sh): the 128K router preset's flags (both cards, MTP n-max 2, f16 KV,
`-ub 1024`, mmproj loaded), `throughput-test.py` with code-shaped filler, n=2 per depth, 700 greedy tokens, the router
build (`7afc06136`) then this branch (`5f98bb9b2`). Raw: [`depth.log`](benchmarks/qwen4-decode/depth.log).

| tokens in context | generation, router | generation, qwen4-decode | | draft accepted (router / branch) | prefill, router / branch |
|---:|---:|---:|---:|---:|---:|
| 65 | 106.0 | **111.0** | +4.7% | 81.8% / 73.8% | 461 / 462 |
| 16,863 | 92.6 | **104.1** | +12.5% | 74.1% / 76.4% | 3,774 / 3,734 |
| 34,463 | 88.6 | **97.9** | +10.5% | 75.9% / 76.1% | 3,428 / 3,413 |
| 69,663 | 84.4 | **89.9** | +6.5% | 81.0% / 77.0% | 2,843 / 2,839 |
| 123,903 | 71.2 | **79.8** | +12.1% | 75.2% / 79.6% | 2,258 / 2,256 |

The gain holds at every depth, about 1 ms a step. The spread from +4.7% to +12.5% is mostly draft acceptance: the
two builds' greedy texts differ, so the drafter's hit rate differs per prompt (73.8% against 81.8% empty, and the
branch still wins). Prefill is unchanged (the fusions only take passes of 1-3 tokens). Against the 2026-12-04 sweep
in [qwen4-35B-A3B.md](qwen4-35B-A3B.md) (q8_0 KV), f16 KV alone gave 101.7 -> 106.0 empty and 61.4 -> 71.2 at 124K.

### 2026-12-06: step 5, reuse the q8_1 copy of a matmul input: +1.8%

The trace showed each `mul_mat_vec_q` quantizing its own input even when the previous matmul read the same tensor:
every layer quantizes its FFN input twice (routed experts, then the shared expert), and attention layers quantize the
same input for k and v. Commit `b2082ae38` keeps the q8_1 copies in a small per-device cache (8 slots of 256 KB,
allocated before any HIP graph capture) for one graph compute. The key is data pointer, type, shape, strides and
stream. A slot is dropped when any node writes memory overlapping its input, and the cache is cleared at the start of
each graph evaluation. `GGML_CUDA_Q8_1_CACHE=0` turns it off.

* 293 -> 203 quantize launches a token ([`seq-q8cache.log`](benchmarks/qwen4-decode/seq-q8cache.log)); 1,763 -> 1,673 launches.
* Bit-identical output: KLD 0.000000 and the same top token 100% against the cache off, at `-ub 1` and `-ub 3`
  ([`kld-q8cache.log`](benchmarks/qwen4-decode/kld-q8cache.log)); the same 303/415 drafts on the proof prompt.
* llama-bench ([`ab-q8cache.log`](benchmarks/qwen4-decode/ab-q8cache.log)): tg256 81.0 / 81.0 -> **82.5 / 82.4**,
  pp3 175.7 / 175.4 -> **178.4 / 177.9**.
* Router preset with MTP ([`mtp-q8cache.log`](benchmarks/qwen4-decode/mtp-q8cache.log)): 104.5 / 104.6 -> **105.9 / 105.9 tok/s**.
* test-backend-ops: MUL_MAT_ID 1099/1099; MUL_MAT 2844/2845, the one failure (f16 x f32, n = 2,105,344) is the same
  with the cache off and on the router build.

### 2026-12-06: the router serves this branch

The `router` branch of the fork (what `~/llama.cpp` builds and the router on :8090 runs) was fast-forwarded to
`qwen4-decode` and rebuilt; the old tip is kept as `router-pre-qwen4-decode-20261206`. `thinking-check.py`: 7/7.
Through the router, the 128K preset: **105.7 tok/s** on the 4-prompt bench (the old build: ~99).

### 2026-12-06: step 6, the shared-expert gate and the sum with the routed experts in one kernel: +2.6%

Each MoE layer ends with four nodes, three of them tiny kernels with a launch each:

```
shared_gate = sigmoid(w_gate . x)          MUL_MAT (f32 [2048] -> 1), UNARY sigmoid
out = moe_out + ffn_shexp * shared_gate    MUL, ADD
```

Commit `a869c7487` runs them as one kernel, a block per token. It repeats `mul_mat_vec_f`'s arithmetic for the dot
product (256 threads, float2 steps, the same two-level reduction), the unary kernel's sigmoid, and rounds the
multiply and the add separately, so the output is bit-identical. `GGML_CUDA_FUSE_SHEXP_GATE=0` turns it off.
(llama.cpp already fuses a shared expert's gate+up with the routed experts' when both weights are the same type;
in UD-Q6_K_XL the routed experts are Q6_K and the shared expert Q8_0, so that one never fires for this model.)

* Bit-identical: KLD 0.000000 and the same top token 100% against the fusion off at `-ub 1` and `-ub 3`
  ([`kld-shexp-gate.log`](benchmarks/qwen4-decode/kld-shexp-gate.log)); the same 303/415 drafts.
* 1,673 -> 1,553 launches a token ([`seq-shexp-gate.log`](benchmarks/qwen4-decode/seq-shexp-gate.log)).
* llama-bench ([`ab-shexp-gate.log`](benchmarks/qwen4-decode/ab-shexp-gate.log)): tg256 81.9 / 82.5 -> **84.4 / 84.3**,
  pp3 177.0 / 178.4 -> **181.5 / 182.1**.
* Router preset with MTP ([`mtp-shexp-gate.log`](benchmarks/qwen4-decode/mtp-shexp-gate.log)): 105.2 / 106.2 ->
  **107.6 / 107.7 tok/s**.
* test-backend-ops: new `test_qwen4_shexp_gate` (n_embd 2048 and 2560; 1, 2, 3, 8 tokens and 9, which is not
  fused), 6/6.

### 2026-12-06: step 7, the GDN layer inputs: +2.0%

A node dump of one decode graph (a temporary env-guarded print in the CUDA graph loop) shows what each of the 30
GDN layers runs between the convolution and `gated_delta_net`:

```
RMS_NORM q (+SCALE)   RMS_NORM k (+SCALE)   MUL_MAT beta_alpha [64]
ADD alpha+dt   SOFTPLUS (*A fused)   SIGMOID beta   GATED_DELTA_NET
```

Commit `92b6044a3` runs the two norms as one launch (`qwen4_qk_l2norm`, rms_norm_f32's float4 arithmetic per
128-wide row) and the add, softplus*A and sigmoid as another (`qwen4_gdn_gate_beta`). The matmul in between keeps them
two groups. Both bit-identical; `GGML_CUDA_FUSE_GDN_PREP=0` turns them off.

* Bit-identical: KLD 0.000000 and the same top token 100% at `-ub 1` and `-ub 3`
  ([`kld-gdn-prep.log`](benchmarks/qwen4-decode/kld-gdn-prep.log)); the same 303/415 drafts.
* 1,553 -> 1,463 launches a token ([`seq-gdn-prep.log`](benchmarks/qwen4-decode/seq-gdn-prep.log)).
* llama-bench ([`ab-gdn-prep.log`](benchmarks/qwen4-decode/ab-gdn-prep.log)): tg256 84.3 / 84.2 -> **86.0 / 85.9**,
  pp3 181.1 / 182.0 -> **185.4 / 186.0**.
* Router preset with MTP ([`mtp-gdn-prep.log`](benchmarks/qwen4-decode/mtp-gdn-prep.log)): 107.4 / 107.5 ->
  **109.8 / 109.8 tok/s**.
* test-backend-ops: new `test_qwen4_gdn_prep` (1, 2, 3, 8 tokens and 9, not fused; both patterns), 10/10.

`seq.sh` now skips 150,000 launches before tracing (was 240,000, which passed the end of the 160-token run once a
token took fewer launches).

### 2026-12-06: step 8, the GDN convolution step and the q/k norms in one kernel: +2.3%, +4.1% with MTP

Each GDN layer starts with a short convolution (width 4) over the window [3 columns of history, the new tokens]. Plain
decode runs it as `CONCAT(state, x)`, a `CPY` of the window's last 3 columns into the state, `SSM_CONV` + silu, then
step 7's q/k norm kernel: four launches. Commit `2ee89a9d2` makes it one: a block per 128-channel head, each thread
holds its channel's window in registers, computes `ssm_conv_f32`'s sum and silu and writes the new state; then one
warp per token normalizes q and k as `rms_norm_f32` does.

Two things only showed up once it was measured:

* **At 3 tokens it did not fire.** Between the state update and the convolution the graph copies the other
  recurrent states. Those copies are empty in plain decode and real at `-ub 3`. The fused kernel now waits for them:
  the concat and state update are skipped where they are, those nodes run, and the kernel launches at the
  convolution. The matcher first checks that the copies touch none of its inputs.
* **The daily preset uses another graph.** With MTP drafts the conv state keeps 6 columns, so a rejected draft can be
  rolled back. A `GET_ROWS` picks the 3 history columns, the concat runs along the other dimension (`[C, 3 + T]`),
  the whole window is stored, and a `TRANSPOSE` + `CONT` comes before `SSM_CONV`: five launches. The same kernel
  handles this form through its strides. The `GET_ROWS` result is dead after the concat, and the allocator gave its
  memory to the state copies that run in between. So the kernel reads the history from the cache through the same
  column indices.

| | fusion off | on | |
|---|---:|---:|---:|
| llama-bench tg256, R9700 alone | 85.9 / 85.9 | **87.9 / 87.9** | +2.3% |
| llama-bench pp3 | 186.0 / 185.5 | **189.3 / 189.3** | +1.9% |
| router preset with MTP (both cards, n-max 2) | 109.8 / 109.9 | **114.4 / 114.3** | +4.1% |

([`ab-gdn-conv.log`](benchmarks/qwen4-decode/ab-gdn-conv.log), [`mtp-gdn-conv.log`](benchmarks/qwen4-decode/mtp-gdn-conv.log))

* Bit-identical: KLD 0.000000 and the same top token 100% at `-ub 1` and `-ub 3`
  ([`kld-gdn-conv.log`](benchmarks/qwen4-decode/kld-gdn-conv.log)). `perplexity` never takes the rollback form, so
  the server preset's greedy answers to the 4 bench prompts were compared too: byte-identical
  ([`text.sh`](benchmarks/qwen4-decode/text.sh), [`text-gdn-conv.log`](benchmarks/qwen4-decode/text-gdn-conv.log)),
  and the same 303/415 drafts accepted.
* 1,463 -> 1,373 launches a decode token ([`seq-gdn-conv.log`](benchmarks/qwen4-decode/seq-gdn-conv.log)).
* test-backend-ops: new `test_qwen4_gdn_conv` (1, 2, 3, 8 tokens and 9, not fused; both forms; with and without a
  computing node in between), 20/20.
* `GGML_CUDA_FUSE_GDN_CONV=0` turns it off.

The MTP preset gains more than plain decode: the rollback form saves 4 launches a layer, not 3, and every verify
pass carries 3 tokens.

### 2026-12-06: step 9, the GDN layer's gated norm with ssm_out's q8_1 input: +1.6%, +2.0% with MTP

After `gated_delta_net` each GDN layer runs `build_norm_gated`, `MUL(MUL(RMS_NORM(x), w), SIGMOID(z))`, as two
kernels (`rms_norm_f32` with the multiply, `unary_gated_op_kernel<op_sigmoid>`), and then `ssm_out`'s
`mul_mat_vec_q` quantizes the result with its own `quantize_q8_1`: three launches. Commit `0aac55150` runs one
kernel, a warp per 128-wide row: the one-warp sum of squares and `scale*x*w` of `rms_norm_f32`, `sigmoid(z)*n` of
the gated kernel, and the q8_1 rounding (max, `roundf(x/d)`, integer sum per 32 values; neither the max nor the
integer sum depends on the order).

The q8_1 copy is written straight into a slot of step 5's cache, keyed by the matmul's input (a reshape of the
fused output), so the matmul finds it and skips its quantize. The graph loop drops every slot whose input a fused
node writes, and the fused output is this slot's own key. So the cache now has `reserve` (the slot is pending) and
`commit` (called after that invalidation pass). `GGML_CUDA_FUSE_GDN_OUT=0` turns it off.

| | fusion off | on | |
|---|---:|---:|---:|
| llama-bench tg256, R9700 alone | 87.5 / 88.1 | **89.3 / 89.2** | +1.6% |
| llama-bench pp3 | 187.3 / 189.6 | **193.3 / 193.0** | +2.5% |
| router preset with MTP (both cards, n-max 2) | 113.4 / 114.2 | **116.0 / 116.1** | +2.0% |

([`ab-gdn-out.log`](benchmarks/qwen4-decode/ab-gdn-out.log), [`mtp-gdn-out.log`](benchmarks/qwen4-decode/mtp-gdn-out.log);
the "off" runs sit above step 8's "on" numbers: run-to-run drift of the card, so each row is its own A/B.)

* Bit-identical: KLD 0.000000 and the same top token 100% at `-ub 1` and `-ub 3`
  ([`kld-gdn-out.log`](benchmarks/qwen4-decode/kld-gdn-out.log)); the server preset's greedy text byte-identical
  ([`text-gdn-out.log`](benchmarks/qwen4-decode/text-gdn-out.log)); the same 303/415 drafts.
* 1,373 -> 1,313 launches a decode token ([`seq-gdn-out.log`](benchmarks/qwen4-decode/seq-gdn-out.log)): the fused
  kernel is followed directly by `ssm_out`'s matmul, without a quantize.
* test-backend-ops: new `test_qwen4_gdn_out` (1, 2, 3, 8 tokens and 9, not fused; with and without the matmul),
  10/10; MUL_MAT_ID 1099/1099, MUL_MAT 2844/2845 (the known f16 x f32 case).
* The live router serves it: 116.0 tok/s on the 4-prompt bench through :8090, `thinking-check.py` all rows as expected.

Next: the attention layers' output gate (`cpy`, sigmoid gate, quantize before `wo`, the same q8_1 trick), the small
kernels before the indexer, and the up kernel's bandwidth.

### 2026-12-06: step 10, the hyper-connection mix writes the next matmul's q8_1 input: +1.6%, +1.2% with MTP

After step 9 one token still ran 173 `quantize_q8_1` launches. 80 of them quantize the output of the hyper-connection
mix (`hc_pre`, the input of every layer) for the layer's first quantized matmul: GDN qkv+gate, the routed experts
(after the f32 router matmul and top-k), attention q. The shared expert, k, v and beta/alpha already hit step 5's
cache.

The up kernel computes `hc_pre`, but a block held 16 embedding columns and a q8_1 group is 32. Commit `8a525c88c`
gives it 16 warps (512 threads) and 32 columns; each warp's arithmetic is unchanged, so the f32 output is the same.
After `hc_pre`, the 32 values go through shared memory to warp 0, which rounds them exactly as `quantize_q8_1` does
(one value per lane, warp max and integer sum, `roundf(x/d)`) into a q8_1 cache slot. The slot is reserved for the
first quantized matmul that reads the output, found by scanning up to 64 nodes ahead. The scan skips f32 matmuls (the
MoE router) and stops at any node that writes the tensor. `GGML_CUDA_HC_PRE_Q8=0` turns the copy off.

| against step 9 (`0aac55150`) | step 9 | step 10 | |
|---|---:|---:|---:|
| llama-bench tg256, R9700 alone | 88.7 / 89.4 | **90.5 / 90.5** | +1.6% |
| llama-bench pp3 | 192.4 / 194.8 | **197.1 / 197.2** | +1.8% |
| router preset with MTP (both cards, n-max 2) | 115.5 / 116.0 | **117.1 / 117.2** | +1.2% |

([`ab-hc-pre-q8.log`](benchmarks/qwen4-decode/ab-hc-pre-q8.log), [`mtp-hc-pre-q8.log`](benchmarks/qwen4-decode/mtp-hc-pre-q8.log))

* Bit-identical to step 9: KLD 0.000000 and the same top token 100% at `-ub 1` and `-ub 3` against step 9's logits
  ([`kld-hc-pre-q8.log`](benchmarks/qwen4-decode/kld-hc-pre-q8.log)); the server preset's greedy text byte-identical
  with the copy off and on ([`text-hc-pre-q8.log`](benchmarks/qwen4-decode/text-hc-pre-q8.log)); the same 303/415 drafts.
* 1,313 -> 1,233 launches a decode token, 173 -> 93 quantizes ([`seq-hc-pre-q8.log`](benchmarks/qwen4-decode/seq-hc-pre-q8.log)).
  The up kernel went 5.80 -> 6.10 µs: 5.83 with 512-thread blocks alone, the rest is the block-wide sync and the
  rounding tail (~22 µs a token against ~180 µs saved).
* The gain is half of the ~4 µs a launch seen so far (~2.3 µs each): with fewer, longer kernels some gaps were
  already overlapping.
* test-backend-ops `DSV4_HC_PRE` 34/34, with a new variant where `hc_pre` feeds an f32 matmul and then a Q8_0 one.
* The live router serves it: 117.2 tok/s through :8090, `thinking-check.py` all rows as expected.

Next: the 93 quantizes left (the routed experts' down input after SwiGLU, 40; the shared expert's down input, 40; the
attention output gate, 10), the small kernels before the attention indexer, the up kernel's bandwidth.

### 2026-12-06: step 11, step 1's small_k only where one warp covers the row in one pass: +5.8%, MTP unchanged

Looking for the slowest matmuls, the expert gate+up stood out at 31.8 µs for 13.8 MB (434 GB/s), against 25.1 µs in
the first trace of the day. The saved traces date it to step 1. The template's fourth flag is `small_k`, and it was
on for two shapes it was never meant for:

| per call, one token | before step 1 (`seq-base.log`) | steps 1-10 | step 11 |
|---|---:|---:|---:|
| routed experts gate+up (Q6_K, K = 2048, 8 of 256) | 25.1 µs | 31.6 µs | 25.1 µs |
| shared expert down (Q8_0, K = 512) | 5.2 µs | 12.1 µs | 5.2 µs |
| routed experts down (Q6_K, K = 512) | 35.6 µs | 16.9 µs | 16.9 µs |

`should_use_small_k` turns it on when the 8-warp block would leave warps idle. Q6_K's `vdr` is 2, so a warp covers 2
super-blocks a pass. A K = 2048 row (8 super-blocks) then needed 4 passes of one warp in a row instead of one pass of
4 warps, and Q8_0 K = 512 needed 2. Step 1's net +7.6% came from the K = 256/512 rows and hid this ~0.5 ms a
token. Commit `78b7726f6` turns `small_k` on only when `blocks_per_row_x <= blocks_per_iter_1warp`;
`GGML_CUDA_RDNA4_SMALL_K_MULTI=1` allows the old behaviour.

* llama-bench ([`ab-small-k-1iter.log`](benchmarks/qwen4-decode/ab-small-k-1iter.log)): tg256 90.1 / 90.4 ->
  **95.6 / 95.4**; pp3 195.3 / 195.3 -> 196.0 / 195.6.
* Router preset with MTP ([`mtp-small-k-1iter.log`](benchmarks/qwen4-decode/mtp-small-k-1iter.log)): 117.1 / 117.1 ->
  117.0 / 117.0, no change. Its time goes to 3-token verify passes (`ncols_dst = 3`), where the generic warp counts
  do not trigger this.
* Bit-identical. The block path and the `small_k` path add the same values in the same order (a warp of the block
  path is an iteration of the one-warp loop): `perplexity` at `-ub 1` gives the same per-chunk values with
  `small_k` off, multi-pass on and multi-pass off, and KLD against a `-ub 512` reference is the same to every digit
  ([`kld-small-k-1iter.log`](benchmarks/qwen4-decode/kld-small-k-1iter.log)). The server preset's greedy text is
  identical ([`text-small-k-1iter.log`](benchmarks/qwen4-decode/text-small-k-1iter.log)).
* The live router serves it (117.1 tok/s, `thinking-check.py` all rows as expected).

A 3-token pass, which sets the MTP preset's speed ([`seq-pp3-now.log`](benchmarks/qwen4-decode/seq-pp3-now.log)):
1,451 launches; matmuls take most of the kernel time (routed experts gate+up 59 µs and down 28 µs a layer for up to
24 expert-token pairs, Q8_0 matmuls 3.5 ms, LM head ~0.9 ms) and are near the bandwidth limit. The lever left there
is the launch count, as in steps 6-10.

Next for the MTP preset: the pooled indexer-key chain of the attention layers (get_rows, copy, 3 adds, scale,
rms_norm, rope, set_rows: ~9 launches a layer), the 80 down-input quantizes, the attention output gate.

### 2026-12-06: step 12, the pooled indexer-key update in one kernel: +2.8%, +2.1% with MTP

The 10 attention layers (QSA, compress ratio 4) keep an f16 cache row per token: 128 raw indexer-key values, then 128
for a pooled key. Every 4th token's row gets the pool's key: the mean of the 4 raw rows, `rms_norm` * `k_norm`,
multi-rope at the pool's position. The graph builds this for every ubatch (with dummy indices when no pool completes),
so each attention layer ran 12 small kernels a token:

`fill` 0.9 µs, `concat` 1.4, `set_rows` 1.4, `get_rows` 1.5, a copy 1.2, 3 x `add` 1.7, `scale` 1.2, `rms_norm` (with
the mul) 1.6, `rope_multi` 1.8, `set_rows` 1.3: ~17 µs of kernels and ~36 µs of launch gaps.

`qwen4_kpool_update` (commit `eb85074cb`, in `rope.cu`) is one block of 128 threads: it writes `[k_raw | fill]` as f16
into the token rows, syncs, then one warp per new pool sums the member rows in member order, applies scale and bias,
the norm (one warp reduction, as `rms_norm_f32<32>` does), the weight and the rope pairs, and stores f16. It
matches 1-8 tokens; the matcher walks the compute nodes from the `fill`, skipping views, and checks the whole node
range with `ggml_can_fuse_subgraph_ext` (the views of the cache are outputs). `GGML_CUDA_FUSE_KPOOL=0` turns it off.

* Trace ([`seq-kpool.log`](benchmarks/qwen4-decode/seq-kpool.log)): 1,233 -> **1,123 launches a token**; the fused
  kernel takes 3.5 µs.
* llama-bench ([`ab-kpool.log`](benchmarks/qwen4-decode/ab-kpool.log)): tg256 95.5 / 95.5 -> **98.2 / 98.2**; pp3
  195.8 / 195.7 -> **199.2 / 200.0**.
* Router preset with MTP ([`mtp-kpool.log`](benchmarks/qwen4-decode/mtp-kpool.log)): 116.9 / 116.9 -> **119.4 / 119.4**,
  drafts 303/415 in both.
* Bit-identical: KLD 0.000000 at `-ub 1` and `-ub 3`, at 512 x 8 chunks ([`kld-kpool.log`](benchmarks/qwen4-decode/kld-kpool.log))
  and at 4096 x 1 chunk ([`kld-kpool-4k.log`](benchmarks/qwen4-decode/kld-kpool-4k.log)); server greedy text identical
  ([`text-kpool.log`](benchmarks/qwen4-decode/text-kpool.log)); test-backend-ops `QWEN4_KPOOL` 16/16 (1, 3, 8, 9 tokens,
  1-2 pools, mrope and imrope).
* The live router serves it: 119.5 tok/s through :8090, `thinking-check.py` all rows as expected.

**The 512-token KLD did not catch the first version.** At 512 tokens it gave 0.000000, but at 4096 tokens and `-ub 1`
it gave 0.000889 (98.4% same top), while `-ub 3` stayed at 0. Running the fused kernel and then letting the unfused
nodes overwrite its output gave 0 again, so the fused kernel's own output differed. A shadow-cache comparison (the
fused kernel on a copy of the cache, compared with the unfused result after each layer) found 17 differences in
40,960 calls, each a single value one f16 ulp off, always the first element of a rope pair. The ISA explained it:
`rope_multi` computes `fma(x0, cos, -(x1*sin))` into an f32 register and `set_rows` converts that to f16; in the fused
kernel hipcc combined the fma and the conversion into `v_fma_mixlo_f16`, which rounds the exact result straight to
f16. The fused kernel now spells out the fma order and puts an empty `asm volatile` on the f32 values; 0 differences
in 40,960 calls after that. `kld.sh` now takes `CTX`: a 4096-token run is part of the gate for changes that touch
the attention caches, since 512 tokens did not show this one.

Next: the 80 down-input quantizes (after the expert and shared-expert gate+up), the attention output gate.

### 2026-12-06: step 13, the shared expert in 3-token passes: +1.5% with MTP

The router preset's speed is set by its 3-token verify passes, so this step started from a `-p 3` trace
([`seq-pp3-glu.log`](benchmarks/qwen4-decode/seq-pp3-glu.log), `SKIP=60000 BENCH_ARGS="-p 3 -n 0 -r 100" seq.sh`).
In each MoE layer the shared expert ran, at 3 columns:

`mul_mat_vec_q` gate 3.7 µs, `mul_mat_vec_q` up 3.8 µs, `unary_gated_op` silu 1.7 µs, `quantize_q8_1` 1.5 µs, down 3.7 µs

while at 1 column gate+up+GLU is one kernel. The fused kernel already keeps per-column accumulators for gate and up;
`ggml_cuda_should_fuse_mul_mat_vec_q` and the launcher allowed fusion only at one column, because the bias forms read
the bias per column. Commit `24627fb42` allows the gate-only form (no bias, no scale, MUL_MAT) at 2-4 columns
(`GGML_CUDA_MMVQ_GLU_MULTI=0` turns it off). Each dot product and reduction is the one the separate matmuls do, and
the GLU is the same `silu(gate) * up`: bit-identical. The fused kernel takes 7.9 µs against 7.5 for the two matmuls
(two accumulator sets), but saves the GLU kernel and two launch gaps.

The same trace showed a `quantize_q8_1` before the shared expert at 3 tokens that 1 token does not have. Its input
is the layer input that the routed experts had just quantized, but MUL_MAT_ID sees it as `[2048, 1, 3]` and MUL_MAT
as `[2048, 3]`, and the step 5 cache compared `ne`/`nb` exactly. `quantize_row_q8_1` writes source row r to buffer row r,
so a slot now also matches a view with the same first byte, row length, row count and even row stride.

* Launches a 3-token pass: 1,451 (step 11) -> 1,312 (step 12 and the cache change) -> **1,234** with the fusion;
  the cache change alone is 1,273 -> 1,234. A decode token stays at 1,123.
* llama-bench, router build (step 12) against this one ([`ab-glu-multi.log`](benchmarks/qwen4-decode/ab-glu-multi.log)):
  pp3 201.8 / 201.5 -> **205.2 / 205.2**; tg256 98.4 / 98.3 -> 98.2 / 98.3.
* Router preset with MTP ([`mtp-glu-multi.log`](benchmarks/qwen4-decode/mtp-glu-multi.log)): 119.5 / 119.5 ->
  **121.3 / 121.3**, drafts 303/415 in both.
* Bit-identical: KLD 0.000000 at `-ub 1` and `-ub 3` against a base with the q8_1 cache and the fusion off
  ([`kld-glu-multi.log`](benchmarks/qwen4-decode/kld-glu-multi.log)); server greedy text identical with either
  switch off ([`text-glu-multi.log`](benchmarks/qwen4-decode/text-glu-multi.log)); test-backend-ops MUL_MAT_FUSION
  1618/1618 (includes gate+up+GLU at 2, 3, 5, 8 columns for Q2_K-Q8_0). One MUL_MAT case (f16 x f32, n = 2,105,344)
  fails with ERR 0.0042; it fails the same way on `acbe23406`, before any of this work.
* The live router serves it: 121.2 tok/s through :8090, `thinking-check.py` all rows as expected.

Next: the routed experts' down input (`quantize_q8_1` after the gate+up `mul_mat_vec_q_moe`, 40 a pass), the
attention output gate, and the GDN state copies of the server's verify graph.

### 2026-12-06: step 14, the gate+up kernel writes the down matmul's q8_1 input: +1.1%, +0.5% with MTP

After step 13, 93 of a token's launches were still `quantize_q8_1`, 80 of them on the GLU output of the routed and
the shared expert, right before their down matmuls. Steps 9 and 10 wrote such copies from kernels where one block
holds a whole 32-value group. Here a group is 32 output rows of the gate+up `mul_mat_vec_q` (1-2 rows a block, or 2
rows a warp in `mul_mat_vec_q_moe`), so the group is complete only when 16-32 blocks are done.

Commit `de2d3e5ae`: each lane that stored a row runs `__threadfence()` and `atomicAdd(counter[group], 1)`; the lane
that gets 31 back marks the group, and its warp reads the 32 values with device-scope loads, rounds them as
`quantize_q8_1` does (warp max, `roundf(x/d)`, warp sum) into a q8_1 cache slot reserved for the down matmul, and puts
the counter back to 0. The 16K counters sit with the q8_1 cache and every kernel leaves them at 0. The slot is found
with step 10's consumer scan (now up to 64 rows: 8 experts x up to 8 tokens). `GGML_CUDA_MMVQ_Q8_OUT=0` turns it off.

* Launches: a token 1,123 -> **1,043**, a 3-token pass 1,234 -> **1,154**; 13 `quantize_q8_1` left a token
  ([`seq-q8out.log`](benchmarks/qwen4-decode/seq-q8out.log), [`seq-pp3-q8out.log`](benchmarks/qwen4-decode/seq-pp3-q8out.log)).
* The cost: per call, routed gate+up 24.7 -> 25.6 µs at 1 token and 63.4 -> 64.7 µs at 3; shared gate+up 5.7 -> 6.3
  µs at 1 column and 7.9 -> 10.2 µs at 3. Over a 3-token pass the kernel time is unchanged (12.32 ms both) and the
  launch gaps drop by ~225 µs. Issuing all columns' atomics after one fence did not shorten the 3-column kernel: the
  chain store -> fence -> atomic -> fence -> reload -> store is the cost.
* llama-bench against the step 13 build ([`abbin-q8out.log`](benchmarks/qwen4-decode/abbin-q8out.log)): tg256 98.3 /
  98.2 -> **99.3 / 99.3**; pp3 205.6 / 205.1 -> 206.6 / 206.4. The switch alone ([`ab-q8out.log`](benchmarks/qwen4-decode/ab-q8out.log))
  showed more (97.8 -> 99.2), but its off arm ran below the step 13 build; the build-to-build number is the one to use.
* Router preset with MTP ([`mtp-q8out.log`](benchmarks/qwen4-decode/mtp-q8out.log)): 121.3 / 121.3 -> **121.9 / 121.9**,
  drafts 303/415 in both.
* Bit-identical: KLD 0.000000 at `-ub 1` and `-ub 3`, 512 x 8 chunks ([`kld-q8out.log`](benchmarks/qwen4-decode/kld-q8out.log))
  and 4096 x 1 ([`kld-q8out-4k.log`](benchmarks/qwen4-decode/kld-q8out-4k.log)); server greedy text identical
  ([`text-q8out.log`](benchmarks/qwen4-decode/text-q8out.log)); test-backend-ops `FFN_Q8_HANDOFF` 30/30 (gate, up,
  GLU and a down matmul; MUL_MAT and MUL_MAT_ID; Q8_0, Q6_K, Q4_K; 1-5 columns), MUL_MAT_FUSION 1618/1618, MUL_MAT_ID
  1099/1099.
* The live router serves it: 122.1 tok/s through :8090, `thinking-check.py` all rows as expected.

Next: the attention output gate, and the GDN state handling of the server's verify graph (traced from llama-server,
not llama-bench, whose `-p 3` starts from an empty state).

### 2026-12-06: step 15, the hyper-connection combine inside the next mix's down kernel: +1.8%, +0.9% with MTP

The LM head (540 MB of Q8_0 in 854 µs, ~630 GB/s) and the big projections (GDN qkv 601 GB/s, attention q 580 GB/s)
are at the bandwidth limit, so launches are still the lever. Each sublayer ends with the combine
`new streams = sublayer output * 2 sigmoid(inject) + old streams` (step 2's fused `hc_post`, 1.35 µs + a ~3 µs gap)
and the next hyper-connection mix's down kernel starts by reading all 8,192 new stream values in every block (33 blocks
of 1024 threads). The combine is per element, so each down block can compute it from the sublayer output, the old
streams and the 4 post weights while loading.

Commit `b070853e5`: `qwen4_hc_mix_down<..., POST>` loads the sublayer output, the old streams and the raw post weight
of its group and applies `dsv4_hc_post_f32`'s expressions (`p = 2 * (1 / (1 + expf(-x)))`, `s = x*p; s += r`). The
fusion is matched at the sigmoid: `SIGMOID SCALE DSV4_HC_POST` followed by the 11-node mix that reads the
`hc_post`. `GGML_CUDA_FUSE_HC_POST_MIX=0` turns it off.

* The first version wrote the new streams from the down kernel (each block its share) and fired in 9 of 377 mixes:
  the graph allocator frees the previous mix's down+inject rows at the sigmoid and gives their memory to the
  `hc_post` output, and in most layers the current mix's down+inject rows land there too (same size). Every down block
  reads the post weights from that memory, so no down block may write it. Now the down kernel writes only scratch
  memory (normalized streams, new streams, down+inject rows) and the up kernel, which starts after every down block
  is done, copies the new streams and the down+inject rows to the graph tensors. It fires in 78 of 80 mixes a token (not
  the last layer's output mix or the MTP head's).
* Launches: a token 1,043 -> **965**, a 3-token pass 1,154 -> **1,076**
  ([`seq-post-mix.log`](benchmarks/qwen4-decode/seq-post-mix.log), [`seq-pp3-post-mix.log`](benchmarks/qwen4-decode/seq-pp3-post-mix.log)).
  The down kernel takes 7.31 -> 7.89 µs (two more loads per group and the sigmoid), the up kernel 6.15 -> 6.20 µs.
  Over a 3-token pass: kernels +0.10 ms, gaps -0.27 ms.
* llama-bench against the step 14 build ([`abbin-post-mix.log`](benchmarks/qwen4-decode/abbin-post-mix.log)): tg256
  99.3 / 99.2 -> **101.1 / 101.1**; pp3 207.1 / 206.6 -> 208.8 / 208.4.
* Router preset with MTP ([`mtp-post-mix.log`](benchmarks/qwen4-decode/mtp-post-mix.log)): 121.9 / 121.9 ->
  **122.9 / 123.0**, drafts 303/415 in both.
* Bit-identical: KLD 0.000000 and 100% same top token at `-ub 1` and `-ub 3`, 512 x 8 chunks
  ([`kld-post-mix.log`](benchmarks/qwen4-decode/kld-post-mix.log)) and 4096 x 1
  ([`kld-post-mix-4k.log`](benchmarks/qwen4-decode/kld-post-mix-4k.log)); server greedy text identical
  ([`text-post-mix.log`](benchmarks/qwen4-decode/text-post-mix.log)); test-backend-ops `QWEN4_HC_POST_MIX` 8/8 (mix,
  sublayer, combine, mix, combine; 2048/2560 wide; 1-4 tokens, 4 unfused), DSV4_HC_PRE 34/34, DSV4_HC_POST 19/19,
  DSV4_HC_COMB 11/11.
* The live router serves it: 122.9 tok/s through :8090, `thinking-check.py` all rows as expected.

Next: the mix's down kernel uses 33 of the 64 CUs (2.26 MB at 290 GB/s); the shared expert's small matmuls (gate+up
2.2 MB in 6.3 µs, down 1.1 MB in 5.4 µs); the attention output gate.

### 2026-12-06: step 16, the mix's down kernel on all CUs at 1 token: +1.1%, MTP unchanged

Step 4 chose 33 blocks of 1024 threads (8 rows of 4 warps) because every block reads all of x and at 3 tokens fewer
blocks meant less L2 traffic. At 1 token that leaves 31 of the 64 CUs idle during a 2.26 MB read. Commit `6a89c81c5`
uses 65 blocks of 512 threads (4 rows, still 4 warps a row, so every sum is the same) at 1 token;
`GGML_CUDA_HC_MIX_DOWN_NARROW=0` turns it off.

* Traced per call ([`seq-narrow.log`](benchmarks/qwen4-decode/seq-narrow.log)): 1024 / 8 rows 7.89 µs, **512 / 4 rows
  6.66 µs**, 512 / 2 rows 7.23 µs, 256 / 2 rows 6.94 µs.
* llama-bench against the step 15 build ([`abbin-narrow.log`](benchmarks/qwen4-decode/abbin-narrow.log)): tg256 101.0 /
  101.1 -> **102.1 / 102.2**; pp3 209.1 / 208.6 -> 208.7 / 208.8 (unchanged, 3 tokens keep 1024 / 8).
* Router preset with MTP ([`mtp-narrow.log`](benchmarks/qwen4-decode/mtp-narrow.log)): 122.9 / 123.0 -> 122.8 / 123.0,
  drafts 303/415: its time is in the 3-token verify passes.
* Bit-identical: KLD 0.000000 and 100% same top token at `-ub 1`, 512 x 8 ([`kld-narrow.log`](benchmarks/qwen4-decode/kld-narrow.log))
  and 4096 x 1 ([`kld-narrow-4k.log`](benchmarks/qwen4-decode/kld-narrow-4k.log)); test-backend-ops QWEN4_HC_POST_MIX
  8/8, DSV4_HC_POST 19/19, DSV4_HC_PRE 34/34. DSV4_HC_PRE's `n_embd=2560, mm=1` case fails now and then on random
  inputs (NMSE 1.3e-4 against a 1e-4 limit): 1 of 8 runs with the old shape, 0 of 8 with the new one.
* The live router serves it: 123.0 tok/s through :8090, `thinking-check.py` all rows as expected.

Next: the shared expert's small matmuls (gate+up 2.2 MB in 6.3 µs, down 1.1 MB in 5.4 µs), the 3-token down kernel
(10.9 µs, 1024 / 8), the attention output gate.

### 2026-12-06: rebased onto upstream 527b67126: MTP preset 123.0 -> 125.9 from upstream's MTP fixes

The fork's master was synced to upstream 527b67126 (29 commits after e339c7d31, among them `0a069810e` "qwen4exp:
normalize the MTP hidden input over the full hc*n_embd width" and `a105b1924` "MTP eh_proj as one matmul over all
streams and tokens"). `inkling2-strata-ideas`, the LOCAL thinking commit and the Qwen4 decode commits rebased onto it
without conflicts (router and qwen4-decode now `7badf0e06`, build 13085).

* Every fusion still fires: a token 965 launches, a 3-token pass 1,076, the same kernel list as before the rebase
  ([`seq-rebase.log`](benchmarks/qwen4-decode/seq-rebase.log), [`seq-pp3-rebase.log`](benchmarks/qwen4-decode/seq-pp3-rebase.log)).
  test-backend-ops: every Qwen4/DSV4 fusion case and MUL_MAT_FUSION 1618/1618 pass.
* Main-model output unchanged: KLD 0.000000 and 100% same top token, old build against new, at `-ub 1` and `-ub 512`
  ([`kld-rebase.log`](benchmarks/qwen4-decode/kld-rebase.log)). llama-bench ([`abbin-rebase.log`](benchmarks/qwen4-decode/abbin-rebase.log)):
  tg256 102.2 / 102.2, pp3 209.0 / 208.9, both unchanged.
* Router preset with MTP ([`mtp-rebase.log`](benchmarks/qwen4-decode/mtp-rebase.log)): 122.1 / 123.0 -> **124.2 / 125.9**;
  drafts accepted 303/415 (73.0%) -> **313/395 (79.2%)**: upstream's MTP head fixes, not this branch.
* The live router serves it: 125.9 tok/s through :8090, `thinking-check.py` all rows as expected.

### 2026-12-06: MTP draft count re-screened after the rebase: 2 stays

Upstream's MTP fixes raised acceptance, so 3 and 4 drafts were tried again on the router preset (same build, arms
alternating; `mtp.sh` now takes the draft count as a 4th arm field, and `llama_bench_match.py --temp 1.0` samples like
the preset, top-p 0.95, top-k 20, a fixed seed per request).

| drafts | greedy tok/s | greedy accepted | temp 1.0 tok/s | temp 1.0 accepted |
|---|---:|---:|---:|---:|
| **2** | **125.9 / 125.8** | 2,304 / 3,562 (64.7%) | **120.7 / 121.9** | 3,390 / 5,464 (62.0%) |
| 3 | 105.1 / 105.8 | 2,401 / 5,037 (47.7%) | 103.1 / 104.2 | 3,545 / 7,728 (45.9%) |
| 4 | 97.9 / 98.6 | 2,428 / 6,604 (36.8%) | | |

([`mtp-nmax-greedy.log`](benchmarks/qwen4-decode/mtp-nmax-greedy.log), [`mtp-nmax-temp1.log`](benchmarks/qwen4-decode/mtp-nmax-temp1.log))
A verify pass yields 2.29 tokens with 2 drafts and 2.43 with 3 (+6%), which does not pay for a 4-token pass and a
third MTP step. Part of the -16% is this branch: the hyper-connection mix fusion stops at 3 tokens, so 4-token passes
take the 8-launch path again; extending it could not recover more than the 6%. The preset keeps n-max 2. The 79%
acceptance quoted above is the "proof" prompt alone; over all 4 prompts it is 65% greedy, 62% sampled.



**Superseded plan line:** per-shape GB/s of `mul_mat_vec_q` (Q8_0 [2048 -> 12288], [4096 -> 2048], LM head [2048 -> 248K], Q6_K
experts via MUL_MAT_ID) with `test-backend-ops perf`, to find the shapes far from bandwidth; then the fusion list
from the per-layer op sequence.

### 2026-12-07: step 17, sparse flash attention on RDNA4: +13.0% at 64K, +11.6% / +14.0% with MTP at 64K / 124K

**Where depth goes.** [`depthtg.sh`](benchmarks/qwen4-decode/depthtg.sh) (llama-bench tg128 after a prefilled
context, R9700 alone, no drafter): 101.4 empty, 90.5 at 16K, 84.9 at 32K, 76.4 at 64K
([`depthtg.log`](benchmarks/qwen4-decode/depthtg.log)). One token traced at 64K
([`seq-d64k.log`](benchmarks/qwen4-decode/seq-d64k.log)) against the empty-context trace: the matmuls and fused
kernels are unchanged; new are `flash_attn_tile<256,256,1,8>` at **2,231 µs** for the 10 attention layers (60 µs
empty), `k_get_rows_float<half>` 329 µs, `top_k_radix_select` 255 µs and the indexer's
`lightning_indexer_kernel_vec` 144 µs. So attention is the cost, and it reads the whole cache: QSA keeps 2,051 cells a
token (the top 512 blocks of 4 plus the 3-cell tail) and passes `n_kv_max = 2051` to flash attention, but on AMD the
kernels only use that hint on GCN (`ggml_cuda_flash_attn_ext_tile_shall_use_sparse`), and for RDNA the sparse kernel
variant was not even compiled.

**1 token: the tile kernel.** Compiled the sparse variant for RDNA4 and enabled it for head size 256 from 8K cells
(`GGML_CUDA_FA_SPARSE_RDNA=0` off, `..._MIN_KV` threshold):

| context | dense | sparse | |
|---:|---:|---:|---:|
| 0 | 101.4 | 101.7 | 0 |
| 4K | 96.2 | 96.8 | +0.6% (not enabled) |
| 8K | 94.4 | 95.1 | +0.7% |
| 16K | 90.5 | 93.2 | +2.9% |
| 32K | 84.9 | 90.6 | +6.7% |
| 64K | 76.4 | **86.4** | **+13.0%** |

([`depthtg-sparse.log`](benchmarks/qwen4-decode/depthtg-sparse.log), [`depthtg-thr-off.log`](benchmarks/qwen4-decode/depthtg-thr-off.log),
[`depthtg-thr-on.log`](benchmarks/qwen4-decode/depthtg-thr-on.log)). But with the MTP preset this gave only +0.4% at
16K, +1.6% at 32K, +1.2% at 64K and +2.8% at 124K: its time is in 3-token verify passes, and llama-bench pp3 at depth
did not move ([`pp3-depth-sparse.log`](benchmarks/qwen4-decode/pp3-depth-sparse.log)). The trace of a 3-token pass at
64K showed why: 2-8 tokens go to the WMMA kernel (`flash_attn_ext_f16<256,256,4,8>`, 3.63 ms of a 17.1 ms pass), whose
sparse check allows NVIDIA and CDNA only, and whose only head-256 sparse tiles are 1x8 (WMMA compiles nothing under 16
columns) and 8x8.

**2-4 tokens: new WMMA tiles.** Sparse tiles of 2 and 4 queries x 8 heads (16 and 32 columns), each gathering the
union of its queries' cells (the index list has room for `ncols1 x n_kv_max`); the mask compaction kernel takes groups
of 2 and 4. On RDNA4 the existing 8x8 tile is allowed too, which prefill uses. Forced on from 8K
([`pp3-depth-mma.log`](benchmarks/qwen4-decode/pp3-depth-mma.log), tok/s of one pass, the mean of two A/B rounds;
dense pp2 from the second round only, the first was a cold outlier):

| context | pp2 | pp3 | pp4 |
|---:|---:|---:|---:|
| 8K | 140.9 -> 140.6 (0) | 195.0 -> 192.1 (-1.5%) | 219.8 -> 218.4 (-0.6%) |
| 16K | 133.6 -> 136.0 (+1.8%) | 182.0 -> 183.7 (+0.9%) | 207.7 -> 210.1 (+1.2%) |
| 32K | 123.5 -> 129.7 (+5.0%) | 163.5 -> 170.0 (+3.9%) | 189.9 -> 199.6 (+5.1%) |
| 64K | 105.3 -> 115.5 (+9.7%) | 135.2 -> 146.9 (+8.7%) | 159.7 -> 176.3 (+10.4%) |

So the WMMA tiles start at `max(16K, 2 x ncols1 x 2,051)` cells: 16K for 2-4 tokens, 32K for the 8-query prefill
tile. Prefill at 32K depth with only the 1-token change was unchanged (2,574 vs 2,566,
[`pp-depth-sparse.log`](benchmarks/qwen4-decode/pp-depth-sparse.log)).

**The daily 128K preset** ([`depth.sh`](benchmarks/qwen4-decode/depth.sh), both cards, MTP n-max 2, 700 greedy tokens,
n=2, same build, `ARMS="dense:...:GGML_CUDA_FA_SPARSE_RDNA=0 sparse:..."`,
[`depth-sparse.log`](benchmarks/qwen4-decode/depth-sparse.log)):

| tokens in context | generation, dense | sparse | | drafts accepted | prefill, dense | sparse | |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 65 | 134.6 | 134.9 | 0 | 77.0% / 77.0% | 471 | 472 | 0 |
| 16,863 | 123.8 | 123.6 | 0 | 78.7% / 78.2% | 3,834 | 3,781 | -1.4% |
| 34,463 | 117.1 | **120.0** | +2.5% | 80.7% / 78.7% | 3,474 | 3,524 | +1.4% |
| 69,663 | 104.4 | **116.5** | **+11.6%** | 80.1% / 82.3% | 2,874 | **3,495** | **+21.6%** |
| 123,903 | 91.3 | **104.0** | **+14.0%** | 82.5% / 78.2% | 2,278 | **3,347** | **+46.9%** |

Prefill gains because a 1024-token ubatch past 32K cells reads each 8-query group's union (about 5-7K cells, from a
debug count) instead of the whole cache. The live router (this build) at 64K: 117.8 tok/s, prefill 3,506.

**Is the output as good?** Not bit-identical: the online softmax sums the same cells in another order. KLD through
llama-perplexity only fires the 1-token path below 16K (`-ub 1` at 16K: 0.0206 sparse, 0.0193 dense, both against a
`-ub 512` base, [`kld-sparse-16k.log`](benchmarks/qwen4-decode/kld-sparse-16k.log)); at 32K perplexity holds the
logits of 16K tokens x the 248K vocabulary in host memory and the watchdog killed it. So
[`longkld.py`](benchmarks/qwen4-decode/longkld.py) / [`longkld.sh`](benchmarks/qwen4-decode/longkld.sh) check through
llama-server: 110,000 wikitext tokens prefilled once, then 200 positions forced one token at a time and 200 three at
a time (one 3-token pass each), top-20 log-probs at each, KL over the first arm's top 20. Against dense:

| vs dense | 1-token steps: mean KL | top-1 same | 3-token steps: mean KL | top-1 same |
|---|---:|---:|---:|---:|
| dense again | 0 | 100% | 0 | 100% |
| dense, `-ub 512` prefill | 0.00009 | 99.5% | 0.00030 | 99.0% |
| sparse | 0.0058 | 97.0% | 0.0107 | 93.0% |
| sparse, 1-token tile only | 0.0055 | 96.0% | 0.0086 | 94.5% |
| sparse, WMMA tiles only | 0.0059 | 95.5% | 0.0091 | 95.5% |

Much larger than `-ub 512` (which changes almost no summation order), and each path alone moves both step kinds: the
cache entries one path writes feed the other, and the 30 GDN layers carry any change through all 110K tokens. A debug
count of every mask row ruled out a dropped cell (the most a row keeps is 2,051, a union at most ~7,300 of its 16,408
slots), and test-backend-ops puts dense and sparse at the same error against the CPU in every shape (1e-6 for 1-6
tokens, 2e-5 for 77-1024). The question is whether sparse is further from the exact result, so the reference is
attention without flash attention (`-fa off`, f32 softmax over the full row, [`longkld-nofa.log`](benchmarks/qwen4-decode/longkld-nofa.log)):

| vs f32 `-fa off` | 1-token steps: mean KL | top-1 same | 3-token steps: mean KL | top-1 same |
|---|---:|---:|---:|---:|
| dense | 0.0087 | 94.0% | 0.0095 | 93.5% |
| **sparse** | **0.0083** | **96.5%** | **0.0109** | **92.5%** |
| dense, `-ub 512` | 0.0089 | 94.5% | 0.0097 | 94.0% |

Dense and sparse are equally far from it: two rounding paths of the same size, neither worse. test-backend-ops: 21
Qwen4-shape cases (1-6 tokens at 8K-40K cells, 77/512/1024-token batches at 40K/64K) and all 71 sparse cases pass on
RDNA4. Other GPUs decide as before (the 2- and 4-query tiles are refused off RDNA4). The router runs it
(`4b49b9509`), `thinking-check.py` all rows as expected, 125.1 tok/s empty through :8090.

### 2026-12-07: step 18, the shared expert as a 9th expert in the routed-expert kernels: +5.5%, +2.4% with MTP

**Where.** After steps 6 and 14 the MoE block of a layer is, at 1 token: routed gate+up+GLU (`mul_mat_vec_q<Q6_K>`, 8
channels, writing the down matmul's q8_1 input), routed down, `moe_weighted_reduction`, shared gate+up+GLU
(`mul_mat_vec_q<Q8_0>`), shared down, `qwen4_shexp_gate_add`. In 3-token passes the routed ones are
`mul_mat_vec_q_moe` (62.8 and 30.0 µs) and the shared gate+up 9.6 µs, the sum 2.7 and the gate 4.2. llama.cpp already
fuses a shared expert into the routed kernels as an extra channel, but only when both have the same weight type; in
this GGUF the routed experts are Q6_K and the shared expert Q8_0 (both 2048 x 512).

**What.** `GGML_CUDA_FUSE_MOE9` (on by default; `=0` off) matches the 28 nodes from the routed gate to `ffn_out`
(gate, up, GLU, down, the 8-way weighted sum, shared gate, up, GLU, down, the gate matmul, sigmoid, mul, add) and runs
three launches:

1. gate+up+GLU with 9 channels: 0-7 the routed experts, 8 the shared one with its own weight type, into scratch
   `[n_ff, 9, T]`, plus its q8_1 copy (the step 14 epilogue, one counter array for all 9);
2. down with 9 channels, the shared channel reading channel 8 of that q8_1 copy, into scratch `[n_embd, 9, T]`;
3. one kernel per (token, 256-column slice): the gate dot exactly as `qwen4_shexp_gate_add` does it, the weighted sum
   as `moe_weighted_reduction_f32`, then `sum + shexp*gate` rounded as two ops. If the output overlaps the router
   weights it runs one block per token (1 token only; at 2-3 tokens that case stays unfused).

To round exactly as before, the shared channel keeps the block layout of its unfused matmul. At 1 token both kinds
use 8 warps per row (Q6_K gate+up and Q8_0 gate+up), and the down kernels small-K layouts that match. At 2-3 tokens
the routed experts use `mul_mat_vec_q_moe` (one warp per token, 2 rows a block) but the unfused shared matmul uses 4
warps x 2 rows with a shared-memory sum. So those launches get a 4th warp (idle in routed blocks), and the shared
channel runs a copy of the plain kernel's body (`mmvq_shared_channel`). Layer 0 stays unfused: its shared expert comes
after layer 1's PLE nodes in the graph, so the chain is not contiguous.

**Bit identity at 3 tokens took a detour.** The first build gave KLD 0 at `-ub 1` but **0.0186 at `-ub 3`**, the
greedy text differed, and the MTP drafts changed (311/399). A standalone program with the block in isolation gave
identical outputs, and so did the first 5 ubatches of the model. A per-ubatch dump of every layer's `ffn_out` found
the first difference at ubatch 14, layer 7, token 2, at 7e-6. Dumping that layer's intermediates showed the shared
GLU output already differing from ubatch 0 (up to 7e-8, only row 1 of each 2-row block, tokens 1 and 2). Usually the
q8_1 rounding before the shared down absorbs that, but not always. The Q8_0 dot product returns `d8_0*d8_1*sumi`,
which the caller adds to `tmp`. The compiler contracts that into an FMA per unrolled instance, and inside the fused
kernel some (token, row) instances came out as a multiply and an add, unlike the unfused kernel (ISA: the unfused
3-column kernel does `v_mul` d8_0*d8_1, then `v_fmac`). Writing the shared channel's Q8_0 loop with an explicit
`fmaf(d8_0*d8_1, (float) sumi, tmp)` made every intermediate equal: the standalone check over 6 seeds at 2 and 3
tokens (routed and shared GLU, routed and shared down, output), then the model.

**Checks** ([`kld-moe9.log`](benchmarks/qwen4-decode/kld-moe9.log), [`tbo-moe9.log`](benchmarks/qwen4-decode/tbo-moe9.log),
[`text-moe9.log`](benchmarks/qwen4-decode/text-moe9.log)):

| check | result |
|---|---|
| KLD off vs on, `-ub 3` / `-ub 1`, 8 x 512 tokens | 0.000000 / 0.000000, top-1 100% |
| greedy text of the server preset, off vs on | identical (6,737 bytes) |
| MTP drafts accepted, off vs on | 313/395 and 2304/3562 in both |
| test-backend-ops `QWEN4_MOE9` (1-4 tokens, 32/256 experts, 4/8 used, same-type not fused) | 8/8 on and off |

**Speed** ([`ab-moe9.log`](benchmarks/qwen4-decode/ab-moe9.log), [`pp3-moe9.log`](benchmarks/qwen4-decode/pp3-moe9.log),
[`mtp-moe9.log`](benchmarks/qwen4-decode/mtp-moe9.log)), off / on alternating twice:

| | off | on | |
|---|---:|---:|---:|
| plain tg256 | 101.77, 101.65 | 107.28, 107.24 | **+5.5%** |
| pp3 (300 reps) | 210.01, 210.12 | 216.81, 216.79 | **+3.2%** |
| MTP preset | 125.8, 125.8 | 128.9, 128.8 | **+2.4%** |
| launches a token / a 3-token pass | 965.8 / 1,076 | 848.8 / 959 | -117 each (3 x 39 layers) |

A 1-token-only build gave the same plain gain but no MTP gain (125.6 -> 125.9). The MTP preset's time is in its
3-token verify passes, so the 2-3 token path is what moves it.

The router runs it (`df3401a92`): `thinking-check.py` all rows as expected; through :8090
(`throughput-test.py --model qwen4-35B-A3B-q6-vision-128k`) 138.5 tok/s empty at 77.0% drafts accepted, against
134.8 at depth 0 in step 17's runs (same harness, same 77.0%).

### 2026-12-07: the 3-token mix down kernel on more CUs: no gain

At 3 tokens the hyper-connection mix's down kernel is 12.2 µs a call, 77 calls a verify pass (0.94 ms of 11.9). It
runs 33 blocks of 1024 threads because every block quantizes the whole 3-token input (768 q8 groups, one a thread).
A build where threads take a second or third group allowed step 16's narrower shapes at 3 tokens (4 warps a row, so
the same sums). Traced per call: 1024 threads / 8 rows **12.18 µs**, 512 / 4 12.57, 256 / 2 13.25. pp3 (300 reps,
alternating twice): 1024 217.0, 512 217.3, 256 216.2. More blocks repeat that input work more often, which cancels
the extra CUs. Removing the repetition would need a grid-wide barrier inside the launch (each block quantizes a
slice, then all read it). That was not tried: a barrier costs microseconds against ~4 µs of possible gain. The
change was dropped, and 1024 / 8 stays at 3 tokens.

### 2026-12-07: step 19, the attention output gate in one kernel: +0.6%, +0.3% with MTP

Qwen4's attention layers are gated: `attn_q` gives the query and a gate per head (`Qcur_full`, 512 values a head),
and the attention result is multiplied by the gate's sigmoid before `attn_output` (Q8_0, 4096 -> 2048). In the graph
that is CONT (copy the gate half out of `Qcur_full`), SIGMOID and MUL (upstream already fuses those two into
`unary_gated_op_kernel`), then `attn_output`'s mul_mat_vec_q quantizes its input. Traced at 1 token: cpy 1.85 µs,
sigmoid*mul 1.24, quantize 1.33, in each of the 10 attention layers.

Commit `2451ba14b` (`GGML_CUDA_FUSE_ATTN_GATE=0` turns it off) runs one kernel, `qwen4_attn_gate`, a thread per 4
values. It reads the gate straight from the strided view and computes `(1/(1+expf(-g))) * attn` as the unfused
kernel does. It writes the f32 result and, 8 threads to a 32-value block, the q8_1 copy (as step 9's GDN kernel does)
into the q8_1 cache slot that `attn_output` then reads. 1 to 8 tokens. Traced: 1.71 µs a call at 1 token, 2.06 at
3; GPU time a step 8.314 -> 8.285 ms at 1 token, 11.870 -> 11.827 at 3; 20 dispatches fewer in both.

| | off | on | |
|---|---:|---:|---:|
| tg256 ([`ab-attn-gate.log`](benchmarks/qwen4-decode/ab-attn-gate.log)) | 107.18, 107.09 | 107.81, 107.78 | **+0.6%** |
| pp3, 300 reps ([`pp3-attn-gate.log`](benchmarks/qwen4-decode/pp3-attn-gate.log)) | 212.39, 212.87 | 213.82, 214.27 | +0.7% |
| MTP preset ([`mtp-attn-gate.log`](benchmarks/qwen4-decode/mtp-attn-gate.log)) | 128.9, 129.1 | 129.3, 129.5 | **+0.3%** |
| launches a token / a 3-token pass | 849 / 959 | 829 / 939 | -20 each |

**Checks:**

* Bit-identical: KLD 0.000000 and 100% same top token at `-ub 3` and `-ub 1`, 512 x 8
  ([`kld-attn-gate.log`](benchmarks/qwen4-decode/kld-attn-gate.log); the base runs had the switch at 0; the
  `GGML_CUDA_FUSE_HC_MIX=1` in its headers is kld.sh's fixed label).
* The MTP preset's greedy text is identical ([`text-attn-gate.log`](benchmarks/qwen4-decode/text-attn-gate.log)), and
  its drafts are the same, 2304/3562.
* test-backend-ops QWEN4_ATTN_GATE 10/10 ([`tbo-attn-gate.log`](benchmarks/qwen4-decode/tbo-attn-gate.log)): 1, 2, 3
  and 8 tokens with and without the matmul, and 9 tokens (not fused).

The router runs it (`2451ba14b`): `thinking-check.py` all rows as expected; through :8090 139.2 tok/s empty at 77.0%
drafts accepted (138.5 with step 18).

That ends item 4 of the list: the 3-token down kernel (above) gave nothing, and the attention gate gave +0.6% / +0.3%.

### 2026-12-07: rebased onto upstream 56354d960, which now has step 2

The fork was synced to upstream `56354d960`, 10 commits on. Two of them touch this branch:

* `a8fd0643e` (#33707) adds the same `sigmoid -> scale -> hc_post` fusion as step 2, landed independently. The rebase
  keeps upstream's code; our commit is now only the `GGML_CUDA_FUSE_HC_POST_SIGMOID=0` switch. Upstream passes
  `gate_scale_in = nullptr` where step 2 passed the sigmoid node, and no later step relies on the old convention.
  Step 15's fold into the mix's down kernel still matches first.
* `d27064223` (#33618) lets a MUL_MAT_ID slot id of -1 skip the expert, with an early return in the mmvq kernels.
  Merged with step 18's shared-expert channel. A skipped slot does not count its rows into step 14's q8_1 completion
  counters, which looked like a problem but is not: its rows are whole q8_1 groups that nothing counts (the counters
  stay at their reset value) and the down matmul skips the same slot, so nothing reads them. `FFN_Q8_HANDOFF` now has
  skipped-slot cases (15, all pass; commit `42f500159`).

Branch tip `27c36d3ba` (router and qwen4-decode; the old tip is kept as `qwen4-decode-pre-rebase-20261207`). Checks
against the pre-rebase build ([`rebase-56354d960.log`](benchmarks/qwen4-decode/rebase-56354d960.log)):

* test-backend-ops: MUL_MAT_ID 1506/1506 (with upstream's new skipped-slot cases), ADD_ID 73/73, every QWEN4_* and
  DSV4_HC_* case passes.
* Launches per traced step unchanged (1 and 3 tokens); KLD 0.000000 at `-ub 1` and `-ub 3`.
* tg256 108.0 / 107.9 -> 108.4 / 108.4, pp3 unchanged; MTP preset 129.5 / 129.5 -> 129.4 / 129.5, drafts identical.
* The router serves it: `thinking-check.py` all rows as expected, 138.3 tok/s through :8090.

Upstream itself got faster with step 2 in it: the tester script
([`r9700-ab.sh`](benchmarks/qwen4-decode/r9700-ab.sh), now pinned to the new base) gives tg256 **67.5 -> 108.4 (+60.6%)**
and pp3 158.6 -> 215.3 (+35.7%) on one R9700 ([`r9700-ab-56354d960.log`](benchmarks/qwen4-decode/r9700-ab-56354d960.log);
against `527b67126` it was 65.8 -> 108.0).

### 2026-12-07: Q8_0 on both cards: +42% plain, +24% with MTP, same distance from upstream as Q6

unsloth's Q8_0 is 55.9 GiB; with the per-layer embedding table (20.3 GiB) in system RAM, 35.6 GiB goes to the GPUs:
too much for one R9700, so this runs on both cards (R9700 + 9070 XT, layer split). Upstream `527b67126` against the
branch before the rebase, both cards, alternating ([`q8-ab.log`](benchmarks/qwen4-decode/q8-ab.log)):

| | Q8_0 upstream | Q8_0 branch | | Q6 upstream | Q6 branch | |
|---|---:|---:|---:|---:|---:|---:|
| tg256 | 59.9, 60.0 | 84.8, 84.8 | **+41.6%** | 59.5, 59.7 | 97.1, 97.1 | +62.9% |
| pp3 | 138.7, 141.5 | 186.1, 185.5 | +33.2% | 141.7, 142.1 | 198.9, 199.5 | +40.4% |
| MTP preset | 97.6, 98.0 | 120.8, 121.2 | **+23.7%** | 97.6 | 128.7 | +31.9% |

* Upstream runs both quants at the same speed: it is bound by its launches, not by the weights. With the branch the
  30% larger routed experts (8.5 against 6.6 bits a weight) show: Q8_0 is 12.7% slower than Q6 plain, 6.0% with MTP.
* Fewer fusions fire on Q8_0: 1,185 launches a traced token against 1,010 for Q6. Step 18 covers Q6_K routed experts
  with a Q8_0 shared expert, so with both Q8_0 upstream's same-type shared-expert fusion runs instead, and
  `quantize_q8_1` runs 87 times a token against 6 (the step 13/14 q8_1 hand-offs miss there). An all-Q8_0 form of
  step 18 is the obvious follow-up for Q8 users (done the same day, step 20 below: 1,186 -> 1,030).
* Drafts accepted with MTP: 63.2% on the branch against 64.6% upstream (Q6: 64.7% against 64.8%). KLD of the branch
  against upstream on the same quant, 512 x 8 ([`kld-vs-upstream.log`](benchmarks/qwen4-decode/kld-vs-upstream.log), after
  the rebase): Q6 0.0252 / 0.0258 (`-ub 1` / `-ub 3`, 94.2% / 94.0% same top token), Q8_0 0.0247 / 0.0225 (93.8% /
  94.4%). Both are the ~0.025 that any change of rounding moves this model (the same upstream build at `-ub 1` against
  `-ub 512`: 0.0257, above), so the lower acceptance is rounding drift, not a Q8_0 fault.

### 2026-12-07: step 20, step 18 for all-Q8_0 models: Q8_0 +2.3%, +2.7% with MTP

The Q8_0 entry above found step 18 idle on that file. `ggml_cuda_qwen4_moe9_supported` now also accepts Q8_0 routed
and shared experts when no matmul of the block would take step 1's `small_k` mode (K = 2048 and 512 are 64 and 16
Q8_0 blocks, past the 8 one warp covers). The launches repeat the layouts of the unfused Q8_0 path. Gate+up is
`mul_mat_vec_q` / `mul_mat_vec_q_moe` with the shared expert as the last routed channel (upstream's shared-expert
fusion), now with step 14's q8_1 copy. Down is step 18's mixed channel reading q8_1 channel 8 (`mmvq_shared_channel`
at 2-3 tokens). With both types equal, upstream's `graph_optimize` moves the shared gate/up/GLU behind the routed
ones, and the matcher now takes that order too.

A first version ran the 1-token down through the routed kernel's own K loop (a `has_fusion` instance without a gate)
instead of the mixed channel. It was slower: tg256 85.8 against 86.4
([`ab-q8-moe9-down.log`](benchmarks/qwen4-decode/ab-q8-moe9-down.log)), so the mixed channel stays.

Q8_0 on both cards, `GGML_CUDA_FUSE_MOE9` off against on, alternating:

| | off | on | |
|---|---:|---:|---:|
| tg256 ([`ab-q8-moe9.log`](benchmarks/qwen4-decode/ab-q8-moe9.log)) | 84.56, 84.85 | 86.61, 86.62 | **+2.3%** |
| pp3 | 183.6, 184.6 | 189.7, 190.1 | +3.2% |
| MTP preset ([`mtp-q8-moe9.log`](benchmarks/qwen4-decode/mtp-q8-moe9.log)) | 121.3, 121.2 | 124.4, 124.6 | **+2.7%** |
| launches a token / a 3-token pass ([`trace-q8-moe9.log`](benchmarks/qwen4-decode/trace-q8-moe9.log)) | 1,186 / 1,124 | 1,030 / 968 | -156 each |

* The gain is smaller than Q6's +5.5% for the same launch count. GPU time a token barely moves (9.65 -> 9.75 ms at 1
  token; 12.95 -> 12.73 ms at 3). At 1 token the 9-channel down takes 47.9 µs a call and the Q8_0 matmuls together
  go from 5.19 to 5.42 ms, about what the four removed kernels took; the gain is the launch gaps.
* Against upstream `527b67126` (the Q8_0 entry above) the branch is now 59.9 -> 86.6 plain (+44.5%) and 97.8 -> 124.5
  with MTP (+27.3%).

**Checks:**

* Bit-identical: the MTP preset's greedy text is identical
  ([`text-q8-moe9.log`](benchmarks/qwen4-decode/text-q8-moe9.log)) and its drafts are the same, 2281/3610. KLD at
  `-ub 1` and `-ub 3` ([`kld-q8-moe9.log`](benchmarks/qwen4-decode/kld-q8-moe9.log)): the fused build gives the same
  PPL(Q) (7.095533 / 7.010202) and statistics as the unfused one against the same base (the 16-bit base floor, see
  "How each step is checked").
* Q6 unchanged: against bases written by the previous build (`27c36d3ba`) this build and that one give the same
  numbers, 7.025409 / 6.973830 ([`kld-q6-moe9q8.log`](benchmarks/qwen4-decode/kld-q6-moe9q8.log)).
* test-backend-ops ([`tbo-q8-moe9.log`](benchmarks/qwen4-decode/tbo-q8-moe9.log)): QWEN4_MOE9 13/13, new Q8_0 cases
  at 1-3 tokens (fused, in the reordered graph) and 4 (not fused); FFN_Q8_HANDOFF 45/45; MUL_MAT_ID 1506/1506.
* `ab.sh`, `abbin.sh` and `text.sh` take `MODEL=` (and `GPUS=` for the llama-bench ones) for the Q8_0 file.
* Commit `4b0937dc7`; the router serves it (`thinking-check.py` all rows as expected, 139.3 tok/s through :8090 on Q6).

### 2026-12-07: unsloth's smaller quants, and steps 21 and 22

Asked to check the quants most people run. [`quants.sh`](benchmarks/qwen4-decode/quants.sh) downloads one quant at a
time (the disk holds one), runs upstream `56354d960` against the branch (`4b0937dc7`, through step 20): llama-bench
tg256 and pp3 on the R9700 alone, the MTP preset on both cards, a launch trace, KLD of the branch against upstream at
`-ub 1` and `-ub 3`, 512 x 8. Logs in [`quants/`](benchmarks/qwen4-decode/quants/).

| quant (file size) | tg256, R9700 | pp3, R9700 | MTP preset, both cards | launches a token | KLD vs upstream `-ub 1` / `-ub 3` |
|---|---|---|---|---:|---|
| Q8_0 (55.9 GiB), **both cards**, `bac8131eb` | 61.5 -> 86.6 **+40.7%** | 150.1 -> 192.3 +28.1% | 99.6 -> 124.2 **+24.7%** | | |
| UD-Q6_K_XL (48.6 GiB) | 67.5 -> 108.4 **+60.6%** | 158.6 -> 215.3 +35.7% | 99.5 -> 129.1 **+29.7%** | | |
| UD-Q5_K_XL (40.2 GiB) | 67.9 -> 105.2 **+54.9%** | 161.7 -> 216.0 +33.6% | 100.3 -> 127.6 **+27.2%** | 2,424 -> 1,103 | 0.0211 / 0.0217 |
| UD-Q4_K_XL (33.8 GiB) | 69.0 -> 105.0 **+52.2%** | 171.4 -> 223.0 +30.1% | 104.6 -> 134.6 **+28.7%** | 2,424 -> 1,126 | 0.0222 / 0.0246 |
| UD-IQ4_XS (29.8 GiB) | 70.1 -> 91.9 +31.0% | 180.9 -> 204.2 +12.9% | 106.2 -> 119.5 +12.6% | 2,424 -> 1,765 | 0.0000 / 0.0226 |
| UD-Q3_K_XL (28.8 GiB) | 68.4 -> 105.8 **+54.6%** | 175.0 -> 229.5 +31.2% | 103.3 -> 134.4 **+30.1%** | 2,424 -> 1,127 | 0.0139 / 0.0152 |
| UD-IQ2_M (24.8 GiB) | 76.3 -> 94.2 +23.4% | 177.3 -> 199.9 +12.7% | 102.1 -> 116.3 +13.9% | 2,424 -> 1,764 | 0.0000 / 0.0110 |

(The per-layer embedding table stays in system RAM; every quant but Q8_0 fits the R9700 alone. The Q8_0 and Q6_K_XL
rows were measured afterwards against the same upstream ([`ab-Q8_0.log`](benchmarks/qwen4-decode/quants/ab-Q8_0.log),
[`mtp-Q8_0.log`](benchmarks/qwen4-decode/quants/mtp-Q8_0.log), [`mtp-UD-Q6_K_XL.log`](benchmarks/qwen4-decode/quants/mtp-UD-Q6_K_XL.log);
Q6 tg256/pp3 from [`r9700-ab-56354d960.log`](benchmarks/qwen4-decode/r9700-ab-56354d960.log)); steps 20-22 leave Q6 unchanged.) Upstream is launch-bound and runs every quant at 68-76; the branch takes all but two to
~105. The KLD values are the usual rounding distance (~0.025 or less), no quant is worse off.

What the traces showed:

* **UD-IQ4_XS and UD-IQ2_M**: the hyper-connection fusion was off (`dsv4_hc_pre_f32` 80 times a token,
  `quantize_q8_1` 243 against 3): their HC up weights are Q6_K. KLD 0.0000 at `-ub 1` was the tell: step 4 is the only
  one-token step that rounds differently from upstream, so with it off the branch matched upstream exactly. Step 22.
* **Every Q3-Q5 file**: step 18 never fired (6 launches a MoE layer instead of 3) because gate+up and down differ in
  type. UD-Q5_K_XL fused only its 8 all-Q6_K layers. Step 21 covers Q4_K/Q5_K/Q6_K/IQ4_XS; UD-Q3_K_XL (IQ3_S gate+up)
  and UD-IQ2_M (IQ2/IQ3) stay as they are.
* Nothing else differs: q8_1 hand-offs, GDN and attention fusions fire on all of them.

**Steps 21 and 22** (`bac8131eb`). UD-Q4_K_XL, step 21 off against on in the same build
([`mix-check-q4.log`](benchmarks/qwen4-decode/quants/mix-check-q4.log)):

| | off | on | |
|---|---:|---:|---:|
| tg256, R9700 | 104.38, 104.73 | 111.18, 111.14 | **+6.3%** |
| pp3 | 219.8, 220.2 | 227.1, 227.2 | +3.3% |
| MTP preset | 135.0, 135.0 | 137.8, 137.9 | +2.1% |
| launches a token / 3-token pass | 1,127 / 1,056 | 1,010 / 939 | -117 |

Bit-identical: same greedy text, same drafts (2338/3493), same KLD statistics at `-ub 1` and `-ub 3`. The new build
gives Q6 and Q8_0 exactly the previous build's KLD statistics.

UD-IQ4_XS, both steps ([`mix-check-iq4.log`](benchmarks/qwen4-decode/quants/mix-check-iq4.log)):

| | upstream | branch `4b0937dc7` | with 21 + 22 |
|---|---:|---:|---:|
| tg256, R9700 | 70.2 | 91.5 | **116.5** (+66% on upstream) |
| pp3 | 180.9 | 204 | 242.9 |
| MTP preset | 106.3 | 119.6 | **139.7** (+31%), drafts 64.1% (61.8%) |
| launches a token / 3-token pass | 2,424 / 2,601 | 1,765 / 1,724 | 1,010 / 969 |

KLD against upstream 0.0246 / 0.0268 (`-ub 1` / `-ub 3`), the rounding floor of the other quants; step 21 off and on
give the same statistics and the same text. UD-IQ4_XS is now the fastest file on one card (its weights are the
smallest of the 4-bit ones). Not measured after the fixes: UD-Q5_K_XL (step 21 covers 32 of its 40 layers, expect
~+4.5%) and UD-IQ2_M (step 22 applies, step 21 does not).

test-backend-ops: QWEN4_MOE9 32/32 (the six mixed pairs at 1-3 tokens, IQ3_S not fused); DSV4_HC_PRE 42/42 with Q6_K
up cases at 1-4 tokens. Their limit is 2e-3: the CPU rounds a Q6_K matmul's input as q8_K, and the unfused GPU path is
1e-4 to 8e-4 from it as well. One Q8_0 case of that test failed once in eight runs at 1.37e-4 against 1e-4 (random
data; the Q8_0 path's output is unchanged, above).

### 2026-12-07: before any upstreaming: the full test suite, an RDNA4-only gate, one switch

Asked what would break if the branch went upstream. Three things done.

**The full `test-backend-ops` suite** (every op, not only the branch's cases) on the R9700, upstream `56354d960`
against the branch `bac8131eb` ([`tbo-full/`](benchmarks/qwen4-decode/tbo-full/): per-op summaries, `up` / `br` / `gated` / `gated-off`):

| | tests passed | failures |
|---|---:|---|
| upstream | 23,267 / 23,269 | `MUL_MAT(f16, m=16, n=2105344, k=32)` ERR 0.00426; `SOLVE_TRI` 1.09e-7 against 1e-7 |
| branch | 23,612 / 23,613 | the same `MUL_MAT`, ERR 0.00426 |

Every test the two run in common gives the same result (the `SOLVE_TRI` miss is random data: it passed on the branch's
run). The branch adds 344 cases (its fusions and the Inkling 2 ops); all pass. The `MUL_MAT` failure is upstream's, on
this card and ROCm 7.2.4.

**RDNA4 only.** Small-K, step 18 and sparse flash attention already checked for RDNA4; the rest matched on any CUDA or
HIP device: the hyper-connection mix, GDN, shared-expert gate, k-pool, attention gate fusions, the q8_1 cache, the
2-4 column gate+up+GLU and its q8_1 output. None of that was ever run on NVIDIA, RDNA3 or wave64 CDNA. Now every path
the branch adds runs only on RDNA4, and other devices keep the code they ran before (upstream's own combine fusion,
which the branch had only put a switch on, stays on everywhere).

**One switch.** The ~20 `GGML_CUDA_*` variables became `GGML_CUDA_RDNA4_OFF=<name>[,<name>...]` or `all`:

| name | was | | name | was |
|---|---|---|---|---|
| `small_k` | `GGML_CUDA_RDNA4_SMALL_K=0` | | `kpool` | `GGML_CUDA_FUSE_KPOOL=0` |
| `fa_sparse` | `GGML_CUDA_FA_SPARSE_RDNA=0` | | `shexp_gate` | `GGML_CUDA_FUSE_SHEXP_GATE=0` |
| `q8_1_cache` | `GGML_CUDA_Q8_1_CACHE=0` | | `moe9` | `GGML_CUDA_FUSE_MOE9=0` |
| `glu_multi` | `GGML_CUDA_MMVQ_GLU_MULTI=0` | | `gdn_prep` | `GGML_CUDA_FUSE_GDN_PREP=0` |
| `q8_out` | `GGML_CUDA_MMVQ_Q8_OUT=0` | | `gdn_conv` | `GGML_CUDA_FUSE_GDN_CONV=0` |
| `hc_mix` | `GGML_CUDA_FUSE_HC_MIX=0` | | `gdn_out` | `GGML_CUDA_FUSE_GDN_OUT=0` |
| `hc_post_mix` | `GGML_CUDA_FUSE_HC_POST_MIX=0` | | `attn_gate` | `GGML_CUDA_FUSE_ATTN_GATE=0` |
| `hc_pre_q8` | `GGML_CUDA_HC_PRE_Q8=0` | | `hc_mix_narrow` | `GGML_CUDA_HC_MIX_DOWN_NARROW=0` |

Gone: `GGML_CUDA_FUSE_HC_POST_SIGMOID` (upstream's fusion), the debug prints `GGML_CUDA_HC_POST_MIX_DBG` and
`GGML_CUDA_MOE9_DBG`, and three knobs never changed from their defaults, now constants: sparse FA from 8192 cached
positions, its tile form where the cache holds twice the gathered positions, no small_k with more than one pass a row.
The A/B scripts take a name (`SW=moe9 ab.sh`) and still accept the old variables for older builds. The log entries
above name the variables as they were then.

**Checks** of the gated build `2d776ea57` ([`gate-kld.log`](benchmarks/qwen4-decode/tbo-full/gate-kld.log),
[`gate-ab.log`](benchmarks/qwen4-decode/tbo-full/gate-ab.log), [`gate-mtp.log`](benchmarks/qwen4-decode/tbo-full/gate-mtp.log)):

* Bit-identical on the R9700 to `bac8131eb`: the same KLD statistics at `-ub 1` and `-ub 3` (PPL(Q) 7.025409 /
  6.973830), the same MTP drafts (2304/3562). tg256 108.5 / 108.5, pp3 216.0 / 216.3, MTP preset 129.6 / 129.4 against
  108.5, 215.9, 129.6.
* `GGML_CUDA_RDNA4_OFF=all` gives upstream's output exactly at `-ub 1`: PPL(Q) 6.959756 against upstream's base, the
  number upstream itself gets against its own base. That is what a non-RDNA4 card now runs. (At `-ub 3` the RDNA4 mmvq
  row counts of step 3, compiled-in RDNA4 table data, still differ.)
* `test-backend-ops`, every op: 23,612 / 23,613 with the paths on and with `all` off, the one failure upstream's.
* Router on `2d776ea57`: `thinking-check.py` all rows as expected, 139.0 tok/s through :8090.

A build for gfx942 (CDNA3, 64-wide waves) and gfx1100 (RDNA3) compiles. It flagged step 21's 2-3 token launchers,
written as templated lambdas (`[&]<int NT>()`, C++20; ggml builds as C++17 and nvcc may refuse them): templated
functions now (`732d85b50`), the same MTP drafts on Q6 (2304/3562) and Q8_0 (2281/3610), QWEN4_MOE9 32/32. The router
serves `732d85b50` (139.2 tok/s through :8090). The other warnings of that build are upstream's.

Not covered here: nothing has run on NVIDIA, RDNA3 or CDNA (the gfx942/gfx1100 build was compiled, not run). With the gate they do not reach the new kernels, but
upstream's CI (an NVIDIA GB10, a Strix Halo gfx1151 and an R9700 run `test-backend-ops`) would check that per PR.

### 2026-12-07: an NVIDIA build, and a test limit set from measurements

**CUDA.** The question was whether NVIDIA needs testing when only RDNA4 runs the new code: it does for compiling, since
the CUDA and HIP backends are the same `.cu` files and a CUDA build compiles all of them. With CUDA 13.5 installed
(`cuda` from the Arch repos; CUDA 13 has no Pascal or Volta, so `sm_75;86;89;120`) the branch did not build:

* `dsv4-hc.cu`: the hc mix up kernel used `__builtin_amdgcn_rcpf`, the AMD hardware reciprocal, unguarded.
* `rope.cu`: the k-pool kernel's asm barrier (`"+v"`, an AMD register constraint), there to stop hipcc folding the f16
  conversion into the fma.
* warnings: `#pragma clang fp contract(off)` in two kernels (nvcc ignores it), a match struct read before set in a
  lambda capture, a `size_t` / `int64_t` comparison.

All AMD-only code is now inside `GGML_USE_HIP` (`2cd5fabd6`); the HIP code is unchanged (the same KLD statistics at
`-ub 1` and `-ub 3`, the same MTP drafts, [`port-check.log`](benchmarks/qwen4-decode/tbo-full/port-check.log)).
The CUDA backend and `test-backend-ops` now build for the four architectures; the only warnings left in branch code
are in Inkling 2's `wo-conv.cu` and `situ.cu`. Not run on NVIDIA (no card here), only compiled. Before that, a build
for gfx942 (CDNA3) and gfx1100 (RDNA3) found step 21's C++20 templated lambdas (`732d85b50`, above).

**A flaky test.** One Q8_0 case of `test_qwen4_hc_mix` (DSV4_HC_PRE) failed about 1 run in 8 at 1.0-1.6e-4 against
1e-4, always with `mm=1` (pre feeds a Q8_0 matmul). Raising the limit is only right if the cause is shown, so each Q8_0
case ran 20 times with the error printed every time, in three forms ([`hc-mix-errors.txt`](benchmarks/qwen4-decode/tbo-full/hc-mix-errors.txt)):

| Q8_0 case | fused | fused, no q8_1 copy | unfused (upstream's kernels) |
|---|---|---|---|
| pre alone (`mm=0`), median / max | 2e-6 / 1.6e-5 | 3e-6 / 1.6e-5 | 0 / 3e-6 |
| with the Q8_0 matmul (`mm=1`), median / max | 3-4e-5 / 1.5e-4 | 3e-5 / 1.1e-4 | 0 / 3e-5 |

A first guess, the fused kernel's q8_1 copy of pre, was wrong: without the copy the errors are the same. The source is
step 4's kernels summing in another order (int8 dot products): pre is a few 1e-6 from the CPU, and the matmul's int8
rounding of pre takes that to 1e-4 now and then. That is the known trait of step 4 (not bit-identical; on the model as
close to a Q8_0 reference as the unfused path, KLD 0.0249 against 0.0253). The `mm=1` cases now allow 5e-4, the limit
upstream's `test_mul_mat` and its shared-expert fusion test give any quantized matmul; `mm=0` keeps 1e-4. The Q6_K-up
cases keep 2e-3: there the unfused path itself is up to 2e-4 (8.9e-4 with `mm=1`) from the CPU, which rounds a Q6_K
matmul's input as q8_K.

All 26 test groups the branch adds, 10 runs each ([`flaky-10x.log`](benchmarks/qwen4-decode/tbo-full/flaky-10x.log)):
the only other random failure is Inkling 2's CTRL_BATCH (2 in 10, 6.2e-4 against 5e-4), outside the Qwen4 work and left
as it is. Router on `2cd5fabd6`: `thinking-check.py` all rows as expected, 138.5 tok/s through :8090.

### 2026-12-07: rebased onto upstream f10ff3b6a; a quicker check for later rebases

The fork was synced to upstream `f10ff3b6a`, 17 commits on. The branch rebased without conflicts: `qwen4-decode` and
`router` are now `aeae5dd73`, and `inkling2-strata-ideas` is `ce9757638`. Checks against the build before the
rebase (`2cd5fabd6`) and against the new upstream ([`rebase-f10ff3b/`](benchmarks/qwen4-decode/rebase-f10ff3b/)):

* test-backend-ops, full suite on the R9700:
  * the branch passes 23,656/23,658 and upstream 23,313/23,314;
  * upstream's own MUL_MAT f16 `n=2105344` case fails in both, and Inkling 2's flaky CTRL_BATCH fails in the branch.
    Nothing new.
  * The rebased Inkling branch passes 23,454/23,456, failing the same two cases.
* KLD against the build before the rebase: 0.000000 at `-ub 1` and at `-ub 3`, with the same PPL(Q). Upstream's new
  commits change nothing on the R9700.
* KLD against the new upstream: 0.0252 / 0.0258, the usual floor. With everything off (`GGML_CUDA_RDNA4_OFF=all`) it
  is exactly upstream's PPL, 6.959756.
* Speed on one R9700:
  * tg256 108.6 before and after the rebase, against upstream's 67.5; pp3 216, against upstream's 163.
  * MTP router preset on both cards: 129.4 / 129.5 before and 129.6 / 129.5 after, drafts identical (2304/3562).
    Upstream gives 99.0 / 99.9.
* Router on `aeae5dd73`: `thinking-check.py` all rows as expected, 139.2 tok/s through :8090.

That full set took about an hour. Most of it only matters when something has moved, so later rebases run a quick set,
[`rebase-check.sh`](benchmarks/qwen4-decode/rebase-check.sh) (about 15 minutes; the full one is kept as
[`full-check.sh`](benchmarks/qwen4-decode/rebase-f10ff3b/full-check.sh)). The quick set:

* the full suite on the branch, with failures checked against the known list;
* kernel launches per 1-token and 3-token pass, before vs after (every speed step so far removed launches, so equal
  counts mean every fusion still fires);
* KLD identity against the build before the rebase at `-ub 1` and `-ub 3`;
* then the router's thinking-check and throughput.

Each of these triggers more checks only if it trips:

| if | then also run |
|---|---|
| upstream touched `ggml-cuda/` or the ggml headers | the CUDA compile |
| a new test fails | upstream's own suite |
| launch counts or throughput move | the llama-bench A/B and the MTP preset |

### 2026-12-08: rebased onto upstream aa16847d7; upstream's allocator change unfused three kernels, fixed forward

The fork was synced to upstream `aa16847d7`, 27 commits on. All three branches rebased without conflicts. The quick
check ([`rebase-check.sh`](benchmarks/qwen4-decode/rebase-check.sh)) then tripped on launch counts
([`rebase-aa16847-norevert/`](benchmarks/qwen4-decode/rebase-aa16847-norevert/)):

* test-backend-ops: 23,661/23,662, the one failure on the known list;
* KLD against the build before the rebase (`aeae5dd73`): 0.000000 at `-ub 1` and `-ub 3`, top token 100% the same;
* launches: a 1-token pass 1,010 -> 1,100 a step, a 3-token pass 939 -> 1,059, GPU time 8.30 -> 8.40 ms a token.

A per-kernel diff ([`kernels-old.log`](benchmarks/qwen4-decode/rebase-aa16847-norevert/kernels-old.log),
[`kernels-new.log`](benchmarks/qwen4-decode/rebase-aa16847-norevert/kernels-new.log)) shows three fusions no longer
firing; the same output, so speed only:

| fusion | layers | now runs as |
|---|---:|---|
| `qwen4_gdn_out_gate` (step 9) | 30 GDN | sigmoid + rms_norm + quantize |
| `qwen4_attn_gate` (step 19) | 10 attention | sigmoid + quantize |
| `rms_norm_mul_rope` (upstream's, the indexer Q) | 10 attention | rms_norm + rope + cpy |

**Cause:** upstream `866dc60a3` (ggml-alloc: reuse view parents in place) revived a dead branch of the allocator, so
an op reading a reshaped parent is now computed in place on it. A temporary debug print showed every refused case is
an exact alias: the fused output has the same pointer, size and row stride as one input (`attn_output-N` for the GDN
gate, `attn_pregate-N` for the attention gate, the reshaped indexer Q for the norm+rope). The matchers refuse any
overlap: `ggml_cuda_check_fusion_memory_ranges` for upstream's rms_norm+mul+rope, `ggml_cuda_ranges_overlap` for ours.
Upstream's own CUDA fusion is affected too; the commit only updated the Metal fusion baseline.

A local revert of `866dc60a3` restored everything ([`rebase-aa16847-revert/`](benchmarks/qwen4-decode/rebase-aa16847-revert/))
but was replaced by a fix that keeps upstream's change. All three kernels read each element before writing the same
element (the norm kernels sum the row first), so an exact alias is safe and a partial overlap is not:

* `3c56c7b4b` (upstream-ready): `ggml_cuda_is_exact_alias()` (same data, type, shape, and strides on dims > 1);
  `ggml_cuda_check_fusion_memory_ranges` takes one input that may alias the destination exactly, as it already lets
  top-k MoE logits alias; the rms_norm+mul+rope path passes the norm's input.
* `eb30917a3` (fork): `gdn_out` and `attn_gate` accept an exact alias of x/z and a/g. `QWEN4_ATTN_GATE` gained in-place
  test cases, which run the fused kernel in place. In-place cases for the other two were not added: they need the
  intermediate nodes to be views, which `ggml_node_has_n_uses` never fuses, so `test-backend-ops` cannot build the
  allocator's aliasing (`test-fusion` could, but CUDA does not export its fusion-debug API).

With the fix ([`rebase-aa16847-fix/`](benchmarks/qwen4-decode/rebase-aa16847-fix/)), `router` / `qwen4-decode` at
`eb30917a3`:

* launches identical to the build before the rebase at 1 and 3 tokens (50,477 and 46,950 dispatches over 50 passes),
  GPU time 8.28 against 8.31 ms;
* test-backend-ops 23,679/23,680 (the known MUL_MAT f16 `n=2105344` case); KLD 0.000000 at `-ub 1` and `-ub 3`;
* router: `thinking-check.py` all rows as expected, 139.7 tok/s through :8090 (139.2 before the rebase).

**On upstream alone** (branch `cuda-fusion-exact-alias`, `d267d6ff6` = `3c56c7b4b` on `aa16847d7`, pushed to the fork,
no PR opened), Qwen4 Q6 on the R9700: 2,434 -> 2,424 dispatches a 1-token pass and 2,611 -> 2,601 a 3-token pass,
the indexer Q's rms_norm + rope fused again (10 `rms_norm_mul_rope_f32<64>` a pass); `RMS_NORM_MUL_ROPE` 445/445
([`pr-branch-*.log`](benchmarks/qwen4-decode/rebase-aa16847-fix/)).

`inkling2-strata-ideas` (`9ae74289d`) still carries the revert: its own fusions have 15 overlap checks that were not
traced on an Inkling model. Its suite passes 23,459/23,460 (the known case).

Upstream also changed `ggml-cuda/fattn.cu` and `fattn-common.cuh` (`9b2d8001a`, sparse decode for a q8_0 K/V cache);
that path is NVIDIA-only (Turing tensor cores) and leaves the RDNA4 sparse path of step 17 untouched. No CUDA compile
was run this time. Backups: `*-pre-rebase-20261208` branches, the old binaries in `~/llama-bins/aeae5dd73`.

### 2026-12-12: rebased onto upstream e578dffa8

Nine upstream commits (the scheduler now grows in place, `ggml-backend.cpp`; Nemotron 3.5 support; mtmd image
decoding; tokenizer, SYCL, OpenCL and Hexagon work), none in `ggml-cuda/`. qwen4-decode (steps 23-25 included)
and inkling2-strata-ideas rebased without conflicts: qwen4-decode `00f9ae108`, router `ae07a98f6`,
inkling2-strata-ideas `faa5b110f`. `rebase-check.sh` now takes `MODEL` (no Qwen4 GGUF is left on disk) and ran on
huihui's Qwen3.8 ([`rebase-e578dff/`](benchmarks/qwen4-decode/rebase-e578dff/)): test-backend-ops 23,953/23,954
(the known f16 MUL_MAT), launches equal (1,091 a 1-token pass, 1,164 a 3-token pass), KLD against the pre-rebase
build 0 at `-ub 1` and `-ub 3`. Router: thinking check 7/7, huihui 128K preset 52.5 tok/s (52.6 before), same
drafts. inkling2-strata-ideas: test-backend-ops 23,679/23,680 (the same f16 case).

### 2026-12-13: rebased onto upstream e985837fb

27 upstream commits, four in the CUDA/HIP backend: MMVF for F32 matrices of few rows (`87fc32a54`, beside our RDNA4
mmvf grid padding), signed Q8 values on HIP (`5b6581740`), the RDNA3 mmf cutoff (`e73bdeb34`), and the Qwen4
hyper-connection norm kept on the layer's device (`60322a5cc`, `qwen4exp.cpp`). The rest are server, UI, Hexagon,
OpenCL and model fixes. All three branches rebased without conflicts: inkling2-strata-ideas `440aec628`,
qwen4-decode `075a90e56` (onto the rebased Inkling commits minus the Inkling-only revert), router `edeafa568`.
Checks on huihui's Qwen3.8 UD-Q6_K_XL ([`rebase-e985837/`](benchmarks/qwen4-decode/rebase-e985837/)):
test-backend-ops 23,972/23,974 (the known f16 MUL_MAT and CTRL_BATCH cases), launches equal (54,554 dispatches
over 50 1-token passes, 58,200 over 50 3-token passes), KLD against the pre-rebase build 0 at `-ub 1` and `-ub 3`.
inkling2-strata-ideas: 23,698/23,700 (the same two). Router: thinking check 7/7 on Bonsai 2.5 (the only llama.cpp
preset left), Bonsai decode through `throughput-test.py` 78.8 tok/s old against 79.3 new (two alternating
runs each, draft acceptance 77.2% in all), Radiance IQ6R through `router-exec` answers. No CUDA compile this time.
Backups: `*-pre-rebase-20261213` branches, the old binaries in `~/llama-bins/ae07a98f6`.

### 2026-12-14: rebased onto upstream 10c750111

52 upstream commits, including the `ggml-cuda/` split (`6b6061a68`, `#34513`, moving matrix dispatch to `mm.cu`/`mm.cuh`
and Inkling 2 matching to `inkling2.cu`), `RMS_NORM*w` writing `q8_1` rows into a graph-allocated convert scratch
(`8d406b03c`, `#34122`, which `mmvq.cu` and `moe9` now check ahead of the step 5 `q8_1` cache while `norm_q8` stands
aside when a convert scratch is attached), BF16 matmul results (`77e37107f`, `#33024`), `mm_ids_helper` specialization
for `n_expert_used == 1` (`1e9833634`, `#34581`), and `q4_0`/`q8_0` K/V in the FA tile kernel (`fe1563f36`, `#31234`).
Rebased: `inkling2-strata-ideas` `5559fa22a`, `qwen4-decode` `bfc155361` (onto `bff16b1d2`, the rebased Inkling commits
minus the Inkling-only revert), `router` `b6231c837`. Checks on huihui's Qwen3.8 UD-Q6_K_XL
([`rebase-10c7501/`](benchmarks/qwen4-decode/rebase-10c7501/)): `test-backend-ops` 24,075/24,076 (only the known f16
`MUL_MAT` `n=2105344` case), launches equal (54,554 dispatches over 50 1-token passes, 58,200 over 50 3-token passes),
KLD against the pre-rebase build 0.000000 (`100%` same top token) at `-ub 1` and `-ub 3`. Router: thinking check 7/7 on
Bonsai 2.5, Bonsai decode through `throughput-test.py` 79.5 tok/s old against 79.1 new (two alternating runs each,
draft acceptance 77.2% in all), Radiance IQ6R through `router-exec` answers. No CUDA compile or Inkling suite run this
time. Backups: `*-pre-rebase-20261214` branches, the old binaries in `~/llama-bins/edeafa568`.

### 2026-12-15: rebased onto upstream 557d16642

113 upstream commits. The one that mattered is `ca230f755` (`#34725`), which splits `common.cuh` into `common-arch`,
`-context`, `-fastdiv`, `-float`, `-launch`, `-math` and `-reduce` headers: the six branch commits that edit
`common.cuh` (the step 5 `q8_1` cache and its later changes) now edit `common-context.cuh`, and the `GGML_CUDA_RDNA4_OFF`
switch list stays in `common.cuh` beside `ggml_cuda_get_device()`. Two new commits restore the includes: the Inkling 2
kernel files include `common-context.cuh`, `common-reduce.cuh` and `common-math.cuh` (on `inkling2-strata-ideas`), and
`dsv4-hc.cu` includes `common-math.cuh` and `common-reduce.cuh` (on `qwen4-decode`). Other conflicts were add-only:
upstream's QSA `kv_rows` flash-attention test cases beside the Inkling rel-bias batch case, an RDNA2 rows-per-block
table beside the RDNA4 `small_k` case in `mmvq.cu`, and a renamed parameter beside the k-pool declaration in `rope.cuh`.
Rebased: `inkling2-strata-ideas` `6f0dfb714`, `qwen4-decode` `b1de20378`, `router` `3c68abb6c`.

Checks on huihui's Qwen3.8 UD-Q6_K_XL ([`rebase-557d166/`](benchmarks/qwen4-decode/rebase-557d166/)): `test-backend-ops`
24,116/24,117 (only the known f16 `MUL_MAT` `n=2105344` case), Inkling branch 23,842/23,843 (the same case), KLD against
the pre-rebase build 0.000000 (`100%` same top token) at `-ub 1` and `-ub 3`, a CUDA build of `ggml-cuda` and
`test-backend-ops` for sm 75/86/89/120 compiles. Launches went up by 3 a pass (54,554 -> 54,704 over 50 1-token
passes, 58,200 -> 58,350 over 50 3-token passes). The cause is upstream `4b6414fa9` (`#34046`), which moves the last
layer's `inp_out_ids` crop in `qwen35`/`qwen35moe` ahead of the attention gate: `get_rows` now sits between the
attention output and `sigmoid(gate) * attn`, so step 19's `attn_gate` fusion matches 15 of the 16 attention layers.
That layer runs a sigmoid, a `q8_1` quantize, one more `get_rows` and a copy instead (traces `ktrace-ub1-*.log`). Its
GPU time doesn't change (41.42 against 41.41 ms a pass), nor does throughput: llama-bench, alternating twice, tg256
24.05 / 24.05 old against 24.04 / 24.04 new, pp3 65.45 / 65.21 against 65.19 / 65.18. With MTP on, upstream skips the
early crop, so the router's MTP presets keep the old graph. Router: thinking check 7/7 on Bonsai 2.5, Bonsai decode
through `throughput-test.py` 79.5 / 78.8 tok/s old against 78.9 / 78.6 new (draft acceptance 77.2% in all), Radiance
IQ6R through `router-exec` answers (280 tok/s). Backups: `*-pre-rebase-20261215` branches, the old binaries in
`~/llama-bins/b6231c837`.

**2026-12-16: `rdna4-mtp-verify` rebased, and the router now carries it.** `rdna4-mtp-verify` (steps 26-27 and the
draft vocabulary) moved onto the new `qwen4-decode`: `7ab1078f8`. Step 26's new `GGML_CUDA_RDNA4_OFF` names went into
the switch list in `common.cuh` by hand; the rest applied cleanly. Checks against its pre-rebase build `4f6429e75`
([`rebase-557d166/rdna4-mtp-verify/`](benchmarks/qwen4-decode/rebase-557d166/rdna4-mtp-verify/)): `test-backend-ops`
24,184/24,185 (the known case), KLD 0.000000 at `-ub 1` and `-ub 3`, launches +3 a pass as above (upstream `#34046`),
3-token pass 56,904 -> 57,054 against 58,350 without step 26-27, GPU time unchanged. `router` is now `rdna4-mtp-verify`
+ the `router-exec` LOCAL commit (`8b81d25a7`, history kept linear), so the daily router has every step. Router A/B
against `3c68abb6c`, alternating twice, `throughput-test.py` ([`router-mtp-verify/`](benchmarks/qwen4-decode/rebase-557d166/router-mtp-verify/)):
Bonsai 2.5 79.25 / 78.99 -> 80.47 / 80.41 tok/s (+1.7%), huihui Qwen3.8 UD-Q6_K_XL (the restored
`huihui-qwen3.8-27B-abliterated-q6-128k` preset: both cards, q8_0 KV, MTP) 60.13 / 60.14 -> 60.98 / 61.00 (+1.4%),
draft acceptance unchanged (77.2%, 85.4%). Thinking check 7/7 on both, Radiance IQ6R through `router-exec` answers.
`--spec-draft-vocab` stays off in the presets.

### 2026-12-19: rebased onto upstream e922afc6e

146 upstream commits, for Mistral 5 Nano (`80ca635e1`, `#35028`, and its MTP head `3ea58b123`, `#35052`). Upstream
`ef5421c58` (`#35075`) split `tests/test-backend-ops.cpp` into one file per op group (`tests/test-backend-ops/*.cpp`),
and 40 branch commits add cases to the old file. The rebase dropped those edits commit by commit; each branch then got
one commit that adds its cases to the new files: the Inkling cases (845 lines) and the Qwen4 cases (761) to
`fusion.cpp`, the `REL_BIAS` op test and the Qwen4 QSA flash-attention shapes to `attention.cpp`, step 27's
`add_multi` cases beside the other `MUL_MAT_ADD` ones. `GGML_OP_REL_BIAS` joins the attention group
(`test_op_group`, and the op-count assert goes to 102); `test-backend-ops --check-groups` passes on both builds.

Code conflicts:
- `ssm-conv.cu`: upstream `3f4c934b9` (`#34215`) made the conv kernels generic over F32/BF16; the Inkling conv-residual
  fusion was re-applied to the generic kernels (F32 only, asserted).
- `fusion.cu`: upstream's own Inkling 2 depth-mix alloc deps (`ad745b609`) sit beside the branch's single-token ones;
  both kept.
- `fattn.cu` / `fattn-tile.cuh`: upstream `9eb67f8fe` (`#32741`) compiles the sparse tile kernel for RDNA2/3/4 and CDNA
  and tunes when to use it per card. That replaces step 17's tile part (upstream's version taken, with the
  `fa_sparse` switch of `GGML_CUDA_RDNA4_OFF` added to its RDNA4 branch). Step 17's MMA part (2- and 4-query sparse
  tiles for RDNA4 verify passes) stays: upstream's index launcher now takes 2 and 4 queries as well.
- `mmvq.cu`: upstream `8142a9c76` (`#33019`) reads the gate weights of small-K matrix-vector products in a separate
  loop. Step 18's mixed-type shared channel reads its gate in `mmvq_k_loop` already, so the separate loop is skipped
  there. Upstream also added a `nrows_dst` kernel argument: the mixed-gate, MoE9 and `add_multi` launches pass it
  (two "rebase fixups" commits).
- `mm.cuh`: add-only (upstream's `x_bias_type` beside the branch's fields).

Rebased: `inkling2-strata-ideas` `73033e54d`, `qwen4-decode` `7fc4e6944`, `rdna4-mtp-verify` `f315f0d43`, `router`
`00f1ebd2d`. Checks on huihui's Qwen3.8 UD-Q6_K_XL ([`rebase-20261219/`](benchmarks/qwen4-decode/rebase-20261219/)):
`test-backend-ops` 25,002/25,003 on the router build and 24,660/24,661 on the Inkling branch (only the known f16
`MUL_MAT` `n=2105344` case), launches equal (54,704 over 50 1-token passes, 57,054 over 50 3-token passes), KLD against the
pre-rebase build 0.000000 at `-ub 1` and `-ub 3`. Router: thinking check 7/7, huihui Qwen3.8 Q6 60.94 tok/s (61.0
before), draft acceptance 85.4% (unchanged). Not covered: no Qwen4 GGUF is on disk, so the Qwen4-only paths (MoE9, HC
mix, the sparse MMA tiles) ran in `test-backend-ops` only. Backups: `*-pre-rebase-20261219` branches, the old binaries
in `~/llama-bins/8b81d25a7`.

### 2026-12-19 (evening): router rebased onto upstream 8f3abefc7

20 upstream commits, among them the two Muse Glimmer mtmd fixes (`998b40928` video frame sampling, `d01252fb5` BF16
accumulation). The user asked to stop rebasing `qwen4-decode`, `rdna4-mtp-verify` and `inkling2-strata-ideas`, as they
are not in active use: those stay at `7fc4e6944`, `f315f0d43` and `73033e54d` on the fork, and only `router` moves
(`a4bae841f`, it still carries all of their commits). No conflicts.

Upstream `79513e8fb` (`#35118`) drops the `cont` of the attention output gate in `qwen35`, `qwen35moe`, `qwen3next` and
`qwen4exp`: the sigmoid reads the strided gate view. Step 19's `qwen4_attn_gate` keys on that `cont`, so it no longer
fires. It costs nothing measurable: checks on Ternary Bonsai 2.5 27B (`qwen35`, the llama.cpp preset with gated
attention; [`rebase-8f3abef/`](benchmarks/qwen4-decode/rebase-8f3abef/)) give a GPU time per step of 17.88 ms old vs 17.90
ms new for one token and 25.14 vs 25.14 ms for three, launches 1,914 vs 1,912 a pass, KLD against the old build
0.000000 at `-ub 1` and `-ub 3`. `test-backend-ops` 25,033/25,035: the known f16 `MUL_MAT` case and
`CTRL_BATCH(n_ctrl=1, ...)` at 0.00059 against a 0.0005 tolerance, which passed three reruns (random-input flake, like
the known `n_ctrl=3` one). Router: Bonsai 80.8 tok/s (81.3 before), 77.2% drafts accepted; Glimmer vision and tools
unchanged, 85.1 tok/s; Cascade 3 97.5 tok/s. Old binaries in `~/llama-bins/00f1ebd2d`, backups `*-pre-rebase-20261219b`.

## Other models: huihui Qwen3.8-27B (2026-12-12)

Do the branch's fusions help the other llama.cpp model on the router, the huihui abliterated Qwen3.8-27B
(UD-Q6_K_XL, arch `qwen35`)? It is a dense GDN hybrid: 48 GDN layers and 16 gated-attention layers, no MoE, no
hyper-connections, no sparse attention. So steps 2, 4, 6, 10, 12, 14-18 and 20-22 (hyper-connections, MoE, the QSA
indexer) have nothing to match. The router build (`c141f90e0`, ROCm 10.2) already carries every step and enables
it on RDNA4 without any model check, so whatever does match is already live on the huihui presets.

A/B on the R9700 alone, `GGML_CUDA_RDNA4_OFF=all` against the default, q8_0 KV as in the presets, alternating twice
([`huihui/`](benchmarks/qwen4-decode/huihui/)):

| | all off | on | gain |
|---|---:|---:|---:|
| tg256 (tok/s) | 23.11 / 23.10 | 23.47 / 23.47 | **+1.6%** |
| pp3, the MTP verify shape (tok/s) | 63.34 / 63.32 | 63.78 / 63.80 | **+0.7%** |
| launches a decode token | 1,448 | 1,176 | -272 |
| launches a 3-token pass | 1,921 | 1,563 | -358 |

What fires (kernel traces, `trace-*.log`):

* **step 5, q8_1 reuse**: `quantize_q8_1` 460 -> 204 a token (471 -> 201 a 3-token pass). The GDN qkv / z / alpha /
  beta projections and the attention q/k/v all read one normed input.
* **step 19, attention gate**: `qwen4_attn_gate` in all 16 attention layers. Qwen3.8's gate has the same graph form
  (CONT of the gate half of the q projection, sigmoid, mul).
* **glu_multi (step 13)**: fused gate+up+GLU at 3 tokens in 36 FFN layers. It needs gate and up of one type, and
  unsloth's file mixes them in 27 of 65 layers (Q6_K/Q8_0, Q5_K/Q6_K, ...).

What does not fire, and why:

* **steps 7-9 (GDN prep, conv, out)**: upstream now fuses the first two itself (`ssm_conv_state_f32`, and the
  gating inside `gated_delta_net_cuda`). Step 9's matcher wants `sigmoid(z)`; Qwen3.8's `build_norm_gated` uses
  `silu(z)`, so each GDN layer still ends in rms_norm*w, silu*mul and `quantize_q8_1` (3 launches).
* **step 1 / 11 (small_k)**: every matmul here has K >= 5,120.

Why the gain is small: decode is weight bandwidth. The matmuls take 39.1 of the 40.7 ms GPU time a token
(23.1 GiB in 39.1 ms, ~635 GB/s, the card's limit), and wall time is 42.6 ms. Everything other than the matmuls,
small kernels and launch gaps, is ~3.5 ms (~8%), and that bounds any further fusion. HIP graphs and graph reuse
already work (`huihui-reuse.log`: 198/198 graphs reused, 23.53 tok/s in llama-completion, 23.31 with graphs off).

### Steps 23-25: the three ports

Each has its own `GGML_CUDA_RDNA4_OFF` name (`gdn_out` covers 23 as it covers 9; `glu_mixed`; `norm_q8`) and is
checked by `test-backend-ops` (QWEN4_GDN_OUT with silu and with the z matmul inside the pattern, 40/40;
DENSE_FFN_MIXED, rms_norm*w -> mixed gate/up -> swiglu -> down at 1-9 tokens, 36/36). Validation:
[`huihui/ports.sh`](benchmarks/qwen4-decode/huihui/ports.sh), log `ports.log`.

* **23, GDN out with silu.** Step 9's kernel gains a `silu` template switch. The harder part was the graph:
  `build_norm_gated` emits the z projection (`wqkv_gate`) after the norm, so the norm's MUL and the SILU are not
  neighbours. The matcher now accepts one MUL_MAT between them if it produces z and does not read the norm or write
  its input or weight; the fusion runs that matmul through the regular op first, then the fused kernel. 48 layers,
  2 launches each.
* **24, gate+up+GLU with mixed types.** `mul_mat_vec_q` gets a gate weight type: the up rows run their K loop with
  the up type, then the gate rows with the gate's, each exactly as its own launch would (same warps, same rows a
  block, same order), so the output is unchanged. Q4_K, Q5_K, Q6_K and Q8_0 share RDNA4's block shape (8 warps on a
  row at 1 column, 4 warps on 2 rows at 2-4), which is what makes one launch possible. A first version also fused
  the 3-token passes where upstream sends Q5_K to few-row MMQ: not exact there (PPL at -ub 3 moved 6.6597 ->
  6.6612), so the fusion now stands aside wherever either matmul would leave mmvq.
* **25, norms with a q8_1 output.** When the next node reading `rms_norm*w` is a quantized matmul (found the way
  step 5 finds consumers, up to 32 nodes ahead, which reaches past the GDN layers' conv/state nodes), the norm
  kernel quantizes its float4 stores to q8_1 in the same pass and commits the copy to the step 5 cache. 129 norms a
  token. With step 23 writing ssm_out's input, no `quantize_q8_1` launch is left in decode (204 a token before,
  4 in a 3-token pass).

A/B on the R9700 alone (`llama-bench -p 3 -n 256 -r 5`, q8_0 KV), router build (`c141f90e0`) against the branch,
alternating twice, then each port off on its own, twice:

| | router build | branch | gdn_out off | glu_mixed off | norm_q8 off |
|---|---:|---:|---:|---:|---:|
| tg256 (tok/s) | 23.46 / 23.47 | **23.97 / 23.98 / 23.98** | 23.83 / 23.84 | 23.73 / 23.73 | 23.82 / 23.83 |
| pp3 (tok/s) | 63.95 / 64.04 | **65.05 / 65.03 / 65.02** | 64.61 / 64.65 | 64.78 / 64.87 | 64.58 / 64.57 |
| launches a decode token | 1,176 | **870** | | | |
| launches a 3-token pass | 1,563 | **1,276** | | | |

Against everything off (23.10 tok/s) decode is now **+3.8%**, about half of the ~8% that is not matmul time.

The MTP preset (128K, q8_0 KV, both cards, draft-mtp n-max 2, `llama_bench_match.py --model huihui`, 4 prompts x
512 tokens, two runs each, alternating twice): router build 46.4 / 46.4 tok/s, branch **47.1 / 47.2** (+1.6%); drafts
accepted 2,463 of 3,241 (76.0%) in every run.

Output: KLD on wikitext (8 chunks of 512) against a router-build base at `-ub 1`: branch mean 0.000000, 99.9%
0.000052 (the base file's 16-bit floor), same top token 100%. At `-ub 3` the branch gives exactly the router
build's numbers (PPL 6.659713, KLD 0.000461, 99.9% 0.008840, same top 98.824%). Greedy text through
llama-server with the drafter, 4 prompts: identical, with the same drafts accepted per prompt.

On the router since 2026-12-12 (`router` = this commit + the LOCAL router-exec commit, `e5f7040d4`): the 7-request
thinking check passes on `huihui-qwen3.8-27B-abliterated-q6-128k`, and that preset (its own draft settings, the
router's sampling off for the bench) gives 52.6 tok/s over 4 prompts x 2 runs, drafts 67.4%
([`router-after.log`](benchmarks/qwen4-decode/huihui/router-after.log)).

### Steps 26-27: the MTP verify pass (2026-12-15)

With the drafter (`draft-mtp`, n-max 2) most of the GPU time is 3-token verify passes, so these two steps target that
shape. Both are on `qwen4-decode` with their own `GGML_CUDA_RDNA4_OFF` names, and each was checked against itself switched
off in the same build: huihui's Qwen3.8 UD-Q6_K_XL, q8_0 KV, R9700 alone for llama-bench, both cards for the MTP server
preset (`llama_bench_match.py --model huihui`, 4 prompts x 512 tokens, two runs, alternating twice).
Scripts and logs: [`step26/`](benchmarks/qwen4-decode/step26/), [`step27/`](benchmarks/qwen4-decode/step27/).

* **26, HIP graphs for 2-8 token batches** (`hip_graph_verify`, `d0fbd7c4c`). `f4ba4eec1` captured one-token batches
  only, because `hipGraphExecUpdate` crashed on long-prompt graphs. Batches whose attention has 2-8 queries are now
  captured too, under their own graph key (so one-token and verify graphs do not evict each other), and they
  re-instantiate instead of calling `hipGraphExecUpdate` when a property changes. Prompt batches over 8 tokens stay
  uncaptured. Prompts of 7K, 15K and 22K tokens followed by MTP generation run clean.
* **27, the residual add inside the matmul at 2-4 columns** (`add_multi`, `bc9f2bf18`). `mul_mat_vec_q` took the
  residual (`x_bias`) at one column only, so a verify pass ran 127 separate `k_bin_bcast<op_add>`. It now takes it at
  2-4 columns wherever `ggml_cuda_mul_mat` would pick mmvq anyway. Through the general fused kernel the Q6_K matmuls
  got ~4% slower and the gain was gone (first try, [`step27/first-try/`](benchmarks/qwen4-decode/step27/first-try/));
  a `bias_only` template flag drops the unused gate partial sums and their shared memory, and the matmuls are back
  to their unfused times. A 3-token pass: `op_add` 127 -> 7, 1,339 -> 1,219 dispatches, GPU time 43.36 -> 43.18 ms.

| | off | on | gain |
|---|---:|---:|---:|
| step 26: pp3 (tok/s) | 64.92 / 65.07 | 65.47 / 65.49 | **+0.7%** |
| step 26: pp2 / pp8 | 44.77 / 159.87 | 45.11 / 161.21 | +0.8% / +0.9% |
| step 26: MTP preset (tok/s) | 47.4 / 47.5 | 47.8 / 47.8 | **+0.8%** |
| step 27: pp3 (tok/s) | 65.48 / 65.44 | 65.97 / 65.98 | **+0.8%** |
| step 27: pp2 / pp8 | 45.12 / 161.32 | 45.53 / 161.22 | +0.9% / 0 |
| step 27: MTP preset (tok/s) | 47.7 / 47.8 | 48.2 / 48.1 | **+0.8%** |
| tg256 (both steps) | 23.92 / 23.90 | 23.91 / 23.91 | 0 |

The MTP preset was 47.1 / 47.2 tok/s after steps 23-25, so the branch is now at 48.1-48.2 (+2%). Output is unchanged:
with each step off and on, PPL at `-ub 3` is 6.662920 both times (`-ub 4`: 6.663157, `-ub 8`: 6.658649), mean KLD
0.000000 with a maximum of 0.000054 (the base file's 16-bit floor) and the same top token 100%, and greedy text through
the server with the drafter is identical, with the same drafts accepted on every prompt (2,472 of 3,224).
`test-backend-ops`: the new `MUL_MAT_ADD` cases (Q4_K, Q5_K, Q6_K, Q8_0 at 2-5 columns, the residual on either side,
in place, and a broadcast row that must stay unfused) pass, and so does `MUL_MAT_FUSION`.

Both gains are smaller than planned. Graphs save little in llama-bench because the GPU queue already runs ahead of the
host. What is left in a 3-token pass (trace `step27/trace-pp3-on.log`): matmuls 40.66 ms against 38.94 ms in a 1-token
pass over the same weights (+1.7 ms), other kernels 2.53 ms against 1.35 ms (the GDN rollback `GET_ROWS`/`FILL` staging,
Hadamard and q8_0 KV writes in attention, norms), and ~2.3 ms between GPU time and wall time. Next on the list:
reusing each unpacked weight block across the 2-4 columns in mmvq (the +1.7 ms), then the GDN rollback staging
(~0.8 ms of kernels in 194 launches). Each is worth 1-3% on the verify pass at most.

### Step 28 (no gain) and a smaller draft head (2026-12-15)

Steps 26-27 and this work are on a new branch, `rdna4-mtp-verify` on the fork (`qwen4-decode` stays at `bfc155361`).

**Step 28, the 3-token Q6_K matmuls: two ideas, neither faster** ([`step28/`](benchmarks/qwen4-decode/step28/), patch
`step28-experiments.patch`). At 3 columns the unfused Q6_K matmuls take 69.3 us a call against 65.0 at one column
(+6.6%), Q8_0 about +4%. The roadmap's premise, that each weight block is unpacked once per column, is wrong: the ISA
of `mul_mat_vec_q<Q6_K, 3>` has the same ~37 shift/mask/or instructions for its 2 rows x 3 columns, the compiler
already shares them; what grows is `v_dot4` (8 -> 48) and VGPRs (27 -> 56, no spills, occupancy not the limit).

* Block shape at 2-4 columns (now 4 warps x 2 rows), llama-bench pp3 over two rounds: 4x2 66.4 / 65.9, 4x1 65.4 /
  65.2, 8x2 65.2 / 65.1, 8x1 64.1 / 64.0, 4x4 62.9 / 62.8 (pp4 84.8 against 68-81). The current shape is the
  fastest; more waves in flight do not help, so latency hiding is not what is missing.
* Half of Q6_K's dot products subtract 32 per weight with `dp4a(0xE0E0E0E0, u)`, which depends on the q8_1 column only.
  Summing those once per column and sharing them across the block's rows (exact: integer adds regroup) removes 12 of
  the 48 `v_dot4`: 86.0 us a call against 85.4, pp3 66.0 / 66.0 against 66.3 / 66.0. Not ALU-bound either.

What is left is probably the q8_1 activations read from L2 by every block (3 columns x K per block), which needs
hardware counters to confirm. Dropped.

**Where the MTP server spends its time.** A kernel trace of the real server (one 512-token answer, R9700 alone,
[`step28/server-trace.sh`](benchmarks/qwen4-decode/step28/server-trace.sh)) differs from llama-bench's 3-token pass:
GPU time is 19.3 ms a generated token and the untraced server runs at 50.3 tok/s (19.9 ms), so the host loop costs
~3% and the server is GPU-bound; the GDN rollback `GET_ROWS`/`FILL` staging that llama-bench shows (194 launches) is
almost absent (`GET_ROWS` 1.5 us a call, no `FILL`), so the roadmap's step 30 has little to win. The largest single
item is the LM head: `output.weight` is a 1.35 GB Q8_0 matrix, read once per draft token by the MTP head (~2.1 ms,
~8% of decode with n-max 2).

**A draft head over a vocabulary prefix** (`9fb4a8731`, opt-in `LLAMA_MTP_DRAFT_VOCAB=N`). The drafter only needs its
top guess, so it can score a subset of the vocabulary; the target's verify pass keeps the full head, so a draft
outside the subset is just rejected. The subset is the first N token ids, a view of the head with no copy (ids below
~65K are English and code here, 100K+ mostly CJK and other scripts). MTP server preset, both cards, 4 prompts x 512,
two runs ([`draft-vocab/`](benchmarks/qwen4-decode/draft-vocab/)):

| draft vocabulary | tok/s | drafts accepted |
|---|---:|---:|
| full (248,320) | 48.1 / 48.1 | 2,472 / 3,224 (76.7%) |
| 131,072 | 49.6 | 2,458 / 3,252 (75.6%) |
| **65,536** | **49.8 (+3.5%)** | 2,430 / 3,308 (73.5%) |
| 32,768 | 49.1 | 2,381 / 3,402 (70.0%) |
| 16,384 | 46.5 | 2,279 / 3,606 (63.2%) |

Unlike steps 26-27 the greedy text changes: with other drafts the verify batches have other shapes, and on this model a
1-, 2- or 3-token batch rounds differently, so near-tie words flip ("fit the hash into the table's size" against "the
array bounds"). The drafter itself does the same: plain decoding without it differs from the MTP text earlier still
(at character 16 and 81 of two answers, against 280-945 for the reduced heads). The model's distribution is
unchanged; only which equally-likely word wins a near tie moves. Bonsai 2.5's head is a 358 MB Q2_0 matrix (4.5% of the
file), so there the gain would be ~1-2%. A frequency-ranked subset (built from token counts instead of the id prefix)
would keep more drafts at 32K; it needs the head's rows gathered into a new tensor at load.

**Quality check, and the option** (`4f6429e75`, `--spec-draft-vocab N`, 0 = the whole vocabulary, the default). The
greedy text changing is not by itself a loss, so two checks ([`draft-vocab/`](benchmarks/qwen4-decode/draft-vocab/)):

* **Every emitted token is the model's own choice** ([`force-check.py`](benchmarks/qwen4-decode/draft-vocab/force-check.py)).
  Each arm answers 8 prompts greedily (512 tokens each), then a plain server (no drafter) teacher-forces those tokens
  one at a time and records its top-5 log-probs. No drafter: 0 of 3,562 tokens differ from its argmax. MTP full head:
  17 of 3,580 (0.47%), gaps 0.003-0.086 nats. MTP 64K head: 17 of 3,627 (0.47%), gaps 0.001-0.132 nats. So both
  heads flip the same number of near ties (the emitted token had at least 88% of the top token's probability) and
  nothing else.
* **Coding scores** ([`code-quality-test.py`](benchmarks/code-quality-test.py), 50 checks over 7 tasks). Greedy, one
  answer per task, is too noisy to compare: no drafter 46, full head 40, 64K head 32, the losses being greedy
  failure modes (a comment repeated 75 times to the token cap, the model rewriting its code mid-answer) that start at
  whichever near tie flips; the full and 64K MTP answers already diverge from the no-drafter one at the same word.
  Greedy with thinking loops to the 12,288-token cap on this model, so it was not run. Sampled instead (temperature
  0.7, top-p 0.8, top-k 20; under sampling speculative decoding keeps the target's distribution whatever the drafter),
  8 seeds each: full head 40.38 (sd 4.6), 64K head 40.25 (sd 3.8), difference -0.12 +- 2.1.

Speed on the option build, alternating arms: full 48.1 / 48.2, `--spec-draft-vocab 65536` 49.9 / 50.0 (**+3.7%**),
same drafts as the env-var screen (2,430 / 3,308).

**On Bonsai 2.5, the router's llama.cpp MTP model** ([`draft-vocab/bonsai/`](benchmarks/qwen4-decode/draft-vocab/bonsai/),
router preset: both cards, 128K, q8_0 KV, draft-mtp at the default n-max 3; greedy, 4 prompts x 512, two rounds).
Steps 26-27 carry over: router build 73.6 / 74.0 tok/s, `rdna4-mtp-verify` 74.8 / 75.4 (+1.8%), the same drafts
(2,703 / 4,143) and the same tokens (forced through the plain model: the same 9 near ties in both). The draft
vocabulary first broke there: Bonsai's weights carry a folded Hadamard rotation that `build_lora_mm` applies to the
input by looking the weight up, and the reduced head is a view, another tensor, so it read an unrotated input (0 of
12,216 drafts accepted, 25 tok/s; [`broken-rotation/`](benchmarks/qwen4-decode/draft-vocab/bonsai/broken-rotation/)).
Fixed in `aa2a69c69` (the rotation, scales and precision are taken from the whole head); `--spec-draft-vocab 248319`,
the reduced path one row short, then gives the full head's drafts and tokens exactly, and Qwen3.8 at 64K is unchanged
(2,430 / 3,308, 49.9 tok/s, the same text). At 64K Bonsai does not gain: 74.1 / 74.1 against 74.8 / 74.6, drafts
62.4% against 65.2%. Its head is a 358 MB Q2_0 matrix (Qwen3.8's is 1.35 GB Q8_0), too cheap to win back the lost
drafts, so the option suits models with a large head and stays off for Bonsai.
