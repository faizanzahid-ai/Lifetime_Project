"""LIFELINE interface.  Run from the project folder:  streamlit run app/streamlit_app.py"""
import math
import os
import sys
import tempfile
import time

import altair as alt
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "app")]

import phase1                                                                              # noqa: E402
from lifeline import campaign, loader, validation                                          # noqa: E402
from lifeline.core import INFEASIBLE, UNKNOWN, DataError, InvalidInput                      # noqa: E402
from lifeline.modules import (a_inventory as A, b_routes as B, c_windows as C, d_queue as D, e_radio as E,   # noqa: E402
                              f_cable as F, g_chains as G, h_hard as H, i_sites as I)

ENGINE, BASE, SOFT = "#257de0", "#f47230", "#9c9c9c"
STUDIES = {1: "Delta Flood", 2: "Mountain Earthquake", 3: "Coastal Cyclone", 4: "Urban Flash Flood",
           5: "Landslide Corridor", 6: "Outbreak Camp"}
CATS = ["Food", "Water", "Medicine", "Tool", "Rare"]

st.set_page_config("LIFELINE", ":material/emergency:", layout="wide")


@st.cache_resource(show_spinner="Loading the dataset...")
def load_default():
    return loader.load()


@st.cache_resource(show_spinner="Reading the workbook...")
def load_upload(data):
    fd, path = tempfile.mkstemp(suffix=".xlsx")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return loader.load(path)
    finally:
        os.unlink(path)


@st.cache_data(show_spinner="Playing the seven days...")
def play(source, case_id, _case):
    return campaign.run_campaign(_case)


def timed(fn, *args):
    with st.spinner("Computing..."):
        t = time.perf_counter()
        r = fn(*args)
    return r, time.perf_counter() - t


def compare(rows, unit):
    """Table of (name, result, seconds) with the status spelled out."""
    st.dataframe(pd.DataFrame([{"algorithm": n, "status": r.status, unit: str(r.value) if r.value is not None else "-",
                                "time (ms)": round(1000 * s, 3), "operations": r.total_ops} for n, r, s in rows]),
                 hide_index=True, width="stretch")


def verdict(problems, what):
    if problems:
        st.error(f"{what}: " + "; ".join(problems), icon=":material/error:")
    else:
        st.success(f"{what}: checked, all constraints hold", icon=":material/check_circle:")


