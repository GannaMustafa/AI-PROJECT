"""
analysis.py - Member 5: statistics + plots, SOFT VERSION (cost = HARD_W*hard + soft)
Usage: python analysis.py [--dir results]       (run experiments.py first)
Writes: summary.csv, stats.txt, convergence.png, boxplots.png, hard_breakdown.png, soft_breakdown.png,
        sensitivity_hard.png, sensitivity_soft.png, sweep_MA_effort.csv
"""
import argparse, glob, json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats
import fitness

FLOOR, HARD_W = fitness.hard_floor(), fitness.HARD_W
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
        "mean_excess_over_floor": g.excess.mean(), "runs_at_floor": int((g.excess == 0).sum()),
        "mean_soft": g.soft.mean(), "std_soft": g.soft.std(ddof=1), "best_soft_at_floor": g[g.excess == 0].soft.min()
        if (g.excess == 0).any() else np.nan,
        "runs_at_optimum(hard=floor,soft=0)": int(g.at_optimum.sum()),
        "mean_gens_to_floor": g.gens_to_floor.mean(), "mean_gens_to_optimum": g.gens_to_opt.mean(),
        "mean_fitness": g.fitness.mean(), "mean_fitness_evals": g.evals.mean(),
        "mean_ls_trial_moves": g.ls_evals.mean(), "mean_total_time_s": g.time_s.mean(),
        "mean_time_to_optimum_s": g.time_to_opt_s.mean()})
table = runs.groupby("algo").apply(summ, include_groups=False).T
table.to_csv(f"{d}/summary.csv")
print(f"hard floor = {FLOOR}, HARD_W = {HARD_W}, optimum = hard {FLOOR} + soft 0\n")
print(table.round(3).to_string(), "\n")

# ---------- 2) significance (paired by seed) ----------
lines = [f"hard floor = {FLOOR}; n = {len(G)} paired runs (same seeds); alpha = 0.05"]
for col, label in [("excess", "excess hard violations"), ("soft", "soft penalty"),
                   ("cost", "weighted cost"), ("evals", "full fitness evaluations"), ("time_s", "total runtime (s)")]:
    a, b = G[col].to_numpy(float), M[col].to_numpy(float)
    try: wp = stats.wilcoxon(a, b).pvalue
    except ValueError: wp = 1.0
    tp = stats.ttest_rel(a, b).pvalue
    lines.append(f"{label:<26} GA={a.mean():11.2f}  MA={b.mean():11.2f}  Wilcoxon p={wp:.3g}  "
                 f"t-test p={tp:.3g}  {'SIGNIFICANT' if wp < .05 else 'not significant'}")
