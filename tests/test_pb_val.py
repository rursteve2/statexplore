"""Pre-beta workstream VAL: owner decision 42A-02 (approved v1.4 scope amendment) - AMD validation of GLMM / CLMM /
mmrm and survey designs is DEFERRED with a stable explanatory refusal (capability registry / validation panel /
Validation & Uncertainty workspace parity), with no loss of the eligible families, no substitution of model or target,
C-08 safeguards on the eligible paths, and historical records of a now-deferred configuration still readable.

Every test name starts with the decision id. Synthetic data only.
"""
from __future__ import annotations

import copy
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core import registry as REG  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402

DEFERRED = {"amd.validation.family.glmm", "amd.validation.family.clmm", "amd.validation.mmrm", "amd.validation.survey"}
ELIGIBLE = {"gaussian", "binomial", "lmm", "gee", "poisson", "nb2", "quasipoisson", "gamma", "ordinal", "multinomial"}
FIXTURE = Path(__file__).parent / "fixtures" / "pb_val" / "a7_workflow_b_mmrm_validation.sxp"
FIXTURE_PARTITION = "e02ea17cf7ac3607c0a40eaef1fe582dd484d9c00b626d0d40a2ba104018021c"


def _load(tmp_path, df, name="d.csv", **measures):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for k, v in measures.items():
        ds.set_variable_field(k, "measure", v)
    return ds


def _fake(family, **kw):
    rows = kw.pop("rows", [])
    st = dict(participant=None, structure="ri", workflow="fixed", structures=[], sample="shared")
    st.update(kw)
    return SimpleNamespace(family=family, settings=SimpleNamespace(**st), rows=rows)


class _Counting:
    """An R session proxy that counts every request (a refusal must send none)."""

    def __init__(self, inner):
        self.inner, self.calls = inner, []

    def run(self, *a, **k):
        self.calls.append(k.get("kind"))
        return self.inner.run(*a, **k)

    def __getattr__(self, name):
        return getattr(self.inner, name)


# ================================================================ data (synthetic)

