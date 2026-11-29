"""Module A, relief inventory: 0/1 knapsack.  Crate = (crate_id, cat, weight, value, expiry, serial)."""
from ..core import OK, InvalidInput, Result, require_int
from ..ordering import by_ratio, merge_sort


def _check(crates, capacity):
    require_int(capacity, "capacity", 0)
    ids = set()
    for c in crates:
        require_int(c[2], "weight", 1)
        require_int(c[3], "value", 0)
        if c[0] in ids:
            raise InvalidInput(f"duplicate crate_id {c[0]}")
        ids.add(c[0])


def knapsack_dp(crates, capacity):
    """PRIMARY.  Tabular 0/1 DP over capacity, O(nW) time; one take-flag byte per cell, O(nW) memory."""
    _check(crates, capacity)
    n, W = len(crates), min(capacity, sum(c[2] for c in crates))
    best = [0] * (W + 1)
    take = []
    cells = 0
    for c in crates:
        w, v = c[2], c[3]
        row = bytearray(W + 1)
        for x in range(W, w - 1, -1):          # downwards, so that a crate is used at most once
            cand = best[x - w] + v
            if cand > best[x]:
                best[x] = cand
                row[x] = 1
        cells += max(0, W - w + 1)
        take.append(row)
    chosen, x = [], W
    for i in range(n - 1, -1, -1):
        if take[i][x]:
            chosen.append(crates[i][0])
            x -= crates[i][2]
    chosen.reverse()
    return Result(OK, best[W], {"crate_ids": chosen}, {"cells": cells})


def greedy_ratio(crates, capacity):
    """BASELINE.  Decreasing exact value/weight, skip what does not fit.  O(n log n), not optimal."""
    _check(crates, capacity)
    order, sort_ops = merge_sort(crates, by_ratio)
    left, value, chosen = capacity, 0, []
    for c in order:
        if c[2] <= left:
            left -= c[2]
            value += c[3]
            chosen.append(c[0])
    chosen.sort()                              # presentation order only
    return Result(OK, value, {"crate_ids": chosen}, {"examined": len(order)}, sort_ops)
