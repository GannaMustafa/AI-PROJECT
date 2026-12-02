def hill_climb(problem, chrom, max_passes=3):
    """
    Improve a timetable by moving clashing events to better slots/rooms.

    Returns:
        (improved copy, number of moves tested)

    The original 'chrom' is never changed. Every accepted move must strictly
    lower the exact penalty contribution, so the total penalty can never
    increase. Our mock test problem has no rooms, so room moves are optional.
    """
    chrom = problem.copy(chrom)
    tested = 0
    can_move_room = (hasattr(problem, "num_rooms") and
                     hasattr(problem, "set_room") and
                     hasattr(problem, "cost_if_room_changed"))

    for _ in range(max_passes):
        improved = False

        # Deal with the worst-clashing events first
        order = sorted(range(problem.n),
                       key=lambda i: -problem.event_cost(chrom, i))

        for i in order:
            current = problem.event_cost(chrom, i)
            if current == 0:
                continue                  # this event is fine, leave it

            # ---- 1. try every other timeslot (room unchanged) ----
            best_slot = problem.get_slot(chrom, i)
            best_cost = current
            for slot in range(problem.num_slots):
                if slot == problem.get_slot(chrom, i):
                    continue
                cost = problem.cost_if_moved(chrom, i, slot)
                tested += 1
                if cost < best_cost:      # only accept a strict improvement
                    best_slot, best_cost = slot, cost

            if best_slot != problem.get_slot(chrom, i):
                problem.set_slot(chrom, i, best_slot)   # Lamarckian write-back
                improved = True

            # ---- 2. try every other room at the (possibly new) slot ----
            if can_move_room:
                current = problem.event_cost(chrom, i)
                if current > 0:
                    best_room = chrom[i][1]
                    best_cost = current
                    for room in range(problem.num_rooms):
                        if room == chrom[i][1]:
                            continue
                        cost = problem.cost_if_room_changed(chrom, i, room)
                        tested += 1
                        if cost < best_cost:
                            best_room, best_cost = room, cost

                    if best_room != chrom[i][1]:
                        problem.set_room(chrom, i, best_room)
                        improved = True

        if not improved:
            break                         # no improvement left, stop early

    return chrom, tested