def _flat(tmp_path, n=240, seed=42):
    rng = np.random.default_rng(seed)
    x, g, z = rng.normal(size=n), rng.integers(0, 2, n).astype(float), rng.normal(size=n)
    eta = 0.3 + 0.5 * x + 0.4 * g
    mu = np.exp(0.2 + 0.4 * x + 0.3 * g)
    lat = 0.8 * x + 0.6 * g + rng.logistic(size=n)
    P = np.column_stack([np.ones(n), np.exp(0.3 + 0.6 * x), np.exp(-0.2 + 0.7 * g)])
    P /= P.sum(1, keepdims=True)
    df = pd.DataFrame({
        "x": x, "g": g, "z": z,
        "yg": 1.0 + eta + rng.normal(size=n),
        "yb": (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(float),
        "yc": rng.negative_binomial(3.0, 3.0 / (3.0 + mu)).astype(float),
        "yga": rng.gamma(2.0, mu / 2.0),
        "yo": (np.digitize(lat, [-0.3, 1.2]) + 1).astype(float),
        "ym": (np.array([rng.choice(3, p=r) for r in P]) + 1).astype(float)})
    return _load(tmp_path, df, name="flat.csv", g="nominal", yb="nominal", yo="ordinal", ym="nominal")


def _long(tmp_path, n_cl=12, per=5, T=4, seed=7):
    rng = np.random.default_rng(seed)
    rows = []
    pid = 0
    for c in range(n_cl):
        uc = rng.normal(scale=0.5)
        for _ in range(per):
            pid += 1
            g = float(pid % 2)
            x = rng.normal()
            u = rng.normal(scale=0.8)
            for t in range(T):
                eta = -0.3 + 0.4 * g + 0.3 * x + 0.2 * t + u + uc
                rows.append({"SCHOOL": c + 1, "ID": pid, "TIME": float(t), "GROUP": g, "X": x,
                             "Y": 10 + eta + rng.normal(scale=0.7),
                             "YB": float(rng.random() < 1 / (1 + np.exp(-eta))),
                             "YO": float(np.digitize(eta + rng.logistic(), [-0.5, 1.0]) + 1)})
    df = pd.DataFrame(rows)
    return _load(tmp_path, df, name="long.csv", GROUP="nominal", YB="nominal", YO="ordinal", TIME="continuous")


def _search(ds, tmp_path, **kw):
    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    base = dict(workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=tmp_path / f"w_{run.id}")
    return run


def _long_search(ds, tmp_path, **kw):
    base = dict(outcome="Y", family="gaussian", candidates=["GROUP", "X"], required=["TIME"], participant="ID",
                time="TIME", study="longitudinal", structure="ri")
    base.update(kw)
    return _search(ds, tmp_path, **base)


def _deferred_runs(tmp_path):
    """One real search per deferred configuration (GLMM via glmer, CLMM, mmrm workflow A, workflow B comparing an
    mmrm structure) plus a single-level search that declares a survey design (no shipped AMD route takes one)."""
    ds = _long(tmp_path)
    out = {
        "glmm": (_long_search(ds, tmp_path, outcome="YB", family="binomial", event=1.0, structure="glmer_ri"),
                 V.ValidationConfig(target="participant", modes=["holdout"]), "amd.validation.family.glmm"),
        "clmm": (_long_search(ds, tmp_path, outcome="YO", family="ordinal", structure="clmm_ri"),
                 V.ValidationConfig(target="participant", modes=["holdout"]), "amd.validation.family.clmm"),
        "mmrm": (_long_search(ds, tmp_path, structure="mmrm_us", time_type="categorical"),
                 V.ValidationConfig(target="participant", modes=["holdout"]), "amd.validation.mmrm"),
        "mmrm_workflow_b": (_long_search(ds, tmp_path, workflow="structure", structures=["ri", "mmrm_us"],
                                         candidates=["GROUP"]),
                            V.ValidationConfig(target="participant", modes=["holdout"], rule="aic"),
                            "amd.validation.mmrm"),
    }
    sv = _search(ds, tmp_path, outcome="Y", family="gaussian", candidates=["GROUP", "X"])
    sv.settings.survey = {"weights": "X", "psu": "SCHOOL"}        # a declared design (hypothetical route)
    out["survey"] = (sv, V.ValidationConfig(target="rows", modes=["holdout"]), "amd.validation.survey")
    return ds, out


# ================================================================ registry / text parity (pure Python)

def test_42a_02_registry_is_the_single_source_of_scope_and_text():
    assert set(REG.AMD_VALIDATION_DEFERRED) == DEFERRED
    assert set(REG.AMD_VALIDATION_FAMILIES) == ELIGIBLE == V.SUPPORTED_FAMILIES
    for cap in DEFERRED:
        txt = REG.amd_validation_deferred_text(cap)
        assert V.VALIDATION_CAPABILITIES[cap].startswith(txt)
        assert "42A-02" in txt and "scope deferral, not a verified result" in txt and "deferred from v1.4" in txt
        assert "nothing is split or fitted" in txt and "no other model or target is validated in its place" in txt
    with pytest.raises(REG.RegistryError):
        REG.amd_validation_deferred_text("amd.validation.family.ordinal")      # lifted in alpha.7: not deferred
    # the other refusals keep their own (non-deferral) texts
    for cap in set(V.VALIDATION_CAPABILITIES) - DEFERRED:
        assert "42A-02" not in V.VALIDATION_CAPABILITIES[cap]


def test_42a_02_refusal_matrix_defers_only_the_four_configurations():
    rows_b = [{"idx": 0, "structure": "ri"}, {"idx": 1, "structure": "mmrm_cs"}]
    p = V.ValidationConfig(target="participant", rule="aic")
    cases = [
        (_fake("glmm", participant="p", structure="glmer_ri"), p, ["amd.validation.family.glmm"]),
        (_fake("clmm", participant="p", structure="clmm_rs"), p, ["amd.validation.family.clmm"]),
        (_fake("lmm", participant="p", structure="mmrm_us"), p, ["amd.validation.mmrm"]),
        # workflow B: the whole pipeline could select an mmrm structure; a fixed mmrm candidate fits one
        (_fake("lmm", participant="p", workflow="structure", structures=["ri", "mmrm_cs"], rows=rows_b), p,
         ["amd.validation.mmrm"]),
        (_fake("lmm", participant="p", workflow="structure", structures=["ri", "mmrm_cs"], rows=rows_b),
         V.ValidationConfig(target="participant", pipeline="fixed", candidate=1), ["amd.validation.mmrm"]),
        (_fake("gaussian", survey={"weights": "w"}), V.ValidationConfig(target="rows"), ["amd.validation.survey"]),
        (_fake("gaussian", design="survey"), V.ValidationConfig(target="rows"), ["amd.validation.survey"]),
    ]
    for run, cfg, want in cases:
        assert V.deferred(run, cfg) == want
        assert [r["capability"] for r in V.refusals(run, cfg) if r["capability"] in DEFERRED] == want
    # still eligible: every eligible family; Gaussian LMM workflow A; workflow B without mmrm; a fixed non-mmrm
    # candidate of a workflow B search that also compared an mmrm structure (that one model is fitted, nothing else)
    for fam in ELIGIBLE - {"lmm", "gee"}:
        assert V.deferred(_fake(fam), V.ValidationConfig(target="rows")) == []
    assert V.deferred(_fake("lmm", participant="p"), p) == []
    assert V.deferred(_fake("gee", participant="p", structure="gee_exch"), p) == []
    assert V.deferred(_fake("lmm", participant="p", workflow="structure", structures=["ri", "ar1"]), p) == []
    assert V.deferred(_fake("lmm", participant="p", workflow="structure", structures=["ri", "mmrm_cs"], rows=rows_b),
                      V.ValidationConfig(target="participant", pipeline="fixed", candidate=0)) == []


def test_42a_02_teaching_content_makes_no_deferred_validation_claim():
    """Teaching parity: the only teaching texts that mention validation are the Studio cards of the workspace's
    cross-validation / holdout tables (single-level lm / glm models, never a deferred family) and none of the approved
    library cards claims AMD validation of GLMM / CLMM / mmrm / survey designs."""
    from statexplore.analysis import teaching_cards, teaching_supplement
    from statexplore.viz import tables as TB
    from statexplore.viz import teach

    texts = {f"viz.teach.{k}": " ".join(v.values()) for k, v in teach.TEXT.items()}
    texts.update({f"card.{k}": " ".join(v.values()) for k, v in teaching_cards.CARDS.items()})
    texts["supplement"] = str(teaching_supplement.SUPPLEMENT) + str(getattr(teaching_supplement, "CARD", ""))
    mentions = {k for k, t in texts.items() if "cross-validation" in t.lower() or "validation metric" in t.lower()
                or "holdout" in t.lower()}
    assert mentions == {"viz.teach.table_folds", "viz.teach.table_holdout"}
    assert set(TB.KINDS) & {"cross_validation", "holdout_evaluation"} == {"cross_validation", "holdout_evaluation"}
    for k, t in texts.items():
        low = t.lower()
        if "validat" in low and any(w in low for w in ("glmm", "glmer", "clmm", "mmrm")):
            pytest.fail(f"{k} mentions validation together with a deferred family")


# ================================================================ deferred: real API negative controls (native R)

@pytest.mark.r
def test_42a_02_deferred_configurations_refused_through_the_real_api_nothing_fitted(tmp_path, r_session):
    from statexplore.analysis import validation as AV

    ds, runs = _deferred_runs(tmp_path)
    assert runs["glmm"][0].family == "glmm" and runs["clmm"][0].family == "clmm"
    assert runs["mmrm"][0].family == "lmm" and runs["mmrm_workflow_b"][0].settings.workflow == "structure"
    for name, (run, cfg, cap) in runs.items():
        assert run.status == "complete", (name, run.status)
        before = copy.deepcopy(run.validation_runs)
        info = V.feasibility(ds, run, cfg)
        assert any(p.startswith(f"[{cap}] ") and "scope deferral" in p for p in info["problems"]), (name, info)
        assert cap in [r["capability"] for r in info["refusals"]]
        ses = _Counting(r_session)
        with pytest.raises(V.ValidationError) as e:
            V.ValidationRunner(ses, ds, run, cfg).execute()
        assert cap in e.value.capabilities and f"[{cap}]" in str(e.value) and "42A-02" in str(e.value)
        assert ses.calls == [] and run.validation_runs == before, name          # nothing split, fitted or stored
        # same refusal in the Validation & Uncertainty workspace (stability / full-procedure CV), nothing sent to R
        for fn in (AV.stability, AV.procedure_cv):
            ses = _Counting(r_session)
            try:
                fn(ses, ds, run, AV.ResampleSpec(resamples=5, folds=3, seed=1))
            except AV.ValidationInputError as err:
                msg, caps = str(err), err.capabilities
            else:
                pytest.fail(f"{name}: {fn.__name__} ran")
            assert ses.calls == [], (name, fn.__name__)
            if name == "mmrm_workflow_b" and fn is AV.procedure_cv:
                assert "Workflow B" in msg            # the workspace never offered workflow B (inherited reason)
            else:
                assert cap in caps and f"[{cap}]" in msg, (name, fn.__name__, msg)


# ================================================================ eligible: positive controls (native R)

FLAT = {  # family: (outcome, extra settings, metric kind, metric names)
    "gaussian": ("yg", {}, "gaussian", ("RMSE", "MAE", "R2_out_of_sample")),
    "binomial": ("yb", {"event": 1.0}, "binary", ("log_loss", "Brier", "AUC")),
    "poisson": ("yc", {}, "count", ("RMSE", "mean_poisson_deviance")),
    "nb2": ("yc", {}, "count", ("RMSE", "mean_poisson_deviance")),
    "quasipoisson": ("yc", {}, "count", ("RMSE", "mean_poisson_deviance")),
    "gamma": ("yga", {}, "gamma", ("RMSE", "mean_gamma_deviance")),
    "ordinal": ("yo", {}, "ordinal", ("log_loss", "ranked_probability_score")),
    "multinomial": ("ym", {}, "multinomial", ("log_loss", "Brier_multiclass")),
}


def _assert_eligible_record(v, run, cfg, kind, metrics):
    assert v["status"] == "complete" and v["metric_kind"] == kind, (v["status"], v["problems"])
    assert v["config"]["pipeline"] == cfg.pipeline and v["pipeline_label"] == V.PIPELINES[cfg.pipeline]
    assert v["target_label"] == V.TARGETS[cfg.target][0]
    assert v["partition"]["roster_verified"] and v["partition_identity"]
    assert v["search_id"] == run.id and v["search_identity"] == run.fit_id
    assert v["failure_accounting"]["parts_not_scored"] == 0
    perf = [p for p in v["performance"] if p["weighting"] == "fold"]
    assert perf and all(np.isfinite(p[m]) for p in perf for m in metrics)
    keys = {r["key"] for r in run.rows if r.get("key")}
    scored = [f for f in v["folds"] if f["status"] == "scored"]
    assert scored and all(f["selected_key"] in keys for f in scored)           # a candidate of THIS search
    if cfg.pipeline == "fixed":                                                 # never a different model
        want = next(r["key"] for r in run.rows if int(r["idx"]) == int(cfg.candidate))
        assert {f["selected_key"] for f in scored} == {want}
        assert "post-selection" in V.summary_text(v)
    else:
        assert "post-selection" not in V.summary_text(v)
    assert not [n for n in V.deferral_notes(v, run)]


@pytest.mark.r
@pytest.mark.parametrize("family", sorted(FLAT))
def test_42a_02_single_level_families_still_validate(tmp_path, r_session, family):
    ds = _flat(tmp_path)
    y, extra, kind, metrics = FLAT[family]
    run = _search(ds, tmp_path, outcome=y, family=family, candidates=["x", "g", "z"], **extra)
    assert run.family == family and run.status == "complete"
    pipe = V.ValidationConfig(target="rows", modes=["holdout", "cv"], k=3, pipeline="pipeline", rule="p", seed=11)
    assert V.refusals(run, pipe) == [] and not V.feasibility(ds, run, pipe)["problems"]
    v = V.ValidationRunner(r_session, ds, run, pipe).execute()
    _assert_eligible_record(v, run, pipe, kind, metrics)
    # fixed candidate (conditional, post-selection) stays distinct from the whole pipeline
    idx = max(int(r["idx"]) for r in run.rows if r.get("status") in ("ok", "warning"))
    fixed = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="fixed", candidate=idx, seed=11)
    vf = V.ValidationRunner(r_session, ds, run, fixed).execute()
    _assert_eligible_record(vf, run, fixed, kind, metrics)


