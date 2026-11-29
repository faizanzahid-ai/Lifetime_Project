"""Module H, hard planning questions: safety rules (3-SAT), rations (subset sum), tour (TSP), sensors (cover).

INFEASIBLE always means "proved impossible"; UNKNOWN means the search budget ran out.
"""
from ..core import INFEASIBLE, OK, UNKNOWN, InvalidInput, Result, require_int
from ..ordering import merge_sort

MITM_LIMIT = 40        # meet-in-the-middle up to here, sum table above
HELD_KARP_LIMIT = 12   # exact tour up to here, 2-opt above


# ---------------------------------------------------------------- safety rules (3-SAT)
def _check_rules(n, rules):
    require_int(n, "number of switches", 1)
    for r in rules:
        for x in r:
            if type(x) is not int or not 1 <= abs(x) <= n:
                raise InvalidInput(f"rule {r}: condition {x!r} is not a switch in 1..{n}")


def cdcl(n, rules, max_conflicts=200_000):
    """PRIMARY.  Conflict-driven clause learning: two watched literals, first-UIP learning, activities."""
    _check_rules(n, rules)

    def ix(x):
        return 2 * x if x > 0 else -2 * x + 1
    value = [0] * (n + 1)                       # +1 ON, -1 OFF, 0 free
    level, reason = [0] * (n + 1), [None] * (n + 1)
    act, phase = [0.0] * (n + 1), [-1] * (n + 1)
    trail, marks, head = [], [], 0
    watch = [[] for _ in range(2 * n + 2)]
    decisions = props = conflicts = 0
    inc = 1.0

    def stats():
        return {"decisions": decisions, "propagations": props, "conflicts": conflicts}

    def put(x, why):
        v = abs(x)
        value[v] = 1 if x > 0 else -1
        level[v] = len(marks)
        reason[v] = why
        trail.append(x)

    def lit(x):
        return value[x] if x > 0 else -value[-x]

    for r in rules:
        c = list(dict.fromkeys(r))
        if any(-x in c for x in c):
            continue                            # always true
        for x in c:
            act[abs(x)] += 1.0
        if len(c) == 1:
            if lit(c[0]) < 0:
                return Result(INFEASIBLE, None, {}, stats())
            if lit(c[0]) == 0:
                put(c[0], None)
        else:
            watch[ix(c[0])].append(c)
            watch[ix(c[1])].append(c)
    while True:
        # unit propagation
        confl = None
        while head < len(trail) and confl is None:
            x = -trail[head]
            head += 1
            ws = watch[ix(x)]
            keep = []
            for pos, c in enumerate(ws):
                if c[0] == x:
                    c[0], c[1] = c[1], c[0]
                first = c[0]
                if lit(first) > 0:
                    keep.append(c)
                    continue
                for k in range(2, len(c)):
                    if lit(c[k]) >= 0:
                        c[1], c[k] = c[k], c[1]
                        watch[ix(c[1])].append(c)
                        break
                else:
                    keep.append(c)
                    if lit(first) < 0:
                        confl = c
                        keep += ws[pos + 1:]
                        break
                    props += 1
                    put(first, c)
            watch[ix(x)] = keep
        if confl is not None:
            conflicts += 1
            if not marks:
                return Result(INFEASIBLE, None, {}, stats())
            if conflicts > max_conflicts:
                return Result(UNKNOWN, None, {}, stats())
            # first unique implication point
            seen, learnt, open_, idx, p, c = set(), [], 0, len(trail) - 1, None, confl
            while True:
                for q in c:
                    v = abs(q)
                    if q != p and v not in seen and level[v] > 0:
                        seen.add(v)
                        act[v] += inc
                        if level[v] == len(marks):
                            open_ += 1
                        else:
                            learnt.append(q)
                while abs(trail[idx]) not in seen:
                    idx -= 1
                p = trail[idx]
                idx -= 1
                open_ -= 1
                if open_ == 0:
                    break
                c = reason[abs(p)]
            learnt.insert(0, -p)
            back = 0
            if len(learnt) > 1:
                k = max(range(1, len(learnt)), key=lambda i: level[abs(learnt[i])])
                learnt[1], learnt[k] = learnt[k], learnt[1]
                back = level[abs(learnt[1])]
            cut = marks[back]
            for x in trail[cut:]:
                v = abs(x)
                phase[v] = value[v]
                value[v] = 0
                reason[v] = None
            del trail[cut:]
            del marks[back:]
            head = len(trail)
            if len(learnt) > 1:
                watch[ix(learnt[0])].append(learnt)
                watch[ix(learnt[1])].append(learnt)
            put(learnt[0], learnt)
            inc *= 1.05
            if inc > 1e100:
                act = [a * 1e-100 for a in act]
                inc *= 1e-100
            continue
        # decision: most active free switch, tie by smaller number
        pick, top = 0, -1.0
        for v in range(1, n + 1):
            if value[v] == 0 and act[v] > top:
                pick, top = v, act[v]
        if not pick:
            return Result(OK, True, {"assignment": [1 if value[v] > 0 else 0 for v in range(1, n + 1)]}, stats())
        decisions += 1
        marks.append(len(trail))
        put(pick * phase[pick], None)


