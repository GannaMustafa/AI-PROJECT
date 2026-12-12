"""
fitness.py (SOFT VERSION) - Member 5
====================================
Same API as the hard-only version, but now get_cost() = hard * HARD_W + soft, so GA and MA
both OPTIMISE the soft constraints too.

HARD_W is not a guess: it is (an upper bound on the largest possible soft cost) + 1, so ONE hard
violation is always worse than ANY amount of soft penalty. => a timetable with fewer hard
violations is always better, and soft only breaks ties between equal-hard timetables.

get_cost(t)  = HARD_W * hard(t) + soft(t)
hard_cost(t) = timetable.check_constraints(t)           (Member 2's rules, unchanged)
fitness(t)   = 1 / (1 + get_cost / HARD_W)               (= 1/(1 + hard + soft/HARD_W), in (0,1])
"""
import timetable

_teacher = timetable.session_teacher_ids
_course = timetable.session_course_ids
_stype = timetable.session_types
_students = timetable.session_students
_cap = timetable.room_capacities
_rtype = timetable.room_types
SESSION_DEPT = timetable.sessions["department"].tolist()
SLOT_DAY = timetable.time_slots["weekday"].tolist()
_dept, _day = SESSION_DEPT, SLOT_DAY
N = len(_course)

SOFT_WEIGHTS = {"dept_clash": 3,        # same department, same slot (proxy for student clash)
                "same_day": 5,          # two sessions of one course on one day
                "teacher_overload": 4}  # teacher above MAX_TEACHER_PER_DAY sessions in a day
MAX_TEACHER_PER_DAY = 3


def _count(xs):
    d = {}
    for x in xs: d[x] = d.get(x, 0) + 1
    return d

def soft_upper_bound():
    """Largest soft cost any timetable could have (every pair clashing)."""
    c2 = lambda n: n * (n - 1) // 2
    dept = sum(c2(n) for n in _count(_dept).values())
    same = sum(c2(n) for n in _count(_course).values())
    over = sum(max(0, n - MAX_TEACHER_PER_DAY) for n in _count(_teacher).values())
    return (SOFT_WEIGHTS["dept_clash"] * dept + SOFT_WEIGHTS["same_day"] * same
            + SOFT_WEIGHTS["teacher_overload"] * over)

HARD_W = soft_upper_bound() + 1


def _extra(counter):
    return sum(c - 1 for c in counter.values() if c > 1)

def hard_cost(table):
    return timetable.check_constraints(table)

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
    dept, cday, tday, same = {}, {}, {}, {}
    for i, (slot, _) in enumerate(table):
        d = _day[slot]
        dept[(_dept[i], slot)] = dept.get((_dept[i], slot), 0) + 1
        cday[(_course[i], d)] = cday.get((_course[i], d), 0) + 1
        tday[(_teacher[i], d)] = tday.get((_teacher[i], d), 0) + 1
        same[(_course[i], slot)] = same.get((_course[i], slot), 0) + 1
    pairs = lambda c: sum(v * (v - 1) // 2 for v in c.values())
    return {"dept_clash": pairs(dept) - pairs(same),      # same-course clashes are already HARD
            "same_day": pairs(cday) - pairs(same),
            "teacher_overload": sum(max(0, v - MAX_TEACHER_PER_DAY) for v in tday.values())}

def soft_cost(table):
    s = soft_breakdown(table)
    return sum(SOFT_WEIGHTS[k] * v for k, v in s.items())

def get_cost(table):
    """OFFICIAL cost for GA and MA (soft version)."""
    return HARD_W * hard_cost(table) + soft_cost(table)

weighted_cost = get_cost

def fitness(table):
    return 1.0 / (1.0 + get_cost(table) / HARD_W)

def evaluate(table):
    h, s = hard_breakdown(table), soft_breakdown(table)
    hard = hard_cost(table)
    assert sum(h.values()) == hard
    soft = sum(SOFT_WEIGHTS[k] * v for k, v in s.items())
    return {"hard": hard, "soft": soft, "cost": HARD_W * hard + soft,
            "fitness": 1.0 / (1.0 + (HARD_W * hard + soft) / HARD_W),
            "hard_detail": h, "soft_detail": s}

def hard_floor():
    total = 0
    for i in range(N):
        total += min((_students[i] > _cap[r]) + (_stype[i] != _rtype[r]) for r in range(len(_cap)))
    return int(total)

if __name__ == "__main__":
    t = timetable.make_table()
    print("HARD_W =", HARD_W, "| soft upper bound =", soft_upper_bound())
    print(evaluate(t))
