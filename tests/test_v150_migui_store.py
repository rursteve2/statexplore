"""v1.5.0 defect found by the migui workspace (fixed in mi/store.py): an imputation set whose visit order is not
alphabetical could not be read back (where.json is written with sorted keys, the layout is in visit order), so the
journal, the atomic save's read-back and every project reopen refused it with mi.store.integrity. Real mice runs.
Red on the mi workstream's code (d79018e), green here."""
from __future__ import annotations

import pytest

from tests.v150_migui_data import dataset

pytestmark = pytest.mark.r


def test_M06_set_with_non_alphabetical_visit_order_round_trips(tmp_path):
    from statexplore.mi import engine, missingness, plan as PL, store

    ds = dataset(tmp_path)
    view = missingness.freeze_view(ds, ["x", "g", "y", "expo"])
    rec = PL.recommend(view, ["y", "x"], auxiliaries=["g", "expo"], seed=15102, maxit=2)
    plan = rec.plan.with_m(2, recommended=rec.plan.m)
    assert plan.visit_sequence() == ["y", "x"]                  # not alphabetical
    s = engine.run(plan, view, tmp_path / "run", ds=ds, journal=tmp_path / "journal.sxmi")
    assert s.is_complete
    back = store.from_bytes(s.to_bytes(), s.manifest_sha256)
    assert list(back.where) == list(s.where) == ["y", "x"]
    for i in (1, 2):
        assert back.completed(i).equals(s.completed(i))
    sha = s.save(tmp_path / "set.sxmi")
    assert store.load(tmp_path / "set.sxmi", sha).manifest_sha256 == s.manifest_sha256
