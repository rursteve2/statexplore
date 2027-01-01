"""v1.6.0 integration (ifix) T06: worked-example registry of the v1.6.0 teaching datasets and examples.

Replacement of the three V15-PF14-bound checks of tests/test_v150_teach_examples.py (kept there as historical checks of
the v1.5.0 subset). Fixture: tests/fixtures/v160/PF127_registry/REGISTRY.json (append-only) ->
  - every v1.6.0 dataset generator is byte-pinned to its committed CSV;
  - every v1.6.0 example's shipped expected values equal its workstream's independent native-R reference
    (committed outputs of fresh Rscript runs, SHA-256 pinned in the registry);
  - the package file = V15-PF14 entries + registry entries exactly (disjoint);
  - every registry analysis (v1.5 keys and every v1.6.0 key) has a worked example; v1.5 keys against V15-PF14,
    new keys against PF127.
The production-route run of every example against these values is the inherited parametrized test
test_v150_teach_examples.py::test_T06_V15_PF14_worked_example_matches_native_R (it iterates over all examples); the
agreement examples are additionally run here by id (marked r).
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pytest

from statexplore.analysis.builders import BY_KEY, SPECS
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X

V160 = Path(__file__).parent / "fixtures" / "v160"
REG = json.loads((V160 / "PF127_registry" / "REGISTRY.json").read_text(encoding="utf-8"))
V15 = Path(__file__).parent / "fixtures" / "v150" / "V15-PF14"
V15_REF = json.loads((V15 / "examples_expected.json").read_text(encoding="utf-8"))
V15_DATASETS = {p.stem for p in (V15 / "data").glob("*.csv")}
# v1.7.0 integ successor edit: the v1.7.0 teaching registry adds datasets / examples after this one (count grows)
REG170 = json.loads((Path(__file__).parent / "fixtures" / "v170" / "integ" / "REGISTRY_v170.json").read_text(
    encoding="utf-8"))
V170_DATASETS = set(REG170["datasets"])
V170_EXAMPLES = {i for m in REG170["references"].values() for i in m["examples"]}
# v1.8.0 successor edit (package E): the v1.8.0 teaching registry adds its dataset / example likewise (count grows)
REG180 = json.loads((Path(__file__).parent / "fixtures" / "v180" / "teach" / "REGISTRY_v180.json").read_text(
    encoding="utf-8"))
V170_DATASETS |= set(REG180["datasets"])
V170_EXAMPLES |= {i for m in REG180["references"].values() for i in m["examples"]}
# v1.9.0 successor edit: the v1.9.0 teaching registry likewise (count grows)
REG190 = json.loads((Path(__file__).parent / "fixtures" / "v190" / "teach" / "REGISTRY_v190.json").read_text(
    encoding="utf-8"))
V170_DATASETS |= set(REG190["datasets"])
V170_EXAMPLES |= {i for m in REG190["references"].values() for i in m["examples"]}
REL, ABS = 1e-7, 1e-10


def _ref(path: str) -> dict:
    """A reference's entries under the app's example ids (optional key_map of the registry entry)."""
    d = json.loads((V160 / path).read_text(encoding="utf-8"))
    d.pop("_versions", None)
    km = REG["references"][path].get("key_map") or {}
    assert set(km) <= set(d) and len(set(km.values())) == len(km)
    return {km.get(k, k): v for k, v in d.items()}


def test_T06_v160_registry_lists_exactly_the_new_datasets():
    assert len(V15_DATASETS) == 12 and V15_DATASETS <= set(D.DATASETS)
    assert set(REG["datasets"]) == set(D.DATASETS) - V15_DATASETS - V170_DATASETS
    assert not set(REG["datasets"]) & V15_DATASETS


@pytest.mark.parametrize("ds_id", sorted(REG["datasets"]))
def test_T06_v160_dataset_generator_is_byte_pinned(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (V160 / REG["datasets"][ds_id]).read_bytes()


@pytest.mark.parametrize("ds_id", sorted(REG["datasets"]))
def test_T06_v160_dataset_is_documented_synthetic_and_modest(ds_id):
    s = D.DATASETS[ds_id]
    assert s.title and s.design and s.truth and s.seed and s.domain in ("nursing", "clinical", "general")
    assert 20 <= len(s.frame()) <= 500
    for v in s.variables.values():
        assert v.label and v.type in D._MEASURE and v.role


@pytest.mark.parametrize("path", sorted(REG["references"]))
def test_T06_v160_reference_output_is_the_pinned_native_R_run(path):
    meta = REG["references"][path]
    assert hashlib.sha256((V160 / path).read_bytes()).hexdigest() == meta["sha256"]
    assert (V160 / meta["script"]).is_file()
    assert sorted(_ref(path)) == sorted(meta["examples"])


def test_T06_v160_shipped_expected_equals_v15_plus_registry_references():
    exp = X.expected()
    v16: dict = {}
    for path in REG["references"]:
        r = _ref(path)
        assert not set(r) & set(v16) and not set(r) & set(V15_REF)
        v16.update(r)
    assert {k: v for k, v in exp.items() if k in V15_REF} == V15_REF
    assert {k: v for k, v in exp.items() if k not in V15_REF and k not in V170_EXAMPLES} == v16
    assert set(exp) == set(V15_REF) | set(v16) | V170_EXAMPLES == set(X.EXAMPLES)


def test_T06_v160_every_registry_analysis_has_a_worked_example():
    """v1.5 keys: an example among the V15-PF14 ids; every other key: an example among the PF127 registry ids."""
    from statexplore import extensions as ext

    new_keys = {s.key for _, specs in ext._values("ANALYSIS_SPECS") for s in specs}
    v16_ids = {i for m in REG["references"].values() for i in m["examples"]}
    missing = []
    for s in SPECS:
        ids = V15_REF if s.key not in new_keys else v16_ids | {i for m in REG190["references"].values() for i in m["examples"]}   # v1.9.0
        if not any(e.key == s.key and e.surface == "registry" and e.id in ids for e in X.EXAMPLES.values()):
            missing.append(s.key)
    assert missing == []
    assert {"agree_kappa", "agree_ba_repeated", "fa_efa", "mixed_structured"} <= new_keys   # positive control


def test_T06_v160_red_control_a_missing_example_is_detected(monkeypatch):
    """Adverse control: dropping one agreement example makes the coverage check fail."""
    keep = {k: e for k, e in X.EXAMPLES.items() if e.key != "agree_kendall"}
    monkeypatch.setattr(X, "EXAMPLES", keep)
    with pytest.raises(AssertionError):
        test_T06_v160_every_registry_analysis_has_a_worked_example()


AGREE = sorted(REG["references"]["PF127_agree_teaching/examples_expected.json"]["examples"])


@pytest.mark.parametrize("eid", AGREE)
def test_T06_agreement_examples_are_registered_with_checks(eid):
    e = X.EXAMPLES[eid]
    assert e.surface == "registry" and e.key in BY_KEY and e.key.startswith("agree_")
    assert e.dataset in REG["datasets"] and e.lesson.startswith("method.A0")
    chks = X.checks(eid)
    assert chks and {c.name for c in chks} <= set(X.expected()[eid])


@pytest.mark.r
@pytest.mark.parametrize("eid", AGREE)
def test_T06_agreement_worked_example_matches_native_R(eid, r_session, tmp_path):
    from statexplore.core.schema import Status

    e = X.EXAMPLES[eid]
    res = X.run_example(e, r_session, tmp_path)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        assert got == pytest.approx(exp[c.name], rel=X.TOLERANCE.get(eid, (REL, ""))[0], abs=ABS), (eid, c.name)