def bars(df, title, better):
    """df: label, engine, baseline."""
    long = df.melt("label", var_name="plan", value_name="amount")
    ch = alt.Chart(long, title=f"{title} ({better} is better)").mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("label:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("plan:N", sort=["engine", "baseline"]), y=alt.Y("amount:Q", title=title),
        color=alt.Color("plan:N", scale=alt.Scale(domain=["engine", "baseline"], range=[ENGINE, BASE]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["label", "plan", "amount"])
    st.altair_chart(ch.properties(height=260), width="stretch")


def map_of(case, world, route, base_route):
    """Map drawn by road distance from the HQ: ring = number of roads, angle = share of the subtree."""
    adj = B.build_adj(case.V, case.roads)
    info = B.bfs(adj, [0] * case.V, 0, 0)
    hops, order = info.data["hops"], info.data["reachable"]
    parent, size = {}, [1] * case.V
    for u in order:
        for v, _, _ in adj[u]:
            if hops[v] == hops[u] + 1 and v not in parent:
                parent[v] = u
    kids = {}
    for v, u in parent.items():
        kids.setdefault(u, []).append(v)
    for u in reversed(order):
        if u in parent:
            size[parent[u]] += size[u]
    span, xy = {0: (0.0, 2 * math.pi)}, {}
    for u in order:
        a, b = span[u]
        r = math.sqrt(hops[u])
        xy[u] = (r * math.cos((a + b) / 2), r * math.sin((a + b) / 2))
        for v in kids.get(u, []):
            w = (b - a) * size[v] / max(1, size[u] - 1)
            span[v] = (a, a + w)
            a += w
    show = set(xy)
    if case.V > 400:                           # large maps: the routes and everything within 12 roads of the HQ
        show = {v for v in xy if hops[v] <= 12} | set(route or ()) | set(base_route or ())
    e = [{"x": xy[u][0], "y": xy[u][1], "x2": xy[v][0], "y2": xy[v][1], "road": no, "minutes": m,
          "state": "closed" if no in world["blocked"] else "open"}
         for no, u, v, m, _ in world["roads"] if u in show and v in show]
    blank = alt.Axis(labels=False, ticks=False, grid=False, domain=False, title=None)
    X, Y = alt.X("x:Q", axis=blank), alt.Y("y:Q", axis=blank)
    layers = [alt.Chart(pd.DataFrame(e)).mark_rule(strokeWidth=1.2).encode(
        X, Y, x2="x2", y2="y2", tooltip=["road", "minutes", "state"],
        color=alt.Color("state:N", title="road", scale=alt.Scale(domain=["open", "closed"], range=["#c2c2c2", "#dc3c3d"])),
        strokeDash=alt.StrokeDash("state:N", scale=alt.Scale(domain=["open", "closed"], range=[[1, 0], [4, 3]]), legend=None))]
    for name, path, colour, dash, width in (("fewest-roads baseline", base_route, BASE, [5, 4], 3), ("engine", route, ENGINE, [1, 0], 3)):
        if path and len(path) > 1:
            d = pd.DataFrame([{"x": xy[p][0], "y": xy[p][1], "i": i, "route": name} for i, p in enumerate(path)])
            layers.append(alt.Chart(d).mark_line(strokeWidth=width, color=colour, strokeDash=dash).encode(
                X, Y, order="i", tooltip=["route"]))
    kinds = {"D": "depot", "S": "shelter", "H": "hospital", "J": "junction"}
    n = pd.DataFrame([{"x": xy[v][0], "y": xy[v][1], "id": v, "type": kinds[case.locations[v][1]],
                       "penalty": world["penalty"][v],
                       "role": "HQ" if v == 0 else "destination" if v == world["target"] else "other"} for v in show])
    shape = alt.Shape("type:N", title="location", scale=alt.Scale(domain=list(kinds.values()),
                                                                  range=["diamond", "circle", "cross", "square"]))
    tip = ["id", "type", "penalty", "role"]
    dots = alt.Chart(n[n["role"] == "other"]).mark_point(
        filled=True, opacity=1, size=60 if len(show) < 60 else 24 if len(show) < 200 else 7, color=SOFT)
    layers.insert(1, dots.encode(X, Y, tooltip=tip, shape=shape))       # below the routes
    layers.append(alt.Chart(n[n["role"] != "other"]).mark_point(filled=True, opacity=1, size=260, color="#6a4ce2").encode(
        X, Y, tooltip=tip, shape=shape))
    st.altair_chart(alt.layer(*layers).resolve_scale(color="independent").properties(height=430), width="stretch")
    note = "Ring = number of roads from the HQ. Large violet marks: HQ and destination. Blue line: engine route. " \
           "Orange dashes: fewest-roads baseline (hidden where they coincide). Red dashes: closed roads."
    if len(show) < case.V:
        note += f" Showing {len(show)} of {case.V} locations (near the HQ or on a route)."
    st.caption(note)


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.title("LIFELINE")
    st.caption("Algorithmic Relief-Command Engine, Group 39")
    phase = st.session_state.setdefault("phase", 2)

    def choose(n):
        st.session_state["phase"] = n
    for col, n in zip(st.columns(2), (1, 2)):
        col.button(f"Phase {n}", key=f"phase_{n}", on_click=choose, args=(n,), width="stretch",
                   type="primary" if phase == n else "secondary",
                   help=("Data, generator, validator, proposal" if n == 1 else "Algorithms, campaign, experiments"))
    p1_page = st.radio("Phase 1 view", phase1.PAGES) if phase == 1 else None
if phase == 1:
    phase1.show(p1_page)
    st.stop()

with st.sidebar:
    up = st.file_uploader("Own workbook (optional, cases.xlsx format)", type="xlsx")
    try:
        cases = load_upload(up.getvalue()) if up else load_default()
    except DataError as err:
        st.error(f"This dataset cannot be used: {err}")
        st.info("Remove the file above to return to the built-in dataset.")
        st.stop()
    source = f"upload-{hash(up.getvalue())}" if up else "master"
    ids = list(cases)
    if not ids:
        st.error("The workbook contains no cases.")
        st.stop()
    tier = st.segmented_control("Tier", ["S", "M", "L", "X"], help="S small, M medium, L large, X trap cases")
    ids = [i for i in ids if not tier or cases[i].tier == tier] or ids
    cid = st.selectbox("Case", ids, format_func=lambda i: f"{i}  (tier {cases[i].tier}, {STUDIES.get(cases[i].meta['scenario'], '?')})")
    page = st.radio("View", ["Overview", "Seven-day campaign", "Decision modules", "Experiments"])

case = cases[cid]
problems = validation.validate_case(case)
st.header(f"Case {cid}: {STUDIES.get(case.meta['scenario'], 'unknown study')}", divider="gray")
if problems:
    st.error("This case is invalid, so no decision is computed from it.", icon=":material/block:")
    st.dataframe(pd.DataFrame({"broken rule": problems}), hide_index=True, width="stretch")
    st.stop()

# ------------------------------------------------------------------ pages
if page == "Overview":
    for col, (name, v) in zip(st.columns(6), [("Crates", len(case.crates)), ("Capacity (kg)", case.capacity),
                                              ("Locations", case.V), ("Roads", len(case.roads)),
                                              ("Windows", len(case.windows)), ("Alarms", len(case.incidents))]):
        col.metric(name, f"{v:,}")
    st.success("The case passed every input check.", icon=":material/check_circle:")
    l, r = st.columns(2)
    df = pd.DataFrame(case.crates, columns=["crate", "cat", "weight", "value", "expiry", "serial"])
    df["category"] = [CATS[c] for c in df["cat"]]
    l.altair_chart(alt.Chart(df, title="Crates by category").mark_bar(color=ENGINE, cornerRadiusEnd=4).encode(
        x=alt.X("category:N", sort=CATS, title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("count():Q", title="crates"),
        tooltip=["category", "count()"]).properties(height=280), width="stretch")
    pr = pd.DataFrame(case.incidents, columns=["alarm", "tick", "priority"])
    r.altair_chart(alt.Chart(pr, title="Alarms by priority (10 is most urgent)").mark_bar(color=ENGINE, cornerRadiusEnd=4).encode(
        x=alt.X("priority:O", axis=alt.Axis(labelAngle=0)), y=alt.Y("count():Q", title="alarms"),
        tooltip=["priority", "count()"]).properties(height=280), width="stretch")
    with st.expander("Crate table"):
        st.dataframe(df.drop(columns="cat"), hide_index=True, width="stretch")

elif page == "Seven-day campaign":
    res = play(source, cid, case)
    s, days = res["summary"], res["days"]
    cols = st.columns(5)
    cols[0].metric("Trips made", f"{s['trips']} of 7")
    cols[1].metric("Load value", f"{s['load_value']:,}", f"{s['load_value'] - s['load_value_base']:+,} vs greedy")
    cols[2].metric("Window value", f"{s['win_value']:,}", f"{s['win_value'] - s['win_value_base']:+,} vs value-first")
    cols[3].metric("Route cost", f"{s['route_cost']:,}", f"{s['route_cost'] - s['route_cost_base']:+,} vs fewest roads",
                   delta_color="inverse" if s["route_cost"] != s["route_cost_base"] else "off")
    cols[4].metric("Constraint checks", f"{s['checks'] - len(s['broken'])} / {s['checks']}")
    if s["skipped"]:
        st.warning(f"The destination cannot be reached on day(s) {', '.join(map(str, s['skipped']))}: "
                   "those trips are skipped and nothing is loaded.", icon=":material/warning:")
    day = st.segmented_control("Day", list(range(1, 8)), default=1, format_func=lambda d: f"{d} {campaign.DAYS[d]}") or 1
    d, w = days[day - 1], campaign.day_world(case, day)
    st.markdown(f"**Changes:** {'; '.join(d['changes'])}. **Closed roads:** {d['closed']}. **Destination:** {d['target']}. "
                f"**Reachable:** {d['reachable']} of {d['V']} locations.")
    l, r = st.columns([3, 2])
    with l:
        map_of(case, w, d["route"], d["route_base"])
    with r:
        if d["trip"]:
            st.markdown(f"**Route** cost **{d['cost']}** over {d['roads_used']} roads (baseline {d['cost_base']} over {d['roads_base']})")
        else:
            st.error("No route to the destination. Trip skipped.", icon=":material/block:")
        if d["loaded"]:
            st.markdown(f"**Load** value **{d['load_value']:,}**, {d['load_weight']:,} of {d['capacity']:,} kg, "
                        f"{len(d['load'])} crates (greedy {d['load_value_base']:,})")
            st.progress(d["load_weight"] / d["capacity"])
        elif d["trip"]:
            st.info("Evacuation day: nothing is loaded.")
        st.markdown(f"**Windows** {d['windows_open']:,} open: value **{d['win_value']:,}** with {len(d['win_ids'])} windows; "
                    f"most windows {d['win_count']} (value-first {d['win_value_base']:,})")
        st.markdown(f"**Alarms** {d['alarms']:,} released by tick {d['last_tick']:,}; priority 9-10 wait "
                    f"**{d['urgent']:.1f}** ticks (first-come {d['urgent_base']:.1f})")
        st.markdown(f"**Radio** phrase of length {len(d['phrase'])}: **{d['hits']}** occurrences")
        st.markdown(f"**Cable** cost **{d['cable']:,}** on {len(d['cable_roads']):,} roads")
        verdict(d["broken"], f"{len(d['checks'])} constraints")
    with st.expander("Text report of this day, and the constraints checked"):
        st.code(campaign.format_day(d), language=None)
        st.dataframe(pd.DataFrame({"constraint": d["checks"]}), hide_index=True, width="stretch")
    l, r = st.columns(2)
    label = [f"Day {x['day']}" for x in days]
    with l:
        bars(pd.DataFrame({"label": label, "engine": [x["load_value"] for x in days],
                           "baseline": [x["load_value_base"] for x in days]}), "load value", "higher")
    with r:
        bars(pd.DataFrame({"label": label, "engine": [x["win_value"] for x in days],
                           "baseline": [x["win_value_base"] for x in days]}), "window value", "higher")
    st.subheader("Planning brief (same on every day)")
    st.dataframe(pd.DataFrame([{"module": b["module"], "decision": b["task"], "status": b["status"], "engine": str(b["value"]),
                                "baseline": "-" if b["baseline"] is None else str(b["baseline"]),
                                "baseline rule": b["baseline_name"] or "-",
                                "checks": "hold" if not b["broken"] else "; ".join(b["broken"])} for b in res["brief"]]),
                 hide_index=True, width="stretch")
    st.download_button("Download the full campaign report", campaign.format_campaign(res), f"campaign_{cid}.txt")

elif page == "Decision modules":
    mod = st.selectbox("Module", ["A. Relief inventory", "B. Route planning", "C. Rescue scheduling", "D. Emergency queue",
                                  "E. Radio logs", "F. Network planning", "G. Chains and cuts", "H. Hard planning questions",
                                  "I. Nearest sites and checksums"])
    k = mod[0]
    try:
        if k == "A":
            cap = st.number_input("Truck capacity (kg)", 0, 100_000, case.capacity)
            dp, t1 = timed(A.knapsack_dp, case.crates, cap)
            gr, t2 = timed(A.greedy_ratio, case.crates, cap)
            compare([("KnapsackDP (primary)", dp, t1), ("GreedyRatio (baseline)", gr, t2)], "value")
            verdict(validation.check_load(case.crates, cap, dp), "Load")
            if not dp.data["crate_ids"]:
                st.warning("No crate fits into this capacity: the truck stays empty.")
            ids_ = set(dp.data["crate_ids"])
            st.dataframe(pd.DataFrame([(c[0], CATS[c[1]], c[2], c[3]) for c in case.crates if c[0] in ids_],
                                      columns=["crate", "category", "weight", "value"]), hide_index=True, width="stretch")
        elif k == "B":
            c1, c2, c3 = st.columns(3)
            src = c1.number_input("From", 0, case.V - 1, 0)
            dst = c2.number_input("To", 0, case.V - 1, case.targets[0])
            shut = c3.multiselect("Closed waves", list(range(len(case.waves))))
            blocked = set().union(*[case.waves[i] for i in shut])
            adj = B.build_adj(case.V, case.roads, blocked)
            got = [(n, *timed(f, adj, case.penalties, src, dst)) for n, f in
                   [("DijkstraHeap (primary)", B.dijkstra), ("BellmanFord (baseline)", B.bellman_ford),
                    ("BFSFewestRoads (simple choice)", B.bfs)]]
            compare(got, "cost")
            d = got[0][1]
            if d.status == INFEASIBLE:
                st.error(f"Location {dst} cannot be reached from {src} with these closures.", icon=":material/block:")
            else:
                verdict(validation.check_route(case.roads, case.penalties, blocked, src, dst, d), "Route")
                st.code(" > ".join(map(str, d.data["path"])), language=None, wrap_lines=True)
            if src == 0:
                map_of(case, {"roads": case.roads, "blocked": blocked, "penalty": case.penalties, "target": dst},
                       d.data["path"], got[2][1].data["path"])
            else:
                st.caption("The map is drawn around the HQ; choose 0 as the start to see it.")
        elif k == "C":
            got = [(n, *timed(f, case.windows)) for n, f in [("WeightedDP (most value)", C.weighted_dp),
                                                             ("GreedyValue (rule of thumb)", C.greedy_value)]]
            compare(got, "value")
            cnt, t = timed(C.earliest_finish, case.windows)
            compare([("EarliestFinish (most windows)", cnt, t)], "windows")
            verdict(validation.check_windows(case.windows, got[0][1], "value"), "Schedule")
            info = {w[0]: w for w in case.windows}
            df = pd.DataFrame([{"plan": n.split(" ")[0], "start": info[i][1], "finish": info[i][2], "window": i, "value": info[i][3]}
                               for n, r, _ in got for i in r.data["window_ids"]])
            st.altair_chart(alt.Chart(df, title="Chosen windows").mark_bar(height=26, stroke="white").encode(
                x=alt.X("start:Q", title="minute of the day", scale=alt.Scale(domain=[0, 1440])), x2="finish",
                y=alt.Y("plan:N", title=None, axis=alt.Axis(labelLimit=200)),
                color=alt.Color("plan:N", legend=alt.Legend(orient="top", title=None), scale=alt.Scale(range=[BASE, ENGINE])),
                tooltip=["window", "start", "finish", "value"]).properties(height=180), width="stretch")
        elif k == "D":
            got = [(n, *timed(f, case.incidents)) for n, f in [("BucketQueue (primary)", D.bucket_queue),
                                                               ("BinaryHeap (baseline)", D.binary_heap),
                                                               ("First come, first served", D.fifo)]]
            compare(got, "alarms released")
            verdict(validation.check_queue(case.incidents, got[0][1]), "Release order")
            o, f = got[0][1].data["order"], got[2][1].data["order"]
            info = {a[0]: a for a in case.incidents}
            rows = []
            for name, order in (("engine", o), ("baseline", f)):
                for p in range(1, 11):
                    ws = [t - info[i][1] for t, i in order if info[i][2] == p]
                    if ws:
                        rows.append({"priority": p, "plan": name, "mean wait": sum(ws) / len(ws)})
            st.altair_chart(alt.Chart(pd.DataFrame(rows), title="Mean wait by priority (baseline: first come, first served)")
                            .mark_bar(cornerRadiusEnd=4).encode(
                x=alt.X("priority:O", axis=alt.Axis(labelAngle=0)), xOffset=alt.XOffset("plan:N", sort=["engine", "baseline"]),
                y=alt.Y("mean wait:Q", title="mean wait (ticks)"),
                color=alt.Color("plan:N", scale=alt.Scale(domain=["engine", "baseline"], range=[ENGINE, BASE]),
                                legend=alt.Legend(orient="top", title=None)),
                tooltip=["priority", "plan", alt.Tooltip("mean wait:Q", format=".1f")]).properties(height=300), width="stretch")
            st.dataframe(pd.DataFrame([(t, i, info[i][2], info[i][1]) for t, i in o[:200]],
                                      columns=["release tick", "alarm", "priority", "arrival"]), hide_index=True, width="stretch")
        elif k == "E":
            p = st.text_input("Phrase to search", case.patterns[2][0]).strip()
            if not p or set(p) - validation.ALPHABET:
                st.warning("Type a phrase of A-Z, 0-9, underscore and hyphen.")
            else:
                r1, t1 = timed(E.kmp, case.log, p)
                r2, t2 = timed(E.naive_search, case.log, p)
                compare([("KMP (primary)", r1, t1), ("NaiveSearch (baseline)", r2, t2)], "occurrences")
                verdict(validation.check_search(case.log, p, r1), "Search")
                pos = r1.data["positions"]
                st.code("positions: " + (", ".join(map(str, pos[:200])) + (" ..." if len(pos) > 200 else "") if pos else "none"),
                        language=None, wrap_lines=True)
            a, b = case.reports
            r1, t1 = timed(E.wagner_fischer, a, b)
            r2, t2 = timed(E.positional_edit, a, b)
            st.subheader("Report comparison")
            compare([("WagnerFischer (primary)", r1, t1), ("PositionalEdit (baseline)", r2, t2)], "edits")
            with st.expander("Edit script"):
                st.dataframe(pd.DataFrame(r1.data["script"], columns=["edit", "position in report_a", "symbol"]),
                             hide_index=True, width="stretch")
            st.subheader("Compact transmission")
            r1, t1 = timed(E.huffman, case.log)
            r2, t2 = timed(E.fixed_code, case.log)
            compare([("Huffman (primary)", r1, t1), ("FixedCode (baseline)", r2, t2)], "bits")
            verdict(validation.check_code(case.log, r1), "Code")
            with st.expander("Code table"):
                st.dataframe(pd.DataFrame(sorted(r1.data["codes"].items(), key=lambda x: (len(x[1]), x[0])),
                                          columns=["symbol", "code"]), hide_index=True, width="stretch")
        elif k == "F":
            shut = st.multiselect("Closed waves", list(range(len(case.waves))))
            blocked = set().union(*[case.waves[i] for i in shut])
            r1, t1 = timed(F.kruskal, case.V, case.roads, blocked)
            r2, t2 = timed(F.prim, case.V, case.roads, blocked)
            compare([("KruskalDSU (primary)", r1, t1), ("PrimHeap (baseline)", r2, t2)], "cable cost")
            if r1.data["reachable"] < case.V:
                st.warning(f"{case.V - r1.data['reachable']} locations are cut off and receive no cable.")
            verdict(validation.check_cable(case.V, case.roads, blocked, 0, r1), "Layout")
            chosen = set(r1.data["road_nos"])
            st.dataframe(pd.DataFrame([(r[0], r[1], r[2], r[4]) for r in case.roads if r[0] in chosen],
                                      columns=["road", "from", "to", "cable cost"]), hide_index=True, width="stretch")
        elif k == "G":
            r1, t1 = timed(G.chain_dp, case.dims)
            r2, t2 = timed(G.chain_greedy, case.dims)
            st.subheader("Pipeline order")
            compare([("ChainDP (primary)", r1, t1), ("LargestDimFirst (baseline)", r2, t2)], "scalar multiplications")
            verdict(validation.check_chain(case.dims, r1), "Bracketing")
            if len(case.dims) <= 61:
                st.code(G.bracketing(case.dims, r1.data["splits"]), language=None, wrap_lines=True)
            st.subheader("Drum cutting")
            L = st.slider("Drum length", 1, len(case.prices), len(case.prices))
            r1, t1 = timed(G.drum_dp, case.prices, L)
            r2, t2 = timed(G.drum_greedy, case.prices, L)
            compare([("DrumDP (primary)", r1, t1), ("BestPerUnit (baseline)", r2, t2)], "price")
            verdict(validation.check_drum(case.prices, L, r1), "Cut")
            st.code("pieces: " + ", ".join(map(str, sorted(r1.data["pieces"], reverse=True)[:100])), language=None, wrap_lines=True)
        elif k == "H":
            n = case.meta["safety_vars"]
            r, t = timed(H.cdcl, n, case.rules)
            st.subheader(f"Safety rules: {n} switches, {len(case.rules)} rules")
            compare([("CDCL", r, t)], "satisfiable")
            verdict(validation.check_assignment(n, case.rules, r), "Assignment")
            if r.status == "OK":
                st.code("".join(map(str, r.data["assignment"])), language=None)
            target = st.number_input("Rations target", 0, 1_000_000, case.meta["rations_target"])
            r, t = timed(H.subset_dp, case.rations, target)
            compare([("SumTable", r, t)], "sum")
            if r.status == INFEASIBLE:
                st.error("Proved: no selection of rations has this sum.", icon=":material/block:")
            else:
                st.code("items: " + ", ".join(map(str, r.data["items"])), language=None, wrap_lines=True)
            st.subheader("Tour")
            r1, t1 = timed(H.solve_tour, case.sites)
            r2, t2 = timed(H.nearest_neighbour, case.sites)
            compare([("HeldKarp (exact)" if r1.data["exact"] else "TwoOpt (not proved optimal)", r1, t1),
                     ("NearestNeighbour (baseline)", r2, t2)], "length")
            tour = r1.data["tour"] + r1.data["tour"][:1]
            df = pd.DataFrame([(i, s, *case.sites[s]) for i, s in enumerate(tour)], columns=["step", "site", "x", "y"])
            st.altair_chart((alt.Chart(df).mark_line(color=ENGINE).encode(x="x:Q", y="y:Q", order="step")
                             + alt.Chart(df).mark_circle(color=ENGINE, size=45).encode(x="x:Q", y="y:Q", tooltip=["site", "step"]))
                            .properties(height=380), width="stretch")
            st.subheader("Sensor cover")
            kk = st.number_input("At most k nodes", 0, case.meta["sensor_nodes"], case.meta["sensor_k"])
            r, t = timed(H.cover_fpt, case.meta["sensor_nodes"], case.sensor_edges, kk, 200_000)
            compare([("CoverFPT", r, t)], "nodes")
            if r.status == INFEASIBLE:
                st.error(f"Proved: {kk} nodes cannot touch every edge.", icon=":material/block:")
            elif r.status == UNKNOWN:
                st.warning("The search budget ran out: the question stays open (no answer is guessed).")
            else:
                verdict(validation.check_cover(case.sensor_edges, kk, r), "Cover")
                st.code("nodes: " + ", ".join(map(str, r.data["nodes"])), language=None, wrap_lines=True)
        else:
            r1, t1 = timed(I.closest_pair, case.sites)
            r2, t2 = timed(I.closest_pair_naive, case.sites)
            st.subheader("Closest sites")
            compare([("ClosestDC (primary)", r1, t1), ("AllPairs (baseline)", r2, t2)], "squared distance")
            verdict(validation.check_pair(case.sites, r1), f"Sites {r1.data['pair'][0]} and {r1.data['pair'][1]}")
            x, y = I.serial_numbers(case.crates)
            st.subheader(f"Checksum product: {len(x)} by {len(y)} digits")
            r1, t1 = timed(I.karatsuba, x, y)
            r2, t2 = timed(I.schoolbook, x, y)
            compare([("Karatsuba (primary)", r1, t1), ("Schoolbook (baseline)", r2, t2)], "product")
            verdict(validation.check_product(x, y, r1), "Product")
            st.text_area("Product", r1.value, height=120)
    except InvalidInput as err:
        st.error(f"Invalid input: {err}")

else:
    res_dir = os.path.join(ROOT, "results")
    path = os.path.join(res_dir, "results.csv")
    if not os.path.exists(path):
        st.info("No measurements yet. Run: python run.py experiments, then python run.py analyse")
        st.stop()
    df = pd.read_csv(path)
    st.caption("Measurements made by python run.py experiments; they do not depend on the selected case.")
    exp = st.selectbox("Experiment", list(df["experiment"].unique()))
    d = df[(df["experiment"] == exp) & (df["status"] == "OK")]
    logy = alt.Scale(type="log")
    algs = list(dict.fromkeys(df[df["experiment"] == exp]["algorithm"]))
    chart = alt.Chart(d).mark_line(point=alt.OverlayMarkDef(size=60, filled=True)).encode(
        x=alt.X("size:Q", scale=alt.Scale(type="log", nice=False)), y=alt.Y("time_s:Q", scale=logy, title="median time (s)"),
        color=alt.Color("algorithm:N", scale=alt.Scale(domain=algs, range=[ENGINE, BASE, "#00b894"]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["algorithm", "instance", "time_s", "time_iqr_s", "ops", "mem_bytes"])
    st.altair_chart(chart.properties(height=380), width="stretch")
    for _, r in df[(df["experiment"] == exp) & (df["status"] != "OK")].iterrows():
        st.warning(f"{r['algorithm']} on {r['instance']}: {r['status']} ({r['note']})")
    st.dataframe(df[df["experiment"] == exp], hide_index=True, width="stretch")
    fits = os.path.join(res_dir, "tables", "fits.csv")
    if os.path.exists(fits):
        st.subheader("Growth fits")
        f = pd.read_csv(fits)
        st.dataframe(f[f["experiment"] == exp[:2]], hide_index=True, width="stretch")
