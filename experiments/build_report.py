"""Builds report.pdf.  Tables and figures come from results/; text is written here."""
import csv
import json
import os

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
W = A4[0] - 3.6 * cm
INK, SOFT, BLUE = (HexColor("#000000"),) * 3
body = ParagraphStyle("b", fontName="Helvetica", fontSize=12, leading=15, alignment=TA_JUSTIFY, spaceAfter=5, textColor=INK)
h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=16, leading=20, spaceBefore=8, spaceAfter=4, textColor=BLUE, keepWithNext=1)
h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=14, leading=17, spaceBefore=4, spaceAfter=2)
cap = ParagraphStyle("c", parent=body, fontSize=8, leading=10, alignment=TA_CENTER, textColor=SOFT, spaceAfter=7)
cell = ParagraphStyle("cell", parent=body, fontSize=7.4, leading=9, alignment=0, spaceAfter=0)
head = ParagraphStyle("head", parent=cell, fontName="Helvetica-Bold")
code = ParagraphStyle("code", fontName="Courier", fontSize=6.3, leading=7.8,
                      backColor=HexColor("#ffffff"), borderPadding=4, spaceBefore=3, spaceAfter=8)
S, count = [], {"Table": 0, "Figure": 0}


def P(t):
    S.append(Paragraph(t, body))


def H1(t):
    S.append(Paragraph(t, h1))


def H2(t):
    S.append(Paragraph(t, h2))


def caption(kind, t):
    count[kind] += 1
    return Paragraph(f"<b>{kind} {count[kind]}.</b> {t}", cap)


def table(rows, widths, text):
    c = caption("Table", text)
    k = W / sum(widths)
    t = Table([[Paragraph(str(x), head if i == 0 else cell) for x in r] for i, r in enumerate(rows)],
              [w * k for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), .8, BLUE), ("LINEBELOW", (0, 1), (-1, -1), .25, HexColor("#000000")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("LEFTPADDING", (0, 0), (-1, -1), 2),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
    if len(rows) < 12:
        S.append(KeepTogether([c, t, Spacer(1, 7)]))
    else:
        S.extend([c, t, Spacer(1, 7)])


def image(rel, text, width=1.0):
    path = os.path.join(RES, rel)
    a, b = ImageReader(path).getSize()
    S.append(KeepTogether([Image(path, W * width, W * width * b / a), caption("Figure", text)]))



def read(name):
    with open(os.path.join(RES, name), newline="") as f:
        return list(csv.DictReader(f))


def diagram():
    d = Drawing(W, 128)

    def box(x, y, w, h, t, sub="", fill="#e8f1fc"):
        d.add(Rect(x, y, w, h, 4, 4, fillColor=HexColor(fill), strokeColor=HexColor("#257de0"), strokeWidth=.8))
        d.add(String(x + w / 2, y + h / 2 + (2 if sub else -3), t, fontSize=8, fontName="Helvetica-Bold", textAnchor="middle"))
        if sub:
            d.add(String(x + w / 2, y + h / 2 - 8, sub, fontSize=6.5, textAnchor="middle", fillColor=arrow_color))

    arrow_color = HexColor("#666666")

    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=arrow_color, strokeWidth=1))
        s = 4
        if abs(x2 - x1) > abs(y2 - y1):
            q = -s if x2 > x1 else s
            pts = [x2, y2, x2 + q, y2 + 2.5, x2 + q, y2 - 2.5]
        else:
            q = -s if y2 > y1 else s
            pts = [x2, y2, x2 + 2.5, y2 + q, x2 - 2.5, y2 + q]
        d.add(Polygon(pts, fillColor=arrow_color, strokeColor=arrow_color))
    u = W / 100
    box(0, 80, 15 * u, 34, "Dataset", "20 CSV files", "#f5f5f5")
    box(20 * u, 80, 17 * u, 34, "Data loader", "types, headers, ids")
    box(42 * u, 80, 18 * u, 34, "Input validation", "ranges, references")
    box(65 * u, 80, 35 * u, 34, "Campaign coordinator", "calendar, 7 days, planning brief")
    box(20 * u, 12, 40 * u, 40, "Decision modules A to I", "primary and baseline of each; ordering, heap")
    box(65 * u, 12, 18 * u, 40, "Output checks", "invariants")
    box(87 * u, 12, 13 * u, 40, "CLI, app", "results/", "#f5f5f5")
    for a in ((15 * u, 97, 20 * u, 97), (37 * u, 97, 42 * u, 97), (60 * u, 97, 65 * u, 97), (68 * u, 80, 57 * u, 52),
              (60 * u, 32, 65 * u, 32), (83 * u, 32, 87 * u, 32), (94 * u, 80, 94 * u, 52), (74 * u, 52, 74 * u, 80)):
        arrow(*a)
    return d


