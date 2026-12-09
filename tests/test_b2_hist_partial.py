"""Beta.2 historical partial references (directive 45C.2 section 7, workstream hist): register rows that the beta.1
reconciliation resolved only partly (docs/v1.4.0-beta.1/final_evidence/historical_rows.csv), and historical surviving
mutants named in the alpha.3 audit reports that still had no killing test.

W1-AUD-14 (C03 Welch diagnostics), AUD2-10 (display names present, not only aliases absent), AUD3-05 (exact ordinal
position mapping for C32 / C33 / C35 / C36), AUD4B-03 (bounded sample-size search), AUD23-02 (--release-only privacy
check executed, not read), AUD7 carry-over mutants N07 / N08 (LP time limit), N14 (migration-backup .partial) and N19
(one-letter queries). Expected values come from SciPy / own formulas, never from application output.
"""
from __future__ import annotations

import math
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.core.schema import Status  # noqa: E402
from w103_util import errors, load, run, tab  # noqa: E402

CONT = "continuous"


# ===================================================================================================== W1-AUD-14 (C03)
def test_w1_aud_14_welch_record_carries_the_per_group_shapiro_screening(r_session, tmp_path):
    """The C02 half is test_w1_02_ttests::test_diagnostics_are_typed_as_screening_not_proof; the same code path serves
    C03 (t_welch), which no test asserted (a mutant restricting _group_screening to t_independent survived)."""
    from statexplore.core.typed_result import typed_record

    rng = np.random.default_rng(15)
    a, b = rng.normal(0, 1, 20), rng.normal(0, 3, 25)
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["a"] * 20 + ["b"] * 25})
    rec = typed_record(run(r_session, load(tmp_path, df, {"y": CONT}), "t_welch", {"dependent": ["y"], "group": ["g"]}))
    sw = [d for d in rec["diagnostics"] if d["check"].startswith("Shapiro-Wilk normality, group")]
    assert [d["check"][-1] for d in sw] == ["a", "b"]
    for d, x in zip(sw, (a, b)):
        ref = st.shapiro(x)
        assert d["statistic"]["value"] == pytest.approx(ref.statistic, rel=1e-6)
        assert d["p"] == pytest.approx(ref.pvalue, rel=1e-4, abs=1e-6)
        assert "never changes the test" in d["interpretation"]
    assert rec["capability_id"] == "C03"                       # screening never switched Welch to Student


# ===================================================================================================== AUD2-10
@pytest.mark.parametrize("key,cols,named", [("glm_poisson", ("x", "x3"), "x3"), ("glm_poisson", ("g", "gb"), "gb"),
                                            ("lm_robust", ("x", "x3"), "x3")])
def test_aud2_10_alias_failures_name_the_users_variables(r_session, tmp_path, key, cols, named):
    """The historical test asserted only that internal aliases (v00x) are absent; a mutant blanking the names passed."""
    rng = np.random.default_rng(203)
    n = 60
    x = rng.normal(size=n)
    g = rng.choice(["a", "b"], n)
    df = pd.DataFrame({"y": rng.poisson(3, n).astype(float), "x": x, "x3": 3 * x - 2, "g": g, "gb": (g == "b") * 1.0})
    res = run(r_session, load(tmp_path, df, {"y": CONT, "x": CONT, "x3": CONT, "gb": CONT}), key,
              {"dependent": ["y"], "predictors": list(cols)})
    msg = errors(res)
    assert res.status is Status.FAILED and "aliased" in msg, res.messages
    assert re.search(rf"\b{named}\b", msg), msg
    assert not re.search(r"\bv0\d\d", msg), msg


# ===================================================================================================== AUD3-05
@pytest.mark.parametrize("key,group", [("mann_whitney", "two"), ("kruskal_wallis", "grp"), ("ks_two_sample", "two"),
                                       ("dunn", "grp")])
