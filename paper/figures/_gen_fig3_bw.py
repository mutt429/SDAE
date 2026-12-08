# -*- coding: utf-8 -*-
"""Generate make_fig3_v4_bw.py from make_fig3_v4.py (grayscale palette)."""
src = open("make_fig3_v4.py", encoding="utf-8").read()

repl = [
    ('C_EXEC = "#0072B2"   # blue', 'C_EXEC = "#3D3D3D"   # dark gray'),
    ('C_ALLOC = "#E69F00"  # amber', 'C_ALLOC = "#C4C4C4"  # light gray'),
    ('C_DEC = "#009E73"    # bluish green', 'C_DEC = "#FFFFFF"    # white + hatch'),
    ('C_NEG = "#D55E00"    # vermillion', 'C_NEG = "#EAEAEA"    # light gray + dense hatch'),
    ('        ax.barh(y, d, color=C_DEC, edgecolor="white", lw=0.3)',
     '        ax.barh(y, d, color=C_DEC, edgecolor="#555555", lw=0.4, hatch="////")'),
    ('        ax.barh(y, a, left=max(d, 0), color=C_ALLOC, edgecolor="white", lw=0.3)',
     '        ax.barh(y, a, left=max(d, 0), color=C_ALLOC, edgecolor="white", lw=0.3, hatch="\\\\\\\\")'),
    ('            ax.barh(y, v, left=off, color=C_NEG, edgecolor="white", lw=0.3, hatch="////")',
     '            ax.barh(y, v, left=off, color=C_NEG, edgecolor="#222222", lw=0.4, hatch="xxxx")'),
    ('Patch(facecolor=C_ALLOC, label=',
     'Patch(facecolor=C_ALLOC, hatch="\\\\\\\\", label='),
    ('Patch(facecolor=C_DEC, label=',
     'Patch(facecolor=C_DEC, edgecolor="#555555", hatch="////", label='),
    ('Patch(facecolor=C_NEG, hatch="////", label=',
     'Patch(facecolor=C_NEG, edgecolor="#222222", hatch="xxxx", label='),
    ('"fig3_phi_dist_v4.png"', '"fig3_phi_dist_v4_bw.png"'),
]
# drop the intentional no-match guard entry
repl = [r for r in repl if r[0] != "XXX-NO-MATCH-PLACEHOLDER"]
# 恢复上一条被占位的 DEC hatch 占位行不需要——单独处理
for a, b in repl:
    assert a in src, "MISS: " + a[:70]
    src = src.replace(a, b)
open("make_fig3_v4_bw.py", "w", encoding="utf-8").write(src)
print("fig3 bw script OK")
