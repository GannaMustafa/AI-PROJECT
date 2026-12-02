"""
SUGGESTED fix for Member 4 (NOT applied to the team's files).
Drop-in subclass of integration_adapter.TeamProblem; to adopt it, copy the two methods
into TeamProblem (or use TeamProblemFixed in ma.py / run_experiments.py).

Why: check_constraints charges each group  P(c) = max(c-1, 0)  (c = sessions in the group).
Moving ONE session out of a group of size c changes P by  P(c-1) - P(c) = -1   (c >= 2, else 0)
Moving it INTO a group of size c changes P by            P(c+1) - P(c) = +1   (c >= 1, else 0)
So per group the change is  min(#other_sessions_in_group, 1)  - NOT #other_sessions_in_group.
(The group penalty itself is still c-1; only the *move delta* is capped at 1.)
"""
from integration_adapter import TeamProblem


class TeamProblemFixed(TeamProblem):
    def _clashes(self, chrom, i, slot):
        by_room, by_teacher, by_course = self._ensure_maps(chrom)
        same = 1 if slot == chrom[i][0] else 0          # session i is counted in its own slot
        others = lambda m, key: m.get(slot, {}).get(key, 0) - same
        return (min(others(by_room, chrom[i][1]), 1)
                + min(others(by_teacher, self.teachers[i]), 1)
                + min(others(by_course, self.courses[i]), 1))

    def cost_if_room_changed(self, chrom, i, room):
        by_room, by_teacher, by_course = self._ensure_maps(chrom)
        slot, old_room = chrom[i][0], chrom[i][1]
        return (self._fixed_cost_for_room(i, room)
                + min(by_room.get(slot, {}).get(room, 0) - (room == old_room), 1)
                + min(by_teacher.get(slot, {}).get(self.teachers[i], 0) - 1, 1)
                + min(by_course.get(slot, {}).get(self.courses[i], 0) - 1, 1))