def sat_bruteforce(n, rules):
    """BASELINE.  Try all 2^n assignments in counting order."""
    _check_rules(n, rules)
    tried = checks = 0
    for mask in range(1 << n):
        tried += 1
        for r in rules:
            checks += 1
            for x in r:
                if (mask >> (abs(x) - 1) & 1) == (x > 0):
                    break
            else:
                break
        else:
            return Result(OK, True, {"assignment": [mask >> i & 1 for i in range(n)]},
                          {"assignments": tried, "rule_checks": checks})
    return Result(INFEASIBLE, None, {}, {"assignments": tried, "rule_checks": checks})


# ---------------------------------------------------------------- rations (subset sum)
def _check_rations(values, target):
    require_int(target, "target", 0)
    for v in values:
        require_int(v, "ration", 1)


def _sorted_sums(values):
    """All subset sums with their masks, ascending, by repeated merging, O(2^n)."""
    sums, masks = [0], [0]
    for b, v in enumerate(values):
        s, m, i, j, n = [], [], 0, 0, len(sums)
        while j < n:                            # sums[i] <= sums[i] + v, so list 2 always ends last
            if i < n and sums[i] <= sums[j] + v:
                s.append(sums[i])
                m.append(masks[i])
                i += 1
            else:
                s.append(sums[j] + v)
                m.append(masks[j] | 1 << b)
                j += 1
        sums, masks = s, m
    return sums, masks


def subset_mitm(values, target):
    """PRIMARY of the proposal.  Meet in the middle, O(2^(n/2)) time and memory."""
    _check_rations(values, target)
    n = len(values)
    h = n // 2
    A, ma = _sorted_sums(values[:h])
    B, mb = _sorted_sums(values[h:])
    prep = {"sums": len(A) + len(B)}
    i, j, steps = 0, len(B) - 1, 0
    while i < len(A) and j >= 0:
        steps += 1
        s = A[i] + B[j]
        if s == target:
            mask = ma[i] | mb[j] << h
            return Result(OK, target, {"items": [k for k in range(n) if mask >> k & 1]}, {"steps": steps}, prep)
        if s < target:
            i += 1
        else:
            j -= 1
    return Result(INFEASIBLE, None, {}, {"steps": steps}, prep)


def subset_dp(values, target):
    """PRIMARY for large n.  Reachable-sum table, O(nT) time, O(T) memory."""
    _check_rations(values, target)
    first = [-1] * (target + 1)                 # item that first reached the sum
    reach, cells = [0], 0
    seen = bytearray(target + 1)
    seen[0] = 1
    for i, v in enumerate(values):
        new = []
        for s in reach:
            cells += 1
            t = s + v
            if t <= target and not seen[t]:
                seen[t] = 1
                first[t] = i
                new.append(t)
        reach += new
        if seen[target]:
            break
    if not seen[target]:
        return Result(INFEASIBLE, None, {}, {"cells": cells})
    items, t = [], target
    while t:
        items.append(first[t])
        t -= values[first[t]]
    items.reverse()
    return Result(OK, target, {"items": items}, {"cells": cells})


def subset_bruteforce(values, target):
    """BASELINE.  All 2^n subsets in Gray-code order (one add or subtract per subset)."""
    _check_rations(values, target)
    n, s, mask, tried = len(values), 0, 0, 1
    if target == 0:
        return Result(OK, 0, {"items": []}, {"subsets": 1})
    for g in range(1, 1 << n):
        b = (g & -g).bit_length() - 1
        mask ^= 1 << b
        s += values[b] if mask >> b & 1 else -values[b]
        tried += 1
        if s == target:
            return Result(OK, target, {"items": [k for k in range(n) if mask >> k & 1]}, {"subsets": tried})
    return Result(INFEASIBLE, None, {}, {"subsets": tried})


