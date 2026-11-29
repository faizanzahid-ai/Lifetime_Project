"""Trusted references for the tests.  Kept apart from src/: nothing here imports the engine.

Deliberately simple and slow (exhaustive search, definitions written out), plus library routines used
for verification only (heapq, Python integers, str.find).
"""
import heapq
from functools import lru_cache
from itertools import combinations, permutations, product


def knapsack(crates, cap):
    best = 0
    for mask in range(1 << len(crates)):
        w = v = 0
        for i, c in enumerate(crates):
            if mask >> i & 1:
                w += c[2]
                v += c[3]
        if w <= cap:
            best = max(best, v)
    return best


def shortest(V, roads, penalty, blocked, s, t):
    """Floyd-Warshall on the directed costs; None when unreachable."""
    INF = 10 ** 9
    D = [[0 if i == j else INF for j in range(V)] for i in range(V)]
    for no, u, v, m, _ in roads:
        if no not in blocked:
            D[u][v] = min(D[u][v], m + penalty[v])
            D[v][u] = min(D[v][u], m + penalty[u])
    for k in range(V):
        for i in range(V):
            for j in range(V):
                D[i][j] = min(D[i][j], D[i][k] + D[k][j])
    return D[s][t] if D[s][t] < INF else None


def windows(ws):
    """(most windows, most value) over all compatible subsets."""
    bc = bv = 0
    for mask in range(1 << len(ws)):
        s = sorted((ws[i] for i in range(len(ws)) if mask >> i & 1), key=lambda w: (w[1], w[2]))
        if all(a[2] <= b[1] for a, b in zip(s, s[1:])):
            bc, bv = max(bc, len(s)), max(bv, sum(w[3] for w in s))
    return bc, bv


def queue(alarms):
    left, t, out = list(alarms), 0, []
    while left:
        here = [a for a in left if a[1] <= t]
        if here:
            a = min(here, key=lambda x: (-x[2], x[1], x[0]))
            out.append((t, a[0]))
            left.remove(a)
        t += 1
    return out


def positions(text, p):
    return [i for i in range(len(text) - len(p) + 1) if text[i:i + len(p)] == p]


def edit(a, b):
    @lru_cache(None)
    def f(i, j):
        if i == 0 or j == 0:
            return i + j
        return min(f(i - 1, j) + 1, f(i, j - 1) + 1, f(i - 1, j - 1) + (a[i - 1] != b[j - 1]))
    return f(len(a), len(b))


def code_bits(text):
    """Optimal prefix-code length = sum of internal node weights (heapq, verification only)."""
    f = [text.count(c) for c in set(text)]
    if len(f) == 1:
        return f[0]
    heapq.heapify(f)
    total = 0
    while len(f) > 1:
        x = heapq.heappop(f) + heapq.heappop(f)
        total += x
        heapq.heappush(f, x)
    return total


def spanning(V, roads):
    """Cheapest connecting set by trying every subset of V - 1 roads."""
    best = None
    for s in combinations(roads, V - 1):
        comp = list(range(V))
        for _, u, v, _, _ in s:
            a, b = comp[u], comp[v]
            comp = [a if c == b else c for c in comp]
        if len(set(comp)) == 1:
            c = sum(r[4] for r in s)
            best = c if best is None else min(best, c)
    return best


def chain(dims):
    if len(dims) <= 2:
        return 0
    return min(chain(dims[:k] + dims[k + 1:]) + dims[k - 1] * dims[k] * dims[k + 1]
               for k in range(1, len(dims) - 1))


def drum(prices, L):
    return max((prices[j - 1] + drum(prices, L - j) for j in range(1, L + 1)), default=0)


def satisfiable(n, rules):
    return any(all(any((a[abs(x) - 1] == 1) == (x > 0) for x in r) for r in rules)
               for a in product((0, 1), repeat=n))


def subset(values, t):
    return any(sum(c) == t for k in range(len(values) + 1) for c in combinations(values, k))


def tour(pts):
    if len(pts) == 1:
        return 0
    def d(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])
    return min(sum(d(pts[p[i - 1]], pts[p[i]]) for i in range(len(p)))
               for q in permutations(range(1, len(pts))) for p in [(0,) + q])


def cover(n, edges):
    for k in range(n + 1):
        for s in combinations(range(n), k):
            if all(u in s or v in s for u, v in edges):
                return k


def closest(pts):
    return min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, i, j)
               for (i, a), (j, b) in combinations(enumerate(pts), 2))


def multiply(x, y):
    return str(int(x) * int(y))
