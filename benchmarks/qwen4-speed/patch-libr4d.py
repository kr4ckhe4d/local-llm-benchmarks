#!/usr/bin/env python3
"""patch-libr4d.py IN.so OUT.so [--attention]: Radiance 2.13.0's kernel library for the R9700 family with one compare changed, so that Qwen4-35B-A3B's recurrent layers use a
"chained" matrix kernel again. A chained kernel is handed to the card early and waits inside its own first instructions; a plain one makes the card finish everything before it
and then starts cold, about 10 us each time.

The matrix kernel (the default edit, 3.4% a step): 2.11.0 brought a paired form of the int8 matrix kernel for wide weights (gemm_i8_kpar2_kernel: more than 2,048 rows, up to
   32 tokens) that has no chained form. It is quicker by itself but not with the wait, and Qwen4 runs it 31 times a pass. The edit makes its row limit unreachable
   (`cmp N, 0x801` takes 0xffffffff), so the library picks the kernel it ran until 2.10.1, gemm_i8_kpar_kernel, which chains.
   In the source: libr4d/r4d_gemm_i8a8.hip, gemm_i8a8_nt_m16_emit.
The attention (--attention, 1.6% a step more, 3.5% slower reading: tried, not used): the decode attention with its gate has a chained form behind R4D_ATTN_GQ_CHAIN=1, for a list of
   kernel names that Qwen4's (8 queries a KV head, `gqa8`) are not on. The edit writes gqa8 over gqa6 in the four names of that list with the same form; the gqa6 ones belong to
   Qwen3.8-Flash-Next on four cards. In the source: libr4d/r4d_rows.cpp, kGated.

Both kernels ship in the library: nothing is compiled, and what a kernel computes stays as released. Refuses any other library than 2.13.0's and checks the result (sha256)."""
import hashlib
import pathlib
import sys

SRC = "304e65fd20ba329bb549c0900b7fdfcedf883af4c8877a36c629b8a0b9198fe9"      # /opt/radiance/share/radiance/kernels/libr4d.so in stilldeadcode/radiance:2.13.0
DST = {False: "3c8afe660edbb25ad2cded8cc162881951641d8c53938df89eb10aa6003805eb", True: "e8a14aa141721638daef1d2781fe49d63e8a9e9f1b5de9a855b9803dbbfa565b"}
LIMIT = [(0x197F652F, bytes.fromhex("01080000"), bytes.fromhex("ffffffff"))]                                 # the operand of the compare with 2,049 rows
NAMES = [(at, b"6", b"8") for at in (0x2AE42F, 0x2AE458, 0x2B5F78, 0x2DEDC7)]                                # the ratio's digit in attn_decode_{gq,ghq}_h256_gqa6_bs4_{bf16kv,i8}


def main(src, dst, attention):
    lib = bytearray(pathlib.Path(src).read_bytes())
    if (have := hashlib.sha256(lib).hexdigest()) != SRC: sys.exit(f"{src} is not Radiance 2.13.0's libr4d.so (sha256 {have}): find the places again before editing another release")
    for at, old, new in LIMIT + (NAMES if attention else []):
        if lib[at:at + len(old)] != old: sys.exit(f"0x{at:x}: {bytes(lib[at:at + len(old)]).hex()} where {old.hex()} was expected")
        lib[at:at + len(new)] = new; print(f"0x{at:x}: {old.hex()} -> {new.hex()}")
    if (have := hashlib.sha256(lib).hexdigest()) != DST[attention]: sys.exit(f"the result has sha256 {have}, not the one that was tested")
    pathlib.Path(dst).write_bytes(lib)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--attention"]
    if len(args) != 2: sys.exit(__doc__)
    main(*args, "--attention" in sys.argv)
