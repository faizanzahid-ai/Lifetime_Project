# Prediction Log

Rules we follow: the entry is written before the round is run; the runner stores the SHA-256 of this file at
start (`results/environment.json`, field `prediction_log_sha256_at_start`); after the run the outcome is
appended and the predictions above it are left as they were, right or wrong.

How these entries were made: the predictions were drafted with AI assistance. They were written on the machine
that ran the experiments, before the run, but the file was **not committed to Git before the run**; the file
hash is the only evidence of the order.

What was already known when Round 1 was written: the unit tests, the 120 tier-S claims and the campaigns had
been run once, so the solution quality of greedy loading, the drum rule and the window rule on seven cases had
been seen. No timing experiment had been run.

Cost model used for all time predictions: one step of a simple Python inner loop costs about 50 ns.

---

## Round 1 - entry of 2026-11-29, written before `python run.py experiments`

Format: expected winner, a number with a tolerance, and the reason. "Slope" is the log-log slope of time
against size. Ratios are baseline time / primary time at the largest common size.

### A. Relief inventory
- **A1** Winner on time: GreedyRatio. Winner on value: KnapsackDP. KnapsackDP slope **2.0 +/- 0.15**, because
  W grows in proportion to n and the table has nW cells; time at n = 1600 **0.45 s +/- 50%** (1600 x 5000 cells x
  50 ns). GreedyRatio slope **1.1 +/- 0.1** (n log n). Value lost by greedy: **under 0.5%** at every size, because
  weights are at most 20 kg and a pooled truck carries hundreds of crates, so the last gap is tiny.
- **A2** MergeSort wins. QuickFirstPivot slope **2.0 +/- 0.1** and about n(n-1)/2 = **1.56 million comparisons**
  at n = 1765 (+/- 1%), since the serials of 39-46 are already sorted. Time ratio Quick/Merge **60 +/- 30**.
- **A3** Unsorted data: both slopes **1.1 +/- 0.1**, and QuickFirstPivot within **0.7 to 1.5** times MergeSort.

### B. Route planning
- **B1** DijkstraHeap wins. Slope **1.1 +/- 0.15**. BellmanFord slope **1.15 +/- 0.15**, not 2: with early exit the
  number of rounds is the hop depth of a random network (about 20 to 30), not V. Ratio at V = 16000: **2.0**
  (range 1 to 4). BFSFewestRoads slope 1.0 +/- 0.1 and the fastest of the three.
- **B2** On the corridor-like cases (39-40, 39-48, 39-49) Bellman-Ford loses badly: ratio on 39-48
  **10 or more**, because routes of hundreds of roads need many rounds.

### C. Rescue scheduling
- **C1** WeightedDP slope **1.1 +/- 0.1**. GreedyValue is not faster: it tests each window against every chosen
  one, slope **between 1.3 and 2**.
- **C2** ExhaustiveWindows hits the 5-minute limit at **200 to 400 windows**. The proposal's bound O(2^n) is far too
  pessimistic since conflicts prune the tree: the base per window is **below 1.1**.

### D. Emergency queue
- **D1** BucketQueue wins, slope **1.0 +/- 0.1**; BinaryHeap slope **1.1 +/- 0.1**, ratio **8 +/- 4** at n = 16000
  (about log2(backlog) comparisons per operation). UnsortedScan slope **2.0 +/- 0.15** (the backlog grows with n).

### E. Radio logs
- **E1** Ordinary logs: NaiveSearch is **faster** than KMP (ratio **0.8 to 1.2**, we bet 0.9): mismatches come at the first symbol,
  so both do about n comparisons and KMP has the heavier loop. Both slopes **1.0 +/- 0.1**.
- **E2** Near-miss log: KMP wins from m = 8 up. KMP time is flat in m (slope **0.0 +/- 0.15**) and at most 2n
  comparisons; NaiveSearch slope **0.9 +/- 0.15**; comparison ratio at m = 40 at least **15**.
- **E3** WagnerFischer slope **2.0 +/- 0.1**, about **0.25 s** (+/- 50%) at 1600 symbols.
- **E4** Huffman slope **1.0 +/- 0.1**, because counting dominates. It saves **15% to 40%** of the bits over the
  fixed code.

### F. Network planning
- **F1** KruskalDSU wins, slope **1.0 +/- 0.1**; PrimHeap slope **1.1 +/- 0.1**; ratio **2.5 +/- 1** at V = 16000.

### G. Chains and cuts
- **G1** ChainDP slope **3.0 +/- 0.15**, time at n = 400 **1.0 s +/- 50%** (10.7 million splits; about 100 ns each).
  LargestDimFirst is at least **5 times** more expensive in multiplications at n = 400.
- **G2** DrumDP slope **2.0 +/- 0.1**, **0.1 s +/- 50%** at L = 2000. BestPerUnit loses **under 1%** of the price:
  with prices of this shape the best piece usually divides the drum nearly exactly.

### H. Hard planning questions
- **H1** CDCL never exceeds **0.1 s** up to 50 switches. BruteForceSAT fits a base of **2.0 +/- 0.3** per switch and is
  DNF at **28 or 36** switches.
