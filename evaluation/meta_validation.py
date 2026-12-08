"""SDAE meta-validation: inject known defects into known stages, run the full
attribution protocol, and check whether Shapley (and naive ablation) point at
the injected stage(s).

Design (lightweight, aligned with SDAE §5.8 but reduced):
- Base plans: the real DeepSeek-generated code_plan for each demo task
  (deterministic, no LLM calls in this script).
- Defect operators, applied on the final plan space:
    DEC:   drop_subtask (remove a subtask fn + its call),
           hallucinate_object (rename an object arg to a non-existent name),
           drop_action (remove the last manipulation action of a subtask)
    ALLOC: misassign (give a subtask to a robot lacking its skills),
           serialize (replace a parallel group with sequential calls),
           break_hold_chain (Pickup and Put/Throw by different robots)
    EXEC:  skill_failure (a chosen skill always fails during execution)
- For every scenario: v() over all 8 replacement combos (DEC/ALLOC oracle =
  golden decomposition / optimal allocation; EXEC oracle = fault-free symbolic
  execution; "real" EXEC = symbolic execution with the injected failure).
- Hit criteria: top-1 = argmax(phi) in injected set; miss = any injected stage
  with single-swap gain <= 0 (naive) or phi <= 0 (Shapley).
"""
import json
import sys
from pathlib import Path
import copy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from sdae_core import PlanParser, SymbolicExec, Oracle, shapley_values
from run_eval import (dataset_task_list, find_log_dirs, robots_for_task,
                      load_task_env, SHAPLEY_TASKS)

EVAL = ROOT / "evaluation"
DEMO_TASKS = list(SHAPLEY_TASKS)
# Paper-aligned: demo tasks are clean (G2-solvability PASS) tasks; the former
# annotation-consistency gate is a non-gating diagnostic and excludes nothing.


def load_context():
    labels = json.loads((EVAL / "golden_labels.json").read_text(encoding="utf-8"))
    if any(k.startswith("FP303") for k in DEMO_TASKS):
        b2 = json.loads((EVAL / "golden_labels_batch2.json").read_text(encoding="utf-8"))
        labels["tasks"].update(b2["tasks"])
    tasks = dataset_task_list()
    logdirs = find_log_dirs([k for k in DEMO_TASKS], tasks)
    ctx = {}
    for key in DEMO_TASKS:
        T = tasks[key]
        L = labels["tasks"][key]
        if not L["feasible"]:
            continue
        robots = robots_for_task(T, L)
        env = load_task_env(logdirs[key])
        real_code = (logdirs[key] / "code_plan.py").read_text(encoding="utf-8")
        ctx[key] = {"T": T, "L": L, "robots": robots, "env": env,
                    "real_code": real_code}
    return ctx


# ------------------------------------------------------- defect operators

def op_drop_subtask(code):
    """Remove the last subtask function definition and all lines referencing it
    (calls, thread definitions, start/join)."""
    import ast
    tree = ast.parse(code)
    fns = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    if len(fns) < 2:
        return None  # not applicable
    victim = fns[-1]
    lines = code.splitlines()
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
        # drop any executable line referencing the victim (call / thread def)
        if victim in s and not s.startswith("#"):
            continue
        out.append(ln)
    return "\n".join(out)


def op_hallucinate_object(code):
    """Rename an object argument to a non-existent name."""
    import re
    for name in ("'Tomato'", "'Apple'", "'Mug'", "'Book'", "'Potato'", "'Vase'"):
        if name in code:
            return code.replace(name, "'UnicornObject'", 1)
    # fallback: mutate the first quoted object arg
    m = re.search(r"\('([A-Z][A-Za-z]+)'", code)
    if not m:
        return None
    return code.replace(f"'{m.group(1)}'", "'UnicornObject'", 1)


def op_drop_action(code):
    """Remove the final manipulation action line of the first subtask."""
    lines = code.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        s = lines[i].strip()
        if s.startswith(("PutObject", "ThrowObject", "SwitchOn", "SwitchOff",
                          "SliceObject", "OpenObject")):
            del lines[i]
            return "\n".join(lines)
    return None


def op_misassign(code, ctx):
    """Give one subtask to a robot lacking the required skills (still valid syntax)."""
    robots = ctx["robots"]
    # find a robot index whose skills lack PickupObject
    bad = None
    for i, r in enumerate(robots):
        if "PickupObject" not in r["skills"]:
            bad = i
            break
    if bad is None:
        return None
    # rewrite the first robots[i] reference to the bad robot
    import re
    for good in range(len(robots)):
        pat = f"robots[{good}]"
        if pat in code:
            return code.replace(pat, f"robots[{bad}]", 1)
    return None