@pytest.mark.r
def test_42a_02_gaussian_fixed_candidate_predictions_equal_an_independent_training_refit(tmp_path, r_session):
    """No substitution: the fixed candidate's held-out predictions are those of THAT model refitted on the training
    rows only (independent statsmodels OLS)."""
    import statsmodels.formula.api as smf

    ds = _flat(tmp_path)
    run = _search(ds, tmp_path, outcome="yg", family="gaussian", candidates=["x", "g", "z"])
    row = max((r for r in run.rows if r.get("status") == "ok"), key=lambda r: len(r.get("formula", "")))
    cfg = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="fixed", candidate=int(row["idx"]), seed=3)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    df = pd.read_csv(tmp_path / "flat.csv")
    df["row_id"] = np.arange(1, len(df) + 1)
    train = {int(r["row_id"]) for r in v["manifest"] if r["split"] == "holdout" and r["fold"] == 0}
    m = smf.ols(row["formula"].replace("y ~", "yg ~") if row["formula"].startswith("y ~") else row["formula"],
                data=df[df.row_id.isin(train)]).fit()
    pred = pd.DataFrame(v["predictions"])
    ref = m.predict(df.set_index("row_id").loc[pred["row_id"]])
    assert np.allclose(pred["predicted"].to_numpy(), ref.to_numpy(), atol=1e-8)
    assert not set(pred["row_id"]) & train                                     # held-out rows only