- **H2** Unplanted over-constrained rules: CDCL grows exponentially but slowly, base **1.05 to 1.15** per switch.
- **H3** MeetInMiddle base **1.41 +/- 0.08** per ration (square root of 2); BruteForceSubsets base **2.0 +/- 0.15**, DNF at **32**.
  SumTable wins from n = **18 +/- 4** on, which would contradict the proposal (meet in the middle as primary).
- **H4** HeldKarp base **2.4 +/- 0.3** per site. BruteForceTour is DNF at **12 or 14** sites; crossover at
  **7 or 8** sites.
- **H5** TwoOpt slope **2.5 +/- 0.4** and tours **12% +/- 6%** shorter than NearestNeighbour (slope 2.0 +/- 0.2).
- **H6** CoverFPT proves k = minimum - 1 impossible in **under 60 s** at every size. BruteForceCover is DNF by **n = 56**.

### I. Nearest sites and checksums
- **I1** ClosestDC slope **1.1 +/- 0.15**, AllPairs slope **2.0 +/- 0.1**; crossover below **n = 250**; ratio at
  n = 4000 **60 +/- 30**.
- **I2** Schoolbook slope **2.0 +/- 0.05**, Karatsuba slope **1.585 +/- 0.1**; crossover between **400 and 1600** digits
  for time (higher than for limb products, because of the additions); ratio at 12800 digits **4 +/- 2**.

### Clashes noticed before running
1. The proposal names meet in the middle as primary for rations. Ration values are at most 1000, so the sum
   table needs at most 40 x 20000 cells where meet in the middle needs 2^20 sums. Theory says the proposal is wrong here.
2. The proposal calls Bellman-Ford O(VE) and the baseline of B; on random networks the early exit hides that bound.

---

## Round 2 - VOID

A second round (families A to G, I, X) was run on 2026-11-29 with **no entry on record**: the script that should
have added the predictions to this file crashed, and the run was started anyway. The shell also killed the run
by its own timeout, which left gaps and false FAIL rows. None of it is used. The partial file is kept as
`results/results_round2_void.csv`. What it taught us: the first version of X1 was still easy (the drum rule
tied with the DP on every size), and ExhaustiveWindows had no finished size in Round 1 (DNF at 100 windows already).

---

## Round 3 - entry of 2026-11-29 13:56, written before `python run.py experiments A B C D E F G I X`

Why: (a) packages were being installed in the background during families A to G of Round 1, so those times are suspect;
(b) I1 asked for 4000 sites and the pool has 3018 (both runs FAILED), new sizes 188 to 3000; (c) the drum rule is optimal on
**all 50** of our cases and every sensor cover is settled in **one** search node, so our dataset does not test these two
choices: X1 and X2 use synthetic instances (seed 39) that have not been run before; (d) C2 gets sizes 12 to 96.
Round 1 is kept in `results/results_round1.csv`; family H of Round 1 stays in the final results.

- **A to G, I again (repeatability check: the numbers have been seen, so this is not a blind prediction).** Same winners;
  slopes within **0.15** of Round 1.
- **C2 (blind)** ExhaustiveWindows base **1.25 +/- 0.10** per window, DNF at **96**.
- **X1 (blind)** DrumDP slope **2.0 +/- 0.1**. BestPerUnit loses at least **3%** of the price on at least 3 of the 5 sizes,
  because the best piece is longer than a third of the drum and the remainder is sold badly.
- **X2 (blind, same kind of graph as Round 2, new graphs)** CoverFPT base **1.08 +/- 0.05**, under **10 s** at n = 96.
  BruteForceCover DNF at **34**; it took 68 s at n = 28 on the void graphs.

---

## Outcomes - added after Rounds 1 and 3 (the entries above are unchanged since the runs)

Source: `results/tables/fits.csv`, `comparison.csv`, `dnf.csv`. A to G, I, X from Round 3; H from Round 1.

