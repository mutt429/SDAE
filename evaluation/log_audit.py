# -*- coding: utf-8 -*-
"""Log audit: verify the three physical-execution failure modes claimed in 2.4.5.

Sources of truth:
- shapley_thor_all31_v2.json / _s1.json / _s2.json: per-rollout thor_raw
  {status, duration_s, nav_failures, nav_stall_switches, exit_code, error}
- thor_logs/*.log: metrics footer (SR/TC/GCR/Exec/RU), NAV_FAILURES footer,
  NAV FAIL events, stall switches, exec_actions error counts.

Outputs evaluation/results/log_audit.json + printed summary.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "evaluation/results"
LOGS = RES / "thor_logs"

METRIC_RE = re.compile(r"SR:(\d+), TC:(\d+), GCR:([\d.]+), Exec:([\d.]+), RU:([\d.\-]+)")
NAV_RE = re.compile(r"NAV_FAILURES:(\d+)\s*(.*)")

ROUNDS = {"s0": RES / "shapley_thor_all31_v2.json",
          "s1": RES / "shapley_thor_all31_s1.json",
          "s2": RES / "shapley_thor_all31_s2.json"}

# ---------- 1. authoritative per-rollout records ----------
rollouts = []  # (round, task, variant, status, duration_s, exit_code, error, nav, switches)
for rnd, path in ROUNDS.items():
    d = json.loads(path.read_text(encoding="utf-8"))
    for t in d["results"]:
        if "thor_raw" not in t:
            continue
        for v, raw in t["thor_raw"].items():
            rollouts.append({"round": rnd, "task": t["task"], "variant": v,
                             "status": raw.get("status"),
                             "duration_s": raw.get("duration_s"),
                             "exit_code": raw.get("exit_code"),
                             "error": raw.get("error"),
                             "nav_failures": raw.get("nav_failures"),
                             "nav_switches": raw.get("nav_stall_switches")})

# ---------- 2. parse all logs ----------
logdata = {}
for p in sorted(LOGS.glob("FP*__*_seed*.log")):
    m = re.match(r"(FP[\w-]+)__(real|cf|opt)_seed(\d)\.log", p.name)
    if not m:
        continue
    task, variant, seed = m.group(1), m.group(2), int(m.group(3))
    text = p.read_text(errors="replace")
    mm = METRIC_RE.search(text)
    nv = NAV_RE.search(text)
    logdata[(task, variant, seed)] = {
        "gcr": float(mm.group(3)) if mm else None,
        "exe": float(mm.group(4)) if mm else None,
        "ru": float(mm.group(5)) if mm else None,
        "sr": int(mm.group(1)) if mm else None,
        "nav_fail": int(nv.group(1)) if nv else 0,
        "nav_fail_events": text.count("NAV FAIL"),
        "stall_switches": text.count("switching to goal node"),
        "action_errors": text.count("exec_actions error"),
        "has_footer": bool(mm),
        "lines": text.count("\n") + 1,
    }

SEED2ROUND = {0: "s0", 1: "s1", 2: "s2"}

# ---------- 3. failure inventory ----------
print("=" * 70)
print("A. 失败 rollout 清单（无指标行的 15 个格子，权威记录口径）")
failures = [r for r in rollouts if r["status"] in ("timeout", "incomplete")]
for r in sorted(failures, key=lambda x: (x["round"], x["task"], x["variant"])):
    print(f"  {r['round']} {r['task']:<9} {r['variant']:<4} status={r['status']:<10}"
          f" dur={r['duration_s']}s exit={r['exit_code']} err={r['error']}")
by_mode = defaultdict(int)
for r in failures:
    by_mode[(r["round"], r["status"])] += 1
print("  小计:", dict(by_mode))
print(f"  总计 {len(failures)} 个失败格子："
      f"timeout {sum(1 for r in failures if r['status']=='timeout')}, "
      f"crash(incomplete) {sum(1 for r in failures if r['status']=='incomplete')}")

# ---------- 4. duration stats ----------
print("=" * 70)
print("B. 执行时长（权威记录，仅新鲜运行有 duration）")
durs = [r["duration_s"] for r in rollouts if r["duration_s"] is not None]
durs_sorted = sorted(durs)
n = len(durs)
med = durs_sorted[n // 2] if n % 2 else (durs_sorted[n // 2 - 1] + durs_sorted[n // 2]) / 2
print(f"  有时长记录的 rollout: {n}/{len(rollouts)}")
print(f"  总时长 {sum(durs)/3600:.1f} h；中位数 {med:.0f} s；"
      f"max {max(durs):.0f} s (超时被杀)")
per_round = defaultdict(list)
for r in rollouts:
    if r["duration_s"] is not None:
        per_round[r["round"]].append(r["duration_s"])
for rnd, ds in per_round.items():
    ds2 = sorted(ds)
    m2 = ds2[len(ds) // 2]
    print(f"  {rnd}: n={len(ds)} 总 {sum(ds)/3600:.1f}h 中位 {m2:.0f}s")

# ---------- 5. nav failures ----------
print("=" * 70)
print("C. 导航失败（日志 NAV_FAILURES 统计行，仅完成 rollout）")
for variant in ("real", "cf", "opt"):
    tot = sum(l["nav_fail"] for (t, v, s), l in logdata.items()
              if v == variant and l["has_footer"])
    nlogs = sum(1 for (t, v, s), l in logdata.items() if v == variant and l["has_footer"])
    affected = sum(1 for (t, v, s), l in logdata.items()
                   if v == variant and l["has_footer"] and l["nav_fail"] > 0)
    print(f"  {variant}: {tot} 次导航失败 / {nlogs} 个完成 rollout，{affected} 个 rollout 有失败")
# real per task
per_task = defaultdict(int)
for (t, v, s), l in logdata.items():
    if v == "real" and l["has_footer"]:
        per_task[t] += l["nav_fail"]
top = sorted(per_task.items(), key=lambda kv: -kv[1])[:10]
print("  real 侧 Top10 任务:", top)
# per round (real)
per_round_real = defaultdict(int)
for (t, v, s), l in logdata.items():
    if v == "real" and l["has_footer"]:
        per_round_real[SEED2ROUND[s]] += l["nav_fail"]
print("  real 侧按轮:", dict(per_round_real))

# ---------- 6. actions accepted but goals unmet ----------
print("=" * 70)
print("D. 动作受理但目标未达成（Exec=1 且 GCR<1 的完成 rollout）")
for variant in ("real", "cf", "opt"):
    hits = [(t, SEED2ROUND[s], l["nav_fail"]) for (t, v, s), l in logdata.items()
            if v == variant and l["has_footer"] and l["exe"] == 1.0 and l["gcr"] < 1.0]
    nonav = [h for h in hits if h[2] == 0]
    print(f"  {variant}: {len(hits)} 个 rollout 全部动作受理但目标未全达成"
          f"（其中 {len(nonav)} 个无导航失败）")
if True:
    hits = sorted((t, SEED2ROUND[s], l["nav_fail"]) for (t, v, s), l in logdata.items()
                  if v == "real" and l["has_footer"] and l["exe"] == 1.0 and l["gcr"] < 1.0)
    print("  real 明细（任务, 轮, 导航失败数）:")
    print("   ", hits)

# ---------- 7. FP6-T3 throw case ----------
print("=" * 70)
print("E. FP6-T3 投掷个案核实")
for s in (0, 1, 2):
    p = LOGS / f"FP6-T3__real_seed{s}.log"
    text = p.read_text(errors="replace")
    mm = METRIC_RE.search(text)
    throw_lines = [ln for ln in text.splitlines()
                   if "Throw" in ln or "throw" in ln or "Drop" in ln]
    print(f"  seed{s}: GCR={mm.group(3) if mm else '?'} Exec={mm.group(4) if mm else '?'}"
          f" throw/drop 相关行 {len(throw_lines)} 条")
    for ln in throw_lines[:3]:
        print("    >", ln[:100])

# ---------- save ----------
out = {"failures": failures, "failure_summary": {f"{k[0]}:{k[1]}": v for k, v in by_mode.items()},
       "durations": {"n": n, "total_h": round(sum(durs) / 3600, 2),
                     "median_s": round(med, 1), "max_s": max(durs)},
       "nav": {v: sum(l["nav_fail"] for (t, vv, s), l in logdata.items()
                      if vv == v and l["has_footer"]) for v in ("real", "cf", "opt")},
       "real_nav_per_task": dict(per_task),
       "accepted_but_unmet": {v: sum(1 for (t, vv, s), l in logdata.items()
                                     if vv == v and l["has_footer"]
                                     and l["exe"] == 1.0 and l["gcr"] < 1.0)
                              for v in ("real", "cf", "opt")}}
(RES / "log_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
print("=" * 70)
print("saved -> evaluation/results/log_audit.json")
