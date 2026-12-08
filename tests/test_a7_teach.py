"""Alpha.7 workstream T (teach): EXT-A3-07 checked public boundaries of the Research Design engines, observed cell
descriptives of repeated-measures / mixed ANOVA (the disclosed alpha.6 ANOVA-GROUPS gap), REQ-12 / owner decision 1
preserve checks (run with tests/test_a6_tch*.py and tests/test_a5_teach.py).

Oracles are independent of the application: pinned values computed by the alpha.6 engine (bit-for-bit unchanged), and
for the cell descriptives a fresh Rscript (aggregate / tapply on the rows of the participants that afex analyses, chosen
by the oracle itself) plus pandas.
"""
from __future__ import annotations

import io
import math
import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.design import equivalence as E  # noqa: E402
from statexplore.design import power as P  # noqa: E402
from statexplore.design.power import DesignError, DesignSpec  # noqa: E402

BAD = [True, False, "0.5", None, 1 + 2j, float("nan"), float("inf"), -float("inf"), 10 ** 400, [0.5],
       np.array([0.5, 0.6]), np.float64("nan")]
BAD_IDS = ["true", "false", "str", "none", "complex", "nan", "inf", "-inf", "huge_int", "list", "array", "np_nan"]


# ============================================================================ EXT-A3-07: checked public boundaries

def _entries_power(spec: DesignSpec):
    """Every public entry of design.power that takes a specification (each must refuse with DesignError)."""
    return {
        "power": lambda: P.power(spec, 50),
        "power_explicit_effect": lambda: P.power(spec, 50, 0.4),
        "solve_n": lambda: P.solve_n(spec),
        "mde": lambda: P.mde(spec, 50),
        "curve": lambda: P.curve(spec, 4, 100),
        "report": lambda: P.report(spec, 50),
        "r_code": lambda: P.r_code(spec, 50),
        "recruitment": lambda: P.recruitment(spec, 50),
        "recruited_arms": lambda: P.recruited_arms(spec, 50),
        "n2_of": lambda: P.n2_of(spec, 50),
        "planned_n": lambda: P.planned_n(spec, 50),
        "cluster": lambda: P.cluster(spec, [50, 50]),
    }


@pytest.mark.parametrize("bad", BAD, ids=BAD_IDS)
@pytest.mark.parametrize("design,field,base", [
    ("two_t", "effect", {}), ("one_t", "effect", {}), ("correlation", "effect", {}),
    ("anova", "effect", {"k": 3}), ("one_prop", "effect", {"p0": 0.3}), ("two_prop", "p0", {"effect": 0.4}),
    ("two_t", "alpha", {"effect": 0.5}), ("two_t", "ratio", {"effect": 0.5}), ("two_t", "attrition", {"effect": 0.5}),
    ("two_t", "icc", {"effect": 0.5, "cluster_size": 5}), ("two_t", "sides", {"effect": 0.5}),
    ("anova", "k", {"effect": 0.25}), ("chi_square", "u", {"effect": 0.3}),
])
def test_ext_a3_07_every_public_entry_refuses_invalid_spec_fields(design, field, base, bad):
    """Red on alpha.6: power() never checked the specification (effect inf -> 1.0, True -> 0.9986, '0.5' -> TypeError),
    recruitment / cluster raised ZeroDivisionError / OverflowError / TypeError."""
    kw = {"effect": 0.5, **base, field: bad}
    for name, call in _entries_power(DesignSpec(design, **kw)).items():
        with pytest.raises(DesignError):
            call()
            pytest.fail(f"{name} accepted {field} = {bad!r}")


OUT_OF_DOMAIN = {"two_t": [11.0, -1e300, 1e300], "correlation": [2.0, -1.0, 1.0], "one_prop": [1.5, 0.0, 1.0, -0.2],
                 "anova": [-0.1, 11.0], "two_prop": [1.5, 0.0, 1.0]}
