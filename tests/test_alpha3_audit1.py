"""Alpha.3: corrections of the independent W1 audit 1 findings (docs/w1/W1_AUDIT1_REPORT.md) and the W0-D14 versioned
reader of typed records. W1-AUD-01 / -04 / -05 / -12 are covered with W0-D12..D14 in tests/test_alpha3_d12_d14.py.

Oracles: SciPy for numbers, raw SQLite for persistence, the registry record itself for withdrawn operations.
"""
from __future__ import annotations

import dataclasses
import os
import sqlite3
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.core import registry as reg
from statexplore.core import typed_result as tr
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.schema import AnalysisResult, Status

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
REL = 1e-9


def load(tmp_path, df, name="d.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def run(r_session, ds, key, opts=None, **vars_):
    res, art = run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in vars_.items()}, opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res, art


@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(20261201)
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 30), rng.normal(11.5, 3, 30)], "g": ["a"] * 30 + ["b"] * 30,
                       "x": rng.normal(0, 1, 60)})
    return df, load(tmp_path, df)


def withdraw(monkeypatch, key, **ops):
    caps = dict(reg.registry())
    now = dict(caps[key].operations)
    now.update(ops)
    caps[key] = dataclasses.replace(caps[key], operations=reg._ops(**now))
    monkeypatch.setattr(reg, "_REGISTRY", caps)


# ================================================================================ W1-AUD-02 C01 estimand

def test_aud02_one_sample_raw_mean_and_mean_minus_mu_are_separate(r_session, tmp_path):
    x = np.array([1.5, 2.25, 4.0, 3.1, 2.7])
    res, _ = run(r_session, load(tmp_path, pd.DataFrame({"y": x})), "t_one_sample", {"mu": 1.0, "conf": 0.9},
                 dependent="y")
    rec = tr.typed_record(res)
    h = rec["hypotheses"][0]
    ref = st.ttest_1samp(x, 1.0)
    ci = ref.confidence_interval(0.9)                    # SciPy: CI of the MEAN (raw scale)
    assert "minus" not in h["label"] and rec["estimand"]["null"] == 1.0
    assert h["estimate"] == pytest.approx(x.mean(), rel=REL)
    assert (h["ci"]["low"], h["ci"]["high"]) == (pytest.approx(ci.low, rel=REL), pytest.approx(ci.high, rel=REL))
    dn = h["difference_from_null"]
    assert dn["quantity"] == "mean - test value mu" and dn["estimate"] == pytest.approx(x.mean() - 1.0, rel=REL)
    assert dn["ci"]["low"] == pytest.approx(ci.low - 1.0, rel=REL) and dn["ci"]["high"] == pytest.approx(ci.high - 1.0, rel=REL)


def test_aud02_one_sided_difference_keeps_the_unbounded_side(r_session, tmp_path):
    x = np.array([1.5, 2.25, 4.0, 3.1, 2.7])
    res, _ = run(r_session, load(tmp_path, pd.DataFrame({"y": x})), "t_one_sample", {"mu": 1.0, "alternative": "greater"},
                 dependent="y")
    dn = tr.typed_record(res)["hypotheses"][0]["difference_from_null"]
    ref = st.ttest_1samp(x, 1.0, alternative="greater").confidence_interval(0.95)
    assert dn["ci"]["high"] is None and dn["ci"]["unbounded"] == "high"
    assert dn["ci"]["low"] == pytest.approx(ref.low - 1.0, rel=REL)


# ================================================================================ W1-AUD-03 metadata vs facts

def test_aud03_registry_wording_or_status_change_keeps_stored_records_valid(r_session, data, monkeypatch):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_one_sample", {"mu": 10.0}, dependent="y")
    proj.add_result(res, art)
    stored = proj.typed[res.id]
    caps = dict(reg.registry())
    c01 = caps["t_one_sample"]
    promoted = tuple(dataclasses.replace(e, ci_status=reg.FeatureStatus.VERIFIED_SUPPORTED, ci_method=e.ci_method + " [v2]")
                     for e in c01.effects)
    caps["t_one_sample"] = dataclasses.replace(c01, effects=promoted, estimand="reworded estimand",
                                               interval="reworded interval", sample_policy="reworded policy")
    monkeypatch.setattr(reg, "_REGISTRY", caps)
    got = tr.verify_stored(stored, res)                       # wording / status promotion: not tampering ...
    assert tr._facts(got) == tr._facts(stored)
    assert got["estimand"]["quantity"] == "reworded estimand"   # ... and the record now carries the current wording
    assert all(e["ci"]["status"] == "verified_supported" for e in got["effects"])


