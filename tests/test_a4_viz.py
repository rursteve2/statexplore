"""Alpha.4 Milestone D: Visualization Studio payloads, renderers, styles, exports and the Studio page.

Checks: raw summaries against independent formulas (SciPy / NumPy), fitted payloads equal the stored panels, the
payload id is invariant to style and engine but changes with statistical inputs, the drawn layers equal the payload in
ggplot2 and Base R (with tampered-record negative controls), drawing scripts fit nothing, the display cap is
deterministic, exports have the claimed pixel size / format and require consent for row-level data, style precedence,
and the Studio page generates, rejects stale drawings and opens a stored result without refitting.
"""
from __future__ import annotations

import copy
import json
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as sst  # noqa: E402

from statexplore.viz import engines as E  # noqa: E402
from statexplore.viz import payload as P  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402
from statexplore.viz import teach as T  # noqa: E402


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(11)
    n = 240
    df = pd.DataFrame({"x": rng.normal(size=n).round(5), "g": rng.choice(["a", "b", "c"], n),
                       "h": rng.choice(["u", "v"], n)})
    df["y"] = (df.x + (df.g == "b") + rng.normal(size=n)).round(5)
    df.loc[[3, 17], "y"] = np.nan
    return df, _load(tmp_path, df)


AV = {"ggplot2": True, "flexplot": True}


# ---- raw payloads vs independent formulas --------------------------------------------------------------------------------

def test_means_payload_matches_t_intervals(data):
    df, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", conf=0.9))
    assert P.check(p) == []
    ly = next(ly for ly in p.layers if ly.id == "means")
    d = df.dropna(subset=["y"])
    for i, g in enumerate(p.x_categories):
        v = d.loc[d.g == g, "y"].to_numpy()
        m = v.mean()
        h = sst.t.ppf(0.95, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))
        j = ly.rows["x"].index(i + 1.0)
        assert ly.rows["y"][j] == pytest.approx(m, rel=1e-12)
        assert ly.rows["lo"][j] == pytest.approx(m - h, rel=1e-12)
        assert ly.rows["hi"][j] == pytest.approx(m + h, rel=1e-12)
    assert p.source["n_complete"] == len(d) and p.source["n_view"] == len(df)
    assert "2 with a missing value" in p.notes[0]


def test_box_payload_matches_type7_and_tukey_whiskers(data):
    df, ds = data
    p = P.raw_payload(ds, P.RawSpec("box", x="g", y="y", show_points=False))
    box = next(ly for ly in p.layers if ly.kind == "box")
    d = df.dropna(subset=["y"])
    for j, x in enumerate(box.rows["x"]):
        v = np.sort(d.loc[d.g == p.x_categories[int(x) - 1], "y"].to_numpy())
        q1, med, q3 = np.quantile(v, [0.25, 0.5, 0.75])          # numpy linear == R type 7
        iqr = q3 - q1
        inside = v[(v >= q1 - 1.5 * iqr) & (v <= q3 + 1.5 * iqr)]
        assert (box.rows["q1"][j], box.rows["med"][j], box.rows["q3"][j]) == pytest.approx((q1, med, q3), rel=1e-12)
        assert (box.rows["wlo"][j], box.rows["whi"][j]) == (inside.min(), inside.max())
        assert box.rows["y"][j] == len(v)


def test_histogram_counts_sum_to_n_and_trend_matches_ols(data):
    df, ds = data
    p = P.raw_payload(ds, P.RawSpec("histogram", x="y", bins=12))
    ly = p.layers[0]
    assert sum(ly.rows["y"]) == df.y.notna().sum() and len(ly.rows["y"]) == 12
    p = P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y", trend=True, conf=0.95))
    d = df.dropna()
    res = sst.linregress(d.x, d.y)
    tr = next(ly for ly in p.layers if ly.id == "trend")
    x0 = tr.rows["x"][0]
    assert tr.rows["y"][0] == pytest.approx(res.intercept + res.slope * x0, rel=1e-10)
    band = next(ly for ly in p.layers if ly.id == "trend_band")
    import statsmodels.api as sm

    fit = sm.OLS(d.y.to_numpy(), sm.add_constant(d.x.to_numpy())).fit()
    ci = fit.get_prediction(np.array([[1.0, x0]])).conf_int(alpha=0.05)[0]
    assert (band.rows["lo"][0], band.rows["hi"][0]) == pytest.approx(tuple(ci), rel=1e-9)
    assert "NEW descriptive OLS fit" in p.interval