with open(os.path.join(RES, "campaign", "campaigns.json")) as f:
    camp = json.load(f)
with open(os.path.join(RES, "environment.json")) as f:
    env = json.load(f)
with open(os.path.join(ROOT, "data", "master", "manifest.json")) as f:
    man = json.load(f)
fits, comp, dnf = read("tables/fits.csv"), read("tables/comparison.csv"), read("tables/dnf.csv")

# ------------------------------------------------------------------ title page
S.append(Spacer(1, 3.2 * cm))
mid = ParagraphStyle("m", parent=body, alignment=TA_CENTER, fontSize=12, leading=15)
S.append(Paragraph("LIFELINE", ParagraphStyle("t", parent=mid, fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=BLUE)))
S.append(Paragraph("Algorithmic Relief-Command Engine<br/>Final Project Report (Iteration 2)", ParagraphStyle("t2", parent=mid, fontSize=14, leading=19)))
S.append(Spacer(1, 18))
S.append(Paragraph("Design and Analysis of Algorithms, BS Data Science and Artificial Intelligence<br/>"
                   "National University of Computer and Emerging Sciences, Islamabad Campus", mid))
S.append(Spacer(1, 18))
S.append(Paragraph("<b>Group 39</b><br/>Ch Faizan Zahid, 22I-0533, Section B<br/>"
                   "Mohid Abbas, 22I-0074, Section B", mid))
S.append(PageBreak())

# ------------------------------------------------------------------ 1, 2
H1("1. Introduction")
P("A relief team must act while roads close, supplies compete for truck space, rescue windows overlap, "
  "and incoming alarms outpace dispatch. LIFELINE models those decisions as explicit optimization and search problems. "
  "The campaign measures the quality of daily decisions against simple policies. The experiments also compare "
  "implementations that produce equivalent answers, where runtime and memory are the meaningful differences.")
H1("2. Data")
P("The dataset holds 50 cases from six case studies (Delta Flood, Mountain Earthquake, Coastal Cyclone, Urban Flash Flood, Landslide "
  "Corridor, Outbreak Camp): 20 of tier S, 20 of tier M, 6 of tier L and 4 trap cases of tier X. "
  f"<b>The merged master dataset was not available; version {man['version']} is the group's own validated Iteration 1 workbook</b>, exported "
  f"to one CSV file per sheet (source SHA-256 {man['source_sha256'][:16]}...). All results below hold for this version. "
  "The loader accepts the master format unchanged.")
P("Experiments that need more elements than one case holds use the pooling rules of the statement (cases are joined in master order "
  "from the first tier-L case, wrapping around). Larger networks are random spanning trees with extra roads up to E = 2V, seed 39. The site "
  "pool holds 3,018 sites, so 4,000 was impossible; that run failed and is reported as such in Round 1. One convention had to be "
  "fixed: the Iteration 1 sheets number waves from 1 while the calendar counts from 0. The loader calls the sorted wave numbers of a "
  "case waves 0, 1, 2, and so on.")
P("Working with the data exposed two weaknesses of the group's generator. The drum rule of thumb is optimal on all 50 cases, and every "
  "sensor-cover question is settled in one search node by a degree bound. Neither question therefore separates good algorithms from "
  "bad ones on this data.")

# ------------------------------------------------------------------ 3
H1("3. Algorithm selection and design")
P("Table 1 gives the problem, the algorithms and their complexity for each module, and whether the proposal was followed. n counts elements, V and "
  "E locations and roads, W the truck capacity, T the rations target, m a phrase length.")
