"""Fits, tables and plots from results/results.csv.  Least squares is written out here; matplotlib only draws."""
import csv
import math
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
COLOURS = ["#257de0", "#f47230", "#00b894"]
MARKS = ["o", "s", "^"]
INK, SOFT, GRID = "#191919", "#666666", "#e7e7e7"
# two-sided 95% Student t quantiles by degrees of freedom
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306}

# (experiment code, algorithm) -> (kind, predicted slope or base, tolerance); copied from prediction_log.md
PREDICTED = {
    ("A1", "KnapsackDP"): (2.0, .15), ("A1", "GreedyRatio"): (1.1, .1), ("A2", "QuickFirstPivot"): (2.0, .1),
    ("A3", "MergeSort"): (1.1, .1), ("A3", "QuickFirstPivot"): (1.1, .1),
    ("B1", "DijkstraHeap"): (1.1, .15), ("B1", "BellmanFord"): (1.15, .15), ("B1", "BFSFewestRoads"): (1.0, .1),
    ("C1", "WeightedDP"): (1.1, .1), ("C1", "GreedyValue"): (1.65, .35),
    ("D1", "BucketQueue"): (1.0, .1), ("D1", "BinaryHeap"): (1.1, .1), ("D1", "UnsortedScan"): (2.0, .15),
    ("E1", "KMP"): (1.0, .1), ("E1", "NaiveSearch"): (1.0, .1), ("E2", "KMP"): (0.0, .15),
    ("E2", "NaiveSearch"): (0.9, .15), ("E3", "WagnerFischer"): (2.0, .1), ("E4", "Huffman"): (1.0, .1),
    ("F1", "KruskalDSU"): (1.0, .1), ("F1", "PrimHeap"): (1.1, .1),
    ("G1", "ChainDP"): (3.0, .15), ("G2", "DrumDP"): (2.0, .1),
    ("H1", "BruteForceSAT"): (2.0, .3), ("H2", "CDCL"): (1.10, .05), ("H3", "MeetInMiddle"): (1.41, .08),
    ("H3", "BruteForceSubsets"): (2.0, .15), ("H4", "HeldKarp"): (2.4, .3),
    ("H5", "TwoOpt"): (2.5, .4), ("H5", "NearestNeighbour"): (2.0, .2),
    ("I1", "ClosestDC"): (1.1, .15), ("I1", "AllPairs"): (2.0, .1),
    ("X1", "DrumDP"): (2.0, .1), ("X2", "CoverFPT"): (1.08, .05), ("C2", "ExhaustiveWindows"): (1.25, .1),
    ("I2", "Schoolbook"): (2.0, .05), ("I2", "Karatsuba"): (1.585, .1)}
EXPONENTIAL = {("C2", "ExhaustiveWindows"), ("H1", "BruteForceSAT"), ("H1", "CDCL"), ("H2", "CDCL"),
               ("H3", "MeetInMiddle"), ("H3", "BruteForceSubsets"), ("H4", "HeldKarp"), ("H4", "BruteForceTour"),
               ("H6", "CoverFPT"), ("X2", "CoverFPT"), ("X2", "BruteForceCover"), ("H6", "BruteForceCover")}
XLABEL = {"A1": "crates n", "A2": "crates n", "A3": "crates n", "B1": "locations V", "C1": "windows n",
          "C2": "windows n", "D1": "alarms n", "E1": "log length n (symbols)", "E2": "phrase length m (symbols)",
          "E3": "report length (symbols)", "E4": "log length n (symbols)", "F1": "locations V", "G1": "pipeline stages n",
          "G2": "drum length L", "H1": "switches", "H2": "switches", "H3": "rations", "H4": "sites", "H5": "sites",
          "H6": "sensor nodes", "I1": "sites n", "X1": "drum length L", "X2": "sensor nodes",
          "I2": "decimal digits d of each factor"}