def test_aud03_edited_number_or_other_configuration_is_still_refused(r_session, data, monkeypatch):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_one_sample", {"mu": 10.0}, dependent="y")
    proj.add_result(res, art)
    edited = dict(proj.typed[res.id])
    edited["effects"] = [dict(e) for e in edited["effects"]]
    edited["effects"][0]["estimate"] += 1e-6
    with pytest.raises(tr.TypedResultError, match="differs from its result"):
        tr.verify_stored(edited, res)
    caps = dict(reg.registry())
    caps["t_one_sample"] = dataclasses.replace(caps["t_one_sample"], config_version=3)   # a statistical change
    monkeypatch.setattr(reg, "_REGISTRY", caps)
    with pytest.raises(tr.TypedResultError, match="another statistical configuration"):
        tr.verify_stored(proj.typed[res.id], res)


# ================================================================================ W0-D14 versioned reader

def _legacy(res: AnalysisResult) -> AnalysisResult:
    """The same result as computed before W0-D14: effect table without the ci_method column."""
    old = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in old.tables if t.name == "Effect size")
    i = t.columns.index("ci_method")
    t.columns = [c for j, c in enumerate(t.columns) if j != i]
    t.rows = [[v for j, v in enumerate(r) if j != i] for r in t.rows]
    return old


@pytest.mark.parametrize("key", ["t_one_sample", "t_independent", "t_welch"])
def test_d14_pre_correction_results_read_under_configuration_1(r_session, data, key):
    df, ds = data
    roles = {"dependent": "y"} if key == "t_one_sample" else {"dependent": "y", "group": "g"}
    res, _ = run(r_session, ds, key, **roles)
    new = tr.typed_record(res)
    assert new["config_id"].endswith(":cfg2") and all(e["ci"]["method_label"] == "noncentral t" for e in new["effects"])
    old = tr.typed_record(_legacy(res))
    assert old["config_id"].endswith(":cfg1") and old["test_id"] != new["test_id"]
    for e in old["effects"]:
        assert e["ci"]["method"] == reg.LEGACY_D_G_CI and e["ci"]["status"] == "unsupported"
    with pytest.raises(tr.TypedResultError, match="another statistical configuration"):
        tr.verify_stored({**new, "origin": "at_fit"}, _legacy(res))   # an exact-method record never covers a legacy result


def test_d14_paired_has_no_legacy_configuration(r_session, data, tmp_path):
    df, _ = data
    d2 = pd.DataFrame({"pre": df.y[:30].to_numpy(), "post": df.y[30:].to_numpy()})
    res, _ = run(r_session, load(tmp_path, d2, "p.csv"), "t_paired", first="post", second="pre")
    assert tr.typed_record(res)["config_id"] == "C04:t_paired:cfg1"


# ================================================================================ W1-AUD-06 every surface

def test_aud06_ordinary_surface_refuses_before_r(r_session, data, monkeypatch):
    df, ds = data
    withdraw(monkeypatch, "t_welch", ordinary=False)
    calls = []
    real = r_session.run
    monkeypatch.setattr(r_session, "run", lambda *a, **k: calls.append(1) or real(*a, **k))
    with pytest.raises(AnalysisInputError, match="'ordinary' is not an available operation"):
        run_analysis(r_session, ds, BY_KEY["t_welch"], {"dependent": ["y"], "group": ["g"]}, {})
    assert calls == []


def test_aud06_plot_surface_attaches_no_plot(r_session, data, monkeypatch):
    df, ds = data
    res, art = run(r_session, ds, "lm", dependent="y", predictors="x")
    assert res.plots and art                                  # control: plots exist when the operation is available
    withdraw(monkeypatch, "lm", plot=False)
    res2, art2 = run(r_session, ds, "lm", dependent="y", predictors="x")
    assert res2.plots == [] and art2 == {}
    assert any("Plots not attached" in m and "'plot'" in m for m in res2.messages)


def test_aud06_code_surfaces_single_bundle_and_dialog(r_session, data, monkeypatch, tmp_path, qtbot):
    from statexplore.export.exporters import write_portable
    from statexplore.gui.pages.eda import CodeDialog

    df, ds = data
    res, _ = run(r_session, ds, "t_welch", dependent="y", group="g")
    dlg = CodeDialog(res, None, dataset=ds)
    qtbot.addWidget(dlg)
    assert dlg._save_btn.isEnabled()                         # control
    withdraw(monkeypatch, "t_welch", code=False)
    with pytest.raises(ValueError, match="'code' is not an available operation"):
        write_portable(res.script, tmp_path / "b", ds, kind="t_welch")
    assert not (tmp_path / "b").exists()                      # nothing written
    dlg2 = CodeDialog(res, None, dataset=ds)
    qtbot.addWidget(dlg2)
    assert not dlg2._save_btn.isEnabled() and "capability registry" in dlg2._save_btn.toolTip()
    dlg2.mode.setCurrentIndex(1)
    dlg2.mode.setCurrentIndex(0)
    assert not dlg2._save_btn.isEnabled()                    # switching views never re-enables it


