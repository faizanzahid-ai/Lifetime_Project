"""LIFELINE command line.

python run.py all                     verify data, run tests, fault injection, campaigns, experiments, plots, report
python run.py list                    list the cases
python run.py campaign 39-40 [...]    seven-day campaign on one or more cases
python run.py day 39-47 3             one day of a campaign
python run.py campaigns               the six report cases, written to results/
python run.py verify                  checksums, case validation and the tier-S claims
python run.py test | faults           test suite | fault-injection tests
python run.py experiments [family]    measurements (several minutes to over an hour)
python run.py analyse | report        fits, tables and plots | report.pdf
python run.py export data/iteration1/cases.xlsx   rebuild data/master from a workbook
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "src"))

from lifeline import campaign, loader, validation                         # noqa: E402
from lifeline.core import DataError, InvalidInput                         # noqa: E402
from lifeline.modules import (a_inventory as A, c_windows as C, g_chains as G, h_hard as H)   # noqa: E402

CAMPAIGN_CASES = ["39-04", "39-24", "39-40", "39-43", "39-47", "39-48"]   # S, M, L, L, trap, trap
RESULTS = os.path.join(ROOT, "results")


def verify(cases):
    bad = 0
    changed = loader.verify_manifest()
    print("dataset checksums:", "intact" if not changed else f"CHANGED {changed}")
    bad += len(changed)
    for c in cases.values():
        p = validation.validate_case(c)
        if p:
            bad += 1
            print(c.case_id, "REJECTED", p[:3])
    print(f"{len(cases)} cases validated")
    n = ok = 0
    for c in cases.values():
        if c.claims:
            got = {"cargo_opt": A.knapsack_dp(c.crates, c.capacity).value,
                   "window_count_opt": C.earliest_finish(c.windows).value,
                   "window_value_opt": C.weighted_dp(c.windows).value,
                   "drum_opt": G.drum_dp(c.prices).value, "tour_opt": H.held_karp(c.sites).value,
                   "cover_min": H.cover_minimum(c.meta["sensor_nodes"], c.sensor_edges).value}
            for k, v in got.items():
                n += 1
                ok += v == c.claims[k]
                if v != c.claims[k]:
                    print(c.case_id, k, "claim", c.claims[k], "engine", v)
    print(f"tier-S claims reproduced: {ok}/{n}")
    return bad + n - ok


def script(*args):
    return subprocess.call([sys.executable, *args], cwd=ROOT)


def campaigns(cases):
    out = os.path.join(RESULTS, "campaign")
    os.makedirs(out, exist_ok=True)
    everything = []
    for cid in CAMPAIGN_CASES:
        res = campaign.run_campaign(cases[cid])
        everything.append(res)
        with open(os.path.join(out, f"campaign_{cid}.txt"), "w", encoding="ascii", newline="\n") as f:
            f.write(campaign.format_campaign(res) + "\n")
        print(cid, res["summary"])
    with open(os.path.join(out, "campaigns.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(everything, f)
    return sum(len(r["summary"]["broken"]) for r in everything)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--data", help="CSV folder or .xlsx file (default: data/master)")
    a = ap.parse_args(argv)
    if a.command == "export":
        if not a.args:
            raise InvalidInput("usage: python run.py export <workbook.xlsx> [version]")
        man = loader.export_master(a.args[0], loader.DATA_DIR, a.args[1] if len(a.args) > 1 else "group39-local-1")
        print("exported", len(man["files"]), "files, version", man["version"])
        return 0
    if a.command == "test":
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=ROOT, stdout=subprocess.PIPE, text=True)
        print(p.stdout)
        with open(os.path.join(RESULTS, "test_summary.txt"), "w", newline="\n") as f:
            f.write((p.stdout.strip().splitlines() or ["no output"])[-1] + "\n")
        return p.returncode
    if a.command == "faults":
        return script("tests/fault_injection.py")
    if a.command == "experiments":
        return script("experiments/run_experiments.py", *a.args)
    if a.command == "analyse":
        return script("experiments/analyse.py")
    if a.command == "report":
        return script("experiments/build_report.py")
    cases = loader.load(a.data)
    if a.command == "list":
        for c in cases.values():
            print(f"{c.case_id}  tier {c.tier}  study {c.meta['scenario']}  crates {len(c.crates):5}  "
                  f"locations {c.V:5}  roads {len(c.roads):5}  windows {len(c.windows):5}  alarms {len(c.incidents):5}")
        return 0
    if a.command == "verify":
        return 1 if verify(cases) else 0
    if a.command == "campaigns":
        return 1 if campaigns(cases) else 0
    if a.command in ("campaign", "day"):
        ids = a.args[:1] if a.command == "day" else a.args
        if not ids or (a.command == "day" and len(a.args) != 2):
            raise InvalidInput("usage: campaign <case_id> ... | day <case_id> <1-7>")
        broken = 0
        for cid in ids:
            if cid not in cases:
                raise InvalidInput(f"unknown case_id {cid!r}; python run.py list shows the cases")
            if a.command == "day":
                if not a.args[1].isdigit():
                    raise InvalidInput("the day must be a number from 1 to 7")
                problems = validation.validate_case(cases[cid])
                if problems:
                    raise InvalidInput(f"case {cid} rejected: " + "; ".join(problems[:5]))
                d = campaign.run_day(cases[cid], int(a.args[1]))
                print(campaign.format_day(d))
                broken += len(d["broken"])
            else:
                res = campaign.run_campaign(cases[cid])
                print(campaign.format_campaign(res))
                broken += len(res["summary"]["broken"])
        return 1 if broken else 0
    if a.command == "all":
        steps = [("verify", lambda: verify(cases)), ("test", lambda: main(["test"])),
                 ("faults", lambda: main(["faults"])), ("campaigns", lambda: campaigns(cases)),
                 ("experiments", lambda: main(["experiments"])), ("analyse", lambda: main(["analyse"])),
                 ("report", lambda: main(["report"]))]
        failed = []
        for name, fn in steps:
            print(f"--- {name}", flush=True)
            if fn():
                failed.append(name)
        print("finished;", f"FAILED steps: {failed}" if failed else "every step passed")
        return 1 if failed else 0
    raise InvalidInput(f"unknown command {a.command!r}; python run.py --help")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (DataError, InvalidInput) as e:
        print("error:", e, file=sys.stderr)
        sys.exit(2)