table([["Module", "Problem and output", "Primary", "Baseline", "Proposal"],
       ["A Inventory", "0/1 knapsack: set of crates of weight at most W with maximum value", "Tabular DP, O(nW) time and memory", "Greedy by exact ratio, O(n log n)", "Retained"],
       ["B Routes", "Cheapest path with directed costs minutes + penalty; reachable set; fewest-roads path", "Dijkstra with binary heap, O((V+E) log V); BFS, O(V+E)", "Bellman-Ford, O(VE)", "Retained; BFS route added as simple choice"],
       ["C Windows", "Interval scheduling by count and by value, touching allowed", "Earliest finish; DP with binary search, O(n log n)", "Exhaustive, O(2^n)", "Retained; value-first rule added because exhaustive search does not finish"],
       ["D Alarms", "One release per tick by priority, tick, id", "Ten FIFO buckets, O(n)", "Binary heap, O(n log n)", "Retained; unsorted scan and first-come policy added"],
       ["E Radio", "All phrase positions; minimum edit script; minimum prefix-free code", "KMP, O(n+m); Wagner-Fischer, O(ab); Huffman, O(n + s log s)", "Naive, O(nm)", "Retained; positional edit and fixed code added as baselines"],
       ["F Cable", "Minimum spanning tree of the reachable part", "Kruskal, counting sort and union-find", "Prim with heap, O(E log V)", "Retained"],
       ["G Chains, cuts", "Matrix-chain order; rod cutting", "DP, O(n^3); DP, O(L^2)", "Largest dimension first; best price per unit", "Retained"],
       ["H Hard", "3-SAT; subset sum; Manhattan tour; vertex cover with at most k nodes", "CDCL; meet in the middle, O(2^(n/2)); Held-Karp, O(n^2 2^n), 2-opt; bounded search tree", "Brute force, nearest neighbour, matching rule", "Changed: sum table O(nT) above 40 rations; Held-Karp up to 12 sites; simple degree rules, so the O(1.2738^k) bound is not claimed"],
       ["I Sites", "Closest pair; long product", "Divide and conquer, O(n log n); Karatsuba, O(d^1.585)", "All pairs; schoolbook", "Retained"]],
      [1.5, 4.2, 4.3, 2.9, 4], "Decision modules, algorithms and status against the Iteration 1 proposal.")
H2("Key steps")
S.append(Preformatted("""A  for each crate (w, v):  for x = W down to w:              C  order by (finish, id)
     if best[x-w] + v > best[x]:                                 for i = 1..n:
        best[x] = best[x-w] + v;  take[crate][x] = 1                p = windows finishing <= start(i)  (binary search)
   walk take[] backwards to recover the load                        best[i] = max(best[i-1], best[p] + value(i))

B  pop (d, u) of least d; skip if done; stop at target       D  at tick t: append arrivals to bucket[priority]
   for (v, minutes): nd = d + minutes + penalty[v]               top = highest non-empty bucket
     if nd < dist[v]: dist[v] = nd; parent[v] = u; push          release its first alarm;  t = t + 1

F  counting sort roads by cable cost                         H  cover(k): while edges remain
   for (u, v): if find(u) != find(v): union, keep road           if edges > k * maxdegree: fail
                                                                 degree-1 node: take its neighbour
E  KMP: on mismatch k = fail[k-1]; on a full match               maxdegree > k: take that node
   report and k = fail[m-1] (overlaps stay visible)              else try v, then try all neighbours of v""", code))
P("<b>Correctness in brief.</b> The knapsack table runs downwards so that a crate enters once. Dijkstra needs non-negative steps, which the "
  "input check enforces. Earliest finish follows from an exchange argument, the window DP from optimal substructure over finish times [1]. "
  "FIFO buckets respect the tie rule because arrivals come in (tick, id) order. KMP restarts from the longest border, so overlaps are found [2]. The "
  "closest-pair strip keeps equal distances, which makes the tie rule (smaller ids) exact. CDCL learns the first unique implication point "
  "[3, 4]; UNSAT is claimed only on a conflict at level 0. Held-Karp follows [5] and Karatsuba [6].")
H2("Explicit failure")
P("Every algorithm returns OK, INFEASIBLE (proved) or UNKNOWN (search budget spent). Malformed input raises an error that names the field. "
  "No route, no assignment, no selection and no cover are separate outcomes and never encoded as a number.")

