# -*- coding: utf-8 -*-
"""Physical-semantics Shapley attribution (SDAE paper revision, full run).

Per clean task, builds the 8-combination v-table under physical execution
semantics:
  real EXEC   = AI2-THOR rollout (navigation + physics + collisions)
  oracle EXEC = symbolic executor (ideal-execution reference)
  DEC oracle  = golden decomposition (labels)
  ALLOC oracle= programmatic optimal allocation (Oracle.alloc_code)

Because the executable plan is fully determined by the allocation output,
each task has only 3 distinct plan files, each scored twice (THOR + symbolic):
  real_code (log), cf_code (golden dec -> LLM realloc, cached by run_eval),
  opt_alloc (oracle)

v-table (S = stages replaced by oracle):
  v(∅)        = THOR(real)      v(EXEC)      = SYM(real)
  v(DEC)      = THOR(cf)        v(D+E)       = SYM(cf)
  v(ALLOC)    = THOR(opt)       v(A+E)       = SYM(opt)
  v(D+A)      = THOR(opt)       v(D+A+E)     = SYM(opt)
(ALLOC) == (D+A) because the decomposition never enters the executable
directly — same structure as the original symbolic v-tables.

Cost: 3 THOR rollouts per task -> 87 rollouts for 29 tasks (~15-20 h).

Usage (inside WSL):
  python3 evaluation/run_shapley_thor.py --tasks FP303-T4     # test
  python3 evaluation/run_shapley_thor.py --subset all         # full run
Resumes automatically: tasks already present in --out are skipped.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from run_eval import dataset_task_list, find_log_dirs, robots_for_task  # noqa
from sdae_core import PlanParser, SymbolicExec, Oracle, shapley_values, \
    load_task_env  # noqa
from run_thor_eval import run_task, METRIC_RE, NAV_RE  # noqa

EVAL = ROOT / "evaluation"
RESULTS = EVAL / "results"
WORK = RESULTS / "thor_shapley"
NAME = ("DEC", "ALLOC", "EXEC")

# combos: subset -> (plan variant, scorer)  scorer: T=THOR, S=symbolic
COMBOS = {
    (): ("real", "T"),
    ("DEC",): ("cf", "T"),
    ("ALLOC",): ("opt", "T"),
    ("EXEC",): ("real", "S"),
    ("DEC", "ALLOC"): ("opt", "T"),
    ("DEC", "EXEC"): ("cf", "S"),
    ("ALLOC", "EXEC"): ("opt", "S"),
    ("DEC", "ALLOC", "EXEC"): ("opt", "S"),
}


def symbolic_score(code, robots, env, T):
    parser = PlanParser(code, robots)
    if not parser.ok:
        return {"SR": 0, "TC": 0, "GCR": 0, "RU": 0, "Exe": 0, "E2E": 0.0}
    se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
    return se.run(parser)


def parse_thor_log(key, variant, seed):
    """Log-level resume: reuse a completed rollout log if it has metrics.

    A rollout is considered complete when its log contains the metrics
    footer (SR/TC/GCR/Exec/RU) printed by end_thread.py. Timed-out or
    crashed rollouts have no footer and are rerun.
    """
    p = RESULTS / "thor_logs" / f"{key}__{variant}_seed{seed}.log"
    if not p.exists():
        return None, None
    text = p.read_text()
    m = METRIC_RE.search(text)
    if not m:
        return None, {"status": "incomplete", "log": str(p)}
    gcr, exe, ru = float(m[3]), float(m[4]), float(m[5])
    nv = NAV_RE.search(text)
    metrics = {"GCR": gcr, "RU": ru, "Exe": exe,
               "E2E": round((gcr + ru + exe) / 3, 4),
               "nav_fail": int(nv[1]) if nv else 0,
               "nav_switches": text.count("switching to goal node"),
               "duration_s": None, "status": "reused"}
    return metrics, {"status": "reused", "log": str(p)}


def thor_variant(key, variant, code, logdir, timeout, res, seed):
    """Run one plan variant in THOR; returns metrics dict (or None on fail).

    Reuses the existing rollout log for this (task, variant, seed) when it
    already finished successfully -- plans are deterministic files (real =
    logged plan, cf = cached counterfactual, opt = oracle), so a completed
    log is a valid result for the identical rollout.
    """
    m, rec = parse_thor_log(key, variant, seed)
    if m is not None:
        return m, rec
    workdir = WORK / key
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "log.txt").write_text((logdir / "log.txt").read_text())
    (workdir / "code_plan.py").write_text(code)
    rec = run_task(f"{key}__{variant}", workdir, timeout, res, seed)
    if rec.get("GCR") is None:
        return None, rec
    m = {"GCR": rec["GCR"], "RU": rec["RU"], "Exe": rec["Exec"],
         "E2E": round((rec["GCR"] + rec["RU"] + rec["Exec"]) / 3, 4),
         "nav_fail": rec.get("nav_failures", 0),
         "nav_switches": rec.get("nav_stall_switches", 0),
         "duration_s": rec["duration_s"], "status": rec["status"]}
    return m, rec


def process_task(key, tasks, labels, logdirs, timeout, res, seed):
    T = tasks[key]
    L = labels[key]
    robots = robots_for_task(T, L)
    env = load_task_env(logdirs[key])
    logdir = logdirs[key]

    real_code = (logdir / "code_plan.py").read_text(encoding="utf-8")
    cf_path = RESULTS / "cf_code" / f"{key}.py"
    cf_missing = not cf_path.exists()
    cf_code = cf_path.read_text(encoding="utf-8") if not cf_missing else real_code

    oracle = Oracle(L, robots)
    opt_alloc, _, _ = oracle.alloc_code()

    variants = {"real": real_code, "cf": cf_code, "opt": opt_alloc}

    # 1) symbolic scores for all 3 variants (seconds)
    sym = {v: symbolic_score(code, robots, env, T)
           for v, code in variants.items()}

    # 2) THOR rollouts for all 3 variants (the expensive part)
    thor = {}
    raw = {}
    for v in ("real", "cf", "opt"):
        m, rec = thor_variant(key, v, variants[v], logdir, timeout, res, seed)
        thor[v] = m
        raw[v] = {k: rec.get(k) for k in
                  ("status", "duration_s", "nav_failures", "nav_stall_switches",
                   "exit_code", "error")}

    # 3) assemble v-table
    vsub, v_table = {}, {}
    for subset, (variant, scorer) in COMBOS.items():
        if scorer == "T":
            m = thor[variant]
            val = m["E2E"] if m else 0.0
            comp = ({"GCR": m["GCR"], "RU": m["RU"], "Exe": m["Exe"]}
                    if m else {"GCR": 0, "RU": 0, "Exe": 0})
        else:
            m = sym[variant]
            val = m["E2E"]
            comp = {"GCR": m["GCR"], "RU": m["RU"], "Exe": m["Exe"]}
        skey = tuple(sorted(subset))
        vsub[skey] = val
        v_table["+".join(skey) or "none"] = {"E2E": val, **comp,
                                             "exec": scorer, "plan": variant}

    phi = shapley_values(list(NAME), vsub)
    return {
        "task": key, "v_table": v_table, "v_empty": vsub[()],
        "shapley": phi, "cf_missing": cf_missing,
        "sym_scores": {v: {k: sym[v][k] for k in ("GCR", "RU", "Exe", "E2E")}
                       for v in sym},
        "thor_scores": {v: (thor[v] or {"status": raw[v]["status"]})
                        for v in thor},
        "thor_raw": raw,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--subset", choices=["validation", "all"], default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--res", type=int, default=300)
    ap.add_argument("--timeout", type=int, default=3000)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    tasks = dataset_task_list()
    labels = json.loads((EVAL / "golden_labels.json").read_text())["tasks"]
    labels.update(json.loads(
        (EVAL / "golden_labels_batch2.json").read_text())["tasks"])
    clean = [k for k in labels if labels[k].get("feasible")]

    from run_thor_eval import VALIDATION_TASKS
    if args.tasks:
        keys = args.tasks
    elif args.subset == "validation":
        keys = [k for k in VALIDATION_TASKS if k in clean]
    else:
        keys = clean

    out_path = Path(args.out) if args.out else \
        (RESULTS / "shapley_thor_all31.json")
    done = {}
    if out_path.exists():  # resume
        old = json.loads(out_path.read_text(encoding="utf-8"))
        done = {r["task"]: r for r in old.get("results", [])}
        print(f"resume: {len(done)} tasks already done", flush=True)

    results = [done[k] for k in keys if k in done]
    todo = [k for k in keys if k not in done]
    logdirs = find_log_dirs(todo or keys, tasks)

    for i, k in enumerate(todo):
        print(f"[{i + 1}/{len(todo)}] {k}: 3 THOR rollouts + symbolic scoring",
              flush=True)
        try:
            rec = process_task(k, tasks, labels, logdirs, args.timeout,
                               args.res, args.seed)
        except Exception as e:
            rec = {"task": k, "error": repr(e)}
            print(f"    ERROR: {e}", flush=True)
        results.append(rec)
        if "shapley" in rec:
            print(f"    phi={rec['shapley']} v(empty)={rec['v_empty']}"
                  f" cf_missing={rec['cf_missing']}", flush=True)
        out_path.write_text(json.dumps(
            {"seed": args.seed, "res": args.res, "results": results},
            indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"saved -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
