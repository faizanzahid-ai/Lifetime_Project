"""Campaign coordinator: the seven-day campaign of Section 7.4 plus the one-off planning brief."""
from . import validation as check
from .core import OK, InvalidInput
from .modules import (a_inventory as A, b_routes as B, c_windows as C, d_queue as D, e_radio as E,
                      f_cable as F, g_chains as G, h_hard as H, i_sites as I)

DAYS = {1: "Normal", 2: "Storm", 3: "Food shortage", 4: "Dangerous area", 5: "Medical emergency",
        6: "Flood", 7: "Evacuation"}
TARGET = {1: 0, 2: 1, 3: 2, 4: 0, 5: 1, 6: 2, 7: 0}
MULTIPLIER = {2: (3, 2), 3: (0, 2), 5: (2, 3)}      # day -> (crate category, factor)
EXTRA_ALARM = {2: 9, 5: 10}                         # day -> priority of the added alarm


def day_world(case, day):
    """The world of one day after the calendar changes."""
    if day not in DAYS:
        raise InvalidInput(f"day {day} is outside 1..7")
    roads, penalty, crates = case.roads, case.penalties, case.crates
    alarms, changes = case.incidents, []
    if day == 2:
        roads = [(no, u, v, (3 * m + 1) // 2, c) for no, u, v, m, c in roads]     # 1.5 m rounded up
        changes.append("minutes x 1.5, rounded up")
    if day == 4:
        penalty = [2 * p if p >= 2 else p for p in penalty]
        changes.append("penalties of 2 or more doubled")
    if day in MULTIPLIER:
        cat, f = MULTIPLIER[day]
        crates = [(i, k, w, v * f, e, s) if k == cat else (i, k, w, v, e, s) for i, k, w, v, e, s in crates]
        changes.append(f"category {cat} crates worth x {f}")
    if day in EXTRA_ALARM:
        alarms = D.add_at_tick_zero(alarms, EXTRA_ALARM[day])
        changes.append(f"one extra alarm of priority {EXTRA_ALARM[day]} at tick 0")
    if day == 1:
        blocked, closed = set(), "none"
    elif day <= 5:
        w = (day - 2) % len(case.waves)             # wave i means wave (i mod number of waves)
        blocked, closed = set(case.waves[w]), f"wave {w} ({len(case.waves[w])} roads)"
    else:
        blocked = set().union(*case.waves)
        closed = f"all waves ({len(blocked)} roads)"
    windows = [w for w in case.windows if (w[0] + day) % 5 != 0]
    return {"roads": roads, "penalty": penalty, "crates": crates, "alarms": alarms, "blocked": blocked,
            "closed": closed, "windows": windows, "target": case.targets[TARGET[day]],
            "changes": changes or ["none"], "phrase": case.patterns[(day - 1) % len(case.patterns)][0]}


def run_day(case, day):
    w = day_world(case, day)
    V, broken, checks = case.V, [], []

    def verify(name, problems):
        checks.append(name)
        broken.extend(f"{name}: {p}" for p in problems)

    adj = B.build_adj(V, w["roads"], w["blocked"])
    near = B.bfs(adj, w["penalty"], 0, w["target"])
    best = B.dijkstra(adj, w["penalty"], 0, w["target"])
    verify("route uses open roads, cost recomputed",
           check.check_route(w["roads"], w["penalty"], w["blocked"], 0, w["target"], best))
    verify("fewest-roads route uses open roads",
           check.check_route(w["roads"], w["penalty"], w["blocked"], 0, w["target"], near))
    verify("both explorations agree on reachability", [] if near.status == best.status else ["they differ"])
    trip = best.status == OK
    row = {"day": day, "event": DAYS[day], "changes": w["changes"], "closed": w["closed"],
           "target": w["target"], "reachable": len(near.data["reachable"]), "V": V, "trip": trip,
           "route": best.data["path"], "cost": best.value, "route_base": near.data["path"],
           "cost_base": near.value, "roads_used": len(best.data["path"]) - 1 if trip else None,
           "roads_base": near.data.get("roads"), "route_ops": best.ops, "route_base_ops": near.ops}

    row["loaded"] = trip and day <= 6
    if row["loaded"]:
        dp, gr = A.knapsack_dp(w["crates"], case.capacity), A.greedy_ratio(w["crates"], case.capacity)
        verify("load within capacity", check.check_load(w["crates"], case.capacity, dp))
        verify("baseline load within capacity", check.check_load(w["crates"], case.capacity, gr))
        info = {c[0]: c for c in w["crates"]}
        row.update(load=dp.data["crate_ids"], load_value=dp.value, load_value_base=gr.value,
                   load_weight=sum(info[i][2] for i in dp.data["crate_ids"]), capacity=case.capacity)
    else:
        row.update(load=[], load_value=0, load_value_base=0, load_weight=0, capacity=case.capacity)

    val, cnt, gv = C.weighted_dp(w["windows"]), C.earliest_finish(w["windows"]), C.greedy_value(w["windows"])
    verify("windows compatible (value)", check.check_windows(w["windows"], val, "value"))
    verify("windows compatible (count)", check.check_windows(w["windows"], cnt, "count"))
    verify("baseline windows compatible", check.check_windows(w["windows"], gv, "value"))
    row.update(windows_open=len(w["windows"]), win_value=val.value, win_ids=val.data["window_ids"],
               win_count=cnt.value, win_value_base=gv.value)

    q, qb, ff = D.bucket_queue(w["alarms"]), D.binary_heap(w["alarms"]), D.fifo(w["alarms"])
    verify("alarms released in urgency order", check.check_queue(w["alarms"], q))
    verify("queue and heap release the same order", [] if q.data == qb.data else ["orders differ"])
    row.update(alarms=len(w["alarms"]), first_alarms=q.data["order"][:5],
               last_tick=q.data["order"][-1][0] if q.data["order"] else None,
               wait=D.weighted_wait(w["alarms"], q.data["order"]),
               wait_base=D.weighted_wait(w["alarms"], ff.data["order"]),
               urgent=D.urgent_mean_wait(w["alarms"], q.data["order"]),
               urgent_base=D.urgent_mean_wait(w["alarms"], ff.data["order"]),
               queue_ops=q.total_ops, queue_ops_base=qb.total_ops)

    s, sn = E.kmp(case.log, w["phrase"]), E.naive_search(case.log, w["phrase"])
    verify("every phrase occurrence found", check.check_search(case.log, w["phrase"], s))
    row.update(phrase=w["phrase"], hits=s.value, search_ops=s.total_ops, search_ops_base=sn.total_ops)

    k, p = F.kruskal(V, w["roads"], w["blocked"]), F.prim(V, w["roads"], w["blocked"])
    verify("cable connects every reachable location",
           check.check_cable(V, w["roads"], w["blocked"], 0, k))
    verify("Kruskal and Prim agree on cost", [] if k.value == p.value else ["costs differ"])
    row.update(cable=k.value, cable_roads=k.data["road_nos"], cable_ops=k.total_ops, cable_ops_base=p.total_ops)
    row.update(checks=checks, broken=broken)
    return row


def planning_brief(case):
    """Decisions that do not depend on the day: E (reports, code), G, H and I, each with its baseline."""
    rows = []

    def add(module, task, r, base, base_name, problems, better="min"):
        rows.append({"module": module, "task": task, "status": r.status, "value": r.value,
                     "baseline": base.value if base else None, "baseline_name": base_name,
                     "better": better, "broken": problems})
    a, b = case.reports
    r = E.wagner_fischer(a, b)
    add("E", "edits between the two reports", r, E.positional_edit(a, b), "position by position",
        check.check_edit(a, b, r))
    r = E.huffman(case.log)
    add("E", "bits to transmit the log", r, E.fixed_code(case.log), "fixed-length code", check.check_code(case.log, r))
    r = G.chain_dp(case.dims)
    add("G", "scalar multiplications of the pipeline", r, G.chain_greedy(case.dims), "largest dimension first",
        check.check_chain(case.dims, r))
    r = G.drum_dp(case.prices)
    add("G", "drum price", r, G.drum_greedy(case.prices), "best price per unit first",
        check.check_drum(case.prices, len(case.prices), r), "max")
    n = case.meta["safety_vars"]
    r = H.cdcl(n, case.rules)
    add("H", f"safety rules ({n} switches, {len(case.rules)} rules) satisfiable", r, None, "",
        check.check_assignment(n, case.rules, r))
    t = case.meta["rations_target"]
    r = H.solve_rations(case.rations, t)
    add("H", f"rations summing to {t}", r, None, "", check.check_rations(case.rations, t, r))
    r = H.solve_tour(case.sites)
    add("H", "tour length" + (" (exact)" if r.data["exact"] else " (2-opt, not proved optimal)"), r,
        H.nearest_neighbour(case.sites), "nearest neighbour", check.check_tour(case.sites, r))
    k, sn = case.meta["sensor_k"], case.meta["sensor_nodes"]
    r = H.cover_fpt(sn, case.sensor_edges, k)
    add("H", f"sensor cover with at most {k} of {sn} nodes", r, H.cover_matching(sn, case.sensor_edges),
        "matching rule", check.check_cover(case.sensor_edges, k, r))
    r = I.closest_pair(case.sites)
    add("I", "closest sites, squared distance", r, I.closest_pair_naive(case.sites), "all pairs",
        check.check_pair(case.sites, r))
    x, y = I.serial_numbers(case.crates)
    r = I.karatsuba(x, y)
    rows.append({"module": "I", "task": f"checksum product of {len(x)} x {len(y)} digits", "status": r.status,
                 "value": r.value if len(r.value) <= 24 else f"{r.value[:10]}...{r.value[-10:]}",
                 "baseline": "same product" if I.schoolbook(x, y).value == r.value else "DIFFERS",
                 "baseline_name": "long multiplication", "better": "min", "broken": check.check_product(x, y, r)})
    return rows


def run_campaign(case, brief=True):
    problems = check.validate_case(case)
    if problems:
        raise InvalidInput(f"case {case.case_id} rejected: " + "; ".join(problems[:5]))
    days = [run_day(case, d) for d in range(1, 8)]
    return {"case_id": case.case_id, "tier": case.tier, "days": days,
            "brief": planning_brief(case) if brief else [], "summary": summarise(days)}


def summarise(days):
    made = [d for d in days if d["trip"]]
    return {"trips": len(made), "skipped": [d["day"] for d in days if not d["trip"]],
            "route_cost": sum(d["cost"] for d in made), "route_cost_base": sum(d["cost_base"] for d in made),
            "load_value": sum(d["load_value"] for d in days),
            "load_value_base": sum(d["load_value_base"] for d in days),
            "win_value": sum(d["win_value"] for d in days), "win_value_base": sum(d["win_value_base"] for d in days),
            "wait": sum(d["wait"] for d in days), "wait_base": sum(d["wait_base"] for d in days),
            "cable": sum(d["cable"] for d in days),
            "checks": sum(len(d["checks"]) for d in days), "broken": [b for d in days for b in d["broken"]]}


# ------------------------------------------------------------------ readable text

def _short(seq, n=8):
    seq = [str(x) for x in seq]
    return " ".join(seq) if len(seq) <= n else " ".join(seq[:n]) + f" ... ({len(seq)} in all)"


def _pct(a, b):
    return "n/a" if not b else f"{100 * (a - b) / b:+.1f}%"


def format_day(d):
    L = [f"DAY {d['day']}  {d['event']}",
         f"  input     changes: {'; '.join(d['changes'])} | closed: {d['closed']} | destination {d['target']}",
         f"  map       {d['reachable']} of {d['V']} locations reachable"]
    if d["trip"]:
        L.append(f"  B route   cost {d['cost']} over {d['roads_used']} roads: {_short(d['route'])}")
        L.append(f"            fewest-roads baseline: cost {d['cost_base']} over {d['roads_base']} roads "
                 f"({_pct(d['cost_base'], d['cost'])})")
    else:
        L.append("  B route   NO ROUTE: destination unreachable, trip skipped")
    if d["loaded"]:
        L.append(f"  A load    value {d['load_value']}, weight {d['load_weight']}/{d['capacity']}, "
                 f"crates {_short(d['load'])}")
        L.append(f"            greedy baseline: value {d['load_value_base']} "
                 f"({_pct(d['load_value_base'], d['load_value'])})")
    else:
        L.append("  A load    none (" + ("evacuation day" if d["trip"] else "trip skipped") + ")")
    L.append(f"  C windows {d['windows_open']} open: best value {d['win_value']} with {len(d['win_ids'])} windows; "
             f"most windows {d['win_count']}; highest-value-first baseline {d['win_value_base']} "
             f"({_pct(d['win_value_base'], d['win_value'])})")
    L.append(f"  D alarms  {d['alarms']} released by tick {d['last_tick']}, first {_short(i for _, i in d['first_alarms'])}; "
             f"mean wait of priority 9-10: {d['urgent']:.1f} ticks (first-come baseline {d['urgent_base']:.1f})")
    L.append(f"  E radio   phrase of length {len(d['phrase'])}: {d['hits']} hits, {d['search_ops']} comparisons "
             f"(naive {d['search_ops_base']})")
    L.append(f"  F cable   cost {d['cable']} on {len(d['cable_roads'])} roads, {d['cable_ops']} operations "
             f"(Prim {d['cable_ops_base']})")
    L.append(f"  checks    {len(d['checks'])} constraints checked, "
             + ("all hold" if not d["broken"] else "BROKEN: " + "; ".join(d["broken"])))
    return "\n".join(L)


def format_campaign(res):
    s = res["summary"]
    out = [f"=== Campaign on case {res['case_id']} (tier {res['tier']}) ===", ""]
    for d in res["days"]:
        out += [format_day(d), ""]
    if res["brief"]:
        out.append("PLANNING BRIEF (same on every day)")
        for r in res["brief"]:
            base = f" | {r['baseline_name']}: {r['baseline']}" if r["baseline_name"] else ""
            out.append(f"  {r['module']}  {r['task']}: {r['status']} {r['value']}{base}"
                       + ("" if not r["broken"] else "  BROKEN " + "; ".join(r["broken"])))
        out.append("")
    out += ["SUMMARY                       engine     baseline",
            f"  trips made                {s['trips']:>10}     skipped days: {s['skipped'] or 'none'}",
            f"  total route cost          {s['route_cost']:>10} {s['route_cost_base']:>12}",
            f"  total load value          {s['load_value']:>10} {s['load_value_base']:>12}",
            f"  total window value        {s['win_value']:>10} {s['win_value_base']:>12}",
            f"  priority-weighted wait    {s['wait']:>10} {s['wait_base']:>12}",
            f"  constraint checks         {s['checks']:>10}     broken: {len(s['broken'])}"]
    return "\n".join(out)
