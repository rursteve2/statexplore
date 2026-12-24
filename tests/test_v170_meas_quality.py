"""v1.7.0 workstream meas (group D, tracker D01): measurement quality - model-based reliability (omega), AVE, HTMT /
HTMT2, residual and cross-loading diagnostics, compatibility rules and the no-verdict rule.

References: tests/fixtures/v170/oracle/b01_d01_population.json (independent: exact fractions + NumPy, no lavaan /
semTools / statexplore). Tolerances (docs/v1.7.0/PLAN.md, predeclared): population algebra exact (Fraction) or 1e-10;
lavaan / semTools estimates vs the oracle 1e-6; semTools vs the app's formulas on the same estimates 1e-8
(quality.CHECK_TOL, same arithmetic in two implementations).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace

import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import quality as Q
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
ORACLE = json.loads((ROOT / "tests/fixtures/v170/oracle/b01_d01_population.json").read_text(encoding="utf-8"))
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ["a1", "a2", "a3", "b1", "b2", "b3"]
HAVE_R = sem_library() is not None             # freeze fix: the app's own R libraries (tests/v170_rlib.py)


def _pop_exact() -> list[list[F]]:
    lines = (INPUTS / "population_cov.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0].split(",") == ["item"] + ITEMS
    return [[F(x) for x in ln.split(",")[1:]] for ln in lines[1:]]


# ---- D01: population algebra (no R) ---------------------------------------------------------------------------------

def test_D01_ave_omega_exact_from_population_parameters():
    """AVE A = (.64 + .49 + .36)/3 = 1.49/3 exactly; omega and AVE of both factors equal the oracle fractions."""
    la, lb = [F("0.8"), F("0.7"), F("0.6")], [F("0.85"), F("0.75"), F("0.65")]
    assert Q.ave_standardized(la) == F("1.49") / 3 == F(ORACLE["factor_A"]["ave_exact"])
    assert Q.ave(la, F(1), [F(1)] * 3) == F("1.49") / 3                       # general formula, unit variances
    assert Q.ave_standardized(lb) == F(ORACLE["factor_B"]["ave_exact"])
    th = lambda ls: [1 - x * x for x in ls]  # noqa: E731
    assert Q.omega_simple(la, F(1), th(la)) == F(ORACLE["factor_A"]["omega_composite_reliability_exact"])
    assert Q.omega_simple(lb, F(1), th(lb)) == F(ORACLE["factor_B"]["omega_composite_reliability_exact"])
    # the general matrix formula reproduces the simplified one exactly for simple structure
    L = [[x, 0] for x in la] + [[0, x] for x in lb]
    Phi = [[F(1), F("0.4")], [F("0.4"), F(1)]]
    S = _pop_exact()
    assert Q.omega_general(L, Phi, S, [0, 1, 2]) == F(ORACLE["factor_A"]["omega_composite_reliability_exact"])
    assert Q.omega_general(L, Phi, S, [3, 4, 5]) == F(ORACLE["factor_B"]["omega_composite_reliability_exact"])


def test_D01_htmt_exact_parts_and_htmt2_from_population_matrix():
    R = _pop_exact()
    h, ma, mb = Q.htmt_parts(R, [0, 1, 2], [3, 4, 5])
    o = ORACLE["htmt"]
    assert (h, ma, mb) == (F(o["mean_heterotrait_exact"]), F(o["mean_monotrait_A_exact"]),
                           F(o["mean_monotrait_B_exact"]))
    assert h * h / (ma * mb) == F(o["htmt_squared_exact"])
    assert abs(Q.htmt(R, [0, 1, 2], [3, 4, 5]) - o["htmt"]) <= 1e-10
    assert abs(Q.htmt2(R, [0, 1, 2], [3, 4, 5]) - o["htmt2_geometric"]) <= 1e-10


def test_D01_negative_control_mutated_loading_changes_ave():
    """Mutation: a2 loading .70 -> .71 must break the exact AVE identity (the check is not vacuous)."""
    assert Q.ave_standardized([F("0.8"), F("0.71"), F("0.6")]) != F("1.49") / 3


# ---- compatibility rules (no R) -------------------------------------------------------------------------------------

def test_QUAL_structure_flags_cross_loadings_residual_covariances_regressions():
    m = parse(CFA + "B =~ a3\na1 ~~ a2\n")
    st = Q.structure(m)
    assert st["factors"]["A"]["cross_loading_items"] == ["a3"] and st["factors"]["B"]["cross_loading_items"] == ["a3"]
    assert st["factors"]["A"]["residual_covariances"] == [["a1", "a2"]]
    assert Q.model_reason(m) is None
    reg = parse(CFA + "B ~ A\n")
    assert "regressions" in Q.model_reason(reg) and "B ~ A" in Q.model_reason(reg)
    second = parse(CFA + "G =~ A + B\n")
    assert "second-order" in Q.model_reason(second)


def _fake_groups(L, Phi, Theta, items, facs):
    p = len(items)
    S = [[sum(L[i][a] * Phi[a][b] * L[j][b] for a in range(len(facs)) for b in range(len(facs))) + Theta[i][j]
          for j in range(p)] for i in range(p)]
    mat = lambda M, r, c: {"rows": r, "cols": c, "m": M}  # noqa: E731
    std = [[L[i][a] * Phi[a][a] ** 0.5 / S[i][i] ** 0.5 for a in range(len(facs))] for i in range(p)]
    return [{"lambda": mat(L, items, facs), "theta": mat(Theta, items, items), "psi": mat(Phi, facs, facs),
             "implied": mat(S, items, items), "observed": mat(S, items, items), "std_lambda": mat(std, items, facs)}]


def test_QUAL_cross_loading_refuses_ave_and_labels_general_omega():
    m = parse(CFA + "B =~ a3\n")
    L = [[.8, 0], [.7, 0], [.5, .3], [0, .85], [0, .75], [0, .65]]
    Th = [[1 - (L[i][0] ** 2 + L[i][1] ** 2) if i == j else 0 for j in range(6)] for i in range(6)]
    q = Q.compute(_fake_groups(L, [[1, .4], [.4, 1]], Th, ITEMS, ["A", "B"]), m)
    a = q["groups"][0]["factors"]["A"]
    assert a["ave"]["computed"] is False and "more than one factor" in a["ave"]["reason"]
    assert a["omega"]["formula"] == "general" and "cross-loading items a3" in a["omega"]["formula_note"]
    assert "omega_simple_formula" not in a["omega"]
    # review P3-3: the composite value includes B's variance; the factor-only value counts A's loadings only
    S = q["groups"][0]["factors"]
    assert "composite omega" in a["omega"]["composite_note"]
    Sig = [[sum(L[i][x] * [[1, .4], [.4, 1]][x][y] * L[j][y] for x in range(2) for y in range(2)) + Th[i][j]
            for j in range(6)] for i in range(6)]
    expect = (.8 + .7 + .5) ** 2 / sum(Sig[i][j] for i in range(3) for j in range(3))
    assert abs(a["omega"]["omega_factor_only_implied"] - expect) <= 1e-12
    assert a["omega"]["omega_factor_only_implied"] < a["omega"]["omega_implied"]
    assert "composite_note" not in S["B"]["omega"] or S["B"]["cross_loading_items"]
    assert q["groups"][0]["htmt"][0]["computed"] is False                      # shared item a3


def test_QUAL_residual_covariance_uses_general_omega_denominator():
    m = parse(CFA + "a1 ~~ a2\n")
    L = [[.8, 0], [.7, 0], [.6, 0], [0, .85], [0, .75], [0, .65]]
    Th = [[1 - L[i][0] ** 2 - L[i][1] ** 2 if i == j else 0 for j in range(6)] for i in range(6)]
    Th[0][1] = Th[1][0] = 0.1
    q = Q.compute(_fake_groups(L, [[1, .4], [.4, 1]], Th, ITEMS, ["A", "B"]), m)
    a = q["groups"][0]["factors"]["A"]
    assert a["omega"]["formula"] == "general" and "residual covariances enter the denominator" in \
        a["omega"]["formula_note"]
    # the residual covariance lowers omega relative to the (inapplicable) simplified formula
    assert a["omega"]["omega_implied"] < Q.omega_simple([.8, .7, .6], 1, [.36, .51, .64])
    assert a["ave"]["computed"] is True                                         # AVE = mean item R^2 still defined


def test_QUAL_mixed_item_direction_blocks_unit_weight_omega():
    m = parse(CFA)
    L = [[.8, 0], [-.7, 0], [.6, 0], [0, .85], [0, .75], [0, .65]]
    Th = [[1 - L[i][0] ** 2 - L[i][1] ** 2 if i == j else 0 for j in range(6)] for i in range(6)]
    q = Q.compute(_fake_groups(L, [[1, .4], [.4, 1]], Th, ITEMS, ["A", "B"]), m)
    a = q["groups"][0]["factors"]["A"]
    assert a["omega"]["computed"] is False and "a2" in a["omega"]["reason"] and "reverse-score" in \
        a["omega"]["reason"]
    assert q["groups"][0]["factors"]["B"]["omega"]["computed"] is True
    h = q["groups"][0]["htmt"][0]                     # review P4-2: absolute values flagged in the row
    assert ["a1", "a2"] in h["negative_correlations"] and ["a2", "b1"] in h["negative_correlations"]


FORBIDDEN = re.compile(r"\b(is valid|are valid|validity (is )?(established|supported|confirmed)|discriminant "
                       r"validity (is )?(established|supported|confirmed)|acceptable|good reliability|"
                       r"adequate reliability|passes|fails the)\b", re.I)


def test_QUAL_no_automated_validity_verdict_wording():
    texts = list(Q.DEFINITIONS.values()) + Q.LIMITATIONS
    src = (ROOT / "src/statexplore/analysis/sem/quality.py").read_text(encoding="utf-8")
    for t in texts:
        assert not FORBIDDEN.search(t), t
    assert not re.search(r"(>=|>|<)\s*0?\.(5|7|85|9)\b", src.split("# ---- tables")[1])   # no cut-offs in tables


# ---- R routes -------------------------------------------------------------------------------------------------------

def _rscript(tmp_path, body: str) -> dict:
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    out = tmp_path / "out.json"
    script = tmp_path / "q.R"
    script.write_text(body + f"\nwriteLines(jsonlite::toJSON(sx_out, auto_unbox = TRUE, null = 'null', na = "
                             f"'null', digits = I(17), force = TRUE), {json.dumps(out.as_posix())})\n",
                      encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True,
                          text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.r
@pytest.mark.skipif(not HAVE_R, reason="the v1.7.0 SEM packages not found in the application's R libraries")
def test_D01_semtools_and_app_formulas_on_population_matrix_vs_oracle(tmp_path):
    """The app's block code (quality.r_lines) on a CFA fitted to population_cov.csv (covariance input, N = 1000,
    std.lv, as the oracle's cfa_on_matrix_stdlv): omega / AVE vs the oracle within 1e-6 (fitted estimates), HTMT /
    HTMT2 from the matrix within 1e-10 (algebra), semTools vs the app's formulas within 1e-8."""
    pop = (INPUTS / "population_cov.csv").as_posix()
    body = "\n".join([
        "suppressMessages({library(lavaan); library(semTools)})",
        f"pop <- as.matrix(utils::read.csv({json.dumps(pop)}, row.names = 1))",
        "sx_model <- 'A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3'",
        "sx_fit <- lavaan::cfa(sx_model, sample.cov = pop, sample.nobs = 1000, std.lv = TRUE)",
        "sx_blocks <- list()", *Q.r_lines(), "sx_out <- sx_blocks[['measurement_quality']]"])
    raw = _rscript(tmp_path, body)
    ctx = SimpleNamespace(model=parse(CFA), binding=SimpleNamespace(names=SimpleNamespace(from_r={}),
                                                                     group_labels=[]))
    q = Q._parse(raw, ctx)
    assert q["computed"] and q["check"]["agree"] and q["check"]["compared"] == 10, q["check"]
    for f, key in (("A", "factor_A"), ("B", "factor_B")):
        rec = q["groups"][0]["factors"][f]
        o = ORACLE[key]
        assert rec["omega"]["formula"] == "simple"
        for k in ("omega_implied", "omega_observed", "omega_simple_formula"):
            assert abs(rec["omega"][k] - o["omega_composite_reliability"]) <= 1e-6, (f, k)
        for k in ("ave_implied", "ave_observed", "ave_standardized_loadings"):
            assert abs(rec["ave"][k] - o["ave"]) <= 1e-6, (f, k)
        assert abs(q["semtools"]["omega_implied"][f][0] - o["omega_composite_reliability"]) <= 1e-6
        assert abs(q["semtools"]["ave_observed"][f][0] - o["ave"]) <= 1e-6
    pair = q["groups"][0]["htmt"][0]
    assert abs(pair["htmt"] - ORACLE["htmt"]["htmt"]) <= 1e-10
    assert abs(pair["htmt2"] - ORACLE["htmt"]["htmt2_geometric"]) <= 1e-10
    M = q["groups_raw"][0]["htmt"]
    sem_htmt = [v for row in M["m"] for v in row if v is not None and abs(v - 1) > 1e-12 and v != 0]
    assert sem_htmt and all(abs(v - ORACLE["htmt"]["htmt"]) <= 1e-10 for v in sem_htmt)


