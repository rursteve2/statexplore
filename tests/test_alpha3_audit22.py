"""ALPHA3-AUD22 corrections (E:\\sx_a3_work\\audit22\\ALPHA3_AUDIT22_REPORT.md). Every test here fails on 07d7365 or kills
one of the auditor's surviving mutants (named in its docstring); the mutant runs are in E:\\sx_a3_work\\qual\\aud22.

AUD22-01 the plot verifier accepts only thresholds a version used (1e8, WALD_COND_MAX); a tampered cond_max fails closed
AUD22-02 the sample-flow row list is vectorized and identical to the per-row construction
AUD22-03 verify_stored fails closed on a non-typed defect; the bootstrap adapter's draw / status / BCa checks each matter;
         an "ok" interval needs both limits
AUD22-04 the Welch ANOVA eta^2 interval says it is one-sided
AUD22-06 the build refuses a bundle that carries the builder's identity (names read from the environment)
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.typed_result import TypedResultError, typed_record  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


# ---- AUD22-01 ----------------------------------------------------------------------------------------------------------
_FIT: dict = {}


@pytest.fixture
def gee_fit(r_session, tmp_path):
    from test_alpha3_audit19 import _fit, _frame

    if "res" in _FIT:                                         # one real fit, shared by the parametrized tests
        return _FIT["res"]
    rng = np.random.default_rng(4)
    res = _fit(r_session, tmp_path, "covgee.csv", _frame(x=2000 + rng.normal(0, 1.0, 160)),
               kind="gee")                                   # the auditor's probe1 design: well conditioned
    _FIT["res"] = res
    tr = res.values["plot_data"]["traj"]
    assert all(v is not None for v in tr["lo"] + tr["hi"]) and not std.verify(res)
    return res


def _nulled(res, cm):
    bad = copy.deepcopy(res)
    p = bad.values["plot_data"]
    p["traj"].update(lo=[None] * len(p["traj"]["lo"]), hi=[None] * len(p["traj"]["hi"]))
    if cm == "absent":
        p.pop("cond_max", None)
    else:
        p["cond_max"] = cm
    return bad


@pytest.mark.parametrize("cm", [1.0, 1e-300, 0, 1e9, 1e12, float("inf"), "1e10", True, -1e10])
def test_aud22_01_a_tampered_threshold_cannot_excuse_a_missing_band(gee_fit, cm):
    """Red on 07d7365 for 1.0 / 1e-300 / True / -1e10: the nulled band verified as 'withheld' with no problem.
    0 and 1e9 passed there (corrected in beta.2, AUD23-03; the evidence logs are unchanged); they stay as controls."""
    bad = _nulled(gee_fit, cm)
    problems = std.verify(bad)
    assert problems, cm
    assert not any("absence of the interval band" in d for d in std.verify_report(bad)[1]), cm


@pytest.mark.parametrize("cm", [1e10, 1e8, "absent"])
def test_aud22_01_known_thresholds_still_flag_the_nulled_well_conditioned_band(gee_fit, cm):
    assert any("missing although" in p for p in std.verify(_nulled(gee_fit, cm)))


def test_aud22_01_the_genuine_fit_still_verifies(gee_fit):
    assert gee_fit.values["plot_data"]["cond_max"] == 1e10 and std.verify(gee_fit) == []


# ---- AUD22-02 ----------------------------------------------------------------------------------------------------------
def test_aud22_02_row_positions_equal_the_per_row_construction(tmp_path):
    from statexplore.core.dataset import HoldoutSpec
    from statexplore.core.derive import FilterSpec
    from statexplore.core.importers import import_file
    from statexplore.core.missing import sample_flow

    rng = np.random.default_rng(22)
    n = 5000
    df = pd.DataFrame({"y": rng.normal(size=n), "x": rng.normal(size=n), "age": rng.integers(18, 80, n).astype(float)})
    for c, frac in (("y", 0.1), ("x", 0.07), ("age", 0.05)):
        df.loc[rng.random(n) < frac, c] = np.nan
    p = tmp_path / "f.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("y", "x", "age"):
        ds.set_variable_field(v, "measure", "continuous")
    ds.add_filter(FilterSpec("age", ">=", 30.0))
    ds.set_holdout(HoldoutSpec(0.2, 3))
    flow = sample_flow(ds, ["y", "x"])
    keep = (df.age >= 30) & ~ds._holdout_mask.reset_index(drop=True) & df.y.notna() & df.x.notna()
    old = [int(i) + 1 for i in range(len(keep)) if keep.iloc[i]]          # the 07d7365 construction
    assert flow["row_positions"] == old and all(type(i) is int for i in flow["row_positions"])
    assert flow["analysed_rows"] == len(old)


# ---- AUD22-03 ----------------------------------------------------------------------------------------------------------
A3 = Path(__file__).parent / "fixtures" / "a3"


def _genuine09(case):
    from statexplore.core.schema import AnalysisResult

    return AnalysisResult.from_dict(json.loads((A3 / "r3fe9a94" / "3fe9a94_records.json").read_text(encoding="utf-8"))
                                    [case]["result"])


def _cell(res, table, col, row=0, value=None):
    t = next(t for t in res.tables if t.name == table)
    t.rows[row][t.columns.index(col)] = value


def test_aud22_03_verify_stored_defect_outside_typed_record_fails_closed(monkeypatch):
    """Mutant A21_nowrap_verify_wide (decorator removed from verify_stored) survived 7 test files: a non-typed exception
    in verify_stored (here the schema reader) must be a TypedRecordDefect, and resolve() must refuse cleanly."""
    from statexplore.core import typed_result as tr

    res = _genuine09("glm_poisson")
    rec = tr.typed_record(res, origin="at_fit")
    assert tr.verify_stored(rec, res)

    def boom(*_a, **_k):
        raise KeyError("reader")
    monkeypatch.setattr(tr, "schema_projections", boom)
    with pytest.raises(tr.TypedRecordDefect):
        tr.verify_stored(rec, res)
    out = tr.resolve(res, rec)                                   # the display / export path: no exception escapes
    assert "program defect" in out[1]


def _settings(res, **kw):
    for c, v in kw.items():
        _cell(res, "Bootstrap settings", c, value=v)


def test_aud22_03_failed_draws_are_refused():
    """Mutant A21_04_failed_wide: draws_failed != 0 removed."""
    res = _genuine09("boot_mean")
    typed_record(res)
    _settings(res, draws_failed=1)
    with pytest.raises(TypedResultError, match="do not match the request"):
        typed_record(res)


def test_aud22_03_fewer_successful_draws_than_requested_are_refused():
    """Mutant A21_04_okreq_wide (ok != requested removed alone): successful = stored draws = requested - 1."""
    res = _genuine09("boot_mean")
    req = res.inputs["options"]["boot_draws"]
    _settings(res, draws_successful=req - 1)
    res.values["bootstrap_draws"] = res.values["bootstrap_draws"][:-1]
    with pytest.raises(TypedResultError, match="do not match the request"):
        typed_record(res)


def test_aud22_03_requested_and_successful_changed_together_are_refused():
    """Mutant A21_04_req_wide (requested != request removed alone): requested = successful = stored = request + 1."""
    res = _genuine09("boot_mean")
    req = res.inputs["options"]["boot_draws"]
    _settings(res, draws_requested=req + 1, draws_successful=req + 1)
    res.values["bootstrap_draws"] = res.values["bootstrap_draws"] + [res.values["bootstrap_draws"][0]]
    with pytest.raises(TypedResultError, match="do not match the request"):
        typed_record(res)


def test_aud22_03_unknown_status_without_limits_is_refused():
    """Mutant A21_04_statusset_wide: a status outside {ok, unavailable} with no limits was typed."""
    res = _genuine09("boot_paired")
    _cell(res, "Bootstrap confidence intervals", "status", 0, value="maybe")
    _cell(res, "Bootstrap confidence intervals", "ci_low", 0, value=None)
    _cell(res, "Bootstrap confidence intervals", "ci_high", 0, value=None)
    with pytest.raises(TypedResultError, match="has status"):
        typed_record(res)


@pytest.mark.parametrize("edit", ["params_without_interval", "interval_without_params"])
def test_aud22_03_bca_parameters_and_interval_must_agree(edit):
    """Mutant A21_04_bcapar_wide: the BCa-parameters / BCa-interval agreement removed."""
    res = _genuine09("boot_paired")
    if edit == "params_without_interval":
        for c, v in (("status", "unavailable"), ("ci_low", None), ("ci_high", None), ("reason", "test")):
            _cell(res, "Bootstrap confidence intervals", c, 2, value=v)
    else:
        res.tables = [t for t in res.tables if t.name != "BCa parameters"]
    with pytest.raises(TypedResultError, match="BCa parameters and the BCa interval disagree"):
        typed_record(res)


@pytest.mark.parametrize("row", [0, 1, 2])
def test_aud22_03_an_ok_interval_needs_its_upper_limit_too(row):
    """Red on 07d7365: status 'ok' with ci_low set and ci_high missing was typed (high = None)."""
    res = _genuine09("boot_paired")
    _cell(res, "Bootstrap confidence intervals", "ci_high", row, value=None)
    with pytest.raises(TypedResultError, match="has status"):
        typed_record(res)


def test_aud22_03_an_unavailable_interval_with_an_upper_limit_is_refused():
    res = _genuine09("boot_paired")
    for c, v in (("status", "unavailable"), ("ci_low", None)):
        _cell(res, "Bootstrap confidence intervals", c, 2, value=v)
    with pytest.raises(TypedResultError, match="has status"):
        typed_record(res)


# ---- AUD22-04 ----------------------------------------------------------------------------------------------------------
@pytest.mark.r
def test_aud22_04_welch_eta2_interval_is_labelled_one_sided(r_session, tmp_path):
    """Red on 07d7365: the note did not say the [low, 1] interval is one-sided."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.gui.result_view import table_html
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(5)
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 30), "y": np.r_[rng.normal(0, 1, 30), rng.normal(0.6, 2, 30),
                                                                         rng.normal(1, 0.5, 30)]})
    p = tmp_path / "w.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["anova_welch"], {"dependent": ["y"], "factor": ["g"]}, {})
    t = next(t for t in res.tables if t.name == "Effect size")
    row = dict(zip(t.columns, t.rows[0]))
    assert row["ci_high"] == 1
    assert "ONE-SIDED: 95% lower bound" in t.notes and "approximation" in t.notes
    assert "ONE-SIDED" in table_html(t)
    rec = typed_record(res)
    eff = [e for e in rec["effects"] if e["ci"].get("high") == 1.0]
    assert eff and eff[0]["ci"]["sides"].startswith("one-sided")


