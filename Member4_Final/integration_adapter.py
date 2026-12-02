"""Adapter: connects the team's real files to our MA code.

Team files used:
    data_loader.py + data/*.csv   -> Member 1 (real dataset)
    timeTable.py                  -> Member 2 ([slot, room] representation)
    fitness.py                    -> Member 5 (official get_cost)
    ga.py                         -> Member 3 (same operator rules)

Our files that use this adapter:
    local_search.py, memetic.py, ma.py, run_experiments.py
"""

import fitness
import timeTable


class TeamProblem:
    """Same interface as our mock Problem, but backed by the real team data."""

    def __init__(self):
        self.n = len(timeTable.sessions)
        self.num_slots = len(timeTable.time_slots)
        self.num_rooms = len(timeTable.rooms)
        # Save columns once so we never use slow pandas row lookup inside loops
        self.teachers = list(timeTable.sessions["teacher_id"])
        self.courses = list(timeTable.sessions["course_id"])
        self.session_types = list(timeTable.sessions["session_type"])
        self.students = list(timeTable.sessions["students"])
        self.capacity = list(timeTable.rooms["capacity"])
        self.room_types = list(timeTable.rooms["room_type"])
        self._cache = None
        self._cache_key = None

    # ---- representation helpers used by local_search.py ----
    def copy(self, chrom):
        self._cache = None
        return timeTable.copy_table(chrom)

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
        return timeTable.make_table()

    def penalty(self, chrom):
        """Official fitness only: Member 5's fitness.get_cost."""
        return fitness.get_cost(chrom)

    # ---- fast, exact delta costs for local-search trial moves ----
    def _ensure_maps(self, chrom):
        """Cache counts for (room, slot), (teacher, slot), (course, slot)."""
        if self._cache is None or self._cache_key != id(chrom):
            by_room, by_teacher, by_course = {}, {}, {}
            for j in range(self.n):
                slot, room = chrom[j][0], chrom[j][1]
                teacher = self.teachers[j]
                course = self.courses[j]

                by_room.setdefault(slot, {})
                by_room[slot][room] = by_room[slot].get(room, 0) + 1

                by_teacher.setdefault(slot, {})
                by_teacher[slot][teacher] = by_teacher[slot].get(teacher, 0) + 1

                by_course.setdefault(slot, {})
                by_course[slot][course] = by_course[slot].get(course, 0) + 1

            self._cache_key = id(chrom)
            self._cache = (by_room, by_teacher, by_course)
        return self._cache

    def _fixed_cost_for_room(self, i, room):
        """Capacity + room-type penalty if session i used 'room'."""
        total = 0
        if self.students[i] > self.capacity[room]:
            total += 1
        if self.session_types[i] != self.room_types[room]:
            total += 1
        return total

    def _fixed_cost(self, chrom, i):
        """Capacity + room-type penalties for the current room."""
        return self._fixed_cost_for_room(i, chrom[i][1])

    def _clashes(self, chrom, i, slot):
        """Exact clash delta contribution of session i if it were at 'slot'.

        check_constraints charges each group P(c) = max(c-1, 0). Moving one
        session out of / into a group changes that group's penalty by
        min(#other sessions in the group, 1), not by #other sessions. This
        returns the sum of those per-group deltas (room, teacher, course).
        """
        by_room, by_teacher, by_course = self._ensure_maps(chrom)
        same = 1 if slot == chrom[i][0] else 0  # session i counted in its own slot
        others = lambda m, key: m.get(slot, {}).get(key, 0) - same
        return (min(others(by_room, chrom[i][1]), 1)
                + min(others(by_teacher, self.teachers[i]), 1)
                + min(others(by_course, self.courses[i]), 1))

    def event_cost(self, chrom, i):
        return self._fixed_cost(chrom, i) + self._clashes(chrom, i, self.get_slot(chrom, i))

    def cost_if_moved(self, chrom, i, slot):
        return self._fixed_cost(chrom, i) + self._clashes(chrom, i, slot)

    def cost_if_room_changed(self, chrom, i, room):
        """Exact penalty contribution if session i used 'room'.

        The slot, teacher and course are unchanged, so only the room-group
        delta and the fixed room penalties change. Group deltas use
        min(#other sessions, 1) to match check_constraints P(c)=max(c-1,0).
        """
        by_room, by_teacher, by_course = self._ensure_maps(chrom)
        slot = chrom[i][0]
        old_room = chrom[i][1]
        return (self._fixed_cost_for_room(i, room)
                + min(by_room.get(slot, {}).get(room, 0) - (1 if room == old_room else 0), 1)
                + min(by_teacher.get(slot, {}).get(self.teachers[i], 0) - 1, 1)
                + min(by_course.get(slot, {}).get(self.courses[i], 0) - 1, 1))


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
        return timeTable.copy_table(child1)

    def mutate(self, chrom, num_slots, rate, rnd):
        child = timeTable.copy_table(chrom)
        for i in range(len(child)):
            if rnd.random() < rate:
                what = rnd.choice(["slot", "room", "both"])
                if what in ("slot", "both"):
                    child[i][0] = rnd.randrange(num_slots)
                if what in ("room", "both"):
                    child[i][1] = rnd.randrange(len(timeTable.rooms))
        return child
