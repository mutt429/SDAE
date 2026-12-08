# -*- coding: utf-8 -*-
"""Migrate evaluation/results/*.json from the 3-gate naming (G1/G2/G3) to the
paper-aligned 2-gate naming:
  G3 (solvability)        -> G2   (paper Tab.4 G2 可解性)
  G2 (annotation consist.) -> annot_consistency (non-gating diagnostic)
  g3_reason               -> g2_reason
Also perturbation.json: 'G2' key -> 'annot_consistency'.
Values are preserved unchanged; only keys are relabelled.
"""
import json
from pathlib import Path

EVAL = Path(__file__).resolve().parent
RESULTS = EVAL / "results"


def migrate_results():
    p = RESULTS / "results.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    gates = d.get("gates", {})
    for key, entry in gates.items():
        old_g2 = entry.pop("G2", None)   # old G2 = annotation consistency
        if "G3" in entry:
            entry["G2"] = entry.pop("G3")          # solvability -> paper G2
        if old_g2 is not None:
            entry["annot_consistency"] = old_g2
        if "g3_reason" in entry:
            entry["g2_reason"] = entry.pop("g3_reason")
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False, default=str),
                 encoding="utf-8")
    n_g2 = sum(1 for e in gates.values() if e.get("G2") == "PASS")
    n_fail = sum(1 for e in gates.values() if e.get("G2") == "FAIL")
    n_ac = sum(1 for e in gates.values() if e.get("annot_consistency") == "FAIL")
    print(f"results.json: G2(solvability) PASS={n_g2} FAIL={n_fail}, "
          f"annot_consistency FAIL(diagnostic)={n_ac}")


def migrate_perturbation():
    p = RESULTS / "perturbation.json"
    if not p.exists():
        print("perturbation.json: not found, skip")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    changed = 0
    for task, modes in d.items():
        if not isinstance(modes, dict) or "perturbations" not in modes:
            continue
        for mode, res in modes["perturbations"].items():
            if isinstance(res, dict) and "G2" in res:
                res["annot_consistency"] = res.pop("G2")
                changed += 1
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False, default=str),
                 encoding="utf-8")
    print(f"perturbation.json: {changed} entries relabelled G2->annot_consistency")


if __name__ == "__main__":
    migrate_results()
    migrate_perturbation()
