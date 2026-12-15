"""v1.6.0 integration (round 2): EXT-A4-08 for the v1.6.0 analysis kinds.

Replacement of the inherited slot inventory of tests/test_a5_teach.py::test_EXT_A4_08_every_level_and_style_renders_for_
every_analysis_kind (kept there as the historical check of the inherited keys). Every analysis key registered by a v1.6.0
extension module is run through its production route on its PF127 worked example (realistic data and options; each key
has one, tests/test_v160_ifix_teach.py) and its stored result must render every level and every style with every report
section non-empty and no 'None' / 'nan' text -- the same checks as the inherited test, no kind excluded.
"""
from __future__ import annotations

import re

import pytest

from statexplore.analysis import reporting as rep
from statexplore.core.schema import Status
from statexplore.teaching_library import examples as X


def _v160_keys() -> list[str]:
    from statexplore import extensions as ext

    return sorted({s.key for _m, specs in ext._values("ANALYSIS_SPECS") for s in specs})


def _example_for(key: str):
    ids = sorted(e.id for e in X.EXAMPLES.values() if e.surface == "registry" and e.key == key)
    assert ids, f"{key}: no registry worked example"
    return X.EXAMPLES[ids[0]]


def test_EXT_A4_08_v160_every_new_key_has_a_runnable_example():
    keys = _v160_keys()
    assert len(keys) >= 23 and {"agree_kappa", "fa_efa", "rel_alpha", "mixed_structured", "mixed_longitudinal"} <= set(keys)
    for k in keys:
        _example_for(k)


@pytest.mark.r
@pytest.mark.parametrize("key", _v160_keys())
def test_EXT_A4_08_v160_every_level_and_style_renders_for_every_v160_kind(key, r_session, tmp_path):
    e = _example_for(key)
    res = X.run_example(e, r_session, tmp_path)
    assert res.kind == key and res.status in (Status.OK, Status.WARNING), res.messages
    for level in rep.LEVELS:
        for style in rep.STYLES:
            report = rep.render(res, level, style, dataset=None)
            body = report.text()
            for k in rep.REPORT_SECTIONS:
                assert report.sections.get(k, "").strip(), (key, level, style, k)
            assert "None" not in body.replace("None (", ""), (key, level, style)
            assert not re.search(r"\bnan\b", body), (key, level, style)
