"""Interface tests with Streamlit's own test runner (skipped when streamlit is not installed)."""
import os

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest   # noqa: E402

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "streamlit_app.py")
PAGES = ["Overview", "Seven-day campaign", "Decision modules", "Experiments"]


def start(case, page):
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.selectbox[0].set_value(case).run()
    return at.sidebar.radio[0].set_value(page).run()


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("case", ["39-04", "39-40", "39-47", "39-48"])
def test_pages_open(case, page):
    assert not start(case, page).exception


@pytest.mark.parametrize("index", range(9))
@pytest.mark.parametrize("case", ["39-00", "39-40"])
def test_modules_open(case, index):
    at = start(case, "Decision modules")
    box = at.main.selectbox[0]
    at = box.set_value(box.options[index]).run()
    assert not at.exception and not [e for e in at.error if "BROKEN" in e.value or ": " in e.value and "Invalid" in e.value]


def phase1_page(page):
    at = AppTest.from_file(APP, default_timeout=200).run()
    at = at.button(key="phase_1").click().run()
    return at.sidebar.radio[0].set_value(page).run()


@pytest.mark.parametrize("page", ["Phase 1 overview", "Data generator", "Validator", "Broken workbooks", "Cases workbook",
                                  "Documents"])
def test_phase1_pages_open(page):
    at = phase1_page(page)
    assert not at.exception and not at.error


def workbook(name):
    folder = os.path.join(os.path.dirname(APP), "..", "data", "iteration1", "validator", "tests")
    with open(os.path.join(folder, name), "rb") as f:
        return name, f.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_phase2_upload():
    """A one-case workbook replaces the dataset; a damaged one is refused with a message."""
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = at.sidebar.file_uploader[0].set_value(workbook("valid_39-00.xlsx")).run()
    assert not at.exception and at.sidebar.selectbox[0].value == "39-00" and len(at.sidebar.selectbox[0].options) == 1
    at = at.sidebar.file_uploader[0].set_value(workbook("broken_39-01_08_missing_sheet.xlsx")).run()
    assert not at.exception and any("cannot be used" in e.value for e in at.error)


def press(at, label):
    at = next(b for b in at.main.button if b.label.startswith(label)).click().run()
    assert not at.exception
    return at


def test_phase1_generator_reproduces_the_workbook():
    at = press(phase1_page("Data generator"), "Run the generator")
    assert any("every cell equals" in s.value for s in at.success)


def test_phase1_validator_passes_the_workbook():
    at = press(phase1_page("Validator"), "Run the validator")
    assert any("PASS: 50 of 50" in s.value for s in at.success)


def test_phase1_broken_workbooks_are_judged_as_expected():
    at = press(phase1_page("Broken workbooks"), "Check all 22")
    assert any("22 of 22" in s.value for s in at.success)


def test_phase1_single_broken_workbook_is_rejected():
    at = press(phase1_page("Broken workbooks"), "Check this workbook")
    assert any("REJECTED" in e.value for e in at.error)


def test_phase1_uploads():
    for name, passes in (("valid_39-00.xlsx", True), ("broken_39-00_02_weight_out_of_range.xlsx", False)):
        at = phase1_page("Validator")
        at = at.file_uploader(key="p1_upload").set_value(workbook(name)).run()
        at = press(at.checkbox[0].check().run(), "Run the validator")
        assert any("PASS" in s.value for s in at.success) == passes
        assert any("REJECTED" in e.value for e in at.error) != passes


def test_switching_phases_back_and_forth():
    at = phase1_page("Documents").button(key="phase_2").click().run()
    assert not at.exception and at.sidebar.radio[0].options == PAGES


def test_infeasible_rations_are_explained():
    at = start("39-00", "Decision modules")
    at.main.selectbox[0].set_value("H. Hard planning questions").run()
    target = next(n for n in at.number_input if n.label == "Rations target")
    at = target.set_value(999_999).run()
    assert any("no selection" in e.value for e in at.error) and not at.exception
