# -*- coding: utf-8 -*-
"""Final three-round (s0/s1/s2) harmonised comparison for the sampling-stability check.

s0 = physical_harmonised_v2.json (paper numbers). s1/s2 harmonised here with the
same rule: THOR-measured GCR/Exe + structural RU from each round's own sym_scores.
Reports baseline metrics, phi means, EXEC share / strict-max counts, per-task
agreement, and real-plan text identity across rounds.
Saves evaluation/results/resampling_final.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "evaluation/results"
sys.path.insert(0, str(ROOT / "evaluation"))
from sdae_core import shapley_values  # noqa
from run_eval import dataset_task_list  # noqa

NAME = ["DEC", "ALLOC", "EXEC"]
KEYS = ["none", "DEC", "ALLOC", "EXEC", "ALLOC+DEC", "DEC+EXEC",
        "ALLOC+EXEC", "ALLOC+DEC+EXEC"]
COMBO = {"none": ("real", "T"), "DEC": ("cf", "T"), "ALLOC": ("opt", "T"),
         "EXEC": ("real", "S"), "ALLOC+DEC": ("opt", "T"),
         "DEC+EXEC": ("cf", "S"), "ALLOC+EXEC": ("opt", "S"),
         "ALLOC+DEC+EXEC": ("opt", "S")}
EPS = 1e-6


def mean(xs):
    return sum(xs) / len(xs)


def harmonised(r):
    vt = {}
    for k in KEYS:
        var, sc = COMBO[k]
        c = r["v_table"][k]
        ru = r["sym_scores"][var]["RU"]
        vt[k] = (c["GCR"], ru, c["Exe"], (c["GCR"] + ru + c["Exe"]) / 3)
    return vt


def phi_of(vt):
    vsub = {}
    for k in KEYS:
        s = () if k == "none" else tuple(sorted(x for x in k.split("+") if x))
        g, ru, e, _ = vt[k]
        vsub[s] = (g + ru + e) / 3
    return shapley_values(NAME, vsub)


# ---- load rounds ----
H = {}
P = {}
h0 = json.loads((ROOT / "paper/tmp_chunks/physical_harmonised_v2.json")
                .read_text(encoding="utf-8"))
H["s0"] = {t: {k: tuple(v["v"][k]) for k in KEYS} for t, v in h0.items()}
P["s0"] = {t: v["phi"] for t, v in h0.items()}
for tag in ("s1", "s2"):
    d = json.loads((RES / f"shapley_thor_all31_{tag}.json")
                   .read_text(encoding="utf-8"))["results"]
    H[tag] = {r["task"]: harmonised(r) for r in d}
    P[tag] = {t: phi_of(H[tag][t]) for t in H[tag]}
    json.dump({t: {"v": {k: list(H[tag][t][k]) for k in KEYS},
                   "phi": P[tag][t]} for t in H[tag]},
              open(RES / f"physical_harmonised_{tag}.json", "w",
                   encoding="utf-8"), ensure_ascii=False, indent=1)

tasks = sorted(set(H["s0"]) & set(H["s1"]) & set(H["s2"]))
n = len(tasks)
TAGS = ("s0", "s1", "s2")
print(f"n = {n} tasks, rounds {TAGS}")

# ---- baseline + phi per round ----
summary = {"n_tasks": n, "rounds": {}}
for tag in TAGS:
    h, p = H[tag], P[tag]
    base = {m: round(mean([h[t]["none"][i] for t in tasks]), 4)
            for i, m in enumerate(("GCR", "RU", "Exe", "E2E"))}
    sr = [t for t in tasks if h[t]["none"][0] == 1.0 and h[t]["none"][1] == 1.0]
    gap = [h[t]["ALLOC+DEC+EXEC"][3] - h[t]["none"][3] for t in tasks]
    phi_mean = {s: round(mean([p[t][s] for t in tasks]), 4) for s in NAME}
    strict = sum(1 for t in tasks
                 if p[t]["EXEC"] > max(p[t][s] for s in NAME if s != "EXEC") + EPS)
    tied = sum(1 for t in tasks if p[t]["EXEC"] >= max(p[t].values()) - EPS)
    pos = {s: sum(1 for t in tasks if p[t][s] > EPS) for s in NAME}
    summary["rounds"][tag] = {
        "baseline": base, "SR_tasks": len(sr), "SR": round(len(sr) / n, 4),
        "phi_mean": phi_mean,
        "exec_share": round(sum(p[t]["EXEC"] for t in tasks) / sum(gap), 4),
        "gap_mean": round(mean(gap), 4),
        "exec_strict_max": strict, "exec_tied_or_strict": tied,
        "phi_positive": pos}
    print(f"\n{tag}: E2E {base['E2E']} GCR {base['GCR']} RU {base['RU']} "
          f"Exe {base['Exe']} SR {len(sr)} | phi {phi_mean} | "
          f"exec_share {summary['rounds'][tag]['exec_share']} "
          f"strict {strict} tied {tied} pos {pos}")

# ---- ranges ----
rng = {}
for i, m in enumerate(("GCR", "RU", "Exe", "E2E")):
    vals = [H[tag][t]["none"][i] for tag in TAGS for t in tasks]
    rng[m] = [round(min(vals), 4), round(max(vals), 4)]
for s in NAME:
    vals = [P[tag][t][s] for tag in TAGS for t in tasks]
    rng[f"phi_{s}"] = [round(min(vals), 4), round(max(vals), 4)]
    means = [mean([P[tag][t][s] for t in tasks]) for tag in TAGS]
    rng[f"phi_{s}_mean"] = [round(min(means), 4), round(max(means), 4)]
summary["ranges"] = rng
print("\nmean ranges:", {k: v for k, v in rng.items() if "_mean" in k})

# ---- per-task agreement ----
agree = {}
for i, a in enumerate(TAGS):
    for b in TAGS[i + 1:]:
        pair = {}
        pair["v_empty_equal"] = sum(
            1 for t in tasks if H[a][t]["none"][3] == H[b][t]["none"][3])
        pair["gcr_equal"] = sum(
            1 for t in tasks if H[a][t]["none"][0] == H[b][t]["none"][0])
        pair["phi_exec_sign_same"] = sum(
            1 for t in tasks
            if (P[a][t]["EXEC"] > EPS) == (P[b][t]["EXEC"] > EPS))
        pair["top1_same"] = sum(
            1 for t in tasks
            if max(P[a][t], key=P[a][t].get) == max(P[b][t], key=P[b][t].get))
        agree[f"{a}-{b}"] = pair
        print(f"{a}-{b}: v_empty eq {pair['v_empty_equal']}, gcr eq "
              f"{pair['gcr_equal']}, exec-sign same {pair['phi_exec_sign_same']}, "
              f"top1 same {pair['top1_same']}")
# across all three
all_top1_exec = sum(1 for t in tasks
                    if all(max(P[tag][t], key=P[tag][t].get) == "EXEC"
                           for tag in TAGS))
all_exec_pos = sum(1 for t in tasks
                   if all(P[tag][t]["EXEC"] > EPS for tag in TAGS))
summary["agreement"] = agree
summary["all3_top1_exec"] = all_top1_exec
summary["all3_exec_positive"] = all_exec_pos
print(f"all-3: top1=EXEC {all_top1_exec}/31, EXEC positive {all_exec_pos}/31")

# ---- real plan text identity across the 3 batches ----
def norm(code):
    lines = [l.split("#")[0].rstrip() for l in code.splitlines()]
    return "\n".join(l for l in lines if l.strip())


ds = dataset_task_list()
def batch_date(tag):
    return {"s0": "10-17-2026", "s1": "12-03-2026", "s2": "12-04-2026"}[tag]


texts = {}
for t in tasks:
    name = "_".join(ds[t]["task"].split(" "))
    dirs = sorted([d for d in (ROOT / "logs").iterdir()
                   if d.is_dir() and d.name.startswith(name + "_plans")],
                  key=lambda d: d.name.split("_plans_")[-1])
    per = {}
    for tag in TAGS:
        dd = [d for d in dirs
              if d.name.split("_plans_")[-1][:10] == batch_date(tag)]
        if dd:
            per[tag] = norm((dd[-1] / "code_plan.py").read_text(encoding="utf-8"))
    texts[t] = per

ident = {f"{a}-{b}": sum(1 for t in tasks
                         if texts[t].get(a) is not None
                         and texts[t].get(a) == texts[t].get(b))
         for i, a in enumerate(TAGS) for b in TAGS[i + 1:]}
compared = sum(1 for t in tasks if len(texts[t]) == 3)
summary["plan_text"] = {"compared_tasks": compared, "identical_pairs": ident}
print(f"\nplan text (of {compared} tasks with all 3 batches): identical "
      f"{ident}")

(RES / "resampling_final.json").write_text(
    json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved -> evaluation/results/resampling_final.json")
