"""v1.7.0 workstream res - review round 1 (docs/v1.7.0/WS_RES_NOTES.md "Review round 1"): red on 6dac57e3, green after.

P1-1 exported / displayed exact scripts: no absolute (host / temp) paths, relative data name, data SHA-256 check that
     stops on other data (fresh Rscript), bit-identical replay on the analysed data.
P2-1 second-order CFA: higher-order factor on its own row; no loading passes through another node.
P2-2 covariance of two endogenous factors = disturbance covariance (table section + narrative wording).
P2-3 robust estimators: every index names its variant; robust indices used when the result holds them.
P3   stale / not-checked labels inside views, explanation, narrative, render_result; synthetic notice on worked-example
     diagrams / tables / manifest; no diagram text outside the figure (narrow figures).
"""
from __future__ import annotations

import json
import re

import pytest

from tests import v170_res_common as C

pytestmark = pytest.mark.r
ABS_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/(?:home|Users|tmp|mnt)/|AppData|sx_tmp", re.I)


@pytest.fixture(scope="module")
def fits(tmp_path_factory):
    C.need_r()
    from statexplore.analysis.sem import SemOptions, parse
    from statexplore.analysis.sem import engine as E
    from statexplore.teaching_library import examples_sem as X
    from statexplore.teaching_library.datasets_sem import ITEMS

    base = tmp_path_factory.mktemp("res_rv1")
    nurse = X.to_dataset(base / "nurse")
    models = {
        "sem": X.sem_model(),
        "second": parse("Optimism =~ opt1 + opt2 + opt3 + opt4\nComfort =~ cmf1 + cmf2 + cmf3 + cmf4\n"
                        "Collaboration =~ col1 + col2 + col3 + col4\nG =~ Optimism + Comfort + Collaboration\n",
                        X.options()),
        "dist": parse(X.CFA_SYNTAX + "Comfort ~ Optimism\nCollaboration ~ Optimism\nComfort ~~ Collaboration\n",
                      X.options()),
        "mlr": parse(X.CFA_SYNTAX, X.options(estimator="MLR")),
        "wlsmv": parse(X.CFA_SYNTAX, SemOptions(estimator="WLSMV", ordered=ITEMS)),
    }
    ws, out = [], {}
    try:
        for k, m in models.items():
            ws.append(C.Worker(base / f"s_{k}"))
            r, _ = E.fit(ws[-1].session, nurse, m)
            assert r.status.value in ("ok", "warning"), (k, r.messages)
            out[k] = r
        yield nurse, out, ws
    finally:
        for w in ws:
            w.close()


def _project(d, r):
    from statexplore.analysis.sem import SemModel
    from statexplore.analysis.sem import state as S
    from statexplore.core.project import Project

    proj = Project(d)
    proj.add_result(r, {})
    slot = proj.sem.add(S.SemSlot(SemModel.from_dict(r.values["sem"]["model"])))
    assert slot.record_fit(r, d)
    return proj, slot


# ---- P1-1 ------------------------------------------------------------------------------------------------------------

def test_RV1_P1_publication_bundle_has_no_host_paths_and_replays_only_on_its_data(fits, tmp_path):
    from statexplore.export.exporters import export_data_csv, used_aliases
    from statexplore.export.historical import resolve
    from statexplore.export.sem_export import DATA_NAME, export_publication

    d, rs, _ws = fits
    r = rs["sem"]
    proj, _slot = _project(d, r)
    folder = export_publication(proj, r.id, tmp_path / "pub")[0].parent
    for f in folder.rglob("*"):
        if f.is_file() and f.suffix in (".R", ".md", ".txt", ".csv", ".html", ".json", ".svg"):
            hits = ABS_PATH.findall(f.read_text(encoding="utf-8"))
            assert not hits, (f.name, hits)
    complete = (folder / "R/complete.R").read_text(encoding="utf-8")
    assert f'sx_data_file <- "{DATA_NAME}"' in complete and "sx_input_sha256 <-" in complete
    assert (folder / "R/visualization.R").read_text(encoding="utf-8").count("sx_input_sha256 <-") == 1
    view = resolve(r, d, tmp_path / "scr")
    export_data_csv(view, folder / "R" / DATA_NAME, used_aliases(r.script))
    out = folder / "R" / "pe.json"
    ok = C.run_fresh(complete + C.dump_json("sx_result$blocks$parameters", out), folder / "R", name="run.R")
    assert ok.returncode == 0, ok.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    ps = r.values["sem"]["parameters"]
    assert [fresh["est"][i] for i in range(len(ps))] == [p["est"] for p in ps]          # bit-identical
    data = (folder / "R" / DATA_NAME).read_text(encoding="utf-8").splitlines()
    cells = data[1].split(",")
    cells[-1] = "1" if cells[-1] != "1" else "2"                                       # one value changed
    (folder / "R" / DATA_NAME).write_text("\n".join([data[0], ",".join(cells)] + data[2:]) + "\n", encoding="utf-8")
    bad = C.run_fresh(complete, folder / "R", name="run_bad.R")
    assert bad.returncode != 0 and "SHA-256 differs" in bad.stderr


