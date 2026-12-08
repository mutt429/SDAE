# -*- coding: utf-8 -*-
"""Figures for the physical-execution revision of the SDAE paper.

Outputs (paper/figures): fig1_protocol_v2.png, fig2_counterfactual_v2.png,
fig3_phi_dist.png. Method figures 1-2 follow make_figures.py with updated
wording; fig3 is new (per-task Shapley contributions, 31 tasks).
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_figures import box, arrow, C_MAIN, C_BAND, C_ORACLE, C_REAL, C_GATE  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
OUT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(OUT, "..", ".."))


def save(fig, name):
    fig.savefig(os.path.join(OUT, f"{name}.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def fig1():
    fig, ax = plt.subplots(figsize=(9.2, 7.6))
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 10)
    ax.axis("off")
    box(ax, 2.8, 8.9, 4.4, 0.85, "任务集 T ＋ 金标准标注 L", "#FFFFFF", C_MAIN, 10.5, weight="bold")
    arrow(ax, 5.0, 8.88, 5.0, 8.37)
    box(ax, 0.4, 7.0, 9.2, 1.35, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 7.98, "L(-1) 预检闸门（检验测评基础设施自身）", fontsize=10, weight="bold", color=C_MAIN)
    box(ax, 1.3, 7.12, 3.5, 0.62, "G1 金标准参照计划\n意图结算达成全部目标", C_GATE, "#666666", 8.5)
    box(ax, 5.3, 7.12, 3.5, 0.62, "G2 任务可解性\n（技能覆盖）", C_GATE, "#666666", 8.5)
    arrow(ax, 9.6, 7.67, 10.05, 7.67)
    ax.text(10.5, 7.72, "剔除技能库内\n不可解任务", fontsize=7.5, ha="center", va="top", color="#8a4b08")
    arrow(ax, 5.0, 6.98, 5.0, 6.42)
    ax.text(5.18, 6.70, "通过闸门的任务集", fontsize=9, color="#8a4b08", va="center")
    box(ax, 0.4, 5.25, 9.2, 1.15, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 6.05, "L0 端到端基线（真实三阶段输出整体计分）", fontsize=10, weight="bold", color=C_MAIN)
    ax.text(0.8, 5.42, "真实计划在仿真器中物理执行并计分  →  端到端得分（基线值 $v(\\varnothing)$）", fontsize=9)
    arrow(ax, 5.0, 5.23, 5.0, 4.72)
    box(ax, 0.4, 3.55, 9.2, 1.15, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 4.35, "L1 隔离测评（单阶段真实输出）", fontsize=10, weight="bold", color=C_MAIN)
    ax.text(0.8, 3.72, "契约检查（9 条阶段不变量，硬/软） ＋ 分配最优性对比（实际批次数 vs 最优批次数）\n→ 单阶段缺陷 / 疑似缺陷清单", fontsize=9)
    arrow(ax, 5.0, 3.53, 5.0, 3.02)
    box(ax, 0.4, 1.85, 9.2, 1.15, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 2.65, "L2 反事实归因（阶段间贡献结构）", fontsize=10, weight="bold", color=C_MAIN)
    ax.text(0.8, 2.02, "8 种替换组合（每阶段在真实输出与参照程序之间选择）→ Shapley 贡献分 $\\varphi_{\\mathrm{DEC}}$ / $\\varphi_{\\mathrm{ALLOC}}$ / $\\varphi_{\\mathrm{EXEC}}$", fontsize=9)
    arrow(ax, 5.0, 1.83, 5.0, 1.22)
    box(ax, 0.4, 0.15, 9.2, 1.05, "", "#FBF3E3", "#B07818", lw=1.4)
    ax.text(0.7, 0.93, "可信度检验（支撑 L0–L2 全部结论）", fontsize=10, weight="bold", color="#8a4b08")
    ax.text(0.8, 0.33, "① 指标权重敏感性　② LLM 采样稳定性　③ 物理执行重复性", fontsize=9, color="#5a3a10")
    save(fig, "fig1_protocol_v2")


def fig2():
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.8))
    axa, axb = axes
    axa.set_xlim(0, 10)
    axa.set_ylim(-0.1, 8)
    axa.axis("off")
    axa.text(5, 7.55, "(a) 反事实替换：仅替换被测阶段，其余保留真实输出", ha="center", fontsize=10.5, weight="bold")
    axa.add_patch(plt.Rectangle((0.15, 6.95), 0.45, 0.3, fc=C_REAL, ec=C_MAIN, lw=1.0))
    axa.text(0.72, 7.10, "真实输出", fontsize=8.5, va="center")
    axa.add_patch(plt.Rectangle((0.15, 6.45), 0.45, 0.3, fc="#FDEBD7", ec=C_ORACLE, lw=1.0, linestyle="--"))
    axa.text(0.72, 6.60, "参照程序", fontsize=8.5, va="center")
    stages = [("任务分解\nDEC", 2.5), ("任务分配\nALLOC", 5.2), ("动作执行\nEXEC", 7.9)]
    oracles = ["金标准分解", "程序化分配", "意图结算"]
    for (name, x), o in zip(stages, oracles):
        box(axa, x - 1.1, 5.15, 2.2, 0.75, o, "#FDEBD7", C_ORACLE, 8.5, dashed=True)
    for name, x in stages:
        box(axa, x - 1.1, 2.6, 2.2, 1.05, name, C_REAL, C_MAIN, 9.5)
    for i, (name, x) in enumerate(stages):
        active = (i == 1)
        arrow(axa, x, 5.13, x, 3.68, dashed=not active,
              color=C_ORACLE if active else "#AAAAAA", lw=2.0 if active else 1.0)
        axa.text(x + 0.13, 4.40, "替换" if active else "保留", fontsize=8.5,
                 color="#B05E0E" if active else "#888888", va="center")
    arrow(axa, 3.62, 3.12, 4.08, 3.12)
    arrow(axa, 6.32, 3.12, 6.78, 3.12)
    axa.text(3.85, 2.32, "子任务\n集合 S", fontsize=7, ha="center", va="top", color="#555555")
    axa.text(6.55, 2.32, "可执行\n计划 P", fontsize=7, ha="center", va="top", color="#555555")
    arrow(axa, 7.9, 2.58, 7.9, 1.93)
    box(axa, 2.6, 0.62, 7.3, 1.12, "EXEC 未替换：计划在仿真器中物理执行\nEXEC 已替换：按计划意图直接结算动作效果\n→ v(S) ＝ 端到端得分（本例 S = {ALLOC}）", "#FFFFFF", C_MAIN, 8.2)
    axa.text(4.9, 0.12, "组合 S 取 {DEC, ALLOC, EXEC} 的子集，共 8 种，逐一计分得特征函数 v(·)", fontsize=9, ha="center")

    axb.set_xlim(0, 10)
    axb.set_ylim(0, 8)
    axb.axis("off")
    axb.text(5, 7.55, "(b) Shapley 值：边际贡献在全部加入顺序上取平均", ha="center", fontsize=10.5, weight="bold")
    axb.text(5, 6.85, "以其中一种顺序为例（共 3! = 6 种）：", fontsize=9.5, ha="center", color="#333333")
    chain = [("全部真实输出\nv(不替换)", 0.25), ("已替换 DEC\nv({DEC})", 2.75),
             ("已替换\nDEC+ALLOC", 5.25), ("全部替换\nv(全)", 7.75)]
    for text, x in chain:
        box(axb, x, 4.6, 2.0, 1.0, text, "#FFFFFF", "#666666", 8.5)
    steps = ["替换 DEC\n（提升 $g_1$）", "替换 ALLOC\n（提升 $g_2$）", "替换 EXEC\n（提升 $g_3$）"]
    for (x1, x2), s in zip([(2.25, 2.75), (4.75, 5.25), (7.25, 7.75)], steps):
        arrow(axb, x1, 5.1, x2, 5.1, color="#B07818", lw=1.4)
        axb.text((x1 + x2) / 2, 5.85, s, fontsize=7.5, ha="center", color="#8a4b08")
    axb.text(5, 3.85, "该顺序下三个阶段的边际贡献分别为 $g_1$、$g_2$、$g_3$",
             fontsize=9.5, ha="center", color="#333333")
    arrow(axb, 5.0, 3.55, 5.0, 2.85)
    box(axb, 0.4, 1.6, 9.2, 1.2,
        "Shapley 贡献分：$\\varphi_k$ ＝ 阶段 k 的边际贡献在全部 6 种顺序上的平均值\n（效率性：$\\varphi_{\\mathrm{DEC}}+\\varphi_{\\mathrm{ALLOC}}+\\varphi_{\\mathrm{EXEC}}$ 恒等于总差距）",
        "#FBF3E3", "#B07818", 8.5)
    save(fig, "fig2_counterfactual_v2")


def fig3():
    H = json.load(open(os.path.join(ROOT, "paper/tmp_chunks/physical_harmonised.json"), encoding="utf-8"))
    rows = []
    for t, d in H.items():
        p = d["phi"]
        rows.append((t, p["DEC"], p["ALLOC"], p["EXEC"]))
    # sort: pure-EXEC first, then ALLOC+EXEC, then tasks with DEC, then none
    def key(r):
        t, d, a, e = r
        pos = max(d, 0) + max(a, 0) + max(e, 0)
        share = max(e, 0) / pos if pos > 1e-6 else -1.0
        return (-round(share, 3), -round(e, 3), t)
    rows.sort(key=key)
    fig, ax = plt.subplots(figsize=(9.0, 7.4))
    ys = range(len(rows))
    for y, (t, d, a, e) in zip(ys, rows):
        if d > 0:
            ax.barh(y, d, color="#8FB8DE", edgecolor="white", lw=0.6)
        if a > 0:
            ax.barh(y, a, left=max(d, 0), color="#F2B279", edgecolor="white", lw=0.6)
        ex_left = max(d, 0) + max(a, 0)
        if e > 0:
            ax.barh(y, e, left=ex_left, color="#2C5F8A", edgecolor="white", lw=0.6)
        off = 0.0
        for v in (d, a):
            if v < -1e-6:
                ax.barh(y, v, left=off, color="#D9534F", edgecolor="white", lw=0.6, hatch="////")
                off += v
    ax.set_yticks(list(ys))
    ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.invert_yaxis()
    ax.axvline(0, color="#333333", lw=0.9)
    ax.set_xlabel("Shapley 贡献分（E2E，三项指标等权）", fontsize=10)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#2C5F8A", label="$\\varphi_{\\mathrm{EXEC}}$"),
                       Patch(color="#F2B279", label="$\\varphi_{\\mathrm{ALLOC}}$"),
                       Patch(color="#8FB8DE", label="$\\varphi_{\\mathrm{DEC}}$"),
                       Patch(color="#D9534F", hatch="////", label="负贡献")],
              loc="lower right", fontsize=8.5, frameon=True)
    ax.grid(axis="x", color="#DDDDDD", lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("31 个任务的 Shapley 贡献分（按执行阶段在正贡献中的占比降序排列）", fontsize=10)
    save(fig, "fig3_phi_dist")


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
