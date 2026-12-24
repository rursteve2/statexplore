"""v1.7.0 integration: the CFA / SEM worked example registered in teaching_library.examples.EXAMPLES (surface "sem")
and its dataset in datasets.DATASETS, with a native-R reference (plain lavaan, tools/integ170/sem_example_reference.R)
pinned by SHA-256 in tests/fixtures/v170/integ/REGISTRY_v170.json; the shipped copy equals the fixture byte for byte.
The v1.5 / v1.6 registries are unchanged (their tests take the v1.7.0 registry as the allowed successor addition)."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pytest

from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X

@pytest.fixture(scope="module")
def _own_worker():
    """A worker of this module only (stopped at its end): the session-wide conftest worker would outlive the module
    and count as an R descendant in the E03 stress tests' process checks."""
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None:
        pytest.skip("R is not installed")
    w = RWorker()
    w.start()
    yield w
    w.stop()


@pytest.fixture
def r_session(_own_worker, tmp_path):
    from statexplore.analysis.session import RSession

    return RSession(_own_worker, tmp_path / "rsession")


ROOT = Path(__file__).resolve().parents[1]
V170 = ROOT / "tests" / "fixtures" / "v170" / "integ"
REG = json.loads((V170 / "REGISTRY_v170.json").read_text(encoding="utf-8"))


def test_INTEG_T_registry_pins_dataset_reference_and_shipped_copy():
    for ds_id, rel in REG["datasets"].items():
        assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (V170 / rel).read_bytes()
    for path, meta in REG["references"].items():
        b = (V170 / path).read_bytes()
        assert hashlib.sha256(b).hexdigest() == meta["sha256"] and (ROOT / meta["script"]).is_file()
        d = json.loads(b)
        d.pop("_versions")
        from statexplore.teaching_library.examples_expected_v170 import EXPECTED

        assert (ROOT / meta["shipped"]).is_file() and EXPECTED == d          # the shipped values, exactly
        assert sorted(d) == sorted(meta["examples"])
        assert {k: X.expected()[k] for k in d} == d


def test_INTEG_T_example_is_registered_with_checks_and_notice():
    e = X.EXAMPLES["ex.SEM01"]
    assert e.surface == "sem" and e.dataset == "ds.sem_nursing_attitudes" and e.lesson == "method.SEM01"
    assert {c.name for c in X.checks("ex.SEM01")} == set(X.expected()["ex.SEM01"])
    assert "not" in " ".join(e.notes).lower() and "validated" in " ".join(e.notes).lower()


@pytest.mark.r
def test_INTEG_T_worked_example_matches_native_R(r_session, tmp_path):
    from statexplore.core.schema import Status

    res = X.run_example(X.EXAMPLES["ex.SEM01"], r_session, tmp_path)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()["ex.SEM01"]
    for c in X.checks("ex.SEM01"):
        got = X.find_cell(res, c)
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        assert got == pytest.approx(exp[c.name], rel=1e-6, abs=1e-10), (c.name, got, exp[c.name])