LONG = {  # name: (search settings, validation config)
    "lmm_participant": ({}, dict(target="participant", modes=["holdout", "cv"], k=3)),
    "lmm_cluster": ({"cluster": "SCHOOL"}, dict(target="cluster", modes=["holdout", "cv"], k=3)),
    "lmm_participant_in_cluster": ({"cluster": "SCHOOL"}, dict(target="participant_in_cluster", modes=["holdout"])),
    "lmm_forecast": ({}, dict(target="forecast", modes=["time"], time_cuts=[2.0])),
    "lmm_bootstrap": ({}, dict(target="participant", modes=["bootstrap"], B=3)),
    "gee_participant": ({"structure": "gee_exch"}, dict(target="participant", modes=["holdout"])),
    "lmm_workflow_b_without_mmrm": ({"workflow": "structure", "structures": ["ri", "nlme_ri"],
                                     "candidates": ["GROUP"]}, dict(target="participant", modes=["holdout"],
                                                                    rule="aic")),
}


@pytest.mark.r
@pytest.mark.parametrize("case", sorted(LONG))
def test_42a_02_grouped_and_time_gaussian_longitudinal_paths_still_validate(tmp_path, r_session, case):
    ds = _long(tmp_path)
    kw, ck = LONG[case]
    run = _long_search(ds, tmp_path, **kw)
    assert run.status == "complete" and run.family in ("lmm", "gee")
    cfg = V.ValidationConfig(pipeline="pipeline", seed=5, **({"rule": "p"} | ck))
    assert V.refusals(run, cfg) == [] and not V.feasibility(ds, run, cfg)["problems"], V.feasibility(ds, run, cfg)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    if "bootstrap" in cfg.modes:
        assert v["status"] == "complete" and len(v["bootstrap"]) == 3 and v["partition"]["roster_verified"]
        return
    _assert_eligible_record(v, run, cfg, "gaussian", ("RMSE", "MAE"))
    # C-08: group / time separation of every scored part (the actual roster was verified above too)
    man = pd.DataFrame(v["manifest"])
    units = pd.DataFrame(v["units"]).set_index("row_id")
    for (sp, fo), g in man[man["fold"] > 0].groupby(["split", "fold"]):
        test = set(g["row_id"])
        if cfg.target == "forecast":
            train = set(man[(man["split"] == sp) & (man["fold"] >= 0) & (man["fold"] < fo)]["row_id"])
        else:
            train = set(man[(man["split"] == sp) & (man["fold"] >= 0) & (man["fold"] != fo)]["row_id"])
        assert not test & train
        col = {"cluster": "cluster", "participant": "participant"}.get(cfg.target)
        if col:
            assert not set(units.loc[list(test), col]) & set(units.loc[list(train), col])


