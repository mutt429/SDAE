# -*- coding: utf-8 -*-
"""Contract checks re-run for all three sampling rounds.

For every task (all 32, same scope as 表6) and each round's own real plans
(10-17 / 12-03 / 12-04 batches), run ContractChecker.check_dec/check_alloc.
Saves evaluation/results/contract_three_rounds.json and prints a summary
aligned with the paper's 表6 format (task / stage / invariant / hard-soft /
description).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from run_eval import dataset_task_list, robots_for_task, load_task_env  # noqa
from sdae_core import PlanParser, ContractChecker  # noqa

EVAL = ROOT / "evaluation"
BATCHES = {"s0": "s0", "s1": "12-03-2026", "s2": "12-04-2026"}


def batch_dirs(key, task_name, batch_date):
    """s0 = newest dir dated before 12-03 (matches v2's find_log_dirs at run
    time: some tasks' newest pre-12-03 dir is from 10-16, not 10-17)."""
    name = "_".join(task_name.split(" "))
    dirs = sorted([d for d in (ROOT / "logs").iterdir()
                   if d.is_dir() and d.name.startswith(name + "_plans")],
                  key=lambda d: d.name.split("_plans_")[-1])
    if batch_date == "s0":
        old = [d for d in dirs
               if d.name.split("_plans_")[-1] < "12-03-2026"]
        return old[-1] if old else None
    dd = [d for d in dirs if d.name.split("_plans_")[-1][:10] == batch_date]
    return dd[-1] if dd else None


def main():
    tasks = dataset_task_list()
    labels = json.loads((EVAL / "golden_labels.json").read_text(encoding="utf-8"))["tasks"]
    labels.update(json.loads((EVAL / "golden_labels_batch2.json").read_text(encoding="utf-8"))["tasks"])
    all_keys = [k for k in labels]
    out = {}
    for key in all_keys:
        T = tasks[key]
        L = labels[key]
        robots = robots_for_task(T, L)
        rec = {}
        for tag, bdate in BATCHES.items():
            logd = batch_dirs(key, T["task"], bdate)
            if logd is None:
                rec[tag] = {"missing": True}
                continue
            dec_code = (logd / "decomposed_plan.py").read_text(encoding="utf-8")
            code_code = (logd / "code_plan.py").read_text(encoding="utf-8")
            dec_parser = PlanParser(dec_code, robots)
            alloc_parser = PlanParser(code_code, robots)
            env = load_task_env(logd)
            checker = ContractChecker(env["objects"], robots)
            obj_mass = {o["name"]: o["mass"] for o in env["objects"]}
            dec_res, dec_viol = checker.check_dec(dec_parser, T["gt"])
            alloc_res, alloc_viol = checker.check_alloc(alloc_parser, obj_mass)
            rec[tag] = {
                "dec_violations": dec_viol, "alloc_violations": alloc_viol,
                "dec_contracts": {k: bool(v) for k, v in dec_res.items()},
                "alloc_contracts": {k: bool(v) for k, v in alloc_res.items()},
                "logdir": logd.name,
            }
        out[key] = rec

    (EVAL / "results" / "contract_three_rounds.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

    # summary
    for tag in BATCHES:
        dec = [(k, v) for k, v in out.items() if v.get(tag, {}).get("dec_violations")]
        alloc = [(k, v) for k, v in out.items() if v.get(tag, {}).get("alloc_violations")]
        both = {k for k, _ in dec} & {k for k, _ in alloc}
        nviol = len({k for k, _ in dec} | {k for k, _ in alloc})
        print(f"\n== {tag}: {nviol} tasks with violations "
              f"(DEC {len(dec)}, ALLOC {len(alloc)}, both {len(both)})")
        for k, v in sorted(dec):
            print(f"  {k} DEC: {v[tag]['dec_violations']}")
        for k, v in sorted(alloc):
            print(f"  {k} ALLOC: {v[tag]['alloc_violations']}")
    # union / per-task round stability
    union = set()
    per_task = {}
    for k, v in out.items():
        viol_rounds = [t for t in BATCHES
                       if v.get(t, {}).get("dec_violations")
                       or v.get(t, {}).get("alloc_violations")]
        if viol_rounds:
            per_task[k] = viol_rounds
            union.add(k)
    print(f"\nunion across rounds: {len(union)} tasks; per-task rounds: {per_task}")


if __name__ == "__main__":
    main()