def solve_rations(values, target):
    return (subset_mitm if len(values) <= MITM_LIMIT else subset_dp)(values, target)


# ---------------------------------------------------------------- tour (Manhattan TSP)
def _check_sites(sites):
    if not sites:
        raise InvalidInput("a tour needs at least one site")


def _dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def tour_length(sites, tour):
    return sum(_dist(sites[tour[i - 1]], sites[tour[i]]) for i in range(len(tour)))


def held_karp(sites):
    """PRIMARY for small n.  Held-Karp DP, O(n^2 2^n) time, O(n 2^n) memory, exact."""
    _check_sites(sites)
    n = len(sites)
    if n == 1:
        return Result(OK, 0, {"tour": [0], "exact": True}, {"states": 0})
    D = [[_dist(a, b) for b in sites] for a in sites]
    m, INF = n - 1, float("inf")
    size = 1 << m
    dp = [[INF] * m for _ in range(size)]
    par = [bytearray(m) for _ in range(size)]
    for j in range(m):
        dp[1 << j][j] = D[0][j + 1]
    trans = 0
    for mask in range(1, size):
        row = dp[mask]
        for j in range(m):
            base = row[j]
            if base == INF:
                continue
            Dj = D[j + 1]
            for k in range(m):
                if not mask >> k & 1:
                    trans += 1
                    c, nxt = base + Dj[k + 1], mask | 1 << k
                    if c < dp[nxt][k]:
                        dp[nxt][k] = c
                        par[nxt][k] = j
    last = dp[size - 1]
    best, j = min((last[j] + D[j + 1][0], j) for j in range(m))
    tour, mask = [], size - 1
    for _ in range(m):
        tour.append(j + 1)
        j, mask = par[mask][j], mask & ~(1 << j)
    tour.append(0)
    tour.reverse()
    return Result(OK, best, {"tour": tour, "exact": True}, {"transitions": trans})


def nearest_neighbour(sites):
    """BASELINE.  Always drive to the nearest unvisited site (tie: smaller number), O(n^2)."""
    _check_sites(sites)
    left, tour, checks = list(range(1, len(sites))), [0], 0
    while left:
        cur = sites[tour[-1]]
        checks += len(left)
        nxt = min(left, key=lambda j: (_dist(cur, sites[j]), j))
        left.remove(nxt)
        tour.append(nxt)
    return Result(OK, tour_length(sites, tour), {"tour": tour, "exact": False}, {"distances": checks})


def two_opt(sites):
    """PRIMARY for large n.  Nearest neighbour, then first-improvement 2-opt to a local optimum."""
    start = nearest_neighbour(sites)
    t, n, checks, flips = start.data["tour"], len(sites), 0, 0
    P = sites
    improved = True
    while improved:
        improved = False
        for i in range(n - 2):
            ax, ay = P[t[i]]
            bx, by = P[t[i + 1]]
            dab = abs(ax - bx) + abs(ay - by)
            j = i + 2
            while j < n:
                if i == 0 and j == n - 1:
                    break
                checks += 1
                cx, cy = P[t[j]]
                dx, dy = P[t[j + 1 if j + 1 < n else 0]]
                if (abs(ax - cx) + abs(ay - cy) + abs(bx - dx) + abs(by - dy)
                        < dab + abs(cx - dx) + abs(cy - dy)):
                    t[i + 1:j + 1] = t[i + 1:j + 1][::-1]
                    flips += 1
                    improved = True
                    bx, by = P[t[i + 1]]
                    dab = abs(ax - bx) + abs(ay - by)
                j += 1
    return Result(OK, tour_length(sites, t), {"tour": t, "exact": False},
                  {"exchange_checks": checks, "flips": flips}, start.ops)


def tour_bruteforce(sites):
    """BASELINE (exact).  All (n-1)! orders by swapping in place."""
    _check_sites(sites)
    n = len(sites)
    D = [[_dist(a, b) for b in sites] for a in sites]
    p = list(range(1, n))
    best, best_t, tours = float("inf"), None, 0

    def go(k, length):
        nonlocal best, best_t, tours
        if k == n - 1:
            tours += 1
            total = length + D[p[-1] if p else 0][0]
            if total < best:
                best, best_t = total, [0] + p
            return
        prev = p[k - 1] if k else 0
        for i in range(k, n - 1):
            p[k], p[i] = p[i], p[k]
            go(k + 1, length + D[prev][p[k]])
            p[k], p[i] = p[i], p[k]
    go(0, 0)
    return Result(OK, best, {"tour": best_t, "exact": True}, {"tours": tours})