# ------------------------------------------------------------------ 4
H1("4. System design and implementation")
S.append(KeepTogether([diagram(), caption("Figure", "Architecture and data flow. The coordinator asks the modules, the output checks "
                                                    "recompute every answer from raw input, and only checked answers reach the interfaces.")]))
P("The code has four layers with narrow interfaces (Figure 1). The <b>loader</b> checks headers, types, consecutive ids and unknown case ids, and "
  "verifies checksums. The <b>validation layer</b> has an input side (ranges, references, connectivity, waves) and an output side with one check "
  "per module that never calls the algorithm it checks. The <b>decision modules</b> are pure functions from plain tuples to a "
  "Result with status, value, decision and operation counters. The <b>campaign coordinator</b> applies the calendar, calls the modules and runs their "
  "baselines on the same day. The modules are connected: reachability from B decides whether A loads the truck; closed roads of the day drive B and F; "
  "calendar multipliers change A, added alarms change D.")
P("Sorting, heap, union-find, queues and long arithmetic are implemented by the project. Libraries are used for file handling (openpyxl), plots and "
  "PDF (matplotlib, reportlab), tests (pytest) and the interface (streamlit, pandas, altair), never inside an evaluated algorithm. The "
  "command <font face='Courier'>python run.py all</font> runs everything from the dataset. All randomness uses seed 39.")

# ------------------------------------------------------------------ 5
H1("5. Testing")
with open(os.path.join(RES, "test_summary.txt")) as f:
    summary = f.read().strip()
P(f"The suite result is: <b>{summary}</b> (file results/test_summary.txt). Table 2 lists what it covers. References are kept in "
  "a separate file that imports nothing from the engine.")
table([["Kind", "What is covered"],
       ["Unit", "Every algorithm: hand-checked examples (textbook chain 15125, rod prices), boundaries (empty, single, exact fit, zero capacity), seeded random inputs against exhaustive references, tie rules, malformed input"],
       ["Reference", "All 120 tier-S claims; Floyd-Warshall, full enumeration, the plain recurrence for edit distance, Python integers for products; planted assignments, rations, covers and pattern counts on all 50 cases"],
       ["Traps", "39-46 quicksort quadratic on at least three keys; 39-47 greedy at most 60%; 39-48 fewest-roads at least 1.5 times; 39-49 naive at least 10 times the comparisons"],
       ["Integration", "Every calendar change; wave wrap-around; unavailable windows; campaign invariants on 26 cases; determinism; a cut-off HQ empties the load; CSV and xlsx agree; command line and interface"],
       ["Malformed data", "21 broken cases, damaged CSV files, Iteration 1 broken workbooks, missing files"]],
      [2, 14], "Test strategy.")
with open(os.path.join(RES, "fault_injection.txt")) as f:
    ft = f.read().splitlines()
P(f"<b>Fault injection.</b> {len([x for x in ft if ' caught ' in x])} defects (boundaries, tie rules, missing validation, calendar errors, wrong logic) "
  "are planted one at a time in a copy of the source, and the suite must fail. <b>The first run caught 29 of 31.</b> The misses were "
  "diagnosed as gaps in the tests: (1) loading on evacuation day went unnoticed because the test used a case whose day-7 trip is skipped, "
  "so nothing could be loaded anyway; (2) a cover search that never takes the neighbours branch passed because no test graph needed "
  "that branch. A case with a day-7 trip and a seven-node graph whose cover needs the branch were added. "
  "The second run caught 31 of 31. Both logs are kept in results/. Two experiment runs failed for a documented reason "
  "(Section 2); no known test failure remains.")
P("<b>What the tests cannot show.</b> 2-opt is checked for validity and local optimality, not optimality. CDCL is compared with enumeration up to 9 "
  "switches; above that only its answers are verified, not its refusals.")

# ------------------------------------------------------------------ 6
H1("6. Experiments and analysis")
e = env[-1]
P(f"<b>Method.</b> AMD Ryzen 5 5600H, 16 GB, {e['platform']}, Python {e['python'].split()[0]}. Every pair of algorithm and instance ran in its own process, "
  "one at a time, single-threaded: one discarded warm-up, then the median of 5 runs and the interquartile range, without loading; "
  "then a separate run under tracemalloc for peak memory. Runs above 300 s are DNF. If the warm-up exceeded 20 s a single timed run was made "
  "(noted in results.csv), and above 10 s memory was not measured. Growth is fitted by least squares, log-log for polynomial and semi-log for "
  "exponential growth, on at least five sizes.")