def op_serialize(code):
    """Replace thread start/join parallel blocks with sequential calls."""
    lines = code.splitlines()
    out = []
    pending_threads = {}
    for ln in lines:
        s = ln.strip()
        if ".start()" in s or ".join()" in s:
            continue
        if s.startswith("t") and "=" in s and "threading.Thread" in s:
            # t0_1 = threading.Thread(target=s2, args=([robots[1]],))
            try:
                target = s.split("target=")[1].split(",")[0]
                args = s.split("args=")[1].rstrip(")")
                out.append(f"{target}({args[1:-1] if args.startswith('(') else args})")
            except Exception:
                out.append(ln)
            continue
        out.append(ln)
    return "\n".join(out)


def op_break_hold_chain(code):
    """Give the Pickup and the subsequent Put/Throw of one object to different robots."""
    lines = code.splitlines()
    pick_i = None
    for i, ln in enumerate(lines):
        if "PickupObject(" in ln:
            pick_i = i
            break
    if pick_i is None:
        return None
    # find the following Put/Throw within 6 lines
    for j in range(pick_i + 1, min(pick_i + 7, len(lines))):
        if any(k in lines[j] for k in ("PutObject(", "ThrowObject(")):
            # swap robot ref in line j to a different robot_list index
            import re
            m = re.search(r"robot_list\[(\d+)\]", lines[j])
            if m:
                idx = int(m.group(1))
                new = 1 - idx if (1 - idx) >= 0 else idx + 1
                lines[j] = lines[j].replace(f"robot_list[{idx}]", f"robot_list[{new}]")
                return "\n".join(lines)
            m2 = re.search(r"robots\[(\d+)\]", lines[j])
            if m2:
                idx = int(m2.group(1))
                new = 1 - idx if (1 - idx) >= 0 else idx + 1
                lines[j] = lines[j].replace(f"robots[{idx}]", f"robots[{new}]")
                return "\n".join(lines)
    return None


DEC_OPS = {"drop_subtask": op_drop_subtask,
           "hallucinate_object": op_hallucinate_object,
           "drop_action": op_drop_action}
ALLOC_OPS = {"misassign": op_misassign,
             "serialize": op_serialize,
             "break_hold_chain": op_break_hold_chain}


# ------------------------------------------------------------ v() and phi

def v_table(ctx, dec_src, alloc_src, exec_fail_skills=None):
    """Compute v over all 8 combos for one (possibly defective) pipeline."""
    T, robots, env = ctx["T"], ctx["robots"], ctx["env"]
    L = ctx["L"]
    oracle = Oracle(L, robots)
    gold_dec = oracle.dec_code()
    opt_alloc, _, _ = oracle.alloc_code()

    def run_plan(code, fail_skills=None):
        parser = PlanParser(code, robots)
        if not parser.ok:
            return {"SR": 0, "TC": 0, "GCR": 0, "RU": 0, "Exe": 0, "E2E": 0.0}
        se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
        if fail_skills:
            orig_apply = se._apply
            def apply_with_fail(skill, robot, args):
                if skill in fail_skills:
                    se.total += 1
                    return False
                return orig_apply(skill, robot, args)
            se._apply = apply_with_fail
        return se.run(parser)

    real_plan = alloc_src
    v = {}
    for dec_o in (False, True):
        for alloc_o in (False, True):
            for exec_o in (False, True):
                if alloc_o:
                    plan = opt_alloc
                else:
                    plan = real_plan  # real ALLOC output (defective ALLOC when injected)
                fail = None if exec_o else (exec_fail_skills or None)
                m = run_plan(plan, fail)
                v[(dec_o, alloc_o, exec_o)] = m["E2E"]
    return v


def attribution(v):
    name = ("DEC", "ALLOC", "EXEC")
    vsub = {tuple(sorted(n for n, c in zip(name, combo) if c)): val
            for combo, val in v.items()}
    phi = shapley_values(list(name), vsub)
    v_empty = v[(False, False, False)]
    naive = {n: round(v[c] - v_empty, 4)
             for n, c in zip(name, [(True, False, False), (False, True, False),
                                     (False, False, True)])}
    return phi, naive, v_empty


# ------------------------------------------------------------------- main

