# -*- coding: utf-8 -*-
"""Figures for the physical-execution revision, drawn at final print size.

The paper body is two-column (column width 3.27 in). Figure 1 keeps the frame of the
original (3.27 x 5.28 in), figure 2 the frame of the original (3.115 x 3.98 in, panels
stacked), figure 3 is new (3.27 x 4.3 in). All font sizes are final print sizes.
Run with: py -3 make_figures_phys_v2.py
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Patch, Rectangle

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["hatch.linewidth"] = 0.4
OUT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(OUT, "..", ".."))

C_MAIN = "#2C5F8A"
C_BAND = "#DCE9F5"
C_ORACLE = "#F2B279"
C_REAL = "#9CBFDF"
C_GATE = "#E8E8E8"


def save(fig, name):
    fig.savefig(os.path.join(OUT, f"{name}.png"), dpi=300)
    plt.close(fig)
    print("saved", name)


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fc, ec="#333333", fs=6, dashed=False, lw=0.7, tc="#1a1a1a", weight="normal", ls=1.3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.04", fc=fc, ec=ec,
                                linestyle=(0, (2.5, 1.5)) if dashed else "-", lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, weight=weight, linespacing=ls)


def arrow(ax, x1, y1, x2, y2, dashed=False, color="#333333", lw=0.8, ms=6):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw,
                                 linestyle=(0, (2.5, 1.5)) if dashed else "-", shrinkA=0, shrinkB=0))


def band(ax, x, y, w, h, title):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05", fc=C_BAND, ec=C_MAIN, lw=0.9))
    ax.text(x + 0.08, y + h - 0.1, title, ha="left", va="center", fontsize=7, weight="bold", color=C_MAIN)


def fig1():
    W, H = 3.27, 5.28
    fig, ax = canvas(W, H)
    x0, bw = 0.1, W - 0.2
    box(ax, 0.95, 4.80, 1.37, 0.36, "任务集 T ＋ 金标准标注 L", "#FFFFFF", C_MAIN, 6.8, weight="bold")
    arrow(ax, W / 2, 4.79, W / 2, 4.56)
    # L(-1)
    band(ax, x0, 3.66, bw, 0.88, "L(-1) 预检闸门（检验测评基础设施自身）")
    box(ax, 0.14, 3.74, 1.14, 0.44, "G1 金标准参照计划\n意图结算达成全部目标", C_GATE, "#666666", 5.8)
    box(ax, 1.36, 3.74, 1.14, 0.44, "G2 任务可解性\n（技能覆盖）", C_GATE, "#666666", 5.8)
    arrow(ax, 2.54, 3.96, 2.70, 3.96, color="#8a4b08")
    ax.text(2.93, 3.96, "剔除技能库\n内不可解\n任务", fontsize=5, ha="center", va="center", color="#8a4b08", linespacing=1.25)
    arrow(ax, W / 2, 3.65, W / 2, 3.47)
    ax.text(W / 2 + 0.06, 3.56, "通过闸门的任务集", fontsize=5.5, color="#8a4b08", va="center")
    # L0
    band(ax, x0, 2.72, bw, 0.74, "L0 端到端基线（真实三阶段输出整体计分）")
    ax.text(x0 + 0.1, 3.0, "真实计划在仿真器中物理执行并计分\n→ 端到端得分（基线值 $v(\\varnothing)$）", fontsize=6.2, va="center", linespacing=1.45)
    arrow(ax, W / 2, 2.71, W / 2, 2.53)
    # L1
    band(ax, x0, 1.55, bw, 0.97, "L1 隔离测评（单阶段真实输出）")
    ax.text(x0 + 0.1, 1.93, "契约检查（9 条阶段不变量，硬 / 软）\n分配最优性对比（实际批次 vs 最优批次）\n→ 单阶段缺陷清单", fontsize=6.2, va="center", linespacing=1.45)
    arrow(ax, W / 2, 1.54, W / 2, 1.36)
    # L2
    band(ax, x0, 0.56, bw, 0.79, "L2 反事实归因（阶段间贡献结构）")
    ax.text(x0 + 0.1, 0.84, "8 种替换组合（各阶段取真实输出或参照程序）\n→ Shapley 贡献分 $\\varphi_{\\mathrm{DEC}}$ / $\\varphi_{\\mathrm{ALLOC}}$ / $\\varphi_{\\mathrm{EXEC}}$",
            fontsize=6.2, va="center", linespacing=1.45)
    arrow(ax, W / 2, 0.55, W / 2, 0.42)
    # reliability
    ax.add_patch(FancyBboxPatch((x0, 0.04), bw, 0.37, boxstyle="round,pad=0,rounding_size=0.05", fc="#FBF3E3", ec="#B07818", lw=0.9))
    ax.text(x0 + 0.08, 0.30, "可信度检验（支撑 L0–L2 全部结论）", fontsize=6.6, weight="bold", color="#8a4b08", va="center")
    ax.text(x0 + 0.08, 0.13, "① 指标权重敏感性　② LLM 采样稳定性　③ 缺陷注入正确性", fontsize=5.8, color="#5a3a10", va="center")
    save(fig, "fig1_protocol_v3")


def fig2():
    W, H = 3.115, 3.98
    fig, ax = canvas(W, H)
    ax.text(W / 2, 3.83, "(a) 反事实替换：仅替换被测阶段，其余保留真实输出", ha="center", va="center", fontsize=6.8, weight="bold")
    # legend
    ax.add_patch(Rectangle((0.2, 3.55), 0.12, 0.09, fc=C_REAL, ec=C_MAIN, lw=0.6))
    ax.text(0.36, 3.595, "真实输出", fontsize=5.6, va="center")
    ax.add_patch(Rectangle((1.15, 3.55), 0.12, 0.09, fc="#FDEBD7", ec=C_ORACLE, lw=0.6, linestyle=(0, (2.5, 1.5))))
    ax.text(1.31, 3.595, "参照程序", fontsize=5.6, va="center")
    ax.text(2.05, 3.595, "（本例 S = {ALLOC}）", fontsize=5.6, va="center", color="#555555")
    stages = [("任务分解\nDEC", 0.58), ("任务分配\nALLOC", 1.56), ("动作执行\nEXEC", 2.54)]
    oracles = ["金标准分解", "程序化分配", "意图结算"]
    for (name, x), o in zip(stages, oracles):
        box(ax, x - 0.43, 3.12, 0.86, 0.26, o, "#FDEBD7", C_ORACLE, 5.6, dashed=True, lw=0.6)
    for i, (name, x) in enumerate(stages):
        active = (i == 1)
        box(ax, x - 0.43, 2.36, 0.86, 0.46, name, C_REAL, C_MAIN, 6.2)
        arrow(ax, x, 3.11, x, 2.84, dashed=not active, color=C_ORACLE if active else "#AAAAAA", lw=1.1 if active else 0.6, ms=6)
        ax.text(x + 0.04, 2.98, "替换" if active else "保留", fontsize=5.2, color="#B05E0E" if active else "#888888", va="center")
    arrow(ax, 1.02, 2.59, 1.12, 2.59, ms=5)
    arrow(ax, 2.00, 2.59, 2.10, 2.59, ms=5)
    ax.text(0.1, 2.27, "S：子任务集合　P：可执行计划", fontsize=5, va="top", color="#555555")
    arrow(ax, 2.54, 2.35, 2.54, 2.08)
    box(ax, 0.1, 1.66, W - 0.2, 0.41, "EXEC 未替换：计划在仿真器中物理执行\nEXEC 已替换：按计划意图直接结算动作效果 → 得分 $v(S)$", "#FFFFFF", C_MAIN, 5.5, lw=0.7, ls=1.35)
    ax.text(W / 2, 1.52, "组合 S 取 {DEC, ALLOC, EXEC} 的子集，共 8 种，逐一计分得特征函数 $v(·)$", ha="center", va="center", fontsize=5.6)

    ax.text(W / 2, 1.33, "(b) Shapley 值：边际贡献在全部加入顺序上取平均", ha="center", va="center", fontsize=6.8, weight="bold")
    ax.text(W / 2, 1.15, "以一种顺序为例（共 3! = 6 种）", ha="center", va="center", fontsize=5.6, color="#333333")
    chain = [("全部真实\n$v$(不替换)", 0.08), ("已替换 DEC\n$v$({DEC})", 0.83), ("已替换\nDEC+ALLOC\n$v$({D, A})", 1.58), ("全部替换\n$v$(全)", 2.33)]
    for text, x in chain:
        fs = 4.9 if text.count("\n") == 2 else 5.2
        box(ax, x, 0.53, 0.66, 0.46, text, "#FFFFFF", "#666666", fs, lw=0.6, ls=1.3)
    for (x1, x2), g in zip([(0.74, 0.83), (1.49, 1.58), (2.24, 2.33)], ["$g_1$", "$g_2$", "$g_3$"]):
        arrow(ax, x1, 0.76, x2, 0.76, color="#B07818", lw=0.9, ms=5)
        ax.text((x1 + x2) / 2, 0.86, g, fontsize=5.6, ha="center", color="#8a4b08")
    ax.text(W / 2, 0.40, "该顺序下三个阶段的边际贡献为 $g_1$、$g_2$、$g_3$", ha="center", va="center", fontsize=5.6, color="#333333")
    box(ax, 0.1, 0.05, W - 0.2, 0.30, "Shapley 贡献分 $\\varphi_k$ ＝ 阶段 k 的边际贡献在全部 6 种顺序上的平均\n（$\\varphi_{\\mathrm{DEC}}+\\varphi_{\\mathrm{ALLOC}}+\\varphi_{\\mathrm{EXEC}}$ 恒等于总提升）", "#FBF3E3", "#B07818", 5.4, lw=0.7, ls=1.35)
    save(fig, "fig2_counterfactual_v3")


def fig3():
    Hh = json.load(open(os.path.join(ROOT, "evaluation/results/physical_harmonised_mean.json"), encoding="utf-8"))
    rows = []
    for t, d in Hh.items():
        p = d["phi"]
        rows.append((t, p["DEC"], p["ALLOC"], p["EXEC"]))

    def key(r):
        t, d, a, e = r
        pos = max(d, 0) + max(a, 0) + max(e, 0)
        share = max(e, 0) / pos if pos > 1e-6 else -1.0
        return (-round(share, 3), -round(e, 3), t)

    rows.sort(key=key)
    W, Hh_ = 3.27, 4.3
    fig = plt.figure(figsize=(W, Hh_))
    ax = fig.add_axes([0.235, 0.085, 0.75, 0.9])
    ys = range(len(rows))
    for y, (t, d, a, e) in zip(ys, rows):
        if d > 0:
            ax.barh(y, d, color="#8FB8DE", edgecolor="white", lw=0.3)
        if a > 0:
            ax.barh(y, a, left=max(d, 0), color="#F2B279", edgecolor="white", lw=0.3)
        if e > 0:
            ax.barh(y, e, left=max(d, 0) + max(a, 0), color="#2C5F8A", edgecolor="white", lw=0.3)
        off = 0.0
        for v in (d, a):
            if v < -1e-6:
                ax.barh(y, v, left=off, color="#D9534F", edgecolor="white", lw=0.3, hatch="////")
                off += v
    ax.set_yticks(list(ys))
    ax.set_yticklabels([r[0] for r in rows], fontsize=5.2)
    ax.tick_params(axis="y", length=0, pad=1.5)
    ax.invert_yaxis()
    ax.axvline(0, color="#333333", lw=0.6)
    ax.set_xlabel("Shapley 贡献分（E2E，三项指标等权）", fontsize=6.2, labelpad=2)
    ax.tick_params(axis="x", labelsize=5.5, length=2, pad=1.5)
    ax.legend(handles=[Patch(color="#2C5F8A", label="$\\varphi_{\\mathrm{EXEC}}$"),
                       Patch(color="#F2B279", label="$\\varphi_{\\mathrm{ALLOC}}$"),
                       Patch(color="#8FB8DE", label="$\\varphi_{\\mathrm{DEC}}$"),
                       Patch(color="#D9534F", hatch="////", label="负贡献")],
              loc="upper left", fontsize=5.4, frameon=True, handlelength=1.3, handleheight=0.8, borderpad=0.4, labelspacing=0.3)
    ax.grid(axis="x", color="#DDDDDD", lw=0.4)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_linewidth(0.6)
    save(fig, "fig3_phi_dist_v3")


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
