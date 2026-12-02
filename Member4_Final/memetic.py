import random
import time

from local_search import hill_climb


def tournament(pop, fits, k, rnd):
    """Pick k random individuals and return the best one."""
    picks = rnd.sample(range(len(pop)), k)
    return pop[min(picks, key=lambda i: fits[i])]


def crossover(a, b, rnd):
    """Uniform crossover: for each gene choose from parent a or b."""
    return [x if rnd.random() < 0.5 else y for x, y in zip(a, b)]


def mutate(chrom, num_slots, rate, rnd):
    """Replace a gene with a random slot, with probability 'rate'."""
    return [rnd.randrange(num_slots) if rnd.random() < rate else g
            for g in chrom]


class DefaultOperators:
    """The simple draft operators. Used when no real ones are supplied."""

    tournament = staticmethod(tournament)
    crossover = staticmethod(crossover)
    mutate = staticmethod(mutate)


def run_memetic(problem, pop_size=60, generations=200,
                crossover_rate=0.8, mutation_rate=0.03,
                elite=2, tournament_k=3,
                ls_rate=0.3, ls_passes=3, seed=0, operators=None,
                rnd=None, hard_fn=None, stop_fn=None):
    """
    Memetic algorithm = Genetic Algorithm + local search.

    ls_rate = 0 gives a plain GA baseline: same operators and parameters,
    only the local-search step is skipped.

    Counters are kept separate:
        fitness_evals = full calls to problem.penalty() (official fitness)
        ls_evals      = local-search trial moves (fast exact delta costs)
    """
    ops = operators if operators is not None else DefaultOperators()

    # One RNG for the whole algorithm. ma.py passes the global random module
    # after seeding it, which keeps GA, MA and Member 3's operators in sync.
    if rnd is None:
        rnd = random.Random(seed) if seed is not None else random

    start = time.time()

    pop = [problem.random_individual(rnd) for _ in range(pop_size)]
    fits = [problem.penalty(c) for c in pop]
    fitness_evals = pop_size
    ls_evals = 0

    best_chrom, best_fit = min(zip(pop, fits), key=lambda t: t[1])
    history = []

    for gen in range(generations):
        ranked = sorted(range(pop_size), key=lambda i: fits[i])
        new_pop = [pop[i][:] for i in ranked[:elite]]
        new_fits = [fits[i] for i in ranked[:elite]]

        while len(new_pop) < pop_size:
            a = ops.tournament(pop, fits, tournament_k, rnd)
            b = ops.tournament(pop, fits, tournament_k, rnd)

            child = ops.crossover(a, b, rnd) if rnd.random() < crossover_rate else a[:]
            child = ops.mutate(child, problem.num_slots, mutation_rate, rnd)

            fit = problem.penalty(child)          # official fitness
            fitness_evals += 1

            # THE ONLY DIFFERENCE FROM A GA IS THIS BLOCK
            if rnd.random() < ls_rate:
                child, tested = hill_climb(problem, child, ls_passes)
                ls_evals += tested
                fit = problem.penalty(child)      # re-score improved child
                fitness_evals += 1

            new_pop.append(child)
            new_fits.append(fit)

        pop, fits = new_pop, new_fits
        gen_best = min(fits)

        if gen_best < best_fit:
            best_fit = gen_best
            best_chrom = pop[fits.index(gen_best)][:]

        row = {
            'generation': gen,
            'best': best_fit,
            'average': sum(fits) / len(fits),
            'evaluations': fitness_evals,
            'fitness_evals': fitness_evals,
            'ls_evals': ls_evals,
            'seconds': time.time() - start,
        }
        if hard_fn is not None:
            row['hard'] = hard_fn(best_chrom)
        history.append(row)

        if stop_fn is not None:
            if stop_fn(best_chrom, best_fit):
                break
        elif best_fit == 0:
            break

    return best_chrom, history
