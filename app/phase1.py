"""Phase 1 pages of the interface: the Iteration 1 programs and documents, run and shown as they were submitted.

The generator and the validator are started as separate programs.  They work in a temporary folder, so the
submitted files in data/iteration1 are never changed.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time

import pandas as pd
import streamlit as st
from openpyxl import load_workbook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P1 = os.path.join(ROOT, "data", "iteration1")
TESTS = os.path.join(P1, "validator", "tests")
CASES = os.path.join(P1, "cases.xlsx")
PAGES = ["Phase 1 overview", "Data generator", "Validator", "Broken workbooks", "Cases workbook", "Documents"]
LINE = re.compile(r"^(\S+-\d\d) (PASS|FAIL)", re.M)


def run(*args, timeout=300):
    """(exit code, output, seconds) of one Phase 1 program; code None means it could not finish."""
    t = time.perf_counter()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run([sys.executable, *args], cwd=P1, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip(), time.perf_counter() - t
    except subprocess.TimeoutExpired:
        return None, f"The program was stopped after {timeout} s.", float(timeout)


def validate(path, subset=False):
    return run(os.path.join("validator", "validate.py"), path, *(["--subset"] if subset else []))


def text_of(name):
    with open(os.path.join(P1, name), encoding="utf-8", errors="replace") as f:
        return f.read()


def bytes_of(name):
    with open(os.path.join(P1, name), "rb") as f:
        return f.read()


def rows_of(path):
    wb = load_workbook(path, read_only=True)
    try:
        return {s: list(wb[s].values) for s in wb.sheetnames}
    finally:
        wb.close()


@st.cache_data(show_spinner="Reading cases.xlsx...")
def workbook():
    return rows_of(CASES)


def show_verdict(code, out, seconds):
    cases = LINE.findall(out)
    good = sum(v == "PASS" for _, v in cases)
    if code == 0:
        st.success(f"PASS: {good} of {len(cases)} cases, {seconds:.1f} s", icon=":material/check_circle:")
    elif code is None:
        st.error(out, icon=":material/timer_off:")
    else:
        st.error(f"REJECTED: {good} of {len(cases)} cases pass, {seconds:.1f} s. The broken rules are in the output below.",
                 icon=":material/block:")
    with st.expander("Full validator output", expanded=code != 0):
        st.code(out or "(no output)", language=None, wrap_lines=True)


def overview():
    data = workbook()
    for col, (name, v) in zip(st.columns(4), [("Cases", len(data["cases"]) - 1), ("Sheets", len(data)),
                                              ("Data rows", sum(len(r) - 1 for r in data.values())),
                                              ("Test workbooks", len([f for f in os.listdir(TESTS) if f.endswith(".xlsx")]))]):
        col.metric(name, f"{v:,}")
    st.markdown("Phase 1 built the 50 cases, the generator that writes them, the validator that checks them, and the "
                "proposal of the algorithms. Phase 2 runs on this data. Choose a page on the left to run or read each part.")
    head, *rows = data["cases"]
    st.dataframe(pd.DataFrame(rows, columns=head), hide_index=True, width="stretch")


def generator():
    st.markdown("Runs `generator/generate.py`. The submitted workbook uses the group seed **39**. The result goes to a "
                "temporary folder and is compared with the submitted `cases.xlsx` cell by cell.")
    seed = st.number_input("Seed", 1, 9999, 39)
    if st.button("Run the generator", type="primary", icon=":material/play_arrow:"):
        with st.spinner("Generating 50 cases, about 10 seconds..."), tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cases.xlsx")
            code, out, sec = run(os.path.join("generator", "generate.py"), "--seed", str(int(seed)), "--out", path)
            made = code == 0 and os.path.exists(path)
            same = made and rows_of(path) == workbook()
            blob = open(path, "rb").read() if made else None
        st.session_state["p1_gen"] = (int(seed), code, out, sec, same, blob)
    if "p1_gen" in st.session_state:
        used, code, out, sec, same, blob = st.session_state["p1_gen"]
        if blob is None:
            st.error(f"The generator did not finish for seed {used}.", icon=":material/error:")
        elif same:
            st.success(f"Seed {used}, {sec:.1f} s: every cell equals the submitted cases.xlsx.", icon=":material/check_circle:")
        else:
            st.info(f"Seed {used}, {sec:.1f} s: a new workbook, different from the submitted one.")
        if blob:
            st.download_button("Download the generated workbook", blob, f"cases_seed_{used}.xlsx")
        with st.expander("Generator output", expanded=blob is None):
            st.code(out or "(no output)", language=None)


def validator():
    st.markdown("Runs `validator/validate.py`, which recomputes everything and checks the rules V1 to V8.")
    up = st.file_uploader("Check another workbook instead (optional)", type="xlsx", key="p1_upload")
    subset = st.checkbox("The workbook holds only some of the cases (skip the 50-case and variety rules)") if up else False
    if st.button("Run the validator", type="primary", icon=":material/play_arrow:"):
        with st.spinner("Validating, about 15 seconds..."), tempfile.TemporaryDirectory() as tmp:
            path, name = CASES, "the submitted cases.xlsx"
            if up:
                path, name = os.path.join(tmp, "upload.xlsx"), up.name
                with open(path, "wb") as f:
                    f.write(up.getvalue())
            st.session_state["p1_val"] = (name, *validate(path, subset))
    if "p1_val" in st.session_state:
        name, code, out, sec = st.session_state["p1_val"]
        st.subheader(f"Result for {name}")
        show_verdict(code, out, sec)


def broken():
    files = sorted(f for f in os.listdir(TESTS) if f.endswith(".xlsx"))
    st.markdown("The validator must accept the valid workbooks and reject every broken copy.")
    one = st.selectbox("Workbook", files)
    a, b = st.columns(2)
    if a.button("Check this workbook", icon=":material/play_arrow:", width="stretch"):
        with st.spinner("Validating..."):
            st.session_state["p1_one"] = (one, *validate(os.path.join(TESTS, one), True))
    if b.button(f"Check all {len(files)}", type="primary", icon=":material/playlist_play:", width="stretch"):
        bar, rows = st.progress(0.0), []
        for i, f in enumerate(files):
            bar.progress(i / len(files), f"Checking {f}")
            code, _, sec = validate(os.path.join(TESTS, f), True)
            want, got = ("PASS" if f.startswith("valid") else "FAIL"), {0: "PASS", None: "TIMEOUT"}.get(code, "FAIL")
            rows.append({"workbook": f, "expected": want, "got": got, "as expected": want == got, "time (s)": round(sec, 2)})
        bar.empty()
        st.session_state["p1_all"] = rows
    if "p1_one" in st.session_state:
        name, code, out, sec = st.session_state["p1_one"]
        st.subheader(name)
        show_verdict(code, out, sec)
    if "p1_all" in st.session_state:
        rows = st.session_state["p1_all"]
        good = sum(r["as expected"] for r in rows)
        (st.success if good == len(rows) else st.error)(f"{good} of {len(rows)} workbooks judged as expected")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def sheets():
    data = workbook()
    a, b = st.columns(2)
    name = a.selectbox("Sheet", list(data))
    head, *rows = data[name]
    cid = b.selectbox("Case", ["all"] + list(dict.fromkeys(r[0] for r in rows)))
    rows = [r for r in rows if cid == "all" or r[0] == cid]
    st.caption(f"{len(rows):,} rows" + (", the first 5,000 are shown" if len(rows) > 5000 else ""))
    st.dataframe(pd.DataFrame(rows[:5000], columns=head), hide_index=True, width="stretch")
    st.download_button("Download cases.xlsx", bytes_of("cases.xlsx"), "cases.xlsx")
    st.caption("SHA-256 " + hashlib.sha256(bytes_of("cases.xlsx")).hexdigest())


def documents():
    for col, (label, name) in zip(st.columns(2), [("Download the proposal (PDF)", "Proposal.pdf"),
                                                  ("Download the approach note (PDF)", "Appoarch_note.pdf")]):
        col.download_button(label, bytes_of(name), name, icon=":material/download:", width="stretch")
    tabs = st.tabs(["Validation report", "Approach note", "Data summary", "Members and repository"])
    tabs[0].code(text_of("validation_report.txt"), language=None, height=520)
    tabs[1].markdown(text_of("approach.md"))
    tabs[2].code(text_of(os.path.join("docs", "data_summary.txt")), language=None, height=520)
    tabs[3].code(text_of("members.txt") + "\n\n" + text_of("repository.txt"), language=None)


def show(page):
    st.header(f"Phase 1: {page if page != PAGES[0] else 'data and proposal'}", divider="gray")
    missing = [f for f in ("cases.xlsx", os.path.join("generator", "generate.py"), os.path.join("validator", "validate.py"))
               if not os.path.exists(os.path.join(P1, f))]
    if missing:
        st.error("Phase 1 files are missing from data/iteration1: " + ", ".join(missing), icon=":material/error:")
        return
    dict(zip(PAGES, (overview, generator, validator, broken, sheets, documents)))[page]()
