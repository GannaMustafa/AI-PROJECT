"""
analysis.py - Member 5: statistics + plots for the GA vs MA experiments.
Usage: python analysis.py [--dir results]       (run experiments.py first)
Writes: summary.csv, stats.txt, convergence.png, boxplots.png, hard_breakdown.png, sensitivity.png
"""
import argparse, glob, json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats
import fitness

FLOOR = fitness.hard_floor()
ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="results")
d = ap.parse_args().dir
runs = pd.read_csv(f"{d}/runs.csv")
hists = json.load(open(f"{d}/histories.json"))
G = runs[runs.algo == "GA"].sort_values("seed"); M = runs[runs.algo == "MA"].sort_values("seed")
COL = {"GA": "tab:blue", "MA": "tab:red"}

# ---------- 1) summary ----------
def summ(g):
    return pd.Series({
        "runs": len(g), "mean_hard": g.hard.mean(), "std_hard": g.hard.std(ddof=1),
        "best_hard": g.hard.min(), "mean_excess_over_floor": g.excess.mean(),
        "runs_at_floor": int((g.excess == 0).sum()),
        "mean_gens_to_floor": g.gens_to_floor.mean(),      # only runs that reached it
        "mean_soft": g.soft.mean(), "mean_fitness": g.fitness.mean(),
        "mean_fitness_evals": g.evals.mean(), "mean_ls_trial_moves": g.ls_evals.mean(),
        "mean_time_s": g.time_s.mean()})
table = runs.groupby("algo").apply(summ, include_groups=False).T
table.to_csv(f"{d}/summary.csv")
print(f"hard floor = {FLOOR}\n"); print(table.round(3).to_string(), "\n")

# ---------- 2) significance: paired by seed ----------
lines = [f"hard floor = {FLOOR}; n = {len(G)} paired runs (same seeds); alpha = 0.05"]
for col, label in [("excess", "excess hard violations"), ("soft", "soft penalty (not optimised)"),
                   ("evals", "full fitness evaluations"), ("time_s", "runtime (s)")]:
    a, b = G[col].to_numpy(float), M[col].to_numpy(float)
    try: wp = stats.wilcoxon(a, b).pvalue
    except ValueError: wp = 1.0
    tp = stats.ttest_rel(a, b).pvalue
    lines.append(f"{label:<32} GA={a.mean():9.2f}  MA={b.mean():9.2f}  Wilcoxon p={wp:.3g}  "
                 f"t-test p={tp:.3g}  {'SIGNIFICANT' if wp < .05 else 'not significant'}")
open(f"{d}/stats.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))

# ---------- 3) convergence ----------
def curves(algo, key):
    arr = np.array([h[key] for n, h in hists.items() if n.startswith(algo + "_")], float)
    with np.errstate(all="ignore"):                      # NaN = run already stopped (MA at the floor)
        return np.nanmean(arr, 0), np.nanstd(arr, 0)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
for algo in ("GA", "MA"):
    m, s = curves(algo, "best_hard"); x = np.arange(len(m)) + 1
    ax[0].plot(x, m, c=COL[algo], label=f"{algo} best"); ax[0].fill_between(x, m - s, m + s, color=COL[algo], alpha=.15)
    a, _ = curves(algo, "avg_cost"); ax[1].plot(x, a, c=COL[algo], marker="o" if algo == "MA" else None,
                                                label=f"{algo} population average" + (" (runs stop at the floor)" if algo == "MA" else ""))
ax[0].axhline(FLOOR, c="k", ls=":", label=f"unavoidable floor = {FLOOR}")
ax[0].set(title="Best hard violations per generation (mean ± std)", xlabel="Generation (log)", ylabel="Hard violations")
ax[1].set(title="Population average cost", xlabel="Generation (log)", ylabel="Average hard violations")
for a_ in ax: a_.set_xscale("log"); a_.legend(); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{d}/convergence.png", dpi=150); plt.close()

# ---------- 4) boxplots ----------
fig, ax = plt.subplots(1, 4, figsize=(15, 4))
for a_, col, t in zip(ax, ["excess", "soft", "evals", "time_s"],
                      ["Excess hard over floor", "Soft penalty (not optimised)", "Fitness evaluations", "Runtime (s)"]):
    a_.boxplot([G[col], M[col]], tick_labels=["GA", "MA"]); a_.set_title(t); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{d}/boxplots.png", dpi=150); plt.close()

# ---------- 5) which hard constraints remain ----------
hc = [c for c in runs.columns if c.startswith("h_")]
runs.groupby("algo")[hc].mean().T.plot.bar(figsize=(8, 4), color=[COL["GA"], COL["MA"]],
                                           title="Mean remaining hard violations by type (final best)")
plt.ylabel("violations"); plt.tight_layout(); plt.savefig(f"{d}/hard_breakdown.png", dpi=150); plt.close()

# ---------- 6) parameter sensitivity ----------
files = sorted(glob.glob(f"{d}/sweep_*.csv"))
params = sorted({os.path.basename(f).split("_", 2)[2][:-4] for f in files})
if files:
    cols = min(3, len(params)); rows_ = -(-len(params) // cols)
    fig, axs = plt.subplots(rows_, cols, figsize=(5 * cols, 3.8 * rows_), squeeze=False)
    for ax, p in zip(axs.flat, params):
        for f in [f for f in files if f.endswith(f"_{p}.csv")]:
            algo = os.path.basename(f).split("_")[1]; df = pd.read_csv(f)
            g = df.groupby("value").excess.agg(["mean", "std"]).reset_index()
            cat = g.value.dtype == object
            xs = list(range(len(g))) if cat else g.value
            ax.errorbar(xs, g["mean"], yerr=g["std"].fillna(0), marker="o", capsize=3, c=COL[algo], label=algo)
            if cat: ax.set_xticks(xs); ax.set_xticklabels(g.value)
        ax.set(title=p, ylabel="mean excess hard over floor"); ax.grid(alpha=.3); ax.legend()
    for ax in list(axs.flat)[len(params):]: ax.axis("off")
    plt.tight_layout(); plt.savefig(f"{d}/sensitivity.png", dpi=150); plt.close()

    # MA reaches the floor in every sweep run, so "excess" cannot rank MA settings: use effort instead.
    ma = [pd.read_csv(f).assign(param=os.path.basename(f).split("_", 2)[2][:-4])
          for f in files if os.path.basename(f).startswith("sweep_MA_")]
    pd.concat(ma).groupby(["param", "value"]).agg(
        runs_at_floor=("excess", lambda s: int((s == 0).sum())), runs=("excess", "size"),
        mean_gens_to_floor=("gens_to_floor", "mean"), mean_fitness_evals=("evals", "mean"),
        mean_ls_trial_moves=("ls_evals", "mean"), mean_time_s=("time_s", "mean")
    ).round(3).to_csv(f"{d}/sweep_MA_effort.csv")
print("saved to", d)
