"""GA vs MA on the team's real dataset (Members 1, 2, 3, 5 + our MA)."""

import csv
import random
import statistics

import timeTable
from integration_adapter import TeamOperators, TeamProblem, hard_floor
from memetic import run_memetic

POP_SIZE = 30
GENERATIONS = 100
SEEDS = 20
LS_PASSES = 1
FLOOR = hard_floor()

SETTINGS = [
    ("GA (ls=0)", 0.0),
    ("MA 10%", 0.1),
    ("MA 30%", 0.3),
    ("MA 100%", 1.0),
]


def first_feasible_gen(history):
    """First generation whose hard violations are at the unavoidable floor."""
    for row in history:
        if row.get('hard', row['best']) <= FLOOR:
            return row['generation']
    return None


def run_setting(problem, name, ls_rate, generations):
    bests, secs, evals, ls_evals, feasible = [], [], [], [], []

    for seed in range(SEEDS):
        random.seed(seed)                 # one global RNG for GA + MA
        _, history = run_memetic(
            problem,
            pop_size=POP_SIZE,
            generations=generations,
            ls_rate=ls_rate,
            ls_passes=LS_PASSES,
            seed=seed,
            operators=TeamOperators(),
            rnd=random,
            hard_fn=lambda chrom: timeTable.check_constraints(chrom),
        )
        last = history[-1]
        bests.append(last['best'])
        secs.append(last['seconds'])
        evals.append(last['fitness_evals'])
        ls_evals.append(last['ls_evals'])

        gen = first_feasible_gen(history)
        if gen is not None:
            feasible.append(gen)

    return {
        'setting': name,
        'mean_best': statistics.mean(bests),
        'best': min(bests),
        'std': statistics.stdev(bests),
        'mean_first_feasible_gen': (statistics.mean(feasible) if feasible else None),
        'mean_seconds': statistics.mean(secs),
        'mean_evals': statistics.mean(evals),
        'mean_ls_evals': statistics.mean(ls_evals),
    }


def main():
    problem = TeamProblem()
    rows = [run_setting(problem, name, rate, GENERATIONS)
            for name, rate in SETTINGS]

    # Equal-work check: give plain GA about as many fitness evaluations as
    # MA 100% needed (local-search trial moves are counted separately).
    target = rows[-1]['mean_evals']
    per_gen = POP_SIZE - 2                 # elite=2 -> 28 new children/gen
    equal_gens = max(1, round((target - POP_SIZE) / per_gen))
    rows.append(run_setting(problem, "GA (equal work)", 0.0, equal_gens))

    fields = ['setting', 'mean_best', 'best', 'std',
              'mean_first_feasible_gen', 'mean_seconds', 'mean_evals',
              'mean_ls_evals']
    with open('results_real.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    print(f"{'Setting':16} {'mean best':>10} {'best':>7} {'std':>8} "
          f"{'feas gen':>9} {'sec':>7} {'evals':>8} {'ls evals':>9}")
    for row in rows:
        fg = row['mean_first_feasible_gen']
        fg_text = '-' if fg is None else f"{fg:.1f}"
        print(f"{row['setting']:16} {row['mean_best']:10.1f} "
              f"{row['best']:7.0f} {row['std']:8.1f} {fg_text:>9} "
              f"{row['mean_seconds']:7.2f} {row['mean_evals']:8.0f} "
              f"{row['mean_ls_evals']:9.0f}")


if __name__ == '__main__':
    main()
