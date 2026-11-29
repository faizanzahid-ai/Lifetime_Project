"""Unit tests: every module against hand-checked examples, boundaries, random references and bad input."""
import random

import pytest
import reference as ref

from lifeline import ordering, validation as chk
from lifeline.core import INFEASIBLE, OK, UNKNOWN, InvalidInput
from lifeline.heap import MinHeap
from lifeline.modules import (a_inventory as A, b_routes as B, c_windows as C, d_queue as D, e_radio as E,
                              f_cable as F, g_chains as G, h_hard as H, i_sites as I)

SEED = 39


def crate(i, w, v):
    return (i, 0, w, v, 0, 10_000_000 + i)


def rand_crates(r, n):
    return [crate(i + 1, r.randint(1, 20), r.randint(10, 100)) for i in range(n)]


def rand_net(r, V):
    pairs = [(r.randrange(v), v) for v in range(1, V)]
    for _ in range(V):
        u, v = sorted(r.sample(range(V), 2)) if V > 1 else (0, 0)
        if u != v and (u, v) not in pairs:
            pairs.append((u, v))
    return [(i, u, v, r.randint(1, 9), r.randint(1, 9)) for i, (u, v) in enumerate(pairs)]


# ------------------------------------------------------------------ ordering and heap
@pytest.mark.parametrize("sort", [ordering.merge_sort, ordering.quicksort_first_pivot])
@pytest.mark.parametrize("n", [0, 1, 2, 3, 17, 100])
def test_sorts_match_library(sort, n):
    r = random.Random(SEED + n)
    data = [r.randint(0, 20) for _ in range(n)]
    assert sort(data, lambda a, b: a < b)[0] == sorted(data)


def test_merge_sort_is_stable():
    data = [(1, "a"), (0, "b"), (1, "c"), (0, "d")]
    assert ordering.merge_sort(data, lambda a, b: a[0] < b[0])[0] == [(0, "b"), (0, "d"), (1, "a"), (1, "c")]


def test_quicksort_sorted_input_is_quadratic():
    assert ordering.quicksort_first_pivot(list(range(100)), lambda a, b: a < b)[1]["comparisons"] == 4950


def test_ratio_order_is_exact_and_breaks_ties_by_id():
    got = ordering.merge_sort([crate(3, 2, 20), crate(1, 1, 10), crate(2, 3, 31)], ordering.by_ratio)[0]
    assert [c[0] for c in got] == [2, 1, 3]


@pytest.mark.parametrize("key,field,sign", [("value", 3, -1), ("weight", 2, 1), ("expiry", 4, 1), ("serial", 5, 1)])
def test_named_orders(key, field, sign):
    r = random.Random(SEED)
    cs = [(i, 0, r.randint(1, 5), r.randint(10, 14), r.randint(0, 5), r.randint(1, 9)) for i in range(1, 60)]
    assert ordering.merge_sort(cs, ordering.CRATE_ORDERS[key])[0] == sorted(cs, key=lambda c: (sign * c[field], c[0]))


def test_heap_sorts_and_empty_pop_is_explicit():
    r, h = random.Random(SEED), MinHeap()
    data = [r.randint(0, 50) for _ in range(200)]
    for x in data:
        h.push(x)
    assert [h.pop() for _ in data] == sorted(data)
    with pytest.raises(IndexError):
        h.pop()


# ------------------------------------------------------------------ A
def test_knapsack_hand_example():
    cs = [crate(1, 10, 60), crate(2, 20, 100), crate(3, 30, 120)]
    r = A.knapsack_dp(cs, 50)
    assert (r.value, r.data["crate_ids"]) == (220, [2, 3])
    assert A.greedy_ratio(cs, 50).value == 160


@pytest.mark.parametrize("t", range(25))
def test_knapsack_random(t):
    r = random.Random(SEED + t)
    cs = rand_crates(r, r.randint(1, 11))
    cap = r.randint(0, 80)
    best = ref.knapsack(cs, cap)
    dp, gr = A.knapsack_dp(cs, cap), A.greedy_ratio(cs, cap)
    assert dp.value == best and gr.value <= best
    assert not chk.check_load(cs, cap, dp) and not chk.check_load(cs, cap, gr)


@pytest.mark.parametrize("cs,cap,want", [([], 5, 0), ([crate(1, 5, 10)], 0, 0), ([crate(1, 5, 10)], 5, 10),
                                         ([crate(1, 5, 10)], 4, 0), ([crate(1, 5, 10)], 10 ** 9, 10)])