BASE = {"two_t": {"effect": 0.5}, "correlation": {"effect": 0.3}, "one_prop": {"effect": 0.4, "p0": 0.3},
        "anova": {"effect": 0.25, "k": 3}, "two_prop": {"effect": 0.4, "p0": 0.3}}
EXPLICIT = [(d, b, i) for d in BASE for b, i in [(x, y) for x, y in zip(BAD, BAD_IDS) if x is not None]
            + [(x, repr(x)) for x in OUT_OF_DOMAIN[d]]]


@pytest.mark.parametrize("design,bad,label", EXPLICIT, ids=[f"{d}-{i}" for d, _b, i in EXPLICIT])
def test_ext_a3_07_explicit_effect_checked_before_arithmetic(design, bad, label):
    """Red on alpha.6: power(correlation, effect = 2) and power(one_prop, effect = 1.5) raised ValueError (math domain);
    power(two_t, effect = 1e300) returned 1.0. (effect=None is the documented default: the specification's effect.)"""
    with pytest.raises(DesignError):
        P.power(DesignSpec(design, **BASE[design]), 50, bad)


@pytest.mark.parametrize("n", BAD + [0, -5, 2.5, 10 ** 9], ids=BAD_IDS + ["0", "-5", "2.5", "1e9"])
def test_ext_a3_07_sizes_checked_on_every_entry(n):
    s = DesignSpec("two_t", 0.5)
    calls = [lambda: P.power(s, n), lambda: P.recruitment(s, n), lambda: P.n2_of(s, n), lambda: P.mde(s, n),
             lambda: P.planned_n(s, n), lambda: P.curve(s, n, 100), lambda: P.curve(s, 4, n),
             lambda: E.power(E.MeanEquivSpec("equiv_one", 0.0, 1.0), n),
             lambda: E.recruitment(E.MeanEquivSpec("equiv_one", 0.0, 1.0), n)]
    if n is not None:           # the planned n of report / r_code is optional (None = no planned n)
        calls += [lambda: P.report(s, n), lambda: P.r_code(s, n), lambda: E.report(E.MeanEquivSpec("equiv_one", 0.0, 1.0), n)]
    if not (isinstance(n, int) and n == 10 ** 9):   # a cluster inflation of an effective n of 1e9 is computable
        calls.append(lambda: P.cluster(DesignSpec("two_t", 0.5, cluster_size=4, icc=0.1), n))
    for call in calls:
        with pytest.raises(DesignError):
            call()


def test_ext_a3_07_size_below_the_design_minimum_refused():
    s = DesignSpec("two_t", 0.5)
    for call in (lambda: P.power(s, 3), lambda: P.recruitment(s, 3), lambda: P.n2_of(s, 3), lambda: P.mde(s, 3),
                 lambda: P.planned_n(s, 3), lambda: P.planned_n(DesignSpec("anova", 0.25, k=4), 10)):
        with pytest.raises(DesignError):
            call()


def test_ext_a3_07_non_spec_objects_and_wrong_spec_class_refused():
    for obj in (None, {"design": "two_t", "effect": 0.5}, "two_t", E.MeanEquivSpec("equiv_one", 0.0, 1.0)):
        for call in (lambda: P.power(obj, 50), lambda: P.solve_n(obj), lambda: P.report(obj), lambda: P.r_code(obj)):
            with pytest.raises(DesignError):
                call()
    for obj in (None, DesignSpec("two_t", 0.5)):
        for call in (lambda: E.power(obj, 50), lambda: E.solve_n(obj), lambda: E.report(obj), lambda: E.r_code(obj)):
            with pytest.raises(DesignError):
                call()


