"""Data loader.  Reads the dataset as one CSV per sheet (the master-dataset form) or as one .xlsx.

Also: tier samples, pooling (Section 4.3) and synthetic connected networks.
"""
import csv
import hashlib
import json
import os
import random
from dataclasses import dataclass, field

from .core import DataError

GROUP_SEED = 39
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.environ.get("LIFELINE_DATA", os.path.join(ROOT, "data", "master"))

SHEETS = {
    "cases": "case_id group_seed case_no tier scenario capacity target_0 target_1 target_2 edit_bound "
             "tour_length sensor_nodes sensor_k safety_vars rations_target",
    "crates": "case_id crate_id cat weight value expiry serial",
    "locations": "case_id loc_id type penalty",
    "roads": "case_id road_no u v minutes cable",
    "waves": "case_id wave_no road_no",
    "radio_log": "case_id part text",
    "radio_patterns": "case_id pattern_no pattern count",
    "radio_reports": "case_id report_a report_b",
    "windows": "case_id window_id start finish value",
    "incidents": "case_id alarm_id tick priority",
    "sites": "case_id site_no x y",
    "tour": "case_id step site_no",
    "pipeline_dims": "case_id idx dim",
    "drum_prices": "case_id length price",
    "sensor_edges": "case_id u v",
    "sensor_cover": "case_id node",
    "safety_rules": "case_id rule_no lit_1 lit_2 lit_3",
    "safety_planted": "case_id switch value",
    "rations": "case_id item value planted",
    "claims": "case_id cargo_opt window_count_opt window_value_opt drum_opt tour_opt cover_min",
}
SHEETS = {k: v.split() for k, v in SHEETS.items()}
TEXT = {"case_id", "tier", "type", "text", "pattern", "report_a", "report_b"}


@dataclass
class Case:
    case_id: str
    meta: dict
    crates: list = field(default_factory=list)      # (crate_id, cat, weight, value, expiry, serial)
    locations: list = field(default_factory=list)   # (loc_id, type, penalty)
    roads: list = field(default_factory=list)       # (road_no, u, v, minutes, cable)
    waves: list = field(default_factory=list)       # list of sets of road_no
    log: str = ""
    patterns: list = field(default_factory=list)    # (pattern, count)
    reports: tuple = ("", "")
    windows: list = field(default_factory=list)     # (window_id, start, finish, value)
    incidents: list = field(default_factory=list)   # (alarm_id, tick, priority)
    sites: list = field(default_factory=list)       # (x, y)
    tour: list = field(default_factory=list)
    dims: list = field(default_factory=list)
    prices: list = field(default_factory=list)      # prices[j-1] = price of length j
    sensor_edges: list = field(default_factory=list)
    sensor_cover: list = field(default_factory=list)
    rules: list = field(default_factory=list)       # (l1, l2, l3)
    safety_planted: list = field(default_factory=list)
    rations: list = field(default_factory=list)
    rations_planted: list = field(default_factory=list)
    claims: dict = None

    @property
    def tier(self):
        return self.meta["tier"]

    @property
    def capacity(self):
        return self.meta["capacity"]

    @property
    def targets(self):
        return [self.meta["target_0"], self.meta["target_1"], self.meta["target_2"]]

    @property
    def V(self):
        return len(self.locations)

    @property
    def penalties(self):
        return [p for _, _, p in self.locations]


def _convert(sheet, header, raw, line):
    if len(raw) != len(header):
        raise DataError(f"{sheet} row {line}: {len(raw)} cells, expected {len(header)}")
    out = []
    for col, cell in zip(header, raw):
        if col in TEXT:
            if not isinstance(cell, str):
                raise DataError(f"{sheet} row {line}: {col} must be text, got {cell!r}")
            out.append(cell)
        elif type(cell) is int:
            out.append(cell)
        else:
            try:
                if not isinstance(cell, str) or cell.strip() != cell or "_" in cell:
                    raise ValueError
                out.append(int(cell))
            except ValueError:
                raise DataError(f"{sheet} row {line}: {col} must be an integer, got {cell!r}") from None
    return tuple(out)


def _rows_csv(folder, sheet, header):
    path = os.path.join(folder, sheet + ".csv")
    if not os.path.exists(path):
        raise DataError(f"missing file {path}")
    with open(path, newline="", encoding="ascii") as f:
        rd = csv.reader(f)
        head = next(rd, None)
        if head != header:
            raise DataError(f"{sheet}.csv: header is {head}, expected {header}")
        for line, raw in enumerate(rd, 2):
            yield _convert(sheet, header, raw, line)