def test_knapsack_boundaries(cs, cap, want):
    assert A.knapsack_dp(cs, cap).value == A.greedy_ratio(cs, cap).value == want


@pytest.mark.parametrize("cs,cap", [([crate(1, 0, 5)], 5), ([crate(1, -1, 5)], 5), ([crate(1, 1, -5)], 5),
                                    ([crate(1, 1.5, 5)], 5), ([crate(1, 1, 5)], -1), ([crate(1, 1, 5)], "9"),
                                    ([crate(1, 1, 5), crate(1, 2, 5)], 5)])
@pytest.mark.parametrize("algo", [A.knapsack_dp, A.greedy_ratio])
def test_knapsack_malformed(algo, cs, cap):
    with pytest.raises(InvalidInput):
        algo(cs, cap)


# ------------------------------------------------------------------ B
def test_route_costs_are_directed():
    adj = B.build_adj(2, [(0, 0, 1, 10, 1)])
    assert B.dijkstra(adj, [0, 6], 0, 1).value == 16
    assert B.dijkstra(adj, [0, 6], 1, 0).value == 10


@pytest.mark.parametrize("t", range(30))
def test_routes_random(t):
    r = random.Random(SEED + t)
    V = r.randint(2, 10)
    roads, pen = rand_net(r, V), [0] + [r.choice((0, 1, 2, 4, 6)) for _ in range(V - 1)]
    blocked = {x[0] for x in roads if r.random() < 0.3}
    s, t2 = 0, r.randrange(V)
    want = ref.shortest(V, roads, pen, blocked, s, t2)
    adj = B.build_adj(V, roads, blocked)
    for algo in (B.dijkstra, B.bellman_ford):
        res = algo(adj, pen, s, t2)
        assert res.value == want and (res.status == OK) == (want is not None)
        assert not chk.check_route(roads, pen, blocked, s, t2, res)
    b = B.bfs(adj, pen, s, t2)
    assert (b.status == OK) == (want is not None)
    if want is not None:
        assert b.value >= want and not chk.check_route(roads, pen, blocked, s, t2, b)
    assert sorted(b.data["reachable"]) == [v for v in range(V) if ref.shortest(V, roads, pen, blocked, s, v) is not None]


def test_route_unreachable_and_self():
    adj = B.build_adj(3, [(0, 0, 1, 1, 1), (1, 1, 2, 1, 1)], {1})
    for algo in (B.dijkstra, B.bellman_ford, B.bfs):
        r = algo(adj, [0, 0, 0], 0, 2)
        assert r.status == INFEASIBLE and r.data["path"] is None and r.value is None
        assert algo(adj, [0, 0, 0], 0, 0).value == 0


def test_bfs_visits_neighbours_in_ascending_id():
    adj = B.build_adj(4, [(0, 0, 2, 1, 1), (1, 0, 1, 50, 1), (2, 2, 3, 1, 1), (3, 1, 3, 50, 1)])
    assert B.bfs(adj, [0] * 4, 0, 3).data["path"] == [0, 1, 3]
    assert B.dijkstra(adj, [0] * 4, 0, 3).data["path"] == [0, 2, 3]


def test_dijkstra_tie_uses_smaller_predecessor():
    adj = B.build_adj(4, [(0, 0, 1, 2, 1), (1, 0, 2, 1, 1), (2, 1, 3, 1, 1), (3, 2, 3, 2, 1)])
    assert B.dijkstra(adj, [0] * 4, 0, 3).data["path"] == [0, 1, 3]


@pytest.mark.parametrize("fn", [
    lambda: B.build_adj(2, [(0, 0, 5, 1, 1)]), lambda: B.build_adj(2, [(0, 1, 1, 1, 1)]),
    lambda: B.build_adj(2, [(0, 0, 1, -1, 1)]),
    lambda: B.dijkstra(B.build_adj(2, [(0, 0, 1, 1, 1)]), [0, -1], 0, 1),
    lambda: B.dijkstra(B.build_adj(2, [(0, 0, 1, 1, 1)]), [0], 0, 1),
    lambda: B.dijkstra(B.build_adj(2, [(0, 0, 1, 1, 1)]), [0, 0], 0, 7),
    lambda: B.bfs(B.build_adj(2, [(0, 0, 1, 1, 1)]), [0, 0], -1, 1)])
