import random
from timetable_problem import Problem
from local_search import hill_climb


def test_local_search_never_worse():
    """Hill climbing must never increase the penalty of a timetable."""
    problem = Problem()
    rnd = random.Random(1)

    for trial in range(20):
        chrom = problem.random_individual(rnd)
        before = problem.penalty(chrom)

        improved, moves_tested = hill_climb(problem, chrom)
        after = problem.penalty(improved)

        # Main claim: penalty never goes up
        assert after <= before, (trial, before, after)

        # Extra claim: the original timetable was not modified
        assert problem.penalty(chrom) == before, "original was changed"


if __name__ == "__main__":
    test_local_search_never_worse()
    print("PASS: local search never increased the penalty in 20 random tests")
    