| Exp | Predicted | Measured | Verdict and why |
|---|---|---|---|
| A1 | DP slope 2.0, 0.45 s at 1600; greedy slope 1.1, loss < 0.5% | 2.00; 0.80 s; 0.94; loss at most 0.31% | Time WRONG by 78%: a cell costs about 107 ns, not 50; the table size was right, the cost model was not. Greedy slope WRONG (0.94; 1.12 in Round 1: noise on millisecond runs). |
| A2 | quick 2.0, 1.56 M comparisons, ratio 60 +/- 30 | 2.07; 1.56 M; 95 | Ratio just outside: merge sort was cheaper than assumed. |
| A3 | both 1.1; ratio 0.7 to 1.5 | 1.16 and 1.25; 1.47 | Quicksort slope WRONG: the pool contains the sorted case 39-46, so it is partly dock-ordered. |
| B1 | Dijkstra 1.1, Bellman-Ford 1.15, BFS 1.0; ratio 2 | 1.26, 1.23, 1.17; 1.66 | Time slopes WRONG for Dijkstra and BFS; their operation slopes (1.08, 1.00) are right. Cache misses on larger graphs are a plausible cause that we did not measure. Dijkstra stops at the target, so its work also depends on where the target lies (R2 0.97). |
| B2 | ratio on 39-48 at least 10; all three corridor-like cases bad for Bellman-Ford | 1153 on 39-48, 44 on 39-40, 0.95 on 39-49 | Right on two, WRONG on 39-49: its route has few roads. |
| C1 | DP 1.1; GreedyValue 1.3 to 2 | 1.10; 1.29 | GreedyValue marginally outside: its tests grow with 2.04, but sorting still dominates the time. |
| C2 | Round 1: base < 1.1, DNF at 200 to 400. Round 3: 1.25, DNF at 96 | DNF at 100; then 1.246, DNF at 96 | Round 1 WRONG: pruning was overrated. Round 3 right. |
| D1 | 1.0, 1.1, 2.0; ratio 8 | 1.01, 1.16, 2.07; 7.2 | Right. |
| E1 | naive faster (ratio 0.9); both 1.0 | KMP 1.02, naive 1.23; ratio 1.07 to 1.10, at the largest size 2.2 | WRONG: naive was never faster. The largest pool reaches the near-miss log of 39-49, which also explains naive's poor fit (R2 0.966). |
| E2 | KMP flat; naive 0.9; ratio at m = 40 at least 15 | 0.00; 0.93; 19.3 | Right. KMP's R2 is near 0 because the line is flat: there is no variation to explain. |
| E3 | 2.0; 0.25 s at 1600 | 2.11; 0.38 s | Slope and time slightly outside. Sizes above the longest report repeat the two reports. |
| E4 | 1.0; saves 15% to 40% | 0.96; 20% to 24% | Right. |
| F1 | 1.0, 1.1; ratio 2.5 +/- 1 | 1.09, 1.16; 4.0 | Ratio WRONG: the binary heap costs more than assumed. |
| G1 | 3.0; 1.0 s; greedy at least 5x worse | 2.99; 1.27 s; 12.3x | Right. |
| G2 | 2.0; greedy loss < 1% | 2.07; 0 | Right but uninformative: no case of ours has a loss. |
| H1 | CDCL < 0.1 s; brute 2.0, DNF 28 or 36 | 0.0006 s; 1.99 (CI 1.51 to 2.62), DNF 36 | Right. Brute force stops at the first solution, whose position is luck (R2 0.954). |
| H2 | base 1.05 to 1.15 | 1.045 | Just outside: the instances are easier than assumed. |
| H3 | 1.41, 2.0, DNF 32; SumTable wins from 18 +/- 4 | 1.43, 2.01, DNF 32; equal at 12 to 22, clear win from 26 | Right on growth; the lead first shows at 22, the edge of the tolerance. 105 times faster at 40. |
| H4 | 2.4; brute DNF 12 or 14; crossover 7 or 8 | 2.39; DNF 14; Held-Karp faster from 6 on | Crossover WRONG: below the measured range. |
| H5 | 2.5; 12% +/- 6% shorter; NN 2.0 | 2.31; 16.3% to 19.3% shorter; 2.01 | Slopes right; the gain is outside at n = 100 and 200. |
| H6 | under 60 s; brute DNF by 56 | under 0.001 s in ONE search node; DNF 40 | Right but uninformative: the degree bound settles every instance of ours. |
| I1 | 1.1, 2.0; crossover below 250 | 1.12, 2.03; below 188 | Right (ratio 42 at 3000; 4000 sites do not exist). |
| I2 | 2.0 +/- 0.05, 1.585; crossover 400 to 1600 digits; ratio 4 +/- 2 | 2.10, 1.60; below 400; 7.4 | Limb products of the schoolbook method grow with exactly 2.00, but its time slope is WRONG by 5%. Crossover and ratio WRONG: additions are cheaper relative to the product loop than assumed. |
| X1 | 2.0; greedy loses at least 3% on 3 of 5 sizes | 2.06; 0.2% on one size, 0 on four | WRONG: the random 0 to 5 added to the shortest pieces makes a very short piece the best per unit, and it divides the drum. We did not tune the generator until greedy lost; a unit test (prices 1, 20, 33, 36: greedy 34, optimum 40) proves that it can. |
| X2 | 1.08; under 10 s; brute DNF 34 | 1.063; 0.007 s; DNF 34 | Right. |

Repeatability: over all pairs measured in both rounds, Round 3 took 1.12 times as long as Round 1 (median; range 0.74 to 2.52),
although Round 1 was the one with installs running. The laptop varies by tens of percent, so we trust only slopes,
large ratios and operation counts. One slope moved by more than 0.15: GreedyRatio, 1.12 to 0.94.

### Clashes between theory and measurement, and what we chose
1. Meet in the middle (proposal) loses to the sum table on bounded rations: **we would ship the sum table**. The campaign
   still follows the proposal up to 40 rations.
2. Bellman-Ford's O(VE) is invisible on random networks and very visible on corridors: **we ship Dijkstra**.
3. Urgency against fairness: the required order makes priority 9-10 wait 0.1 ticks on average and lets priority 1 starve (case
   39-24: above 400 ticks on average). **We kept the required order** and report the starvation.