def test_aud06_amd_transfer_and_full_analysis_refuse(monkeypatch):
    from statexplore.analysis.descriptor import TransferError
    from statexplore.analysis.models import from_candidate

    withdraw(monkeypatch, "lm", amd=False)
    run_ = SimpleNamespace(family="gaussian", settings=SimpleNamespace(required=[], outcome="y", candidates=["x"],
                                                                       sample="own", treatments=[]))
    with pytest.raises(TransferError, match="'amd' is not available"):
        from_candidate(run_, {"focal": ["x"], "covariates": [], "kind": "focal", "idx": 1})
    with pytest.raises(reg.RegistryError):
        reg.amd_destination("gaussian")                       # discovery.detail.full_analysis's gate


def test_aud06_unregistered_kinds_keep_their_behaviour():
    assert reg.refusal("mixed_lmm_custom", "code") == "" and reg.refusal("t_welch", "code") == ""
    with pytest.raises(reg.RegistryError):
        reg.refusal("t_welch", "teleport")


# ================================================================================ W1-AUD-07 corrupt typed row

def test_aud07_corrupt_typed_row_opens_and_is_written_back_unchanged(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    f = tmp_path / "p.sxp"
    proj.save(f)
    con = sqlite3.connect(f)
    con.execute("UPDATE typed_results SET record = ?", ('{"schema": broken',))
    con.commit()
    con.close()
    q = Project.open(f)                                        # the results table is intact: the project opens
    assert len(q.results) == 1
    rec, how = q.typed_record(q.results[0])
    assert rec is None and "not an object" in how
    q.save(tmp_path / "q.sxp")
    con = sqlite3.connect(tmp_path / "q.sxp")
    assert con.execute("SELECT record FROM typed_results").fetchone()[0] == '{"schema": broken'
    con.close()


# ================================================================================ W1-AUD-10 / -13 / -15

def test_aud10_failed_record_with_old_identity_is_not_verified(r_session, data):
    df, ds = data
    res, _ = run(r_session, ds, "t_welch", dependent="y", group="g")
    failed = AnalysisResult.from_dict(res.to_dict())
    failed.status = Status.FAILED
    failed.values["analysis_provenance"]["identity_schema"] = 3
    assert tr.typed_record(failed)["source"]["verified"] is False
    current = AnalysisResult.from_dict(res.to_dict())
    current.status = Status.FAILED
    assert tr.typed_record(current)["source"]["verified"] is True


def test_aud13_worker_runs_r_in_english(r_session, data):
    df, ds = data
    res, raw = r_session.run(ds, kind="probe", title="probe", packages=[], inputs={},
                             body='sx_result <- list(lang = Sys.getenv("LANGUAGE"), '
                                  'msg = tryCatch(stats::t.test(c(1, 1, 1)), error = conditionMessage))\n')
    assert raw["lang"] == "en" and "data are essentially constant" in raw["msg"]


def test_aud15_typed_records_only_in_result_or_code_exports(r_session, data, tmp_path):
    from statexplore.export.exporters import TYPED_EXPORT, export

    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    rep = export(proj, [res.id], tmp_path / "docx", {"docx"}, include_history=False, include_data=False)
    assert not any(p.name == TYPED_EXPORT for p in rep)
    code = export(proj, [res.id], tmp_path / "r", {"R"}, include_history=False, include_data=False)
    assert any(p.name == TYPED_EXPORT for p in code)


# ================================================================================ corrective audit AUD-A3-01..10

def _effects(res):
    t = next(t for t in res.tables if t.name == "Effect size")
    return {r[t.columns.index("measure")]: dict(zip(t.columns, r)) for r in t.rows}


def _ncp_ci(t, df, conf):
    from scipy import optimize

    f = lambda nc, p: st.nct.cdf(abs(t), df, nc) - p  # noqa: E731
    w = 10 * np.sqrt(1 + t * t / (2 * df)) + 5
    lo = optimize.brentq(f, abs(t) - w, abs(t) + w, args=(1 - (1 - conf) / 2,), xtol=1e-14)
    hi = optimize.brentq(f, abs(t) - w, abs(t) + w, args=((1 - conf) / 2,), xtol=1e-14)
    return (lo, hi) if t >= 0 else (-hi, -lo)


def test_aud_a3_01_student_d_g_with_a_one_observation_group(r_session, tmp_path):
    a, b = np.array([3.1]), np.array([1.2, 2.0, 1.7, 2.6, 1.1])
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["a"] + ["b"] * 5})
    res, _ = run(r_session, load(tmp_path, df), "t_independent", {"conf": 0.9}, dependent="y", group="g")
    sp = np.sqrt(((b - b.mean()) ** 2).sum() / (1 + 5 - 2))        # group a contributes 0 to the pooled SS
    d = (a.mean() - b.mean()) / sp
    hn = 1 / 1 + 1 / 5
    lo, hi = _ncp_ci(d / np.sqrt(hn), 4, 0.9)
    e = _effects(res)["Cohen's d"]
    assert e["estimate"] == pytest.approx(d, rel=1e-12)
    assert (e["ci_low"], e["ci_high"]) == (pytest.approx(lo * np.sqrt(hn), rel=1e-8), pytest.approx(hi * np.sqrt(hn), rel=1e-8))


