"""
experiments.py - Member 5: GA vs MA, SOFT VERSION (cost = HARD_W*hard + soft)

    python experiments.py --stage main      # 20 seeds, GA vs MA  -> results/runs.csv, histories.json
    python experiments.py --stage sweeps    # parameter sensitivity -> results/sweep_*.csv
    python experiments.py --quick           # tiny smoke test

GA = ga.run_ga (Member 3), MA = ma.run_ma (Member 4), cost = fitness.get_cost (Member 5).
The weighted cost is decoded back into its two parts:  hard = cost // HARD_W,  soft = cost % HARD_W
(exact, because HARD_W > the largest possible soft cost).
"""
import argparse, json, os, time
import numpy as np
import pandas as pd

import fitness
import ga
from ma import run_ma

HARD_W = fitness.HARD_W
FLOOR = fitness.hard_floor()
OPT_COST = HARD_W * FLOOR            # best possible cost: hard at the floor AND soft = 0
MA_ONLY = {"ls_rate", "ls_passes"}
BASE = dict(pop_size=60, generations=150, crossover_rate=0.8, mutation_rate=0.03,
            tournament_size=3, elite_count=2, crossover_type="one_point")
MA_EXTRA = dict(ls_rate=0.3, ls_passes=1)          # Member 4's defaults


def _pad(lst, n, fill="last"):
    lst = list(lst)
    return lst + [lst[-1] if fill == "last" else float("nan")] * (n - len(lst))


def one_run(algo, params, seed):
    p = dict(params); gens = p["generations"]
    if algo == "GA":
        p = {k: v for k, v in p.items() if k not in MA_ONLY}; fn = ga.run_ga
    else:
        fn = run_ma
    t0 = time.perf_counter()
    best, h = fn(seed=seed, **p)
    secs = time.perf_counter() - t0

    ev = fitness.evaluate(best)
    cost_curve = _pad(h["best_cost"], gens + 1)           # MA stops early at the optimum
    hard_curve = _pad(h["best_hard"], gens + 1)
    to_floor = next((g for g, x in enumerate(hard_curve) if x <= FLOOR), None)
    to_opt = next((g for g, x in enumerate(cost_curve) if x <= OPT_COST), None)
    if algo == "GA":
        evals, ls_evals, t_opt = p["pop_size"] * (gens + 1), 0, float("nan")
    else:
        evals, ls_evals = h["fitness_evals"][-1], h["ls_evals"][-1]
        t_opt = h["seconds"][to_opt] if to_opt is not None and to_opt < len(h["seconds"]) else float("nan")
    row = {"algo": algo, "seed": seed, "hard": ev["hard"], "excess": ev["hard"] - FLOOR,
           "soft": ev["soft"], "cost": ev["cost"], "fitness": ev["fitness"],
           "at_optimum": int(ev["cost"] <= OPT_COST), "gens_to_floor": to_floor, "gens_to_opt": to_opt,
           "gens_run": len(h["best_cost"]), "evals": evals, "ls_evals": ls_evals,
           "time_s": secs, "time_to_opt_s": t_opt,
           **{f"h_{k}": v for k, v in ev["hard_detail"].items()},
           **{f"s_{k}": v for k, v in ev["soft_detail"].items()}}
    hist = {"best_hard": hard_curve, "best_cost": cost_curve,
            "avg_cost": _pad(h["avg_cost"], gens + 1, fill="nan")}
    return row, hist


def compare(params, seeds, out):
    rows, hists = [], {}
    for algo in ("GA", "MA"):
        for s in seeds:
            row, h = one_run(algo, params, s)
            rows.append(row); hists[f"{algo}_{s}"] = h
            print(f"{algo} seed={s:<3} hard={row['hard']:<3} (floor {FLOOR}) soft={row['soft']:<4} "
                  f"opt={row['at_optimum']} gens_to_opt={row['gens_to_opt']} t={row['time_s']:.2f}s", flush=True)
    pd.DataFrame(rows).to_csv(f"{out}/runs.csv", index=False)
    json.dump(hists, open(f"{out}/histories.json", "w"))


def sweep(algo, param, values, base, seeds, out):
    path = f"{out}/sweep_{algo}_{param}.csv"
    if os.path.exists(path):
        print(f"  (skip {algo} {param}: done)"); return
    rows = []
    for v in values:
        for s in seeds:
            row, _ = one_run(algo, {**base, param: v}, s)
            rows.append({"param": param, "value": v, **row})
        sub = [r for r in rows if r["value"] == v]
        print(f"  {algo} {param}={v}: excess hard {np.mean([r['excess'] for r in sub]):.2f}  "
              f"soft {np.mean([r['soft'] for r in sub]):.1f}", flush=True)
    pd.DataFrame(rows).to_csv(path, index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["main", "sweeps", "both"], default="both")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default="results")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    print(f"HARD_W={HARD_W}  hard floor={FLOOR}  optimum cost={OPT_COST} (hard={FLOOR}, soft=0)")
    full = {**BASE, **MA_EXTRA}
    if a.quick:
        full.update(pop_size=20, generations=20); seeds, sseeds = [1, 2], [1]
        grids = {"pop_size": [10, 20], "mutation_rate": [0.01, 0.05]}
        ma_grids = {"ls_rate": [0.1, 0.5], "ls_passes": [1, 2]}
    else:
        seeds, sseeds = list(range(20)), list(range(10))
        grids = {"pop_size": [10, 20, 30, 60, 100], "mutation_rate": [0.005, 0.01, 0.03, 0.06, 0.1],
                 "crossover_rate": [0.5, 0.7, 0.8, 0.95], "tournament_size": [2, 3, 5, 7],
                 "crossover_type": ["one_point", "uniform"]}
        ma_grids = {"ls_rate": [0.05, 0.1, 0.3, 0.6, 1.0], "ls_passes": [1, 2, 3]}
    if a.stage in ("main", "both"):
        compare(full, seeds, a.out)
    if a.stage in ("sweeps", "both"):
        for algo in ("GA", "MA"):
            for p, vals in grids.items():
                sweep(algo, p, vals, full, sseeds, a.out)
        for p, vals in ma_grids.items():
            sweep("MA", p, vals, full, sseeds, a.out)
