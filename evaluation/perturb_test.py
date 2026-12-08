"""Golden-label perturbation sensitivity (lightweight: merge / redep).

Perturbs the golden labels within the range of reasonable annotator
disagreement and re-runs the attribution protocol, then reports whether the
conclusions flip:
  merge : merge the last two subtasks into one (coarser granularity)
  redep : add a dependency between the first two independent subtasks
          (parallel -> serial disagreement)

For each perturbed task we recompute: G1 (perturbed golden plan still
executes), annot_consistency (the non-gating annotation-consistency
diagnostic; its verdict may itself flip), the golden
E2E, and the Shapley attribution (with LLM counterfactual for DEC; use
--skip-llm to fall back to the real plan for the DEC-oracle combos).
"""
import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from sdae_core import PlanParser, SymbolicExec, Oracle, shapley_values
from run_eval import (dataset_task_list, find_log_dirs, robots_for_task,
                      load_task_env, llm_call, sanitize)
import resources.actions as actions

EVAL = ROOT / "evaluation"
PERTURB_TASKS = ["FP303-T4", "FP201-T1", "FP209-T2", "FP15-T3"]
# multi-subtask, gate-clean (G1/G2 solvability PASS) tasks


def perturb(L, mode):
    L2 = copy.deepcopy(L)
    subs = L2["subtasks"]
    if mode == "merge":
        if len(subs) < 2:
            return None
        last = subs[-1]
        prev = subs[-2]
        prev["actions"] = prev["actions"] + last["actions"]
        prev["skills"] = sorted(set(prev["skills"]) | set(last["skills"]))
        prev["objects"] = sorted(set(prev["objects"]) | set(last["objects"]))
        # merged subtask inherits the other's dependencies, minus self-loops
        prev["depends_on"] = sorted(
            (set(prev["depends_on"]) | set(last["depends_on"])) - {prev["id"], last["id"]})
        # remove the merged subtask; remap dependencies pointing to it
        del subs[-1]
        for s in subs:
            s["depends_on"] = [d for d in s["depends_on"] if d != last["id"]]
        L2["_perturbation"] = f"merge({prev['id']}+{last['id']})"
    elif mode == "redep":
        indep = [s for s in subs if not s["depends_on"]]
        if len(indep) < 2:
            return None
        indep[1]["depends_on"] = [indep[0]["id"]]
        L2["_perturbation"] = f"redep({indep[1]['id']}<-{indep[0]['id']})"
    else:
        raise ValueError(mode)
    # recompute theoretical serial groups from the perturbed DAG
    deps = {s["id"]: s["depends_on"] for s in L2["subtasks"]}
    levels = {}
    def lv(sid):
        if sid not in levels:
            levels[sid] = 0 if not deps[sid] else 1 + max(lv(d) for d in deps[sid])
        return levels[sid]
    for s in L2["subtasks"]:
        lv(s["id"])
    L2["min_serial_groups"] = max(levels.values()) + 1 if levels else 1
    return L2


