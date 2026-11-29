"""Module F, network planning: minimum spanning tree of the part reachable from the HQ."""
from ..core import OK, InvalidInput, Result
from ..heap import MinHeap


def _check(V, roads):
    for no, u, v, _, c in roads:
        if not (0 <= u < V and 0 <= v < V) or u == v:
            raise InvalidInput(f"road {no} joins {u} and {v}: not two different locations")
        if type(c) is not int or c < 0:
            raise InvalidInput(f"road {no}: cable cost {c!r} is not a non-negative integer")


def _reach(V, roads, blocked, source):
    adj = [[] for _ in range(V)]
    for no, u, v, _, c in roads:
        if no not in blocked:
            adj[u].append((v, c, no))
            adj[v].append((u, c, no))
    seen = [False] * V
    seen[source] = True
    stack, count = [source], 1
    while stack:
        u = stack.pop()
        for v, _, _ in adj[u]:
            if not seen[v]:
                seen[v] = True
                count += 1
                stack.append(v)
    return adj, seen, count


def kruskal(V, roads, blocked=frozenset(), source=0):
    """PRIMARY.  Counting sort on cable cost, then union-find (rank + path halving), O(E a(V) + C)."""
    _check(V, roads)
    _, seen, count = _reach(V, roads, blocked, source)
    live = [r for r in roads if r[0] not in blocked and seen[r[1]]]
    size = max((r[4] for r in live), default=0) + 1
    start = [0] * (size + 1)
    for r in live:
        start[r[4] + 1] += 1
    for i in range(size):
        start[i + 1] += start[i]
    order = [None] * len(live)
    for r in live:                             # stable: ties keep road_no order
        order[start[r[4]]] = r
        start[r[4]] += 1
    parent, rank = list(range(V)), [0] * V
    cost, chosen = 0, []
    edges = finds = steps = unions = 0
    for no, u, v, _, c in order:
        if len(chosen) == count - 1:
            break
        edges += 1
        finds += 2
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
            steps += 1
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
            steps += 1
        if u != v:
            if rank[u] < rank[v]:
                u, v = v, u
            parent[v] = u
            if rank[u] == rank[v]:
                rank[u] += 1
            unions += 1
            cost += c
            chosen.append(no)
    return Result(OK, cost, {"road_nos": sorted(chosen), "reachable": count},
                  {"edges": edges, "finds": finds, "find_steps": steps, "unions": unions},
                  {"key_reads": 2 * len(live), "placements": len(live)})


def prim(V, roads, blocked=frozenset(), source=0):
    """BASELINE.  Prim with our binary heap and lazy deletion, O(E log V)."""
    _check(V, roads)
    adj, _, count = _reach(V, roads, blocked, source)
    done, heap, chosen, cost, edges = [False] * V, MinHeap(), [], 0, 0
    done[source] = True
    for v, c, no in adj[source]:
        edges += 1
        heap.push((c, no, v))
    while len(heap) and len(chosen) < count - 1:
        c, no, u = heap.pop()
        if done[u]:
            continue
        done[u] = True
        cost += c
        chosen.append(no)
        for v, c2, no2 in adj[u]:
            edges += 1
            if not done[v]:
                heap.push((c2, no2, v))
    return Result(OK, cost, {"road_nos": sorted(chosen), "reachable": count},
                  {"edges": edges, "queue_ops": heap.pushes + heap.pops, "comparisons": heap.comparisons})