def test_role_validation_and_refusals(data):
    _, ds = data
    with pytest.raises(P.PayloadError, match="numeric"):
        P.raw_payload(ds, P.RawSpec("scatter", x="g", y="y"))
    with pytest.raises(P.PayloadError, match="only one role"):
        P.raw_payload(ds, P.RawSpec("means", x="g", y="y", group="g"))
    with pytest.raises(P.PayloadError, match="choose a variable"):
        P.raw_payload(ds, P.RawSpec("box", x="g"))
    with pytest.raises(P.PayloadError, match="does not use"):
        P.raw_payload(ds, P.RawSpec("histogram", x="y", y="x"))


def test_display_cap_is_deterministic_and_summaries_use_all_rows(tmp_path):
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"x": rng.normal(size=3000), "g": rng.choice(["a", "b"], 3000)})
    df["y"] = df.x + rng.normal(size=3000)
    ds = _load(tmp_path, df)
    a = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", cap=500))
    b = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", cap=500))
    pts = next(ly for ly in a.layers if ly.id == "points")
    assert (pts.n_full, pts.n_plotted) == (3000, 500) and a.capped()
    assert pts.rows == next(ly for ly in b.layers if ly.id == "points").rows
    means = next(ly for ly in a.layers if ly.id == "means")
    assert means.rows["y"][0] == pytest.approx(df.y[df.g == a.x_categories[0]].mean(), rel=1e-12)
    assert any("Display cap" in n for n in a.notes)


def test_payload_id_tracks_statistics_not_style(data):
    _, ds = data
    a = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    b = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    assert a.payload_id == b.payload_id
    assert P.raw_payload(ds, P.RawSpec("means", x="g", y="y", conf=0.9)).payload_id != a.payload_id
    s1, s2 = S.effective(), S.effective(plot={"theme": "classic", "palette": "grey"})
    assert S.presentation_id(s1, "ggplot2") != S.presentation_id(s2, "ggplot2")
    assert S.presentation_id(s1, "ggplot2") != S.presentation_id(s1, "base")


def test_check_rejects_tampered_payloads(data):
    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    q = copy.deepcopy(p)
    ly = next(ly for ly in q.layers if ly.id == "means")
    ly.rows["lo"][0], ly.rows["hi"][0] = ly.rows["hi"][0], ly.rows["lo"][0]
    assert any("reversed interval" in b for b in P.check(q))
    q = copy.deepcopy(p)
    next(ly for ly in q.layers if ly.id == "means").rows["x"][0] = 9.0
    assert any("outside the declared categories" in b for b in P.check(q))
    q = copy.deepcopy(p)
    next(ly for ly in q.layers if ly.id == "means").rows["y"][0] = float("nan")
    assert any("non-finite" in b for b in P.check(q))
    q = copy.deepcopy(p)
    q.layers.append(copy.deepcopy(q.layers[0]))
    assert "duplicate layer ids" in P.check(q)