P("<b>Rounds.</b> Predictions were written before the rounds; the runner stored the hash of the prediction log at start. Round 1 ran while packages were being "
  "installed, so families A to G and I were repeated in Round 3, whose results are reported; family H is from Round 1. Round 2 is "
  "<b>void</b>: the script that should have recorded its predictions crashed and the run was started anyway. Its file is kept but unused. "
  "The predictions were not committed to Git before the runs.")
rows = [["Exp", "Algorithm", "Model", "Slope or base", "95% CI", "R^2", "Ops slope/base", "Predicted", "Error", "Verdict"]]
for r in fits:
    if r["slope_or_base"]:
        rows.append([r["experiment"], r["algorithm"], "exp" if r["model"] == "exponential" else "power", r["slope_or_base"],
                     f"{r['ci95_low']} to {r['ci95_high']}", r["r2"], r["slope_or_base_of_ops"], r["predicted"] or "-",
                     r["relative_error"] or "-", r["within_tolerance"] or "-"])
table(rows, [.9, 2.9, 1.1, 1.5, 2.6, 1.2, 1.5, 2.1, 1.2, 1.5],
      "Growth fits of median time. Power: log-log slope. Exp: base per element (semi-log). Algorithms with fewer than five finished sizes make no growth claim.")
P("<b>Reading the fits.</b> Operation counts match theory almost everywhere (knapsack cells 2.02, chain splits 3.00, limb products 1.585 and 2.000). "
  "Time is often a little steeper, most clearly for graph exploration (BFS 1.17, Dijkstra 1.26, with operation slopes 1.00 and 1.08). Worse cache "
  "behaviour at larger sizes is a plausible explanation that was not measured. Poor fits have explanations: KMP on the "
  "near-miss log is flat, so there is no variation to explain; naive search in E1 jumps at the last size, where the pool reaches the near-miss log; "
  "brute-force SAT stops at the first solution, whose position is luck; CDCL on planted rules is easy at every size.")
image("plots/fig_A.png", "Module A. Load selection and ordering. Markers are medians of 5 runs, bars the interquartile range.")
image("plots/fig_BF.png", "Modules B, F and D. Routes and cable on synthetic networks, alarm queue on pooled streams.")
image("plots/fig_CE.png", "Module C on pooled windows, and the report comparison of module E. In C2 the size axis is linear.")
P("<b>Optimisation modules (Figures 2 and 4).</b> Greedy loading is about 150 times faster at 1,600 crates and loses at most 0.31% on pooled crates, because "
  "a truck with hundreds of small crates has almost no unused space. It collapses when capacity is close to a single crate (Section 7). For windows the rule "
  "of thumb is both worse (18,648 against 41,083) and slower at 16,000. Exhaustive search grows by 1.246 per window, not 2, since conflicts prune the "
  "tree; it still misses the limit at 96 windows. On the dock-order trap first-pivot quicksort makes 1.56 million comparisons and takes 95 times as "
  "long as merge sort; on ordinary pooled crates the gap is 1.5.")
P("<b>Networks and queue (Figure 3).</b> On random networks Dijkstra beats Bellman-Ford only by 1.7, because early exit stops after few rounds. On corridors the "
  "picture changes: the ratio is 1,153 on case 39-48 and 44 on 39-40, and 0.95 on 39-49, whose route is short. Kruskal with counting sort is 4.0 "
  "times faster than Prim at V = 16,000 at equal cost. The bucket queue beats the heap by 7.2 and the scan by 363 at 16,000 alarms.")
image("plots/fig_E.png", "Module E. Phrase search on ordinary logs and on the near-miss trap, and compact transmission.")
image("plots/fig_GI.png", "Modules G and I. Polynomial methods against their baselines.", .6)
P("<b>Text, chains and numbers (Figures 5 and 6).</b> On ordinary text KMP and naive search are within 10% of each other up to 160,000 symbols. On the trap, KMP stays flat in m "
  "while naive search grows linearly to 18 times KMP. Huffman saves 20% to 24% over the fixed code. The chain rule of thumb costs 12 times the "
  "optimum at 400 stages. Karatsuba is faster than the schoolbook method at every measured size, 7.4 times at 12,800 digits; divide and conquer "
  "is 42 times faster than all pairs at 3,000 sites.")
