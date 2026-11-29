"""Fault injection: plant one defect at a time in a copy of src/ and show that the test suite fails.

    python tests/fault_injection.py          writes results/fault_injection.txt

First the untouched copy must pass; then every fault must be caught.  Exit code 0 only if both hold.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# (kind, description, file, original text, faulty text)
FAULTS = [
    ("boundary", "knapsack loop runs upwards: a crate may be used twice", "modules/a_inventory.py",
     "range(W, w - 1, -1)", "range(w, W + 1)"),
    ("boundary", "knapsack ignores the last kilogram of capacity", "modules/a_inventory.py",
     "for x in range(W, w - 1, -1)", "for x in range(W, w, -1)"),
    ("validation", "knapsack accepts weight 0 and negative weights", "modules/a_inventory.py",
     'require_int(c[2], "weight", 1)', 'require_int(c[2], "weight")'),
    ("tie rule", "ratio ties broken by larger crate_id", "ordering.py",
     "x == y and a[0] < b[0]", "x == y and a[0] > b[0]"),
    ("boundary", "touching windows treated as incompatible (value)", "modules/c_windows.py",
     "if order[mid][2] <= start:", "if order[mid][2] < start:"),
    ("boundary", "touching windows treated as incompatible (count)", "modules/c_windows.py",
     "        if w[1] >= last:                       # touching", "        if w[1] > last:                       # touching"),
    ("tie rule", "equal finish times not broken by window_id", "ordering.py",
     "(a[2], a[0]) < (b[2], b[0])\n\n\nCRATE", "a[2] < b[2]\n\n\nCRATE"),
    ("logic", "route cost uses the penalty of the wrong end", "modules/b_routes.py",
     "nd = d + m + penalty[v]", "nd = d + m + penalty[u]"),
    ("tie rule", "neighbours visited in descending id", "modules/b_routes.py",
     "lst.sort()", "lst.sort(reverse=True)"),
    ("validation", "negative penalties accepted", "modules/b_routes.py",
     "if any(p < 0 for p in penalty):", "if False:"),
    ("tie rule", "equal priority released last-in first-out (heap)", "modules/d_queue.py",
     "heap.push((-a[2], a[1], a[0]))", "heap.push((-a[2], -a[1], -a[0]))"),
    ("boundary", "alarms of the current tick not yet visible", "modules/d_queue.py",
     "while i < n and alarms[i][1] <= t:\n            a = alarms[i]\n            buckets",
     "while i < n and (alarms[i][1] < t or not waiting):\n            a = alarms[i]\n            buckets"),
    ("logic", "KMP restarts from zero after a hit: overlaps lost", "modules/e_radio.py",
     "k = fail[k - 1]                    # keep", "k = 0                    # keep"),
    ("boundary", "naive search misses the last start position", "modules/e_radio.py",
     "range(n - m + 1)", "range(n - m)"),
    ("logic", "Huffman merges the heaviest pair (code stays prefix-free but is not minimal)", "modules/e_radio.py",
     "heap.push((freq[ch], k, ch))", "heap.push((-freq[ch], k, ch))"),
    ("logic", "Kruskal keeps roads that close a cycle", "modules/f_cable.py",
     "        if u != v:\n            if rank", "        if True:\n            if rank"),
    ("logic", "cable planner ignores closed roads", "modules/f_cable.py",
     "live = [r for r in roads if r[0] not in blocked and seen[r[1]]]", "live = list(roads)"),
    ("boundary", "chain DP never tries the last split", "modules/g_chains.py",
     "for k in range(i, j):", "for k in range(i, max(i + 1, j - 1)):"),
    ("boundary", "drum DP never sells the whole drum", "modules/g_chains.py",
     "for j in range(1, x + 1):", "for j in range(1, max(2, x)):"),
    ("logic", "CDCL drops the asserting literal's sign", "modules/h_hard.py",
     "learnt.insert(0, -p)", "learnt.insert(0, p)"),
    ("boundary", "subset-sum table refuses the target itself", "modules/h_hard.py",
     "if t <= target and not seen[t]:", "if t < target and not seen[t]:"),
    ("logic", "cover search never takes the neighbours branch", "modules/h_hard.py",
     "if len(nb) > room:", "if True:"),
    ("boundary", "closest-pair strip too narrow", "modules/i_sites.py",
     "(p[0] - xm) ** 2 <= best[0]]", "(p[0] - xm) ** 2 < best[0] // 4]"),
    ("logic", "Karatsuba forgets one subtraction", "modules/i_sites.py",
     "    _sub_into(z1, z2)\n", ""),
    ("validation", "case validator no longer checks connectivity", "validation.py",
     "need(len(seen) == V,", "need(True,"),
    ("validation", "case validator accepts overlapping waves", "validation.py",
     "need(not used & w,", "need(True,"),
    ("validation", "loader no longer checks consecutive ids", "loader.py",
     "if row[1] != want:", "if False:"),
    ("calendar", "storm rounds minutes down", "campaign.py", "(3 * m + 1) // 2", "3 * m // 2"),
    ("calendar", "penalty 2 is not doubled on day 4", "campaign.py", "2 * p if p >= 2", "2 * p if p > 2"),
    ("calendar", "truck is loaded on evacuation day", "campaign.py", "trip and day <= 6", "trip and day <= 7"),
    ("calendar", "wave index shifted by one", "campaign.py", "(day - 2) %", "(day - 1) %"),
]


def run_tests(src):
    env = dict(os.environ, LIFELINE_SRC=src, PYTHONDONTWRITEBYTECODE="1")
    try:
        p = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                            "--ignore", "tests/test_app.py", "--deselect", "tests/test_integration.py::test_command_line", "tests"],
                           cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 1, "(test run exceeded 300 s: the fault made the program loop)"
    m = re.search(r"^(?:FAILED|ERROR) (\S+)", p.stdout, re.M)
    return p.returncode, m.group(1) if m else ""


def main():
    lines, missed = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "src")
        shutil.copytree(os.path.join(ROOT, "src"), src, ignore=shutil.ignore_patterns("__pycache__"))
        code, first = run_tests(src)
        lines.append(f"unmodified source: {'suite passes' if code == 0 else 'SUITE FAILS ' + first}")
        print(lines[-1], flush=True)
        ok = code == 0
        for i, (kind, text, name, old, new) in enumerate(FAULTS, 1):
            path = os.path.join(src, "lifeline", *name.split("/"))
            with open(path, encoding="utf-8") as f:
                good = f.read()
            if good.count(old) < 1:
                raise SystemExit(f"fault {i}: text not found in {name}")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(good.replace(old, new, 1))
            code, first = run_tests(src)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(good)
            missed += code == 0
            lines.append(f"{i:2}  {'MISSED' if code == 0 else 'caught'}  {kind:10} {name:24} {text}\n"
                         f"            first failing test: {first or '-'}")
            print(lines[-1], flush=True)
    lines.append(f"faults caught: {len(FAULTS) - missed}/{len(FAULTS)}")
    print(lines[-1])
    with open(os.path.join(ROOT, "results", "fault_injection.txt"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok and not missed else 1


if __name__ == "__main__":
    sys.exit(main())