def test_RV1_P1_in_app_exact_view_stops_on_other_session_data(fits, tmp_path):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse
    from statexplore.export.code_views import result_views

    d, rs, ws = fits
    r = rs["mlr"]
    w = ws[list(rs).index("mlr")]
    text = result_views(r, d, None)["complete"].text
    assert "sx_input_sha256 <-" in text and "Currentness not checked" in text
    good = C.run_fresh(text, tmp_path / "good")
    assert good.returncode == 0, good.stderr[-1500:]
    E.fit(w.session, C.ds(), parse(C.CFA))                            # the session's data.csv now holds other data
    bad = C.run_fresh(text, tmp_path / "bad")
    assert bad.returncode != 0 and "SHA-256 differs" in bad.stderr


# ---- P2 --------------------------------------------------------------------------------------------------------------

def test_RV1_P2_second_order_factor_on_its_own_row_and_no_loading_crosses_a_node(fits):
    from statexplore.viz import sem_diagram as D

    _d, rs, _ws = fits
    c = rs["second"].values["sem"]
    lay = D.layout(c)
    first = ("Optimism", "Comfort", "Collaboration")
    assert all(lay.nodes["G"].y > lay.nodes[f].y + lay.nodes[f].h for f in first)
    assert min(lay.nodes[f].x for f in first) < lay.nodes["G"].x < max(lay.nodes[f].x for f in first)
    for e in lay.edges:
        if e.kind == "loading":
            assert e.rad or not D._blocked(lay, e), (e.src, e.dst)
    for f in first:                                          # first-order disturbances drawn, beside the factor
        n = lay.nodes[f]
        assert n.residual and abs(n.residual[0] - n.x) > n.w / 2              # beside the ellipse
        g = lay.nodes["G"]
        side = (n.residual[0] - n.x) * (g.x - n.x)
        assert side <= 0 or abs(g.x - n.x) < 1e-6                                # not on the loading from G
    svg = D.render(c, "svg").decode("utf-8")
    g = next(p for p in c["parameters"] if (p["lhs"], p["op"], p["rhs"]) == ("G", "=~", "Comfort"))
    assert f"{g['est']:.2f} ({g['se']:.2f})" in svg


def test_RV1_P2_disturbance_covariance_is_labelled_as_such(fits):
    from statexplore.analysis.sem import report as RP

    _d, rs, _ws = fits
    r = rs["dist"]
    c = r.values["sem"]
    row = next(x for x in RP.compact_rows(c) if x["parameter"] == "Comfort ↔ Collaboration")
    assert row["section"] == "Disturbance covariances"
    opt = next(x for x in RP.compact_rows(c) if x["parameter"] == "Optimism")
    assert opt["section"] == "Factor variances"
    txt = RP.narrative(r)
    assert "The disturbances (residuals) of Comfort and Collaboration correlated r" in txt
    assert "- Comfort and Collaboration correlated r" not in txt


def test_RV1_P2_robust_fit_sentence_names_every_variant(fits):
    from statexplore.analysis.sem import report as RP

    _d, rs, _ws = fits
    for key in ("mlr", "wlsmv"):
        c = rs[key].values["sem"]
        s = RP.fit_sentence(c)
        assert s.startswith("scaled χ²(") and "standard χ²(" in s, s
        # v170/cfa successor edit: with the cfa fit_full block present, the robust variants exist and are named;
        # an index falls back to "(standard, not robust)" only where lavaan returned no robust value
        fm = c["blocks"]["fit_full"]["measures"]
        for idx in ("CFI", "TLI", "RMSEA"):
            tag = r"\(robust\)" if isinstance(fm.get(idx.lower() + ".robust"), (int, float)) else \
                r"\(standard, not robust\)"
            assert re.search(idx + r" = [0-9.]+(, 90% CI \[[0-9.]+, [0-9.]+\])? " + tag, s), (idx, s)
        fake = dict(c, blocks={**c["blocks"], "fit_full": {"measures": {
            "cfi.robust": 0.951, "tli.robust": 0.942, "rmsea.robust": 0.061, "rmsea.ci.lower.robust": 0.05,
            "rmsea.ci.upper.robust": 0.07, "cfi.scaled": 0.9, "rmsea.scaled": 0.1}}})
        s2 = RP.fit_sentence(fake)
        assert "CFI = 0.951 (robust)" in s2 and "TLI = 0.942 (robust)" in s2
        assert "RMSEA = 0.061, 90% CI [0.050, 0.070] (robust)" in s2 and "not robust" not in s2
    plain = RP.fit_sentence(rs["sem"].values["sem"])
    assert "(standard test)" in plain and "robust" not in plain


