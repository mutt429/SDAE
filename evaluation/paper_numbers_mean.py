# -*- coding: utf-8 -*-
"""All paper-facing numbers for the three-round mean protocol.

Sources: physical_harmonised_v2/s1/s2.json (per-round harmonised v-tables and
phi). Outputs evaluation/results/paper_numbers_mean.txt with:
  表7  mean v-table (8 combos, E2E/GCR/RU/Exe)
  表8  phi summary (mean + per-round range, counts)
  2.4.2 statistics (SR, GCR bins, score composition)
  表11 leave-one-task-out phi mean ranges (mean protocol)
  表A1 per-task mean rows + set means
  plan-text identity counts (corrected s0 = newest dir before 12-03)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
from run_eval import dataset_task_list  # noqa

RES = ROOT / "evaluation/results"
KEYS = ["none", "DEC", "ALLOC", "EXEC", "ALLOC+DEC", "DEC+EXEC",
        "ALLOC+EXEC", "ALLOC+DEC+EXEC"]
NAME = ["DEC", "ALLOC", "EXEC"]
EPS = 1e-6

H = {}
H["s0"] = json.loads((ROOT / "paper/tmp_chunks/physical_harmonised_v2.json").read_text(encoding="utf-8"))
H["s1"] = json.loads((RES / "physical_harmonised_s1.json").read_text(encoding="utf-8"))
H["s2"] = json.loads((RES / "physical_harmonised_s2.json").read_text(encoding="utf-8"))
TAGS = ("s0", "s1", "s2")
tasks = sorted(set(H["s0"]) & set(H["s1"]) & set(H["s2"]))
n = len(tasks)
mean_json = json.loads((RES / "physical_harmonised_mean.json").read_text(encoding="utf-8"))
M = {t: {"v": {k: mean_json[t]["v"][k] for k in KEYS},
         "phi": mean_json[t]["phi"]} for t in tasks}


def mean(xs):
    return sum(xs) / len(xs)


out = []
# ---------- 表7 mean v-table ----------
out.append(f"=== 表7 mean v-table ({n} tasks, 3-round per-task mean) ===")
out.append("combo | exec | E2E | GCR | RU | Exe")
for k in KEYS:
    i = ["E2E", "GCR", "RU", "Exe"].index("E2E") if False else 3
    e2e = mean([M[t]["v"][k][3] for t in tasks])
    gcr = mean([M[t]["v"][k][0] for t in tasks])
    ru = mean([M[t]["v"][k][1] for t in tasks])
    exe = mean([M[t]["v"][k][2] for t in tasks])
    who = "物理执行" if k in ("none", "DEC", "ALLOC", "ALLOC+DEC") else "意图结算"
    out.append(f"v({k or '∅'}) | {who} | {e2e:.3f} | {gcr:.3f} | {ru:.3f} | {exe:.3f}")

# ---------- 表8 phi summary ----------
out.append("")
out.append("=== 表8 phi summary ===")
phi_mean = {s: mean([M[t]["phi"][s] for t in tasks]) for s in NAME}
gap = [M[t]["v"]["ALLOC+DEC+EXEC"][3] - M[t]["v"]["none"][3] for t in tasks]
tot = mean(gap)
for s in NAME:
    xs = [M[t]["phi"][s] for t in tasks]
    per_round = [mean([H[g][t]["phi"][s] for t in tasks]) for g in TAGS]
    out.append(f"phi_{s}: mean {mean(xs):+.4f} (rounds "
               + "/".join(f"{v:+.3f}" for v in per_round)
               + f") pos {sum(1 for x in xs if x > EPS)} neg {sum(1 for x in xs if x < -EPS)} "
               f"zero {sum(1 for x in xs if abs(x) <= EPS)} min {min(xs):+.3f} max {max(xs):+.3f}")
out.append(f"total gap: {tot:+.4f} (rounds "
           + "/".join(f"{mean([H[g][t]['v']['ALLOC+DEC+EXEC'][3] - H[g][t]['v']['none'][3] for t in tasks]):+.3f}" for g in TAGS) + ")")
out.append(f"EXEC share: {phi_mean['EXEC'] / tot:.3f}")
strict = sum(1 for t in tasks if M[t]["phi"]["EXEC"] > max(M[t]["phi"][s] for s in NAME if s != "EXEC") + EPS)
tied = sum(1 for t in tasks if M[t]["phi"]["EXEC"] >= max(M[t]["phi"].values()) - EPS)
out.append(f"EXEC strict max {strict}/{n}; tied-or-strict {tied}/{n}")
out.append(f"gap<0 tasks: {[(t, round(g, 3)) for t, g in zip(tasks, gap) if g < -EPS]}")
out.append(f"gap median {sorted(gap)[n // 2]:.3f}, max {max(gap):.3f}")
types = {}
for t in tasks:
    bset = tuple(s for s in NAME if M[t]["phi"][s] > EPS)
    types["+".join(bset) if bset else "none"] = types.get("+".join(bset) if bset else "none", 0) + 1
out.append(f"positive-set types: {types}")
out.append("planning pos but EXEC not: " + str([t for t in tasks if M[t]["phi"]["EXEC"] <= EPS and (M[t]["phi"]["ALLOC"] > EPS or M[t]["phi"]["DEC"] > EPS)]))
out.append("neg DEC: " + str([(t, round(M[t]["phi"]["DEC"], 3)) for t in tasks if M[t]["phi"]["DEC"] < -EPS]))
out.append("neg ALLOC: " + str([(t, round(M[t]["phi"]["ALLOC"], 3)) for t in tasks if M[t]["phi"]["ALLOC"] < -EPS]))
out.append("neg EXEC: " + str([(t, round(M[t]["phi"]["EXEC"], 3)) for t in tasks if M[t]["phi"]["EXEC"] < -EPS]))
out.append("top EXEC: " + str(sorted([(t, round(M[t]["phi"]["EXEC"], 3)) for t in tasks], key=lambda x: -x[1])[:8]))

# ---------- 2.4.2 statistics ----------
out.append("")
out.append("=== 2.4.2 baseline stats (per-task mean) ===")
g = [M[t]["v"]["none"][0] for t in tasks]
full = [t for t in tasks if abs(M[t]["v"]["none"][0] - 1) < EPS]
zero = [t for t in tasks if abs(M[t]["v"]["none"][0]) < EPS]
part = [t for t in tasks if 0 < M[t]["v"]["none"][0] < 1]
out.append(f"GCR =1: {len(full)} {full}")
out.append(f"GCR partial ({len(part)}): {[(t, round(M[t]['v']['none'][0], 3)) for t in part]}")
out.append(f"GCR =0: {len(zero)} {zero}")
sr_all = [t for t in tasks
          if all(H[g_][t]["v"]["none"][0] == 1.0 and H[g_][t]["v"]["none"][1] == 1.0 for g_ in TAGS)]
sr_any = [t for t in tasks
          if any(H[g_][t]["v"]["none"][0] == 1.0 and H[g_][t]["v"]["none"][1] == 1.0 for g_ in TAGS)]
sr_mean = mean([mean([1.0 if (H[g_][t]["v"]["none"][0] == 1.0 and H[g_][t]["v"]["none"][1] == 1.0) else 0.0 for g_ in TAGS]) for t in tasks])
out.append(f"SR: mean {sr_mean:.3f}; all-3-round solved {len(sr_all)} {sr_all}; any-round {len(sr_any)} {sr_any}")
ru1 = [t for t in tasks if abs(M[t]["v"]["none"][1] - 1) < EPS]
out.append(f"RU=1: {len(ru1)}; RU<1: {[(t, round(M[t]['v']['none'][1], 3)) for t in tasks if M[t]['v']['none'][1] < 1 - EPS]}")
exe1 = [t for t in tasks if abs(M[t]["v"]["none"][2] - 1) < EPS]
out.append(f"Exe=1: {len(exe1)}; Exe<1: {[(t, round(M[t]['v']['none'][2], 3)) for t in tasks if M[t]['v']['none'][2] < 1 - EPS]}")
e2e_full = [t for t in tasks if abs(M[t]["v"]["none"][3] - 1) < EPS]
out.append(f"E2E=1 (mean): {e2e_full}")

# settled real (intent) comparison
mv = mean([M[t]["v"]["EXEC"][3] - M[t]["v"]["none"][3] for t in tasks])
out.append(f"mean v(EXEC)-v(∅) = {mv:+.4f}")
out.append(f"GCR settled mean {mean([M[t]['v']['EXEC'][0] for t in tasks]):.3f} vs physical {mean(g):.3f}")
out.append(f"Exe settled mean {mean([M[t]['v']['EXEC'][2] for t in tasks]):.3f} vs physical {mean([M[t]['v']['none'][2] for t in tasks]):.3f}")
out.append(f"tasks whose real plan settles to E2E=1 (mean): {sum(1 for t in tasks if abs(M[t]['v']['EXEC'][3] - 1) < EPS)}")

# ---------- 表11 leave-one-task-out ----------
out.append("")
out.append("=== 表11 leave-one-out (mean protocol) ===")
for s in NAME:
    ems = [mean([M[x]["phi"][s] for x in tasks if x != t]) for t in tasks]
    out.append(f"phi_{s} LTO range: {min(ems):+.4f} .. {max(ems):+.4f}")
alts = {"equal": (1 / 3, 1 / 3, 1 / 3), "GCR-heavy": (0.5, 0.25, 0.25),
        "RU-heavy": (0.25, 0.5, 0.25), "Exe-heavy": (0.25, 0.25, 0.5)}
for wname, w in alts.items():
    am = {s: 0.0 for s in NAME}
    agree = 0
    execmax = 0
    for t in tasks:
        # re-weight phi from mean v cells
        vsub = {}
        for k in KEYS:
            sub = () if k == "none" else tuple(sorted(x for x in k.split("+") if x))
            g_, ru_, e_, _ = M[t]["v"][k]
            vsub[sub] = w[0] * g_ + w[1] * ru_ + w[2] * e_
        from sdae_core import shapley_values
        p = shapley_values(NAME, vsub)
        for s in NAME:
            am[s] += p[s]
        if {s for s in NAME if p[s] > EPS} == {s for s in NAME if M[t]["phi"][s] > EPS}:
            agree += 1
        if p["EXEC"] >= max(p.values()) - EPS:
            execmax += 1
    out.append(f"{wname}: phi_mean=" + str({s: round(am[s] / n, 4) for s in NAME}) + f" | set-agreement {agree}/{n} | EXEC max {execmax}/{n}")

# ---------- 表A1 ----------
out.append("")
out.append("=== 表A1 per-task mean rows ===")
out.append("task | real(G,R,E,E2E) | phi D/A/E | gap")
for t in tasks:
    h = M[t]
    out.append(f"{t} | " + " ".join(f"{x:.3f}" for x in h["v"]["none"]) +
               " | " + " ".join(f"{h['phi'][s]:+.3f}" for s in NAME) +
               f" | {h['v']['ALLOC+DEC+EXEC'][3] - h['v']['none'][3]:+.3f}")
out.append("SET MEAN | " + " ".join(f"{mean([M[t]['v']['none'][i] for t in tasks]):.3f}" for i in range(4)) +
           " | " + " ".join(f"{mean([M[t]['phi'][s] for t in tasks]):+.3f}" for s in NAME) +
           f" | {tot:+.3f}")

# ---------- plan text (corrected s0) ----------
out.append("")
out.append("=== plan text identity (s0 = newest pre-12-03) ===")
def norm(code):
    lines = [l.split("#")[0].rstrip() for l in code.splitlines()]
    return "\n".join(l for l in lines if l.strip())


ds = dataset_task_list()
def dir_for(t, mode):
    name = "_".join(ds[t]["task"].split(" "))
    dirs = sorted([d for d in (ROOT / "logs").iterdir()
                   if d.is_dir() and d.name.startswith(name + "_plans")],
                  key=lambda d: d.name.split("_plans_")[-1])
    if mode == "s0":
        old = [d for d in dirs if d.name.split("_plans_")[-1] < "12-03-2026"]
        return old[-1] if old else None
    dd = [d for d in dirs if d.name.split("_plans_")[-1][:10] ==
          {"s1": "12-03-2026", "s2": "12-04-2026"}[mode]]
    return dd[-1] if dd else None


ident = {}
for a in ("s0", "s1", "s2"):
    for b in ("s0", "s1", "s2"):
        if a < b:
            same = diff = 0
            for t in tasks:
                da, db = dir_for(t, a), dir_for(t, b)
                if not (da and db):
                    continue
                ta = norm((da / "code_plan.py").read_text(encoding="utf-8"))
                tb = norm((db / "code_plan.py").read_text(encoding="utf-8"))
                if ta == tb:
                    same += 1
                else:
                    diff += 1
            ident[f"{a}-{b}"] = (same, diff)
out.append(f"identical (same, diff): {ident}")
text = "\n".join(out)
print(text)
(RES / "paper_numbers_mean.txt").write_text(text, encoding="utf-8")
print("\nsaved -> evaluation/results/paper_numbers_mean.txt")
