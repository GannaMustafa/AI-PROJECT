# Member 5 – Fitness \& Experiments (SOFT VERSION, team-agreed)

## What changed in my files

|file|change|
|-|-|
|`fitness.py`|`get\_cost = HARD\_W\*hard + soft`, `HARD\_W = 2782` (= max possible soft + 1, so 1 hard violation always beats any soft). `hard\_cost` = Member 2's `check\_constraints`. New: `soft\_upper\_bound`, decode rule `hard = cost // HARD\_W`, `soft = cost % HARD\_W`. `fitness = 1/(1+cost/HARD\_W)`.|
|`experiments.py`|decodes the weighted cost into hard/soft; records `soft`, `cost`, `at\_optimum`, `gens\_to\_floor`, `gens\_to\_opt`, `time\_to\_opt\_s`; optimum = `HARD\_W\*floor` (hard = floor, soft = 0).|
|`analysis.py`|separate hard and soft convergence curves, soft breakdown plot, sensitivity plots for hard AND soft, stats on soft/cost, MA effort table.|
|`test\_fitness.py`|8 tests for the new fitness (decode, weight bound, floor, breakdowns). Run together with `test\_soft.py` (Member 4's delta tests) and `test\_ga.py`: **26 passed**.|

Run: `python experiments.py \&\& python analysis.py` (\~2 min total), `pytest test\_fitness.py test\_soft.py test\_ga.py`.

## Results (20 seeds, pop 60, 150 generations, optimum = hard 18 + soft 0)

||GA|MA|
|-|-|-|
|runs at hard floor (18)|1 / 20|20 / 20|
|mean hard|20.95|18.00|
|mean soft|87.8 (±22.7)|**0.0**|
|runs at the optimum (hard 18, soft 0)|0 / 20|**20 / 20**|
|generations to optimum|never|0.55|
|full fitness evaluations|9060|177 (+ ≈77.7k cheap local-search trial moves)|
|total runtime|1.20 s|0.30 s|

Wilcoxon (paired by seed): excess hard p = 1.2e-4, soft p = 8.8e-5, cost p = 8.8e-5, evaluations p = 8.7e-5, time p = 1.9e-6 – all significant.
MA reaches the optimum for every parameter value tested (`sweep\_MA\_effort.csv` ranks the settings by effort instead):
more local search (`ls\_rate` 0.05 → 1.0) needs fewer generations (3.3 → \~0) but more local-search work; `pop\_size` 10 is cheapest.
GA improves with larger population/tournament and mutation ≈ 0.01; see `sensitivity\_hard.png` and `sensitivity\_soft.png`.

## Before vs after (same seeds, 10 runs, to show soft really improves)

||hard|soft|
|-|-|-|
|hard-only cost, GA|21.3|156.9|
|soft cost, GA|20.8|88.8|
|hard-only cost, MA|18.0|186.9|
|soft cost, MA|18.0|0.0|
|(Wilcoxon p = 0.002 for soft, both algorithms; `soft\_version/results/\*.json`.)|||

## Be ready to explain (discussion)

* **Why weighted?** HARD\_W is the exact upper bound of soft + 1 → lexicographic: hard first, soft only breaks ties. Not a guess.
* **Why can MA stop at gen 0–1?** Stop rule is the proven lower bound `HARD\_W\*floor`; local search with room+slot moves fixes almost everything immediately. GA has no stop rule and never reaches it in 150 generations.
* **Why 18, not 0?** 18 sessions have no room that is both big enough and the right type (e.g. labs with 100+ students, biggest lab = 36). Data limitation.
* **Fairness:** evaluations exclude local-search trial moves, so I also report total time (MA is still faster).
* **Limitations:** soft rules are proxies (no student groups/sections in the data); weights 3/5/4 and "max 3 sessions/teacher/day" are our choice; soft = 0 means these rules are easy to satisfy together, not that the timetable is perfect for students.

