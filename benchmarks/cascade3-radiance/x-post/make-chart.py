"""X post chart: Nemotron Cascade 3 30B-A3B on Radiance (fork nemotronh port, IQ4R-V4) vs llama.cpp, 2026-12-20.
IQ6R build (the router preset). Numbers from cascade3-radiance.md (compare.sh runs, KLD vs the llama.cpp Q8_0, needle runs through the router)."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAD, Q8, Q4 = "#e8590c", "#868e96", "#ced4da"
INK, MUTED = "#212529", "#6c757d"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
                     "axes.edgecolor": "#dee2e6", "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK})

R, K4, K8 = ("Radiance IQ6R (our port, tp 2)", RAD), ("llama.cpp Q4_K_M", Q4), ("llama.cpp Q8_0", Q8)
panels = [
    ("Decode, tok/s", [(R, 164.8), (K4, 124.6), (K8, 104.9)], "{:,.0f}"),
    ("Prefill at 8K, tok/s", [(R, 14150), (K4, 5240), (K8, 4885)], "{:,.0f}"),
    ("4 streams, total tok/s", [(R, 443), (K4, 266), (K8, 224)], "{:,.0f}"),
    ("Prefill at 244K, tok/s", [(R, 7316), (K8, 2774)], "{:,.0f}"),
    ("Decode at 244K, tok/s", [(R, 135.5), (K8, 79.7)], "{:,.0f}"),
    ("KLD vs Q8_0, lower is better", [(R, 0.029), (K4, 0.095)], "{:.3f}"),
]
fig, axes = plt.subplots(2, 3, figsize=(13.5, 7.2), dpi=150)
fig.patch.set_facecolor("white")
for ax, (title, rows, fmt) in zip(axes.flat, panels):
    rows = rows[::-1]; vals = [v for _, v in rows]; top = max(vals)
    bars = ax.barh(range(3 - len(rows), 3), vals, color=[c for (_, c), _ in rows], height=0.66)
    for b, ((_, c), v) in zip(bars, rows):
        ax.text(b.get_width() + top * 0.03, b.get_y() + b.get_height() / 2, fmt.format(v), va="center",
                fontsize=13 if c == RAD else 11.5, fontweight="bold" if c == RAD else "normal")
    ax.set_xlim(0, top * 1.3); ax.set_ylim(-0.6, 2.6)
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=6)
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ("top", "right", "bottom"):
        ax.spines[sp].set_visible(False)
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color=c, label=l) for l, c in (R, K4, K8)], loc="upper left", bbox_to_anchor=(0.008, 0.835),
           ncol=3, frameon=False, fontsize=12, handlelength=1.2, columnspacing=2.2)
fig.suptitle("Nemotron Cascade 3 30B-A3B on Radiance: a port that no release has yet", x=0.012, ha="left", y=0.975,
             fontsize=17, fontweight="bold")
fig.text(0.012, 0.895, "nemotronh plugin patched for Cascade's plain MoE (no latent projection, 1,856-wide experts padded to 1,920), "
         "calibrated 6-bit experts (26.2 GB).\nRadiance on both cards (tensor parallel); llama.cpp split by layers. "
         "RX 9070 XT 16 GB + Radeon AI PRO R9700 32 GB.", ha="left", fontsize=10.5, color=MUTED)
fig.text(0.012, 0.018, "Radiance and the Q8_0 both recall 5/5 facts at 244K (Q4_K_M not run there). KLD: 20 top tokens, thinking off, against llama.cpp's Q8_0 (Q4_K_M without imatrix).  "
         "covfefe.au", ha="left", fontsize=9.5, color=MUTED)
fig.tight_layout(rect=(0, 0.04, 1, 0.78), h_pad=2.0, w_pad=3.0)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "cascade3-radiance-x.png", facecolor="white")
