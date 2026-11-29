"""Measurements of Section 7.3.

    python experiments/run_experiments.py            every family, writes results/results.csv
    python experiments/run_experiments.py A C        only these families (other rows of the file are kept)

Method.  Every (algorithm, instance) pair runs in its own child process, one at a time, single-threaded.
The child builds the input (not timed), does one discarded warm-up run and 5 timed runs
(time.perf_counter_ns, garbage collector off during a run), then one extra run under tracemalloc for the
peak memory beyond the input.  A run longer than 300 s is recorded as DNF and the algorithm is not tried
on larger instances of that experiment.  Two more limits keep the total time reasonable and are written in the note
column: algorithms whose warm-up exceeds 20 s get a single timed run, and the memory run is skipped
when a run takes longer than 10 s.
"""
import csv
import gc
import hashlib
import json
import multiprocessing as mp
import os
import platform
import random
import statistics
import sys
import time
import tracemalloc
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from lifeline import loader, ordering                                                     # noqa: E402
from lifeline.modules import (a_inventory as A, b_routes as B, c_windows as C, d_queue as D, e_radio as E,   # noqa: E402
                              f_cable as F, g_chains as G, h_hard as H, i_sites as I)

LIMIT = 300.0
RUNS = 5
COLUMNS = ["module", "experiment", "algorithm", "instance", "size", "size2", "time_s", "time_iqr_s", "ops",
           "mem_bytes", "status", "note"]


# ------------------------------------------------------------------ inputs
# builder(cases, size) -> (instance name, size, size2, args)

def b_crates(cs, n):
    c = loader.pool_crates(cs, n)
    cap = sum(x[2] for x in c) * 3 // 10
    return f"pool-{n}", n, cap, (c, cap)


def b_sorted(key):
    def f(cs, n):
        c = cs["39-46"].crates[:n]
        return f"39-46[:{n}]", n, 0, (c, ordering.CRATE_ORDERS[key])
    return f


def b_pooled_sort(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_crates(cs, n), ordering.by_ratio)


def b_net(cs, V):
    roads, pen = loader.synthetic_network(V, 2 * V)
    return f"syn-{V}", V, 2 * V, (B.build_adj(V, roads), pen, 0, V - 1)


def b_case_route(cs, cid):
    c = cs[cid]
    adj = B.build_adj(c.V, c.roads)
    t = c.targets[0]
    return f"{cid}:target_0", c.V, len(c.roads), (adj, c.penalties, 0, t)


def b_windows(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_windows(cs, n),)


def b_alarms(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_incidents(cs, n),)


def b_log(cs, n):
    c = cs["39-49"]
    return f"pool-{n}", n, 12, (loader.pool_log(cs, n), c.patterns[3][0])


def b_trap49(cs, m):
    c = cs["39-49"]
    p = next(p for p, _ in c.patterns if len(p) == m)
    return f"39-49:m={m}", m, len(c.log), (c.log, p)