@pytest.fixture(scope="module")
def r_session(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None or not HAVE_R:
        pytest.skip("R or the v1.7.0 SEM packages not found in the application's R libraries")
    w = RWorker()
    w.start()
    try:
        yield RSession(w, tmp_path_factory.mktemp("sem_quality"))
    finally:
        w.stop()


@pytest.mark.r
def test_QUAL_block_in_multigroup_cfa_continuous(r_session):
    res, _ = E.fit(r_session, import_file(INPUTS / "continuous.csv"),
                   parse(CFA, SemOptions(group="group", group_equal=("loadings",))))
    q = res.values["sem"]["blocks"]["measurement_quality"]
    assert q["schema"] == Q.QUALITY_SCHEMA and q["computed"]
    assert [g["group"] for g in q["groups"]] == ["A", "B"]
    assert q["check"]["agree"] and q["check"]["compared"] == 20
    for g in q["groups"]:
        for f in ("A", "B"):
            rec = g["factors"][f]
            assert rec["scale"] == "continuous" and rec["omega"]["formula"] == "simple"
            assert abs(rec["omega"]["omega_implied"] - rec["omega"]["omega_simple_formula"]) <= 1e-12
    assert q["cross_loading_mi"]["rows"] and "exploratory" in q["cross_loading_mi"]["note"]
    assert len(q["residual_cor"]) == 2
    names = [t.name for t in res.tables]
    assert "Measurement quality (reliability and AVE)" in names and "HTMT (heterotrait-monotrait ratio)" in names
    assert "Cross-loading prompts (exploratory)" in names and "Largest residual correlations" in names
    for t in res.tables:
        assert not FORBIDDEN.search(" ".join([t.name, t.notes or ""] + [str(x) for r in t.rows for x in r]))


@pytest.mark.r
def test_QUAL_ordinal_values_carry_latent_response_scale_labels(r_session):
    from statexplore.core.variables import Measure

    ds = import_file(INPUTS / "ordinal.csv")
    for n in ITEMS:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    res, _ = E.fit(r_session, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=tuple(ITEMS))))
    q = res.values["sem"]["blocks"]["measurement_quality"]
    assert q["computed"] and q["check"]["agree"]
    assert {r["scale"] for r in q["groups"][0]["factors"].values()} == {"latent_response"}
    assert "latent-response scale" in q["definitions"]["scale_latent_response"]
    ordc = q["semtools"]["omega_ordinal_composite"]
    assert set(ordc) == {"A", "B"} and all(0 < v[0] < 1 for v in ordc.values())
    tab = next(t for t in res.tables if t.name.startswith("Measurement quality"))
    assert all(r[3] == "latent-response scale (polychoric)" for r in tab.rows)
    assert "omega (ordinal composite scale)" in tab.columns
    ht = next(t for t in res.tables if t.name.startswith("HTMT"))      # review P3-2: scale labelled
    assert ht.columns[2] == "scale" and all(r[2] == "latent-response scale (polychoric)" for r in ht.rows)
    assert "polychoric" in ht.notes


@pytest.mark.r
def test_QUAL_regression_model_is_not_computed_with_reason(r_session):
    res, _ = E.fit(r_session, import_file(INPUTS / "continuous.csv"), parse(CFA + "B ~ A\n"))
    q = res.values["sem"]["blocks"]["measurement_quality"]
    assert q["computed"] is False and "measurement models (CFA) only" in q["reason"]
    tab = next(t for t in res.tables if t.name == "Measurement quality")
    assert tab.rows[0][0].startswith("not computed")
