# LIFELINE — Algorithmic Relief-Command Engine

**Design and Analysis of Algorithms · Group 39 · FAST-NUCES Islamabad**

LIFELINE simulates seven days of disaster-relief planning. It chooses routes around road closures, selects supplies within truck capacity, schedules rescue windows, and dispatches alarms by urgency. Nine algorithm modules compare each decision with a baseline so readers can see how the choices affect cost, solution quality, or runtime.

[Final report](report.pdf) · [Phase 1 proposal](proposal/proposal.pdf) · [Experiment predictions](prediction_log.md) · [Team members](members.txt) · [Repository details](repository.txt)

## Team members and collaborators

### Group 39 team

| Team member | Roll number | Section | GitHub |
| --- | --- | --- | --- |
| Ch Faizan Zahid | 22I-0533 | B | [@faizanzahid-ai](https://github.com/faizanzahid-ai) |
| Mohid Abbas | 22I-0074 | B | [@Mohid-Abbas](https://github.com/Mohid-Abbas) |

### Repository collaborators

The repository metadata lists [@Rida-Zubair](https://github.com/Rida-Zubair), [@aymanirshad](https://github.com/aymanirshad), [@mariamshaiq](https://github.com/mariamshaiq), and [@Mohid-Abbas](https://github.com/Mohid-Abbas) as collaborators.

## Quick start

Run these commands from the folder containing `run.py`. Use Python 3.10 or newer and install the dependencies into your active Python environment.

```sh
python -m pip install -r requirements.txt
python run.py verify
python run.py campaign 39-47
python -m streamlit run app/streamlit_app.py
```

The verification command checks the bundled CSV hashes, validates all 50 cases, and reproduces 120 Tier S reference claims. Case `39-47` is designed to expose a weakness in greedy loading. In its seven-day campaign, knapsack DP delivers **579 value units** versus **344** for the greedy baseline. All **89** daily constraint checks pass. [Campaign output](results/campaign/campaign_39-47.txt)

![Streamlit campaign view for case 39-47](results/screenshots/campaign_39-47.png)

## How the project works

1. **Phase 1 generates and validates the inputs.** The generator uses seed 39 to create the 50-case Excel workbook. It includes known feasible solutions, small cases with exact reference answers, and cases designed to expose weaknesses in specific algorithms. The validator checks the workbook structure and case rules. [Phase 1 files](data/iteration1/README.md)
2. **Phase 2 loads the cases and runs the decision engine.** The loader reads the bundled CSV export or an Excel workbook. Each simulated day applies road closures and other scenario changes before calculating routes, cargo, rescue windows, dispatch order, radio matches, and cable links. A separate planning brief handles tasks whose inputs stay fixed across the seven days. [Dataset provenance](data/README.md)
3. **Experiments compare implementations.** The benchmark scripts measure runtime, operation counts, and peak memory. The analysis scripts produce comparison tables and plots, and Streamlit exposes the cases, module outputs, campaigns, and recorded results. [Final report](report.pdf)

## Run and reproduce

| Command | Purpose |
| --- | --- |
| `python run.py list` | List case IDs, tiers, and input sizes |
| `python run.py day 39-47 3` | Inspect the food-shortage day for case 39-47 |
| `python run.py campaign 39-04` | See how the engine reports and skips unreachable trips |
| `python run.py --data data/iteration1/cases.xlsx list` | Load the original Excel workbook |
| `python -m pytest -q -p no:cacheprovider tests` | Run the test suite without replacing the saved test summary |
| `python run.py all` | Verify, test, run fault injection, regenerate campaigns and benchmarks, analyse results, and rebuild the report |

`python run.py all` took about **75 minutes** in the recorded environment and overwrites generated results and the final report. Individual reproduction commands include `test`, `faults`, `campaigns`, `experiments`, `analyse`, and `report`. The analysis expects complete benchmark data across all families.

## Project layout

| Path | Contents |
| --- | --- |
| [`run.py`](run.py) | Command-line entry point |
| [`src/lifeline/`](src/lifeline/) | Loader, validators, campaign coordinator, shared data structures, and modules A–I |
| [`app/`](app/) | Streamlit interface for Phase 1 and Phase 2 |
| [`data/iteration1/`](data/iteration1/) | Original workbook, generator, validator, and proposal |
| [`data/master/`](data/master/) | Default CSV dataset, version `group39-local-1`, with a SHA-256 manifest |
| [`tests/`](tests/) | Unit, integration, and Streamlit tests, independent reference implementations, and fault injection |
| [`experiments/`](experiments/) | Benchmark runner, analysis, and report generation |
| [`results/`](results/) | Saved campaign outputs, measurements, plots, tables, and screenshots |

## Recorded results

- **Tests.** the saved run reports **796 passing tests**. The final fault-injection log records **31 of 31** injected defects caught by the suite. [Test summary](results/test_summary.txt) · [Fault-injection log](results/fault_injection.txt)
- **Benchmarks.** the final results contain **299 measurements**, including runs marked as unfinished. Round 2 was excluded because it lacked a recorded prediction. [Final results](results/results.csv) · [Comparison table](results/tables/comparison.csv) · [Unfinished runs](results/tables/dnf.csv)
- **Dataset scope.** the engine was evaluated on Group 39’s 50 local cases and synthetic benchmark inputs. The merged course dataset was unavailable. [Dataset notes](data/README.md)

## Decision modules

| Module | Input -> output, objective | Primary | Baseline |
|---|---|---|---|
| A | n crates, capacity W -> set of weight <= W, maximum value | KnapsackDP O(nW) | GreedyRatio O(n log n) |
| B | directed costs minutes + penalty(destination), closed roads -> cheapest route or none, reachable set, fewest-roads route | Dijkstra O((V+E) log V), BFS O(V+E) | Bellman-Ford O(VE) |
| C | n windows -> compatible set, most windows or most value (touching allowed) | EarliestFinish, WeightedDP O(n log n) | exhaustive O(2^n), GreedyValue heuristic |
| D | n alarms -> release order, one per tick, urgency order | BucketQueue O(n) | BinaryHeap O(n log n), UnsortedScan |
| E | log, phrase, two reports -> all positions; minimum edit script; minimum prefix-free code | KMP, Wagner-Fischer, Huffman | naive search, positional edit, fixed code |
| F | network -> cheapest roads linking all reachable locations | Kruskal with counting sort and union-find | Prim with heap |
| G | dimensions -> bracketing with fewest multiplications; drum prices -> best cut | interval DP O(n^3), DP O(L^2) | largest dimension first, best price per unit |
| H | rules -> assignment or none; rations -> exact selection or none; sites -> short closed tour; graph, k -> cover or none | CDCL; meet in the middle (n <= 40) or sum table; Held-Karp (n <= 12) or 2-opt; bounded search tree | brute force; nearest neighbour; matching rule |
| I | sites -> closest pair; two numbers -> product | divide and conquer, Karatsuba | all pairs, schoolbook |

Tie-breaking rules use IDs where specified. Checksum numbers: the serials of the first and of the second half of the crates,
concatenated. Statuses: `OK`, `INFEASIBLE` (proved), `UNKNOWN` (search budget spent, never a guess). Malformed input raises
`InvalidInput` or `DataError`.

### Operation counters

| Family | `ops` counts | counted separately (preprocessing) |
|---|---|---|
| A, C, G | table cells, splits, probes, conflict tests, items examined, calls | comparisons and moves of sorting |
| A2, A3 | key comparisons + element moves (swap = 2) | - |
| B | nodes + edges + relaxations + queue operations (Bellman-Ford: relaxations + rounds) | - |
| D | comparisons + moves, bucket scans | - |
| E | character comparisons; cells; heap comparisons + moves | failure table; symbols counted |
| F | edges + finds + find steps + unions, or edges + queue operations + comparisons | counting-sort reads and placements |
| H | decisions + propagations + conflicts; assignments + rule checks; steps; sums; transitions; search nodes | sums built, nearest-neighbour start |
| I | distance computations; limb products | sorting |

Counters run inside the timed code, so they are part of the measured time. Sums over different kinds of operations compare
one algorithm across sizes; across algorithms they are only indicative. No algorithm uses recursion on the map, so no stack
depth is reported.

## Retained and changed since the proposal

| Choice | Status | Reason |
|---|---|---|
| A, B, D, F, G, I primary and baseline | retained | work as proposed |
| A branch and bound, F Boruvka, G memoised recursion (candidates) | not implemented | not selected in the proposal |
| B | added BFS route as the simple choice | Bellman-Ford returns the same answer, so it cannot show a quality difference in the campaign |
| C baseline | added GreedyValue | exhaustive search does not finish above about 70 windows |
| D | added unsorted scan; first-come policy in the campaign | the heap gives the same order, so it shows no quality difference |
| E | added positional edit and fixed code | the proposal named a baseline for search only |
| H rations | sum table above 40 rations | 2^(n/2) is out of reach at n = 50 to 100 |
| H tour | Held-Karp up to 12 sites (the proposal said tier S), 2-opt above | exact answers stay cheap a little longer |
| H cover | degree rules and a degree bound instead of the O(1.2738^k) algorithm | simpler, and enough for our graphs; the 1.2738^k bound is NOT claimed |
| H cover, campaign | matching rule as baseline | brute force does not finish on tier M and L |

## Recommendation (Problem N)

To the lead designer. Experiments are those of `results/tables` and the report.

| Module | Ship | Evidence | Assumption | Wrong when, and the measurement that tells |
|---|---|---|---|---|
| A | KnapsackDP | A1: 0.80 s at 1600 crates; trap 39-47: greedy gets 344 of 579 over the campaign (43 of 90 on five of the days) | integer kilograms, nW at most about 10^7 | capacity in grams: watch n x W; above 10^8 cells greedy with a measured gap (at most 0.31% in A1) is the better choice |
| B | Dijkstra | B2: 1153 times faster than Bellman-Ford on 39-48; fewest roads costs 118 instead of 8 there | no negative costs | a bonus makes a step negative: the input check raises; count such steps |
| C | WeightedDP | C1: 0.087 s at 16000 windows, 41083 against 18648 for value-first | one team | two or more teams: the DP answers the wrong question; count windows refused only because of overlap |
| D | BucketQueue | D1: 7.2 times faster than the heap at 16000 alarms | 10 priority levels, arrivals in (tick, id) order | many levels: watch bucket scans per release; above log2(backlog) use the heap. Starvation: watch the mean wait of priority 1 (above 400 ticks on 39-24) |
| E | KMP, Wagner-Fischer, Huffman | E2: 18 times faster than naive at m = 40; E1: equal on ordinary logs; E4: 20% to 24% fewer bits | exact phrases, reports up to a few thousand symbols | Wagner-Fischer memory: 88 MB at 1600 symbols, quadratic; watch peak memory, above 1 GB use a linear-space method |
| F | Kruskal | F1: 4.0 times faster than Prim at V = 16000, same cost | small integer cable costs | cost range far above E: counting sort's table dominates; watch max cost / E |
| G | Chain DP; drum DP | G1: greedy chain 12 times worse at 400 stages; drum greedy never lost on our 50 cases (G2) | n up to about 500 | n = 1000 would need about 20 s (n^3 from 1.27 s at 400); drum: if the measured greedy gap stays 0, the rule of thumb is enough |
| H | CDCL; **sum table, not meet in the middle**; Held-Karp to 12 sites, 2-opt above; CoverFPT | H1: 0.0006 s at 50 switches; H3: sum table 105 times faster at 40 rations; H5: 2-opt 16% to 19% shorter than nearest neighbour; H6, X2: at most 159 search nodes | rations at most 1000; graphs easy for the degree bound | ration values in the millions: watch the target, when it exceeds 2^(n/2) meet in the middle wins; cover: watch search nodes, UNKNOWN appears at the budget |
| I | Divide and conquer; Karatsuba | I1: 42 times faster at 3000 sites; I2: 7.4 times at 12800 digits | sites spread out, numbers above about 100 digits | many sites on one vertical line: watch distance computations per site |

The three failure modes that worry us most, worst first:

1. **Silent wrong data.** Every answer is only as good as the case. A wrong but legal wave or capacity passes all checks.
2. **Starvation of low priorities and one-day thinking.** The release order is optimal for urgency and lets priority 1 wait for
   hundreds of ticks; each day is planned alone, so a stop that becomes unreachable tomorrow is not served today.
3. **Memory of the tables** (knapsack flags nW bytes, edit table, meet in the middle 177 MB at 40 rations): it grows faster than anyone
   expects and ends the program instead of slowing it down.

## Known limitations

- Not run on the merged master dataset (see `data/README.md`), so the prescribed sample of other groups' cases was not used.
- Our data is too easy for two choices: the drum rule is optimal on all 50 cases and every sensor cover falls in one search
  node. The synthetic X1 did not fix the first (see the prediction log).
- 2-opt tours above 12 sites are not proved optimal.
- Times were taken on a laptop that varies by tens of percent between rounds; family H was measured in Round 1 only,
  part of it possibly while packages were being installed.
- Round 2 of the experiments is void: it ran without a recorded prediction (`prediction_log.md`).
- The campaign treats the days as independent: crates return every morning.
- Wagner-Fischer keeps the whole table; results above the report length in E3 use repeated reports.
