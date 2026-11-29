"""Module D, emergency queue.  Alarm = (alarm_id, tick, priority).  One release per tick.

At tick t all alarms with tick <= t are present; the most urgent one is released
(priority descending, tick ascending, alarm_id ascending).  Empty ticks release nothing.
Result.data['order'] lists (release_tick, alarm_id).
"""
from ..core import OK, InvalidInput, Result
from ..heap import MinHeap

K = 10


def _check(alarms):
    last, ids = (0, 0), set()
    for a in alarms:
        if not 1 <= a[2] <= K:
            raise InvalidInput(f"alarm {a[0]}: priority {a[2]} is outside 1..{K}")
        if (a[1], a[0]) < last:
            raise InvalidInput(f"alarm {a[0]}: alarms must come in (tick, alarm_id) order")
        if a[0] in ids:
            raise InvalidInput(f"duplicate alarm_id {a[0]}")
        ids.add(a[0])
        last = (a[1], a[0])


def add_at_tick_zero(alarms, priority):
    """Insert the extra alarm of a campaign day (id = largest + 1) keeping (tick, id) order."""
    new = (max((a[0] for a in alarms), default=0) + 1, 0, priority)
    cut = 0
    while cut < len(alarms) and alarms[cut][1] == 0:
        cut += 1
    return list(alarms[:cut]) + [new] + list(alarms[cut:])


def bucket_queue(alarms):
    """PRIMARY.  Ten FIFO buckets (Dial).  Arrivals come in (tick, id) order, so FIFO is the tie rule."""
    _check(alarms)
    n = len(alarms)
    buckets, heads = [[] for _ in range(K + 1)], [0] * (K + 1)
    order, i, t, waiting = [], 0, 0, 0
    top = scans = moves = 0                    # no non-empty bucket lies above top
    while len(order) < n:
        if not waiting and alarms[i][1] > t:
            t = alarms[i][1]                   # empty queue: idle ticks release nothing
        while i < n and alarms[i][1] <= t:
            a = alarms[i]
            buckets[a[2]].append(a[0])
            moves += 1
            if a[2] > top:
                top = a[2]
            waiting += 1
            i += 1
        while heads[top] == len(buckets[top]):
            top -= 1
            scans += 1
        order.append((t, buckets[top][heads[top]]))
        heads[top] += 1
        moves += 1
        waiting -= 1
        t += 1
    return Result(OK, len(order), {"order": order}, {"bucket_scans": scans, "moves": moves})


def binary_heap(alarms):
    """BASELINE.  Binary heap keyed by the full urgency order, O(n log n)."""
    _check(alarms)
    n = len(alarms)
    heap, order, i, t = MinHeap(), [], 0, 0
    while len(order) < n:
        if not len(heap) and alarms[i][1] > t:
            t = alarms[i][1]
        while i < n and alarms[i][1] <= t:
            a = alarms[i]
            heap.push((-a[2], a[1], a[0]))
            i += 1
        order.append((t, heap.pop()[2]))
        t += 1
    return Result(OK, len(order), {"order": order}, {"comparisons": heap.comparisons, "moves": heap.moves})


def unsorted_scan(alarms):
    """Second baseline.  Unsorted list, linear scan per release, O(n * backlog)."""
    _check(alarms)
    n = len(alarms)
    queue, order, i, t, comps, moves = [], [], 0, 0, 0, 0
    while len(order) < n:
        if not queue and alarms[i][1] > t:
            t = alarms[i][1]
        while i < n and alarms[i][1] <= t:
            a = alarms[i]
            queue.append((-a[2], a[1], a[0]))
            moves += 1
            i += 1
        best = 0
        for j in range(1, len(queue)):
            comps += 1
            if queue[j] < queue[best]:
                best = j
        order.append((t, queue[best][2]))
        queue[best] = queue[-1]
        queue.pop()
        moves += 2
        t += 1
    return Result(OK, len(order), {"order": order}, {"comparisons": comps, "moves": moves})


def fifo(alarms):
    """SIMPLE POLICY (campaign comparison only): first come, first served.  Ignores urgency."""
    _check(alarms)
    order, t = [], 0
    for a in alarms:
        t = max(t, a[1])
        order.append((t, a[0]))
        t += 1
    return Result(OK, len(order), {"order": order}, {"moves": len(order)})


def weighted_wait(alarms, order):
    """Priority-weighted total waiting time: sum of priority * (release tick - arrival tick)."""
    info = {a[0]: a for a in alarms}
    return sum(info[i][2] * (t - info[i][1]) for t, i in order)


def urgent_mean_wait(alarms, order, level=9):
    info = {a[0]: a for a in alarms}
    waits = [t - info[i][1] for t, i in order if info[i][2] >= level]
    return sum(waits) / len(waits) if waits else 0.0
