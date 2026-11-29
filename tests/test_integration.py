"""Integration, reference (claims), trap and malformed-data tests on the dataset."""
import copy
import os
import shutil

import pytest

from lifeline import campaign, loader, validation
from lifeline.core import INFEASIBLE, OK, DataError, InvalidInput
from lifeline.modules import (a_inventory as A, b_routes as B, c_windows as C, d_queue as D, e_radio as E,
                              g_chains as G, h_hard as H, i_sites as I)
from lifeline import ordering

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "master")
BROKEN = os.path.join(HERE, "..", "data", "iteration1", "validator", "tests")
TIER_S = [f"39-{i:02d}" for i in range(20)]


# ------------------------------------------------------------------ data
def test_dataset_is_intact_and_valid(cases):
    assert loader.verify_manifest(DATA) == []
    assert len(cases) == 50
    for c in cases.values():
        assert validation.validate_case(c) == []


def test_csv_and_xlsx_give_the_same_cases(cases):
    other = loader.load(os.path.join(HERE, "..", "data", "iteration1", "cases.xlsx"))
    assert other == cases


def test_wave_zero_is_the_first_wave(cases):
    assert all(len(c.waves) >= 2 and all(c.waves) for c in cases.values())


# ------------------------------------------------------------------ reference: the 120 claims of tier S
@pytest.mark.parametrize("cid", TIER_S)
def test_claims(cases, cid):
    c = cases[cid]
    assert {"cargo_opt": A.knapsack_dp(c.crates, c.capacity).value,
            "window_count_opt": C.earliest_finish(c.windows).value,
            "window_value_opt": C.weighted_dp(c.windows).value,
            "drum_opt": G.drum_dp(c.prices).value,
            "tour_opt": H.held_karp(c.sites).value,
            "cover_min": H.cover_minimum(c.meta["sensor_nodes"], c.sensor_edges).value} == c.claims


def test_planted_objects_are_met_on_every_case(cases):
    for c in cases.values():
        n = c.meta["safety_vars"]
        s = H.cdcl(n, c.rules)
        assert s.status == OK and not validation.check_assignment(n, c.rules, s)
        t = c.meta["rations_target"]
        r = H.subset_dp(c.rations, t)
        assert r.status == OK and not validation.check_rations(c.rations, t, r)
        k = c.meta["sensor_k"]
        v = H.cover_fpt(c.meta["sensor_nodes"], c.sensor_edges, k)
        assert v.status == OK and not validation.check_cover(c.sensor_edges, k, v)


def test_pattern_counts_and_edit_bounds(cases):
    for c in cases.values():
        for p, count in c.patterns:
            assert E.kmp(c.log, p).value == count
        if c.tier in "SM":
            assert E.wagner_fischer(*c.reports).value <= c.meta["edit_bound"]


# ------------------------------------------------------------------ traps
def test_trap_46_dock_order(cases):
    cs = cases["39-46"].crates
    n, hostile = len(cs), 0
    for key in ordering.CRATE_ORDERS.values():
        m, q = ordering.merge_sort(cs, key), ordering.quicksort_first_pivot(cs, key)
        assert m[0] == q[0] and m[1]["comparisons"] <= n * 11
        hostile += q[1]["comparisons"] > n * n // 4
    assert hostile >= 3


def test_trap_47_greedy_load(cases):
    c = cases["39-47"]
    assert 10 * A.greedy_ratio(c.crates, c.capacity).value <= 6 * A.knapsack_dp(c.crates, c.capacity).value


def test_trap_48_fewest_roads(cases):
    c = cases["39-48"]
    adj = B.build_adj(c.V, c.roads)
    worst = max(B.bfs(adj, c.penalties, 0, t).value / B.dijkstra(adj, c.penalties, 0, t).value for t in c.targets)
    assert worst >= 1.5


def test_trap_49_near_miss(cases):
    c = cases["39-49"]
    p = c.patterns[-1][0]
    k, n = E.kmp(c.log, p), E.naive_search(c.log, p)
    assert k.data == n.data and k.total_ops <= 2 * len(c.log) and n.total_ops > 10 * k.total_ops