def solve_tour(sites):
    return (held_karp if len(sites) <= HELD_KARP_LIMIT else two_opt)(sites)


# ---------------------------------------------------------------- sensors (vertex cover)
def _adjacency(n, edges):
    adj = [set() for _ in range(n)]
    for u, v in edges:
        if not (0 <= u < n and 0 <= v < n) or u == v:
            raise InvalidInput(f"sensor edge ({u}, {v}) is not two different nodes in 0..{n - 1}")
        adj[u].add(v)
        adj[v].add(u)
    return adj


def cover_fpt(n, edges, k, max_nodes=2_000_000):
    """PRIMARY.  Bounded search tree: degree-1 rule, high-degree rule, branch on the largest degree."""
    require_int(k, "k", 0)
    adj = _adjacency(n, edges)
    m_left = sum(len(a) for a in adj) // 2
    nodes, chosen = 0, []

    def take(v):
        nonlocal m_left
        nb = adj[v]
        for u in nb:
            adj[u].discard(v)
        m_left -= len(nb)
        adj[v] = set()
        chosen.append(v)
        return v, nb

    def undo(log):
        nonlocal m_left
        while log:
            v, nb = log.pop()
            adj[v] = nb
            for u in nb:
                adj[u].add(v)
            m_left += len(nb)
            chosen.pop()

    def go():
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes:
            return None
        log = []
        while True:
            room = k - len(chosen)
            if m_left == 0:
                return True
            if room <= 0:
                break
            top, big, leaf = 0, -1, -1
            for v in range(n):
                d = len(adj[v])
                if d > top:
                    top, big = d, v
                if d == 1 and leaf < 0:
                    leaf = v
            if m_left > room * top:
                break                           # even the best nodes cannot touch every edge
            if leaf >= 0:
                log.append(take(next(iter(adj[leaf]))))
            elif top > room:
                log.append(take(big))           # must be in every cover of this size
            else:
                step = [take(big)]
                r = go()
                if r is not False:
                    return r
                undo(step)
                nb = sorted(adj[big])
                if len(nb) > room:
                    break
                for u in nb:
                    step.append(take(u))
                r = go()
                if r is not False:
                    return r
                undo(step)
                break
        undo(log)
        return False

    r = go()
    ops = {"search_nodes": nodes}
    if r is None:
        return Result(UNKNOWN, None, {}, ops)
    if r is False:
        return Result(INFEASIBLE, None, {}, ops)
    return Result(OK, len(chosen), {"nodes": sorted(chosen)}, ops)


def cover_minimum(n, edges, k_max=None, max_nodes=2_000_000):
    """Smallest k for which cover_fpt succeeds (used for the tier-S claim cover_min)."""
    total = 0
    for k in range((n if k_max is None else k_max) + 1):
        r = cover_fpt(n, edges, k, max_nodes)
        total += r.ops["search_nodes"]
        if r.status != INFEASIBLE:
            r.ops = {"search_nodes": total}
            return r
    return Result(INFEASIBLE, None, {}, {"search_nodes": total})


def cover_bruteforce(n, edges, k):
    """BASELINE.  Every set of k nodes in lexicographic order."""
    require_int(k, "k", 0)
    _adjacency(n, edges)
    k = min(k, n)
    masks = [(1 << u) | (1 << v) for u, v in edges]
    c, tried, checks = list(range(k)), 0, 0
    while True:
        tried += 1
        s = 0
        for v in c:
            s |= 1 << v
        for m in masks:
            checks += 1
            if not s & m:
                break
        else:
            return Result(OK, k, {"nodes": c}, {"subsets": tried, "edge_checks": checks})
        i = k - 1
        while i >= 0 and c[i] == n - k + i:
            i -= 1
        if i < 0:
            return Result(INFEASIBLE, None, {}, {"subsets": tried, "edge_checks": checks})
        c[i] += 1
        for j in range(i + 1, k):
            c[j] = c[j - 1] + 1


def cover_matching(n, edges):
    """RULE OF THUMB.  Both ends of a maximal matching: at most twice the minimum."""
    _adjacency(n, edges)
    used = [False] * n
    for u, v in edges:
        if not used[u] and not used[v]:
            used[u] = used[v] = True
    nodes = [v for v in range(n) if used[v]]
    return Result(OK, len(nodes), {"nodes": nodes}, {"edges": len(edges)})
