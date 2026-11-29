"""Module B, route planning on a directed-cost map.  Step u->v costs minutes(u,v) + penalty(v)."""
from ..core import INFEASIBLE, OK, InvalidInput, Result, require_int
from ..heap import MinHeap


def build_adj(V, roads, blocked=frozenset()):
    """Adjacency lists, neighbours in ascending id.  Roads are (road_no, u, v, minutes, cable)."""
    adj = [[] for _ in range(V)]
    for no, u, v, m, _ in roads:
        if not (0 <= u < V and 0 <= v < V) or u == v:
            raise InvalidInput(f"road {no} joins {u} and {v}: not two different locations")
        if m < 0:
            raise InvalidInput(f"road {no} has negative minutes")
        if no not in blocked:
            adj[u].append((v, m, no))
            adj[v].append((u, m, no))
    for lst in adj:
        lst.sort()                             # data handling: neighbours in ascending id
    return adj


def _check(adj, penalty, source, target):
    n = len(adj)
    if len(penalty) != n:
        raise InvalidInput("one penalty per location is required")
    if any(p < 0 for p in penalty):
        raise InvalidInput("negative penalty")
    require_int(source, "source", 0, n - 1)
    require_int(target, "target", 0, n - 1)


def _path(parent, source, target):
    path = [target]
    while path[-1] != source:
        path.append(parent[path[-1]])
    return path[::-1]


def route_cost(adj, penalty, path):
    total = 0
    for u, v in zip(path, path[1:]):
        steps = [m for w, m, _ in adj[u] if w == v]
        if not steps:
            raise InvalidInput(f"no available road {u}-{v}")
        total += min(steps) + penalty[v]
    return total


def dijkstra(adj, penalty, source, target):
    """PRIMARY.  Dijkstra with our binary heap and lazy deletion, O((V+E) log V)."""
    _check(adj, penalty, source, target)
    INF = float("inf")
    n = len(adj)
    dist, parent, done = [INF] * n, [-1] * n, [False] * n
    dist[source] = 0
    heap = MinHeap()
    heap.push((0, source))
    nodes = edges = relax = 0
    while len(heap):
        d, u = heap.pop()
        if done[u]:
            continue
        done[u] = True
        nodes += 1
        if u == target:
            break
        for v, m, _ in adj[u]:
            edges += 1
            if done[v]:
                continue
            relax += 1
            nd = d + m + penalty[v]
            if nd < dist[v]:
                heap.push((nd, v))
                dist[v] = nd
                parent[v] = u
            elif nd == dist[v] and u < parent[v]:      # tie: smaller predecessor id
                parent[v] = u
    ops = {"nodes": nodes, "edges": edges, "relaxations": relax, "queue_ops": heap.pushes + heap.pops}
    if dist[target] == INF:
        return Result(INFEASIBLE, None, {"path": None}, ops)
    return Result(OK, dist[target], {"path": _path(parent, source, target)}, ops)


def bellman_ford(adj, penalty, source, target):
    """BASELINE.  Bellman-Ford with early exit, O(VE) worst case."""
    _check(adj, penalty, source, target)
    INF = float("inf")
    n = len(adj)
    dist, parent = [INF] * n, [-1] * n
    dist[source] = 0
    relax = rounds = 0
    for _ in range(n):
        changed = False
        rounds += 1
        for u in range(n):
            du = dist[u]
            if du == INF:
                continue
            for v, m, _ in adj[u]:
                relax += 1
                nd = du + m + penalty[v]
                if nd < dist[v]:
                    dist[v] = nd
                    parent[v] = u
                    changed = True
        if not changed:
            break
    ops = {"relaxations": relax, "rounds": rounds}
    if dist[target] == INF:
        return Result(INFEASIBLE, None, {"path": None}, ops)
    return Result(OK, dist[target], {"path": _path(parent, source, target)}, ops)


def bfs(adj, penalty, source, target):
    """Reachable set and the fewest-roads route (the simple choice of a hurried driver), O(V+E)."""
    _check(adj, penalty, source, target)
    n = len(adj)
    parent, hops = [-1] * n, [-1] * n
    hops[source] = 0
    queue, head, edges = [source], 0, 0
    while head < len(queue):
        u = queue[head]
        head += 1
        for v, _, _ in adj[u]:
            edges += 1
            if hops[v] < 0:
                hops[v] = hops[u] + 1
                parent[v] = u
                queue.append(v)
    ops = {"nodes": len(queue), "edges": edges, "queue_ops": 2 * len(queue)}
    if hops[target] < 0:
        return Result(INFEASIBLE, None, {"path": None, "reachable": queue, "hops": hops}, ops)
    path = _path(parent, source, target)
    return Result(OK, route_cost(adj, penalty, path),
                  {"path": path, "reachable": queue, "hops": hops, "roads": hops[target]}, ops)
