"""v1.5.1 workstream teach: p-value text in teaching / reporting surfaces and display bounds.

SX150-AUD-018  an inequality is never written after "=" ("p = < 1e-300"), in every style and sibling site;
SX150-AUD-019  a custom p floor is shown exactly (never rounded into a false bound); bound texts state the exact level;
V150-REV-05    a p near a user-chosen alpha is never displayed as alpha itself (equivalence / noninferiority);
APA rounding   the teaching APA style never rounds a p onto / across a conventional level (.0499996 -> not ".050").

Oracles: exact decimal / rational comparison of the stated bound with the true value (Python `fractions`), and the
statement's truth value, never the formatter's own output.
"""
from __future__ import annotations

import re
from fractions import Fraction

import pytest

from statexplore.analysis.reporting import Fact, fmt_p_text
from statexplore.core import numfmt
from statexplore.teaching_library import render

STYLES = ("apa7", "clinical", "general")


def _statement_true(text: str, p: float) -> bool:
    """Truth of a displayed p statement ('p = x', 'p < x', 'p > x', or a bare '< x' / 'x'): '=' means the true p rounds
    to the shown digits (within half a unit of the last shown digit); '<' / '>' are exact comparisons."""
    m = re.search(r"(?:p\s*)?([<>=])?\s*([0-9.]+(?:e-?\d+)?)", text.replace("p =", "=").replace(" ", " "))
    rel, num = m.group(1) or "=", m.group(2)
    v = Fraction(num if not num.startswith(".") else "0" + num)
    tp = Fraction(p)
    if rel == "<":
        return tp < v
    if rel == ">":
        return tp > v
    dec = len(num.split("e")[0].split(".")[1]) if "." in num else 0
    exp = int(num.split("e")[1]) if "e" in num else 0
    half = Fraction(1, 2) * Fraction(10) ** (exp - dec)
    return abs(tp - v) <= half


# ---- SX150-AUD-018 ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", STYLES)
def test_SX150_AUD_018_fact_line_underflow_no_equals_inequality(style):
    line = render.fact_line(Fact("t", "effect", p=0.0, log10_p=-400.0), style, 0.95)
    assert "= <" not in line and "= >" not in line
    if style == "apa7":
        assert line == "effect: p < .001"
    else:
        assert line == "effect: p < 1e-300 (log10 p = -400.00)"          # the log tail is kept


@pytest.mark.parametrize("style", STYLES)
def test_SX150_AUD_018_fact_line_adjusted_p_bound(style):
    line = render.fact_line(Fact("t", "effect", p=0.2, p_adj=("holm", 0.0)), style, 0.95)
    # fix workstream G5-N5: in APA 7 the adjusted p follows the APA convention (p < .001), not the numfmt floor text
    want = "adjusted p (holm) < .001" if style == "apa7" else "adjusted p (holm) < 1e-300"
    assert "= <" not in line and want in line


@pytest.mark.parametrize("style", STYLES)
def test_SX150_AUD_018_positive_control_ordinary_p_unchanged(style):
    line = render.fact_line(Fact("t", "effect", p=0.0123), style, 0.95)
    assert line == ("effect: p = .012" if style == "apa7" else "effect: p = 0.0123")


def test_SX150_AUD_018_p_phrase_every_kind_of_value():
    assert numfmt.p_phrase(0.0, log10_p=-412.345) == "p < 1e-300 (log10 p = -412.35)"
    assert numfmt.p_phrase(1e-301) == "p < 1e-300"
    assert numfmt.p_phrase(0.5) == "p = 0.5000"
    assert numfmt.p_phrase(1.2e-7) == "p = 1.20e-07"


def test_SX150_AUD_018_teaching_finder_sites_no_equals_inequality(monkeypatch):
    from statexplore.analysis import teaching_finder as TF

    assert TF._pp(0.0, float("-inf")) == "p < 1e-300"
    assert TF._pp(0.0, -1000.0) .startswith("p < 1e-300 (log10 p = ")
    assert TF._pp(0.0, -1000.0, (), "adjusted p").startswith("adjusted p < 1e-300")
    assert TF._pp(0.03, None) == "p = 0.0300"
    detail = TF._item_detail({"check": "normality", "status": next(iter(TF.STATUS_TEXT)), "p": 0.0})
    assert "= <" not in detail


def test_SX150_AUD_018_every_rendered_lesson_and_report_has_no_equals_inequality():
    """All 126 lessons x 4 levels and all report styles (the audit's coverage), checked for the malformed pattern."""
    from statexplore.teaching_library import load, schema as S

    lib = load()
    bad = []
    for lid in lib.lessons:
        for level in S.LEVELS:
            r = render.render_lesson(lid, level, lib)
            for sec in r.sections:
                for t in (sec.text, sec.detail):
                    if re.search(r"=\s*[<>]\s*\d", t):        # a number after "= <" (not "= <level 1>")
                        bad.append((lid, level, sec.id))
        for style in S.STYLES:
            if re.search(r"=\s*[<>]\s*\d", render.reporting_example(lid, style, lib)):
                bad.append((lid, style))
    assert bad == []


