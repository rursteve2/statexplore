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

# v1.6.0 (integration ifix, documented in docs/v1.6.0/WS_IFIX_NOTES.md): the three tests below were tied to the
# immutable V15-PF14 fixture and to the whole registry, so every v1.6.0 dataset / analysis failed them. They are kept
# as HISTORICAL checks of the v1.5.0 subset (the V15-PF14 datasets, examples and inherited registry keys, unchanged);
# the v1.6.0 additions are checked against tests/fixtures/v160/PF127_registry by tests/test_v160_ifix_teach.py.
V15_DATASETS = ("ds.education", "ds.invalid_coding", "ds.invalid_leakage", "ds.invalid_sparse", "ds.invalid_structural",
                "ds.missing", "ds.mobility_long", "ds.mobility_wide", "ds.pain_prepost", "ds.scale_items",
                "ds.staff_survey", "ds.wards")


def _v15_ref() -> dict:
    return json.loads((FIX / "examples_expected.json").read_text(encoding="utf-8"))


def _inherited_spec_keys() -> list[str]:
    from statexplore import extensions as _ext

    added = {s.key for _, specs in _ext._values("ANALYSIS_SPECS") for s in specs}
    return [s.key for s in SPECS if s.key not in added]


@pytest.mark.parametrize("ds_id", V15_DATASETS)
def test_T06_dataset_generator_is_byte_pinned(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (FIX / "data" / f"{ds_id}.csv").read_bytes()


@pytest.mark.parametrize("ds_id", sorted(D.DATASETS))
def test_T06_dataset_is_documented_and_synthetic(ds_id):
    s = D.DATASETS[ds_id]
    assert s.title and s.design and s.truth and s.seed and s.domain in ("nursing", "clinical", "general")
    df = s.frame()
    # v1.8.0 successor edit (package E): the meta-analysis table has one row per STUDY (12), not per participant
    assert (len(df) == 12 if ds_id == "ds.meta_training_restraint" else 20 <= len(df) <= 500)   # modest size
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
    ref = _v15_ref()
    assert {k: v for k, v in X.expected().items() if k in ref} == ref        # historical: v1.5.0 subset unchanged
    assert set(ref) <= set(X.EXAMPLES)


def test_T06_every_registry_analysis_has_a_worked_example():
    ref = _v15_ref()
    keyed = {e.key for e in X.EXAMPLES.values() if e.surface == "registry" and e.id in ref}
    missing = [k for k in _inherited_spec_keys() if k not in keyed]           # historical: inherited keys, V15-PF14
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
    elif e.surface == "power":
        assert e.lesson.startswith("power.") and e.dataset == ""
    else:
        # v1.7.0 integ successor edit: the SEM surface joins the accepted surface set (set grows)
        # v1.8.0 successor edit (package E): + the meta-analysis surface (set grows)
        assert e.surface in ("mixed", "survey", "eda", "sem", "meta") and e.dataset in D.DATASETS and \
            e.lesson.startswith("method.")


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
@pytest.mark.parametrize("eid", sorted(k for k, e in X.EXAMPLES.items() if e.surface != "power"))
def test_T06_V15_PF14_worked_example_matches_native_R(eid, r_session, tmp_path):
    from statexplore.core.schema import Status

    e = X.EXAMPLES[eid]
    res = X.run_example(e, r_session, tmp_path)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        want = exp[c.name]
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        rel = X.TOLERANCE.get(eid, (REL, ""))[0]
        assert got == pytest.approx(want, rel=rel, abs=ABS), (eid, c.name, got, want)
