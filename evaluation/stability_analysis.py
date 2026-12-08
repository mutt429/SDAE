"""Stability analysis: repeat-sampling consistency of the DEC (and ALLOC) stages.

Compares multiple DeepSeek runs (same floor plan, same prompt, temperature=0)
on:
  - text level: normalized code similarity (difflib)
  - structure level: extracted action sequences (skill, object) equality
  - metric level: symbolic-execution L0 metrics per sample
"""
import json
import sys
import difflib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from sdae_core import PlanParser, SymbolicExec
from run_eval import dataset_task_list, robots_for_task, load_task_env

EVAL = ROOT / "evaluation"


def samples_for(task_name, stage_file):
    """All log dirs for a task (across runs), newest first."""
    name = "_".join(task_name.split(" "))
    dirs = sorted([d for d in (ROOT / "logs").iterdir()
                   if d.is_dir() and d.name.startswith(name + "_plans")],
                  key=lambda d: d.name.split("_plans_")[-1], reverse=True)
    return [(d / stage_file).read_text(encoding="utf-8") for d in dirs], dirs


def norm_code(code):
    lines = [l.split("#")[0].rstrip() for l in code.splitlines()]
    return "\n".join(l for l in lines if l.strip())


def action_seq(code, robots):
    p = PlanParser(code, robots)
    if not p.ok:
        return None
    seq = []
    for st in p.subtasks:
        seq.append(tuple((s, tuple(a)) for s, r, a in st["actions"]))
    return tuple(seq)


def main():
    tasks = dataset_task_list()
    report = {}
    # tasks with >=2 samples from the repeat runs (FP6 x3, FP15 x2)
    candidates = [k for k in ("FP6-T1", "FP6-T2", "FP6-T3",
                              "FP15-T1", "FP15-T2", "FP15-T3",
                              "FP15-T4", "FP15-T5", "FP15-T6")]
    for key in candidates:
        T = tasks[key]
        import resources.robots as R
        robots = []
        for i, rid in enumerate(T["robot_ids"]):
            rob = dict(R.robots[rid - 1]); rob["name"] = f"robot{i+1}"
            robots.append(rob)
        dec_texts, dirs = samples_for(T["task"], "decomposed_plan.py")
        code_texts, _ = samples_for(T["task"], "code_plan.py")
        if len(dec_texts) < 2:
            continue
        entry = {"n_samples": len(dec_texts), "dates": [d.name.split("_plans_")[-1] for d in dirs]}

        # text similarity vs newest sample
        base = norm_code(dec_texts[0])
        entry["dec_text_similarity"] = [
            round(difflib.SequenceMatcher(None, base, norm_code(t)).ratio(), 3)
            for t in dec_texts[1:]]

        # structural equality of decomposition
        seqs = [action_seq(t, robots) for t in dec_texts]
        entry["dec_structure_identical"] = all(s == seqs[0] for s in seqs if s is not None)

        # allocated-plan structural equality
        cseqs = [action_seq(t, robots) for t in code_texts]
        entry["alloc_structure_identical"] = all(s == cseqs[0] for s in cseqs if s is not None)

        # metric level: L0 per sample
        env_dir = dirs[0]
        env = load_task_env(env_dir)
        metrics = []
        for t in code_texts:
            p = PlanParser(t, robots)
            if not p.ok:
                metrics.append(None); continue
            se = SymbolicExec(env["objects"], T["gt"], T["trans"], T["max_trans"])
            metrics.append(se.run(p))
        entry["L0_per_sample"] = metrics
        e2es = [m["E2E"] for m in metrics if m]
        entry["E2E_range"] = (min(e2es), max(e2es)) if e2es else None
        report[key] = entry
        print(f"{key}: n={entry['n_samples']} dec_sim={entry['dec_text_similarity']} "
              f"dec_same={entry['dec_structure_identical']} alloc_same={entry['alloc_structure_identical']} "
              f"E2E={[m['E2E'] if m else None for m in metrics]}")

    (EVAL / "results" / "stability.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")
    print("saved -> evaluation/results/stability.json")


if __name__ == "__main__":
    main()