# ---- P3 --------------------------------------------------------------------------------------------------------------

def test_RV1_P3_stale_labels_inside_views_explanation_narrative_and_diagram(fits):
    from statexplore.analysis.sem import report as RP
    from statexplore.export.code_views import result_views
    from statexplore.viz import sem_diagram as D
    from statexplore.teaching_library import examples_sem as X

    d, rs, _ws = fits
    r = rs["sem"]
    proj, slot = _project(d, r)
    v = result_views(r, d, proj)
    assert all("PREVIOUS RESULT" not in v[k].text for k in v if v[k].available)
    assert "PREVIOUS RESULT" not in RP.explanation(r, project=proj)
    slot.edit_syntax(X.SEM_SYNTAX + "opt1 ~~ opt2\n")                          # now stale
    v = result_views(r, d, proj)
    assert all(v[k].text.startswith("# PREVIOUS RESULT") for k in v if v[k].available)   # Save R code writes this
    for lv in RP.LEVELS:
        assert "PREVIOUS RESULT" in RP.explanation(r, lv, proj)
    assert "PREVIOUS RESULT" in RP.narrative(r, proj)
    assert "Currentness not checked" in RP.narrative(r) and "Currentness not checked" in RP.explanation(r)
    assert b"PREVIOUS RESULT, NOT CURRENT" in D.render_result(r, proj, "svg")
    assert b"CURRENTNESS NOT CHECKED" in D.render_result(r, None, "svg")


def test_RV1_P3_worked_example_outputs_are_labelled_synthetic(fits, tmp_path):
    from statexplore.export.sem_export import MANIFEST, export_publication

    d, rs, _ws = fits
    r = rs["sem"]
    proj, _slot = _project(d, r)
    folder = export_publication(proj, r.id, tmp_path / "pub")[0].parent
    for name in ("diagram_unstandardized.svg", "diagram_standardized.svg", "results_table.csv", "results_table.html",
                 "narrative.md"):
        t = (folder / name).read_text(encoding="utf-8")
        if name.endswith(".svg"):
            t = " ".join(re.findall(r">([^<>]+)</text>", t))
        t = re.sub(r"\s+", " ", t)
        assert "do not form a validated clinical measure" in t and ("SYNTHETIC" in t or "Synthetic" in t), name
    man = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    assert man["synthetic_example"] is True and "validated clinical measure" in man["notice"]


def test_RV1_P3_no_diagram_text_outside_the_figure(fits, tmp_path):
    from statexplore.viz import sem_diagram as D

    d, rs, _ws = fits
    contracts = [rs[k].values["sem"] for k in ("sem", "second", "dist")]
    from statexplore.analysis.sem import engine as E

    p = C.ds("paths.csv")
    w = C.Worker(tmp_path / "s_paths")
    try:
        pr, _ = E.fit(w.session, p, C.paths_model(p))
    finally:
        w.close()
    contracts.append(pr.values["sem"])                                         # the narrow figure of the review
    for c in contracts:
        for std in (False, True):
            fig = D.draw(c, standardized=std, title="A title", stale_reasons=("the model changed after the fit; "
                                                                              "the data view changed too",))
            from matplotlib.backends.backend_agg import FigureCanvasAgg

            canvas = FigureCanvasAgg(fig)
            canvas.draw()
            rend = canvas.get_renderer()
            W, H = fig.bbox.width, fig.bbox.height
            foot = next(t for t in fig.axes[0].texts if t.get_text().startswith(D.scale_text(std)[:20]))
            fb = foot.get_window_extent(rend)
            for t in fig.axes[0].texts:
                if not t.get_text():
                    continue
                bb = t.get_window_extent(rend)
                assert bb.x0 >= -0.5 and bb.y0 >= -0.5 and bb.x1 <= W + 0.5 and bb.y1 <= H + 0.5, t.get_text()[:60]
                if t is not foot:                                     # nothing drawn over the footer
                    assert not bb.overlaps(fb), t.get_text()[:60]
