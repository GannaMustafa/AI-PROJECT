# Tests for fitness.py (Member 5)
import random
import fitness
import timeTable
from integration_adapter import TeamProblem, hard_floor as m4_floor


def test_get_cost_is_the_official_check():
    for s in range(20):
        random.seed(s); t = timeTable.make_table()
        assert fitness.get_cost(t) == timeTable.check_constraints(t)


def test_hard_breakdown_sums_to_cost():
    for s in range(50):
        random.seed(s); t = timeTable.make_table()
        assert sum(fitness.hard_breakdown(t).values()) == fitness.get_cost(t)


def test_fitness_range_and_order():
    random.seed(1); a = timeTable.make_table(); b = timeTable.make_table()
    assert 0 < fitness.fitness(a) <= 1
    assert (fitness.get_cost(a) < fitness.get_cost(b)) == (fitness.fitness(a) > fitness.fitness(b))


def test_soft_counts_nonnegative_and_not_in_get_cost():
    random.seed(2); t = timeTable.make_table()
    assert all(v >= 0 for v in fitness.soft_breakdown(t).values())
    assert fitness.get_cost(t) == fitness.evaluate(t)["hard"]


def test_floor_matches_member4():
    assert fitness.hard_floor() == m4_floor() == 18


import pytest
from local_search import hill_climb


@pytest.mark.xfail(reason="KNOWN ISSUE in integration_adapter.py: deltas count 'others in group', "
                          "but check_constraints counts (group size - 1). Off by 1 when a group has 3+ sessions. "
                          "See NOTES_member5.md for the 3-line fix.", strict=False)
def test_member4_deltas_match_get_cost():
    p = TeamProblem(); random.seed(3)
    for _ in range(40):
        t = timeTable.make_table(); base = fitness.get_cost(t); p._cache = None
        for _ in range(10):
            i = random.randrange(p.n)
            s, r = random.randrange(p.num_slots), random.randrange(p.num_rooms)
            m = timeTable.copy_table(t); m[i][0] = s
            assert fitness.get_cost(m) - base == p.cost_if_moved(t, i, s) - p.event_cost(t, i)
            m = timeTable.copy_table(t); m[i][1] = r
            assert fitness.get_cost(m) - base == p.cost_if_room_changed(t, i, r) - p.event_cost(t, i)


def test_hill_climb_never_increases_real_cost():
    p = TeamProblem(); random.seed(11)
    for k in range(200):
        t = timeTable.make_table()
        if k % 2:
            t, _ = hill_climb(p, t, 1)
            for _ in range(15):
                t[random.randrange(p.n)][0] = random.randrange(40)
        before = fitness.get_cost(t)
        new, _ = hill_climb(p, t, 1)
        assert fitness.get_cost(new) <= before and fitness.get_cost(t) == before


def test_fixed_deltas_are_exact_even_for_big_groups():
    from delta_fix_for_member4 import TeamProblemFixed
    p = TeamProblemFixed(); random.seed(5)
    for dense in (False, True):
        for _ in range(60):
            t = ([[random.randrange(3), random.randrange(2)] for _ in range(p.n)] if dense
                 else timeTable.make_table())
            base = fitness.get_cost(t); p._cache = None
            for _ in range(10):
                i = random.randrange(p.n); s = random.randrange(40); r = random.randrange(p.num_rooms)
                m = timeTable.copy_table(t); m[i][0] = s
                assert fitness.get_cost(m) - base == p.cost_if_moved(t, i, s) - p.event_cost(t, i)
                m = timeTable.copy_table(t); m[i][1] = r
                assert fitness.get_cost(m) - base == p.cost_if_room_changed(t, i, r) - p.event_cost(t, i)
