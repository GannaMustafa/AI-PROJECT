Member 4 - Memetic Algorithm (MA) deliverables
=============================================

These files are my part of the AI310/CS361 project:
"Solving a Faculty's Timetable Scheduling Problem using a GA and an MA".

FILES
-----
ma.py
    Adapter for the team's experiment framework. Provides run_ma(...)
    returning (best, history), with history lists: best_cost, avg_cost,
    best_hard, evaluations, fitness_evals, ls_evals, seconds.

memetic.py
    run_memetic(...) = GA + local search. With ls_rate=0 it is a plain GA,
    giving a fair baseline: same operators and parameters, only local
    search differs. Uses one shared seeded RNG and separate counters.

local_search.py
    Hill climbing. For a clashing session it tries every other slot AND
    every other room, accepting only strict improvements. Therefore it can
    never make a timetable worse. Slot moves fix clashes; room moves fix
    capacity and room-type violations.

integration_adapter.py
    Connects my MA to the team's final files:
      - data_loader.py + data/  (Member 1: data)
      - timeTable.py            (Member 2: [slot, room] representation)
      - ga.py operator rules    (Member 3)
      - fitness.py get_cost     (Member 5)
    penalty() calls ONLY fitness.get_cost. Local-search trial moves use
    exact fast delta costs that match Member 2's final check_constraints.
    Member 5's delta fix (min(#other,1) per group, for P(c)=max(c-1,0))
    has been applied to _clashes() and cost_if_room_changed().
    hard_floor() computes the unavoidable penalty from the data (18 here).

run_experiments.py
    Runs GA vs MA on the real dataset, 20 seeds, plus an equal-evaluation
    GA run, and writes results_real.csv.

test_memetic.py
    Proves hill climbing never increases the penalty.
    Run with: python test_memetic.py

timetable_problem.py
    Small mock used only by test_memetic.py. The real experiments do NOT
    use it; they use the adapter and the team's real data.

results_real.csv
    Final results on the real dataset (89 sessions, 40 slots, 10 rooms).

EXPECTED FILE FROM MEMBER 5
---------------------------
My code expects fitness.py to contain:

    import timeTable

    def get_cost(table):
        return timeTable.check_constraints(table)

Weights are 1 per violation, as agreed from Member 2's final constraints.
The results below were produced with a local stand-in using exactly this
interface. If Member 5's final file matches it, no change is needed.

HOW TO RUN
----------
Put these files next to the team's files (data_loader.py, timeTable.py,
ga.py, fitness.py and the data/ folder) at the repository root, then run:

    python test_memetic.py
    python run_experiments.py

RESULTS SUMMARY
---------------
Hard floor computed from the final data = 18 (not 10: 18 sessions cannot
be placed in any room without a capacity or room-type violation).

Setting           mean best   best   std   floor gen   sec   evals   ls evals
GA (ls=0)             30.4      26   2.7          -    0.41   2830          0
MA 10%                18.0      18   0.0        2.8    0.96   3108     291771
MA 30%                18.0      18   0.0        1.1    2.03   3668     862408
MA 100%               18.0      18   0.0        0.5    5.87   5630    2875307
GA (equal work)       22.4      20   1.7          -    0.87   5630          0

MA reaches the true floor (18) in every run. At equal fitness evaluations
(5630), plain GA only reaches 22.4, so MA is clearly better.

NOTES
-----
- With the old slot-only search, ls_passes 1, 3 and 5 were identical.
  After adding room moves, a single pass sometimes leaves a slightly higher
  cost than 3/5 on individual timetables, but the full MA reaches the same
  final floor (18) for 1, 3 and 5. We keep 1 because it is fastest.
- Full fitness calls and local-search trial moves are counted separately.
- Student Conflict is not implemented because the data has no year/section;
  this should be written as a limitation in the report.
