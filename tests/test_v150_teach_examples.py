"""T06 / V15-PF14: synthetic learning datasets and worked examples.

- generators are byte-pinned to the committed CSVs (tests/fixtures/v150/V15-PF14/data);
- the expected values shipped with the app equal the independent native-R reference (examples_reference.R output);
- every worked example runs through the actual production route and every checked cell equals the native-R value;
- every registry analysis has at least one worked example; no example touches a user project.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from statexplore.analysis.builders import BY_KEY, SPECS
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X

FIX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF14"
REL, ABS = 1e-7, 1e-10


@pytest.mark.parametrize("ds_id", sorted(D.DATASETS))
def test_T06_dataset_generator_is_byte_pinned(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (FIX / "data" / f"{ds_id}.csv").read_bytes()


@pytest.mark.parametrize("ds_id", sorted(D.DATASETS))
def test_T06_dataset_is_documented_and_synthetic(ds_id):
    s = D.DATASETS[ds_id]
    assert s.title and s.design and s.truth and s.seed and s.domain in ("nursing", "clinical", "general")
    df = s.frame()
    assert 20 <= len(df) <= 500                                  # modest size
    for name, v in s.variables.items():
        assert v.label and v.type in D._MEASURE and v.role
    assert "Synthetic" in D.SYNTHETIC_NOTICE
    if ds_id.startswith("ds.invalid_"):
        assert s.invalid


def test_T06_nursing_and_general_examples_present():
    doms = {s.domain for s in D.DATASETS.values()}
    assert {"nursing", "general", "clinical"} <= doms
    ids = set(D.DATASETS)
    for need in ("ds.pain_prepost", "ds.wards", "ds.mobility_long", "ds.staff_survey", "ds.missing",
                 "ds.invalid_sparse", "ds.invalid_coding", "ds.invalid_leakage", "ds.invalid_structural"):
        assert need in ids


def test_T06_shipped_expected_equals_native_R_reference():
    ref = json.loads((FIX / "examples_expected.json").read_text(encoding="utf-8"))
    assert X.expected() == ref
    assert set(ref) == set(X.EXAMPLES)


def test_T06_every_registry_analysis_has_a_worked_example():
    keyed = {e.key for e in X.EXAMPLES.values() if e.surface == "registry"}
    missing = [s.key for s in SPECS if s.key not in keyed]
    assert missing == []


@pytest.mark.parametrize("eid", sorted(X.EXAMPLES))
def test_T06_example_checks_reference_expected_values(eid):
    e = X.EXAMPLES[eid]
    chks = X.checks(eid)
    assert chks, f"{eid} has no checked cells"
    exp = X.expected()[eid]
    assert {c.name for c in chks} <= set(exp)
    assert e.steps and e.narrative
    if e.surface == "registry":
        assert e.key in BY_KEY and e.dataset in D.DATASETS and e.lesson.startswith("method.")
    else:
        assert e.surface == "power" and e.lesson.startswith("power.") and e.dataset == ""


@pytest.mark.parametrize("eid", sorted(k for k, e in X.EXAMPLES.items() if e.surface == "power"))
def test_T06_V15_PF14_power_example_matches_native_R(eid):
    e = X.EXAMPLES[eid]
    rep = X.power_report(e)
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_power_cell(rep, c)
        if c.kind == "count":
            assert got == exp[c.name], (eid, c.name, got, exp[c.name])
        else:
            assert got == pytest.approx(exp[c.name], rel=REL, abs=ABS), (eid, c.name, got, exp[c.name])


def test_T06_every_power_design_has_a_worked_example():
    from statexplore.design.power import DESIGNS

    assert set(DESIGNS) <= {e.key for e in X.EXAMPLES.values() if e.surface == "power"}


@pytest.mark.r
@pytest.mark.parametrize("eid", sorted(k for k, e in X.EXAMPLES.items() if e.surface == "registry"))
def test_T06_V15_PF14_worked_example_matches_native_R(eid, r_session, tmp_path):
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.schema import Status

    e = X.EXAMPLES[eid]
    ds = D.to_dataset(e.dataset, tmp_path)
    res, _ = run_analysis(r_session, ds, BY_KEY[e.key], e.variables, dict(e.options))
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        want = exp[c.name]
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        rel = X.TOLERANCE.get(eid, (REL, ""))[0]
        assert got == pytest.approx(want, rel=rel, abs=ABS), (eid, c.name, got, want)
