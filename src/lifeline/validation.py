"""Validation layer.

validate_case(case)  input checks: a list of problems, empty when the case may be used.
check_*(...)         output invariants (Section 7.2): a list of broken rules, empty when the answer is valid.

The output checks recompute everything from the raw input and never call the algorithm that produced
the answer.
"""
from .modules.e_radio import apply_script

ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
PENALTIES = {0, 1, 2, 4, 6}


def validate_case(c):
    bad = []

    def need(ok, msg):
        if not ok and len(bad) < 20:
            bad.append(msg)
    need(c.tier in "SMLX" and len(c.tier) == 1, f"unknown tier {c.tier!r}")
    need(c.crates, "no crates")
    for r in c.crates:
        need(0 <= r[1] <= 4, f"crate {r[0]}: category {r[1]}")
        need(1 <= r[2] <= 20, f"crate {r[0]}: weight {r[2]}")
        need(10 <= r[3] <= 100, f"crate {r[0]}: value {r[3]}")
        need(0 <= r[4] <= 999, f"crate {r[0]}: expiry {r[4]}")
        need(10_000_000 <= r[5] <= 99_999_999, f"crate {r[0]}: serial {r[5]}")
    need(len({r[5] for r in c.crates}) == len(c.crates), "serials are not distinct")
    total = sum(r[2] for r in c.crates)
    need(c.capacity >= 1 and 10 * c.capacity >= total and 10 * c.capacity <= 7 * total,
         f"capacity {c.capacity} is not 10% to 70% of {total}")
    V = c.V
    need(V >= 1, "no locations")
    for loc, typ, pen in c.locations:
        need(typ in ("D", "S", "H", "J"), f"location {loc}: type {typ!r}")
        need(pen in PENALTIES, f"location {loc}: penalty {pen}")
    if V:
        need(c.locations[0][1:] == ("D", 0), "location 0 is not the HQ (type D, penalty 0)")
    pairs, adj = set(), [[] for _ in range(V)]
    for no, u, v, m, cable in c.roads:
        if not (0 <= u < v < V):
            need(False, f"road {no}: ends {u}, {v}")
            continue
        need((u, v) not in pairs, f"road {no}: repeated pair {u}-{v}")
        need(1 <= m <= 60, f"road {no}: minutes {m}")
        need(1 <= cable <= 100, f"road {no}: cable {cable}")
        pairs.add((u, v))
        adj[u].append(v)
        adj[v].append(u)
    if V:
        seen, stack = {0}, [0]
        while stack:
            for v in adj[stack.pop()]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        need(len(seen) == V, f"network not connected: {V - len(seen)} locations unreachable before closures")
    need(len(set(c.targets)) == 3, "targets are not distinct")
    for t in c.targets:
        need(0 < t < V and c.locations[t][1] in "SH", f"target {t} is not a shelter or hospital")
    need(c.waves, "no closure waves")
    used = set()
    for i, w in enumerate(c.waves):
        need(1 <= len(w) <= max(1, len(c.roads) // 4), f"wave {i}: {len(w)} roads")
        need(not used & w, f"wave {i} shares a road with an earlier wave")
        need(all(0 <= r < len(c.roads) for r in w), f"wave {i} closes an unknown road")
        used |= w
    need(c.log and set(c.log) <= ALPHABET, "radio log empty or outside the 38-symbol alphabet")
    need([len(p) for p, _ in c.patterns] == [2, 4, 8, 12, 20, 40], "pattern lengths are not 2, 4, 8, 12, 20, 40")
    need(all(set(r) <= ALPHABET and r for r in c.reports), "reports empty or outside the alphabet")
    for w in c.windows:
        need(0 <= w[1] < w[2] <= 1440 and 5 <= w[2] - w[1] <= 480, f"window {w[0]}: [{w[1]}, {w[2]}]")
        need(1 <= w[3] <= 100, f"window {w[0]}: value {w[3]}")
    last = 0
    for a in c.incidents:
        need(a[1] >= last, f"alarm {a[0]}: tick decreases")
        need(1 <= a[2] <= 10, f"alarm {a[0]}: priority {a[2]}")
        last = a[1]
    need(len(set(c.sites)) == len(c.sites), "two sites are equal")
    need(all(0 <= x <= 999 and 0 <= y <= 999 for x, y in c.sites), "site outside 0..999")
    need(sorted(c.tour) == list(range(len(c.sites))), "planted tour is not a permutation of the sites")
    need(len(c.dims) >= 2 and all(2 <= d <= 100 for d in c.dims), "pipeline dimensions")
    need(c.prices and all(1 <= p <= 500 for p in c.prices), "drum prices")
    n, k = c.meta["sensor_nodes"], c.meta["sensor_k"]
    for u, v in c.sensor_edges:
        need(0 <= u < v < n, f"sensor edge ({u}, {v})")
    need(len(set(c.sensor_edges)) == len(c.sensor_edges), "repeated sensor edge")
    need(2 <= k <= n / 2, f"sensor_k = {k}")
    sv = c.meta["safety_vars"]
    for r in c.rules:
        need(len({abs(x) for x in r}) == 3 and all(1 <= abs(x) <= sv for x in r), f"safety rule {r}")
    need(all(1 <= v <= 1000 for v in c.rations), "ration value outside 1..1000")
    need(c.meta["rations_target"] > 0, "rations_target is not positive")
    return bad


# ------------------------------------------------------------------ output invariants

def check_load(crates, capacity, res):
    info, bad = {c[0]: c for c in crates}, []
    ids = res.data["crate_ids"]
    if len(set(ids)) != len(ids):
        bad.append("a crate is loaded twice")
    if any(i not in info for i in ids):
        return bad + ["an unknown crate is loaded"]
    weight, value = sum(info[i][2] for i in ids), sum(info[i][3] for i in ids)
    if weight > capacity:
        bad.append(f"load weighs {weight}, capacity is {capacity}")
    if value != res.value:
        bad.append(f"reported value {res.value}, actual {value}")
    return bad


def check_route(roads, penalty, blocked, source, target, res):
    path = res.data["path"]
    if path is None:
        return []
    cost = {}
    for no, u, v, m, _ in roads:
        if no not in blocked:
            cost[u, v] = m + penalty[v]
            cost[v, u] = m + penalty[u]
    bad = []
    if path[0] != source or path[-1] != target:
        bad.append("route does not join source and target")
    if len(set(path)) != len(path):
        bad.append("route repeats a location")
    steps = list(zip(path, path[1:]))
    if any(s not in cost for s in steps):
        return bad + ["route uses a closed or missing road"]
    total = sum(cost[s] for s in steps)
    if total != res.value:
        bad.append(f"reported cost {res.value}, actual {total}")
    return bad


def check_windows(windows, res, objective):
    info, bad = {w[0]: w for w in windows}, []
    ids = res.data["window_ids"]
    if len(set(ids)) != len(ids) or any(i not in info for i in ids):
        return ["unknown or repeated window"]
    ws = sorted((info[i] for i in ids), key=lambda w: (w[1], w[2]))
    for a, b in zip(ws, ws[1:]):
        if b[1] < a[2]:
            bad.append(f"windows {a[0]} and {b[0]} overlap")
    actual = len(ws) if objective == "count" else sum(w[3] for w in ws)
    if actual != res.value:
        bad.append(f"reported {res.value}, actual {actual}")
    return bad


def check_queue(alarms, res):
    """Replay: every release must be the most urgent alarm present, one per tick, no needless idling."""
    info, bad = {a[0]: a for a in alarms}, []
    order = res.data["order"]
    if sorted(i for _, i in order) != sorted(info):
        return ["releases are not exactly the alarms"]
    waiting, nxt, clock = {p: [] for p in range(1, 11)}, 0, 0
    heads = dict.fromkeys(waiting, 0)
    count = 0
    for t, i in order:
        if count == 0 and nxt < len(alarms):
            clock = max(clock, alarms[nxt][1])
        if t != clock:
            bad.append(f"alarm {i} released at tick {t}, expected {clock}")
            break
        while nxt < len(alarms) and alarms[nxt][1] <= t:
            waiting[alarms[nxt][2]].append(alarms[nxt][0])
            nxt += 1
            count += 1
        p = max((q for q in waiting if heads[q] < len(waiting[q])), default=None)
        if p is None or waiting[p][heads[p]] != i:
            bad.append(f"tick {t}: alarm {i} is not the most urgent alarm present")
            break
        heads[p] += 1
        count -= 1
        clock = t + 1
    return bad


def check_search(text, pattern, res):
    pos = res.data["positions"]
    bad = []
    if any(b <= a for a, b in zip(pos, pos[1:])):
        bad.append("positions are not strictly increasing")
    if any(text[p:p + len(pattern)] != pattern for p in pos):
        bad.append("a reported position is not an occurrence")
    count, at = 0, text.find(pattern)           # library search, used for verification only
    while at >= 0:
        count += 1
        at = text.find(pattern, at + 1)
    if count != len(pos):
        bad.append(f"{len(pos)} positions reported, {count} exist")
    return bad


def check_edit(a, b, res):
    script = res.data["script"]
    if len(script) != res.value:
        return ["script length differs from the distance"]
    try:
        return [] if apply_script(a, script) == b else ["script does not produce report_b"]
    except ValueError as e:
        return [str(e)]


def check_code(text, res):
    codes, bad = res.data["codes"], []
    if set(text) - set(codes):
        bad.append("a symbol has no code")
        return bad
    words = sorted(codes.values())
    if any(not w or b.startswith(w) for w, b in zip(words, words[1:])) or "" in words:
        bad.append("code is not prefix-free")
    bits = sum(text.count(s) * len(w) for s, w in codes.items())
    if bits != res.value:
        bad.append(f"reported {res.value} bits, actual {bits}")
    return bad


def check_cable(V, roads, blocked, source, res):
    by_no = {r[0]: r for r in roads if r[0] not in blocked}
    ids = res.data["road_nos"]
    if len(set(ids)) != len(ids) or any(i not in by_no for i in ids):
        return ["layout uses a closed, unknown or repeated road"]

    def reach(rs):
        adj = {}
        for _, u, v, _, _ in rs:
            adj.setdefault(u, []).append(v)
            adj.setdefault(v, []).append(u)
        seen, st = {source}, [source]
        while st:
            for v in adj.get(st.pop(), ()):
                if v not in seen:
                    seen.add(v)
                    st.append(v)
        return seen
    need, bad = reach(by_no.values()), []
    if reach([by_no[i] for i in ids]) != need:
        bad.append("layout does not connect every reachable location")
    if len(ids) != len(need) - 1:
        bad.append("layout is not a tree")
    cost = sum(by_no[i][4] for i in ids)
    if cost != res.value:
        bad.append(f"reported cost {res.value}, actual {cost}")
    return bad


def check_chain(dims, res):
    split = {(i, j): k for i, k, j in res.data["splits"]}
    n, total, stack, used = len(dims) - 1, 0, [(1, len(dims) - 1)], 0
    while stack:
        i, j = stack.pop()
        if i == j:
            continue
        k = split.get((i, j))
        if k is None or not i <= k < j:
            return [f"no valid split for stages {i}..{j}"]
        used += 1
        total += dims[i - 1] * dims[k] * dims[j]
        stack += [(i, k), (k + 1, j)]
    bad = []
    if used != n - 1 or len(res.data["splits"]) != n - 1:
        bad.append("wrong number of multiplications")
    if total != res.value:
        bad.append(f"reported {res.value} multiplications, actual {total}")
    return bad


def check_drum(prices, L, res):
    p, bad = res.data["pieces"], []
    if any(not 1 <= x <= len(prices) for x in p) or sum(p) != L:
        return ["pieces do not add up to the drum length"]
    if sum(prices[x - 1] for x in p) != res.value:
        bad.append("reported price is wrong")
    return bad


def check_assignment(n, rules, res):
    if res.status != "OK":
        return []
    a = res.data["assignment"]
    if len(a) != n:
        return ["wrong number of switches"]
    return [f"rule {r} does not hold" for r in rules
            if not any((a[abs(x) - 1] == 1) == (x > 0) for x in r)][:3]


def check_rations(values, target, res):
    if res.status != "OK":
        return []
    it = res.data["items"]
    if len(set(it)) != len(it) or any(not 0 <= i < len(values) for i in it):
        return ["unknown or repeated ration"]
    s = sum(values[i] for i in it)
    return [] if s == target else [f"selection sums to {s}, target is {target}"]


def check_tour(sites, res):
    t = res.data["tour"]
    if sorted(t) != list(range(len(sites))):
        return ["tour does not visit every site exactly once"]
    d = sum(abs(sites[t[i - 1]][0] - sites[t[i]][0]) + abs(sites[t[i - 1]][1] - sites[t[i]][1])
            for i in range(len(t)))
    return [] if d == res.value else [f"reported length {res.value}, actual {d}"]


def check_cover(edges, k, res):
    if res.status != "OK":
        return []
    s, bad = set(res.data["nodes"]), []
    if k is not None and len(s) > k:
        bad.append(f"{len(s)} nodes used, at most {k} allowed")
    if any(u not in s and v not in s for u, v in edges):
        bad.append("an edge is not touched")
    return bad


def check_pair(sites, res):
    i, j = res.data["pair"]
    if not 0 <= i < j < len(sites):
        return ["pair is not two sites in ascending order"]
    d = (sites[i][0] - sites[j][0]) ** 2 + (sites[i][1] - sites[j][1]) ** 2
    return [] if d == res.value else [f"reported distance {res.value}, actual {d}"]


def check_product(x, y, res):
    """Casting out 9, 11, 101 and a 31-bit prime (digit by digit, no big multiplication)."""
    def mod(s, m):
        r = 0
        for ch in s:
            r = (r * 10 + ord(ch) - 48) % m
        return r
    for m in (9, 11, 101, 2_147_483_647):
        if mod(x, m) * mod(y, m) % m != mod(res.value, m):
            return [f"product is wrong modulo {m}"]
    return []
