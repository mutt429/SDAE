# -*- coding: utf-8 -*-
"""Batch AI2-THOR physical-execution runner (SDAE paper revision).

For each selected task:
  1. compile executable_plan.py from the task's newest log dir (same recipe
     as scripts/execute_plan.py: imports + robots + floor + gt + connector +
     code_plan + no_trans + end_thread)
  2. run it as a subprocess (SMARTLLM_HEADLESS=1, SMARTLLM_RES, SMARTLLM_SEED)
  3. parse the metrics footer printed by end_thread.py:
        SR:x, TC:x, GCR:x, Exec:x, RU:x
        NAV_FAILURES:n robot->obj; ...
  4. save per-task log (evaluation/results/thor_logs/) + incremental JSON

Usage (inside WSL):
  python3 evaluation/run_thor_eval.py --subset validation
  python3 evaluation/run_thor_eval.py --subset all
  python3 evaluation/run_thor_eval.py --tasks FP6-T1 FP303-T4 --seed 1
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT))

from run_eval import dataset_task_list, find_log_dirs  # noqa: E402

# 7-task validation subset: covers robot count 1/2/3, serial groups 1/2/3,
# all skill families (Slice/Throw/Break/Open/Close/Switch/Pickup/Put),
# violation counts 0/1/3, high/low symbolic E2E, and the attribution tasks.
VALIDATION_TASKS = ["FP6-T1", "FP6-T3", "FP303-T4",
                    "FP15-T4", "FP414-T2", "FP209-T2", "FP201-T3"]

METRIC_RE = re.compile(r"SR:(\d+), TC:(\d+), GCR:([\d.]+), Exec:([\d.]+), RU:([-\d.]+)")
NAV_RE = re.compile(r"NAV_FAILURES:(\d+)(.*)")
TRANS_RE = re.compile(r"^(\d+) (\d+) (\d+)$", re.M)  # no_trans_gt max_trans no_trans


def compile_exec_file(log_dir: Path) -> Path:
    """Same recipe as scripts/execute_plan.py, ROOT-based paths."""
    executable_plan = ""
    executable_plan += (ROOT / "data/aithor_connect/imports_aux_fn.py").read_text() + "\n"
    log_data = (log_dir / "log.txt").read_text().splitlines(True)  # keep "\n"
    executable_plan += log_data[8] + "\n"                   # robots = [...]
    executable_plan += "floor_no = " + log_data[4][12:] + "\n\n"
    executable_plan += log_data[9]                          # ground_truth = [...]
    executable_plan += "no_trans_gt = " + log_data[10][8:]
    executable_plan += "max_trans = " + log_data[11][12:] + "\n"
    executable_plan += (ROOT / "data/aithor_connect/aithor_connect.py").read_text() + "\n"
    allocated_plan = (log_dir / "code_plan.py").read_text()
    # serial-group counter (append_trans_ctr semantics)
    brks = 0
    for cd in allocated_plan.split("\n\n"):
        if (cd and "def" not in cd and "threading.Thread" not in cd
                and "join" not in cd and cd[-1] == ")"):
            brks += 1
    executable_plan += allocated_plan + "\n"
    executable_plan += "no_trans = " + str(brks) + "\n"
    executable_plan += (ROOT / "data/aithor_connect/end_thread.py").read_text()
    out = log_dir / "executable_plan.py"
    out.write_text(executable_plan)
    return out


def run_task(key, log_dir, timeout, res, seed):
    t0 = time.time()
    exec_file = compile_exec_file(log_dir)
    env = dict(os.environ)
    env.update(SMARTLLM_HEADLESS="1", SMARTLLM_RES=str(res),
               SMARTLLM_SEED=str(seed), PYTHONUNBUFFERED="1")
    log_path = ROOT / "evaluation/results/thor_logs" / f"{key}_seed{seed}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    err = None
    with open(log_path, "w") as lf:
        p = subprocess.Popen([sys.executable, str(exec_file)],
                             stdout=lf, stderr=subprocess.STDOUT,
                             cwd=str(ROOT), env=env, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            err = f"timeout after {timeout}s"
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except Exception:
                p.kill()
            code = None
    duration = round(time.time() - t0, 1)
    text = log_path.read_text()
    rec = {"task": key, "seed": seed, "exit_code": code, "error": err,
           "duration_s": duration, "log": str(log_path)}
    m = METRIC_RE.search(text)
    if m:
        rec.update(SR=int(m[1]), TC=int(m[2]), GCR=float(m[3]),
                   Exec=float(m[4]), RU=float(m[5]))
    nv = NAV_RE.search(text)
    if nv:
        rec["nav_failures"] = int(nv[1])
        rec["nav_failure_detail"] = nv[2].strip()
    tm = TRANS_RE.search(text)
    if tm:
        rec["no_trans_gt"], rec["max_trans"], rec["no_trans"] = \
            [int(x) for x in tm.groups()]
    rec["nav_stall_switches"] = text.count("switching to goal node")
    rec["action_errors"] = text.count("exec_actions error")
    rec["n_arrived"] = text.count("arrived at goal")
    rec["n_nav_fail"] = text.count("NAV FAIL")
    rec["status"] = ("timeout" if err else
                     "ok" if (code == 0 and m) else "incomplete")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--subset", choices=["validation", "all"], default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--res", type=int, default=300)
    ap.add_argument("--timeout", type=int, default=1500)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    tasks = dataset_task_list()
    labels = json.loads((ROOT / "evaluation/golden_labels.json")
                        .read_text(encoding="utf-8"))["tasks"]
    labels.update(json.loads((ROOT / "evaluation/golden_labels_batch2.json")
                             .read_text(encoding="utf-8"))["tasks"])
    clean = [k for k in labels if labels[k].get("feasible")]

    if args.tasks:
        keys = args.tasks
    elif args.subset == "validation":
        keys = [k for k in VALIDATION_TASKS if k in clean]
    elif args.subset == "all":
        keys = clean
    else:
        keys = VALIDATION_TASKS

    out_path = Path(args.out) if args.out else \
        (ROOT / "evaluation/results/thor_results.json")
    results = []
    if out_path.exists():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8"))
            if old.get("seed") == args.seed and old.get("res") == args.res:
                done = {r["task"]: r for r in old.get("results", [])
                        if r.get("status") == "ok"}
                results = [done[k] for k in keys if k in done]
                print(f"resume: {len(results)} tasks already ok, "
                      f"{len(keys) - len(results)} to (re)run", flush=True)
        except Exception as e:
            print(f"resume: cannot parse {out_path} ({e!r}); starting fresh",
                  flush=True)
    todo = [k for k in keys
            if k not in {r["task"] for r in results}]
    logdirs = find_log_dirs(todo or keys, tasks)
    for i, k in enumerate(todo):
        print(f"[{i + 1}/{len(todo)}] {k} ...", flush=True)
        try:
            rec = run_task(k, logdirs[k], args.timeout, args.res, args.seed)
        except Exception as e:
            rec = {"task": k, "seed": args.seed, "exit_code": None,
                   "error": repr(e), "duration_s": 0.0, "status": "error"}
        results.append(rec)
        line = f"    {rec['status']} ({rec['duration_s']}s)"
        if rec.get("SR") is not None:
            line += (f" SR={rec['SR']} TC={rec['TC']} GCR={rec['GCR']}"
                     f" Exec={rec['Exec']} RU={rec['RU']}"
                     f" navfail={rec.get('nav_failures', '-')}"
                     f" stalls={rec['nav_stall_switches']}")
        print(line, flush=True)
        out_path.write_text(json.dumps(
            {"seed": args.seed, "res": args.res, "results": results},
            indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"saved -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
