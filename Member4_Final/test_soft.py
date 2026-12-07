
# Tests for the SOFT version (fitness.py + integration_adapter.py + ma.py)

import random
import fitness
import timeTable

from integration_adapter import TeamProblem
from local_search import hill_climb


def _tables(dense, k, seed):
    random.seed(seed)

    if dense:
        return [
            [
                [random.randrange(4), random.randrange(2)]
                for _ in range(len(timeTable.sessions))
            ]
            for _ in range(k)
        ]

    return [timeTable.make_table() for _ in range(k)]


def test_hard_weight_beats_any_soft():
    assert fitness.HARD_W > fitness.soft_upper_bound()

    t = timeTable.make_table()

    assert fitness.get_cost(t) == (
        fitness.HARD_W * fitness.hard_cost(t)
        + fitness.soft_cost(t)
    )


def test_get_cost_hard_part_is_check_constraints():
    for t in _tables(False, 20, 1):
        assert fitness.get_cost(t) // fitness.HARD_W == (
            timeTable.check_constraints(t)
        )


def test_deltas_exactly_match_get_cost():
    p = TeamProblem()

    for dense in (False, True):
        for t in _tables(dense, 60, 7):
            base = fitness.get_cost(t)
            p._cache = None

            for _ in range(10):
                i = random.randrange(p.n)
                s = random.randrange(p.num_slots)
                r = random.randrange(p.num_rooms)

                m = timeTable.copy_table(t)
                m[i][0] = s

                assert fitness.get_cost(m) - base == (
                    p.cost_if_moved(t, i, s) - p.event_cost(t, i)
                )

                m = timeTable.copy_table(t)
                m[i][1] = r

                assert fitness.get_cost(m) - base == (
                    p.cost_if_room_changed(t, i, r) - p.event_cost(t, i)
                )


def test_hill_climb_never_increases_cost_and_does_not_touch_original():
    p = TeamProblem()
    random.seed(3)

    for dense in (False, True):
        for t in _tables(dense, 40, 9):
            before = fitness.get_cost(t)
            snap = timeTable.copy_table(t)

            new, _ = hill_climb(p, t, 2)

            assert fitness.get_cost(new) <= before
            assert t == snap


def test_hill_climb_reduces_soft_too():
    p = TeamProblem()
    gains = 0

    for t in _tables(False, 30, 11):
        new, _ = hill_climb(p, t, 3)

        gains += fitness.get_cost(new) < fitness.get_cost(t)

    assert gains == 30


def test_ma_runs_and_history_matches_cost():
    import ma

    best, h = ma.run_ma(
        pop_size=10,
        generations=5,
        seed=1
    )

    assert h["best_cost"][-1] == fitness.get_cost(best)

    assert all(
        h["best_cost"][i] >= h["best_cost"][i + 1]
        for i in range(len(h["best_cost"]) - 1)
    )
