"""Module G, chains and cuts: matrix-chain order and drum (rod) cutting."""
from ..core import OK, InvalidInput, Result, require_int
from ..ordering import merge_sort


def _check_dims(dims):
    if len(dims) < 2:
        raise InvalidInput("a chain needs at least one stage (two dimensions)")
    for d in dims:
        require_int(d, "dimension", 1)


def chain_dp(dims):
    """PRIMARY.  Interval DP, O(n^3) time, O(n^2) memory."""
    _check_dims(dims)
    n = len(dims) - 1
    cost = [[0] * (n + 1) for _ in range(n + 1)]
    split = [[0] * (n + 1) for _ in range(n + 1)]
    items = 0
    for length in range(2, n + 1):
        for i in range(1, n - length + 2):
            j = i + length - 1
            row, pq = cost[i], dims[i - 1] * dims[j]
            best, arg = None, 0
            for k in range(i, j):
                c = row[k] + cost[k + 1][j] + pq * dims[k]
                if best is None or c < best:   # tie: smallest split
                    best, arg = c, k
            items += j - i
            row[j] = best
            split[i][j] = arg
    tree = []                                  # (i, k, j): (i..k) times (k+1..j)
    stack = [(1, n)]
    while stack:
        i, j = stack.pop()
        if i < j:
            k = split[i][j]
            tree.append((i, k, j))
            stack.append((i, k))
            stack.append((k + 1, j))
    return Result(OK, cost[1][n], {"splits": tree}, {"splits_examined": items})


def chain_greedy(dims):
    """BASELINE.  Rule of thumb: always eliminate the largest inner dimension first, O(n log n)."""
    _check_dims(dims)
    n = len(dims) - 1
    order, prep = merge_sort(list(range(1, n)), lambda a, b: (-dims[a], a) < (-dims[b], b))
    left, right = list(range(-1, n)), list(range(1, n + 2))
    total, tree = 0, []
    for k in order:
        a, b = left[k], right[k]
        total += dims[a] * dims[k] * dims[b]
        tree.append((a + 1, k, b))
        right[a], left[b] = b, a
    tree.reverse()
    return Result(OK, total, {"splits": tree}, {"items": len(order)}, prep)


def bracketing(dims, tree):
    """Text form such as ((M1 M2) M3) for small chains."""
    split = {(i, j): k for i, k, j in tree}

    def go(i, j):
        return f"M{i}" if i == j else f"({go(i, split[i, j])} {go(split[i, j] + 1, j)})"
    return go(1, len(dims) - 1)


def _check_prices(prices, L):
    require_int(L, "drum length", 0, len(prices))
    for p in prices:
        require_int(p, "price", 0)


def drum_dp(prices, L=None):
    """PRIMARY.  Rod cutting DP, O(L^2) time, O(L) memory."""
    L = len(prices) if L is None else L
    _check_prices(prices, L)
    best, cut, items = [0] * (L + 1), [0] * (L + 1), 0
    for x in range(1, L + 1):
        b, arg = -1, 0
        for j in range(1, x + 1):
            v = prices[j - 1] + best[x - j]
            if v > b:
                b, arg = v, j
        items += x
        best[x], cut[x] = b, arg
    pieces, x = [], L
    while x:
        pieces.append(cut[x])
        x -= cut[x]
    return Result(OK, best[L], {"pieces": pieces}, {"items": items})


def drum_greedy(prices, L=None):
    """BASELINE.  Rule of thumb: best price per unit first (exact fractions), O(L log L)."""
    L = len(prices) if L is None else L
    _check_prices(prices, L)

    def before(a, b):
        x, y = prices[a - 1] * b, prices[b - 1] * a
        return x > y or (x == y and a < b)
    order, prep = merge_sort(list(range(1, L + 1)), before)
    left, total, pieces = L, 0, []
    for j in order:
        while j <= left:
            pieces.append(j)
            total += prices[j - 1]
            left -= j
    return Result(OK, total, {"pieces": pieces}, {"items": len(order)}, prep)
