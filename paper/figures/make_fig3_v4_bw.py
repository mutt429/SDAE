# -*- coding: utf-8 -*-
"""fig3 v4: redraw phi distribution for the 29-task protocol.

Changes vs v3:
  - legend moved OUT of the axes (horizontal, above the plot) -> no occlusion
  - new colour palette (Okabe-Ito, colour-blind safe): EXEC blue / ALLOC amber /
    DEC green / negative vermillion+hatch
  - journal-standard polish: outward ticks, lighter grid, tighter margins
Run: py -3 make_fig3_v4.py
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["hatch.linewidth"] = 0.4

OUT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(OUT, "..", ".."))

C_EXEC = "#3D3D3D"   # dark gray
C_ALLOC = "#C4C4C4"  # light gray
C_DEC = "#FFFFFF"    # white + hatch
C_NEG = "#EAEAEA"    # light gray + dense hatch

H = json.load(open(os.path.join(ROOT, "evaluation/results/physical_harmonised_mean.json"),
                   encoding="utf-8"))
rows = [(t, p["DEC"], p["ALLOC"], p["EXEC"]) for t, d in H.items() for p in [d["phi"]]]


def key(r):
    t, d, a, e = r
    pos = max(d, 0) + max(a, 0) + max(e, 0)
    share = max(e, 0) / pos if pos > 1e-6 else -1.0
    return (-round(share, 3), -round(e, 3), t)


rows.sort(key=key)

W, Ht = 3.27, 4.3
fig = plt.figure(figsize=(W, Ht))
# legend strip on top (~0.16 of height), plot below
ax = fig.add_axes([0.225, 0.075, 0.765, 0.83])
ys = range(len(rows))
for y, (t, d, a, e) in zip(ys, rows):
    if d > 0:
        ax.barh(y, d, color=C_DEC, edgecolor="#555555", lw=0.4, hatch="////")
    if a > 0:
        ax.barh(y, a, left=max(d, 0), color=C_ALLOC, edgecolor="white", lw=0.3, hatch="\\\\")
    if e > 0:
        ax.barh(y, e, left=max(d, 0) + max(a, 0), color=C_EXEC, edgecolor="white", lw=0.3)
    off = 0.0
    for v in (d, a):
        if v < -1e-6:
            ax.barh(y, v, left=off, color=C_NEG, edgecolor="#222222", lw=0.4, hatch="xxxx")
            off += v

ax.set_yticks(list(ys))
ax.set_yticklabels([r[0] for r in rows], fontsize=5.2)
ax.tick_params(axis="y", length=0, pad=1.5)
ax.invert_yaxis()
ax.axvline(0, color="#333333", lw=0.6)
ax.set_xlabel("Shapley 贡献分（E2E，三项指标等权）", fontsize=6.2, labelpad=2)
ax.tick_params(axis="x", labelsize=5.5, length=2, pad=1.5, direction="out")
ax.set_xlim(-0.10, 0.80)

# legend: horizontal, above the axes, frameless
ax.legend(handles=[Patch(facecolor=C_EXEC, label="$\\varphi_{\\mathrm{EXEC}}$"),
                   Patch(facecolor=C_ALLOC, hatch="\\\\", label="$\\varphi_{\\mathrm{ALLOC}}$"),
                   Patch(facecolor=C_DEC, edgecolor="#555555", hatch="////", label="$\\varphi_{\\mathrm{DEC}}$"),
                   Patch(facecolor=C_NEG, edgecolor="#222222", hatch="xxxx", label="负贡献")],
          loc="lower left", bbox_to_anchor=(0.0, 1.005), ncol=4,
          fontsize=5.4, frameon=False, handlelength=1.1, handleheight=0.85,
          columnspacing=1.1, handletextpad=0.4, borderpad=0.0)

ax.grid(axis="x", color="#DDDDDD", lw=0.35)
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_linewidth(0.6)

fig.savefig(os.path.join(OUT, "fig3_phi_dist_v4_bw.png"), dpi=300)
plt.close(fig)
print("saved fig3_phi_dist_v4")
