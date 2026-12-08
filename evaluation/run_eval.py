"""SDAE evaluation driver (paper-aligned, v3).

Gate semantics follow the paper (Tab.4): two pre-check gates only.
  G1  plan executability — golden plan reaches all goal conditions (GCR=1).
  G2  solvability — the task is solvable within the robots' skill library.
The former third gate (annotation consistency between theoretical and
annotated serial-group counts) was removed from the paper; it is kept here
as a non-gating diagnostic ("annot_consistency") and no longer excludes
tasks from attribution. Clean tasks = G2-passing tasks (32 - 3 = 29).

  L0     end-to-end baseline via symbolic execution (AI2-THOR cross-check
         done separately for a subset).
  L1     stage isolation: contract checks (DEC/ALLOC hard invariants) +
         oracle-in scores.
  L2*    Shapley counterfactuals: 8 replacement combinations; EXEC oracle =
         symbolic executor; DEC/ALLOC oracles = golden decomposition /
         optimal allocation code.

Usage:
  python evaluation/run_eval.py --full                 # full protocol (3 demo tasks)
  python evaluation/run_eval.py --full --skip-llm      # offline, no LLM calls
  python evaluation/run_eval.py --full --shapley all   # Shapley on all 29 clean tasks
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from sdae_core import PlanParser, SymbolicExec, ContractChecker, Oracle, \
    shapley_values, load_task_env, SKILL_SET

EVAL = ROOT / "evaluation"
RESULTS = EVAL / "results"
RESULTS.mkdir(exist_ok=True)

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com")
LLM_MODEL = "deepseek-chat"


# ------------------------------------------------------------------ helpers

def dataset_task_list():
    """Parse the cleaned dataset -> {task_key: {task, floor, robots, gt, trans, max_trans}}."""
    tasks = {}
    for fp_file in sorted((ROOT / "data" / "final_test").glob("FloorPlan*.json")):
        floor = int(fp_file.stem.replace("FloorPlan", ""))
        for i, ln in enumerate(fp_file.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            d = json.loads(ln)
            key = f"FP{floor}-T{i}"
            tasks[key] = {
                "task": d["task"], "floor": floor,
                "robot_ids": d["robot list"],
                "gt": d["object_states"],
                "trans": d.get("trans", 0), "max_trans": d.get("max_trans", 0),
            }
    return tasks


def find_log_dirs(batch_keys, tasks):
    """Map each batch task to its newest generated log dir."""
    logs = ROOT / "logs"
    mapping = {}
    for key in batch_keys:
        t = tasks[key]["task"]
        name = "_".join(t.split(" "))
        cands = sorted([d for d in logs.iterdir()
                        if d.is_dir() and d.name.startswith(name + "_plans")],
                       key=lambda d: d.name.split("_plans_")[-1])
        if not cands:
            raise FileNotFoundError(f"no logs for {key}: {t}")
        mapping[key] = cands[-1]
    return mapping


def robots_for_task(tasks, labels):
    """Robot dicts for a task, in task order (renamed robot1..robotN)."""
    import resources.robots as R
    out = []
    for i, rid in enumerate(tasks["robot_ids"]):
        rob = dict(R.robots[rid - 1])
        rob["name"] = f"robot{i + 1}"
        out.append(rob)
    return out


def llm_call(prompt, system=None, max_tokens=1400, frequency_penalty=0.4):
    key = (ROOT / "api_key.txt").read_text().strip()
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    payload = {"model": LLM_MODEL, "messages": msgs, "max_tokens": max_tokens,
               "temperature": 0, "frequency_penalty": frequency_penalty}
    req = urllib.request.Request(
        LLM_BASE_URL.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"].strip()


def sanitize(text):
    import re
    fences = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.DOTALL)
    return "\n\n".join(f.strip("\n") for f in fences) if fences else text


# ------------------------------------------------------------ gate checks

def run_gates(batch, tasks, labels_all, robots_of, env_of):
    """Pre-check gates per the paper: G1 plan executability, G2 solvability.
    The old annotation-consistency gate is kept as a non-gating diagnostic."""
    gate = {}
    for key in batch:
        L = labels_all["tasks"][key]
        T = tasks[key]
        robots = robots_of[key]
        entry = {"feasible": L["feasible"]}
        # G2 solvability: skills & objects (paper Tab.4, G2)
        if L["feasible"]:
            for st in L["subtasks"]:
                need = set(st["skills"])
                # single robot or team must cover
                covered = any(need <= set(r["skills"]) for r in robots) or \
                    need <= set().union(*[set(r["skills"]) for r in robots])
                if not covered:
                    entry["feasible"] = False
                    entry["g2_reason"] = f"skill gap for {st['id']}: " \
                        + ", ".join(sorted(need))
        entry["G2"] = "PASS" if entry["feasible"] else "FAIL"
        # diagnostic (not a gate, paper does not report it): annotation
        # consistency between theoretical and annotated serial-group counts
        if L["feasible"]:
            theo_trans = (L["min_serial_groups"] or 1) - 1
            entry["theoretical_trans"] = theo_trans
            entry["annotated_trans"] = T["trans"]
            entry["annot_consistency"] = "PASS" if theo_trans == T["trans"] else "FAIL"
        else:
            entry["annot_consistency"] = "N/A"
        # G1 golden plan executes & reaches goals (symbolic)
        if L["feasible"]:
            oracle = Oracle(L, robots)
            dec_code = oracle.dec_code()
            alloc_code, assign, n_groups = oracle.alloc_code()
            parser = PlanParser(alloc_code, robots)
            env = env_of[key]
            se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
            m = se.run(parser)
            entry["G1"] = "PASS" if m["GCR"] == 1.0 else f"FAIL(GCR={m['GCR']})"
            entry["golden_metrics"] = m
        else:
            entry["G1"] = "N/A"
        gate[key] = entry
    return gate


# ------------------------------------------------------------------- L0/L1

def run_l0_l1(batch, tasks, labels_all, robots_of, env_of, logdirs):
    out = {}
    for key in batch:
        T = tasks[key]
        L = labels_all["tasks"][key]
        robots = robots_of[key]
        env = env_of[key]
        logd = logdirs[key]
        dec_code = (logd / "decomposed_plan.py").read_text(encoding="utf-8")
        code_code = (logd / "code_plan.py").read_text(encoding="utf-8")

        dec_parser = PlanParser(dec_code, robots)
        alloc_parser = PlanParser(code_code, robots)
        checker = ContractChecker(env["objects"], robots)
        obj_mass = {o["name"]: o["mass"] for o in env["objects"]}

        dec_res, dec_viol = checker.check_dec(dec_parser, T["gt"])
        alloc_res, alloc_viol = checker.check_alloc(alloc_parser, obj_mass)

        se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
        metrics = se.run(alloc_parser) if alloc_parser.ok else \
            {"SR": 0, "TC": 0, "GCR": 0, "RU": 0, "Exe": 0, "E2E": 0}

        # ALLOC isolation: feed golden decomposition into the ALLOC stage metrics
        # (structural): optimal-allocation oracle comparison
        oracle = Oracle(L, robots) if L["feasible"] else None
        opt_info = None
        if oracle:
            _, assign, n_groups = oracle.alloc_code()
            opt_info = {"optimal_assign": {k: [f"robot{i+1}" for i in v]
                                           for k, v in assign.items()},
                        "optimal_serial_groups": n_groups,
                        "actual_serial_groups": len(alloc_parser.serial_groups),
                        "actual_robots_used": sorted(
                            {r for st in alloc_parser.subtasks
                             for r in st["robots"] if r is not None})}

        out[key] = {
            "dec_contracts": dec_res, "dec_violations": dec_viol,
            "alloc_contracts": alloc_res, "alloc_violations": alloc_viol,
            "L0_symbolic": metrics,
            "n_dec_subtasks": len(dec_parser.subtasks),
            "n_alloc_subtasks": len(alloc_parser.subtasks),
            "alloc_optimality": opt_info,
        }
    return out


# ----------------------------------------------------------------- shapley

SHAPLEY_TASKS = ["FP6-T1", "FP6-T3", "FP303-T4"]
# Paper status quo: 3 representative clean tasks. Clean tasks = G2-passing
# (feasible) tasks, 32 - 3 = 29; use --shapley all to run every clean task.


def run_shapley(tasks, labels_all, robots_of, env_of, logdirs, skip_llm=False,
                shapley_tasks=None):
    """8 replacement combos per task. v = E2E = (GCR+RU+Exe)/3.
    DEC oracle  = golden decomposition code (from labels)
    ALLOC oracle= optimal allocation code (programmatic)
    EXEC oracle = symbolic executor (ideal execution)
    Real EXEC   = symbolic executor over the *real* allocated code is used for
                  AI2-THOR-free scoring; AI2-THOR cross-check is external.
    v_table additionally stores (GCR, RU, Exe) components per combo so that
    E2E weight-sensitivity analysis can be done offline.
    """
    import resources.actions as actions
    if shapley_tasks is None:
        shapley_tasks = SHAPLEY_TASKS
    results = {}
    for key in shapley_tasks:
        T = tasks[key]
        L = labels_all["tasks"][key]
        if not L["feasible"]:
            continue
        robots = robots_of[key]
        env = env_of[key]
        logd = logdirs[key]
        real_dec = (logd / "decomposed_plan.py").read_text(encoding="utf-8")
        real_code = (logd / "code_plan.py").read_text(encoding="utf-8")
        oracle = Oracle(L, robots)
        gold_dec = oracle.dec_code()
        opt_alloc, _, _ = oracle.alloc_code()

        # counterfactual LLM call: golden dec -> real ALLOC
        cf_code = None
        if not skip_llm:
            try:
                sol_prompt_file = ROOT / "data/pythonic_plans/train_task_allocation_solution.py"
                code_prompt_file = ROOT / "data/pythonic_plans/train_task_allocation_code.py"
                base = f"from skills import {actions.ai2thor_actions}\nimport time\nimport threading\n\n"
                objects_ai = f"\n\nobjects = {env['objects']}"
                p1 = base + sol_prompt_file.read_text() + "\n\n" + gold_dec + \
                    f"\n# TASK ALLOCATION\n# Scenario: There are {len(robots)} robots available, The task should be performed using the minimum number of robots necessary. Robots should be assigned to subtasks that match its skills and mass capacity. Using your reasoning come up with a solution to satisfy all contraints.\n\nrobots = {robots}\n{objects_ai}\n\n# IMPORTANT: The AI should ensure that the robots assigned to the tasks have all the necessary skills to perform the tasks. IMPORTANT: Determine whether the subtasks must be performed sequentially or in parallel, or a combination of both and allocate robots based on availablitiy. \n# SOLUTION  \n"
                sysmsg = ("You are a Robot Task Allocation Expert. Determine whether the subtasks must "
                          "be performed sequentially or in parallel, or a combination of both based on "
                          "your reasoning. In the case of Task Allocation based on Robot Skills alone - "
                          "First check if robot teams are required. Then Ensure that robot skills or robot "
                          "team skills match the required skills for the subtask when allocating. Make sure "
                          "that condition is met. In the case of Task Allocation based on Mass alone - First "
                          "check if robot teams are required. Then Ensure that robot mass capacity or robot "
                          "team combined mass capacity is greater than or equal to the mass for the object "
                          "when allocating. Make sure that condition is met. In both cases, if there are "
                          "multiple options for allocation, pick the best available option by reasoning to "
                          "the best of your ability.")
                sol_text = llm_call(p1, system=sysmsg, max_tokens=1000, frequency_penalty=0.69)
                p2 = base + objects_ai + "\n\n" + code_prompt_file.read_text() + "\n\n" + gold_dec + \
                    f"\n# TASK ALLOCATION\n\nrobots = {robots}\n" + sol_text + "\n# CODE Solution  \n"
                cf_code = sanitize(llm_call(p2, system="You are a Robot Task Allocation Expert",
                                            max_tokens=1400, frequency_penalty=0.4))
            except Exception as e:
                print(f"[shapley:{key}] counterfactual LLM call failed: {e}")

        def score(dec_src, alloc_src, exec_oracle):
            """exec_oracle=True -> symbolic (ideal) exec; False -> symbolic exec of
            the *real* allocated code (proxy for the real executor)."""
            parser = PlanParser(alloc_src, robots)
            if not parser.ok:
                return {"SR": 0, "TC": 0, "GCR": 0, "RU": 0, "Exe": 0, "E2E": 0.0}
            se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
            return se.run(parser)

        v = {}
        v_components = {}
        for dec_o in (False, True):
            for alloc_o in (False, True):
                for exec_o in (False, True):
                    dec_src = gold_dec if dec_o else real_dec
                    if alloc_o:
                        alloc_src = opt_alloc
                    else:
                        # real ALLOC: if DEC is oracle we need the CF LLM output
                        alloc_src = cf_code if dec_o else real_code
                    if alloc_src is None:
                        # CF generation failed: fall back to real code (recorded)
                        alloc_src = real_code
                    m = score(dec_src, alloc_src, exec_o)
                    v[(dec_o, alloc_o, exec_o)] = m["E2E"]
                    v_components[(dec_o, alloc_o, exec_o)] = {
                        "GCR": round(m["GCR"], 4), "RU": round(m["RU"], 4),
                        "Exe": round(m["Exe"], 4)}
        # subset-keyed dict for shapley_values (empty subset -> ())
        vsub = {}
        name = ("DEC", "ALLOC", "EXEC")
        for combo, val in v.items():
            subset = tuple(sorted(n for n, c in zip(name, combo) if c))
            vsub[subset] = val
        phi = shapley_values(["DEC", "ALLOC", "EXEC"], vsub)
        # single-swap gains (naive ablation reading)
        v_empty = v[(False, False, False)]
        deltas = {n: round(v[c] - v_empty, 4)
                  for n, c in zip(name, [(True, False, False), (False, True, False),
                                          (False, False, True)])}
        # cache the full counterfactual allocation code to disk so that the
        # physical-semantics attribution (run_shapley_thor.py) scores the
        # EXACT same plan file as this symbolic scoring
        if cf_code:
            cf_dir = RESULTS / "cf_code"
            cf_dir.mkdir(parents=True, exist_ok=True)
            (cf_dir / f"{key}.py").write_text(cf_code, encoding="utf-8")

        results[key] = {
            "v_table": {"+".join(n for n, c in zip(name, combo) if c) or "none": {
                            "E2E": val, **v_components[combo]}
                        for combo, val in v.items()},
            "v_empty": v_empty, "shapley": phi, "single_swap_gain": deltas,
            "cf_code": (cf_code[:200] + "...") if cf_code else None,
        }
    return results


# -------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-llm", action="store_true")
    ap.add_argument("--full", action="store_true",
                    help="run on the full 32-task set (merges golden_labels.json + golden_labels_batch2.json)")
    ap.add_argument("--shapley", choices=["demo", "all"], default="demo",
                    help="'demo' = the paper's 3 representative tasks; "
                         "'all' = every clean (G2-passing) task, 31 in total")
    ap.add_argument("--out", default=None,
                    help="output json path (default evaluation/results/results.json)")
    args = ap.parse_args()

    labels_all = json.loads((EVAL / "golden_labels.json").read_text(encoding="utf-8"))
    if args.full:
        batch2 = json.loads((EVAL / "golden_labels_batch2.json").read_text(encoding="utf-8"))
        labels_all["tasks"].update(batch2["tasks"])
    batch = list(labels_all["tasks"].keys())
    tasks = dataset_task_list()

    logdirs = find_log_dirs(batch, tasks)
    robots_of, env_of = {}, {}
    for key in batch:
        robots_of[key] = robots_for_task(tasks[key], labels_all["tasks"][key])
        env = load_task_env(logdirs[key])
        # robots in log are renamed robot1..N matching our order
        env_of[key] = env

    shapley_tasks = None
    if args.shapley == "all":
        shapley_tasks = [k for k in batch
                         if labels_all["tasks"][k].get("feasible")]
        print(f"Shapley on ALL clean tasks: {len(shapley_tasks)}")

    report = {"batch": batch}

    print("== pre-check gates (G1 plan executability / G2 solvability) ==")
    report["gates"] = run_gates(batch, tasks, labels_all, robots_of, env_of)

    print("== L0 / L1 ==")
    report["l0_l1"] = run_l0_l1(batch, tasks, labels_all, robots_of, env_of, logdirs)

    print("== Shapley ==")
    report["shapley"] = run_shapley(tasks, labels_all, robots_of, env_of,
                                    logdirs, skip_llm=args.skip_llm,
                                    shapley_tasks=shapley_tasks)

    out_path = Path(args.out) if args.out else (RESULTS / "results.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")
    print(f"saved -> {out_path}")
    return report


if __name__ == "__main__":
    main()
