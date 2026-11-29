"""Ordering: our own merge sort (used by the engine), and first-pivot quicksort (labelled baseline).

`before(a, b)` is a strict order.  Both count key comparisons and element moves.
"""


def merge_sort(items, before):
    """Stable bottom-up merge sort.  Theta(n log n) comparisons whatever the input order."""
    a, n = list(items), len(items)
    b = [None] * n
    comps = moves = 0
    width = 1
    while width < n:
        for lo in range(0, n, 2 * width):
            mid, hi = min(lo + width, n), min(lo + 2 * width, n)
            i, j, k = lo, mid, lo
            while i < mid and j < hi:
                comps += 1
                if before(a[j], a[i]):      # take right only when strictly smaller: stable
                    b[k] = a[j]
                    j += 1
                else:
                    b[k] = a[i]
                    i += 1
                k += 1
            if i < mid:
                b[k:hi] = a[i:mid]
            else:
                b[k:hi] = a[j:hi]
            moves += hi - lo
        a, b = b, a
        width *= 2
    return a, {"comparisons": comps, "moves": moves}


def quicksort_first_pivot(items, before):
    """Textbook Lomuto quicksort, pivot = first element, explicit stack.  Quadratic on sorted input."""
    a = list(items)
    comps = moves = 0
    stack = [(0, len(a) - 1)]
    while stack:
        lo, hi = stack.pop()
        if lo >= hi:
            continue
        p, i = a[lo], lo
        for j in range(lo + 1, hi + 1):
            comps += 1
            if before(a[j], p):
                i += 1
                if i != j:
                    a[i], a[j] = a[j], a[i]
                    moves += 2
        if i != lo:
            a[lo], a[i] = a[i], a[lo]
            moves += 2
        stack.append((lo, i - 1))
        stack.append((i + 1, hi))
    return a, {"comparisons": comps, "moves": moves}


# The named orders of Section 4.4.  A crate is (crate_id, cat, weight, value, expiry, serial).
def by_ratio(a, b):
    x, y = a[3] * b[2], b[3] * a[2]          # exact fractions: cross-multiplication, never a float
    return x > y or (x == y and a[0] < b[0])


def by_value(a, b):
    return (-a[3], a[0]) < (-b[3], b[0])


def by_weight(a, b):
    return (a[2], a[0]) < (b[2], b[0])


def by_expiry(a, b):
    return (a[4], a[0]) < (b[4], b[0])


def by_serial(a, b):
    return (a[5], a[0]) < (b[5], b[0])


def by_finish(a, b):                          # window = (window_id, start, finish, value)
    return (a[2], a[0]) < (b[2], b[0])


CRATE_ORDERS = {"value": by_value, "weight": by_weight, "ratio": by_ratio,
                "expiry": by_expiry, "serial": by_serial}
