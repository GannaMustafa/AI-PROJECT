"""Adapter: connects the team's real files to our MA code.

[SOFT VERSION] Changes vs. the original are marked with  # SOFT  /  # FIX.
- FIX : move deltas count each group once  (min(#others,1)), the exact change of max(c-1,0).
- SOFT: event_cost / cost_if_* now include the soft constraints, weighted exactly like fitness.get_cost.


Team files used:
    data_loader.py + data/*.csv   -> Member 1 (real dataset)
    timetable.py                  -> Member 2 ([slot, room] representation)
    fitness.py                    -> Member 5 (official get_cost)
    ga.py                         -> Member 3 (same operator rules)

Our files that use this adapter:
    local_search.py, memetic.py, ma.py, run_experiments.py
"""

import fitness
import timetable


class TeamProblem:
    """Same interface as our mock Problem, but backed by the real team data."""

    def __init__(self):
        self.n = len(timetable.sessions)
        self.num_slots = len(timetable.time_slots)
        self.num_rooms = len(timetable.rooms)
        # Save columns once so we never use slow pandas row lookup inside loops
        self.teachers = list(timetable.sessions["teacher_id"])
        self.courses = list(timetable.sessions["course_id"])
        self.session_types = list(timetable.sessions["session_type"])
        self.students = list(timetable.sessions["students"])
        self.capacity = list(timetable.rooms["capacity"])
        self.room_types = list(timetable.rooms["room_type"])
        self.depts = list(fitness.SESSION_DEPT)            # SOFT
        self.slot_day = list(fitness.SLOT_DAY)             # SOFT
        self._cache = None
        self._cache_key = None

    # ---- representation helpers used by local_search.py ----
    def copy(self, chrom):
        self._cache = None
        return timetable.copy_table(chrom)

    def get_slot(self, chrom, i):
        return chrom[i][0]

    def set_slot(self, chrom, i, slot):
        chrom[i][0] = slot          # room stays the same
        self._cache = None          # cached counts are now out of date

    def set_room(self, chrom, i, room):
        """Available for future room moves; slot-only search does not use it."""
        chrom[i][1] = room
        self._cache = None

    # ---- Problem interface used by memetic.py ----
    def random_individual(self, rnd=None):
        return timetable.make_table()

    def penalty(self, chrom):
        """Official fitness only: Member 5's fitness.get_cost."""
        return fitness.get_cost(chrom)

    # ---- fast, exact delta costs for local-search trial moves ----
    def _ensure_maps(self, chrom):
        """Counts of (slot,room) (slot,teacher) (slot,course) (slot,dept) (course,day) (teacher,day)."""
        if self._cache is None or self._cache_key != id(chrom):
            room, teach, crs, dept, cday, tday = {}, {}, {}, {}, {}, {}
            for j in range(self.n):
                slot, r = chrom[j][0], chrom[j][1]
                d = self.slot_day[slot]
                for dic, key in ((room, (slot, r)), (teach, (slot, self.teachers[j])),
                                 (crs, (slot, self.courses[j])), (dept, (slot, self.depts[j])),
                                 (cday, (self.courses[j], d)), (tday, (self.teachers[j], d))):
                    dic[key] = dic.get(key, 0) + 1
            self._cache_key = id(chrom)
            self._cache = (room, teach, crs, dept, cday, tday)
        return self._cache

    def _fixed_cost_for_room(self, i, room):
        """Capacity + room-type violations if session i used 'room' (hard, weight 1)."""
        total = 0
        if self.students[i] > self.capacity[room]:
            total += 1
        if self.session_types[i] != self.room_types[room]:
            total += 1
        return total

    def _fixed_cost(self, chrom, i):
        return self._fixed_cost_for_room(i, chrom[i][1])

    def _contrib(self, chrom, i, slot, room):
        """Exact share of get_cost caused by session i if it sits at (slot, room); others unchanged.
        Differences of this value between two placements == difference of fitness.get_cost.
        """
        room_m, teach_m, crs_m, dept_m, cday_m, tday_m = self._ensure_maps(chrom)
        cur_slot, cur_room = chrom[i]
        cur_day, day = self.slot_day[cur_slot], self.slot_day[slot]
        t, c, d = self.teachers[i], self.courses[i], self.depts[i]
        same_slot = 1 if slot == cur_slot else 0           # i is counted in its own slot
        same_day = 1 if day == cur_day else 0

        k_room = room_m.get((slot, room), 0) - (same_slot if room == cur_room else 0)
        k_teach = teach_m.get((slot, t), 0) - same_slot
        k_crs = crs_m.get((slot, c), 0) - same_slot
        k_dept = dept_m.get((slot, d), 0) - same_slot
        k_cday = cday_m.get((c, day), 0) - same_day
        load = tday_m.get((t, day), 0) - same_day

        # HARD (weight 1 inside check_constraints): a group is charged max(c-1,0), so adding/removing
        # one member changes it by min(#others, 1)                                   # FIX
        hard = (self._fixed_cost_for_room(i, room)
                + min(k_room, 1) + min(k_teach, 1) + min(k_crs, 1))
        # SOFT (pairs): adding i to a group with k others adds k pairs
        W = fitness.SOFT_WEIGHTS
        over = (max(0, load + 1 - fitness.MAX_TEACHER_PER_DAY)
                - max(0, load - fitness.MAX_TEACHER_PER_DAY))
        soft = (W["dept_clash"] * (k_dept - k_crs)
                + W["same_day"] * (k_cday - k_crs)
                + W["teacher_overload"] * over)
        return fitness.HARD_W * hard + soft

    def event_cost(self, chrom, i):
        return self._contrib(chrom, i, chrom[i][0], chrom[i][1])

    def cost_if_moved(self, chrom, i, slot):
        return self._contrib(chrom, i, slot, chrom[i][1])

    def cost_if_room_changed(self, chrom, i, room):
        return self._contrib(chrom, i, chrom[i][0], room)


def hard_floor():
    """Unavoidable penalty: sum of each session's best possible room.

    A session must occupy one room. If every room is either too small or
    the wrong type, at least one violation is unavoidable. This gives the
    true floor from Member 2's final data/constraints.
    """
    problem = TeamProblem()
    return sum(min(problem._fixed_cost_for_room(i, room)
                   for room in range(problem.num_rooms))
               for i in range(problem.n))


class TeamOperators:
    """Member 3's operator rules, using the one shared seeded RNG."""

    def __init__(self, crossover_type="one_point"):
        self.crossover_type = crossover_type

    @staticmethod
    def tournament(pop, fits, k, rnd):
        picks = rnd.sample(range(len(pop)), k)
        return pop[min(picks, key=lambda i: fits[i])]

    def crossover(self, a, b, rnd):
        n = len(a)
        if self.crossover_type == "one_point":
            point = rnd.randint(1, n - 1)
            child1 = a[:point] + b[point:]
        else:  # uniform crossover, same as Member 3's ga.py
            child1 = []
            for i in range(n):
                child1.append(a[i] if rnd.random() < 0.5 else b[i])
        return timetable.copy_table(child1)

    def mutate(self, chrom, num_slots, rate, rnd):
        child = timetable.copy_table(chrom)
        for i in range(len(child)):
            if rnd.random() < rate:
                what = rnd.choice(["slot", "room", "both"])
                if what in ("slot", "both"):
                    child[i][0] = rnd.randrange(num_slots)
                if what in ("room", "both"):
                    child[i][1] = rnd.randrange(len(timetable.rooms))
        return child
