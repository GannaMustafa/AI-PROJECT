"""
fitness.py  -  Member 5: Fitness Evaluation
===========================================
Chromosome (Member 2, timeTable.py):  table[i] = [slot_idx, room_idx]
    i = row i of sessions, slot_idx = row in time_slots, room_idx = row in rooms.

CONTRACT WITH THE TEAM (do not break):
    get_cost(table)  ->  int, LOWER = BETTER, 0 = perfect.
    It is exactly Member 2's check_constraints (hard violations, weight 1 each).
    ga.py, ma.py, memetic.py and integration_adapter.py rely on this: Member 4's
    local-search delta costs are exact only for this definition.

Everything else here is EXTRA reporting/analysis on top of that contract:
    hard_breakdown(t)  - the hard violations split by type (sum == get_cost)
    soft_breakdown(t)  - soft-constraint counts (NOT part of get_cost)
    evaluate(t)        - everything in one dict
    fitness(t)         - 1 / (1 + get_cost)   (higher = better, in (0, 1])
    hard_floor()       - violations no timetable can avoid (data limitation)
"""
import timeTable

# ------------------------------------------------------------------ data
_teacher = timeTable.session_teacher_ids
_course = timeTable.session_course_ids
_stype = timeTable.session_types
_students = timeTable.session_students
_cap = timeTable.room_capacities
_rtype = timeTable.room_types
_dept = timeTable.sessions["department"].tolist()
_day = timeTable.time_slots["weekday"].tolist()          # per slot index
N = len(_course)

# ------------------------------------------------------------ settings
# Soft constraints are only REPORTED unless you switch them on in
# weighted_cost(); get_cost() never includes them (see contract above).
SOFT_WEIGHTS = {
    "dept_clash": 3,         # two sessions of one department in the same slot
                             # (proxy for student clashes: data has no year/section)
    "same_day": 5,           # two sessions of one course on the same day
    "teacher_overload": 4,   # teacher has more than MAX_TEACHER_PER_DAY in a day
}
MAX_TEACHER_PER_DAY = 3
HARD_WEIGHT_IN_WEIGHTED = 1000   # used only by weighted_cost()


# ------------------------------------------------------------ contract
def get_cost(table):
    """Official cost used by GA and MA: hard violations (Member 2's rules)."""
    return timeTable.check_constraints(table)


def fitness(table):
    return 1.0 / (1.0 + get_cost(table))


# ------------------------------------------------------------ breakdowns
def _extra(counter):
    """sum of (count-1) over groups with count>1 (same rule as check_constraints)."""
    return sum(c - 1 for c in counter.values() if c > 1)


def hard_breakdown(table):
    room, teach, crs = {}, {}, {}
    cap = typ = 0
    for i, (slot, r) in enumerate(table):
        room[(r, slot)] = room.get((r, slot), 0) + 1
        teach[(_teacher[i], slot)] = teach.get((_teacher[i], slot), 0) + 1
        crs[(_course[i], slot)] = crs.get((_course[i], slot), 0) + 1
        cap += _students[i] > _cap[r]
        typ += _stype[i] != _rtype[r]
    return {"room_clash": _extra(room), "teacher_clash": _extra(teach),
            "course_clash": _extra(crs), "capacity": int(cap), "room_type": int(typ)}


def soft_breakdown(table):
    dept, cday, tday = {}, {}, {}
    for i, (slot, _) in enumerate(table):
        d = _day[slot]
        dept[(_dept[i], slot)] = dept.get((_dept[i], slot), 0) + 1
        cday[(_course[i], d)] = cday.get((_course[i], d), 0) + 1
        tday[(_teacher[i], d)] = tday.get((_teacher[i], d), 0) + 1
    pairs = lambda c: sum(v * (v - 1) // 2 for v in c.values())
    same_course = {}                                  # don't double-count hard course clashes
    for i, (slot, _) in enumerate(table):
        same_course[(_course[i], slot)] = same_course.get((_course[i], slot), 0) + 1
    return {"dept_clash": pairs(dept) - pairs(same_course),
            "same_day": pairs(cday) - pairs(same_course),
            "teacher_overload": sum(max(0, v - MAX_TEACHER_PER_DAY) for v in tday.values())}


def soft_cost(table):
    s = soft_breakdown(table)
    return sum(SOFT_WEIGHTS[k] * v for k, v in s.items())


def weighted_cost(table):
    """hard*1000 + weighted soft. For analysis / future use only (see README)."""
    return HARD_WEIGHT_IN_WEIGHTED * get_cost(table) + soft_cost(table)


def evaluate(table):
    h, s = hard_breakdown(table), soft_breakdown(table)
    hard = get_cost(table)
    assert sum(h.values()) == hard, "hard_breakdown disagrees with check_constraints"
    return {"hard": hard, "soft": sum(SOFT_WEIGHTS[k] * v for k, v in s.items()),
            "fitness": 1.0 / (1.0 + hard), "hard_detail": h, "soft_detail": s}


# ------------------------------------------------------------ data floor
def hard_floor():
    """Violations NO timetable can avoid: every session needs one room, and if all
    rooms are too small / wrong type it still pays >=1. (Same value as Member 4's
    integration_adapter.hard_floor.)"""
    total = 0
    for i in range(N):
        total += min((_students[i] > _cap[r]) + (_stype[i] != _rtype[r])
                     for r in range(len(_cap)))
    return int(total)


if __name__ == "__main__":
    t = timeTable.make_table()
    print(evaluate(t)); print("hard floor:", hard_floor())