def test_ext_a3_07_null_effect_stays_computable_through_power_only():
    """The null value is a legitimate power calculation (= the type I error rate: curves, MDE brackets, null checks);
    planning entries (solve_n / mde / report / r_code) still refuse a null planned effect."""
    two = DesignSpec("two_t", 0.5).validate()
    assert P.power(two, 50, 0) == pytest.approx(0.05, abs=1e-12)
    assert P.power(two, 50, 0.0) == P.power(DesignSpec("two_t", 0.0), 50)
    assert P.power(DesignSpec("one_t", 0.0, sides=1), 30) == pytest.approx(0.05, abs=1e-12)
    assert P.power(DesignSpec("correlation", 0.0), 30) == pytest.approx(0.05, abs=1e-12)
    assert P.power(DesignSpec("anova", 0.0, k=3), 30) == pytest.approx(0.05, abs=1e-12)
    assert P.power(DesignSpec("one_prop", 0.3, p0=0.3), 100) == pytest.approx(0.05, abs=1e-12)
    for d, kw in (("two_t", {}), ("correlation", {}), ("anova", {"k": 3}), ("one_prop", {"p0": 0.0 + 0.3})):
        eff = 0.3 if d == "one_prop" else 0.0
        for call in (P.solve_n, lambda s: P.mde(s, 50), P.report, P.r_code, lambda s: P.curve(s, 4, 50)):
            with pytest.raises(DesignError):
                call(DesignSpec(d, eff, **kw))
    # the private MDE path probes beyond the public effect bound exactly as before (bracket growth); unchanged values
    assert P._power_at(DesignSpec("two_t", 0.5).validate(), 4, 12.8) <= 1.0


# alpha.6 engine values (computed by the alpha.6 build of design.power / design.equivalence; repr, bit for bit)
PINNED = [
    ("two_t", {"effect": 0.5}, 64, "0.8014595579222544", 64, "0.4990691779658208"),
    ("one_t", {"effect": 0.5}, 34, "0.807777501279274", 34, "0.49502809797344066"),
    ("anova", {"effect": 0.25, "k": 4}, 180, "0.8039869128651759", 180, "0.24885894664746183"),
    ("correlation", {"effect": 0.3}, 85, "0.8003462498997717", 85, "0.29987564154649027"),
    ("one_prop", {"effect": 0.4, "p0": 0.3}, 150, "0.7475003980702296", 172, "0.40709535433274113"),
    ("two_prop", {"effect": 0.2, "p0": 0.35, "sides": 1}, 100, "0.7706830742376947", 109, "0.1943119326668336"),
    ("chi_square", {"effect": 0.3, "u": 3}, 120, "0.7958510932835051", 122, "0.30142112415098565"),
    ("regression_incremental", {"effect": 0.05, "k": 5, "u": 2}, 200, "0.8090602612837613", 196, "0.04892515854425243"),
]


@pytest.mark.parametrize("design,kw,n,pw,min_n,mde", PINNED, ids=[p[0] for p in PINNED])
def test_ext_a3_07_valid_reference_values_unchanged_bit_for_bit(design, kw, n, pw, min_n, mde):
    s = DesignSpec(design, **kw)
    assert repr(P.power(s, n)) == pw
    assert P.solve_n(s).min_n == min_n
    assert repr(P.mde(s, n)[0]) == mde
    rep = P.report(DesignSpec(design, **kw), n)
    assert repr(rep["power_at_n"]["power"]) == pw and rep["sample_size"]["min_n"] == min_n
    # integral floats / numpy scalars from stored projects are still accepted and give the same value
    assert repr(P.power(DesignSpec(design, **{k: (np.float64(v) if isinstance(v, float) else v) for k, v in kw.items()}),
                        float(n))) == pw


def test_ext_a3_07_mean_equivalence_values_unchanged_bit_for_bit():
    s = E.MeanEquivSpec("equiv_two", diff=0.1, sd=1.0, lower=-0.5, upper=0.5, ratio=1.5)
    assert repr(E.power(s, 90)) == "0.8977359905426837" and E.solve_n(s)["min_n"] == 68
    s = E.MeanEquivSpec("noninf_paired", diff=-0.1, sd=1.5, margin=0.4, direction="lower")
    assert repr(E.power(s, 40)) == "0.6651412803969772" and E.solve_n(s)["min_n"] == 58


