# -*- coding: utf-8 -*-
"""SDAE 论文插图生成脚本。

运行：python make_figures.py
输出：fig1_protocol.pdf/.png, fig2_counterfactual.pdf/.png
（图 3 FP6-T3 格图已撤下，函数保留但不再调用）
图 1-2 为方法级示意图，不含具体实验数值与案例细节；
如需恢复图 3，其数值来源为 evaluation/results/results.json（Shapley 段，已人工核对）
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import matplotlib.colors as mcolors
import os

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = os.path.dirname(os.path.abspath(__file__))

C_MAIN = "#2C5F8A"      # 主色（深蓝）
C_BAND = "#DCE9F5"      # 层带底色（浅蓝）
C_ORACLE = "#F2B279"    # 参照程序（橙）
C_REAL = "#9CBFDF"      # 真实输出（中蓝）
C_GATE = "#E8E8E8"      # 闸门chip（灰）
C_LOW = "#D9534F"       # 低分（红）
C_HIGH = "#3F9E5F"      # 高分（绿）


def box(ax, x, y, w, h, text, fc, ec="#333333", fs=9, dashed=False, lw=1.0, tc="#1a1a1a", weight="normal"):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                       fc=fc, ec=ec, linestyle="--" if dashed else "-", lw=lw)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, weight=weight, linespacing=1.35)
    return p


def arrow(ax, x1, y1, x2, y2, dashed=False, color="#333333", lw=1.2, ms=14):
    a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=ms,
                        color=color, lw=lw, linestyle="--" if dashed else "-",
                        shrinkA=2, shrinkB=2)
    ax.add_patch(a)


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"saved {name}.pdf/.png")


# ---------------------------------------------------------------- 图 1 四层协议
def fig1():
    fig, ax = plt.subplots(figsize=(9.2, 7.6))
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 10)
    ax.axis("off")

    box(ax, 2.8, 8.9, 4.4, 0.85, "任务集 T ＋ 金标准标注 L", "#FFFFFF", C_MAIN, 10.5, weight="bold")
    arrow(ax, 5.0, 8.88, 5.0, 8.37)

    box(ax, 0.4, 7.0, 9.2, 1.35, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 7.98, "L(-1) 预检闸门（检验测评基础设施自身）", fontsize=10, weight="bold", color=C_MAIN)
    box(ax, 1.3, 7.12, 3.5, 0.62, "G1 金标准计划\n可执行性", C_GATE, "#666666", 8.5)
    box(ax, 5.3, 7.12, 3.5, 0.62, "G2 任务可解性\n（技能覆盖）", C_GATE, "#666666", 8.5)
    arrow(ax, 9.6, 7.67, 10.05, 7.67)
    ax.text(10.5, 7.72, "剔除技能库内\n不可解任务", fontsize=7.5, ha="center", va="top", color="#8a4b08")

    arrow(ax, 5.0, 6.98, 5.0, 6.42)
    ax.text(5.18, 6.70, "通过闸门的任务集", fontsize=9, color="#8a4b08", va="center")

    box(ax, 0.4, 5.25, 9.2, 1.15, "", C_BAND, C_MAIN, lw=1.4)
    ax.text(0.7, 6.05, "L0 端到端基线（真实三阶段输出整体计分）", fontsize=10, weight="bold", color=C_MAIN)
    ax.text(0.8, 5.42, "以统一执行语义对完整计划计分  →  端到端得分（基线值）", fontsize=9)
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
    ax.text(0.7, 0.93, "S7 可信度检验（支撑 L0–L2 全部结论）", fontsize=10, weight="bold", color="#8a4b08")
    ax.text(0.8, 0.33, "① 缺陷注入元验证：归因机制是否正确　② 重复采样稳定性：结论是否依赖单次生成", fontsize=9, color="#5a3a10")

    save(fig, "fig1_protocol")


# ------------------------------------------- 图 2 反事实替换机制与 Shapley 平均
def fig2():
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.8))
    axa, axb = axes

    # ---- (a) 反事实替换机制
    axa.set_xlim(0, 10)
    axa.set_ylim(0, 8)
    axa.axis("off")
    axa.text(5, 7.55, "(a) 反事实替换：仅替换被测阶段，其余保留真实输出", ha="center", fontsize=10.5, weight="bold")

    axa.add_patch(plt.Rectangle((0.15, 6.95), 0.45, 0.3, fc=C_REAL, ec=C_MAIN, lw=1.0))
    axa.text(0.72, 7.10, "真实输出", fontsize=8.5, va="center")
    axa.add_patch(plt.Rectangle((0.15, 6.45), 0.45, 0.3, fc="#FDEBD7", ec=C_ORACLE, lw=1.0, linestyle="--"))
    axa.text(0.72, 6.60, "参照程序", fontsize=8.5, va="center")

    stages = [("任务分解\nDEC", 2.5), ("任务分配\nALLOC", 5.2), ("动作执行\nEXEC", 7.9)]
    oracles = ["金标准分解", "最优分配", "无故障执行"]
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
    box(axa, 4.0, 0.95, 5.9, 0.95, "以统一执行语义计分 → v(S) ＝ 端到端得分\n（本例 S = {ALLOC}）", "#FFFFFF", C_MAIN, 8.5)
    axa.text(4.9, 0.42, "组合 S 取 {DEC, ALLOC, EXEC} 的子集，共 8 种，逐一计分得特征函数 v(·)", fontsize=9, ha="center")

    # ---- (b) Shapley：单条顺序示例 + 平均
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

    save(fig, "fig2_counterfactual")


# ------------------------------------------------- 图 3 FP6-T3 八组合格（Hasse 图）
def fig3():
    fig, ax = plt.subplots(figsize=(8.0, 6.4))
    ax.set_xlim(-0.85, 3.9)
    ax.set_ylim(-0.75, 4.4)
    ax.axis("off")

    v = {
        ("empty",): 0.583, ("D",): 1.000, ("A",): 1.000, ("E",): 0.583,
        ("D", "A"): 1.000, ("D", "E"): 1.000, ("A", "E"): 1.000,
        ("D", "A", "E"): 1.000,
    }
    label_map = {
        ("empty",): "不替换\n0.583", ("D",): "DEC\n1.000", ("A",): "ALLOC\n1.000", ("E",): "EXEC\n0.583",
        ("D", "A"): "DEC+ALLOC\n1.000", ("D", "E"): "DEC+EXEC\n1.000", ("A", "E"): "ALLOC+EXEC\n1.000",
        ("D", "A", "E"): "全部替换\n1.000",
    }
    pos = {
        ("empty",): (1.0, 0.0),
        ("D",): (0.0, 1.25), ("A",): (1.0, 1.25), ("E",): (2.0, 1.25),
        ("D", "A"): (0.5, 2.5), ("A", "E"): (1.5, 2.5), ("D", "E"): (2.9, 2.5),
        ("D", "A", "E"): (1.0, 3.75),
    }

    cmap = mcolors.LinearSegmentedColormap.from_list("rg", [C_LOW, "#F0C04A", C_HIGH])
    norm = plt.Normalize(0.5, 1.0)

    keys = list(v.keys())
    for a in keys:
        for b in keys:
            if len(b) == len(a) + 1 and set(a) < set(b):
                x1, y1 = pos[a]
                x2, y2 = pos[b]
                ax.plot([x1, x2], [y1, y2], color="#BBBBBB", lw=1.0, zorder=1)

    for s, (x, y) in pos.items():
        color = cmap(norm(v[s]))
        circ = plt.Circle((x, y), 0.52, fc=color, ec="#333333", lw=1.1, zorder=2)
        ax.add_patch(circ)
        ax.text(x, y, label_map[s], ha="center", va="center", fontsize=7.2,
                color="white" if v[s] < 0.75 else "#1a1a1a", weight="bold", zorder=3)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = plt.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("v(S)（E2E）", fontsize=9)
    cb.ax.tick_params(labelsize=8)

    ax.annotate("单独替换 DEC 或\n单独替换 ALLOC\n即恢复满分\n（冗余型交互）",
                xy=(0.02, 0.85), xytext=(-0.8, 0.15), fontsize=9, color="#8a4b08",
                arrowprops=dict(arrowstyle="->", color="#B07818", lw=1.2))
    ax.text(1.0, 4.2, "FP6-T3：8 种替换组合的特征函数值", ha="center", fontsize=11.5, weight="bold")
    ax.text(1.0, -0.62, "Shapley 贡献分：φ_DEC = +0.209，φ_ALLOC = +0.209，φ_EXEC = 0（总和 0.417 = 全替换得分 − 不替换得分）",
            ha="center", fontsize=9.5, color="#333333")
    ax.set_aspect("equal")
    save(fig, "fig3_fp6t3_lattice")


if __name__ == "__main__":
    fig1()
    fig2()
    # fig3 已撤下（具体实验细节，与正文表 7 重复）；如需恢复，取消下行注释
    # fig3()