def least_squares(x, y):
    """Fit y = a + b x.  Returns a, b, half-width of the 95% confidence interval of b, R^2."""
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((u - mx) ** 2 for u in x)
    b = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sxx
    a = my - b * mx
    sse = sum((v - a - b * u) ** 2 for u, v in zip(x, y))
    sst = sum((v - my) ** 2 for v in y)
    half = T95.get(n - 2, 1.96) * math.sqrt(sse / (n - 2) / sxx)
    return a, b, half, 1 - sse / sst if sst else 1.0


def read():
    with open(os.path.join(RES, "results.csv"), newline="") as f:
        return list(csv.DictReader(f))


def series(rows):
    out = defaultdict(list)
    for r in rows:
        out[r["experiment"][:2], r["algorithm"]].append(r)
    return out


def ops_of(code, r):
    """Operations including sorting are only in the note of the family; here: the counted operations."""
    return float(r["ops"]) if r["ops"] else 0.0


def fit(rs, expo, field):
    pts = [(float(r["size"]), float(r[field])) for r in rs if r["status"] == "OK" and r[field] and float(r[field]) > 0]
    if len(pts) < 5:
        return None
    x = [p[0] if expo else math.log2(p[0]) for p in pts]
    return least_squares(x, [math.log2(p[1]) for p in pts]) + (len(pts),)


def write_csv(name, header, rows):
    path = os.path.join(RES, "tables", name)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def fits(data):
    out = []
    for (code, alg), rs in sorted(data.items()):
        if code == "B2":
            continue
        expo = (code, alg) in EXPONENTIAL
        ft, fo = fit(rs, expo, "time_s"), fit(rs, expo, "ops")
        if ft is None:
            out.append([code, alg, "exponential" if expo else "power", len([r for r in rs if r["status"] == "OK"]),
                        "", "", "", "", "", "", "", "", "fewer than 5 finished sizes: no growth claim"])
            continue
        a, b, h, r2, n = ft
        val, lo, hi = (2 ** b, 2 ** (b - h), 2 ** (b + h)) if expo else (b, b - h, b + h)
        oval = "" if fo is None else f"{2 ** fo[1] if expo else fo[1]:.3f}"
        p = PREDICTED.get((code, alg))
        perr = verdict = ""
        if p:
            perr = f"{100 * (val - p[0]) / p[0]:+.0f}%" if p[0] else "n/a"
            verdict = "within" if abs(val - p[0]) <= p[1] + 1e-9 else "OUTSIDE"
        out.append([code, alg, "exponential" if expo else "power", n, f"{val:.3f}", f"{lo:.3f}", f"{hi:.3f}", f"{r2:.4f}",
                    oval, f"{p[0]} +/- {p[1]}" if p else "", perr, verdict, "" if r2 >= .97 else "poor fit, see report"])
    write_csv("fits.csv", ["experiment", "algorithm", "model", "sizes", "slope_or_base", "ci95_low", "ci95_high", "r2",
                           "slope_or_base_of_ops", "predicted", "relative_error", "within_tolerance", "remark"], out)
    return out


def ratios(data):
    """Every algorithm against the first (primary) one at the largest common size, and the crossover."""
    out, codes = [], {}
    for (code, alg) in data:
        codes.setdefault(code, []).append(alg)
    for code, algs in codes.items():
        prim = {r["instance"]: r for r in data[code, algs[0]] if r["status"] == "OK"}
        for other in algs[1:]:
            rs = [r for r in data[code, other] if r["status"] == "OK" and r["instance"] in prim]
            if not rs:
                continue
            q = [(float(r["size"]), float(r["time_s"]) / float(prim[r["instance"]]["time_s"])) for r in rs]
            cross = "none in range"
            for (s1, q1), (s2, q2) in zip(q, q[1:]):
                if (q1 - 1) * (q2 - 1) < 0:
                    cross = f"between {s1:g} and {s2:g}"
                    break
            last, p = rs[-1], prim[rs[-1]["instance"]]

            def val(r):
                i = r["note"].find("value=")
                return r["note"][i + 6:].split(";")[0] if i >= 0 else ""
            opr = float(last["ops"]) / float(p["ops"]) if p["ops"] and float(p["ops"]) else 0
            out.append([code, algs[0], other, last["instance"], f"{float(p['time_s']):.6f}", f"{float(last['time_s']):.6f}",
                        f"{q[-1][1]:.2f}", f"{opr:.2f}", p["mem_bytes"], last["mem_bytes"], val(p), val(last), cross])
    write_csv("comparison.csv", ["experiment", "primary", "other", "largest_common_instance", "primary_time_s", "other_time_s",
                                 "time_ratio", "ops_ratio", "primary_mem_bytes", "other_mem_bytes", "primary_value",
                                 "other_value", "crossover_size"], out)
    return out