image("plots/fig_H.png", "Module H. Logarithmic time; linear size axis except H5. Crosses mark runs stopped after 300 s.")
P("<b>Hard questions (Figure 7).</b> Brute force leaves the 5-minute budget at 36 switches, 32 rations, 14 sites and 40 sensor nodes. Meet in the "
  "middle follows its theory (base 1.43 against the square root of 2), but the sum table overtakes it from 22 rations on and is 105 times faster with 1/400 of the memory "
  "at 40, because ration values are bounded: the table has at most nT cells. 2-opt shortens nearest-neighbour tours by 16% to 19%.")
image("plots/fig_X.png", "Harder synthetic instances (Round 3).", .55)
P("<b>Harder instances (Figure 8).</b> X1 was meant to break the drum rule of thumb and failed: greedy lost 0.2% on one size and nothing on four. The "
  "generator was not tuned until greedy lost; a unit test with prices 1, 20, 33, 36 (greedy 34, optimum 40) proves that it can. X2 forces the cover search to "
  "branch: 159 search nodes at 96 nodes, base 1.063, against DNF for brute force at 34.")
image("plots/fig_mem.png", "Peak memory beyond the input (tracemalloc, separate run).", .95)
rows = [["Exp", "Primary", "Other", "Largest common instance", "Time primary (s)", "Time other (s)", "Time ratio", "Ops ratio", "Crossover in n"]]
for r in sorted(comp, key=lambda r: r["experiment"]):
    if r["experiment"] != "B2":
        rows.append([r["experiment"], r["primary"], r["other"], r["largest_common_instance"], r["primary_time_s"], r["other_time_s"],
                     r["time_ratio"], r["ops_ratio"], r["crossover_size"]])
table(rows, [.8, 2, 2.7, 2.4, 1.6, 1.6, 1.7, 1.9, 2.4], "Baselines against primaries on identical inputs, at the largest size that both finished. "
      "Time ratio = other / primary. The primary/other roles are those of the first-named algorithm in the experiment.")
table([["Exp", "Algorithm", "Largest finished", "Time (s)", "DNF at", "Predicted time at that size"]] +
      [[r["experiment"], r["algorithm"], r["largest_finished"], r["its_time_s"][:7], r["dnf_instance"], r["predicted_time"]] for r in dnf],
      [1, 3, 3, 2, 3, 4], "Runs that exceeded 300 s. The last column extrapolates the fitted growth. Brute-force SAT and the cover search are "
      "extrapolated from few or noisy points.")
inside = sum(r["within_tolerance"] == "within" for r in fits)
outside = sum(r["within_tolerance"] == "OUTSIDE" for r in fits)
P(f"<b>Predictions against outcomes.</b> Of {inside + outside} predicted slopes and bases, {inside} were within tolerance and {outside} outside (Table 3). "
  "The most instructive errors: a table cell costs about 107 ns instead of the assumed 50 (A1 took 0.80 s, not 0.45 s); naive search was "
  "never faster than KMP; exhaustive window search was predicted to reach 200 windows and failed at 100; Karatsuba's crossover lies below 400 digits; X1. "
  "Round 3 took 1.12 times as long as Round 1 (median over all common pairs, range 0.74 to 2.52) although Round 1 was the disturbed one. "
  "Conclusions therefore rest on slopes, large ratios and operation counts. The full log is prediction_log.md.")

# ------------------------------------------------------------------ 7
H1("7. Campaign results")
tot = sum(c["summary"]["checks"] for c in camp)
P(f"The seven-day campaign was played on six cases: one of tier S, one of tier M, two of tier L and two traps. {tot} constraint checks were made and "
  f"{sum(len(c['summary']['broken']) for c in camp)} were broken. Table 6 compares engine and baselines: fewest-roads route for B, greedy for A, value-first for C, first come "
  "first served for D. The proposal baselines that give the same answer (Bellman-Ford, heap, Prim, naive search) are compared by cost in Section 6. The daily input, "
  "decisions, checks and outcome of all 42 days are in results/campaign/.")
