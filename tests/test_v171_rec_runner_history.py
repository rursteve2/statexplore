"""v1.7.1 REC (V171-05, review finding R164-05): the classification of the 14 recorded red runner tests, repeated.

tools/fq171/r164_05_matrix.py holds one behavioural check per test and runs it on the OLD runner code (the text of the published
v1.5.1 runner body, which the bound v1.6.3 runner carries unchanged, and the preflight of tools/fq163) and on the successor
modules. Here: every check that needs no psutil on the old code (the three others are run with the qualification interpreter;
docs/v1.7.1/R164_05.md), the class table against the recorded document, and red controls of the harness itself."""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
HERE_ONLY = "measured_depth"      # repeated by tests/test_v164_runner.py (a full nested assembly)


def _tool():
    spec = importlib.util.spec_from_file_location("_sx171_r16405", ROOT / "tools" / "fq171" / "r164_05_matrix.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MX = _tool()


@pytest.fixture(scope="module")
def old():
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    return MX.Old(F151_ZIP)


@pytest.mark.parametrize("name", [k for k in MX.EXPECTED if k != HERE_ONLY and k not in MX.NEEDS_PSUTIL_OLD])
def test_R164_05_old_code_behaves_as_classified(name, old, tmp_path):
    kind = MX.EXPECTED[name][0]
    r = MX.run_check(old, name, tmp_path, F151_ZIP)
    assert r["outcome"] == MX.OUTCOME[kind][0], r
    if kind == "REPRODUCES_DEFECT":
        assert r["detail"] and not any("check not valid" in d for d in r["detail"]), r


@pytest.mark.parametrize("name", [k for k in MX.EXPECTED if k != HERE_ONLY])
def test_R164_05_successor_modules_behave(name, tmp_path):
    r = MX.run_check(MX.New(), name, tmp_path, F151_ZIP)
    assert r == {"outcome": "BEHAVES", "detail": []}


def test_R164_05_classes_cover_exactly_the_14_recorded_tests_and_the_document():
    src = (ROOT / "tests" / "test_v164_runner.py").read_text(encoding="utf-8")
    ids = [t for _k, t in MX.EXPECTED.values()]
    assert len(ids) == len(set(ids)) == 14
    later = {"test_FREEZE163_03_unrecorded_retry_folder_under_sealed_attempt_is_reported_R164_06",
             "test_FREEZE163_03_stale_partial_is_recorded_and_does_not_block_sealing_R164_07",     # added after the recorded run
             "test_FREEZE163_02_short_workspace_rule_on_any_system"}                                   # v1.8.0 successor
    names = {re.sub(r"\[.*", "", t.split("::")[1]) for t in ids}
    assert names | later == set(re.findall(r"^def (test_\w+)\(", src, re.M))
    count = {c: sum(k == c for k, _t in MX.EXPECTED.values()) for c in MX.OUTCOME}
    assert count == {"REPRODUCES_DEFECT": 6, "CONTROL": 4, "NEW_CAPABILITY": 4}
    doc = (ROOT / "docs" / "v1.7.1" / "R164_05.md").read_text(encoding="utf-8")
    label = {"REPRODUCES_DEFECT": "reproduces the defect", "CONTROL": "control", "NEW_CAPABILITY": "new capability"}
    rows = [ln for ln in doc.splitlines() if ln.startswith("| `...")]
    assert len(rows) == 14
    for kind, t in MX.EXPECTED.values():
        short = re.sub(r"^test_FREEZE163_0[23]_(v163_kit_)?", "", t.split("::")[1])
        hit = [r for r in rows if f"_{short}`" in r]
        assert len(hit) == 1 and f"| {label[kind]} |" in hit[0], (t, hit)
    # the recorded history is not rewritten: the v1.7.0 row and the v1.6.4 document still state the old wording
    reg = (ROOT / "docs" / "v1.7.0" / "defect_register_v1.7.0.csv").read_text(encoding="utf-8")
    assert '"R164-05","REVIEW_FINDING","P3"' in reg and '"DISCLOSED","v1.6.4 milestone review' in reg
    assert "red-by-absence" in (ROOT / "docs/v1.7.0/v1.6.4/RUNNER_v1.6.4.md").read_text(encoding="utf-8")


def test_R164_05_red_controls_of_the_harness(old, tmp_path, monkeypatch):
    """A wrong ZIP is refused; absence is never reported as a defect; a broken successor is seen as WRONG."""
    fake = tmp_path / "x.zip"; fake.write_bytes(b"x")
    with pytest.raises(SystemExit, match="not the published"):
        MX.Old(fake)
    for name, (kind, _t) in MX.EXPECTED.items():
        if kind == "NEW_CAPABILITY":
            assert MX.run_check(old, name, tmp_path / "c", F151_ZIP)["outcome"] == "NO_COUNTERPART"
    new = MX.New()
    monkeypatch.setattr(new, "seal", lambda e, z: new.P.seal_evidence(e, z) and [])         # a late write kept silent
    assert MX.run_check(new, "late_writer", tmp_path / "r", F151_ZIP)["outcome"] == "WRONG"