open(f"{d}/stats.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))

# ---------- 3) convergence: hard, soft (of the best-cost timetable), population average ----------
def stack(algo, key):
    return np.array([h[key] for n, h in hists.items() if n.startswith(algo + "_")], float)
def ms(arr):
    with np.errstate(all="ignore"):
        return np.nanmean(arr, 0), np.nanstd(arr, 0)
fig, ax = plt.subplots(1, 3, figsize=(17, 4.5))
for algo in ("GA", "MA"):
    hard, cost = stack(algo, "best_hard"), stack(algo, "best_cost")
    soft = cost - HARD_W * hard                      # exact: soft < HARD_W
    for a_, arr in ((ax[0], hard), (ax[1], soft)):
        m, s = ms(arr); x = np.arange(len(m)) + 1
        a_.plot(x, m, c=COL[algo], label=algo); a_.fill_between(x, m - s, m + s, color=COL[algo], alpha=.15)
    m, _ = ms(stack(algo, "avg_cost") / HARD_W); ax[2].plot(np.arange(len(m)) + 1, m, c=COL[algo],
        marker="o" if algo == "MA" else None, label=algo + (" (stops at the optimum)" if algo == "MA" else ""))
ax[0].axhline(FLOOR, c="k", ls=":", label=f"floor = {FLOOR}")
ax[0].set(title="Best timetable: hard violations", ylabel="hard")
ax[1].axhline(0, c="k", ls=":", label="best possible = 0"); ax[1].set(title="Best timetable: soft penalty", ylabel="soft")
ax[2].set(title="Population average cost / HARD_W  (≈ hard + soft/HARD_W)", ylabel="hard-equivalent")
for a_ in ax: a_.set_xscale("log"); a_.set_xlabel("Generation (log)"); a_.legend(); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{d}/convergence.png", dpi=150); plt.close()

# ---------- 4) boxplots ----------
fig, ax = plt.subplots(1, 4, figsize=(16, 4))
for a_, col, t in zip(ax, ["excess", "soft", "evals", "time_s"],
                      ["Excess hard over floor", "Soft penalty", "Full fitness evaluations", "Total runtime (s)"]):
    a_.boxplot([G[col], M[col]], tick_labels=["GA", "MA"]); a_.set_title(t); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{d}/boxplots.png", dpi=150); plt.close()

# ---------- 5) what remains violated ----------
for pre, name, title in (("h_", "hard_breakdown", "Mean remaining HARD violations by type"),
                         ("s_", "soft_breakdown", "Mean remaining SOFT violations by type (counts)")):
    cols = [c for c in runs.columns if c.startswith(pre)]
    runs.groupby("algo")[cols].mean().T.plot.bar(figsize=(8, 4), color=[COL["GA"], COL["MA"]], title=title)
    plt.ylabel("violations"); plt.tight_layout(); plt.savefig(f"{d}/{name}.png", dpi=150); plt.close()

# ---------- 6) parameter sensitivity (hard excess AND soft) ----------
files = sorted(f for f in glob.glob(f"{d}/sweep_[GM]A_*.csv") if not f.endswith("_effort.csv"))   # effort.csv is an OUTPUT of this script
params = sorted({os.path.basename(f).split("_", 2)[2][:-4] for f in files})
for metric, ylabel, fname in (("excess", "mean excess hard over floor", "sensitivity_hard.png"),
                              ("soft", "mean soft penalty", "sensitivity_soft.png")):
    if not files: break
    cols = min(3, len(params)); rows_ = -(-len(params) // cols)
    fig, axs = plt.subplots(rows_, cols, figsize=(5 * cols, 3.8 * rows_), squeeze=False)
    for ax, p in zip(axs.flat, params):
        for f in [f for f in files if f.endswith(f"_{p}.csv")]:
            algo = os.path.basename(f).split("_")[1]; df = pd.read_csv(f)
            g = df.groupby("value")[metric].agg(["mean", "std"]).reset_index()
            cat = g.value.dtype == object
            xs = list(range(len(g))) if cat else g.value
            ax.errorbar(xs, g["mean"], yerr=g["std"].fillna(0), marker="o", capsize=3, c=COL[algo], label=algo)
            if cat: ax.set_xticks(xs); ax.set_xticklabels(g.value)
        ax.set(title=p, ylabel=ylabel); ax.grid(alpha=.3); ax.legend()
    for ax in list(axs.flat)[len(params):]: ax.axis("off")
    plt.tight_layout(); plt.savefig(f"{d}/{fname}", dpi=150); plt.close()

if files:   # MA: quality is the same everywhere, so rank MA settings by effort
    ma_ = [pd.read_csv(f).assign(param=os.path.basename(f).split("_", 2)[2][:-4])
           for f in files if os.path.basename(f).startswith("sweep_MA_")]
    pd.concat(ma_).groupby(["param", "value"]).agg(
        runs=("excess", "size"), runs_at_optimum=("at_optimum", "sum"), mean_soft=("soft", "mean"),
        mean_gens_to_optimum=("gens_to_opt", "mean"), mean_fitness_evals=("evals", "mean"),
        mean_ls_trial_moves=("ls_evals", "mean"), mean_total_time_s=("time_s", "mean")
    ).round(3).to_csv(f"{d}/sweep_MA_effort.csv")
print("saved to", d)