# ------------------------------------------------------------------ calendar
def test_calendar_changes(cases):
    c = cases["39-41"]
    base = campaign.day_world(c, 1)
    assert base["blocked"] == set() and base["target"] == c.targets[0] and base["changes"] == ["none"]
    storm = campaign.day_world(c, 2)
    for a, b in zip(c.roads, storm["roads"]):
        assert 2 * b[3] - 3 * a[3] in (0, 1) and a[:3] == b[:3] and a[4] == b[4]
    assert all(b[3] == a[3] * (2 if a[1] == 3 else 1) for a, b in zip(c.crates, storm["crates"]))
    assert storm["blocked"] == c.waves[0] and storm["target"] == c.targets[1]
    extra = [a for a in storm["alarms"] if a[0] == len(c.incidents) + 1]
    assert extra == [(len(c.incidents) + 1, 0, 9)] and len(storm["alarms"]) == len(c.incidents) + 1
    food = campaign.day_world(c, 3)
    assert all(b[3] == a[3] * (2 if a[1] == 0 else 1) for a, b in zip(c.crates, food["crates"]))
    assert food["roads"] == c.roads and food["blocked"] == c.waves[1]
    danger = campaign.day_world(c, 4)
    assert all(q == (2 * p if p >= 2 else p) for p, q in zip(c.penalties, danger["penalty"]))
    med = campaign.day_world(c, 5)
    assert all(b[3] == a[3] * (3 if a[1] == 2 else 1) for a, b in zip(c.crates, med["crates"]))
    assert [a for a in med["alarms"] if a[2] == 10 and a[0] > len(c.incidents)]
    for d in (6, 7):
        assert campaign.day_world(c, d)["blocked"] == set().union(*c.waves)
    assert campaign.day_world(c, 7)["target"] == c.targets[0]


def test_waves_wrap_around(cases):
    c = next(x for x in cases.values() if len(x.waves) == 3)
    assert campaign.day_world(c, 5)["blocked"] == c.waves[0]


@pytest.mark.parametrize("day", range(1, 8))
def test_unavailable_windows(cases, day):
    ids = {w[0] for w in campaign.day_world(cases["39-20"], day)["windows"]}
    assert ids == {w[0] for w in cases["39-20"].windows if (w[0] + day) % 5}


@pytest.mark.parametrize("day", [0, 8, -1])
def test_unknown_day(cases, day):
    with pytest.raises(InvalidInput):
        campaign.day_world(cases["39-00"], day)


# ------------------------------------------------------------------ campaign
@pytest.mark.parametrize("cid", TIER_S + ["39-20", "39-24", "39-28", "39-40", "39-47", "39-48"])
def test_campaign_invariants(cases, cid):
    res = campaign.run_campaign(cases[cid], brief=cid in TIER_S)
    s = res["summary"]
    assert s["broken"] == [] and len(res["days"]) == 7
    assert all(not r["broken"] for r in res["brief"])
    assert s["load_value"] >= s["load_value_base"] and s["route_cost"] <= s["route_cost_base"]
    assert s["win_value"] >= s["win_value_base"] and s["wait"] <= s["wait_base"]
    assert campaign.format_campaign(res).isascii()


def test_day_seven_never_loads_and_skipped_trips_are_explicit(cases):
    c = cases["39-40"]
    res = campaign.run_campaign(c, brief=False)
    assert res["days"][6]["load"] == []
    other = campaign.run_campaign(cases["39-24"], brief=False)["days"][6]      # here the trip IS made
    assert other["trip"] and not other["loaded"] and other["load"] == []
    skipped = [d for d in res["days"] if not d["trip"]]
    assert skipped
    for d in skipped:
        assert d["cost"] is None and d["route"] is None and d["load"] == []
        assert "NO ROUTE" in campaign.format_day(d)


def test_modules_are_connected(cases):
    """The route decides whether the truck is loaded: cutting the HQ off must empty the load."""
    c = copy.deepcopy(cases["39-00"])
    c.waves = [set(range(len(c.roads)))] * 2
    d = campaign.run_day(c, 2)
    assert (d["trip"], d["load"], d["reachable"], d["cable"], d["broken"]) == (False, [], 1, 0, [])


def test_campaign_is_deterministic(cases):
    assert campaign.run_campaign(cases["39-21"]) == campaign.run_campaign(cases["39-21"])


# ------------------------------------------------------------------ malformed data
def _mutated(cases, fn):
    c = copy.deepcopy(cases["39-00"])
    fn(c)
    return c


@pytest.mark.parametrize("fn", [
    lambda c: c.meta.__setitem__("capacity", 0), lambda c: c.meta.__setitem__("target_0", 0),
    lambda c: c.meta.__setitem__("target_1", c.meta["target_0"]), lambda c: c.meta.__setitem__("target_0", 999),
    lambda c: c.crates.__setitem__(0, (1, 9, 5, 50, 5, 10_000_000)),
    lambda c: c.crates.__setitem__(0, (1, 0, 21, 50, 5, 10_000_000)),
    lambda c: c.roads.__setitem__(0, (0, 5, 5, 1, 1)), lambda c: c.roads.clear(),
    lambda c: c.locations.__setitem__(1, (1, "J", 3)), lambda c: c.waves.clear(),
    lambda c: c.waves.__setitem__(1, c.waves[0]), lambda c: c.windows.__setitem__(0, (1, 100, 50, 5)),
    lambda c: c.incidents.__setitem__(0, (1, 999, 5)), lambda c: c.sites.__setitem__(0, c.sites[1]),
    lambda c: setattr(c, "log", "abc"), lambda c: c.rules.__setitem__(0, (1, 1, 2)),
    lambda c: c.rations.__setitem__(0, 0), lambda c: c.sensor_edges.__setitem__(0, (0, 99)),
    lambda c: c.patterns.pop(), lambda c: c.dims.__setitem__(0, 1), lambda c: c.prices.__setitem__(0, 501)])