# ================================================================ historical records (fixture from alpha.7 code)

def _fixture_copy(tmp_path):
    p = tmp_path / "historical.sxp"
    shutil.copyfile(FIXTURE, p)
    return p


def test_42a_02_historical_workflow_b_mmrm_records_still_open_with_provenance(tmp_path):
    """Records the alpha.7 code produced (workflow B comparing ri / mmrm_cs / mmrm_us; fixed mmrm_us and whole pipeline,
    see tests/fixtures/pb_val/README.md) open unchanged, re-verify, keep their identities, and are labelled as
    historical records of a now-deferred configuration (never as support); the configuration is now refused."""
    from statexplore.core.project import Project
    from statexplore.discovery import partition as PV

    proj = Project.open(_fixture_copy(tmp_path))
    run = proj.searches[-1]
    assert run.settings.workflow == "structure" and run.settings.structures == ["ri", "mmrm_cs", "mmrm_us"]
    assert len(run.validation_runs) == 2
    before = copy.deepcopy(run.validation_runs)
    for v in run.validation_runs:
        assert v["status"] == "complete" and v["search_id"] == run.id and v["search_identity"] == run.fit_id
        assert v["partition_identity"] == FIXTURE_PARTITION
        chk = PV.verify_record(v)
        assert chk["verified"] and chk["identity"] == FIXTURE_PARTITION, chk["findings"]
        assert {f["selected"] for f in v["folds"]} == {"mmrm_us [#2]"}
        notes = V.deferral_notes(v, run)
        assert len(notes) == 1 and notes[0].startswith("Historical record [amd.validation.mmrm]")
        assert "not evidence that it is supported" in notes[0] and "nothing is refitted" in notes[0]
        assert V.tables(v) and "Validation status: COMPLETE" in V.summary_text(v)
        files = V.export(v, str(tmp_path / f"exp_{v['validation_id']}"), ds=proj.dataset, run=run)
        assert any(Path(f).name == "split_manifest.csv" for f in files)
        # the same configuration is now refused (stable id), never re-run silently
        cfg = V.ValidationConfig.from_dict(v["config"])
        assert "amd.validation.mmrm" in [r["capability"] for r in V.refusals(run, cfg)]
    assert run.validation_runs == before                                      # read-only
    proj.save(tmp_path / "resaved.sxp")
    again = Project.open(tmp_path / "resaved.sxp").searches[-1].validation_runs
    assert again == before