def test_route_malformed(fn):
    with pytest.raises(InvalidInput):
        fn()


# ------------------------------------------------------------------ C
def test_windows_touching_are_compatible():
    ws = [(1, 0, 10, 5), (2, 10, 20, 5), (3, 9, 11, 9)]
    assert C.weighted_dp(ws).value == 10
    assert C.earliest_finish(ws).data["window_ids"] == [1, 2]


@pytest.mark.parametrize("t", range(25))
def test_windows_random(t):
    r = random.Random(SEED + t)
    ws = []
    for i in range(r.randint(0, 9)):
        s = r.randint(0, 30)
        ws.append((i + 1, s, s + r.randint(1, 12), r.randint(1, 20)))
    cnt, val = ref.windows(ws)
    a, b, c, d = C.earliest_finish(ws), C.weighted_dp(ws), C.exhaustive(ws), C.greedy_value(ws)
    assert a.value == cnt and b.value == c.value == val and d.value <= val
    assert not chk.check_windows(ws, a, "count")
    for x in (b, c, d):
        assert not chk.check_windows(ws, x, "value")


def test_earliest_finish_tie_is_by_id():
    assert C.earliest_finish([(2, 0, 5, 1), (1, 1, 5, 1)]).data["window_ids"] == [1]


@pytest.mark.parametrize("ws", [[(1, 5, 5, 1)], [(1, 9, 5, 1)], [(1, -1, 5, 1)], [(1, 0, 5, -1)],
                                [(1, 0, 5, 1), (1, 5, 9, 1)]])
@pytest.mark.parametrize("algo", [C.earliest_finish, C.weighted_dp, C.greedy_value, C.exhaustive])
def test_windows_malformed(algo, ws):
    with pytest.raises(InvalidInput):
        algo(ws)


# ------------------------------------------------------------------ D
@pytest.mark.parametrize("t", range(25))
def test_queue_random(t):
    r, tick, al = random.Random(SEED + t), 0, []
    for i in range(r.randint(0, 25)):
        tick += r.choice((0, 0, 0, 1, 1, 4))
        al.append((i + 1, tick, r.randint(1, 10)))
    want = ref.queue(al)
    for algo in (D.bucket_queue, D.binary_heap, D.unsorted_scan):
        res = algo(al)
        assert res.data["order"] == want and not chk.check_queue(al, res)


def test_queue_empty_and_idle_ticks():
    assert D.bucket_queue([]).data["order"] == []
    assert D.bucket_queue([(1, 5, 3), (2, 9, 4)]).data["order"] == [(5, 1), (9, 2)]


def test_extra_alarm_goes_after_the_other_tick_zero_alarms():
    al = D.add_at_tick_zero([(1, 0, 9), (2, 0, 1), (3, 4, 10)], 9)
    assert al == [(1, 0, 9), (2, 0, 1), (4, 0, 9), (3, 4, 10)]
    assert [i for _, i in D.bucket_queue(al).data["order"]] == [1, 4, 2, 3]


@pytest.mark.parametrize("al", [[(1, 0, 0)], [(1, 0, 11)], [(1, 5, 1), (2, 4, 1)], [(1, -1, 1)],
                                [(1, 0, 1), (1, 0, 1)]])
@pytest.mark.parametrize("algo", [D.bucket_queue, D.binary_heap, D.unsorted_scan, D.fifo])
def test_queue_malformed(algo, al):
    with pytest.raises(InvalidInput):
        algo(al)


def test_queue_checker_rejects_fifo():
    al = [(1, 0, 1), (2, 0, 10)]
    assert chk.check_queue(al, D.fifo(al))


# ------------------------------------------------------------------ E
@pytest.mark.parametrize("text,p,want", [("AAAA", "AA", [0, 1, 2]), ("ABABA", "ABA", [0, 2]), ("AB", "ABC", []),
                                         ("", "A", []), ("A", "A", [0]), ("AABAAAB", "AAB", [0, 4])])
def test_search_examples(text, p, want):
    assert E.kmp(text, p).data["positions"] == E.naive_search(text, p).data["positions"] == want


@pytest.mark.parametrize("t", range(30))
def test_search_random(t):
    r = random.Random(SEED + t)
    s = "".join(r.choice("AB") for _ in range(r.randint(0, 120)))
    p = "".join(r.choice("AB") for _ in range(r.randint(1, 6)))
    for algo in (E.kmp, E.naive_search):
        res = algo(s, p)
        assert res.data["positions"] == ref.positions(s, p) and not chk.check_search(s, p, res)