@pytest.mark.parametrize("key", ["t_one_sample", "t_paired"])
def test_aud_a3_02_huge_t_keeps_the_test_and_labels_the_interval(r_session, tmp_path, key):
    rng = np.random.default_rng(81)
    x = 101325 + rng.normal(0, 1e-6, 12)                         # precise readings far from mu = 0: |t| ~ 1e11
    df = pd.DataFrame({"y": x, "z": rng.normal(0, 1e-6, 12)})
    if key == "t_one_sample":
        res, _ = run(r_session, load(tmp_path, df), key, dependent="y")
        ref = st.ttest_1samp(x, 0.0)
        table = "One-sample t-test"
    else:
        res, _ = run(r_session, load(tmp_path, df), key, first="y", second="z")
        ref = st.ttest_rel(df.y, df.z)
        table = "Paired-samples t-test"
    t = next(t for t in res.tables if t.name == table)
    row = dict(zip(t.columns, t.rows[0]))
    assert row["t"] == pytest.approx(ref.statistic, rel=1e-9)       # the test survives
    for e in _effects(res).values():
        assert e["ci_low"] is None and e["ci_high"] is None and e["ci_method"].startswith("not computable")
        assert e["estimate"] is not None


def test_aud_a3_03_an_edited_status_claim_never_reaches_display_or_export(r_session, data, tmp_path):
    from statexplore.export.exporters import TYPED_EXPORT, export

    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    forged = dict(proj.typed[res.id])
    forged["feature_status"], forged["limitations"] = "verified_supported", []
    forged["effects"] = [dict(e, ci={**e["ci"], "status": "verified_supported"}) for e in forged["effects"]]
    got = tr.verify_stored(forged, res)
    assert got["feature_status"] == "implemented_unverified" and got["limitations"]
    assert all(e["ci"]["status"] == "proposed" for e in got["effects"])
    proj.typed[res.id] = forged
    out = export(proj, [res.id], tmp_path / "x", {"R"}, include_history=False, include_data=False)
    import json

    doc = json.loads(next(p for p in out if p.name == TYPED_EXPORT).read_text(encoding="utf-8"))
    assert doc["records"][0]["feature_status"] == "implemented_unverified"


def test_aud_a3_03_a_tampered_interval_bound_is_refused(r_session, data):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    bad = dict(proj.typed[res.id])
    bad["hypotheses"] = [dict(h, ci={**h["ci"], "low": h["ci"]["low"] - 1e-6}) for h in bad["hypotheses"]]
    with pytest.raises(tr.TypedResultError, match="differs"):
        tr.verify_stored(bad, res)
    bad2 = dict(proj.typed[res.id])
    bad2["effects"] = [dict(e, ci={**e["ci"], "high": e["ci"]["high"] + 1e-6}) for e in bad2["effects"]]
    with pytest.raises(tr.TypedResultError, match="differs"):
        tr.verify_stored(bad2, res)


