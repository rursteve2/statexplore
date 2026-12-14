"""v1.5.1 workstream teach: educational research-design R code (SX150-AUD-015) and exact whole-number recruitment,
cluster and allocation rounding (SX151-TEACH-A01, adjacent finding of the same review).

Oracles (never the application's own output):
- native R: every generated educational script is run in a FRESH `Rscript --vanilla` (no StatExplore, no worker);
  R's own power functions (power.t.test / power.anova.test / pt / pf / pchisq / pnorm) find the minimal n;
- independent integer arithmetic: Python `fractions.Fraction` on the ENTERED decimals (0.3 = 3/10) gives the per-arm
  analysable, recruited, cluster and participant counts from R's minimal n.
The script, the application report and the integer oracle must agree exactly on every count.
"""
from __future__ import annotations

import math
import os
import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from statexplore.design import equivalence as EQ
from statexplore.design.power import DesignSpec, r_code, report
from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result


def _rscript(code: str, tmp_path: Path) -> str:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    (tmp_path / "edu.R").write_text(code, encoding="utf-8")
    # parse first (lessons: every generated R script is parsed before it is run)
    chk = subprocess.run([str(rs), "--vanilla", "-e", "invisible(parse(file = 'edu.R'))"], cwd=tmp_path,
                         capture_output=True, text=True, timeout=120, env=dict(os.environ))
    assert chk.returncode == 0, chk.stderr[-2000:]
    run = subprocess.run([str(rs), "--vanilla", "edu.R"], cwd=tmp_path, capture_output=True, text=True, timeout=600,
                         env=dict(os.environ))
    assert run.returncode == 0, run.stderr[-3000:]
    return run.stdout


def F(x: float) -> Fraction:
    return Fraction(repr(float(x)))