@pytest.mark.parametrize("bad", BAD, ids=BAD_IDS)
@pytest.mark.parametrize("design,field", [("equiv_one", "diff"), ("equiv_two", "sd"), ("equiv_paired", "lower"),
                                          ("equiv_one", "upper"), ("noninf_one", "margin"), ("noninf_two", "alpha"),
                                          ("noninf_two", "ratio"), ("equiv_one", "attrition"), ("noninf_one", "direction"),
                                          ("equiv_one", "target")])
def test_ext_a3_07_mean_equivalence_public_entries_refuse_invalid_fields(design, field, bad):
    """Red on alpha.6: E.power / E.curve / E.recruitment never checked the specification (diff inf -> 0.0, sd nan -> a
    curve of zeros, '0.5' -> TypeError, attrition True -> ZeroDivisionError, sd 10**400 -> OverflowError)."""
    kw = {"diff": 0.1, "sd": 1.0, "lower": -0.5, "upper": 0.5, "margin": 0.3, field: bad}
    s = E.MeanEquivSpec(design, **kw)
    for name, call in {"power": lambda: E.power(s, 50), "solve_n": lambda: E.solve_n(s), "curve": lambda: E.curve(s, 50),
                       "report": lambda: E.report(s, 50), "r_code": lambda: E.r_code(s, 50),
                       "recruitment": lambda: E.recruitment(s, 50), "df_se": lambda: E.df_se(s, 50),
                       "n2_of": lambda: E.n2_of(s, 50), "planned_n": lambda: E.planned_n(s, 50),
                       "labels": lambda: E.labels(s), "notes": lambda: E.notes(s)}.items():
        with pytest.raises(DesignError):
            call()
            pytest.fail(f"{name} accepted {field} = {bad!r}")


@pytest.mark.parametrize("bad", BAD, ids=BAD_IDS)
def test_ext_a3_07_mean_equivalence_kernels_refuse_invalid_arguments(bad):
    good = dict(alpha=0.05, lower=-0.5, upper=0.5, theta=0.1, se=0.2, df=30)
    for k in good:
        with pytest.raises(DesignError):
            E.tost_power(**{**good, k: bad})
    good = dict(alpha=0.05, margin=0.3, direction="higher", theta=0.1, se=0.2, df=30)
    for k in good:
        with pytest.raises(DesignError):
            E.noninf_power(**{**good, k: bad})


def test_ext_a3_07_mean_equivalence_power_computable_on_the_null_side_planning_refused():
    """A difference on / outside a margin is computable (power <= alpha); only planning refuses it (impossible target)."""
    out = E.MeanEquivSpec("equiv_one", diff=0.7, sd=1.0, lower=-0.5, upper=0.5)
    assert 0 <= E.power(out, 40) <= 0.05
    edge = E.MeanEquivSpec("noninf_one", diff=-0.3, sd=1.0, margin=0.3, direction="higher")
    assert E.power(edge, 40) == pytest.approx(0.05, abs=1e-9)
    for call in (E.solve_n, E.report, E.r_code):
        with pytest.raises(DesignError, match="impossible target"):
            call(E.MeanEquivSpec("equiv_one", diff=0.7, sd=1.0, lower=-0.5, upper=0.5))