# ================================================================ GUI (real widgets, real project_changed)

@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState
    from tests.conftest import close_main_window

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    close_main_window(w, qtbot)


def _button(page, text):
    from PySide6.QtWidgets import QPushButton

    return next(b for b in page.findChildren(QPushButton) if b.text() == text)


@pytest.mark.r
def test_42a_02_gui_deferred_configurations_disabled_with_reason_nothing_fitted(window, qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox

    from statexplore.analysis import validation as AV
    from statexplore.core.project import Project

    _ds, runs = _deferred_runs(tmp_path)
    shown, finished = [], []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(str(a[2])))
    real_finish = AV._finish
    monkeypatch.setattr(AV, "_finish", lambda *a, **k: (finished.append(a[2]), real_finish(*a, **k))[1])
    calls = []
    monkeypatch.setattr(V.ValidationRunner, "execute", lambda self, *a, **k: calls.append(self) or {})
    for name, (run, cfg, cap) in runs.items():
        proj = Project(_ds)
        proj.searches.append(run)
        window.state.set_project(proj)                                         # real project_changed
        page = window.pages["Automated Model Discovery"]
        panel = page.validation_panel
        assert page.run is run
        assert cap in panel.deferred_note.text() and "scope deferral, not a verified result" in panel.deferred_note.text()
        panel.target.setCurrentIndex(panel.target.findData(cfg.target))
        for k, c in panel.mode_checks.items():
            c.setChecked(k in cfg.modes)
        if cfg.rule == "aic":
            panel.rule.setCurrentIndex(panel.rule.findData("aic"))
        assert not panel.run_btn.isEnabled() and not panel.preview_btn.isEnabled(), name
        assert f"[{cap}]" in panel.run_btn.toolTip() and "42A-02" in panel.run_btn.toolTip(), name
        assert f"[{cap}]" in panel.feas.text() and "scope deferral" in panel.feas.text(), name
        qtbot.mouseClick(panel.run_btn, Qt.LeftButton)                         # disabled: no effect
        panel.start()                                                          # guard independent of the button
        assert shown and f"[{cap}]" in shown[-1], name
        assert calls == [] and run.validation_runs == [] and "not run" in panel.status.text(), name
        # Validation & Uncertainty workspace: same stable refusal, nothing sent to R
        vp = window.pages["Validation & Uncertainty"]
        i = vp.search.findData(run.id)
        assert i >= 0, name                                                    # every deferred search is listed
        vp.search.setCurrentIndex(i)
        n_results = len(proj.results)
        for label in ("Resampling stability", "Full-procedure CV"):
            vp.output.setHtml("")
            qtbot.mouseClick(_button(vp, label), Qt.LeftButton)
            qtbot.waitUntil(lambda: vp.output.toPlainText().strip() and "Running" not in vp.output.toPlainText(),
                            timeout=60000)
            txt = vp.output.toPlainText()
            if not (name == "mmrm_workflow_b" and label == "Full-procedure CV"):
                assert f"[{cap}]" in txt, (name, label, txt)
        assert finished == [] and len(proj.results) == n_results, name