def oracle(spec: DesignSpec, n: int) -> dict[str, list[int]]:
    """Independent whole-number plan for analysable size n (exact rationals on the entered decimals)."""
    if spec.design in ("two_t", "two_prop"):
        arms = [n, math.ceil(F(spec.ratio) * n)]
    elif spec.design == "anova":
        assert n % spec.k == 0
        arms = [n // spec.k] * spec.k
    else:
        arms = [n]
    rec = [math.ceil(Fraction(a) / (1 - F(spec.attrition))) for a in arms]
    out = {"analysable": arms, "recruited": rec}
    if spec.cluster_size > 1:
        de = 1 + (spec.cluster_size - 1) * F(spec.icc)
        cl = [math.ceil(r * de / spec.cluster_size) for r in rec]
        out["clusters"] = cl
        out["participants"] = [c * spec.cluster_size for c in cl]
    return out


CAPTURE = """
.sx_emit <- function(tag, nn) { p <- plan_at(nn); cat(tag, "n", nn, sprintf("%.17g", power_at(nn)), "\\n")
  for (i in seq_len(nrow(p))) cat(tag, "row", rownames(p)[i], p[i, ], "\\n") }
.sx_emit("SXMIN", n)
"""


def _parse(out: str, tag: str) -> tuple[int, float, dict[str, list[int]]]:
    n, pw, rows = None, None, {}
    for line in out.splitlines():
        f = line.split()
        if not f or f[0] != tag:
            continue
        if f[1] == "n":
            n, pw = int(f[2]), float(f[3])
        else:
            rows[f[2]] = [int(round(float(x))) for x in f[3:]]
    return n, pw, rows


# every supported research-design configuration family of design/power.py (designs x allocation x attrition x
# clusters x sides x planned n), including exact rounding boundaries and tiny effects
CONFIGS = [
    ("audit_two_t_ratio2_att_cluster", dict(design="two_t", effect=0.5, ratio=2.0, attrition=0.2, cluster_size=10,
                                            icc=0.05), None),
    ("audit_anova_k3_att_cluster", dict(design="anova", effect=0.25, k=3, attrition=0.2, cluster_size=10, icc=0.05),
     None),
    ("one_t_plain", dict(design="one_t", effect=0.5), None),
    ("one_t_one_sided_negative_att", dict(design="one_t", effect=-0.4, sides=1, attrition=0.15), 60),
    ("one_t_attrition_boundary_0.3_n21", dict(design="one_t", effect=0.5, attrition=0.3), 21),
    ("one_t_tiny_effect", dict(design="one_t", effect=0.05, attrition=0.1), None),
    ("paired_t_att_cluster", dict(design="paired_t", effect=0.35, attrition=0.25, cluster_size=4, icc=0.2), 80),
    ("two_t_equal_att_only", dict(design="two_t", effect=0.5, attrition=0.15), 64),
    ("two_t_equal_cluster_only", dict(design="two_t", effect=0.5, cluster_size=10, icc=0.05), None),
    ("two_t_ratio_half_combined", dict(design="two_t", effect=0.6, ratio=0.5, attrition=0.1, cluster_size=6,
                                       icc=0.03), 90),
    ("two_t_ratio_1.1_n2_boundary", dict(design="two_t", effect=0.4, ratio=1.1, attrition=0.3), 50),
    ("two_t_ratio_1.5_one_sided", dict(design="two_t", effect=0.45, ratio=1.5, sides=1, attrition=0.12), 41),
    ("two_t_tiny_effect_ratio3", dict(design="two_t", effect=0.06, ratio=3.0, attrition=0.05), None),
    ("anova_k4_att_only", dict(design="anova", effect=0.3, k=4, attrition=0.1), 100),
    ("anova_k5_cluster_only", dict(design="anova", effect=0.2, k=5, cluster_size=8, icc=0.1), None),
    ("anova_k3_attrition_boundary", dict(design="anova", effect=0.4, k=3, attrition=0.3), 63),
    ("one_prop_above_att", dict(design="one_prop", effect=0.45, p0=0.3, attrition=0.15), 80),
    ("one_prop_below_one_sided", dict(design="one_prop", effect=0.2, p0=0.35, sides=1, attrition=0.2), None),
    ("two_prop_ratio2_combined", dict(design="two_prop", effect=0.35, p0=0.5, ratio=2.0, attrition=0.1,
                                      cluster_size=5, icc=0.02), 100),
    ("two_prop_ratio_1.1_icc_boundary", dict(design="two_prop", effect=0.35, p0=0.5, ratio=1.1, attrition=0.1,
                                             cluster_size=2, icc=0.1), 50),
    ("correlation_negative_att", dict(design="correlation", effect=-0.3, attrition=0.2), 70),
    ("correlation_one_sided_cluster", dict(design="correlation", effect=0.25, sides=1, cluster_size=3, icc=0.15),
     None),
    ("regression_overall_att", dict(design="regression_overall", effect=0.15, k=3, attrition=0.1), 90),
    ("regression_incremental_cluster", dict(design="regression_incremental", effect=0.1, k=5, u=2, cluster_size=12,
                                            icc=0.01), None),
    ("chi_square_att_cluster", dict(design="chi_square", effect=0.3, u=3, attrition=0.07, cluster_size=20,
                                    icc=0.05), 150),
    ("icc_boundary_m2_icc0.1_n100", dict(design="one_t", effect=0.3, cluster_size=2, icc=0.1), 100),
]


@pytest.mark.parametrize("cid,kw,planned", CONFIGS, ids=[c[0] for c in CONFIGS])
def test_SX150_AUD_015_edu_design_reproduces_full_recruitment_plan_in_fresh_R(tmp_path, cid, kw, planned):
    spec = DesignSpec(**kw)
    rep = report(spec, planned)
    edu = for_result(None, design=rep)
    assert edu.status == EXACT_EQUIVALENT
    code = edu.code + CAPTURE + ('.sx_emit("SXPLAN", %d)\n' % planned if planned else "")
    out = _rscript(code, tmp_path)
    for tag, want_n, app in (("SXMIN", None, rep["sample_size"]), ("SXPLAN", planned, rep.get("power_at_n"))):
        if tag == "SXPLAN" and not planned:
            continue
        n, pw, rows = _parse(out, tag)
        if tag == "SXMIN":
            assert n == app["min_n"]                       # native R's own search finds the app's minimal n
            assert pw == pytest.approx(app["power_at_min"], rel=1e-6)
        else:
            assert n == want_n
            assert pw == pytest.approx(app["power"], rel=1e-6)
        want = oracle(spec, n)
        for row, vals in want.items():                    # script == independent integer arithmetic, per arm + total
            if row == "recruited" and spec.attrition == 0:
                assert "recruited" not in rows and vals == want["analysable"]   # no attrition: recruited = analysable
                continue
            assert rows[row] == vals + [sum(vals)], (row, rows[row], vals)
        counts, cl = app["counts"], app["cluster"]
        # app == independent integer arithmetic (the app's n1 is the analysable size n: the total for ANOVA)
        assert counts["n1"] == (n if spec.design == "anova" else want["analysable"][0])
        assert counts["n2"] == (want["analysable"][1] if spec.design in ("two_t", "two_prop") else 0)
        assert counts["total_analyzable"] == sum(want["analysable"])
        assert counts["recruited"] == sum(want["recruited"])
        if spec.cluster_size > 1:
            assert cl["clusters_per_arm"] == want["clusters"]
            assert cl["clusters"] == sum(want["clusters"]) and cl["participants"] == sum(want["participants"])
        else:
            assert cl is None


def test_SX150_AUD_015_audit_counterexamples_exact_values():
    """The audit's two counterexamples, against hand-computed whole numbers (README round 3)."""
    r = report(DesignSpec("two_t", 0.5, ratio=2.0, attrition=0.2, cluster_size=10, icc=0.05))
    code = for_result(None, design=r).code
    assert r["sample_size"]["counts"]["recruited"] == 60 + 120 and r["sample_size"]["cluster"]["clusters_per_arm"] == [9, 18]
    assert "recruit <- function(x) ceiling(x * 5 / 4)" in code and "plan_at(n)" in code
    assert "ceiling(n / (1 - 0.2))   # to recruit" not in code          # the v1.5.0 first-arm-only expression
    r = report(DesignSpec("anova", 0.25, k=3, attrition=0.2, cluster_size=10, icc=0.05))
    assert (r["sample_size"]["min_n"], r["sample_size"]["counts"]["recruited"]) == (159, 3 * 67)
    assert r["sample_size"]["cluster"]["clusters_per_arm"] == [10, 10, 10]


def test_SX150_AUD_015_status_downgrades_when_R_arithmetic_cannot_be_exact():
    """A ratio whose whole-number form exceeds double precision for the evaluated sizes is not labelled exact."""
    rep = report(DesignSpec("two_t", 0.5, ratio=1.0000000000001), 1000)
    edu = for_result(None, design=rep)
    assert edu.status == "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
    assert "not guaranteed exact" in edu.code and "Full reproducibility code" in edu.code


def test_SX150_AUD_015_scope_note_and_bounded_plot():
    code = for_result(None, design=report(DesignSpec("one_t", 0.5), 40)).code
    assert "minimum detectable effect and the displayed curve values are in the Full reproducibility code" in code
    assert "length.out = 200" in code                       # the illustrative curve evaluates at most 200 sizes


# ---- SX151-TEACH-A01: the application's own rounding at exact whole-number boundaries -------------------------------

@pytest.mark.parametrize("kw,n,field,want", [
    (dict(design="one_t", effect=0.5, attrition=0.3), 21, "recruited", 30),           # 21 / 0.7 = 30 exactly
    (dict(design="one_t", effect=0.5, attrition=0.07), 465, "recruited", 500),        # 465 / 0.93 = 500
    (dict(design="two_t", effect=0.4, ratio=1.1), 50, "n2", 55),                      # 1.1 x 50 = 55
    (dict(design="two_t", effect=0.4, ratio=2.2), 25, "n2", 55),                      # 2.2 x 25 = 55
    (dict(design="one_t", effect=0.3, cluster_size=2, icc=0.1), 100, "clusters", 55),  # 100 x 1.1 / 2 = 55
    (dict(design="one_t", effect=0.3, cluster_size=2, icc=0.12), 25, "clusters", 14),  # 25 x 1.12 / 2 = 14
])
def test_SX151_TEACH_A01_app_rounds_exact_boundaries_exactly(kw, n, field, want):
    rep = report(DesignSpec(**kw), n)["power_at_n"]
    got = rep["cluster"]["clusters"] if field == "clusters" else rep["counts"][field]
    assert got == want


def test_SX151_TEACH_A01_two_prop_scan_uses_exact_n2():
    from statexplore.design.power import _two_prop_power_vec, power
    import numpy as np

    spec = DesignSpec("two_prop", 0.35, p0=0.5, ratio=1.1)
    ns = np.arange(4, 400)
    vec = _two_prop_power_vec(spec, ns)
    assert np.allclose(vec, [power(spec, int(v)) for v in ns], rtol=1e-12, atol=0)


def test_SX151_TEACH_A01_equivalence_recruitment_exact():
    spec = EQ.MeanEquivSpec("equiv_two", diff=0.0, sd=1.0, lower=-0.5, upper=0.5, ratio=1.1, attrition=0.3)
    c = EQ.recruitment(spec, 50)
    assert (c["n2"], c["recruited"]) == (55, math.ceil(Fraction(50) / Fraction(7, 10)) + math.ceil(Fraction(55) / Fraction(7, 10)))
    assert c["recruited"] == 72 + 79


@pytest.mark.parametrize("kw,n", [(dict(design="one_t", effect=0.5, attrition=0.3), 21),
                                  (dict(design="two_prop", effect=0.35, p0=0.5, ratio=1.1, attrition=0.1,
                                        cluster_size=2, icc=0.1), 50),
                                  (dict(design="anova", effect=0.4, k=3, attrition=0.3, cluster_size=2, icc=0.1), 63)])
def test_SX151_TEACH_A01_full_reproducibility_script_self_check_ok_at_boundaries(tmp_path, kw, n):
    rep = report(DesignSpec(**kw), n)
    out = _rscript(rep["r_code"], tmp_path)
    checks = [x for x in out.splitlines() if x.startswith("check ")]
    assert checks and all(": OK " in x for x in checks), checks
    planned = next(x for x in out.splitlines() if x.startswith("planned counts:"))
    assert int(planned.split()[-1]) == rep["power_at_n"]["counts"]["recruited"] == sum(oracle(DesignSpec(**kw), n)["recruited"])


def test_SX151_TEACH_A01_equivalence_full_script_counts_exact(tmp_path):
    spec = EQ.MeanEquivSpec("equiv_two", diff=0.0, sd=1.0, lower=-0.5, upper=0.5, ratio=1.1, attrition=0.3)
    rep = EQ.report(spec, 50)
    out = _rscript(rep["r_code"], tmp_path)
    checks = [x for x in out.splitlines() if x.startswith("check ")]
    assert checks and all(": OK " in x for x in checks), checks


def test_SX150_AUD_015_fixture_expectations():
    """tests/fixtures/v151/SX150-AUD-015/expected.json (independent integer arithmetic, see its README): the app's
    counts at the fixture n equal the fixture's per-arm counts."""
    import json

    fx = json.loads((Path(__file__).parent / "fixtures" / "v151" / "SX150-AUD-015" / "expected.json").read_text())
    for name, c in fx.items():
        spec = DesignSpec(**c["spec"])
        rep = report(spec, c["n"])["power_at_n"]
        want = c["expected"]
        assert rep["counts"]["recruited"] == sum(want["recruited"]), name
        if spec.design in ("two_t", "two_prop"):
            assert rep["counts"]["n2"] == want["analysable"][1], name
        if "clusters" in want:
            assert rep["cluster"]["clusters_per_arm"] == want["clusters"], name