def run_one(key, L, tasks, logdirs, ctx, skip_llm):
    T = tasks[key]
    robots = robots_for_task(T, L)
    env = ctx[key]["env"]
    real_dec = ctx[key]["real_dec"]
    real_code = ctx[key]["real_code"]

    oracle = Oracle(L, robots)
    dec_code = oracle.dec_code()
    opt_alloc, assign, n_groups = oracle.alloc_code()

    # G1: perturbed golden plan executes
    parser = PlanParser(opt_alloc, robots)
    se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
    m = se.run(parser) if parser.ok else {"GCR": 0, "E2E": 0}
    g1 = "PASS" if m.get("GCR") == 1.0 else f"FAIL(GCR={m.get('GCR')})"
    # annot_consistency (non-gating diagnostic) under the perturbed DAG
    theo = (L["min_serial_groups"] or 1) - 1
    ac = "PASS" if theo == T["trans"] else "FAIL"

    # Shapley (same scheme as run_eval)
    cf_code = None
    if not skip_llm:
        try:
            sol_pf = ROOT / "data/pythonic_plans/train_task_allocation_solution.py"
            code_pf = ROOT / "data/pythonic_plans/train_task_allocation_code.py"
            base = f"from skills import {actions.ai2thor_actions}\nimport time\nimport threading\n\n"
            objects_ai = f"\n\nobjects = {env['objects']}"
            p1 = base + sol_pf.read_text() + "\n\n" + dec_code + \
                f"\n# TASK ALLOCATION\n# Scenario: There are {len(robots)} robots available, The task should be performed using the minimum number of robots necessary. Robots should be assigned to subtasks that match its skills and mass capacity. Using your reasoning come up with a solution to satisfy all contraints.\n\nrobots = {robots}\n{objects_ai}\n\n# IMPORTANT: The AI should ensure that the robots assigned to the tasks have all the necessary skills to perform the tasks. IMPORTANT: Determine whether the subtasks must be performed sequentially or in parallel, or a combination of both and allocate robots based on availablitiy. \n# SOLUTION  \n"
            sol = llm_call(p1, max_tokens=1200, frequency_penalty=0.69)
            p2 = base + objects_ai + "\n\n" + code_pf.read_text() + "\n\n" + dec_code + \
                f"\n# TASK ALLOCATION\n\nrobots = {robots}\n" + sol + "\n# CODE Solution  \n"
            cf_code = sanitize(llm_call(p2, system="You are a Robot Task Allocation Expert",
                                        max_tokens=3000, frequency_penalty=0.4))
        except Exception as e:
            print(f"  [cf-llm failed: {e}]")

    def score(alloc_src):
        p = PlanParser(alloc_src, robots)
        if not p.ok:
            return 0.0
        s2 = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
        return s2.run(p)["E2E"]

    v = {}
    for dec_o in (False, True):
        for alloc_o in (False, True):
            for exec_o in (False, True):
                if alloc_o:
                    src = opt_alloc
                else:
                    src = cf_code if (dec_o and cf_code) else real_code
                v[(dec_o, alloc_o, exec_o)] = score(src)
    name = ("DEC", "ALLOC", "EXEC")
    vsub = {tuple(sorted(n for n, c in zip(name, combo) if c)): val
            for combo, val in v.items()}
    phi = shapley_values(list(name), vsub)
    return {"G1": g1, "annot_consistency": ac, "golden_E2E": m.get("E2E"),
            "v_empty": v[(False, False, False)], "phi": phi,
            "min_serial_groups": L["min_serial_groups"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-llm", action="store_true")
    args = ap.parse_args()

    labels = json.loads((EVAL / "golden_labels.json").read_text(encoding="utf-8"))
    b2 = json.loads((EVAL / "golden_labels_batch2.json").read_text(encoding="utf-8"))
    labels["tasks"].update(b2["tasks"])
    tasks = dataset_task_list()
    logdirs = find_log_dirs(PERTURB_TASKS, tasks)

    ctx = {}
    for key in PERTURB_TASKS:
        T = tasks[key]
        ctx[key] = {
            "env": load_task_env(logdirs[key]),
            "real_dec": (logdirs[key] / "decomposed_plan.py").read_text(encoding="utf-8"),
            "real_code": (logdirs[key] / "code_plan.py").read_text(encoding="utf-8"),
        }

    baseline = json.loads((EVAL / "results" / "results.json").read_text(encoding="utf-8"))
    report = {}
    n_stable = n_total = 0
    for key in PERTURB_TASKS:
        L0 = labels["tasks"][key]
        # self-consistent baseline under the same protocol (no perturbation)
        base = run_one(key, L0, tasks, logdirs, ctx, args.skip_llm)
        base_phi = base["phi"]
        report[key] = {"baseline_phi": base_phi,
                       "baseline_v_empty": base["v_empty"],
                       "perturbations": {}}
        def bottleneck_set(phi):
            return {k for k, v in phi.items() if v > 0}
        base_bn = bottleneck_set(base_phi)
        for mode in ("merge", "redep"):
            Lp = perturb(L0, mode)
            if Lp is None:
                report[key]["perturbations"][mode] = "N/A (task structure)"
                print(f"{key} {mode}: N/A")
                continue
            res = run_one(key, Lp, tasks, logdirs, ctx, args.skip_llm)
            stable = bottleneck_set(res["phi"]) == base_bn
            res["bottleneck_stable"] = stable
            report[key]["perturbations"][mode] = res
            n_total += 1
            n_stable += int(stable)
            print(f"{key} {mode}: G1={res['G1']} AC={res['annot_consistency']} "
                  f"v_empty={res['v_empty']} phi={res['phi']} "
                  f"bottleneck_stable={stable} (baseline bn={base_bn or 'none'})")

    report["_summary"] = {
        "n_perturbations": n_total,
        "bottleneck_stable": n_stable,
        "stability_rate": round(n_stable / n_total, 3) if n_total else None,
        "criterion": "positive-bottleneck set {k: phi_k > 0} unchanged",
    }
    (EVAL / "results" / "perturbation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")
    print(f"stability: {n_stable}/{n_total}")
    print("saved -> evaluation/results/perturbation.json")


if __name__ == "__main__":
    main()