def test_engines_compatibility_and_no_silent_fallback(data):
    _, ds = data
    raw = P.raw_payload(ds, P.RawSpec("bar", x="g"))
    assert E.resolve(raw, "auto", AV).engine == "ggplot2"
    assert E.resolve(raw, "auto", {"ggplot2": False}).engine == "base"
    with pytest.raises(ValueError, match="no route for a bar"):
        E.resolve(raw, "flexplot", AV)
    with pytest.raises(ValueError, match="not installed"):
        E.resolve(P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y")), "flexplot", {"ggplot2": True})
    ok, why = E.compatibility(P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y")), "flexplot", AV)
    assert ok and "its own" in why


def test_drawing_scripts_fit_nothing(data):
    _, ds = data
    s = S.effective()
    for spec in (P.RawSpec("scatter", x="x", y="y", group="g", trend=True), P.RawSpec("means", x="g", y="y", group="h"),
                 P.RawSpec("box", x="g", y="y", panel="h"), P.RawSpec("histogram", x="y"), P.RawSpec("bar", x="g")):
        p = P.raw_payload(ds, spec)
        for eng in ("ggplot2", "base"):
            code = R.script(p, s, eng, "plot_data.csv", "f.png")
            assert not [f for f in R.FORBIDDEN if f in code], (spec.plot_type, eng)


def test_style_precedence_and_validation():
    g = json.dumps({"theme": "classic", "point_size": 3.0, "bogus": 1})
    proj = {"theme": "monochrome", "palette": "nope"}
    s = S.effective(g, proj, {"title": "T"})
    assert s["theme"] == "monochrome" and s["point_size"] == 3.0 and s["palette"] == "okabe_ito" and s["title"] == "T"
    with pytest.raises(S.StyleError):
        S.effective(plot={"dpi": 5})
    with pytest.raises(S.StyleError):
        S.effective(plot={"xlim": [3, 1]})
    assert S.pixel_size(S.effective(plot={"width": 2.0, "height": 1.0, "dpi": 300})) == (600, 300)
    assert S.pixel_size(S.effective(plot={"width": 2.54, "height": 2.54, "units": "cm"}), 600) == (600, 600)


def test_teaching_text_for_every_kind(data):
    _, ds = data
    for k in P.RAW_TYPES:
        assert f"raw_{k}" in T.TEXT
    for k in ("points_ci", "estimate_ci", "strip", "pairs", "scatter", "line_band", "forest", "interaction",
              "trajectories"):
        assert f"fitted_{k}" in T.TEXT and k in P._ADAPT
    h = T.explain(P.raw_payload(ds, P.RawSpec("means", x="g", y="y")), "ggplot2")
    assert "NOT a test" in h and "Interval" in h
    assert "OWN summaries" in T.explain(P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y")), "flexplot")


# ---- R rendering ------------------------------------------------------------------------------------------------------------

SPECS = [P.RawSpec("scatter", x="x", y="y", group="g", trend=True), P.RawSpec("histogram", x="y", panel="h"),
         P.RawSpec("box", x="g", y="y", group="h"), P.RawSpec("means", x="g", y="y", group="h"),
         P.RawSpec("bar", x="g", group="h")]


@pytest.mark.r
@pytest.mark.parametrize("spec", SPECS, ids=[s.plot_type for s in SPECS])
def test_ggplot_and_base_draw_exactly_the_payload(r_worker, data, tmp_path, spec):
    _, ds = data
    p = P.raw_payload(ds, spec)
    s = S.effective(plot={"dpi": 72, "width": 4.0, "height": 3.0})
    for eng in ("ggplot2", "base"):
        out = R.render(r_worker, p, s, eng, tmp_path / eng)
        assert out["file"].is_file()
        assert R.verify_layers(p, s, out["drawn"]) == [], eng
        # negative control: a drawn y moved by 1e-6 relative is detected
        bad = copy.deepcopy(out["drawn"])
        if eng == "ggplot2":
            lay, col = next((d, c) for d in bad["layers"] for c in ("y", "ymax", "middle")
                            if isinstance(d.get(c), list) and d[c])
            lay[col][0] = lay[col][0] * (1 + 1e-6) + 1e-6
        else:
            rec = next(r for r in bad["recorded"] if isinstance(r.get("y"), list) and r["y"])
            rec["y"][0] = rec["y"][0] * (1 + 1e-6) + 1e-6
        assert R.verify_layers(p, s, bad), eng


@pytest.mark.r
def test_engine_or_style_change_keeps_payload_and_layers(r_worker, data, tmp_path):
    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", group="h"))
    pid = p.payload_id
    for i, st in enumerate(({"theme": "classic"}, {"theme": "publication", "palette": "grey", "show_raw": False},
                            {"ylim": [-1.0, 2.0], "legend": "none"})):
        s = S.effective(plot=dict(st, dpi=72, width=4.0, height=3.0))
        out = R.render(r_worker, p, s, "ggplot2", tmp_path / str(i))
        assert R.verify_layers(p, s, out["drawn"]) == []
        assert p.payload_id == pid


@pytest.mark.r
def test_flexplot_route_is_labelled_and_draws(r_worker, data, tmp_path):
    vers = r_worker.request("versions", {"packages": ["flexplot"]}).result["packages"]
    if vers.get("flexplot") is None:
        pytest.skip("flexplot not installed")
    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y", group="g"))
    out = R.render(r_worker, p, S.effective(plot={"dpi": 72}), "flexplot", tmp_path)
    assert out["file"].is_file() and out["drawn"]["engine"] == "flexplot"
    assert out["versions"]["flexplot"] == "0.27.0"


@pytest.mark.r
def test_fitted_payloads_equal_stored_panels_and_render(r_session, tmp_path):
    from statexplore.analysis import plots as std
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    rng = np.random.default_rng(5)
    df = pd.DataFrame({"x": rng.normal(size=80).round(4), "z": rng.normal(size=80).round(4)})
    df["y"] = (1 + 0.5 * df.x + rng.normal(size=80)).round(4)
    ds = _load(tmp_path, df)
    res, _ = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
    panels = std.panels(res)
    pays = P.fitted_payloads(res)
    assert len(pays) == len(panels) and pays
    for pn, p in zip(panels, pays):
        assert P.check(p) == [], pn["id"]
        assert p.source["result_id"] == res.id and p.mode == "fitted"
        if pn["type"] == "line_band":
            fit = next(ly for ly in p.layers if ly.id == "fit")
            band = next(ly for ly in p.layers if ly.id == "band")
            assert fit.rows["y"] == pn["y"] and band.rows["lo"] == pn["lo"] and band.rows["hi"] == pn["hi"]
        s = S.effective(plot={"dpi": 72, "width": 4.0, "height": 3.0})
        for eng in ("ggplot2", "base"):
            out = R.render(r_session.worker, p, s, eng, tmp_path / f"{pn['id']}_{eng}")
            assert R.verify_layers(p, s, out["drawn"]) == [], (pn["id"], eng)
        with pytest.raises(ValueError, match="fitted"):
            E.resolve(p, "flexplot", AV)


@pytest.mark.r
@pytest.mark.parametrize("fmt", ["png", "tiff", "svg", "pdf"])
def test_export_formats_sizes_and_manifest(r_worker, data, tmp_path, fmt):
    from statexplore.viz import export as X

    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    s = S.effective(plot={"width": 3.0, "height": 2.0})
    with pytest.raises(PermissionError):
        X.export(r_worker, p, s, "ggplot2", tmp_path, fmt, include_data=True, consent=False)
    out = X.export(r_worker, p, s, "ggplot2", tmp_path, fmt, dpi=600, include_data=True, consent=True)
    assert out["problems"] == []
    m = out["manifest"]
    folder = out["folder"]
    assert (folder / f"figure.{fmt}").is_file() and (folder / "draw_figure.R").is_file()
    if fmt in ("png", "tiff"):
        assert m["figure"]["pixels"] == [1800, 1200]
        size = X.png_size(folder / "figure.png") if fmt == "png" else X.tiff_size(folder / "figure.tiff")
        assert size == (1800, 1200)
    else:
        assert m["figure"]["vector"] and m["figure"]["dpi"] is None
    import hashlib

    for name, sha in m["files"].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == sha
    assert m["plot_data"] == {"included": True, "row_level": True, "consent": True}
    assert not (folder / ".render").exists()
    out2 = X.export(r_worker, p, s, "base", tmp_path, fmt)        # never into an existing folder
    assert out2["folder"] != folder and not (out2["folder"] / "plot_data.csv").exists()


@pytest.mark.r
def test_replay_script_runs_in_fresh_rscript(r_worker, data, tmp_path):
    import subprocess

    from statexplore.rbridge.locate import find_rscript
    from statexplore.viz import export as X

    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("box", x="g", y="y"))
    out = X.export(r_worker, p, S.effective(), "ggplot2", tmp_path, "png", include_data=True, consent=True)
    folder = out["folder"]
    (folder / "figure.png").unlink()
    from statexplore.rbridge.locate import DEFAULT_R_LIB  # noqa: F401  (bundled library path)

    env = dict(os.environ, R_LIBS=str(DEFAULT_R_LIB), R_LIBS_USER=str(DEFAULT_R_LIB))
    r = subprocess.run([str(find_rscript()), "--vanilla", "draw_figure.R"], cwd=folder, capture_output=True, text=True,
                       env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert (folder / "figure.png").is_file()


# ---- GUI ---------------------------------------------------------------------------------------------------------------------

def _page(qtbot, ds):
    from statexplore.core.project import Project
    from statexplore.gui.pages.studio import StudioPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(ds))
    page = StudioPage(st)
    qtbot.addWidget(page)
    return st, page


def test_studio_page_builds_and_style_does_not_rebuild_payload(qtbot, data):
    _, ds = data
    st, page = _page(qtbot, ds)
    page.ptype.setCurrentIndex(page.ptype.findData("means"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    p1 = page.build_payload()
    page.st["theme"].setCurrentIndex(page.st["theme"].findData("classic"))
    assert page.build_payload() is p1                        # style change: same payload object, nothing recomputed
    page.conf.setValue(0.9)
    assert page.build_payload().payload_id != p1.payload_id
    assert page.overrides() == {"theme": "classic"}
    flex = page.engine.model().item(page.engine.findData("flexplot"))
    assert flex.toolTip()                                     # disabled / enabled always with a reason


@pytest.mark.r
def test_studio_generate_stale_rejection_and_open_result(qtbot, data, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    _, ds = data
    st, page = _page(qtbot, ds)
    page.ptype.setCurrentIndex(page.ptype.findData("box"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    page.generate()                                           # first call checks the renderers, then draws
    qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
    assert page.last["problems"] == [[]] and page.export_btn.isEnabled()
    assert "every drawn coordinate equals the payload" in page.audit.toPlainText()
    # a stale drawing (older generation) is ignored
    old = dict(page.last)
    page.generation += 1
    page._rendered(page.generation - 1, old["payload"], old["style"], old["choices"], old["results"])
    assert page.status.text().startswith("Drawn") or "Drawing" not in page.status.text()
    # stored result: drawn from its stored data, no refit
    sess = st.r_session()
    res, art = run_analysis(sess, ds, BY_KEY["t_welch"], {"dependent": ["y"], "group": ["h"]}, {})
    st.add_result(res, art)
    calls = []
    import statexplore.analysis.framework as fw

    orig = fw.run_analysis
    fw.run_analysis = lambda *a, **k: calls.append(1) or orig(*a, **k)
    try:
        page.last = {}
        page.open_result(res)
        qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
    finally:
        fw.run_analysis = orig
    assert calls == [] and page.last["payload"].source["result_id"] == res.id
    assert page.last["problems"] == [[]]
    st.cleanup()


def test_visualize_model_uses_the_stored_full_analysis(qtbot, data, monkeypatch):
    """AMD Visualize Model opens an EXISTING full analysis of exactly this candidate (no fit, no question)."""
    from types import SimpleNamespace

    from statexplore.core.schema import AnalysisResult, EngineInfo
    from statexplore.core.project import Project
    from statexplore.gui.pages.discovery import DiscoveryPage
    from statexplore.gui.state import AppState

    _, ds = data
    st = AppState()
    st.set_project(Project(ds))
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    import hashlib

    from statexplore.core.identity import IDENTITY_SCHEMA, content_id, view_id

    def mk(run, cand, bound=True):
        # EXT-A4-07 (alpha.6): only a VERIFIED stored analysis (exact script fingerprint, rows, n, plot binding) is used
        r = AnalysisResult(kind="lm", title="t", engine=EngineInfo("R", ""), script="x <- 1\n", inputs={},
                           values={"discovery": {"run": run, "candidate": cand}}, n_used=3)
        r.values["plot_data"] = {"status": "ok", "kind": "model", "n": 3, "binding": {"result_id": r.id, "rows": "S"}}
        r.values["sample_flow"] = {"row_positions_sha256": "S"}
        if bound:
            r.values["analysis_provenance"] = {"identity_schema": IDENTITY_SCHEMA, "content_id": content_id(ds),
                                               "view_id": view_id(ds),
                                               "script_sha256": hashlib.sha256(r.script.encode()).hexdigest()}
        return r

    other, mine = mk("r1", 2), mk("r1", 3)
    st.project.results += [other, mine, mk("r2", 3), mk("r1", 3, bound=False)]
    run = SimpleNamespace(id="r1", settings=SimpleNamespace(participant=None))
    assert page.stored_full_analysis(run, 3) is mine
    assert page.stored_full_analysis(run, 7) is None
    page.run = run
    monkeypatch.setattr(page, "_selected_row", lambda: {"idx": 3, "status": "ok", "reason": ""})
    got, fits = [], []
    st.show_in_studio.connect(got.append)
    monkeypatch.setattr(st, "run_r", lambda *a, **k: fits.append(1))
    page._visualize()
    assert got == [mine] and fits == []
