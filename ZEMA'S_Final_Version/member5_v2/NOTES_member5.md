# Member 5 – Fitness Evaluation & Performance Experiments

## Files (mine)
| file | purpose |
|---|---|
| `fitness.py` | `get_cost` (official, = Member 2's `check_constraints`) + `fitness`, `hard_breakdown`, `soft_breakdown`, `evaluate`, `hard_floor`, `weighted_cost` |
| `test_fitness.py` | tests for fitness.py and for Member 4's local search on the real data |
| `experiments.py` | GA (Member 3) vs MA (Member 4): 20 seeds + parameter sweeps |
| `analysis.py` | summary table, Wilcoxon / paired t-test, convergence, boxplots, hard breakdown, sensitivity |

Run: `python experiments.py && python analysis.py` (add `--quick` for a smoke test), `pytest test_fitness.py test_ga.py`.

## Design decision: what `get_cost` is
`get_cost(table)` is kept **identical** to `timeTable.check_constraints` (hard violations, weight 1).
`ga.py`, `ma.py`, `memetic.py` and `integration_adapter.py` depend on exactly this, and Member 4's
local-search delta costs only match this definition. Soft constraints are computed separately
(`soft_breakdown`, `soft_cost`) and used for **reporting**, not for the search.

## Required changes in other members' files (I changed none of them)
1. **Member 4 – `integration_adapter.py`, `_clashes()` and `cost_if_room_changed()`** (the "exact delta" claim is not true yet).
   `check_constraints` charges every group `P(c) = max(c-1, 0)`, where c = sessions in the group.
   Moving ONE session out of / into a group changes that group's penalty by
   `P(c-1)-P(c) = -1` (if c >= 2) and `P(c+1)-P(c) = +1` (if c >= 1), i.e. by **min(#other sessions in the group, 1)**.
   The adapter uses `#other sessions` (= c-1) as the *delta*, which is only right when the group has exactly 2 sessions;
   with 3+ it over-estimates (e.g. group of 4: penalty 3, moving one out saves 1, the adapter says 3).
   The group penalty itself is NOT capped; only the per-move delta is.
   Fix = `delta_fix_for_member4.py` (a drop-in subclass; the team's files are untouched).
   Verified against `fitness.get_cost`: random tables 83 mismatches -> 0 (of 2000 moves);
   dense tables with groups of 4+ sessions 1863 -> 0 (of 2000).
   With the current code hill climbing still never increased the real cost in the tests (empirical, not a proof),
   so the reported results stay valid; the fix makes the "never worse" claim provable.
2. **Member 4 – `README_member4.txt`**: change "exact fast delta costs" → "fast delta costs" (or apply fix 1 first).
3. **Optional, Member 3 – `ga.py`**: `NUM_SLOTS = 40` is hard-coded; use `len(time_slots)` (import it from timeTable).
   `history["best_hard"]` equals `best_cost` now (same function) – harmless.

## Results (real data: 89 sessions, 40 slots, 10 rooms; unavoidable hard floor = 18)
See `results/summary.csv`, `results/stats.txt`, `results/*.png`.
* MA reaches the floor in 20/20 runs (≈0.8 generations, 0.17 s); GA reaches it in 1/20 (mean 21.2 hard, 0.80 s).
  Wilcoxon p ≈ 1e-4 for excess hard violations. MA needs ≈200 full evaluations + ≈83k cheap local-search trial moves; GA uses 9060 full evaluations.
* GA sensitivity: larger population, larger tournament, uniform crossover and mutation ≈ 0.01 help; mutation 0.1 is very bad.
* MA reaches the floor for every parameter value tested, so settings differ only in effort (`sweep_MA_effort.csv`):
  higher `ls_rate` → fewer generations but more time; small populations are cheapest.

## Limitations to state in the report
* **Soft constraints are not optimised by either algorithm** (cost is hard-only). MA's final soft penalty (≈192) is
  *higher* than GA's (≈151): once the hard floor is hit MA stops. Soft penalties here are a proxy (department clash, same-day, teacher overload).
* No student groups/sections in the data → real student-clash constraint can't be evaluated.
* Floor 18 comes from the data (sessions whose course has more students than any suitable room holds, e.g. labs).
* Equal fitness-evaluation budgets hide the local-search trial moves, so time (s) is reported as well.

## If the team wants soft constraints inside the search
Needs (a) soft deltas in `integration_adapter._clashes`/`cost_if_*` (b) `ma.py`'s stop condition changed (it stops at the hard floor)
(c) `get_cost` switched to `weighted_cost`. I can prepare this as a separate experiment without touching the shared files.