@pytest.mark.parametrize("a,b,d", [("KITTEN", "SITTING", 3), ("", "ABC", 3), ("ABC", "", 3), ("", "", 0), ("A", "A", 0)])
def test_edit_examples(a, b, d):
    assert E.wagner_fischer(a, b).value == d
    assert E.apply_script(a, E.wagner_fischer(a, b).data["script"]) == b


@pytest.mark.parametrize("t", range(25))
def test_edit_random(t):
    r = random.Random(SEED + t)
    a, b = ("".join(r.choice("ABC") for _ in range(r.randint(0, 25))) for _ in range(2))
    w, p = E.wagner_fischer(a, b), E.positional_edit(a, b)
    assert w.value == ref.edit(a, b) <= p.value
    assert not chk.check_edit(a, b, w) and not chk.check_edit(a, b, p)


@pytest.mark.parametrize("text", ["A", "AAAA", "AB", "ABRACADABRA", "0123456789_-"])
def test_huffman_examples(text):
    h, f = E.huffman(text), E.fixed_code(text)
    assert h.value == ref.code_bits(text) <= f.value
    for r in (h, f):
        assert not chk.check_code(text, r)
        bits = E.encode(text, r.data["codes"])
        assert len(bits) == r.value and E.decode(bits, r.data["codes"]) == text


@pytest.mark.parametrize("t", range(10))
def test_huffman_random(t):
    r = random.Random(SEED + t)
    text = "".join(r.choice("AAAABBCDEFGH") for _ in range(300))
    assert E.huffman(text).value == ref.code_bits(text)


@pytest.mark.parametrize("fn", [lambda: E.kmp("A", ""), lambda: E.naive_search("A", ""), lambda: E.huffman(""),
                                lambda: E.fixed_code(""), lambda: E.decode("0", {"A": "00"}),
                                lambda: E.apply_script("A", [("delete", 5, "")])])
def test_radio_malformed(fn):
    with pytest.raises(InvalidInput):
        fn()


# ------------------------------------------------------------------ F
@pytest.mark.parametrize("t", range(20))
def test_cable_random(t):
    r = random.Random(SEED + t)
    V = r.randint(1, 6)
    roads = rand_net(r, V) if V > 1 else []
    k, p = F.kruskal(V, roads), F.prim(V, roads)
    assert k.value == p.value == ref.spanning(V, roads)
    assert not chk.check_cable(V, roads, set(), 0, k) and not chk.check_cable(V, roads, set(), 0, p)


def test_cable_covers_only_the_reachable_part():
    roads = [(0, 0, 1, 1, 5), (1, 2, 3, 1, 1), (2, 1, 2, 1, 1)]
    for algo in (F.kruskal, F.prim):
        r = algo(4, roads, {2})
        assert (r.value, r.data["road_nos"], r.data["reachable"]) == (5, [0], 2)
        assert algo(4, roads, {0, 1, 2}).value == 0


@pytest.mark.parametrize("roads", [[(0, 0, 9, 1, 1)], [(0, 1, 1, 1, 1)], [(0, 0, 1, 1, -1)], [(0, 0, 1, 1, "x")]])
@pytest.mark.parametrize("algo", [F.kruskal, F.prim])
def test_cable_malformed(algo, roads):
    with pytest.raises(InvalidInput):
        algo(3, roads)


# ------------------------------------------------------------------ G
def test_chain_textbook():
    r = G.chain_dp([30, 35, 15, 5, 10, 20, 25])
    assert r.value == 15125
    assert G.bracketing([30, 35, 15, 5, 10, 20, 25], r.data["splits"]) == "((M1 (M2 M3)) ((M4 M5) M6))"


@pytest.mark.parametrize("t", range(20))
def test_chain_random(t):
    r = random.Random(SEED + t)
    d = [r.randint(2, 30) for _ in range(r.randint(2, 8))]
    dp, gr = G.chain_dp(d), G.chain_greedy(d)
    assert dp.value == ref.chain(d) <= gr.value
    assert not chk.check_chain(d, dp) and not chk.check_chain(d, gr)


