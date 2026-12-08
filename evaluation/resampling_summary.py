# -*- coding: utf-8 -*-
"""Three-round sampling comparison (s0 / s1 / s2) for the stability check.

Reads the three shapley JSONs, aligns per-task, and reports:
  - real-plan text identity across rounds (normalized code equality)
  - v(empty) / E2E means, phi means, EXEC share, EXEC-strict-max counts
  - per-task agreement of the bottleneck verdict (EXEC strictly max phi)
  - positive-bottleneck set overlap
Saves evaluation/results/resampling_summary.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
from run_eval import dataset_task_list, find_log_dirs  # noqa

EVAL = ROOT / "evaluation"
RESULTS = EVAL / "results"
NAME = ("DEC", "ALLOC", "EXEC")


def norm_code(code):
    lines = [l.split("#")[0].rstrip() for l in code.splitlines()]
    return "\n".join(l for l in lines if l.strip())


def load_round(tag):
    p = RESULTS / f"shapley_thor_all31_{tag}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    return {r["task"]: r for r in d["results"] if "shapley" in r}


def real_plan_texts(keys, tasks):
    """Newest log dir per task = current (latest round) plan; also return the
    plan text from each round's own log dir where identifiable by date."""
    # collect all log dirs per task, sorted oldest->newest
    per_task = {}
    for key in keys:
        t = tasks[key]["task"]
        name = "_".join(t.split(" "))
        dirs = sorted([d for d in (ROOT / "logs").iterdir()
                       if d.is_dir() and d.name.startswith(name + "_plans")],
                      key=lambda d: d.name.split("_plans_")[-1])
        per_task[key] = dirs
    return per_task


def main():
    tasks = dataset_task_list()
    rounds = {"s0": load_round("v2"), "s1": load_round("s1"),
              "s2": load_round("s2")}
    avail = [k for k, v in rounds.items() if v]
    print("rounds available:", avail)
    keys = sorted(set.intersection(*[set(rounds[k]) for k in avail])) if len(avail) > 1 else sorted(rounds[avail[0]])

    # --- plan text identity (per round: newest dirs grouped by date prefix) ---
    per_task_dirs = real_plan_texts(keys, tasks)
    plan_identity = {}
    for key in keys:
        dirs = per_task_dirs[key]
        # group by date (mm-dd-yyyy) -> one generation batch
        batches = {}
        for d in dirs:
            date = d.name.split("_plans_")[-1][:10]
            batches.setdefault(date, d)
        plan_identity[key] = {
            "n_batches": len(batches),
            "identical_texts": None,  # filled below for the rounds' own dates
        }
    # compare code_plan.py texts between the s0 batch (10-17) and latest batch
    s0_date, sN_date = "10-17-2026", None
    latest_date = max(d.name.split("_plans_")[-1][:10]
                      for key in keys for d in per_task_dirs[key])
    sN_date = latest_date
    same_text, diff_text = [], []
    for key in keys:
        d0 = [d for d in per_task_dirs[key]
              if d.name.split("_plans_")[-1][:10] == "10-17-2026"]
        dn = [d for d in per_task_dirs[key]
              if d.name.split("_plans_")[-1][:10] == sN_date]
        if not (d0 and dn):
            continue
        t0 = norm_code((d0[-1] / "code_plan.py").read_text(encoding="utf-8"))
        tn = norm_code((dn[-1] / "code_plan.py").read_text(encoding="utf-8"))
        (same_text if t0 == tn else diff_text).append(key)
    print(f"\nreal-plan text: identical {len(same_text)}, "
          f"different {len(diff_text)} ({diff_text})")

    # --- metrics per round ---
    def agg(rr):
        vs = [rr[k]["v_empty"] for k in keys]
        phis = {n: sum(rr[k]["shapley"][n] for k in keys) / len(keys)
                for n in NAME}
        tot = sum(phis.values())
        strict = sum(1 for k in keys
                     if max(rr[k]["shapley"], key=rr[k]["shapley"].get) == "EXEC"
                     and list(rr[k]["shapley"].values()).count(
                         rr[k]["shapley"]["EXEC"]) == 1)
        pos = {k for k in keys if rr[k]["shapley"]["EXEC"] > 0}
        e2e = sum(vs) / len(vs)
        return {"v_empty_mean": round(e2e, 4), "phi": {n: round(phis[n], 4)
                for n in NAME},
                "exec_share": round(phis["EXEC"] / tot, 4) if tot else None,
                "exec_strict_max": strict, "exec_positive": len(pos),
                "pos_set": sorted(pos)}

    summary = {"rounds": {}, "n_tasks": len(keys),
               "plan_text_identical": len(same_text),
               "plan_text_diff": diff_text}
    for tag in avail:
        a = agg(rounds[tag])
        summary["rounds"][tag] = a
        print(f"\n{tag}: v(empty)={a['v_empty_mean']} phi={a['phi']} "
              f"exec_share={a['exec_share']} strict={a['exec_strict_max']} "
              f"pos={a['exec_positive']}")

    # per-task bottleneck verdict agreement
    if len(avail) >= 2:
        agree = {}
        for a in avail:
            for b in avail:
                if a < b:
                    ag = sum(1 for k in keys
                             if (rounds[a][k]["shapley"]["EXEC"] ==
                                 rounds[b][k]["shapley"]["EXEC"]))
                    agree[f"{a}-{b}"] = {"phi_exec_equal": ag}
        # v_empty agreement (exact / within tolerance)
        for a in avail:
            for b in avail:
                if a < b:
                    ex = sum(1 for k in keys
                             if rounds[a][k]["v_empty"] == rounds[b][k]["v_empty"])
                    agree[f"{a}-{b}"]["v_empty_equal"] = ex
        summary["agreement"] = agree
        print("\nagreement:", json.dumps(agree))

    out = RESULTS / "resampling_summary.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