def test_ext_a3_07_generated_code_route_refuses_before_writing_a_script():
    """The R code (B-06 design view) is generated only from a checked specification and planned n."""
    for spec in (DesignSpec("two_t", float("inf")), DesignSpec("two_t", True), DesignSpec("two_t", "0.5"),
                 DesignSpec("two_t", 10 ** 400), DesignSpec("two_t", 0.5, alpha=float("nan"))):
        with pytest.raises(DesignError):
            P.r_code(spec)
    with pytest.raises(DesignError):
        P.r_code(DesignSpec("two_t", 0.5), float("inf"))
    for spec in (E.MeanEquivSpec("equiv_one", float("inf"), 1.0), E.MeanEquivSpec("equiv_one", 0.0, "1"),
                 E.MeanEquivSpec("equiv_one", 0.0, 10 ** 400)):
        with pytest.raises(DesignError):
            E.r_code(spec)
    # a valid specification still yields the same script as the report carries (unchanged path)
    rep = P.report(DesignSpec("two_t", 0.5), 80)
    assert P.r_code(DesignSpec("two_t", 0.5), 80, rep) == rep["r_code"]


@pytest.mark.parametrize("make", [
    lambda: DesignSpec("two_t", float("inf")), lambda: DesignSpec("two_t", True), lambda: DesignSpec("two_t", "0.5"),
    lambda: DesignSpec("two_t", 10 ** 400), lambda: DesignSpec("two_t", float("nan")),
    lambda: E.MeanEquivSpec("equiv_one", float("inf"), 1.0), lambda: E.MeanEquivSpec("equiv_one", 0.0, None),
], ids=["inf", "bool", "str", "huge", "nan", "eq_inf", "eq_none"])
def test_ext_a3_07_ui_calculate_click_shows_controlled_refusal(qtbot, monkeypatch, make):
    """The page's Calculate button (real click signal) with a specification the engine must refuse: a visible
    'Not calculated' reason, no stale result, R code / copy disabled; never an uncaught exception."""
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.calc.click()                                  # a valid default calculation first
    assert page.last is not None and page.code_btn.isEnabled()
    monkeypatch.setattr(page, "spec", make)
    page.show()
    qtbot.mouseClick(page.calc, Qt.LeftButton)
    assert page.last is None and "Not calculated" in page.out.toPlainText()
    assert not page.code_btn.isEnabled() and not page.copy_btn.isEnabled()


# ============================================================================ RM / mixed ANOVA observed cell descriptives

CELL_TITLE = "Cell descriptives (observed): participants per cell"


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "continuous")
    for v in ("cond", "cond2", "grp"):
        if v in df.columns:
            ds.set_variable_field(v, "measure", "nominal")
    return ds, p