def _rows_xlsx(wb, sheet, header):
    if sheet not in wb.sheetnames:
        raise DataError(f"missing sheet {sheet}")
    it = wb[sheet].iter_rows(values_only=True)
    head = list(next(it, ()))
    if head != header:
        raise DataError(f"{sheet}: header is {head}, expected {header}")
    for line, raw in enumerate(it, 2):
        yield _convert(sheet, header, raw, line)


def load(path=None):
    """Return {case_id: Case} in master order.  `path` is a CSV folder or an .xlsx file."""
    path = str(path or DATA_DIR)
    if path.lower().endswith(".xlsx"):
        from openpyxl import load_workbook        # file handling only
        try:
            wb = load_workbook(path, read_only=True)
        except Exception as e:
            raise DataError(f"cannot open {path}: {e}") from e

        def get(s):
            return _rows_xlsx(wb, s, SHEETS[s])
    else:
        wb = None

        def get(s):
            return _rows_csv(path, s, SHEETS[s])
    try:
        return _assemble(get)
    finally:
        if wb is not None:
            wb.close()


def _assemble(get):
    cases = {}
    for row in get("cases"):
        meta = dict(zip(SHEETS["cases"], row))
        if meta["case_id"] in cases:
            raise DataError(f"cases: duplicate case_id {meta['case_id']}")
        cases[meta["case_id"]] = Case(meta["case_id"], meta)

    def each(sheet, consecutive_from=None):
        """Rows with their case.  With consecutive_from, the second column must count up without gaps."""
        expected = {}
        for row in get(sheet):
            c = cases.get(row[0])
            if c is None:
                raise DataError(f"{sheet}: unknown case_id {row[0]}")
            if consecutive_from is not None:
                want = expected.get(row[0], consecutive_from)
                if row[1] != want:
                    raise DataError(f"{sheet}: case {row[0]} has {row[1]} where {want} was expected")
                expected[row[0]] = want + 1
            yield c, row[1:]

    for name, first in (("crates", 1), ("locations", 0), ("roads", 0), ("windows", 1),
                        ("incidents", 1), ("sensor_edges", None)):
        for c, r in each(name, first):
            getattr(c, name).append(r)
    # The sheet rules do not fix the first wave_no (our generator starts at 1) while the calendar says
    # "wave 0": the distinct wave numbers, in ascending order, become waves 0, 1, 2, ...
    waves = {}
    for c, (w, r) in each("waves"):
        waves.setdefault(c.case_id, {}).setdefault(w, set()).add(r)
    for cid, by_no in waves.items():
        cases[cid].waves = [by_no[w] for w in sorted(by_no)]
    for c, (_, text) in each("radio_log", 1):
        c.log += text
    for c, (_, p, n) in each("radio_patterns", 0):
        c.patterns.append((p, n))
    for c, r in each("radio_reports"):
        c.reports = r
    for c, (_, x, y) in each("sites", 0):
        c.sites.append((x, y))
    for c, (_, s) in each("tour"):
        c.tour.append(s)
    for c, (_, d) in each("pipeline_dims", 0):
        c.dims.append(d)
    for c, (_, p) in each("drum_prices", 1):
        c.prices.append(p)
    for c, (v,) in each("sensor_cover"):
        c.sensor_cover.append(v)
    for c, (_, a, b, d) in each("safety_rules"):
        c.rules.append((a, b, d))
    for c, (_, v) in each("safety_planted", 1):
        c.safety_planted.append(v)
    for c, (_, v, p) in each("rations", 0):
        c.rations.append(v)
        c.rations_planted.append(p)
    for c, r in each("claims"):
        c.claims = dict(zip(SHEETS["claims"][1:], r))
    return cases