# ---- AUD22-06 ----------------------------------------------------------------------------------------------------------
def _build_module():
    spec = importlib.util.spec_from_file_location("sx_build_under_test", ROOT / "packaging" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ENV = {"USERNAME": "Probeuser", "COMPUTERNAME": "PROBE-PC42", "USERPROFILE": r"C:\Users\Probeuser"}


@pytest.mark.parametrize("content", [
    "PROBE-PC42".encode("utf-16-le"),                                   # what R/unins000.dat held (UTF-16)
    b"log: probe-pc42 started",                                          # computer name, any case
    rb"C:\Users\Probeuser\AppData\Local\Temp\x.csv",                    # home folder
    b"C:/Users/probeuser/x",                                              # forward slashes
    r"PROBE-PC42\Probeuser".encode("utf-16-le"),                        # account
])
def test_aud22_06_privacy_check_fails_the_build(tmp_path, content):
    b = _build_module()
    (tmp_path / "R").mkdir()
    (tmp_path / "R" / "clean.txt").write_bytes(b"nothing here")
    (tmp_path / "R" / "leak.dat").write_bytes(b"\x00\x01" + content + b"\x02")
    with pytest.raises(SystemExit, match="leak.dat"):
        b.privacy_check(tmp_path, ENV)


def test_aud22_06_privacy_check_passes_third_party_authorship(tmp_path, capsys):
    b = _build_module()
    (tmp_path / "DESCRIPTION").write_bytes(b"Author: Probeuser Smith [aut]")     # a bare first name is not identity
    b.privacy_check(tmp_path, ENV)
    assert "no builder identity" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="not set"):
        b.privacy_check(tmp_path, {})


def test_aud22_06_the_r_uninstall_log_is_not_bundled():
    import shutil

    src = (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")
    assert '"unins000.*"' in src and "privacy_check(DIST)" in src
    ign = shutil.ignore_patterns("doc", "tests", "*.html", "*.pdf", "unins000.*")
    assert ign("R", ["unins000.dat", "unins000.exe", "bin"]) == {"unins000.dat", "unins000.exe"}