def _run(r_session, ds, key, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.schema import Status

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: [v] if isinstance(v, str) else v for k, v in vars_.items()},
                          {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


_R_ORACLE = r"""
d <- read.csv("d.csv", stringsAsFactors = FALSE)
w <- strsplit(Sys.getenv("SX_WITHIN"), ",")[[1]]; b <- Sys.getenv("SX_BETWEEN"); f <- c(w, if (nzchar(b)) b)
d <- d[stats::complete.cases(d[, c("id", "y", f)]), ]
need <- nrow(unique(d[w]))                             # every within cell
have <- tapply(do.call(paste, c(d[w], sep = "\r")), d$id, function(x) length(unique(x)))
d <- d[d$id %in% as.numeric(names(have)[have == need]), ]
pm <- aggregate(d["y"], d[c("id", f)], mean)           # one value per participant per cell
st <- aggregate(pm["y"], pm[f], function(v) c(n = length(v), m = mean(v), s = sd(v)))
no <- aggregate(d["y"], d[f], length)
out <- data.frame(st[f], n_participants = st$y[, "n"], mean = st$y[, "m"], sd = st$y[, "s"])
out$n_observations <- no$y[match(do.call(paste, out[f]), do.call(paste, no[f]))]
out$se <- out$sd / sqrt(out$n_participants)
h <- qt(0.975, out$n_participants - 1) * out$se
out$ci_low <- out$mean - h; out$ci_high <- out$mean + h
write.csv(out, stdout(), row.names = FALSE)
cat("PARTICIPANTS", length(unique(d$id)), "\n")
"""


def _r_oracle(csv: Path, within: list[str], between: str = "") -> tuple[pd.DataFrame, int]:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    (csv.parent / "oracle.R").write_text(_R_ORACLE, encoding="utf-8")
    run = subprocess.run([str(rs), "--vanilla", "oracle.R"], cwd=csv.parent, capture_output=True, text=True,
                         timeout=300, env=dict(os.environ, SX_WITHIN=",".join(within), SX_BETWEEN=between))
    assert run.returncode == 0, run.stderr[-2000:]
    body, tail = run.stdout.rsplit("PARTICIPANTS", 1)
    return pd.read_csv(io.StringIO(body), dtype={k: str for k in within + ([between] if between else [])}), int(tail)


def _pandas_oracle(df: pd.DataFrame, within: list[str], between: str = "") -> pd.DataFrame:
    f = within + ([between] if between else [])
    d = df.dropna(subset=["id", "y", *f])
    need = len(d[within].drop_duplicates())
    keep = d.groupby("id").apply(lambda g: len(g[within].drop_duplicates()) == need)
    d = d[d["id"].isin(keep[keep].index)]
    pm = d.groupby(["id", *f], as_index=False)["y"].mean()
    g = pm.groupby(f)["y"]
    out = pd.DataFrame({"n_participants": g.size(), "mean": g.mean(), "sd": g.std(ddof=1)})
    out["n_observations"] = d.groupby(f)["y"].size()
    return out


def _cell_table(res):
    from statexplore.analysis.effect_table import group_tables

    tabs = [t for t in group_tables(res) if t.name == CELL_TITLE]
    assert len(tabs) == 1, [t.name for t in group_tables(res)]
    return tabs[0]


def _compare(table, oracle: pd.DataFrame, labels: list[str]):
    c = table.columns
    got = {tuple(str(r[c.index(k)]) for k in labels): dict(zip(c, r)) for r in table.rows}
    want = {tuple(str(r[k]) for k in labels): r for _, r in oracle.iterrows()}
    assert set(got) == set(want), (sorted(got), sorted(want))
    for key, w in want.items():
        g = got[key]
        assert g["n_participants"] == int(w["n_participants"]) and g["n_observations"] == int(w["n_observations"])
        for k in ("mean", "sd", "se", "ci_low", "ci_high"):
            assert g[k] == pytest.approx(float(w[k]), rel=1e-10, abs=1e-12), (key, k)


def _rm_data(seed=7, n=10, levels=("a", "b", "c")):
    rng = np.random.default_rng(seed)
    subj = rng.normal(50, 8, n)
    rows = []
    for i in range(n):
        for j, lv in enumerate(levels):
            rows.append({"id": i + 1, "cond": lv, "y": subj[i] + 2.5 * j + rng.normal(0, 3 + j)})
    return pd.DataFrame(rows)


@pytest.mark.r
def test_anova_rm_cells_one_within_factor_excluded_participant_matches_r(r_session, tmp_path):
    """Red on alpha.6 (no cell block for RM ANOVA). Participant 4 lacks cell 'c' (excluded by afex): the cells count the
    9 analysed participants, never the 10 imported or the 29 rows."""
    df = _rm_data()
    df = df[~((df["id"] == 4) & (df["cond"] == "c"))]
    ds, csv = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_rm", dependent="y", id="id", within="cond")
    tab = _cell_table(res)
    want, n_part = _r_oracle(csv, ["cond"])
    assert n_part == 9 == res.n_used
    _compare(tab, want, ["cond"])
    pdo = _pandas_oracle(df, ["cond"])
    assert [int(x) for x in pdo["n_participants"]] == [9, 9, 9] and [int(x) for x in pdo["n_observations"]] == [9, 9, 9]
    # the participant / observation distinction, the dependence rule and the observed-vs-EMM labels are in the note
    for phrase in ("n_participants", "n_observations", "ON ITS OWN", "must not be used to compare cells",
                   "Estimated marginal means"):
        assert phrase in tab.notes
    # the frozen table inventory is unchanged: the cell block is supplementary, never one of result.tables
    assert CELL_TITLE not in [t.name for t in res.tables]
    assert any(t.name.startswith("Estimated marginal means") for t in res.tables)


@pytest.mark.r
def test_anova_rm_cells_two_within_factors_with_replicate_rows_matches_r(r_session, tmp_path):
    """Replicate rows in a cell: afex analyses each participant's cell mean, so n_observations > n_participants and the
    mean / SD / SE / interval are those of the participant means (as analysed), stated in the note."""
    rng = np.random.default_rng(11)
    rows = []
    for i in range(8):
        s = rng.normal(20, 4)
        for a in ("x", "y"):
            for b in ("p", "q", "r"):
                reps = 2 if (i < 3 and a == "x" and b == "q") else 1
                for _ in range(reps):
                    rows.append({"id": i + 1, "cond": a, "cond2": b, "y": s + (a == "y") * 1.5 + rng.normal(0, 2)})
    df = pd.DataFrame(rows)
    ds, csv = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_rm", dependent="y", id="id", within=["cond", "cond2"])
    tab = _cell_table(res)
    want, n_part = _r_oracle(csv, ["cond", "cond2"])
    assert n_part == 8
    _compare(tab, want, ["cond", "cond2"])
    c = tab.columns
    xq = next(r for r in tab.rows if r[c.index("cond")] == "x" and r[c.index("cond2")] == "q")
    assert xq[c.index("n_participants")] == 8 and xq[c.index("n_observations")] == 11
    assert "more than one row in a cell" in tab.notes
    # first factor varies slowest (display order)
    assert [r[c.index("cond")] for r in tab.rows] == ["x"] * 3 + ["y"] * 3


@pytest.mark.r
def test_anova_mixed_cells_unbalanced_groups_match_r(r_session, tmp_path):
    """Mixed ANOVA: cells = within x between; each between group counts only its own participants (5 vs 7, one excluded
    for a missing within cell)."""
    df = _rm_data(seed=3, n=13)
    df["grp"] = np.where(df["id"] <= 6, "g1", "g2")
    df.loc[df["grp"] == "g2", "y"] += 4.0
    df = df[~((df["id"] == 2) & (df["cond"] == "b"))]
    ds, csv = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_mixed", dependent="y", id="id", within="cond", between="grp")
    tab = _cell_table(res)
    want, n_part = _r_oracle(csv, ["cond"], "grp")
    assert n_part == 12
    _compare(tab, want, ["cond", "grp"])
    c = tab.columns
    assert sorted({(r[c.index("grp")], r[c.index("n_participants")]) for r in tab.rows}) == [("g1", 5), ("g2", 7)]
    # interval rule: one-sample t interval of the participant values of THAT cell (df = n_participants - 1)
    r0 = dict(zip(c, tab.rows[0]))
    sub = df[(df["cond"] == r0["cond"]) & (df["grp"] == r0["grp"]) & (df["id"] != 2)]["y"].to_numpy()
    lo, hi = st.t.interval(0.95, len(sub) - 1, loc=sub.mean(), scale=sub.std(ddof=1) / math.sqrt(len(sub)))
    assert (r0["ci_low"], r0["ci_high"]) == pytest.approx((lo, hi), rel=1e-10)


@pytest.mark.r
def test_anova_rm_cells_reach_display_export_clipboard_and_report(r_session, tmp_path, qtbot):
    """The block is shown (unheaded, before the headed result tables), exported (xlsx sheet / docx section), copied
    (Copy tables) and reported (participants and observations named separately)."""
    import docx
    import openpyxl
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis import reporting as rep
    from statexplore.analysis.interpret import tables_tsv
    from statexplore.ata_gui import displayed_tables
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.gui.result_view import build_html

    df = _rm_data(seed=5, n=6)
    ds, _ = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_rm", dependent="y", id="id", within="cond")
    tab = _cell_table(res)
    c = tab.columns
    assert c == ["cond", "n_participants", "n_observations", "mean", "sd", "se", "ci_low", "ci_high"]
    doc = QTextDocument()
    html_ = build_html(doc, res, {})
    doc.setHtml(html_)
    shown = displayed_tables(doc)
    headed = [t["title"] for t in shown if t["title"] is not None]
    assert headed == [t.name for t in res.tables]               # the headed (frozen-shape) tables are unchanged
    assert html_.index(CELL_TITLE) < html_.index("<h3>ANOVA table")
    blk = next(t for t in shown if t["title"] is None and t["rows"][0][:3] == ["cond", "n_participants", "n_observations"])
    for row, disp in zip(tab.rows, blk["rows"][1:]):
        assert disp[0] == row[0] and disp[1] == str(row[1]) and disp[2] == str(row[2])
        assert disp[3] == rep.fmt_number(row[3]) and disp[4] == rep.fmt_number(row[4])
    write_xlsx([res], tmp_path / "r.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "r.xlsx")
    ws = wb[next(n for n in wb.sheetnames if n.endswith("groups"))]
    cells = [[x.value for x in r] for r in ws.iter_rows()]
    assert cells[0] == c and [r[c.index("mean")] for r in cells[1:]] == pytest.approx([r[3] for r in tab.rows], rel=1e-14)
    write_docx([res], {}, tmp_path / "r.docx", include_code=False)
    assert any(p.text == CELL_TITLE for p in docx.Document(str(tmp_path / "r.docx")).paragraphs)
    tsv = tables_tsv(res)
    assert CELL_TITLE in tsv and repr(tab.rows[0][3]) in tsv
    for level in rep.LEVELS:
        for style in rep.STYLES:
            r = rep.render(res, level, style)
            want = "; ".join(f"{row[0]}: n = 6 participants (6 observations), mean = {rep.fmt_number(row[3])}, "
                             f"SD = {rep.fmt_number(row[4])}" for row in tab.rows)
            assert want in r.sections["Key facts (from this result)"] and want in r.sections["Results"]


def test_anova_cell_block_reader_keeps_oneway_group_block_and_skips_malformed():
    """Unit check of the reader: group_descriptives (EXT-A5-04) first, then cell_descriptives; malformed skipped."""
    from statexplore.analysis import reporting
    from statexplore.analysis.effect_table import group_tables
    from statexplore.core.schema import AnalysisResult, EngineInfo

    def rec(name, cols, data, notes=""):
        return {"name": name, "columns": cols, "data": dict(zip(cols, data)), "notes": notes}

    res = AnalysisResult(kind="anova_oneway", title="t", engine=EngineInfo("R", "4"), script="", inputs={})
    res.values["supplement"] = {
        "group_descriptives": [rec("Group descriptives (observed): g", ["group", "n", "mean", "sd"],
                                   [["a", "b"], [3, 4], [1.0, 2.0], [0.5, 0.6]])],
        "cell_descriptives": [rec(CELL_TITLE, ["cond", "n_participants", "n_observations", "mean", "sd"],
                                  [["a"], [5], [7], [1.5], [0.2]]),
                              {"name": "bad", "columns": ["a", "b"], "data": {"a": [1]}}]}
    assert [t.name for t in group_tables(res)] == ["Group descriptives (observed): g", CELL_TITLE]
    lines = reporting.group_desc_lines(res)
    assert f"a: n = 3, mean = {reporting.fmt_number(1.0)}, SD = {reporting.fmt_number(0.5)}" in lines[0]
    assert (f"a: n = 5 participants (7 observations), mean = {reporting.fmt_number(1.5)}, "
            f"SD = {reporting.fmt_number(0.2)}") in lines[1]
