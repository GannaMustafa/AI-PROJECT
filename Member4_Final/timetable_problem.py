import random


class Problem:
    """Small stand-in for the real data from Member 1. Replace it later."""

    def __init__(self, n_courses=8, hours=3, n_lecturers=4,
                 n_days=3, periods=4, seed=1):
        rnd = random.Random(seed)
        self.num_slots = n_days * periods          # 3 days x 4 periods = 12 slots
        lecturer_of = [rnd.randrange(n_lecturers) for _ in range(n_courses)]

        # One event per teaching hour: (course, lecturer)
        self.events = [(c, lecturer_of[c])
                       for c in range(n_courses)
                       for _ in range(hours)]
        self.n = len(self.events)                   # 8 courses x 3 hours = 24 events

        # conflict[a][b] = number of study plans containing both courses a and b
        self.conflict = [[0] * n_courses for _ in range(n_courses)]
        for _ in range(30):
            plan = rnd.sample(range(n_courses), 4)
            for a in plan:
                for b in plan:
                    if a != b:
                        self.conflict[a][b] += 1

    def random_individual(self, rnd=random):
        """A random timetable: one slot number per event."""
        return [rnd.randrange(self.num_slots) for _ in range(self.n)]

    # Helpers used by local_search.py (work for both mock and real genes)
    def copy(self, chrom):
        return chrom[:]

    def get_slot(self, chrom, i):
        return chrom[i]

    def set_slot(self, chrom, i, slot):
        chrom[i] = slot

    def pair_cost(self, i, j):
        """Penalty for putting events i and j in the same slot."""
        (c1, l1), (c2, l2) = self.events[i], self.events[j]
        cost = 0
        if l1 == l2:
            cost += 1000                  # hard: same lecturer twice
        if c1 == c2:
            cost += 1000                  # hard: same course twice
        else:
            cost += self.conflict[c1][c2] # soft: students wanting both courses
        return cost

    def event_cost(self, chrom, i):
        """How much event i is clashing right now."""
        return sum(self.pair_cost(i, j)
                   for j in range(self.n)
                   if j != i and chrom[j] == chrom[i])

    def cost_if_moved(self, chrom, i, slot):
        """How much event i would clash if moved to this slot."""
        return sum(self.pair_cost(i, j)
                   for j in range(self.n)
                   if j != i and chrom[j] == slot)

    def penalty(self, chrom):
        """Total penalty of a timetable. Lower is better, 0 is perfect."""
        total = 0
        for i in range(self.n):
            for j in range(i + 1, self.n):
                if chrom[i] == chrom[j]:
                    total += self.pair_cost(i, j)
        return total