def test_aud3_05_positions_table_states_the_exact_mapping(r_session, tmp_path, key, group):
    """C32 / C33 / C35 / C36 (named in the finding): ordinal codes 0, 2, 5, 9 are analysed as positions 1..4 and the
    table states exactly that; the grouping variable keeps its labels (AUD4A-06). Kills a 'position = code' mutant."""
    codes = np.tile([0.0, 2.0, 5.0, 9.0, 2.0, 5.0], 6)
    df = pd.DataFrame({"y": codes, "grp": np.repeat(["g1", "g2", "g3"], 12), "two": np.repeat(["u", "v"], 18)})
    res = run(r_session, load(tmp_path, df, {"y": "ordinal"}), key, {"dependent": ["y"], "group": [group]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    m = tab(res, "Ordinal category positions")
    assert [(r["variable"], float(r["code"]), r["position"]) for r in m] == \
        [("y", 0.0, 1), ("y", 2.0, 2), ("y", 5.0, 3), ("y", 9.0, 4)]


# ===================================================================================================== AUD4B-03
def test_aud4b_03_sample_size_search_is_bounded_and_refuses_fast(monkeypatch):
    """The correction replaced an exhaustive scan (GUI freeze for small effects) by gallop + bisection. Counting power
    evaluations (no wall clock): an unreachable effect is refused after O(log MAX_N) evaluations, and an ordinary
    solve stays O(log n) and still verifies the preceding size below target. A linear-scan mutant fails both bounds."""
    from statexplore.design import power as P

    calls = []
    real = P._power_at

    def counting(spec, n, effect=None):
        calls.append(n)
        return real(spec, n, effect)

    monkeypatch.setattr(P, "_power_at", counting)
    bound = 2 * math.ceil(math.log2(P.MAX_N)) + 6
    with pytest.raises(P.DesignError, match="not reached below n"):
        P.solve_n(P.DesignSpec("two_t", 0.005))
    assert len(calls) <= bound, len(calls)
    calls.clear()
    out = P.solve_n(P.DesignSpec("two_t", 0.2))
    assert len(calls) <= bound, len(calls)
    assert out.power_at_min >= 0.8 > out.power_previous
    ref = st.nct   # independent check of minimality with SciPy's noncentral t (two-sided, equal groups)

    def pw(n1):                                    # min_n is the per-group size of the two_t design
        df = 2 * n1 - 2
        nc = 0.2 * math.sqrt(n1 / 2)
        c = st.t.ppf(0.975, df)
        return ref.sf(c, df, nc) + ref.cdf(-c, df, nc)
    assert pw(out.min_n) >= 0.8 > pw(out.previous_n)


# ===================================================================================================== AUD23-02
def _build_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("sx_build_hist", Path(__file__).resolve().parents[1] / "packaging"
                                                  / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("leak", [False, True])
def test_aud23_02_release_only_path_runs_the_privacy_check_before_zipping(tmp_path, monkeypatch, leak):
    """Executes release_artifacts() (the --release-only path) on a synthetic dist instead of reading build.py's source
    order: a planted synthetic identity stops it before any zip exists; a clean dist is zipped and the zip itself is
    scanned. Inno Setup is made unavailable, so no installer is built."""
    b = _build_module()
    env = {"USERNAME": "Probeuser", "COMPUTERNAME": "PROBE-PC42", "USERPROFILE": r"C:\Users\Probeuser"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "nopf"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "nolocal"))
    out = tmp_path / "out"
    dist = out / "dist" / "StatExplore"
    dist.mkdir(parents=True)
    (dist / "app.txt").write_bytes(b"nothing to see")
    if leak:
        (dist / "cfg.json").write_bytes(b'{"p": "C:\\\\Users\\\\Probeuser\\\\AppData"}')
    monkeypatch.setattr(b, "OUT", out)
    monkeypatch.setattr(b, "DIST", dist)
    scanned = []
    real = b.privacy_check
    monkeypatch.setattr(b, "privacy_check", lambda root, env=None: (scanned.append(Path(root)), real(root, env))[1])
    monkeypatch.setattr(b.subprocess, "run", lambda *a, **k: pytest.fail("no installer may be built here"))
    if leak:
        with pytest.raises(SystemExit, match="cfg.json"):
            b.release_artifacts()
        assert not list((out / "dist" / "release").glob("*.zip"))
        assert scanned == [dist]
    else:
        b.release_artifacts()
        (z,) = (out / "dist" / "release").glob("*.zip")
        assert scanned == [dist, z]


# ===================================================================================================== AUD7 N07 / N08
def _lp_case(tmp_path):
    rng = np.random.default_rng(8)
    g = np.repeat(["a", "b", "c"], 20)
    y = np.where(g == "c", 0, rng.poisson(3, 60)).astype(float)
    return load(tmp_path, pd.DataFrame({"y": y, "grp": g}), {"y": CONT}), {"dependent": ["y"], "predictors": ["grp"]}


def test_aud7_n07_n08_separation_lp_is_time_limited_and_an_unsolved_lp_never_refuses(tmp_path, monkeypatch):
    """N07 (no time limit) and N08 (a time-limited, unsolved LP refuses) survived AUD7 / AUD8. The LP must carry a
    finite time limit, and an LP that stops without a solution leaves the decision to R (returns 0: no refusal)."""
    import scipy.optimize as so

    from statexplore.analysis import glm

    ds, vars_ = _lp_case(tmp_path)
    seen = []
    real = so.linprog

    def spy(*a, **k):
        seen.append(k.get("options", {}))
        return real(*a, **k)

    monkeypatch.setattr(so, "linprog", spy)
    assert glm.infinite_estimates(ds, vars_, {}) == 1
    assert seen and 0 < seen[0].get("time_limit", math.inf) < math.inf

    class Unsolved:
        status, fun = 1, -5.0                         # 1 = iteration / time limit reached

    monkeypatch.setattr(so, "linprog", lambda *a, **k: Unsolved())
    assert glm.infinite_estimates(ds, vars_, {}) == 0


# ===================================================================================================== AUD7 N14
def test_aud7_n14_failed_migration_backup_leaves_no_partial_file(tmp_path, monkeypatch):
    """test_aud6_01 checks the backup name and the original bytes; a mutant that stops unlinking the '.partial' copy
    survived. A failed migration-backup copy must leave no '.partial' file next to the project."""
    import shutil as _sh

    from statexplore.core.project import Project

    f = tmp_path / "old.sxp"
    _sh.copy2(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", f)
    original = f.read_bytes()
    p = Project.open(f)

    def partial(src, dst, *a, **k):
        Path(dst).write_bytes(b"x" * 100)
        raise OSError("disk full")

    monkeypatch.setattr(_sh, "copy2", partial)
    with pytest.raises(OSError):
        p.save(f)
    assert f.read_bytes() == original
    assert not [x.name for x in tmp_path.iterdir() if x.name.endswith(".partial")]


# ===================================================================================================== AUD7 N19
@pytest.mark.parametrize("query,expect", [("t", "t_welch"), ("f", None), ("η²", "anova_oneway")])
def test_aud7_n19_a_one_letter_query_still_filters(qtbot, query, expect):
    """N19 (one-letter words dropped entirely) survived: 't' or 'F' alone then showed every analysis."""
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    items = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())]
    page.analysis_search.setText(query)
    shown = [it.data(0, Qt.UserRole) for it in items if not it.isHidden() and not it.parent().isHidden()]
    assert 0 < len(shown) < len(items), (query, len(shown), len(items))
    if expect:
        assert expect in shown
