# -*- coding: utf-8 -*-
"""Repeat-sampling rounds for the LLM-sampling-stability check (physical semantics).

Round r (r = 1, 2):
  1. Re-run scripts/run_llm.py for every floor plan (DeepSeek, temperature=0,
     same prompts as the original pipeline) -> fresh real plans under
     logs/{task}_plans_{date}/. find_log_dirs() picks the newest dir, so the
     fresh real plan is picked up automatically.
  2. Re-run run_shapley_thor.py with --seed r: 3 THOR rollouts per task
     (real = fresh plan; cf/opt reference programs stay fixed files), symbolic
     cells recomputed offline, full v-table + Shapley per task.
     Logs land in thor_logs/{key}__{variant}_seed{r}.log (no clash with seed 0
     or the injection logs {key}__inj_*).

Usage (inside WSL, from project root):
  python3 evaluation/run_resampling.py --round 1
  python3 evaluation/run_resampling.py --round 2
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOORS = [6, 15, 21, 201, 209, 303, 414]


def run(cmd, log_name):
    print(f"\n=== {log_name}: {' '.join(map(str, cmd))}", flush=True)
    p = subprocess.run([str(c) for c in cmd], cwd=str(ROOT))
    if p.returncode != 0:
        print(f"!!! {log_name} exited with {p.returncode}", flush=True)
        sys.exit(p.returncode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, choices=[1, 2])
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--skip-gen", action="store_true",
                    help="skip LLM regeneration (plans already generated)")
    args = ap.parse_args()
    r = args.round
    out = ROOT / "evaluation" / "results" / f"shapley_thor_all31_s{r}.json"

    if not args.skip_gen:
        for fp in FLOORS:
            run([sys.executable, "scripts/run_llm.py", "--floor-plan", fp],
                f"LLM generation FloorPlan{fp}")

    run([sys.executable, "evaluation/run_shapley_thor.py",
         "--subset", "all", "--seed", r,
         "--out", out, "--timeout", args.timeout],
        f"Shapley THOR round s{r}")

    import json
    d = json.loads(out.read_text(encoding="utf-8"))
    n = len(d.get("results", []))
    ok = sum(1 for x in d["results"] if "shapley" in x)
    print(f"\nround s{r} done: {n} tasks, {ok} with shapley -> {out}", flush=True)


if __name__ == "__main__":
    main()