@pytest.mark.r
def test_42a_02_gui_historical_record_opens_and_eligible_candidate_still_runs(window, qtbot, tmp_path):
    """Open the alpha.7 fixture through the real window: the stored workflow-B mmrm records show unchanged with the
    historical-deferral note; the pipeline (pool contains mmrm) is refused with the reason; a FIXED ri candidate of the
    same search (no mmrm fitted) is still eligible and runs through a real click."""
    from PySide6.QtCore import Qt

    window.open_project(str(_fixture_copy(tmp_path)))
    page = window.pages["Automated Model Discovery"]
    panel = page.validation_panel
    run = page.run
    before = copy.deepcopy(run.validation_runs)
    assert panel.history.count() == 2
    for i in range(2):
        panel.history.setCurrentIndex(i)
        html = panel.view.toPlainText()
        assert "Historical record [amd.validation.mmrm]" in html and "COMPLETE" in panel.view.toPlainText()
        assert FIXTURE_PARTITION[:16] in html
    panel.target.setCurrentIndex(panel.target.findData("participant"))
    for k, c in panel.mode_checks.items():
        c.setChecked(k == "holdout")
    panel.pipeline.setCurrentIndex(panel.pipeline.findData("pipeline"))
    panel.rule.setCurrentIndex(panel.rule.findData("aic"))
    assert not panel.run_btn.isEnabled() and "[amd.validation.mmrm]" in panel.run_btn.toolTip()
    ri = next(int(r["idx"]) for r in run.rows if r.get("structure") == "ri")
    panel.pipeline.setCurrentIndex(panel.pipeline.findData("fixed"))
    panel.candidate.setCurrentIndex(panel.candidate.findData(ri))
    assert panel.run_btn.isEnabled() and panel.run_btn.toolTip() == "", panel.feas.text()
    qtbot.mouseClick(panel.run_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: len(run.validation_runs) == 3, timeout=600000)
    v = run.validation_runs[-1]
    assert v["status"] == "complete" and {f["selected"] for f in v["folds"]} == {"ri [#0]"}
    assert v["partition"]["roster_verified"] and not V.deferral_notes(v, run)
    assert "Historical record" not in panel.view.toPlainText()
    assert run.validation_runs[:2] == before                                   # historical records untouched
