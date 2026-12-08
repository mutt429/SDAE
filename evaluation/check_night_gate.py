# -*- coding: utf-8 -*-
"""Mechanical gate between night-pipeline stages.

Run automatically after the full physical baseline (run_thor_eval.py
--subset all) and before the full physical Shapley attribution
(run_shapley_thor.py --subset all). Fails (exit 1) if either:

  1. cf_code cache does not cover ALL clean tasks -- a missing cf plan
     would silently fall back to the real plan inside run_shapley_thor
     and corrupt v(DEC) / v(D+E);
  2. fewer than (n_clean - 6) baseline tasks finished with status "ok"
     -- a large-scale timeout/error pattern means a systemic issue that
     should be diagnosed before spending 15-20 h on 93 rollouts.

Usage (inside WSL):
  python3 evaluation/check_night_gate.py
"""
import json
import sys
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent

labels = {}
for f in ("golden_labels.json", "golden_labels_batch2.json"):
    labels.update(
        json.loads((EVAL / f).read_text(encoding="utf-8"))["tasks"])
clean = [k for k in labels if labels[k].get("feasible")]
print(f"clean (feasible) tasks: {len(clean)}")

ok = True

# --- check 1: cf_code cache completeness -------------------------------
cf_dir = EVAL / "results" / "cf_code"
missing_cf = [k for k in clean if not (cf_dir / f"{k}.py").exists()]
if missing_cf:
    ok = False
    print(f"GATE FAIL: {len(missing_cf)}/{len(clean)} cf_code plans missing:")
    print(f"    {missing_cf}")
    print("    -> rerun evaluation/run_eval.py --full --shapley all "
          "(or retry failed tasks) before starting Shapley")
else:
    print(f"cf_code cache: {len(clean)}/{len(clean)} present")

# --- check 2: baseline completeness -------------------------------------
thor_path = EVAL / "results" / "thor_all31.json"
if not thor_path.exists():
    ok = False
    print(f"GATE FAIL: baseline output {thor_path} not found")
else:
    thor = json.loads(thor_path.read_text(encoding="utf-8"))
    recs = {r["task"]: r for r in thor.get("results", [])}
    bad = [k for k in clean if recs.get(k, {}).get("status") != "ok"]
    n_ok = len(clean) - len(bad)
    gcrs = [recs[k]["GCR"] for k in clean
            if recs.get(k, {}).get("GCR") is not None]
    if n_ok < len(clean) - 6:
        ok = False
        print(f"GATE FAIL: only {n_ok}/{len(clean)} baseline tasks ok "
              f"(threshold {len(clean) - 6}); bad tasks:")
        for k in bad:
            r = recs.get(k, {})
            print(f"    {k}: status={r.get('status', 'MISSING')} "
                  f"error={r.get('error')}")
        print("    -> diagnose the physical runner before starting Shapley")
    else:
        mean_gcr = sum(gcrs) / len(gcrs) if gcrs else 0.0
        print(f"baseline: {n_ok}/{len(clean)} tasks ok, "
              f"mean GCR={mean_gcr:.3f} over {len(gcrs)} scored tasks")

if not ok:
    sys.exit(1)
print("GATE PASS: prerequisites verified, full physical Shapley may start")
