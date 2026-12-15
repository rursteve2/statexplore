"""v1.6.0 X01 (INT-151-07 / INT-151-08): report precision profile, corrected new interpretations, read-time notices,
legacy rendering only with a warning, historical stored bytes unchanged.

Oracles: exact decimal arithmetic (decimal.Decimal of the shown text vs the binary p, compared against every reference
level); the inherited v1.4 / v1.5.1 formula written out here (`legacy`) for equality where it was honest; stored
fixture projects for byte preservation."""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis import interpret
from statexplore.analysis.read_time_notices import collapsed_level_notices, interpretation_notices, notices
from statexplore.core import numfmt
from statexplore.core.schema import AnalysisResult, EngineInfo, Table

ROOT = Path(__file__).resolve().parent
REFS = (0.1, 0.05, 0.01, 0.001)


def legacy(p: float) -> str:                       # v1.5.1 analysis/interpret._p (INT-151-08 stored text)
    return "p < .001" if p < 0.001 else f"p = {p:.3f}".replace("0.", ".", 1)


def _shown(text: str) -> Decimal | None:
    m = re.search(r"p (=|<|>) (\S+)", text)
    if not m:
        return None
    t = m.group(2)
    return Decimal("0" + t if t.startswith(".") else t)


def _honest(text: str, p: float, refs) -> bool:
    rel = re.search(r"p (=|<|>) ", text).group(1)
    s, v = _shown(text), Decimal(repr(p))      # decimal meaning of the double (as the user / R would write it)
    for r in refs:
        r = Decimal(repr(r))
        if rel == "=" and ((s > r) != (v > r) or (s < r) != (v < r)):
            return False
        if rel == "<" and not (v < s and (s <= r or v >= r)):
            return False
    return s != 0


def _grid():
    out = []
    for r in REFS + (0.025, 0.0005, 0.2):
        for d in (0, 1e-9, 4e-7, 4e-6, 4e-5, 4e-4):
            out += [r - d, r + d]
    return [p for p in out if 0 < p < 1] + [1e-5, 3.2e-8, 1e-299, 0.5, 0.9999, 0.00049, 0.0009996]


@pytest.mark.parametrize("alpha", [None, 0.05, 0.025, 0.01, 0.0005, 0.2])
def test_X01_alpha_boundary_and_no_false_zero_apa(alpha):
    refs = REFS + ((alpha,) if alpha else ())
    for p in _grid():
        t = numfmt.p_apa(p, alpha=alpha)
        assert t.startswith("p ") and not re.search(r"= 0?\.0+$|= 0$", t), t      # never p = 0 / .000
        if "1e-300" in t:
            continue
        assert _honest(t, p, refs), (p, alpha, t)


@pytest.mark.parametrize("alpha", [None, 0.05, 0.025, 0.0005])
def test_X01_p_report_plain_profile_and_statuses(alpha):
    refs = REFS + ((alpha,) if alpha else ())
    for p in _grid():
        t = numfmt.p_report(p, alpha=alpha)
        assert "p = 0" not in t.replace("p = 0.", "p = x.") and "= <" not in t
        if "<" not in t:
            assert _honest(t, p, refs), (p, alpha, t)
    assert numfmt.p_report(None) == "p not available"
    assert numfmt.p_report(float("nan")) == "p not available"
    assert numfmt.p_report(0.3, status="nonestimable") == "p not estimable"
    assert numfmt.p_report(None, status="not_computed") == "p not computed"
    assert numfmt.p_report(0.0) == "p < 1e-300 (log tail not recorded)"
    assert numfmt.p_report(0.0, log10_p=-412.345) == "p < 1e-300 (log10 p = -412.35)"
    assert numfmt.p_report(0.0, log10_p=-412.345, style="apa") == "p < 1e-300 (log10 p = -412.35)"
    with pytest.raises(ValueError):
        numfmt.p_report(0.1, status="whatever")


def test_X01_new_interpretation_keeps_honest_inherited_text():
    rng = np.random.default_rng(20261214)
    ps = rng.uniform(0.001, 1, 20000)
    for p in ps:
        old = legacy(float(p))
        if _honest(old, float(p), REFS + (1.0,)):           # 'p = 1.000' for p < 1 is corrected too
            assert interpret._p(float(p)) == old, p
        else:
            assert _honest(interpret._p(float(p)), float(p), REFS + (1.0,))
    assert interpret._p(0.0499996) == "p = .0499996" and legacy(0.0499996) == "p = .050"
    assert interpret._p(0.0004) == "p < .001" == legacy(0.0004)
    assert interpret._p(0.0004, alpha=0.0005) == "p = .0004"
    assert interpret._p(0.026, alpha=0.025) == "p = .026" and interpret._p(0.0249996, alpha=0.025) == "p = .0249996"