rows = [["Case", "Tier", "Trips", "Skipped days", "Route cost", "fewest roads", "Load value", "greedy", "Window value", "value-first", "Priority-weighted wait", "first come"]]
for c in camp:
    s = c["summary"]
    rows.append([c["case_id"], c["tier"], s["trips"], ", ".join(map(str, s["skipped"])) or "none", s["route_cost"], s["route_cost_base"],
                 f"{s['load_value']:,}", f"{s['load_value_base']:,}", f"{s['win_value']:,}", f"{s['win_value_base']:,}", f"{s['wait']:,}", f"{s['wait_base']:,}"])
table(rows, [1.2, .8, .9, 1.6, 1.1, 1.1, 1.4, 1.4, 1.4, 1.4, 1.9, 1.9], "Campaign totals of engine and baselines over seven days.")
c = next(x for x in camp if x["case_id"] == "39-48")
rows = [["Day", "Event", "Closed roads", "Target", "Reachable", "Route cost (fewest roads)", "Load value (greedy)", "Windows value (value-first)", "Wait of priority 9-10 (first come)", "Cable cost", "Checks"]]
for d in c["days"]:
    rows.append([d["day"], d["event"], d["closed"], d["target"], f"{d['reachable']}/{d['V']}",
                 f"{d['cost']} ({d['cost_base']})" if d["trip"] else "no route", f"{d['load_value']:,} ({d['load_value_base']:,})" if d["loaded"] else "none",
                 f"{d['win_value']} ({d['win_value_base']})", f"{d['urgent']:.1f} ({d['urgent_base']:.1f})", f"{d['cable']:,}",
                 f"{len(d['checks'])} ok" if not d["broken"] else "BROKEN"])
table(rows, [.7, 2, 2.2, 1, 1.5, 2, 2.1, 1.8, 1.9, 1.2, 1], "Daily decisions on trap case 39-48 (baseline in brackets).")
P("<b>Deliberately difficult scenario.</b> Three simple choices fail in the trap and corridor cases. (1) <i>Best-looking crate</i>: on 39-47 the "
  "greedy load takes the crate of best ratio, which blocks the 20 kg truck, and reaches 43 of 90 on five days and 344 of 579 over the campaign. The DP "
  "considers every capacity and is immune. (2) <i>Shortest looks cheapest</i>: on 39-48 the direct route has 2 roads and costs 118; Dijkstra finds cost 8. (3) "
  "<i>Landslide</i>: on 39-40 a single wave leaves 17 of 816 locations reachable. The engine proves that there is no route, skips the trip, loads nothing, and "
  "lays cable only where it can. The remaining limitation is real: six of seven trips are lost, because the engine plans each day alone and cannot deliver "
  "earlier what will be unreachable later.")
P("<b>A price of urgency.</b> The release order keeps priority 9-10 alarms waiting 0.1 ticks on 39-24 against 94.7 for first come, but priority 1 "
  "waits above 400 ticks on average (see the emergency queue screenshot). The specification fixes the order, so it was kept.")

# ------------------------------------------------------------------ 8
S.append(PageBreak())
H1("8. Streamlit interface")
H2("8.1 Phase 1: dataset and workbook validation")
P("The Phase 1 overview shows the submitted cases and workbook structure. The validator runs the original "
  "checks and reports whether the workbook meets the case rules.")
image("screenshots/phase1_overview.png", "Phase 1 overview with the case count, worksheet count, and case table.", .90)
image("screenshots/phase1_validator.png", "The submitted workbook passes the Phase 1 validation checks.", .90)

S.append(PageBreak())
H2("8.2 From deliberately invalid inputs to a validated case")
P("The test workbooks exercise validation failures. In Phase 2, the overview summarizes the selected case before "
  "the user opens the campaign or an individual decision module.")
image("screenshots/phase1_broken.png", "Phase 1 results for the deliberately broken workbook fixtures.", .90)
image("screenshots/overview.png", "Phase 2 overview for case 39-47, including input sizes and priority distribution.", .90)

S.append(PageBreak())
H2("8.3 Campaign decisions")
P("The campaign dashboard shows the daily route and checks alongside totals. When closures isolate the headquarters "
  "from the destination, the interface explicitly records the skipped trip.")
image("screenshots/campaign_39-47.png", "Case 39-47 on day 1. The map highlights the chosen route, and the dashboard reports 89 campaign checks passed.", .90)
image("screenshots/no_route_39-04.png", "Case 39-04 on day 6. Road closures make the destination unreachable, so the trip is skipped.", .90)