def test_aud_a3_04_05_console_import_keeps_missing_rows_and_typed_records(r_session, data, tmp_path):
    import json
    import subprocess

    from statexplore.core.console_import import apply_import, diff_import
    from statexplore.rbridge.locate import find_rscript

    csv = tmp_path / "my_data_export.csv"
    code = ('d <- data.frame(score = c(1.5, NA, 4, NA, 2)); '
            f'utils::write.csv(d, "{csv.as_posix()}", row.names = FALSE, na = "", fileEncoding = "UTF-8")')
    subprocess.run([str(find_rscript()), "--vanilla", "-e", code], check=True, capture_output=True, timeout=120)
    assert b"\r\n\r\n" in csv.read_bytes() or b"\n\n" in csv.read_bytes()   # R really writes empty lines here
    meta = {"rows": 5, "columns": [{"name": "score", "class": "numeric", "levels": None, "ordered": False}]}
    one = load(tmp_path, pd.DataFrame({"score": [1.0, 2.0, 3.0, 4.0, 5.0]}), "one.csv")
    diff, new_ds = diff_import(one, csv, meta)
    col = new_ds.analysis_frame(["score"], filtered=False)["score"]
    assert len(col) == 5 and int(col.isna().sum()) == 2
    with pytest.raises(ValueError, match="nothing was imported"):
        diff_import(one, csv, {**meta, "rows": 6})
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    new, snap = apply_import(proj, ds, tmp_path / "snaps")
    assert new.typed == proj.typed and new.typed_record(new.results[0])[1] == "stored"
    assert proj.path is None and snap.is_file()


def test_aud_a3_06_unreadable_record_keeps_its_schema_cell(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    f = tmp_path / "p.sxp"
    proj.save(f)
    con = sqlite3.connect(f)
    con.execute("UPDATE typed_results SET record = ?, schema = ?", ('{"broken', "future-schema/9"))
    con.commit()
    con.close()
    Project.open(f).save(tmp_path / "q.sxp")
    con = sqlite3.connect(tmp_path / "q.sxp")
    assert con.execute("SELECT schema, record FROM typed_results").fetchone() == ("future-schema/9", '{"broken')
    con.close()


def test_aud_a3_07_non_finite_t_is_not_estimable(r_session, tmp_path):
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 2.5, 2.0, 3.5]}))
    res, _ = run_analysis(r_session, ds, BY_KEY["t_one_sample"], {"dependent": ["y"]}, {"mu": 1.7e308})
    assert res.status is Status.FAILED and any("not finite" in m for m in res.messages)
    assert tr.typed_record(res)["status"] == "nonestimable"


def test_aud_a3_08_code_only_manifest_lists_the_real_file_columns(r_session, tmp_path):
    import json

    from statexplore.export.exporters import export

    ds = load(tmp_path, pd.DataFrame({"y": [1.5, np.nan, 4.0, 3.0, 2.5]}))
    res, art = run(r_session, ds, "t_one_sample", dependent="y")
    proj = Project(ds)
    proj.add_result(res, art)
    out = export(proj, [res.id], tmp_path / "x", {"R"}, include_history=False, include_data=False)
    man = json.loads(next(p for p in out if p.name.endswith("_manifest.json")).read_text(encoding="utf-8"))
    assert man["data"]["columns"] == ["v001", "sx_row"] and man["data"]["included"] is False


def test_aud_a3_09_datetime_one_column_and_integer_options(r_session, tmp_path):
    from statexplore.analysis.session import export_data

    p = tmp_path / "dt.csv"
    pd.DataFrame({"when": pd.to_datetime(["2024-01-02", None, "2024-03-04"])}).to_csv(p, index=False)
    ds = import_file(p)
    assert ds.n_rows == 3
    out = tmp_path / "o.csv"
    export_data(ds, out)
    assert len(pd.read_csv(out)) == 3 and "sx_row" in out.read_text(encoding="utf-8").splitlines()[0]
    d2 = load(tmp_path, pd.DataFrame({"y": np.r_[np.random.default_rng(2).normal(0, 1, 12)]}), "b.csv")
    with pytest.raises(AnalysisInputError, match="whole number"):
        run_analysis(r_session, d2, BY_KEY["boot_mean"], {"dependent": ["y"]}, {"seed": 2.5, "boot_draws": 1000})
    ok, _ = run_analysis(r_session, d2, BY_KEY["boot_mean"], {"dependent": ["y"]},
                         {"seed": np.int64(3), "boot_draws": 1000.0})
    assert ok.status is Status.OK and ok.inputs["options"]["seed"] == 3 and type(ok.inputs["options"]["seed"]) is int


def test_aud_a3_10_withdrawn_code_writes_no_code_file(r_session, data, tmp_path, monkeypatch):
    from statexplore.export.exporters import export

    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    withdraw(monkeypatch, "t_welch", code=False)
    out = export(proj, [res.id], tmp_path / "x", {"R"}, include_history=False, include_data=False)
    names = {p.name for p in out}
    assert "REPRODUCTION_UNAVAILABLE.txt" in names and not any(n.endswith(".R") for n in names)