def dnfs(data):
    out = []
    for (code, alg), rs in sorted(data.items()):
        bad = [r for r in rs if r["status"] == "DNF"]
        if not bad:
            continue
        ok = [r for r in rs if r["status"] == "OK"]
        expo = (code, alg) in EXPONENTIAL
        size, pred = float(bad[0]["size"]), ""
        if len(ok) >= 3:
            a, b, _, _ = least_squares([float(r["size"]) if expo else math.log2(float(r["size"])) for r in ok],
                                       [math.log2(float(r["time_s"])) for r in ok])
            t = a + b * (size if expo else math.log2(size))
            pred = f"{2 ** t:.3g} s" if t < 60 else f"10^{t * math.log10(2):.0f} s"
        out.append([code, alg, ok[-1]["instance"] if ok else "none", ok[-1]["time_s"] if ok else "",
                    bad[0]["instance"], pred or "too few finished sizes to extrapolate"])
    write_csv("dnf.csv", ["experiment", "algorithm", "largest_finished", "its_time_s", "dnf_instance", "predicted_time"], out)
    return out


def panel(ax, data, code, title, field="time_s", ylabel="median time (s)"):
    algs = [a for c, a in data if c == code]
    expo = any((code, a) in EXPONENTIAL for a in algs)
    for k, alg in enumerate(algs):
        rs = [r for r in data[code, alg] if r["status"] == "OK" and r[field] and float(r[field]) > 0]
        x, y = [float(r["size"]) for r in rs], [float(r[field]) for r in rs]
        iqr = [float(r["time_iqr_s"] or 0) / 2 for r in rs] if field == "time_s" else None
        low = [min(e, v * .9) for e, v in zip(iqr, y)] if iqr else None
        ax.errorbar(x, y, yerr=[low, iqr] if iqr else None, color=COLOURS[k], marker=MARKS[k], ms=5, lw=1.6,
                    capsize=2, label=alg)
        for r in data[code, alg]:
            if r["status"] == "DNF" and field == "time_s":
                ax.plot([float(r["size"])], [300], marker="x", color=COLOURS[k], ms=8, mew=2, ls="none",
                        label=f"{alg}: DNF (> 300 s)")
    ax.set_yscale("log")
    if not expo:
        ax.set_xscale("log")
    ticks = sorted({float(r["size"]) for a in algs for r in data[code, a] if r["size"]})
    ax.set_xticks(ticks[::2] if len(ticks) > 7 else ticks)
    ax.set_xticklabels([f"{t:g}" for t in (ticks[::2] if len(ticks) > 7 else ticks)], fontsize=7)
    ax.minorticks_off()
    ax.set_xlabel(XLABEL[code], color=SOFT, fontsize=8)
    ax.set_ylabel(ylabel, color=SOFT, fontsize=8)
    ax.set_title(title, color=INK, fontsize=9, loc="left")
    ax.grid(color=GRID, lw=.6)
    ax.set_axisbelow(True)
    ax.tick_params(colors=SOFT, labelsize=7)
    for s in ax.spines.values():
        s.set_color("#c2c2c2")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=6.5, frameon=False, labelcolor=INK, loc="upper center", bbox_to_anchor=(.5, -.2), ncols=2)