def test_bad_case_is_rejected(cases, fn):
    c = _mutated(cases, fn)
    assert validation.validate_case(c)
    with pytest.raises(InvalidInput):
        campaign.run_campaign(c)


@pytest.mark.parametrize("name", sorted(f for f in os.listdir(BROKEN) if f.startswith("broken") and (
    "header" in f or "missing_sheet" in f or "weight" in f or "repeated" in f or "disconnected" in f
    or "waves_overlap" in f or "tick" in f or "symbol" in f)))
def test_iteration1_broken_workbooks(name):
    """Broken copies from Iteration 1 that damage the input (not a claim) must be stopped."""
    try:
        bad = [p for c in loader.load(os.path.join(BROKEN, name)).values() for p in validation.validate_case(c)]
    except DataError:
        return
    assert bad


@pytest.mark.parametrize("sheet,old,new", [
    ("crates", "case_id,crate_id", "case_id,crate"), ("crates", "\n39-00,1,", "\n39-00,x,"),
    ("crates", "\n39-00,1,", "\n99-99,1,"), ("crates", "\n39-00,1,", "\n39-00,2,"),
    ("crates", "\n39-00,1,", "\n39-00,1,7,"), ("cases", "\n39-01,", "\n39-00,"), ("radio_log", "39-00,1,", "39-00,2,")])
def test_malformed_csv(tmp_path, sheet, old, new):
    d = tmp_path / "m"
    shutil.copytree(DATA, d)
    p = d / f"{sheet}.csv"
    s = p.read_text()
    assert old in s
    p.write_text(s.replace(old, new, 1))
    with pytest.raises(DataError):
        loader.load(str(d))
    assert loader.verify_manifest(str(d)) == [f"{sheet}.csv"]


def test_missing_file_and_bad_workbook(tmp_path):
    with pytest.raises(DataError):
        loader.load(str(tmp_path))
    bad = tmp_path / "x.xlsx"
    bad.write_text("not a workbook")
    with pytest.raises(DataError):
        loader.load(str(bad))


# ------------------------------------------------------------------ samples, pools, synthetic networks
def test_sample_positions(cases):
    assert [c.case_id for c in loader.sample(cases, "M", 9)] == ["39-24", "39-31", "39-38"]


def test_pools(cases):
    cr = loader.pool_crates(cases, 2000)
    assert [c[0] for c in cr] == list(range(1, 2001))
    ws = loader.pool_windows(cases, 4000)
    assert [w[0] for w in ws] == list(range(1, 4001)) and max(w[2] for w in ws) > 1440
    al = loader.pool_incidents(cases, 8000)
    D.bucket_queue(al)
    assert len(set(loader.pool_sites(cases, 1500))) == 1500
    assert len(loader.pool_log(cases, 100_000)) == 100_000
    with pytest.raises(DataError):
        loader.pool_crates(cases, 10 ** 7)


@pytest.mark.parametrize("V,E", [(1, 0), (2, 1), (50, 49), (50, 100)])
def test_synthetic_network_is_connected_and_simple(V, E):
    roads, pen = loader.synthetic_network(V, E)
    adj = B.build_adj(V, roads)
    assert len(B.bfs(adj, pen, 0, 0).data["reachable"]) == V and len({r[1:3] for r in roads}) == E
    assert (roads, pen) == loader.synthetic_network(V, E)


def test_synthetic_network_impossible():
    with pytest.raises(DataError):
        loader.synthetic_network(5, 3)


def test_unreachable_is_never_reported_as_a_route(cases):
    c = cases["39-40"]
    adj = B.build_adj(c.V, c.roads, set().union(*c.waves))
    cut = [t for t in c.targets if B.bfs(adj, c.penalties, 0, t).status == INFEASIBLE]
    assert cut and all(B.dijkstra(adj, c.penalties, 0, t).value is None for t in cut)


def test_checksum_number_uses_every_serial(cases):
    c = cases["39-00"]
    x, y = I.serial_numbers(c.crates)
    assert x + y == "".join(str(r[5]) for r in c.crates)


# ------------------------------------------------------------------ command line
@pytest.mark.parametrize("args,code", [(["day", "39-00", "1"], 0), (["day", "39-00", "8"], 2), (["day", "39-00", "x"], 2),
                                       (["campaign", "nope"], 2), (["campaign"], 2), (["wat"], 2), (["list"], 0)])
def test_command_line(args, code):
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if k != "LIFELINE_SRC"}
    p = subprocess.run([sys.executable, os.path.join(HERE, "..", "run.py"), *args], capture_output=True, text=True, env=env)
    assert p.returncode == code
    assert "Traceback" not in p.stderr and (code == 0 or p.stderr.startswith("error:"))
