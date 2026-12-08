# -*- coding: utf-8 -*-
"""Physical-semantics meta-validation (SDAE paper revision).

Injects known stage-level defects into the real pipeline of three fully
goal-solving tasks and checks whether the physical-semantics attribution
protocol points at the injected stage(s).

Semantics (mirrors run_shapley_thor.py):
  real EXEC   = AI2-THOR rollout (navigation + physics + injected faults)
  oracle EXEC = symbolic executor (ideal-execution reference)
  DEC oracle  = golden decomposition -> LLM realloc (cached cf_code)
  ALLOC oracle= programmatic optimal allocation (Oracle.alloc_code)

v-table for a scenario (S = stages replaced by oracle):
  v({})      = THOR_f(real*)   v({EXEC})   = SYM(real*)
  v({DEC})   = THOR_f(cf)      v({D,E})    = SYM(cf)
  v({ALLOC}) = THOR_f(opt)     v({A,E})    = SYM(opt)
  v({D,A})   = THOR_f(opt)     v({D,A,E})  = SYM(opt)

THOR_f = physical rollout under the scenario's executor condition:
- content-defect scenarios (DEC/ALLOC injections) have a fault-free executor,
  so the cf/opt rollouts are reused from the main experiment
  (shapley_thor_all31_v2.json -- deterministic plan files, same rollout);
- EXEC-fault scenarios keep the faulty executor under every plan swap (the
  fault lives in the *real executor*, which stays real unless EXEC is
  replaced), so all three THOR cells are fresh faulty rollouts driven by the
  INJECT_FAIL_SKILLS env hook in aithor_connect.py (default off).

Defect operators (adapted from evaluation/meta_validation.py to the code
shapes of the three physical demo tasks; semantics unchanged):
- hallucinate_object: ALL occurrences of one real object name are renamed to
  a non-existent name (a single GoToObject-level rename is physically
  harmless because forceAction manipulation bypasses range checks).
- drop_subtask: the last subtask fn + every line referencing it, INCLUDING
  the start()/join() wiring of its thread (dangling refs crash the rollout
  instead of failing gracefully).
- drop_action: removes the final manipulation action line (unchanged).
- break_hold_chain: the robot reference of the first Put/Throw after a
  Pickup is swapped to a different existing robot (the +6-line window of the
  old op never reaches the Put on these plans because of interleaved
  comments).
- misassign: unchanged (first robots[i] -> skill-mismatched robot).
- serialize: not exercised -- on the three demo tasks it is either a no-op
  (no parallel groups) or provably unobservable (RU already at the floor).

EXEC faults are injected per task on two skills that actually occur in the
plan's action queue (FP6-T1: PickupObject/PutObject; FP414-T1:
ToggleObjectOn/ToggleObjectOff; FP303-T4: ToggleObjectOn/OpenObject).

Usage (inside WSL / bash):
  python3 evaluation/meta_validation_phys.py            # all scenarios
  python3 evaluation/meta_validation_phys.py --dry-run  # print the matrix
Log-level resume: completed rollouts (log footer present) are reused.
Output: evaluation/results/meta_validation_phys.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from run_eval import dataset_task_list, find_log_dirs, robots_for_task  # noqa
from sdae_core import PlanParser, SymbolicExec, Oracle, shapley_values, \
    load_task_env  # noqa
from run_thor_eval import run_task, METRIC_RE  # noqa

EVAL = ROOT / "evaluation"
RESULTS = EVAL / "results"
WORK = RESULTS / "thor_meta_inj"
NAME = ("DEC", "ALLOC", "EXEC")

TASKS = ["FP6-T1", "FP414-T1", "FP303-T4"]
# ground truth is empty -> GCR is vacuously 1, content defects unobservable
GOAL_FREE = {"FP414-T1"}
EXEC_FAULTS = {
    "FP6-T1": [("fail_PickupObject", {"PickupObject"}),
               ("fail_PutObject", {"PutObject"})],
    "FP414-T1": [("fail_ToggleObjectOn", {"ToggleObjectOn"}),
                 ("fail_ToggleObjectOff", {"ToggleObjectOff"})],
    "FP303-T4": [("fail_ToggleObjectOn", {"ToggleObjectOn"}),
                 ("fail_OpenObject", {"OpenObject"})],
}


# ----------------------------------------------------- adapted operators

def op_hallucinate_object(code):
    """Rename ALL occurrences of one real object arg to a non-existent name."""
    for name in ("'Tomato'", "'Apple'", "'Mug'", "'Book'", "'Potato'",
                 "'Vase'", "'Faucet'", "'LightSwitch'"):
        if name in code:
            return code.replace(name, "'UnicornObject'"), name.strip("'")
    return None, None


def op_drop_subtask(code):
    """Remove the last subtask fn, its call, its thread wiring and joins."""
    import ast
    import re as _re
    tree = ast.parse(code)
    fns = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    if len(fns) < 2:
        return None
    victim = fns[-1]
    lines = code.splitlines()
    # thread vars spawned from the victim fn (to drop their start/join too)
    thread_vars = []
    for ln in lines:
        s = ln.strip()
        if "threading.Thread" in s and f"target={victim}" in s:
            m = _re.match(r"(\w+)\s*=", s)
            if m:
                thread_vars.append(m.group(1))
    out, skipping = [], False
    for ln in lines:
        if ln.startswith(f"def {victim}("):
            skipping = True
            continue
        if skipping and ln and not ln[0].isspace():
            skipping = False
        if skipping:
            continue
        s = ln.strip()
        if s.startswith("#"):
            out.append(ln)
            continue
        if victim in s:
            continue
        if any(tv in s for tv in thread_vars):
            continue
        out.append(ln)
    return "\n".join(out)


def op_drop_action(code):
    """Remove the final manipulation action line of the plan (unchanged op)."""
    lines = code.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        s = lines[i].strip()
        if s.startswith(("PutObject", "ThrowObject", "SwitchOn", "SwitchOff",
                         "SliceObject", "OpenObject")):
            del lines[i]
            return "\n".join(lines)
    return None


def op_break_hold_chain(code, n_robots):
    """Give the Pickup and the following Put/Throw to different robots.

    The Put/Throw's robot reference is swapped to a different existing robot
    (global `robots[...]`), so the receiving robot does not hold the object
    and the action fails gracefully at execution time.
    """
    import re as _re
    lines = code.splitlines()
    pick_i = None
    for i, ln in enumerate(lines):
        if "PickupObject(" in ln:
            pick_i = i
            break
    if pick_i is None:
        return None
    for j in range(pick_i + 1, len(lines)):
        if any(k in lines[j] for k in ("PutObject(", "ThrowObject(")):
            m = _re.search(r"robot_list\[(\d+)\]", lines[j])
            if m:
                idx = int(m.group(1))
                alt = (idx + 1) % max(n_robots, 2)
                lines[j] = lines[j].replace(
                    f"robot_list[{idx}]", f"robots[{alt}]")
                return "\n".join(lines)
            m2 = _re.search(r"robots\[(\d+)\]", lines[j])
            if m2:
                idx = int(m2.group(1))
                alt = (idx + 1) % max(n_robots, 2)
                lines[j] = lines[j].replace(
                    f"robots[{idx}]", f"robots[{alt}]")
                return "\n".join(lines)
            return None
    return None


def op_misassign(code, robots):
    """Give one subtask to a robot lacking the required skill (unchanged op)."""
    bad = None
    for i, r in enumerate(robots):
        if "PickupObject" not in r["skills"]:
            bad = i
            break
    if bad is None:
        return None
    for good in range(len(robots)):
        pat = f"robots[{good}]"
        if pat in code and good != bad:
            return code.replace(pat, f"robots[{bad}]", 1)
    return None


# ------------------------------------------------------------- helpers

def symbolic_score(code, robots, env, T):
    parser = PlanParser(code, robots)
    if not parser.ok:
        return {"GCR": 0, "RU": 0, "Exe": 0, "E2E": 0.0}
    se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
    m = se.run(parser)
    return {k: m[k] for k in ("GCR", "RU", "Exe", "E2E")}


def thor_run(tag, code, logdir, fail_skills, timeout, res, seed):
    """One physical rollout with log-level resume; returns metrics or None."""
    log_path = RESULTS / "thor_logs" / f"{tag}_seed{seed}.log"
    if log_path.exists():
        text = log_path.read_text()
        m = METRIC_RE.search(text)
        if m:
            return {"GCR": float(m[3]), "RU": float(m[5]), "Exe": float(m[4]),
                    "E2E": round((float(m[3]) + float(m[5]) + float(m[4])) / 3, 4),
                    "status": "reused", "duration_s": None,
                    "injected_faults": text.count("INJECTED EXEC FAULT:")}
    workdir = WORK / tag
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "log.txt").write_text((logdir / "log.txt").read_text())
    (workdir / "code_plan.py").write_text(code)
    if fail_skills:
        os.environ["INJECT_FAIL_SKILLS"] = ",".join(sorted(fail_skills))
    try:
        rec = run_task(tag, workdir, timeout, res, seed)
    finally:
        os.environ.pop("INJECT_FAIL_SKILLS", None)
    info = {"status": rec.get("status"), "duration_s": rec.get("duration_s"),
            "error": rec.get("error"), "log": rec.get("log")}
    if rec.get("GCR") is not None:
        info.update({"GCR": rec["GCR"], "RU": rec["RU"], "Exe": rec["Exec"],
                     "E2E": round((rec["GCR"] + rec["RU"] + rec["Exec"]) / 3, 4)})
        try:
            info["injected_faults"] = rec["log"] and \
                Path(rec["log"]).read_text().count("INJECTED EXEC FAULT:")
        except Exception:
            info["injected_faults"] = None
    return info if info.get("GCR") is not None else info


def thor_e2e(m):
    if m is None or m.get("GCR") is None:
        return 0.0, {"GCR": 0, "RU": 0, "Exe": 0, "status": "failed"}
    return m["E2E"], {"GCR": m["GCR"], "RU": m["RU"], "Exe": m["Exe"],
                      "status": m.get("status")}


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--res", type=int, default=300)
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    assert "INJECT_FAIL_SKILLS" not in os.environ, \
        "refusing to start: INJECT_FAIL_SKILLS is set in the environment"

    tasks = dataset_task_list()
    labels = json.loads((EVAL / "golden_labels.json")
                        .read_text(encoding="utf-8"))["tasks"]
    labels.update(json.loads(
        (EVAL / "golden_labels_batch2.json").read_text(encoding="utf-8"))["tasks"])
    logdirs = find_log_dirs(TASKS, tasks)

    base = json.loads((RESULTS / "shapley_thor_all31_v2.json")
                      .read_text(encoding="utf-8"))
    assert base["seed"] == args.seed and base["res"] == args.res
    v2 = {r["task"]: r for r in base["results"]}

    ctx = {}
    for key in TASKS:
        T, L = tasks[key], labels[key]
        robots = robots_for_task(T, L)
        env = load_task_env(logdirs[key])
        real_code = (logdirs[key] / "code_plan.py").read_text(encoding="utf-8")
        cf_code = (RESULTS / "cf_code" / f"{key}.py").read_text(encoding="utf-8")
        oracle = Oracle(L, robots)
        opt_code, _, _ = oracle.alloc_code()
        b = v2[key]["thor_scores"]
        ctx[key] = {
            "T": T, "robots": robots, "env": env, "logdir": logdirs[key],
            "real": real_code, "cf": cf_code, "opt": opt_code,
            # clean main-experiment THOR cells (content scenarios reuse these)
            "v2_thor_cf": {k: b["cf"][k] for k in ("GCR", "RU", "Exe", "E2E")},
            "v2_thor_opt": {k: b["opt"][k] for k in ("GCR", "RU", "Exe", "E2E")},
            "v2_empty": v2[key]["v_table"]["none"]["E2E"],
        }

    # ------------------------------------------------ scenario matrix
    scenarios, skipped = [], []

    for key in TASKS:
        c = ctx[key]
        n_rob = len(c["robots"])
        if key not in GOAL_FREE:
            code, obj = op_hallucinate_object(c["real"])
            if code:
                scenarios.append((key, "DEC", "hallucinate_object", code, None))
            # DEC drop_subtask
            code = op_drop_subtask(c["real"])
            if code:
                scenarios.append((key, "DEC", "drop_subtask", code, None))
            else:
                skipped.append((key, "DEC", "drop_subtask",
                                "plan has a single subtask"))
            # DEC drop_action
            code = op_drop_action(c["real"])
            if code:
                scenarios.append((key, "DEC", "drop_action", code, None))
            # ALLOC break_hold_chain
            code = op_break_hold_chain(c["real"], n_rob)
            if code:
                scenarios.append((key, "ALLOC", "break_hold_chain", code, None))
            else:
                skipped.append((key, "ALLOC", "break_hold_chain",
                                "no PickupObject followed by Put/Throw"))
            # ALLOC misassign
            code = op_misassign(c["real"], c["robots"])
            if code:
                scenarios.append((key, "ALLOC", "misassign", code, None))
            else:
                skipped.append((key, "ALLOC", "misassign",
                                "no skill-mismatched robot available"))
        else:
            for op in ("hallucinate_object", "drop_subtask", "drop_action"):
                skipped.append((key, "DEC", op,
                                "goal-free task: GCR vacuous, content defects "
                                "cannot lower the score"))
            for op in ("break_hold_chain", "misassign"):
                skipped.append((key, "ALLOC", op, "not applicable / goal-free"))
        skipped.append((key, "ALLOC", "serialize",
                        "no parallel groups (no-op) or RU already at floor 0 "
                        "-- provably unobservable on this task"))
        # EXEC faults
        for op_name, skills in EXEC_FAULTS[key]:
            scenarios.append((key, "EXEC", op_name, c["real"], skills))

    print(f"scenario matrix: {len(scenarios)} runnable, {len(skipped)} skipped",
          flush=True)
    for key, stage, op, why in skipped:
        print(f"  skip {key:10s} {stage:6s} {op:20s} {why}", flush=True)
    for key, stage, op, _, fs in scenarios:
        print(f"  run  {key:10s} {stage:6s} {op:20s}"
              + (f" faults={sorted(fs)}" if fs else ""), flush=True)
    if args.dry_run:
        return

    out_path = RESULTS / "meta_validation_phys.json"
    results = []
    for i, (key, stage, op_name, defective, fail_skills) in enumerate(scenarios):
        c = ctx[key]
        print(f"[{i + 1}/{len(scenarios)}] {key} {stage} {op_name}", flush=True)
        rollouts = {}

        if fail_skills:
            # EXEC-fault scenario: the faulty executor stays real under
            # every plan swap -> all three THOR cells are fresh faulty runs
            tag = f"{key}__inj_{op_name}"
            m = thor_run(tag, c["real"], c["logdir"], fail_skills,
                         args.timeout, args.res, args.seed)
            rollouts["real"] = m
            v_empty, comp_real = thor_e2e(m)
            m = thor_run(f"{tag}__cf", c["cf"], c["logdir"], fail_skills,
                         args.timeout, args.res, args.seed)
            rollouts["cf"] = m
            v_dec, comp_dec = thor_e2e(m)
            m = thor_run(f"{tag}__opt", c["opt"], c["logdir"], fail_skills,
                         args.timeout, args.res, args.seed)
            rollouts["opt"] = m
            v_alloc, comp_alloc = thor_e2e(m)
            sym_real = symbolic_score(c["real"], c["robots"], c["env"], c["T"])
        else:
            # content-defect scenario: fault-free executor; cf/opt reuse the
            # main-experiment rollouts (identical deterministic plan files)
            tag = f"{key}__inj_{op_name}"
            m = thor_run(tag, defective, c["logdir"], None,
                         args.timeout, args.res, args.seed)
            rollouts["real"] = m
            v_empty, comp_real = thor_e2e(m)
            v_dec, comp_dec = (c["v2_thor_cf"]["E2E"],
                               {k: c["v2_thor_cf"][k] for k in ("GCR", "RU", "Exe")})
            rollouts["cf"] = {"status": "reused-v2"}
            v_alloc, comp_alloc = (c["v2_thor_opt"]["E2E"],
                                   {k: c["v2_thor_opt"][k] for k in ("GCR", "RU", "Exe")})
            rollouts["opt"] = {"status": "reused-v2"}
            sym_real = symbolic_score(defective, c["robots"], c["env"], c["T"])

        sym_cf = symbolic_score(c["cf"], c["robots"], c["env"], c["T"])
        sym_opt = symbolic_score(c["opt"], c["robots"], c["env"], c["T"])

        vsub = {
            (): v_empty,
            ("DEC",): v_dec,
            ("ALLOC",): v_alloc,
            ("ALLOC", "DEC"): v_alloc,
            ("EXEC",): sym_real["E2E"],
            ("DEC", "EXEC"): sym_cf["E2E"],
            ("ALLOC", "EXEC"): sym_opt["E2E"],
            ("ALLOC", "DEC", "EXEC"): sym_opt["E2E"],
        }
        v_table = {"none": v_empty, "DEC": v_dec, "ALLOC": v_alloc,
                   "DEC+ALLOC": v_alloc, "EXEC": sym_real["E2E"],
                   "DEC+EXEC": sym_cf["E2E"], "ALLOC+EXEC": sym_opt["E2E"],
                   "DEC+ALLOC+EXEC": sym_opt["E2E"]}
        phi = shapley_values(list(NAME), vsub)
        naive = {n: round(vsub[tuple(sorted([n]))] - v_empty, 4)
                 for n in NAME}

        observable = v_empty < c["v2_empty"] - 1e-9
        top1 = max(phi, key=phi.get)
        best = max(phi.values())
        rec = {
            "task": key, "injected": stage, "op": op_name,
            "observable": observable,
            "v_empty": round(v_empty, 4), "v_empty_clean": c["v2_empty"],
            "v_table": v_table,
            "components": {"none": comp_real, "DEC": comp_dec,
                           "ALLOC": comp_alloc,
                           "EXEC": {k: sym_real[k] for k in ("GCR", "RU", "Exe")}},
            "phi": phi, "naive": naive, "top1": top1,
            "hit_top1_strict": observable and top1 == stage,
            "hit_top1_tie": observable and phi[stage] >= best - 1e-9,
            "naive_miss": observable and naive[stage] <= 0,
            "shapley_miss": observable and phi[stage] <= 0,
            "rollouts": rollouts,
        }
        results.append(rec)
        print(f"    obs={observable} v_empty={v_empty:.4f} "
              f"(clean {c['v2_empty']:.4f}) phi={phi} naive={naive} "
              f"top1={top1} hit={rec['hit_top1_strict']}", flush=True)
        out_path.write_text(json.dumps(
            {"seed": args.seed, "res": args.res, "timeout": args.timeout,
             "results": results,
             "skipped": [{"task": k, "stage": s, "op": o, "reason": w}
                         for k, s, o, w in skipped]},
            indent=2, ensure_ascii=False), encoding="utf-8")

    obs = [r for r in results if r["observable"]]
    exec_obs = [r for r in obs if r["injected"] == "EXEC"]
    content_obs = [r for r in obs if r["injected"] != "EXEC"]

    def rate(rs, f):
        return round(sum(f(r) for r in rs) / max(len(rs), 1), 4)

    summary = {
        "n_scenarios": len(results),
        "n_observable": len(obs),
        "n_not_observable": len(results) - len(obs),
        "shapley_top1_strict": rate(obs, lambda r: r["hit_top1_strict"]),
        "shapley_top1_tie": rate(obs, lambda r: r["hit_top1_tie"]),
        "naive_miss_rate": rate(obs, lambda r: r["naive_miss"]),
        "shapley_miss_rate": rate(obs, lambda r: r["shapley_miss"]),
        "exec_only": {
            "n": len(exec_obs),
            "top1_strict": rate(exec_obs, lambda r: r["hit_top1_strict"]),
            "shapley_miss": rate(exec_obs, lambda r: r["shapley_miss"]),
        },
        "content_only": {
            "n": len(content_obs),
            "top1_strict": rate(content_obs, lambda r: r["hit_top1_strict"]),
            "top1_tie": rate(content_obs, lambda r: r["hit_top1_tie"]),
            "shapley_miss": rate(content_obs, lambda r: r["shapley_miss"]),
            "note": "DEC/ALLOC injections share the plan-replacement channel: "
                    "both oracles produce complete clean plans, so top-1 may "
                    "fall on either stage; EXEC attribution stays ~0.",
        },
    }
    out = json.loads(out_path.read_text(encoding="utf-8"))
    out["summary"] = summary
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False),
                        encoding="utf-8")

    print("\n=== summary ===", flush=True)
    print(f"scenarios: {len(results)} (observable {len(obs)}, "
          f"not observable {len(results) - len(obs)})", flush=True)
    print(f"Shapley top-1 (strict): {summary['shapley_top1_strict']:.1%}"
          f"  (tie-tolerant: {summary['shapley_top1_tie']:.1%})", flush=True)
    print(f"naive miss rate: {summary['naive_miss_rate']:.1%}", flush=True)
    print(f"Shapley miss rate: {summary['shapley_miss_rate']:.1%}", flush=True)
    print(f"EXEC-only: n={exec_obs and len(exec_obs)} "
          f"top1={summary['exec_only']['top1_strict']:.1%}", flush=True)
    print(f"saved -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