def test_drum_textbook_and_greedy_trap():
    p = [1, 5, 8, 9, 10, 17, 17, 20, 24, 30]
    assert [G.drum_dp(p, L).value for L in range(11)] == [0, 1, 5, 8, 10, 13, 17, 18, 22, 25, 30]
    assert G.drum_greedy([1, 20, 33, 36], 4).value == 34 < G.drum_dp([1, 20, 33, 36], 4).value == 40


@pytest.mark.parametrize("t", range(20))
def test_drum_random(t):
    r = random.Random(SEED + t)
    p = [r.randint(1, 40) for _ in range(r.randint(1, 10))]
    dp, gr = G.drum_dp(p), G.drum_greedy(p)
    assert dp.value == ref.drum(p, len(p)) >= gr.value
    assert not chk.check_drum(p, len(p), dp) and not chk.check_drum(p, len(p), gr)


@pytest.mark.parametrize("fn", [lambda: G.chain_dp([5]), lambda: G.chain_dp([5, 0]), lambda: G.chain_greedy([]),
                                lambda: G.drum_dp([1, 2], 3), lambda: G.drum_dp([-1]), lambda: G.drum_greedy([1], -1)])
def test_chains_malformed(fn):
    with pytest.raises(InvalidInput):
        fn()


# ------------------------------------------------------------------ H
@pytest.mark.parametrize("t", range(60))
def test_sat_random(t):
    r = random.Random(SEED + t)
    n = r.randint(3, 9)
    rules = [tuple(v * r.choice((1, -1)) for v in r.sample(range(1, n + 1), 3))
             for _ in range(round(n * r.uniform(2, 7)))]
    want = ref.satisfiable(n, rules)
    for algo in (H.cdcl, H.sat_bruteforce):
        res = algo(n, rules)
        assert (res.status == OK) == want and not chk.check_assignment(n, rules, res)


@pytest.mark.parametrize("t", range(8))
def test_sat_planted_50_switches(t):
    from lifeline.loader import synthetic_safety
    rules = synthetic_safety(50, 4.2, SEED + t)
    res = H.cdcl(50, rules)
    assert res.status == OK and not chk.check_assignment(50, rules, res)


def test_sat_boundaries():
    assert H.cdcl(1, []).status == OK
    assert H.cdcl(1, [(1,), (-1,)]).status == INFEASIBLE
    assert H.cdcl(2, [(1, -1, 2)]).status == OK
    assert H.cdcl(3, [(1, 2, 3)] * 5).status == OK


def test_sat_budget_is_reported_not_hidden():
    from lifeline.loader import synthetic_safety
    rules = synthetic_safety(40, 5.5, SEED, planted=False)
    assert H.cdcl(40, rules).status == INFEASIBLE
    assert H.cdcl(40, rules, max_conflicts=1).status == UNKNOWN


@pytest.mark.parametrize("t", range(30))
def test_rations_random(t):
    r = random.Random(SEED + t)
    v = [r.randint(1, 60) for _ in range(r.randint(0, 10))]
    target = r.randint(0, 250)
    want = ref.subset(v, target)
    for algo in (H.subset_mitm, H.subset_dp, H.subset_bruteforce, H.solve_rations):
        res = algo(v, target)
        assert (res.status == OK) == want and not chk.check_rations(v, target, res)


def test_rations_boundaries():
    for algo in (H.subset_mitm, H.subset_dp, H.subset_bruteforce):
        assert algo([], 0).data["items"] == [] and algo([], 1).status == INFEASIBLE
        assert algo([5], 5).data["items"] == [0] and algo([2, 4, 6], 5).status == INFEASIBLE


@pytest.mark.parametrize("t", range(12))
def test_tour_random(t):
    r = random.Random(SEED + t)
    pts = r.sample([(x, y) for x in range(12) for y in range(12)], r.randint(1, 7))
    best = ref.tour(pts)
    assert H.held_karp(pts).value == H.tour_bruteforce(pts).value == best
    nn, opt = H.nearest_neighbour(pts), H.two_opt(pts)
    assert best <= opt.value <= nn.value
    for x in (H.held_karp(pts), H.tour_bruteforce(pts), nn, opt):
        assert not chk.check_tour(pts, x)


def test_two_opt_reaches_a_local_optimum():
    r = random.Random(SEED)
    pts = [(r.randint(0, 99), r.randint(0, 99)) for _ in range(40)]
    res = H.two_opt(pts)
    t, n = res.data["tour"], len(pts)
    for i in range(n - 1):
        for j in range(i + 1, n):
            assert H.tour_length(pts, t[:i + 1] + t[i + 1:j + 1][::-1] + t[j + 1:]) >= res.value


