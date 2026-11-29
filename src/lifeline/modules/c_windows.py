"""Module C, rescue scheduling: interval scheduling.  Window = (window_id, start, finish, value)."""
from ..core import OK, InvalidInput, Result
from ..ordering import by_finish, merge_sort


def _check(windows):
    ids = set()
    for w in windows:
        if not 0 <= w[1] < w[2]:
            raise InvalidInput(f"window {w[0]}: needs 0 <= start < finish")
        if w[3] < 0:
            raise InvalidInput(f"window {w[0]}: negative value")
        if w[0] in ids:
            raise InvalidInput(f"duplicate window_id {w[0]}")
        ids.add(w[0])


def earliest_finish(windows):
    """PRIMARY for 'most windows'.  Earliest-finish greedy, O(n log n)."""
    _check(windows)
    order, prep = merge_sort(windows, by_finish)
    chosen, last = [], 0
    for w in order:
        if w[1] >= last:                       # touching windows are compatible
            chosen.append(w[0])
            last = w[2]
    return Result(OK, len(chosen), {"window_ids": chosen}, {"examined": len(order)}, prep)


def weighted_dp(windows):
    """PRIMARY for 'most value'.  DP over finish order with our binary search, O(n log n)."""
    _check(windows)
    order, prep = merge_sort(windows, by_finish)
    n = len(order)
    best, pred = [0] * (n + 1), [0] * (n + 1)
    probes = 0
    for i in range(1, n + 1):
        start = order[i - 1][1]
        lo, hi = 0, i - 1                      # number of earlier windows finishing at or before start
        while lo < hi:
            mid = (lo + hi) >> 1
            probes += 1
            if order[mid][2] <= start:
                lo = mid + 1
            else:
                hi = mid
        pred[i] = lo
        take = best[lo] + order[i - 1][3]
        best[i] = take if take > best[i - 1] else best[i - 1]
    chosen, i = [], n
    while i:
        if best[i] == best[i - 1]:
            i -= 1
        else:
            chosen.append(order[i - 1][0])
            i = pred[i]
    chosen.reverse()
    return Result(OK, best[n], {"window_ids": chosen}, {"cells": n, "probes": probes}, prep)


def greedy_value(windows):
    """RULE OF THUMB.  Highest value first, skip conflicts.  O(n * chosen), not optimal."""
    _check(windows)
    order, prep = merge_sort(windows, lambda a, b: (-a[3], a[0]) < (-b[3], b[0]))
    chosen, value, tests = [], 0, 0
    for w in order:
        ok = True
        for c in chosen:
            tests += 1
            if w[1] < c[2] and c[1] < w[2]:
                ok = False
                break
        if ok:
            chosen.append(w)
            value += w[3]
    chosen.sort(key=lambda w: w[2])            # presentation order only
    return Result(OK, value, {"window_ids": [w[0] for w in chosen]}, {"tests": tests}, prep)


def exhaustive(windows):
    """BASELINE of the proposal.  Include/exclude recursion over finish order, O(2^n) calls."""
    _check(windows)
    order, prep = merge_sort(windows, by_finish)
    n = len(order)
    best_val, best_set, calls = -1, 0, 0
    stack = [(0, 0, 0, 0)]                     # next index, last finish, value, chosen bitmask
    while stack:
        i, last, val, mask = stack.pop()
        calls += 1
        if i == n:
            if val > best_val:
                best_val, best_set = val, mask
            continue
        stack.append((i + 1, last, val, mask))
        w = order[i]
        if w[1] >= last:
            stack.append((i + 1, w[2], val + w[3], mask | 1 << i))
    ids = [order[i][0] for i in range(n) if best_set >> i & 1]
    return Result(OK, best_val, {"window_ids": ids}, {"calls": calls}, prep)
