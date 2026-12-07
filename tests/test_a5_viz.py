"""Alpha.5 corrective release, workstream B (Visualization Studio): one regression test per correction.

Every test is named after its finding / requirement ID. Pure-Python tests run without R; tests marked `r` use the
bundled R (ggplot2 4.x, flexplot 0.27.0). GUI tests use pytest-qt offscreen.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import math
import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as sst  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402
from statexplore.viz import engines as E  # noqa: E402
from statexplore.viz import export as X  # noqa: E402
from statexplore.viz import payload as P  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402
from statexplore.viz import teach as T  # noqa: E402

AV = {"ggplot2": True, "flexplot": True}
SMALL = {"dpi": 72, "width": 4.0, "height": 3.0}


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous" and v not in ("g", "code"):
            ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(11)
    n = 120
    df = pd.DataFrame({"x": rng.normal(size=n).round(5), "g": rng.choice(["a", "b", "c"], n),
                       "h": rng.choice(["u", "v"], n)})
    df["y"] = (df.x + (df.g == "b") + rng.normal(size=n)).round(5)
    return df, _load(tmp_path, df)


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "ok", res.values["plot_data"]
    return res


# ---- EXT-A4-03: distinct codes with one display label ---------------------------------------------------------------

def test_ext_a4_03_codes_sharing_a_label_are_never_pooled(tmp_path):
    df = pd.DataFrame({"code": [1, 1, 2, 2], "y": [1.0, 2.0, 10.0, 12.0]})
    ds = _load(tmp_path, df)
    ds.set_variable_field("code", "measure", "nominal")
    ds.var("code").value_labels = {1: "Same", 2: "Same"}
    p = P.raw_payload(ds, P.RawSpec("means", x="code", y="y", show_points=False))
    means = next(ly for ly in p.layers if ly.id == "means")
    assert p.x_categories == ["Same", "Same [1]"]                  # the R factor levels (STAT-40)
    assert sorted(means.rows["y"]) == [1.5, 11.0] and 6.25 not in means.rows["y"]
    bar = P.raw_payload(ds, P.RawSpec("bar", x="code"))
    assert bar.layers[0].rows["y"] == [2, 2]
    box = P.raw_payload(ds, P.RawSpec("box", x="code", y="y", show_points=False))
    assert [r for r in box.layers[0].rows["med"]] == [1.5, 11.0]
    fx = P.raw_payload(ds, P.RawSpec("means", x="code", y="y")).flexplot
    assert fx["levels"]["sx_x"] == ["Same", "Same [1]"] and fx["data"]["sx_x"] == ["Same", "Same", "Same [1]", "Same [1]"]


# ---- EXT-A4-02: histogram bins and the explanation agree on every edge --------------------------------------------

def test_ext_a4_02_histogram_values_on_edges_follow_the_stated_closure(tmp_path):
    df = pd.DataFrame({"v": [0.0, 1.0, 1.0, 2.0, 3.0, 4.0]})
    ds = _load(tmp_path, df)
    p = P.raw_payload(ds, P.RawSpec("histogram", x="v", bins=4))
    ly = p.layers[0]
    assert ly.rows["xmin"] == [0.0, 1.0, 2.0, 3.0] and ly.rows["xmax"] == [1.0, 2.0, 3.0, 4.0]
    # right-closed (a, b], first bin [a, b]: 0, 1, 1 | 2 | 3 | 4   (np.histogram's left-closed bins gave 1, 2, 1, 2)
    assert ly.rows["y"] == [3, 1, 1, 1]
    note = next(n for n in p.notes if "bins from" in n)
    assert "right-closed" in note and "including its upper edge" in note and "first bin also contains" in note
    # independent oracle: every value is counted in the bin whose stated interval contains it
    for v in df.v:
        k = [i for i, (a, b) in enumerate(zip(ly.rows["xmin"], ly.rows["xmax"])) if (a < v <= b) or (i == 0 and v == a)]
        assert len(k) == 1


@pytest.mark.r
def test_ext_a4_02_histogram_counts_equal_r_hist(r_worker, tmp_path):
    rng = np.random.default_rng(3)
    v = np.r_[rng.integers(0, 10, 60), [0, 10, 5, 5]].astype(float)
    ds = _load(tmp_path, pd.DataFrame({"v": v}))
    p = P.raw_payload(ds, P.RawSpec("histogram", x="v", bins=5))
    br = ", ".join(repr(float(x)) for x in [p.layers[0].rows["xmin"][0]] + p.layers[0].rows["xmax"])
    got = r_worker.run(f"sx_result <- I(graphics::hist(c({', '.join(repr(float(x)) for x in v)}), breaks = c({br}), right = TRUE, "
                       "include.lowest = TRUE, plot = FALSE)$counts)").result
    assert p.layers[0].rows["y"] == [int(c) for c in got]


# ---- EXT-A4-04: consent and disclosure for every row-level output ---------------------------------------------------

def test_ext_a4_04_outliers_and_flexplot_data_need_consent(data, tmp_path):
    _, ds = data
    tmp_path = tmp_path / "dest"
    tmp_path.mkdir()
    box = P.raw_payload(ds, P.RawSpec("box", x="g", y="y", show_points=False))
    assert not any(ly.role == "raw" for ly in box.layers)            # the old rule saw no row-level data here
    d = P.disclosure(box)
    assert d["row_level"] and d["consent_needed"] and "outliers" in d["text"]
    with pytest.raises(PermissionError):
        X.export(None, box, S.effective(), "ggplot2", tmp_path, "png", include_data=True, consent=False)
    with pytest.raises(PermissionError):
        X.export(None, box, S.effective(), "ggplot2", tmp_path, "png", spreadsheet_copy=True, consent=False)
    sc = P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y"))
    fd = P.disclosure(sc, "flexplot")
    assert fd["flexplot_data"]["rows"] == 120 and "flexplot_data.csv" in fd["text"]
    code = R.replay_script(sc, S.effective(), "flexplot", "png")
    assert "flexplot_data.csv" in code
    assert repr(float(sc.flexplot["data"]["sx_y"][0])) not in code and "data.frame(sx_y = c(" not in code
    assert list(tmp_path.iterdir()) == []                            # refused before anything was written


def test_ext_a4_04_copying_individual_rows_asks_first(qtbot, data, monkeypatch):
    from PySide6.QtGui import QGuiApplication

    _, ds = data
    st, page = _page(qtbot, ds)
    p = P.raw_payload(ds, P.RawSpec("box", x="g", y="y", show_points=False))
    page._fill_side_tabs(p, S.effective(), [E.Choice("ggplot2", "")])
    page.payload = p
    QGuiApplication.clipboard().setText("unchanged")
    out_row = next(i for i in range(page.table.model().rowCount()) if page.table.model().item(i, 0).text() == "outliers")
    page.table.selectRow(out_row)
    asked = []
    monkeypatch.setattr(page, "confirm_copy", lambda layers: asked.append(layers) or False)
    page.copy_rows()
    assert asked == [["outliers"]] and QGuiApplication.clipboard().text() == "unchanged"


# ---- EXT-A4-19: lossless replay data vs spreadsheet-safe copies ------------------------------------------------------

def test_ext_a4_19_replay_csv_is_exact_and_the_spreadsheet_copy_is_protected(tmp_path):
    df = pd.DataFrame({"g": ["=HYPERLINK(1)", "+cmd", "-2", "a\tb"], "y": [1.0, 2.0, 3.0, 4.0]})
    ds = _load(tmp_path, df)
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", show_points=False))
    p.layers[0].rows["series"] = list(p.x_categories)               # category text in a text column of the table
    exact = list(csv.reader(io.StringIO(R.table_csv(p))))
    sheet = list(csv.reader(io.StringIO(X.spreadsheet_csv(p))))
    assert [r[3] for r in exact[1:]] == p.x_categories and "=HYPERLINK(1)" in p.x_categories   # exact replay text
    flat = [c for r in sheet for c in r]
    assert not any(c.startswith(("=", "+", "@", "\t")) for c in flat)
    assert [r[7] for r in sheet[1:]] == [r[7] for r in exact[1:]]     # numbers untouched
    from statexplore.gui.pages.studio import _clip_cell

    assert _clip_cell("a\tb") == "a b" and _clip_cell("x\ny") == "x y" and _clip_cell("=1") == "'=1"   # shared writer
    assert _clip_cell(-2.5) == "-2.5" and _clip_cell("\n=cmd").startswith("'")
    assert _clip_cell('say "hi"') == 'say "hi"'


# ---- EXT-A4-13: teaching follows the actual layers ------------------------------------------------------------------

def test_ext_a4_13_one_factor_plots_do_not_describe_interactions_or_series():
    one = P.Payload("fitted_interaction", "fitted", "Group means by g", {}, {}, [], teaching_key="fitted_interaction")
    P._fit_interaction(one, {"categories": ["a", "b"], "series": [{"name": "all", "y": [1.0, 2.0], "lo": [0.5, 1.5],
                                                                     "hi": [1.5, 2.5]}], "xlab": "g"})
    h = T.explain(one).lower()
    assert "interaction" not in h.replace("no interaction", "") and "parallel" not in h and "lines join" not in h
    assert "no interaction and no second series" in h
    two = P.Payload("fitted_interaction", "fitted", "Interaction", {}, {}, [], teaching_key="fitted_interaction")
    P._fit_interaction(two, {"categories": ["a", "b"], "series": [
        {"name": "u", "y": [1.0, 2.0], "lo": [0.5, 1.5], "hi": [1.5, 2.5]},
        {"name": "v", "y": [1.0, 3.0], "lo": [0.5, 2.5], "hi": [1.5, 3.5]}], "xlab": "g", "legend": "h"})
    assert "interaction" in T.explain(two).lower()
    sc = P.Payload("scatter", "raw", "t", {}, {}, [P.Layer("points", "point", "raw", "obs", {"x": [1.0], "y": [1.0]})],
                   teaching_key="raw_scatter")
    t = T.tailored(sc)
    assert "group colour" not in t["not"] and "trend line" not in t["pitfalls"]


# ---- EXT-A4-01: complete coordinate tuples ---------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("eng", ["ggplot2", "base"])
def test_ext_a4_01_swapped_duplicated_and_relabelled_values_are_detected(r_worker, data, tmp_path, eng):
    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", group="h"))
    s = S.effective(plot=SMALL)
    out = R.render(r_worker, p, s, eng, tmp_path / eng)
    assert R.verify_layers(p, s, out["drawn"]) == []

    def rec(d, layer):
        if eng == "ggplot2":
            return next(g["data"] for g in d["geoms"] if g["layer"] == layer and g["part"] == "main")
        return [r for r in d["recorded"] if r["layer"] == layer and r["part"] == "main"]

    # 1) swap the y of two points: the column multisets are unchanged (the alpha.4 check passed this)
    bad = copy.deepcopy(out["drawn"])
    if eng == "ggplot2":
        d = rec(bad, "means")
        i, j = 0, next(k for k in range(1, len(d["y"])) if d["y"][k] != d["y"][0])
        d["y"][i], d["y"][j] = d["y"][j], d["y"][i]
    else:
        d = rec(bad, "means")[0]
        d["y"][0], d["y"][1] = d["y"][1], d["y"][0]
    assert any("means" in b for b in R.verify_layers(p, s, bad))
    # 2) a drawn element labelled with another series
    bad = copy.deepcopy(out["drawn"])
    if eng == "ggplot2":
        d = rec(bad, "profile")
        d["key"] = [("v" if k == "u" else "u") for k in d["key"]]
    else:
        for r in rec(bad, "profile"):
            r["series"] = [("v" if k == "u" else "u") for k in r["series"]]
    bad_y = R.verify_layers(p, s, bad)
    assert any("profile" in b for b in bad_y) or any("drawn as" in b for b in bad_y)
    # 3) one element duplicated in place of another
    bad = copy.deepcopy(out["drawn"])
    d = rec(bad, "means") if eng == "ggplot2" else rec(bad, "means")[0]
    for c in ("x", "y"):
        d[c][1] = d[c][0]
    assert R.verify_layers(p, s, bad)
    # 4) an extra layer and a missing layer
    bad = copy.deepcopy(out["drawn"])
    if eng == "ggplot2":
        bad["geoms"].append(copy.deepcopy(bad["geoms"][-1]))
    else:
        bad["recorded"] = [r for r in bad["recorded"] if r["layer"] != "profile"]
    assert R.verify_layers(p, s, bad)


# ---- EXT-A4-18 / EXT-A4-14: the exported renderer output is verified; failures leave nothing --------------------------

@pytest.mark.r
def test_ext_a4_18_export_verifies_the_drawn_layers_and_identity(r_worker, data, tmp_path, monkeypatch):
    _, ds = data
    tmp_path = tmp_path / "dest"
    tmp_path.mkdir()
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    s = S.effective(plot=SMALL)
    keep = tmp_path / "unrelated.txt"
    keep.write_bytes(b"keep me")
    ok = X.export(r_worker, p, s, "ggplot2", tmp_path, "png", include_data=True, consent=True)
    m = ok["manifest"]
    assert m["verification"]["status"] == "ok" and m["verification"]["payload_id"] == p.payload_id
    assert m["verification"]["data_sha256"] == hashlib.sha256(R.csv_bytes(p)).hexdigest()
    assert m["verification"]["data_sha256"] == m["files"]["plot_data.csv"]
    real = R.render

    def tampered(*a, **k):                         # a renderer that draws something else (simulated failure)
        out = real(*a, **k)
        out["drawn"]["geoms"][-1]["data"]["y"][0] += 1.0
        return out
    monkeypatch.setattr(R, "render", tampered)
    with pytest.raises(X.ExportError, match="numerical verification"):
        X.export(r_worker, p, s, "ggplot2", tmp_path, "png")

    def other_data(*a, **k):
        out = real(*a, **k)
        out["drawn"]["data_sha256"] = "0" * 64
        return out
    monkeypatch.setattr(R, "render", other_data)
    with pytest.raises(X.ExportError, match="data file SHA-256"):
        X.export(r_worker, p, s, "base", tmp_path, "png")
    assert sorted(x.name for x in tmp_path.iterdir()) == sorted([ok["folder"].name, "unrelated.txt"])
    assert keep.read_bytes() == b"keep me"


def test_ext_a4_14_failed_or_cancelled_export_leaves_no_staging_or_bundle(data, tmp_path, monkeypatch):
    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    tmp_path = tmp_path / "dest"
    tmp_path.mkdir()
    (tmp_path / "mine.csv").write_bytes(b"x\n1\n")

    def crash(worker, pay, s, engine, folder, **k):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "plot_data.csv").write_bytes(R.csv_bytes(pay))      # sensitive staged data
        raise RuntimeError("R worker exited")
    monkeypatch.setattr(R, "render", crash)
    with pytest.raises(RuntimeError, match="exited"):
        X.export(None, p, S.effective(), "ggplot2", tmp_path, "png", include_data=True, consent=True)
    assert [x.name for x in tmp_path.iterdir()] == ["mine.csv"] and X.stale_staging(tmp_path) == []
    with pytest.raises(X.ExportCancelled):
        X.export(None, p, S.effective(), "ggplot2", tmp_path, "png", cancel=lambda: True)
    assert [x.name for x in tmp_path.iterdir()] == ["mine.csv"]
    with pytest.raises(FileNotFoundError):
        X.export(None, p, S.effective(), "ggplot2", tmp_path / "missing", "png")
    assert not (tmp_path / "missing").exists()


# ---- EXT-A4-07: the Studio verifies the exact result binding --------------------------------------------------------

@pytest.mark.r
def test_ext_a4_07_mismatched_or_missing_bindings_are_refused(r_session, data):
    _, ds = data
    res = _run(r_session, ds, "t_welch", dependent="y", group="h")
    assert P.fitted_payloads(res)
    for edit, msg in ((lambda b: b.update(result_id="other"), "belongs to result"),
                      (lambda b: b.update(rows="0" * 64), "other analysed rows"),
                      (lambda b: b.update(rows=None), "other analysed rows"),
                      (lambda b: b.update(extra=1), "unknown fields")):
        bad = copy.deepcopy(res)
        edit(bad.values["plot_data"]["binding"])
        with pytest.raises(P.PayloadError, match=msg):
            P.fitted_payloads(bad)
    bad = copy.deepcopy(res)
    del bad.values["plot_data"]["binding"]
    with pytest.raises(P.PayloadError, match="not bound"):
        P.fitted_payloads(bad)
    bad = copy.deepcopy(res)
    bad.values["plot_data"]["n"] += 1
    with pytest.raises(P.PayloadError):
        P.fitted_payloads(bad)


# ---- EXT-A3-03: ordinary plots: means, intervals, covariance, exposure, required values -------------------------------

@pytest.mark.r
def test_ext_a3_03_altered_or_missing_ordinary_plot_values_are_refused(r_session, tmp_path, data):
    _, ds = data
    tw = _run(r_session, ds, "t_welch", dependent="y", group="h")
    assert std.verify(tw) == []
    bad = copy.deepcopy(tw)
    bad.values["plot_data"]["group_lo"][0] -= 0.01                   # alpha.4 never checked the group intervals
    assert any("t interval" in b for b in std.verify(bad))
    bad = copy.deepcopy(tw)
    del bad.values["plot_data"]["group_hi"]
    assert any("missing" in b for b in std.verify(bad))
    lm = _run(r_session, ds, "lm", dependent="y", predictors="x")
    pd_ = lm.values["plot_data"]
    assert pd_["vcov"] and pd_["grid"]["X"] and std.verify(lm) == []
    assert any("stored covariance" in d for d in std.verify_report(lm)[1])
    for edit, msg in ((lambda p: p["vcov"][1].__setitem__(1, p["vcov"][1][1] * 1.01), "standard error"),
                      (lambda p: p["grid"]["hi"].__setitem__(5, p["grid"]["hi"][5] + 1e-6), "Wald band"),
                      (lambda p: p.__setitem__("vcov", None), "covariance this fit stored"),
                      (lambda p: p["grid"].__setitem__("quantile", 1.96), "quantile")):
        bad = copy.deepcopy(lm)
        edit(bad.values["plot_data"])
        assert any(msg in b for b in std.verify(bad)), msg
        with pytest.raises(P.PayloadError):
            P.fitted_payloads(bad)
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"x": rng.normal(size=80).round(3), "t": rng.uniform(1, 5, 80).round(3)})
    df["count"] = rng.poisson(np.exp(0.2 + 0.3 * df.x) * df.t)
    ds2 = _load(tmp_path, df, "pois.csv")
    po = _run(r_session, ds2, "glm_poisson", dependent="count", predictors="x", exposure="t")
    assert po.values["plot_data"]["has_offset"] and std.verify(po) == []
    bad = copy.deepcopy(po)
    bad.values["plot_data"]["exposure"][3] = -1.0
    assert any("exposure" in b for b in std.verify(bad))


# ---- EXT-A3-01 / AUD22-01: the withholding threshold comes from the fit's own code ---------------------------------------

@pytest.mark.r
def test_ext_a3_01_metadata_edits_grant_no_legacy_exemption(r_session, tmp_path):
    from test_alpha3_audit19 import _fit, _frame

    rng = np.random.default_rng(4)
    res = _fit(r_session, tmp_path, "covgee.csv", _frame(x=2000 + rng.normal(0, 0.02, 160)), kind="gee")
    assert std.fit_threshold(res, res.values["plot_data"]) == (1e10, "")

    def nulled(r, cm):
        b = copy.deepcopy(r)
        p = b.values["plot_data"]
        p["traj"].update(lo=[None] * len(p["traj"]["lo"]), hi=[None] * len(p["traj"]["hi"]))
        if cm == "absent":
            p.pop("cond_max")
        else:
            p["cond_max"] = cm
        return b
    # alpha.4: deleting cond_max made this current fit look like a 1e8 legacy result and its nulled band verified
    assert any("removed" in m for m in std.verify(nulled(res, "absent")))
    assert any("not the threshold the fit's own code used" in m for m in std.verify(nulled(res, 1e8)))
    legacy = nulled(res, "absent")
    legacy.script = "\n".join(ln for ln in legacy.script.replace("ifelse(a <= 1e+10 * q", "ifelse(a <= 1e+08 * q")
                              .splitlines() if "cond_max = " not in ln)
    assert std.verify(legacy) == []                                # a genuine 1e8-era result still verifies
    forged = copy.deepcopy(legacy)
    forged.script = forged.script.replace("ifelse(a <= 1e+08 * q", "ifelse(a <= 1e+12 * q")
    assert any("no version" in m for m in std.verify(forged))


# ---- EXT-A3-04: the R visualization code reproduces every displayed panel ---------------------------------------------

@pytest.mark.r
def test_ext_a3_04_visualization_code_draws_every_displayed_panel(r_session, tmp_path, data):
    from statexplore.export.code_views import visualization_view
    from statexplore.rbridge.locate import find_rscript

    df, ds = data
    rng = np.random.default_rng(8)
    pr = pd.DataFrame({"a": rng.normal(5, 1, 30).round(3)})
    pr["b"] = (pr.a + rng.normal(0.3, 1, 30)).round(3)
    dsp = _load(tmp_path, pr, "paired.csv")
    runs = [(ds, "anova_oneway", dict(dependent="y", factors="g")),
            (ds, "anova_factorial", dict(dependent="y", factors=["g", "h"])),
            (dsp, "t_paired", dict(first="a", second="b")), (ds, "lm", dict(dependent="y", predictors="x"))]
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    for i, (d_, key, kw) in enumerate(runs):
        res = _run(r_session, d_, key, **kw)          # replayed at once: the script reads this session's data file
        code = std.drawing_code(res)
        for pn in std.panels(res):
            assert f"# ---- panel {pn['id']}:" in code, (res.kind, pn["id"])
        assert "UNAVAILABLE" not in code
        run_dir = tmp_path / f"fresh{i}"
        run_dir.mkdir()
        (run_dir / "viz.R").write_bytes(visualization_view(res).text.encode("utf-8"))
        run = subprocess.run([str(find_rscript()), "--vanilla", "viz.R"], cwd=run_dir, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=600,
                             env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib)))
        assert run.returncode == 0, (res.kind, run.stderr[-2000:])


# ---- REQ-07: flexplot, verified, and refused for fitted classes -------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("spec", [P.RawSpec("scatter", x="x", y="y", group="h"), P.RawSpec("means", x="g", y="y"),
                                  P.RawSpec("histogram", x="y")], ids=["scatter", "means", "histogram"])
def test_req_07_flexplot_routes_are_numerically_verified(r_worker, data, tmp_path, spec):
    vers = r_worker.request("versions", {"packages": ["flexplot"]}).result["packages"]
    if vers.get("flexplot") is None:
        pytest.skip("flexplot not installed")
    _, ds = data
    p = P.raw_payload(ds, spec)
    s = S.effective(plot=SMALL)
    out = R.render(r_worker, p, s, "flexplot", tmp_path)
    assert out["drawn"]["engine"] == "flexplot" and R.verify_layers(p, s, out["drawn"]) == []
    bad = copy.deepcopy(out["drawn"])
    lay = bad["flex_layers"][0]["data"]
    key = "count" if spec.plot_type == "histogram" else "y"
    lay[key][0] = lay[key][0] + 1.0
    assert R.verify_layers(p, s, bad)
    ok = X.export(r_worker, p, s, "flexplot", tmp_path, "png", include_data=True, consent=True)
    assert (ok["folder"] / "flexplot_data.csv").is_file() and ok["manifest"]["flexplot_data"]["included"]


def test_req_07_fitted_flexplot_is_refused_per_class_and_version_is_pinned(data):
    _, ds = data
    for pt in E.FLEXPLOT_FITTED_REFUSAL:
        p = P.Payload(pt, "fitted", "", {}, {}, [])
        ok, why = E.compatibility(p, "flexplot", AV)
        assert not ok and E.FLEXPLOT_FITTED_REFUSAL[pt] in why
    raw = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    ok, why = E.compatibility(raw, "flexplot", {"ggplot2": True, "flexplot": "0.28.0"})
    assert not ok and "0.27.0" in why
    ok, why = E.compatibility(raw, "flexplot", {"ggplot2": "4.0.4", "flexplot": "0.27.0"})
    assert ok and "MEDIAN" in why


# ---- REQ-08: comparable multi-model plots ----------------------------------------------------------------------------

@pytest.mark.r
def test_req_08_only_comparable_models_are_overlaid(r_session, r_worker, data, tmp_path):
    from statexplore.viz import multi as MU

    df, ds = data
    a = _run(r_session, ds, "lm", dependent="y", predictors="x")
    b = _run(r_session, ds, "lm_robust", dependent="y", predictors="x")
    p = MU.compare_payload([a, b])
    assert p.series_order == [f"{a.title} [{a.id}]", f"{b.title} [{b.id}]"] and P.check(p) == []
    fit = next(ly for ly in p.layers if ly.id == "fit")
    assert fit.rows["y"][:60] == a.values["plot_data"]["grid"]["fit"]
    assert fit.rows["y"][60:] == b.values["plot_data"]["grid"]["fit"]
    s = S.effective(plot=SMALL)
    out = R.render(r_worker, p, s, "ggplot2", tmp_path)
    assert R.verify_layers(p, s, out["drawn"]) == []
    rng = np.random.default_rng(1)
    df2 = df.assign(z=rng.normal(size=len(df)).round(4))
    ds2 = _load(tmp_path, df2, "z.csv")
    c = _run(r_session, ds2, "lm", dependent="y", predictors="z")
    with pytest.raises(P.PayloadError, match="different predictors"):
        MU.compare_payload([a, c])
    bad = copy.deepcopy(b)
    bad.values["plot_data"]["grid"]["x"] = list(bad.values["plot_data"]["grid"]["x"])
    bad.values["plot_data"]["binding"]["rows"] = "f" * 64
    with pytest.raises(P.PayloadError, match="not comparable"):
        MU.compare_payload([a, bad])
    with pytest.raises(P.PayloadError, match="at least two"):
        MU.compare_payload([a])


# ---- REQ-09: zoom / pan / tooltips from the payload --------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("eng", ["ggplot2", "base"])
def test_req_09_tooltip_lookup_finds_the_drawn_row_without_recomputing(r_worker, data, tmp_path, eng, qtbot):
    from PySide6.QtGui import QPixmap

    from statexplore.gui.widgets.plot_preview import PlotView

    _, ds = data
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y", group="h", panel=None))
    pid = p.payload_id
    s = S.effective(plot=dict(SMALL, dpi=110))
    out = R.render(r_worker, p, s, eng, tmp_path, dpi=110, viewports=True)
    frames = R.panel_frames(p, s, out["drawn"], 110)
    assert frames
    ly = next(ly for ly in p.layers if ly.id == "means")
    f = frames[0]
    (a, b), (c, d) = f["px"], f["py"]
    (xa, xb), (ya, yb) = f["xr"], f["yr"]
    i = 2
    px = a + (ly.rows["xd"][i] - xa) / (xb - xa) * (b - a)
    py = d - (ly.rows["y"][i] - ya) / (yb - ya) * (d - c)
    hit = R.locate(p, frames, px, py)
    assert hit["layer"] == "means" and hit["values"]["y"] == ly.rows["y"][i] and hit["row"] == i + 1
    view = PlotView()
    qtbot.addWidget(view)
    pix = QPixmap(str(out["file"]))
    view.set_image(pix)
    assert (pix.width(), pix.height()) == (440, 330)
    view.lookup = lambda x, y: str(R.locate(p, frames, x, y))
    z = view.zoom
    view.zoom_in()
    assert view.zoom > z and view._pix.cacheKey() == pix.cacheKey() and p.payload_id == pid
    assert "means" in view.tooltip_at(px, py)


# ---- REQ-10: editable prediction grids and marginal effects ---------------------------------------------------------------

@pytest.mark.r
def test_req_10_prediction_grid_matches_an_independent_oracle(r_session, r_worker, data, tmp_path):
    import statsmodels.api as sm

    from statexplore.viz import predict as PR

    df, ds = data
    lm = _run(r_session, ds, "lm", dependent="y", predictors="x")
    xs = [-3.0, -1.0, 0.5, 4.0]
    out = PR.build(r_worker, lm, PR.GridSpec(values=xs, contrast=(0.0, 2.0)))
    fit = sm.OLS(df.y.to_numpy(), sm.add_constant(df.x.to_numpy())).fit()
    pr = fit.get_prediction(sm.add_constant(np.array(xs), has_constant="add")).summary_frame(alpha=0.05)
    p = out["payload"]
    line = next(ly for ly in p.layers if ly.id == "fit")
    band = next(ly for ly in p.layers if ly.id == "band")
    assert line.rows["y"] == pytest.approx(pr["mean"].tolist(), rel=1e-9)
    assert band.rows["lo"] == pytest.approx(pr["mean_ci_lower"].tolist(), rel=1e-9)
    assert out["marginal"]["effect"] == pytest.approx([fit.params[1]] * 4, rel=1e-9)
    ci = fit.conf_int(0.05)[1]
    assert (out["contrast"]["estimate"], out["contrast"]["lo"], out["contrast"]["hi"]) == pytest.approx(
        (2 * fit.params[1], 2 * ci[0], 2 * ci[1]), rel=1e-9)
    assert any("extrapolation" in n for n in p.notes) and P.check(p) == []
    # Poisson with exposure: expected count for exposure E = rate * E
    rng = np.random.default_rng(2)
    d2 = pd.DataFrame({"x": rng.normal(size=90).round(3), "t": rng.uniform(1, 5, 90).round(3)})
    d2["count"] = rng.poisson(np.exp(0.2 + 0.3 * d2.x) * d2.t)
    ds2 = _load(tmp_path, d2, "pois.csv")
    po = _run(r_session, ds2, "glm_poisson", dependent="count", predictors="x", exposure="t")
    o2 = PR.build(r_worker, po, PR.GridSpec(values=[0.0, 1.0], exposure=2.5, contrast=(0.0, 1.0)))
    g = sm.GLM(d2["count"].to_numpy(), sm.add_constant(d2.x.to_numpy()), family=sm.families.Poisson(),
               offset=np.log(d2.t.to_numpy())).fit()
    want = np.exp(g.params[0] + g.params[1] * np.array([0.0, 1.0])) * 2.5
    assert next(ly for ly in o2["payload"].layers if ly.id == "fit").rows["y"] == pytest.approx(want.tolist(), rel=1e-7)
    assert o2["contrast"]["estimate"] == pytest.approx(math.exp(g.params[1]), rel=1e-7)
    assert "rate ratio" in o2["contrast"]["measure"]
    # refusals: a fit without the stored covariance. (Alpha.6, REQ-10: a model with several predictors is now eligible
    # through its stored design; tests/test_a6_viz.py covers it against statsmodels.)
    two = _run(r_session, ds, "lm", dependent="y", predictors=["x", "g"])
    assert PR.eligibility(two)[0]
    old = copy.deepcopy(lm)
    old.values["plot_data"].pop("vcov")
    old.script = old.script.replace("vcov = unname(as.matrix(sx_pd_V))", "")
    ok, why = PR.eligibility(old)
    assert not ok and "covariance" in why
    with pytest.raises(P.PayloadError):
        PR.build(r_worker, lm, PR.GridSpec(values=[1.0, 2.0], exposure=3.0))     # no offset: no exposure


# ---- REQ-11: survey and validation results in the Studio ---------------------------------------------------------------

def _survey_result():
    t = Table("Survey-weighted coefficients", ["term", "estimate", "se", "t", "p", "ci_low", "ci_high", "odds_ratio",
                                                "or_ci_low", "or_ci_high"],
              [["(Intercept)", 0.1, 0.2, 0.5, 0.6, -0.3, 0.5, 1.105, 0.74, 1.65],
               ["x", 0.4, 0.1, 4.0, 0.001, 0.2, 0.6, 1.492, 1.221, 1.822]])
    res = AnalysisResult(kind="survey", title="Survey analysis: logistic", engine=EngineInfo("R", ""), script="",
                         inputs={"analysis": "logistic"}, tables=[t], n_used=200)
    # Alpha.6 (EXT-A4-07): the direct table route requires the data identity, the script fingerprint and the sample
    # identity recorded with the result
    from statexplore.core.identity import IDENTITY_SCHEMA

    res.values["analysis_provenance"] = {"content_id": "c" * 64, "view_id": "v" * 64, "identity_schema": IDENTITY_SCHEMA,
                                         "script_sha256": hashlib.sha256(b"").hexdigest()}
    res.values["sample_identity"] = {"schema": 1, "n": 200, "rows": "r" * 64}
    return res


def test_req_11_survey_tables_are_drawn_exactly_and_bound_to_the_table():
    from statexplore.viz import tables as TB

    res = _survey_result()
    assert TB.has_table_panels(res)
    (p,) = TB.table_payloads(res)
    ly = p.layers[0]
    assert p.x_categories == ["x"] and ly.rows["y"] == [1.492] and (ly.rows["lo"], ly.rows["hi"]) == ([1.221], [1.822])
    assert p.y_log and p.source["result_id"] == res.id and P.check(p) == []
    assert TB.verify_table_payload(res, p) == []
    res.tables[0].rows[1][7] = 1.5
    assert TB.verify_table_payload(res, p) and TB.table_payloads(res)[0].payload_id != p.payload_id
    stab = AnalysisResult(kind="discovery_stability", title="s", engine=EngineInfo("R", ""), script="", inputs={})
    assert not TB.has_table_panels(stab)
    with pytest.raises(P.PayloadError, match="selection frequencies"):
        TB.table_payloads(stab)


@pytest.mark.r
def test_req_11_validation_result_opens_in_the_studio(r_session, data, qtbot):
    from statexplore.analysis import validation
    from statexplore.analysis.models import ModelSpec

    _, ds = data
    res, art = validation.prediction_uncertainty(r_session, ds, ModelSpec("y", [("x",)], "gaussian"))
    st, page = _page(qtbot, ds)
    st.add_result(res, art)
    page.open_result(res)
    qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
    p = page.last["payload"]
    tab = next(t for t in res.tables if t.name == "Predictions")
    fit = next(ly for ly in p.layers if ly.id == "fit")
    assert fit.rows["y"] == [r[tab.columns.index("predicted")] for r in tab.rows]
    assert page.last["problems"] == [[]] and p.source["table_sha256"]
    st.cleanup()


# ---- GUI: EXT-A4-16 snapshots, EXT-A4-17 preview files, REQ-06 favourites / recent / accessibility -----------------------

def _page(qtbot, ds):
    from statexplore.core.project import Project
    from statexplore.gui.pages.studio import StudioPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(ds))
    page = StudioPage(st)
    qtbot.addWidget(page)
    return st, page


def _draw(qtbot, page):
    page.generate()
    qtbot.waitUntil(lambda: bool(page.last) and page.last.get("folder") == page._workdir / f"g{page.generation}",
                    timeout=120000)


@pytest.mark.r
def test_ext_a4_16_17_snapshot_binding_stale_actions_and_preview_cleanup(qtbot, data, tmp_path, monkeypatch):
    from statexplore.core.project import Project

    _, ds = data
    st, page = _page(qtbot, ds)
    page.ptype.setCurrentIndex(page.ptype.findData("means"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    _draw(qtbot, page)
    _draw(qtbot, page)
    assert page.snapshot_problem() == "" and page.export_btn.isEnabled()
    assert len(page.preview_dirs()) == 1                                  # EXT-A4-17: only the drawing on screen
    snap_pid = page.last["payload"].payload_id
    # a statistical setting changed but not redrawn: export / save are refused, saved settings are never the controls'
    page.conf.setValue(0.9)
    assert "settings changed" in page.snapshot_problem() and not page.export_btn.isEnabled()
    dest = tmp_path / "dest"
    dest.mkdir()
    assert page.start_export(dest, "png") is False and list(dest.iterdir()) == []
    page.conf.setValue(0.95)
    assert page.snapshot_problem() == ""
    page.save_plot("snap")
    rec = st.project.settings["viz"]["saved"][-1]
    assert rec["payload_id"] == snap_pid and rec["raw_spec"]["conf"] == 0.95
    # style changed without a redraw: stale
    page.auto_redraw.setChecked(False)
    page.st["theme"].setCurrentIndex(page.st["theme"].findData("classic"))
    assert "style changed" in page.snapshot_problem()
    page.st["theme"].setCurrentIndex(page.st["theme"].findData("minimal"))
    # an in-flight drawing that finishes after a project change is never shown, and its files are removed
    old = dict(page.last)
    gen = page.generation
    st.set_project(Project(ds))
    assert page.last == {} and not page.export_btn.isEnabled() and page.preview_dirs() == []
    stale = page._workdir / f"g{gen}"
    (stale / "0").mkdir(parents=True)
    (stale / "0" / "figure.png").write_bytes(b"x")
    res = [dict(r, file=stale / "0" / "figure.png") for r in old["results"]]
    page._rendered(gen, old["payload"], old["style"], old["choices"], res, old["snapshot"])
    assert page.last == {} and not stale.exists()
    # a failed drawing leaves nothing
    page._failed(page.generation, "boom", page._workdir / "gX")
    assert page.preview_dirs() == []
    page.cleanup()
    assert not page._workdir.exists()
    st.cleanup()


@pytest.mark.r
def test_req_06_favourites_recent_plots_and_accessible_navigation(qtbot, data):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QLineEdit, QListWidget,
                                   QPlainTextEdit, QTableView, QTextBrowser)

    _, ds = data
    st, page = _page(qtbot, ds)
    for w in page.findChildren(QAbstractButton) + page.findChildren(QComboBox) + page.findChildren(QAbstractSpinBox) \
            + page.findChildren(QLineEdit) + page.findChildren(QListWidget) + page.findChildren(QTableView) \
            + page.findChildren(QTextBrowser) + page.findChildren(QPlainTextEdit):
        if w.objectName().startswith("qt_") or w.parent() is not None and type(w.parent()).__name__ == "QComboBox":
            continue
        if isinstance(w, QLineEdit) and isinstance(w.parent(), (QComboBox, QAbstractSpinBox)):
            continue
        assert w.accessibleName(), (type(w).__name__, getattr(w, "text", lambda: "")())
    page.ptype.setCurrentIndex(page.ptype.findData("bar"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    _draw(qtbot, page)
    page.save_plot("counts")
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("saved"))
    page.saved.setCurrentRow(0)
    page.toggle_favourite()
    assert st.project.settings["viz"]["saved"][0]["favourite"] is True
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("favourites"))
    assert page.saved.count() == 1 and page.saved.item(0).text().startswith("★")
    for k in range(12):                                         # recent: newest first, bounded
        page.conf.setValue(0.80 + 0.01 * k)
        page.ptype.setCurrentIndex(page.ptype.findData("means"))
        page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
        _draw(qtbot, page)
    recent = st.project.settings["viz"]["recent"]
    assert len(recent) == 10 and recent[0]["raw_spec"]["conf"] == pytest.approx(0.91)
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    assert page.saved.count() == 10
    # keyboard: Enter on a list row opens it (itemActivated)
    page.saved.setCurrentRow(3)
    page.saved.setFocus()
    calls = []
    page.generate = lambda: calls.append(page._key())
    page.saved.itemActivated.emit(page.saved.currentItem())
    assert calls and json.loads(calls[0])[1]["conf"] == pytest.approx(recent[3]["raw_spec"]["conf"])
    st.cleanup()


@pytest.mark.r
def test_req_08_10_studio_modes_draw_model_comparisons_and_edited_grids(qtbot, data):
    from PySide6.QtCore import Qt

    _, ds = data
    st, page = _page(qtbot, ds)
    sess = st.r_session()
    a = _run(sess, ds, "lm", dependent="y", predictors="x")
    b = _run(sess, ds, "lm_robust", dependent="y", predictors="x")
    for r in (a, b):
        st.add_result(r, {})
    page.mode.setCurrentIndex(page.mode.findData("models"))
    for i in range(page.models_list.count()):
        page.models_list.item(i).setCheckState(Qt.Checked)
    _draw(qtbot, page)
    assert page.last["payload"].plot_type == "fitted_compare_lines" and page.last["problems"] == [[]]
    page.mode.setCurrentIndex(page.mode.findData("result"))
    page.result_combo.setCurrentIndex(page.result_combo.findData(a.id))
    page.panel_combo.setCurrentIndex(page.panel_combo.findData("grid"))
    assert page.grid_box.isVisibleTo(page)
    page.grid_values.setText("-1, 0, 1, 2")
    _draw(qtbot, page)
    p = page.last["payload"]
    assert p.plot_type == "fitted_prediction_grid" and next(ly for ly in p.layers if ly.id == "fit").rows["x"] == \
        [-1.0, 0.0, 1.0, 2.0]
    assert "Marginal effect" in page.teach.toHtml() and page.snapshot_problem() == ""
    page.grid_values.setText("-1, 0, 1, 3")
    assert "settings changed" in page.snapshot_problem() and not page.export_btn.isEnabled()
    st.cleanup()