@pytest.mark.parametrize("t", range(40))
def test_cover_random(t):
    r = random.Random(SEED + t)
    n = r.randint(2, 10)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.4]
    k = ref.cover(n, edges)
    assert H.cover_minimum(n, edges).value == k
    ok = H.cover_fpt(n, edges, k)
    assert ok.status == OK and not chk.check_cover(edges, k, ok)
    if k:
        assert H.cover_fpt(n, edges, k - 1).status == H.cover_bruteforce(n, edges, k - 1).status == INFEASIBLE
    assert H.cover_bruteforce(n, edges, k).status == OK
    m = H.cover_matching(n, edges)
    assert not chk.check_cover(edges, None, m) and m.value <= 2 * k


def test_cover_without_the_largest_degree_node():
    """No cover of size 4 uses node picked first by the search: it must take that node's neighbours."""
    edges = [(0, 1), (0, 4), (0, 5), (0, 6), (1, 3), (1, 6), (2, 4), (2, 5), (3, 4), (3, 5), (3, 6), (4, 5)]
    assert ref.cover(7, edges) == 4
    r = H.cover_fpt(7, edges, 4)
    assert r.status == OK and not chk.check_cover(edges, 4, r)


def test_cover_budget_is_reported_not_hidden():
    edges = [(u, v) for u in range(12) for v in range(u + 1, 12) if (u * v + u + v) % 3]
    k = H.cover_minimum(12, edges).value
    assert H.cover_fpt(12, edges, k, max_nodes=0).status == UNKNOWN


@pytest.mark.parametrize("fn", [lambda: H.cdcl(2, [(1, 2, 3)]), lambda: H.cdcl(2, [(0, 1, 2)]), lambda: H.cdcl(0, []),
                                lambda: H.subset_mitm([0], 1), lambda: H.subset_dp([1], -1),
                                lambda: H.subset_bruteforce([1.5], 1), lambda: H.held_karp([]), lambda: H.two_opt([]),
                                lambda: H.cover_fpt(2, [(0, 5)], 1), lambda: H.cover_fpt(2, [(1, 1)], 1),
                                lambda: H.cover_bruteforce(2, [(0, 1)], -1)])
def test_hard_malformed(fn):
    with pytest.raises(InvalidInput):
        fn()


# ------------------------------------------------------------------ I
@pytest.mark.parametrize("t", range(40))
def test_closest_random_with_many_ties(t):
    r = random.Random(SEED + t)
    side = r.choice((6, 12, 1000))
    pts = list({(r.randrange(side), r.randrange(side)) for _ in range(r.randint(2, 30))})
    pts = pts if len(pts) > 1 else [(0, 0), (1, 1)]
    want = ref.closest(pts)
    for algo in (I.closest_pair, I.closest_pair_naive):
        res = algo(pts)
        assert (res.value, *res.data["pair"]) == want and not chk.check_pair(pts, res)


@pytest.mark.parametrize("t", range(40))
def test_product_random(t):
    r = random.Random(SEED + t)
    x, y = ("".join(r.choice("0123456789") for _ in range(r.randint(1, 700))) for _ in range(2))
    want = ref.multiply(x, y)
    for algo in (I.karatsuba, I.schoolbook):
        res = algo(x, y)
        assert res.value == want and not chk.check_product(x, y, res)


@pytest.mark.parametrize("x,y", [("0", "0"), ("0", "9" * 500), ("9" * 800, "9" * 800), ("1", "12345"),
                                 ("0001", "00"), ("1" + "0" * 400, "1" + "0" * 300), ("9" * 97, "9" * 3000)])
def test_product_boundaries(x, y):
    assert I.karatsuba(x, y).value == I.schoolbook(x, y).value == ref.multiply(x, y)


@pytest.mark.parametrize("fn", [lambda: I.closest_pair([(0, 0)]), lambda: I.closest_pair_naive([]),
                                lambda: I.karatsuba("", "1"), lambda: I.karatsuba("-5", "1"),
                                lambda: I.schoolbook("1.5", "1"), lambda: I.karatsuba("12a", "1")])
def test_sites_malformed(fn):
    with pytest.raises(InvalidInput):
        fn()
