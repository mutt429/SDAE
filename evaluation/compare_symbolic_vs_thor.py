# -*- coding: utf-8 -*-
"""Symbolic vs physical execution comparison (SDAE paper revision, Tab. draft).

Merges:
  - symbolic metrics: evaluation/results/results.json -> l0_l1[key].L0_symbolic
  - physical metrics: evaluation/results/thor_*.json  -> results[i]

Output: per-task comparison table + aggregate divergence summary.
Usage: python evaluation/compare_symbolic_vs_thor.py [thor_json]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "evaluation"

thor_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    EVAL / "results" / "thor_validation.json"

sym = json.loads((EVAL / "results" / "results.json").read_text(encoding="utf-8"))
thor = json.loads(thor_path.read_text(encoding="utf-8"))

rows = []
for rec in thor["results"]:
    k = rec["task"]
    s = sym["l0_l1"][k]["L0_symbolic"]
    p_ok = rec.get("GCR") is not None
    row = {
        "task": k,
        "sym_GCR": s["GCR"], "sym_RU": s["RU"], "sym_Exe": s["Exe"],
        "sym_E2E": s["E2E"],
        "phys_GCR": rec.get("GCR"), "phys_RU": rec.get("RU"),
        "phys_Exe": rec.get("Exec"), "phys_E2E": None,
        "status": rec["status"], "dur_s": rec["duration_s"],
        "nav_fail": rec.get("nav_failures", 0),
        "nav_switches": rec.get("nav_stall_switches", 0),
        "action_errors": rec.get("action_errors", 0),
    }
    if p_ok:
        row["phys_E2E"] = round((rec["GCR"] + rec["RU"] + rec["Exec"]) / 3, 3)
    rows.append(row)

hdr = (f"{'task':10s} {'symGCR':>7s} {'physGCR':>8s} {'symExe':>7s} "
       f"{'physExe':>8s} {'symRU':>6s} {'physRU':>7s} {'symE2E':>7s} "
       f"{'physE2E':>8s} {'navfail':>8s} {'switch':>7s} {'status':>10s}")
print(hdr)
print("-" * len(hdr))
for r in rows:
    fmt = lambda v, w: (f"{v:.2f}".rjust(w) if isinstance(v, (int, float)) else "-".rjust(w))
    print(f"{r['task']:10s} {fmt(r['sym_GCR'],7)} {fmt(r['phys_GCR'],8)} "
          f"{fmt(r['sym_Exe'],7)} {fmt(r['phys_Exe'],8)} {fmt(r['sym_RU'],6)} "
          f"{fmt(r['phys_RU'],7)} {fmt(r['sym_E2E'],7)} {fmt(r['phys_E2E'],8)} "
          f"{r['nav_fail']!s:>8s} {r['nav_switches']!s:>7s} {r['status']:>10s}")

ok = [r for r in rows if r["phys_GCR"] is not None]
if ok:
    n = len(ok)
    print(f"\n汇总（{n} 个有物理指标的任务）:")
    print(f"  GCR 分歧: 符号={sum(1 for r in ok if r['sym_GCR']==1)}/{n} 满分, "
          f"物理={sum(1 for r in ok if r['phys_GCR']==1)}/{n} 满分")
    print(f"  Exe  分歧: 符号均值={sum(r['sym_Exe'] for r in ok)/n:.3f}, "
          f"物理均值={sum(r['phys_Exe'] for r in ok)/n:.3f}")
    print(f"  E2E 分歧: 符号均值={sum(r['sym_E2E'] for r in ok)/n:.3f}, "
          f"物理均值={sum(r['phys_E2E'] for r in ok)/n:.3f}")
    print(f"  导航失败总计: {sum(r['nav_fail'] for r in ok)} 次, "
          f"换点重试总计: {sum(r['nav_switches'] for r in ok)} 次")

out = EVAL / "results" / "thor_vs_symbolic.json"
out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nsaved -> {out}")