S.append(PageBreak())
H2("8.4 Module comparisons and experiments")
P("The module view exposes algorithm comparisons and decision trade-offs. The experiments view displays "
  "recorded measurements and identifies runs that reached the time limit.")
image("screenshots/module_D.png", "Module D for case 39-24. The wait-time chart shows how urgency-based dispatch affects lower priorities.", .90)
image("screenshots/experiments.png", "Experiment view with runtime curves, an unfinished run, and the underlying measurement rows.", .90)
# ------------------------------------------------------------------ 9, 10
S.append(CondPageBreak(8 * cm))
H1("9. Recommendation")
table([["Module", "Ship", "Evidence", "Depends on", "Wrong when (measurement that tells)"],
       ["A", "Knapsack DP", "A1; 344 of 579 for greedy on 39-47", "integer kilograms", "n x W above 10^8 cells: greedy with its gap measured"],
       ["B", "Dijkstra", "B2: 1,153 times on 39-48; 8 against 118", "non-negative steps", "any negative step (input check raises)"],
       ["C", "Weighted DP", "C1: 41,083 against 18,648", "one team", "several teams (refusals caused by overlap)"],
       ["D", "Bucket queue", "D1: 7.2 times", "10 levels, ordered arrivals", "bucket scans per release above log2 of the backlog"],
       ["E", "KMP, Wagner-Fischer, Huffman", "E2: 18 times; E4: 20% to 24%", "exact phrases, moderate reports", "edit table above 1 GB (88 MB at 1,600 symbols)"],
       ["F", "Kruskal", "F1: 4.0 times", "small integer costs", "maximum cost / E far above 1"],
       ["G", "Chain DP, drum DP", "G1: greedy 12 times worse", "n up to about 500", "drum: greedy gap stays 0 (as on our data): the rule is enough"],
       ["H", "CDCL, sum table, Held-Karp / 2-opt, search tree", "H1; H3: 105 times; H5: 16% to 19%; X2", "rations at most 1,000; easy graphs", "target above 2^(n/2); search nodes near the budget"],
       ["I", "Divide and conquer, Karatsuba", "I1: 42 times; I2: 7.4 times", "spread sites, long numbers", "distance tests per site grow"]],
      [1, 3, 4, 3, 4.6], "Recommendation to the lead designer.")
P("<b>The three most worrying failure modes, ranked:</b> (1) silent wrong data: a wrong but legal wave or capacity passes every check; (2) starvation of low "
  "priorities and one-day planning; (3) table memory (knapsack flags, edit table, 177 MB for meet in the middle at 40 rations), which ends the program "
  "instead of slowing it down.")
H1("10. Limitations and conclusion")
P("The engine was not run on the merged master dataset. The group's data does not test drum cutting and sensor cover. 2-opt tours are "
  "not proved optimal. Family H was timed in one round only, part of it possibly during package installation, and the laptop varies by tens of percent. E3 sizes "
  "above the report length use repeated text. Predictions were not committed before the runs, and one round had to be voided. "
  "The campaign treats days as independent. Planning several days together is the most valuable improvement.")
P("The main lessons: operation counts confirm theory where times only suggest it; a rule of thumb can be near-optimal on ordinary data and "
  "collapse on one trap; a baseline that returns the same answer shows cost, not quality; and fault injection finds holes in a test suite that "
  "looks complete.")
H1("11. Project team")
table([["Member", "Roll number", "Section"],
       ["Ch Faizan Zahid", "22I-0533", "B"],
       ["Mohid Abbas", "22I-0074", "B"]], [6, 3, 2], "Group 39 project members.")
P("AI tools assisted with code, tests, experiments, and report preparation.")


def footer(c, d):
    c.setFont("Helvetica", 7.5)
    c.setFillColor(SOFT)
    c.drawString(1.8 * cm, 1.1 * cm, "LIFELINE, Group 39")
    c.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {d.page}")


SimpleDocTemplate(os.path.join(ROOT, "report.pdf"), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm,
                  bottomMargin=1.7 * cm, title="LIFELINE final project report", author="Ch Faizan Zahid and Mohid Abbas").build(S, footer, footer)
print("report.pdf written;", count)