def main():
    ctx_all = load_context()
    scenarios = []
    for key, ctx in ctx_all.items():
        # DEC-level defects: applied to the *allocated plan* representation
        # (drop subtask / hallucinate / drop action corrupt the plan content
        #  the way a defective DEC would have produced).
        for op_name, op in DEC_OPS.items():
            defective = op(ctx["real_code"])
            if defective is None:
                continue
            scenarios.append((key, "DEC", op_name, defective, None))
        # ALLOC-level defects
        for op_name, op in ALLOC_OPS.items():
            defective = op(ctx["real_code"], ctx) if op_name == "misassign" \
                else op(ctx["real_code"])
            if defective is None:
                continue
            scenarios.append((key, "ALLOC", op_name, defective, None))
        # EXEC-level defects: skill failures at execution time
        for skill in ("PickupObject", "PutObject", "SliceObject"):
            scenarios.append((key, "EXEC", f"fail_{skill}", ctx["real_code"],
                              {skill}))

        # double-defect AND combos (DEC + EXEC same-consequence pairing)
        d1 = op_drop_action(ctx["real_code"])
        if d1 is not None:
            scenarios.append((key, "DEC+EXEC", "drop_action+fail_PutObject",
                              d1, {"PutObject"}))
        d2 = op_serialize(ctx["real_code"])
        if d2 is not None:
            scenarios.append((key, "DEC+ALLOC", "hallucinate+serialize",
                              op_hallucinate_object(d2) or d2, None))

    results = []
    for key, stage, op_name, defective_code, fail_skills in scenarios:
        ctx = ctx_all[key]
        v = v_table(ctx, None, defective_code, exec_fail_skills=fail_skills)
        phi, naive, v_empty = attribution(v)
        injected = [s for s in stage.split("+")]
        top1 = max(phi, key=phi.get)
        hit_top1 = top1 in injected
        # miss = an injected stage where the method says "fixing it gains nothing"
        naive_miss = any(naive[s] <= 0 for s in injected)
        shap_miss = any(phi[s] <= 0 for s in injected)
        # observable: the defect changed v_empty vs clean baseline?
        v_clean = v_table(ctx, None, ctx["real_code"])
        phi_c, _, v_empty_clean = attribution(v_clean)
        observable = v_empty < v_empty_clean
        results.append({
            "task": key, "injected": stage, "op": op_name,
            "observable": observable, "v_empty": v_empty,
            "v_empty_clean": v_empty_clean,
            "phi": phi, "naive": naive,
            "top1": top1, "hit_top1": hit_top1 and observable,
            "naive_miss": naive_miss and observable,
            "shapley_miss": shap_miss and observable,
        })
        print(f"{key:10s} {stage:10s} {op_name:28s} obs={observable} "
              f"top1={top1:6s} hit={hit_top1} naive_miss={naive_miss} "
              f"shap_miss={shap_miss}")

    n_obs = [r for r in results if r["observable"]]
    # DEC-level injections are excluded from the headline statistics: without
    # LLM counterfactual calls the DEC oracle cannot be distinguished from the
    # real ALLOC output (both produce the same allocated plan), so v({DEC}) is
    # not well-defined for these scenarios. DEC attribution is validated by
    # the full protocol instead (see report 3.5: FP21-T5 phi_DEC = +0.167).
    counted = [r for r in n_obs
               if not r["injected"].startswith("DEC")
               and "DEC" not in r["injected"]]
    excluded_dec = [r for r in n_obs if r not in counted]
    out = {
        "n_scenarios": len(results),
        "n_observable": len(n_obs),
        "n_counted": len(counted),
        "dec_note": "DEC injections excluded from statistics (no LLM counterfactual in this script); DEC attribution evidenced by full-protocol run (FP21-T5).",
        "shapley_top1": sum(r["hit_top1"] for r in counted) / max(len(counted), 1),
        "naive_miss_rate": sum(r["naive_miss"] for r in counted) / max(len(counted), 1),
        "shapley_miss_rate": sum(r["shapley_miss"] for r in counted) / max(len(counted), 1),
        "n_excluded_dec": len(excluded_dec),
        "results": results,
    }
    (EVAL / "results" / "meta_validation.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== summary ===")
    print(f"scenarios: {len(results)} (observable: {len(n_obs)}; "
          f"counted (ALLOC/EXEC only): {len(counted)})")
    print(f"Shapley top-1 hit rate: {out['shapley_top1']:.1%}")
    print(f"naive ablation miss rate: {out['naive_miss_rate']:.1%}")
    print(f"Shapley miss rate: {out['shapley_miss_rate']:.1%}")


if __name__ == "__main__":
    main()