def export_master(xlsx, folder, version):
    """Write one CSV per sheet plus manifest.json with the SHA-256 of every file."""
    from openpyxl import load_workbook
    os.makedirs(folder, exist_ok=True)
    wb = load_workbook(xlsx, read_only=True)
    manifest = {"version": version, "source": os.path.basename(xlsx),
                "source_sha256": file_sha256(xlsx), "files": {}}
    for s, header in SHEETS.items():
        path = os.path.join(folder, s + ".csv")
        with open(path, "w", newline="", encoding="ascii") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(_rows_xlsx(wb, s, header))
        manifest["files"][s + ".csv"] = file_sha256(path)
    wb.close()
    with open(os.path.join(folder, "manifest.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(manifest, f, indent=1)
    return manifest


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(folder=None):
    """Return the list of files whose checksum differs from manifest.json (empty = intact)."""
    folder = folder or DATA_DIR
    path = os.path.join(folder, "manifest.json")
    if not os.path.exists(path):
        return ["manifest.json missing"]
    with open(path, encoding="ascii") as f:
        man = json.load(f)
    return [n for n, h in man["files"].items()
            if not os.path.exists(os.path.join(folder, n)) or file_sha256(os.path.join(folder, n)) != h]


# ------------------------------------------------------------------ samples and pools (Section 4.3)

def sample(cases, tier, n, seed=GROUP_SEED):
    """Cases of a tier at positions s mod 7, s mod 7 + 7, ... in master order; the first n."""
    return [c for c in cases.values() if c.tier == tier][seed % 7::7][:n]


def _take(cases, attr, n):
    """Consecutive master cases from case 40 on (tier L, then X), wrapping to the start, until n elements."""
    order = list(cases.values())
    cut = next((i for i, c in enumerate(order) if c.tier == "L"), 0)
    got, out = 0, []
    for c in order[cut:] + order[:cut]:
        if got >= n:
            break
        out.append(c)
        got += len(getattr(c, attr))
    if got < n:
        raise DataError(f"pool of {attr} holds only {got} elements, {n} requested")
    return out


def pool_crates(cases, n):
    out = []
    for c in _take(cases, "crates", n):
        for r in c.crates:
            out.append((len(out) + 1,) + r[1:])
    return out[:n]


def pool_windows(cases, n):
    out = []
    for i, c in enumerate(_take(cases, "windows", n)):
        for _, s, f, v in c.windows:
            out.append((len(out) + 1, s + 1440 * i, f + 1440 * i, v))
    return out[:n]


def pool_incidents(cases, n):
    out, shift = [], 0
    for c in _take(cases, "incidents", n):
        for _, t, p in c.incidents:
            out.append((len(out) + 1, t + shift, p))
        shift = out[-1][1] + 1
    return out[:n]


def pool_sites(cases, n):
    out = []
    for i, c in enumerate(_take(cases, "sites", n)):
        dx, dy = 1000 * (i % 100), 1000 * (i // 100)
        out += [(x + dx, y + dy) for x, y in c.sites]
    return out[:n]


def pool_log(cases, n):
    return "_".join(c.log for c in _take(cases, "log", n))[:n]


def pool_concat(cases, attr, n):
    """Plain concatenation (pipeline dims, drum prices)."""
    out = []
    for c in _take(cases, attr, n):
        out += getattr(c, attr)
    return out[:n]


def synthetic_network(V, E, seed=GROUP_SEED):
    """Random spanning tree plus extra roads.  Returns (roads, penalties); location 0 is the HQ."""
    if V < 1 or E < V - 1 or E > V * (V - 1) // 2:
        raise DataError(f"no connected simple network with V={V}, E={E}")
    rng = random.Random(seed * 1_000_003 + V * 31 + E)
    seen, pairs = set(), []
    for v in range(1, V):
        u = rng.randrange(v)
        seen.add((u, v))
        pairs.append((u, v))
    while len(pairs) < E:
        u, v = rng.randrange(V), rng.randrange(V)
        if u > v:
            u, v = v, u
        if u != v and (u, v) not in seen:
            seen.add((u, v))
            pairs.append((u, v))
    roads = [(i, u, v, rng.randint(1, 60), rng.randint(1, 100)) for i, (u, v) in enumerate(pairs)]
    return roads, [0] + [rng.choice((0, 1, 2, 4, 6)) for _ in range(V - 1)]


def synthetic_safety(n, ratio, seed=GROUP_SEED, planted=True):
    """Random 3-literal rules on n switches; satisfiable by construction when planted."""
    rng = random.Random(seed * 7919 + n * 101 + int(ratio * 100) + (0 if planted else 1))
    truth = [rng.random() < 0.5 for _ in range(n)]
    rules = []
    while len(rules) < round(n * ratio):
        vs = rng.sample(range(1, n + 1), 3)
        r = tuple(v if rng.random() < 0.5 else -v for v in vs)
        if not planted or any(truth[abs(x) - 1] == (x > 0) for x in r):
            rules.append(r)
    return rules
