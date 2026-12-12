# Tests for fitness.py (Member 5) - SOFT VERSION
import random
import fitness
import timetable
from integration_adapter import hard_floor as m4_floor


def _t(seed):
    random.seed(seed); return timetable.make_table()


def test_hard_part_is_check_constraints():
    for s in range(30):
        t = _t(s)
        assert fitness.hard_cost(t) == timetable.check_constraints(t)
        assert fitness.get_cost(t) == fitness.HARD_W * fitness.hard_cost(t) + fitness.soft_cost(t)


def test_cost_decodes_exactly_into_hard_and_soft():
    """experiments/analysis rely on: hard = cost // HARD_W, soft = cost % HARD_W."""
    for s in range(50):
        t = _t(s); c = fitness.get_cost(t)
        assert c // fitness.HARD_W == fitness.hard_cost(t)
        assert c % fitness.HARD_W == fitness.soft_cost(t)


def test_hard_weight_beats_any_soft_penalty():
    assert fitness.HARD_W > fitness.soft_upper_bound()
    # worst possible soft (all pairs clashing) is still cheaper than one hard violation
    assert fitness.soft_upper_bound() < fitness.HARD_W * 1


def test_soft_bound_really_bounds_random_and_dense_tables():
    for s in range(40):
        t = _t(s); assert 0 <= fitness.soft_cost(t) <= fitness.soft_upper_bound()
    random.seed(1)
    for _ in range(20):
        t = [[random.randrange(2), random.randrange(2)] for _ in range(fitness.N)]
        assert 0 <= fitness.soft_cost(t) <= fitness.soft_upper_bound()


def test_breakdowns():
    for s in range(40):
        t = _t(s)
        assert sum(fitness.hard_breakdown(t).values()) == fitness.hard_cost(t)
        assert all(v >= 0 for v in fitness.soft_breakdown(t).values())
        e = fitness.evaluate(t)
        assert e["cost"] == fitness.get_cost(t) and e["hard"] == fitness.hard_cost(t)


def test_fitness_range_and_order():
    a, b = _t(1), _t(2)
    assert 0 < fitness.fitness(a) <= 1
    assert (fitness.get_cost(a) < fitness.get_cost(b)) == (fitness.fitness(a) > fitness.fitness(b))


def test_fewer_hard_always_beats_more_hard_even_with_zero_soft_gap():
    """Take a table, remove one hard violation by force while soft goes UP: cost must still drop."""
    # two tables with hard differing by exactly 1 and soft as unfavourable as possible
    lo_hard_hi_soft = fitness.HARD_W * 18 + fitness.soft_upper_bound()
    hi_hard_lo_soft = fitness.HARD_W * 19 + 0
    assert lo_hard_hi_soft < hi_hard_lo_soft


def test_floor_matches_member4_and_is_a_lower_bound():
    assert fitness.hard_floor() == m4_floor() == 18
    for s in range(30):
        assert fitness.hard_cost(_t(s)) >= fitness.hard_floor()
        assert fitness.get_cost(_t(s)) >= fitness.HARD_W * fitness.hard_floor()