# ---- SX150-AUD-019 ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("floor", [1.49e-10, 1e-10, 2.5e-50, 9.99e-5, 1.234567e-20, 1e-300, 5e-324])
def test_SX150_AUD_019_custom_floor_bound_is_true_either_side(floor):
    pol = numfmt.Policy(p_floor=floor)
    numfmt.validate(pol)
    for p in (floor * 0.5, floor * 0.94, floor * (1 - 1e-12), floor, floor * (1 + 1e-12), floor * 1.06):
        if p == 0.0:
            continue
        t = numfmt.fmt_p(p, policy=pol)
        if p < floor:
            assert t.startswith("< ") and _statement_true(t, p), (floor, p, t)
            assert Fraction(numfmt.shown_value(t)) == Fraction(floor)            # the exact floor, not rounded
        else:
            assert not t.startswith("<"), (floor, p, t)


def test_SX150_AUD_019_audit_counterexample_and_log_tail():
    pol = numfmt.Policy(p_floor=1.49e-10)
    assert numfmt.fmt_p(1.4e-10, policy=pol) == "< 1.49e-10"
    assert numfmt.fmt_p(1e-12, log10_p=-12.0, policy=pol) == "< 1.49e-10 (log10 p = -12.00)"
    assert numfmt.fmt_p(2e-10, log10_p=-9.69897, policy=pol) == "2.00e-10"     # above the floor: a number
    assert numfmt.fmt_p(0.0, policy=numfmt.Policy()) == "< 1e-300"             # default unchanged


def test_SX150_AUD_019_reference_bound_text_states_exact_level():
    """A bound against a reference (e.g. a user alpha 0.123456) states the exact level, never a rounded one."""
    pol = numfmt.Policy(mode="significant", sig=2, max_sig=2)
    for v, r in ((0.12345601, 0.123456), (0.12345599, 0.123456), (0.0500001, 0.05)):
        t = numfmt.fmt_num(v, kind="probability", policy=pol, refs=(r,))
        if t.startswith(("<", ">")):
            assert _statement_true(t, v), (v, r, t)


def test_SX150_AUD_019_reporting_text_keeps_log_tail_with_custom_floor():
    numfmt.set_policy(numfmt.Policy(p_floor=1e-10))
    try:
        assert fmt_p_text(1e-12, -12.0) == "p < 1e-10 (log10 p = -12.00)"
    finally:
        numfmt.set_policy(numfmt.Policy())


# ---- V150-REV-05 -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("alpha", [0.001, 0.0125, 0.025, 0.05, 0.1, 0.123456, 0.2, 0.25])
def test_V150_REV_05_p_near_user_alpha_not_shown_as_alpha(alpha):
    for p in (alpha * (1 - 1.6e-5), alpha * (1 - 1e-9), alpha * (1 + 1.6e-5), alpha * (1 + 1e-9)):
        t = numfmt.fmt_p(p, refs=(alpha,))
        assert Fraction(numfmt.shown_value(t)) != Fraction(alpha) or t.startswith(("<", ">")), (alpha, p, t)
        assert _statement_true(t, p) or t.startswith(("<", ">"))
        s = numfmt.shown_value(t)
        assert (s < alpha) == (p < alpha) or t.startswith(("<", ">"))


def test_V150_REV_05_result_table_uses_row_alpha():
    from statexplore.gui.result_view import table_cells

    cols = ["estimate", "se", "df", "p_lower", "p_upper", "p_tost", "alpha", "ci_level", "ci_low", "ci_high"]
    rows = [[0.1, 0.05, 30.0, 0.0249996, 0.001, 0.0249996, 0.025, 0.95, -0.01, 0.2]]
    cells, _ = table_cells(cols, rows)
    assert cells[0][3] != "0.0250" and numfmt.shown_value(cells[0][3]) < 0.025
    # a Cronbach's-alpha column (no interval level) is not used as a significance level
    cells2, _ = table_cells(["alpha", "p"], [[0.8, 0.0123]])
    assert cells2[0][1] == "0.0123"


def test_V150_REV_05_margin_report_text_uses_alpha():
    from statexplore.analysis.reporting import margin_results

    row = {"estimate": 0.1, "se": 0.05, "df": 30.0, "alpha": 0.025, "lower_margin": -0.5, "upper_margin": 0.5,
           "t_lower": 3.0, "p_lower": 0.0249996, "t_upper": -2.0, "p_upper": 0.001, "p_tost": 0.0249996,
           "ci_level": 0.95, "ci_low": -0.01, "ci_high": 0.2, "ci_inside_margins": True, "decision": "x"}
    text = " ".join(margin_results({"kind": "equivalence_tost", "row": row, "orientation": "", "context": None}, "apa"))
    assert "0.0250," not in text and "0.0250 " not in text and "0.0249996" in text


# ---- APA style ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("p", [0.0499996, 0.0495, 0.04951, 0.0500004, 0.00999, 0.0995, 0.0105, 0.012, 0.5, 1.0, 0.001])
def test_SX151_TEACH_A02_apa_p_never_rounded_onto_or_across_a_level(p):
    t = render.apa_p(p)
    x = t.replace("p = ", "").replace("p < ", "")
    s = numfmt.shown_value("0" + x if x.startswith(".") else x)
    for r in numfmt.P_REFS:
        assert (s > r) == (p > r) and (s < r) == (p < r) or t.startswith("p <"), (p, t)
    assert _statement_true(t, p)
