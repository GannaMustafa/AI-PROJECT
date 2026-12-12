"""Adapter for the team's experiment framework.

The framework looks for ma.run_ma(...), not memetic.run_memetic(...).
This returns the same shape as Member 3's run_ga:
    (best, history)
where history is a dict of per-generation lists, including:
    best_cost, avg_cost, best_hard
Extra lists (evaluations, fitness_evals, ls_evals, seconds) are included
for performance plots but can be ignored by the interface.
"""

import random

import fitness
import timetable
from integration_adapter import TeamOperators, TeamProblem, hard_floor as compute_hard_floor
from memetic import run_memetic


def run_ma(pop_size=60, generations=150, crossover_rate=0.8,
           mutation_rate=0.03, tournament_size=3, elite_count=2,
           crossover_type="one_point", seed=None,
           ls_rate=0.3, ls_passes=1, hard_floor=None):
    if seed is not None:
        random.seed(seed)                 # one global RNG, like run_ga

    floor = hard_floor if hard_floor is not None else compute_hard_floor()
    problem = TeamProblem()
    operators = TeamOperators(crossover_type=crossover_type)

    def hard_of(chrom):
        return timetable.check_constraints(chrom)

    # SOFT VERSION: stop only at the PROVEN optimum. soft >= 0 always, and hard >= floor always, so
    # cost >= HARD_W * floor; reaching exactly that value cannot be improved, so stopping is lossless.
    # (Stopping merely at the hard floor, as before, would leave the soft penalties unoptimised.)
    optimum_cost = fitness.HARD_W * floor

    def should_stop(chrom, cost):
        return cost <= optimum_cost

    best, rows = run_memetic(
        problem,
        pop_size=pop_size,
        generations=generations,
        crossover_rate=crossover_rate,
        mutation_rate=mutation_rate,
        elite=elite_count,
        tournament_k=tournament_size,
        ls_rate=ls_rate,
        ls_passes=ls_passes,
        operators=operators,
        rnd=random,                       # shared RNG, not a private one
        hard_fn=hard_of,
        stop_fn=should_stop,
    )

    history = {
        'best_cost': [],
        'avg_cost': [],
        'best_hard': [],
        'evaluations': [],
        'fitness_evals': [],
        'ls_evals': [],
        'seconds': [],
    }
    for row in rows:
        history['best_cost'].append(row['best'])
        history['avg_cost'].append(row['average'])
        history['best_hard'].append(row.get('hard', row['best']))
        history['evaluations'].append(row['evaluations'])
        history['fitness_evals'].append(row['fitness_evals'])
        history['ls_evals'].append(row['ls_evals'])
        history['seconds'].append(row['seconds'])

    return best, history