FIGURES = [
    ("fig_A", [("A1", "A1 Load, W = 30% of weight"), ("A2", "A2 Sort, dock-order trap"), ("A3", "A3 Sort, ordinary crates")],
     "Module A: load selection and ordering. Markers are medians of 5 runs, bars the interquartile range."),
    ("fig_BF", [("B1", "B1 Routes, E = 2V"), ("F1", "F1 Cable, E = 2V"), ("D1", "D1 Alarms")],
     "Modules B, F and D: routes and cable on synthetic networks, alarm queue on pooled streams."),
    ("fig_CE", [("C1", "C1 Windows"), ("C2", "C2 Windows, exhaustive"), ("E3", "E3 Report comparison")],
     "Module C on pooled windows (C2 has a linear size axis) and the report comparison of module E."),
    ("fig_E", [("E1", "E1 Search, ordinary log"), ("E2", "E2 Search, near-miss trap"), ("E4", "E4 Compact code")],
     "Module E: phrase search and compact transmission."),
    ("fig_GI", [("G1", "G1 Chain order"), ("G2", "G2 Drum cutting"), ("I1", "I1 Closest sites"), ("I2", "I2 Checksum product")],
     "Modules G and I: polynomial methods against their baselines."),
    ("fig_X", [("X1", "X1 Drum, synthetic prices"), ("X2", "X2 Cover, random graphs")],
     "Round 3: harder synthetic instances for the two questions that our dataset leaves easy."),
    ("fig_H", [("H1", "H1 Safety, planted"), ("H2", "H2 Safety, unplanted"), ("H3", "H3 Rations, no solution"),
               ("H4", "H4 Exact tour"), ("H5", "H5 Heuristic tour"), ("H6", "H6 Sensor cover, k = min - 1")],
     "Module H: hard questions (logarithmic time, linear size axis except H5). Crosses mark runs stopped after 300 s."),
]


def main():
    os.makedirs(os.path.join(RES, "tables"), exist_ok=True)
    os.makedirs(os.path.join(RES, "plots"), exist_ok=True)
    data = series(read())
    f, r, d = fits(data), ratios(data), dnfs(data)
    caps = ["# Plot captions", ""]

    def save(name, panels, cap, field="time_s", ylabel="median time (s)"):
        have = [p for p in panels if any(c == p[0] for c, _ in data)]
        if not have:
            return
        cols = 2 if len(have) in (2, 4) else 3
        n_rows = (len(have) + cols - 1) // cols
        fig, axes = plt.subplots(n_rows, cols, figsize=(3.4 * cols, 3.1 * n_rows), squeeze=False)
        flat = [a for row in axes for a in row]
        for ax, (code, title) in zip(flat, have):
            panel(ax, data, code, title, field, ylabel)
        for ax in flat[len(have):]:
            ax.axis("off")
        fig.tight_layout()
        fig.savefig(os.path.join(RES, "plots", name + ".png"), dpi=170)
        plt.close(fig)
        caps.append(f"- **{name}.png** {cap}")
    for name, panels, cap in FIGURES:
        save(name, panels, cap)
    save("fig_mem", [("A1", "A1 Load"), ("E3", "E3 Report comparison"), ("H3", "H3 Rations")],
         "Peak memory beyond the input, measured by tracemalloc in a separate run.", "mem_bytes", "peak memory (bytes)")
    save("fig_ops", [("B1", "B1 Routes"), ("E2", "E2 Near-miss search"), ("I2", "I2 Checksum product")],
         "Operation counts as defined in the README.", "ops", "counted operations")
    with open(os.path.join(RES, "plots", "captions.md"), "w", newline="\n") as g:
        g.write("\n".join(caps) + "\n")
    for row in f:
        print(*row, sep=" | ")
    print()
    for row in r:
        print(*row, sep=" | ")
    print()
    for row in d:
        print(*row, sep=" | ")


if __name__ == "__main__":
    main()
