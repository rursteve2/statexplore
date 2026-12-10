"""v1.4.0 final independent internal audit follow-ups (P3-1, P4-1, P4-2, P4-5)."""
from __future__ import annotations

import pytest

from statexplore.discovery import validate as V


def test_aud_p4_5_damaged_historical_record_is_refused_not_crashed():
    rec = {"reproduce_script": "", "coefs": [{"b": "x", "coefficient": "v002"}], "bootstrap": [], "stability": []}
    with pytest.raises(V.EvidenceError):
        V.legacy_coefficient_identity(rec)
    with pytest.raises(V.EvidenceError):
        V.legacy_coefficient_identity({"coefs": [{}], "bootstrap": [], "stability": []})


def test_aud_p4_1_fit_rows_initialized_in_the_request():
    import inspect

    from statexplore.analysis import validation

    src = inspect.getsource(validation)
    i, j = src.index('"sx_fit_rows <- NULL'), src.index('"sx_fit_selected <- function(a, d) {"')
    assert i < j


def test_aud_p4_2_empty_fitted_terms_fall_back(monkeypatch):
    import inspect

    from statexplore.analysis import mixed

    assert "terms=fixed or None" in inspect.getsource(mixed.run)


def test_aud_p3_1_unlisted_basis_kind_states_capability(qtbot):
    from types import SimpleNamespace

    from statexplore.gui.state import AppState
    from statexplore.gui.pages.studio import StudioPage
    from statexplore.viz import predict as PR

    page = StudioPage(AppState())
    qtbot.addWidget(page)
    seen = []
    page._refusal = lambda msg: seen.append(msg)
    r = SimpleNamespace(id="zz", kind="ordinal_reg", values={}, tables=[], title="t", status=None, inputs={})
    e = PR.assess(r)
    assert not e.ok
    page.open_result(r)
    assert seen and f"[{e.capability}]" in seen[0]