def b_reports(cs, n):
    c = max((x for x in cs.values()), key=lambda x: min(map(len, x.reports)))
    a, b = c.reports
    k = min(len(a), len(b))
    a, b = (a * (n // k + 1))[:n], (b * (n // k + 1))[:n]
    return f"{c.case_id}:{n}", n, n, (a, b)


def b_text(cs, n):
    return f"pool-{n}", n, 38, (loader.pool_log(cs, n),)


def b_cable(cs, V):
    roads, _ = loader.synthetic_network(V, 2 * V)
    return f"syn-{V}", V, 2 * V, (V, roads)


def b_dims(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_concat(cs, "dims", n + 1),)


def b_prices(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_concat(cs, "prices", n),)


def b_safety(cs, n):
    return f"syn-{n}@4.2", n, round(4.2 * n), (n, loader.synthetic_safety(n, 4.2))


def b_safety_un(cs, n):
    return f"syn-unsat-{n}@6", n, 6 * n, (n, loader.synthetic_safety(n, 6.0, planted=False))


def b_rations(cs, n):
    """Odd target over doubled rations: no selection exists, so every method must search everything."""
    v = [2 * x for x in (cs["39-40"].rations + cs["39-41"].rations)[:n]]
    v = [min(x, 1000) // 2 * 2 for x in v]
    t = sum(v) // 2 | 1
    return f"nosol-{n}", n, t, (v, t)


def b_sites(cs, n):
    return f"pool-{n}", n, 0, (loader.pool_sites(cs, n),)


def b_sites_small(cs, n):
    return f"39-40[:{n}]", n, 0, (cs["39-40"].sites[:n],)


def b_cover(cs, n):
    """First n nodes of the sensor graph of case 39-44, k = minimum - 1: a proof of impossibility."""
    c = cs["39-44"]
    e = [x for x in c.sensor_edges if x[1] < n]
    k = H.cover_minimum(n, e).value - 1
    return f"39-44[:{n}]:k={k}", n, k, (n, e, max(k, 0))


def b_numbers(cs, d):
    c = loader.pool_crates(cs, d // 4)                # two numbers of d digits each
    x, y = I.serial_numbers(c)
    return f"serials-{d}", d, 0, (x, y)


def b_prices_syn(cs, L):
    """Unit price rises up to a random length between L/3 and L/2, then is flat: the best piece per unit
    is long and leaves a badly paid remainder.  Seed 39."""
    rng = random.Random(loader.GROUP_SEED * 53 + L)
    peak = rng.randint(L // 3, L // 2)
    return f"syn-{L}", L, 0, ([max(1, 4 * min(j, peak) ** 2 // peak + rng.randint(0, 5)) for j in range(1, L + 1)],)


def b_cover_syn(cs, n):
    """Random sensor graph with n nodes and 2n edges, k = minimum - 1: a proof of impossibility."""
    rng = random.Random(loader.GROUP_SEED * 59 + n)
    e = set()
    while len(e) < 2 * n:
        u, v = sorted(rng.sample(range(n), 2))
        e.add((u, v))
    e = sorted(e)
    k = H.cover_minimum(n, e).value - 1
    return f"syn-{n}:k={k}", n, k, (n, e, k)


def _ops(r):
    return (sum(r[1].values()) if isinstance(r, tuple) else r.total_ops)


# family -> list of (module, experiment, builder, sizes, [(algorithm, function)])
FAMILIES = {
    "A": [("A", "A1 load, pooled crates, W = 30%", b_crates, [100, 200, 400, 800, 1600],
           [("KnapsackDP", A.knapsack_dp), ("GreedyRatio", A.greedy_ratio)]),
          ("A", "A2 sort by serial, dock-order trap 39-46", b_sorted("serial"), [110, 220, 441, 882, 1765],
           [("MergeSort", ordering.merge_sort), ("QuickFirstPivot", ordering.quicksort_first_pivot)]),
          ("A", "A3 sort by ratio, pooled crates", b_pooled_sort, [500, 1000, 2000, 4000, 8000],
           [("MergeSort", ordering.merge_sort), ("QuickFirstPivot", ordering.quicksort_first_pivot)])],
    "B": [("B", "B1 route, synthetic network E = 2V", b_net, [500, 1000, 2000, 4000, 8000, 16000],
           [("DijkstraHeap", B.dijkstra), ("BellmanFord", B.bellman_ford), ("BFSFewestRoads", B.bfs)]),
          ("B", "B2 route to target_0, dataset cases", b_case_route, ["39-40", "39-43", "39-48", "39-49"],
           [("DijkstraHeap", B.dijkstra), ("BellmanFord", B.bellman_ford), ("BFSFewestRoads", B.bfs)])],
    "C": [("C", "C1 windows, pooled", b_windows, [1000, 2000, 4000, 8000, 16000],
           [("WeightedDP", C.weighted_dp), ("EarliestFinish", C.earliest_finish), ("GreedyValue", C.greedy_value)]),
          ("C", "C2 windows, exhaustive search", b_windows, [12, 17, 24, 34, 48, 68, 96],
           [("WeightedDP", C.weighted_dp), ("ExhaustiveWindows", C.exhaustive)])],
    "D": [("D", "D1 alarms, pooled", b_alarms, [1000, 2000, 4000, 8000, 16000],
           [("BucketQueue", D.bucket_queue), ("BinaryHeap", D.binary_heap), ("UnsortedScan", D.unsorted_scan)])],
    "E": [("E", "E1 phrase search m = 12, pooled log", b_log, [20000, 40000, 80000, 160000, 320000],
           [("KMP", E.kmp), ("NaiveSearch", E.naive_search)]),
          ("E", "E2 phrase search, near-miss trap 39-49", b_trap49, [2, 4, 8, 12, 20, 40],
           [("KMP", E.kmp), ("NaiveSearch", E.naive_search)]),
          ("E", "E3 report comparison", b_reports, [100, 200, 400, 800, 1600],
           [("WagnerFischer", E.wagner_fischer), ("PositionalEdit", E.positional_edit)]),
          ("E", "E4 compact code, pooled log", b_text, [20000, 40000, 80000, 160000, 320000],
           [("Huffman", E.huffman), ("FixedCode", E.fixed_code)])],
    "F": [("F", "F1 cable, synthetic network E = 2V", b_cable, [500, 1000, 2000, 4000, 8000, 16000],
           [("KruskalDSU", F.kruskal), ("PrimHeap", F.prim)])],
    "G": [("G", "G1 chain order, pooled dimensions", b_dims, [25, 50, 100, 200, 400],
           [("ChainDP", G.chain_dp), ("LargestDimFirst", G.chain_greedy)]),
          ("G", "G2 drum cutting, pooled prices", b_prices, [125, 250, 500, 1000, 2000],
           [("DrumDP", G.drum_dp), ("BestPerUnit", G.drum_greedy)])],
    "H": [("H", "H1 safety rules, planted, 4.2 per switch", b_safety, [10, 13, 17, 22, 28, 36, 50],
           [("CDCL", H.cdcl), ("BruteForceSAT", H.sat_bruteforce)]),
          ("H", "H2 safety rules, unplanted, 6 per switch", b_safety_un, [10, 14, 20, 28, 40, 56, 80],
           [("CDCL", H.cdcl)]),
          ("H", "H3 rations without a solution", b_rations, [12, 15, 18, 22, 26, 32, 40],
           [("MeetInMiddle", H.subset_mitm), ("SumTable", H.subset_dp), ("BruteForceSubsets", H.subset_bruteforce)]),
          ("H", "H4 exact tour", b_sites_small, [6, 7, 8, 9, 10, 11, 12, 14, 16],
           [("HeldKarp", H.held_karp), ("BruteForceTour", H.tour_bruteforce)]),
          ("H", "H5 heuristic tour, pooled sites", b_sites, [50, 100, 200, 400, 800],
           [("TwoOpt", H.two_opt), ("NearestNeighbour", H.nearest_neighbour)]),
          ("H", "H6 sensor cover, k = minimum - 1", b_cover, [20, 28, 40, 56, 80, 112, 160, 190],
           [("CoverFPT", H.cover_fpt), ("BruteForceCover", H.cover_bruteforce)])],
    "I": [("I", "I1 closest sites, pooled", b_sites, [188, 375, 750, 1500, 3000],
           [("ClosestDC", I.closest_pair), ("AllPairs", I.closest_pair_naive)]),
          ("I", "I2 checksum product, d digits each", b_numbers, [400, 800, 1600, 3200, 6400, 12800],
           [("Karatsuba", I.karatsuba), ("Schoolbook", I.schoolbook)])],
    "X": [("G", "X1 drum cutting, synthetic prices", b_prices_syn, [125, 250, 500, 1000, 2000],
           [("DrumDP", G.drum_dp), ("BestPerUnit", G.drum_greedy)]),
          ("H", "X2 sensor cover, random graph, k = minimum - 1", b_cover_syn, [12, 17, 24, 34, 48, 68, 96],
           [("CoverFPT", H.cover_fpt), ("BruteForceCover", H.cover_bruteforce)])],
}


def child(pipe, family, exp, size, alg):
    _, _, builder, _, algos = next(e for e in FAMILIES[family] if e[1] == exp)
    fn = dict(algos)[alg]
    name, s1, s2, args = builder(loader.load(), size)
    pipe.send(("input", name, s1, s2))

    def once():
        gc.collect()
        gc.disable()
        t = time.perf_counter_ns()
        r = fn(*args)
        t = (time.perf_counter_ns() - t) / 1e9
        gc.enable()
        return t, r
    warm, r = once()
    value = r.value if hasattr(r, "value") else None
    pipe.send(("warm", warm, _ops(r), getattr(r, "status", "OK"),
               value if isinstance(value, (int, bool)) else None))
    for _ in range(1 if warm > 20 else RUNS):
        pipe.send(("time", once()[0]))
    if warm <= 10:
        gc.collect()
        tracemalloc.start()
        tracemalloc.reset_peak()
        base = tracemalloc.get_traced_memory()[0]
        fn(*args)
        peak = tracemalloc.get_traced_memory()[1] - base
        tracemalloc.stop()
        pipe.send(("mem", peak))
    pipe.send(("end",))


def measure(family, module, exp, size, alg):
    ctx = mp.get_context("spawn")
    here, there = ctx.Pipe(False)
    p = ctx.Process(target=child, args=(there, family, exp, size, alg), daemon=True)
    p.start()
    there.close()
    row = dict.fromkeys(COLUMNS, "")
    row.update(module=module, experiment=exp, algorithm=alg, instance=str(size), status="FAIL")
    times, notes, stage = [], [], "start"
    limit = 600.0                                    # building the input is not limited by the 5-minute rule
    while True:
        try:
            if not here.poll(limit):
                if stage == "mem":
                    notes.append("memory run exceeded 300 s")
                    break
                row["status"] = "DNF"
                notes.append("run exceeded 300 s")
                break
            msg = here.recv()
        except EOFError:
            notes.append("child process ended unexpectedly")
            break
        limit = LIMIT
        if msg[0] == "input":
            row.update(instance=msg[1], size=msg[2], size2=msg[3])
        elif msg[0] == "warm":
            row["ops"] = msg[2]
            notes.append(f"result={msg[3]}" + ("" if msg[4] is None else f" value={msg[4]}"))
            if msg[1] > LIMIT:
                row["status"] = "DNF"
                break
            if msg[1] > 20:
                notes.append("single timed run (warm-up over 20 s)")
        elif msg[0] == "time":
            times.append(msg[1])
            if msg[1] > LIMIT:
                row["status"] = "DNF"
                break
            stage = "mem" if len(times) == RUNS else "time"
        elif msg[0] == "mem":
            row["mem_bytes"] = msg[1]
        elif msg[0] == "end":
            row["status"] = "OK"
            break
    if stage == "mem" and row["status"] == "FAIL" and times:
        row["status"] = "OK"
    p.kill()
    p.join()
    if times and row["status"] == "OK":
        row["time_s"] = f"{statistics.median(times):.9f}"
        if len(times) >= 4:
            q = statistics.quantiles(times, n=4, method="inclusive")
            row["time_iqr_s"] = f"{q[2] - q[0]:.9f}"
    row["note"] = "; ".join(notes)
    return row


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    want = sys.argv[1:] or list(FAMILIES)
    unknown = [f for f in want if f not in FAMILIES]
    if unknown:
        raise SystemExit(f"unknown family {unknown}; choose from {list(FAMILIES)}")
    out = os.path.join(ROOT, "results", "results.csv")
    old = []
    if os.path.exists(out) and len(want) < len(FAMILIES):
        with open(out, newline="") as f:
            old = [r for r in csv.DictReader(f) if r["experiment"][0] not in want]
    env = {"started": datetime.now().astimezone().isoformat(timespec="seconds"), "families": want,
           "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
           "logical_cpus": os.cpu_count(), "run_limit_s": LIMIT, "runs": RUNS, "seed": loader.GROUP_SEED,
           "dataset_manifest_sha256": sha(os.path.join(loader.DATA_DIR, "manifest.json")),
           "prediction_log_sha256_at_start": sha(os.path.join(ROOT, "prediction_log.md"))}
    rows = []

    def save():
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(old + rows)
    for fam in want:
        for module, exp, _, sizes, algos in FAMILIES[fam]:
            dead = set()
            for size in sizes:
                for alg, _ in algos:
                    if alg in dead:
                        continue
                    row = measure(fam, module, exp, size, alg)
                    if row["status"] != "OK":
                        dead.add(alg)
                    rows.append(row)
                    save()
                    print(f"{exp:45} {alg:18} {row['instance']:16} {row['status']:4} {row['time_s']:>14} "
                          f"ops {row['ops']:>10}  {row['note']}", flush=True)
    env["finished"] = datetime.now().astimezone().isoformat(timespec="seconds")
    path = os.path.join(ROOT, "results", "environment.json")
    log = []
    if os.path.exists(path):
        with open(path) as f:
            log = json.load(f)
    log.append(env)
    with open(path, "w", newline="\n") as f:
        json.dump(log, f, indent=1)
    failed = [r for r in rows if r["status"] == "FAIL"]
    print(f"{len(rows)} rows, {sum(r['status'] == 'DNF' for r in rows)} DNF, {len(failed)} FAIL")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