def _result(p: float, stored: str | None, alpha=None) -> AnalysisResult:
    opts = {"alpha": alpha} if alpha else {}
    vals = {"interpretation": stored} if stored is not None else {}
    return AnalysisResult("assoc_table", "t", EngineInfo("R", "x"), "", {"options": opts},
                          tables=[Table("Test of independence", ["statistic", "df", "p"], [[3.84, 1, p]])],
                          values=vals)


def test_X01_historical_bytes_unchanged_and_read_time_notice():
    stored = "Tested whether the two categorical variables are associated: not statistically significant (p = .050)."
    r = _result(0.0499996, stored)
    assert interpret.brief(r) == stored                         # stored text returned byte for byte
    n = interpretation_notices(r)
    assert len(n) == 1 and "INT-151-08" in n[0] and "p = .050" in n[0] and "0.05 level" in n[0]
    assert notices(r) == n
    honest = _result(0.2, stored.replace(".050", ".200"))
    assert interpretation_notices(honest) == [] and notices(honest) == []
    fresh = _result(0.0499996, None)
    assert "(p = .0499996)" in interpret.brief(fresh) and "statistically significant" in interpret.brief(fresh)
    alpha = _result(0.0249996, "x (p = .025) y", alpha=0.025)
    assert "0.025 level" in interpretation_notices(alpha)[0]


def test_X01_legacy_rendering_only_with_warning():
    from statexplore.analysis.reporting import fmt_p_text

    with pytest.raises(ValueError):
        with numfmt.legacy_profile(acknowledged=False):
            pass
    with numfmt.legacy_profile(acknowledged=True) as warning:
        assert fmt_p_text(0.0499996) == "p = 0.0500"            # the v1.4 text, byte for byte
    assert warning == numfmt.LEGACY_WARNING and "0.0499996" in warning
    assert numfmt.p_report(0.0499996) == "p = 0.0499996"         # the default report profile


def test_X01_inherited_export_profile_unchanged():
    """INT-151-07: the v1.4 export profile keeps its v1.4 bytes -- since INT-160-01 only as the explicit, warned
    legacy choice (the default is the report profile: tests/test_v160_infra2_x01_export.py)."""
    from statexplore.analysis.reporting import fmt_p_text

    numfmt.set_export_legacy(True, acknowledged=True)
    try:
        with numfmt.export_profile() as warning:
            assert fmt_p_text(0.0499996) == "p = 0.0500" and fmt_p_text(3e-7) == "p = 3.00e-07"
        assert warning == numfmt.LEGACY_WARNING
    finally:
        numfmt.set_export_legacy(False)
    with numfmt.export_profile() as warning:
        assert fmt_p_text(0.0499996) == "p = 0.0499996" and warning is None


def test_X01_stored_projects_bytes_and_notices():
    """Golden history: every stored result of the fixture projects keeps its interpretation bytes through brief(), and
    gets an INT-151-08 notice only when its stored p text is actually misleading (checked independently here)."""
    from statexplore.core.project import Project, ProjectError

    files = sorted(ROOT.glob("fixtures/**/*.sxp"))
    assert files
    seen = 0
    for f in files:
        try:
            proj = Project.open(f)
        except ProjectError:
            continue
        for r in proj.results:
            stored = r.values.get("interpretation")
            if not isinstance(stored, str) or not stored:
                continue
            seen += 1
            assert interpret.brief(r) == stored
            flagged = bool(interpretation_notices(r))
            ps = [v for t in r.tables for i, c in enumerate(t.columns) if c.lower() == "p" or c.endswith("_p")
                  for row in t.rows for v in [row[i]] if isinstance(v, float)]
            texts = re.findall(r"p = (0?\.\d+)", stored)
            expect = any(f"{p:.3f}" == f"{float('0' + x if x.startswith('.') else x):.3f}"
                         and not _honest(f"p = {x}", p, REFS) for p in ps for x in texts)
            assert flagged == expect, (f.name, r.id)
    assert seen > 0


def test_X01_collapsed_level_notice():
    import pandas as pd

    man = {"variables": [{"name": "g", "display_name": "G", "storage": "string", "levels": ["1"]},
                         {"name": "h", "storage": "string", "levels": ["a", "b"]}]}
    orig = pd.DataFrame({"g": ["1", "01", None], "h": ["a", "b", "a"]})
    n = collapsed_level_notices(man, orig)
    assert len(n) == 1 and "SX151-KL-01" in n[0] and "'01'" in n[0]
    assert collapsed_level_notices({"variables": [{"name": "g", "storage": "string", "levels": ["1", "01"]}]}, orig) == []
