"""v1.7.0 workstream res (E01): publication diagrams, compact results table, narrative and the publication export of
SEM results, read only from the result contract.

Oracles: the stored contract itself (every number in a diagram / table / narrative must be the stored value under the
declared formatting), hand-written expectations of the layout rules, byte determinism of repeated renders, the
generator truth of the synthetic worked example for orientation only (not a tolerance check), and the stale-state
rule of SEM_API §8 (a stale result is refused with sem.state.stale and nothing is written).
"""
from __future__ import annotations

import json
import re

import pytest

from tests import v170_res_common as C

pytestmark = pytest.mark.r


@pytest.fixture(scope="module")
def fits(tmp_path_factory):
    C.need_r()
    from statexplore.analysis.sem import SemOptions, parse
    from statexplore.analysis.sem import engine as E
    from statexplore.teaching_library import examples_sem as X

    base = tmp_path_factory.mktemp("res_fits")
    w = C.Worker(base / "sess")
    try:
        cont = C.ds()
        nurse = X.to_dataset(base / "nurse")
        paths = C.ds("paths.csv")
        miss = C.ds("missing.csv")
        out = {"cont": (cont, parse(C.CFA)), "nurse_cfa": (nurse, X.cfa_model()), "nurse_sem": (nurse, X.sem_model()),
               "paths": (paths, C.paths_model(paths)),
               "mg": (miss, parse(C.CFA, SemOptions(group="group", missing="fiml"))),
               "just": (cont, parse("A =~ a1 + a2 + a3\n"))}
        res = {}
        for k, (d, m) in out.items():
            r, _ = E.fit(w.session, d, m)
            assert r.status.value in ("ok", "warning"), (k, r.messages)
            res[k] = (d, m, r)
        yield res
    finally:
        w.close()


def _project(d, m, r):
    from statexplore.analysis.sem import state as S
    from statexplore.core.project import Project

    proj = Project(d)
    proj.add_result(r, {})
    slot = proj.sem.add(S.SemSlot(m))
    assert slot.record_fit(r, d)
    return proj, slot


# ---- diagrams -----------------------------------------------------------------------------------------------------------

def test_RES_E01_cfa_layout_factors_over_indicators_with_residuals(fits):
    from statexplore.viz import sem_diagram as D

    c = fits["nurse_cfa"][2].values["sem"]
    lay = D.layout(c)
    assert lay.kind == "cfa"
    facs = ["Optimism", "Comfort", "Collaboration"]
    xs = [lay.nodes[f].x for f in facs]
    assert xs == sorted(xs) and len({round(lay.nodes[f].y, 6) for f in facs}) == 1          # one row, model order
    for f, items in (("Optimism", ["opt1", "opt2", "opt3", "opt4"]), ("Comfort", ["cmf1", "cmf2", "cmf3", "cmf4"])):
        ix = [lay.nodes[i].x for i in items]
        assert ix == sorted(ix) and all(lay.nodes[i].y < lay.nodes[f].y for i in items)
        assert all(lay.nodes[i].residual and lay.nodes[i].residual[1] < lay.nodes[i].y for i in items)
        assert min(ix) - 1 < lay.nodes[f].x < max(ix) + 1
    assert all(lay.nodes[f].residual is None for f in facs)                                   # exogenous factors
    assert {(e.src, e.dst) for e in lay.edges if e.kind == "covariance"} == {
        ("Optimism", "Comfort"), ("Optimism", "Collaboration"), ("Comfort", "Collaboration")}
    assert D.layout(c).to_dict() == lay.to_dict()                                           # deterministic


def _boxes_overlap(a, b) -> bool:
    return abs(a.x - b.x) < (a.w + b.w) / 2 and abs(a.y - b.y) < (a.h + b.h) / 2


def test_RES_E01_sem_layout_structural_left_to_right_no_overlaps(fits):
    from statexplore.viz import sem_diagram as D

    lay = D.layout(fits["nurse_sem"][2].values["sem"])
    n = lay.nodes
    assert lay.kind == "sem"
    assert n["Optimism"].x < n["Collaboration"].x and n["Comfort"].x < n["Collaboration"].x
    assert all(n[i].x < n["Optimism"].x for i in ("opt1", "opt2", "opt3", "opt4"))           # exogenous: left
    assert all(n[i].x > n["Collaboration"].x for i in ("col1", "col2", "col3", "col4"))      # last column: right
    assert n["Collaboration"].residual is not None                                           # disturbance shown
    nodes = list(n.values())
    assert not [(a.name, b.name) for i, a in enumerate(nodes) for b in nodes[i + 1:] if _boxes_overlap(a, b)]
    p = D.layout(fits["paths"][2].values["sem"])
    assert p.nodes["x"].x < p.nodes["m"].x < p.nodes["y"].x
    direct = next(e for e in p.edges if e.kind == "regression" and e.src == "x" and e.dst == "y")
    assert direct.rad != 0                                    # x -> y would cross m: drawn as an arc


def test_RES_E01_svg_is_vector_text_with_stored_numbers_and_legend(fits):
    from statexplore.viz import sem_diagram as D

    c = fits["cont"][2].values["sem"]
    svg = D.render(c, "svg", title="CFA").decode("utf-8")
    assert "<image" not in svg and svg.count("<text") > 20                                   # text kept as text
    texts = re.findall(r">([^<>]+)</text>", svg)
    joined = " ".join(texts)
    ps = {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}
    for key in [("A", "=~", "a2"), ("B", "=~", "b3"), ("A", "~~", "B"), ("a1", "~~", "a1")]:
        p = ps[key]
        assert f"{p['est']:.2f} ({p['se']:.2f})" in joined, key
    assert "1.00 (fixed)" in joined or "1 (fixed)" in joined
    for word in ("latent factor", "observed variable", "residual", "loading / regression", "fixed parameter",
                 "covariance", "Unstandardized"):
        assert word in joined, word
    std = D.render(c, "svg", standardized=True).decode("utf-8")
    jt = " ".join(re.findall(r">([^<>]+)</text>", std))
    assert f"{ps[('A', '=~', 'a2')]['std_all']:.2f}" in jt and "correlation" in jt and "std.all" in jt


def test_RES_E01_renders_are_deterministic_and_valid_files(fits):
    from statexplore.viz import sem_diagram as D

    c = fits["nurse_sem"][2].values["sem"]
    for fmt, magic in (("svg", b"<?xml"), ("pdf", b"%PDF"), ("png", b"\x89PNG")):
        a, b = D.render(c, fmt), D.render(c, fmt)
        assert a.startswith(magic) and a == b, fmt
    import struct

    png = D.render(c, "png")
    w, h = struct.unpack(">II", png[16:24])
    lay = D.layout(c)
    assert w >= (lay.width + 0.7) * D.PNG_DPI * 0.99 and h > lay.height * D.PNG_DPI         # 200 dpi raster
    with pytest.raises(D.DiagramError):
        D.render(c, "jpg")


def test_RES_E01_multigroup_one_diagram_per_group_with_group_values(fits):
    from statexplore.viz import sem_diagram as D

    c = fits["mg"][2].values["sem"]
    gs = D.groups(c)
    assert [g for g, _l in gs] == [1, 2]
    for g, lab in gs:
        svg = D.render(c, "svg", group=g).decode("utf-8")
        p = next(p for p in c["parameters"] if p["group"] == g and (p["lhs"], p["op"], p["rhs"]) == ("A", "=~", "a2"))
        assert f"{p['est']:.2f} ({p['se']:.2f})" in svg and f"group {lab}" in svg


def test_RES_E01_stale_caption_and_unfitted_contract_refused(fits):
    from statexplore.viz import sem_diagram as D

    c = fits["cont"][2].values["sem"]
    svg = D.render(c, "svg", stale_reasons=("the model changed after the fit",)).decode("utf-8")
    assert "PREVIOUS RESULT, NOT CURRENT" in svg
    with pytest.raises(D.DiagramError):
        D.layout({**c, "parameters": []})


# ---- table, narrative, generic blocks -----------------------------------------------------------------------------------

def test_RES_E01_compact_table_sections_and_values_are_the_contract(fits):
    from statexplore.analysis.sem import report as RP

    c = fits["nurse_sem"][2].values["sem"]
    rows = RP.compact_rows(c)
    secs = [r["section"] for r in rows]
    assert secs == sorted(secs, key=RP.SECTION_ORDER.index)
    assert {"Loadings", "Regressions", "Residual variances", "Factor variances", "Factor covariances"} <= set(secs)
    reg = [r for r in rows if r["section"] == "Regressions"]
    assert [r["parameter"] for r in reg] == ["Optimism → Collaboration", "Comfort → Collaboration"]
    stored = {(p["rhs"], p["lhs"]): p for p in c["parameters"] if p["op"] == "~"}
    for r in reg:
        src, dst = r["parameter"].split(" → ")
        p = stored[(src, dst)]
        assert (r["estimate"], r["se"], r["ci_lower"], r["ci_upper"], r["p"], r["std_all"]) == (
            p["est"], p["se"], p["ci_lower"], p["ci_upper"], p["pvalue"], p["std_all"])
    marker = next(r for r in rows if r["parameter"] == "Optimism → opt1")
    assert marker["fixed"] and marker["se"] is None and marker["p"] is None and marker["estimate"] == 1
    assert len(rows) == len(c["parameters"])
    f = RP.formatted_rows(c)
    assert all(len(x) == len(RP.FORMATTED_COLUMNS) for x in f)
    assert any(x[4] in ("1 (fixed)", "1.00 (fixed)") for x in f)


def test_RES_E01_narrative_reports_estimates_uncertainty_assumptions_limitations_cases(fits):
    from statexplore.analysis.sem import report as RP

    d, m, r = fits["nurse_sem"]
    proj, _slot = _project(d, m, r)
    txt = RP.narrative(r, proj)
    c = r.values["sem"]
    assert "PREVIOUS RESULT" not in txt
    for h in ("## Method", "## Cases used", "## Results", "## Assumptions", "## Limitations", "## Reproducibility"):
        assert h in txt
    fb = c["fit"]
    assert f"χ²({int(fb['df'])}) = {fb['chisq']:.2f}" in txt
    assert f"CFI = {fb['cfi']:.3f}" in txt and f"RMSEA = {fb['rmsea']:.3f}" in txt
    p = next(p for p in c["parameters"] if p["op"] == "~" and p["rhs"] == "Optimism")
    assert f"was {p['est']:.2f} (SE {p['se']:.2f}, 95% CI [{p['ci_lower']:.2f}, {p['ci_upper']:.2f}]" in txt
    assert "Analysis N = 450" in txt and c["sample"]["case_rows_sha256"] in txt
    assert "analysed as continuous" in txt.lower() and "opt1" in txt                      # recorded treatment
    assert RP.NO_CAUSAL in txt and RP.FIT_CAUTION in txt
    assert "do not form a validated clinical measure" in txt                               # synthetic example notice
    assert "validated measure" not in txt.replace("not form a validated clinical measure", "")
    assert c["engine"]["lavaan"] in txt and c["model_hash"] in txt and "Seed:" in txt and "Warnings:" in txt
    cfa = RP.narrative(fits["cont"][2], None)
    assert RP.NO_CAUSAL not in cfa and "validated clinical measure" not in cfa


def test_RES_E01_zero_df_suppresses_fit_judgment(fits):
    from statexplore.analysis.sem import report as RP

    c = fits["just"][2].values["sem"]
    assert c["fit"]["df"] == 0
    s = RP.fit_sentence(c)
    assert "just-identified" in s and "CFI" not in s and "RMSEA" not in s


def test_RES_E01_defined_effects_and_unknown_blocks_render_generically(fits):
    from statexplore.analysis.sem import report as RP

    c = fits["paths"][2].values["sem"]
    txt = RP.narrative(fits["paths"][2])
    ind = next(p for p in c["parameters"] if p["op"] == ":=" and p["lhs"] == "ind")
    assert f"The defined effect ind = a*b was {ind['est']:.2f} (delta-method SE {ind['se']:.2f}" in txt
    fake = dict(c, blocks={**c["blocks"], "fit_full": {"chisq.scaled": 3.5, "cfi.robust": 0.99},
                           "modindices": [{"lhs": "a1", "op": "~~", "rhs": "b1", "mi": 4.2}],
                           "bootstrap": {"error": "boom"}, "reliability": {"omega": [0.8, 0.7], "factor": ["A", "B"]}})
    tabs = {t.name: t for t in RP.block_tables(fake)}
    # v170/integ successor edit: fit_full now has group B's dedicated renderer (read from the contract's fit_report),
    # so it is no longer generic; the generic rendering is checked on an unregistered block name instead
    assert "Block fit_full" not in tabs and any(n.startswith("Fit statistics") for n in tabs)
    gen = {t.name: t for t in RP.block_tables(dict(c, blocks={"zz_fit": {"chisq.scaled": 3.5, "cfi.robust": 0.99}}))}
    assert gen["Block zz_fit"].rows == [["chisq.scaled", 3.5], ["cfi.robust", 0.99]]
    assert tabs["Block modindices"].columns == ["lhs", "op", "rhs", "mi"]
    assert tabs["Block bootstrap: failed"].rows == [["boom"]]                              # failure reported, not hidden
    assert tabs["Block reliability"].rows == [[0.8, "A"], [0.7, "B"]]
    RP.BLOCK_RENDERERS["fit_full"] = lambda payload, contract: []
    try:
        names = {t.name for t in RP.block_tables(fake)}
        assert "Block fit_full" not in names and not any(n.startswith("Fit statistics") for n in names)
    finally:
        del RP.BLOCK_RENDERERS["fit_full"]


# ---- publication export -------------------------------------------------------------------------------------------------

def test_RES_E01_publication_export_writes_everything_for_a_current_result(fits, tmp_path):
    from statexplore.export.sem_export import MANIFEST, export_publication

    d, m, r = fits["nurse_sem"]
    proj, _slot = _project(d, m, r)
    paths = export_publication(proj, r.id, tmp_path)
    folder = paths[0].parent
    names = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    for want in ("diagram_unstandardized.svg", "diagram_unstandardized.pdf", "diagram_unstandardized.png",
                 "diagram_standardized.svg", "diagram_standardized.pdf", "diagram_standardized.png",
                 "results_table.csv", "results_table.html", "narrative.md", "explanation_beginner.md",
                 "explanation_intermediate.md", "explanation_advanced.md", "R/complete.R", "R/educational.R",
                 "R/visualization.R", "R/NOT_AVAILABLE.txt", MANIFEST):
        assert want in names, want
    import hashlib

    man = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    assert man["model_hash"] == r.values["sem"]["model_hash"] and man["raw_records_included"] is False
    for rel, h in man["files"].items():
        assert hashlib.sha256((folder / rel).read_bytes()).hexdigest() == h, rel
    complete = (folder / "R/complete.R").read_text(encoding="utf-8")       # review round 1 (P1-1): portable copy
    assert 'sx_data_file <- "analysis_data.csv"' in complete and "sx_input_sha256 <-" in complete
    assert "lavaan::sem(" in complete and complete != r.script
    assert not any(n.endswith("data.csv") for n in names)                                  # no raw records
    csvt = [x for x in (folder / "results_table.csv").read_text(encoding="utf-8").splitlines() if not x.startswith("#")]
    assert len(csvt) == len(r.values["sem"]["parameters"]) + 1


def test_RES_E01_stale_or_failed_result_refuses_export_as_current(fits, tmp_path):
    from statexplore.analysis.sem import report as RP
    from statexplore.export.bundle import ExportError
    from statexplore.export.sem_export import export_publication

    d, m, r = fits["cont"]
    proj, slot = _project(d, m, r)
    slot.edit_syntax(C.CFA + "a1 ~~ b1\n")                                     # model changed after the fit
    with pytest.raises(ExportError, match=r"sem\.state\.stale"):
        export_publication(proj, r.id, tmp_path / "stale")
    assert not (tmp_path / "stale").exists() or not any((tmp_path / "stale").rglob("*.svg"))
    assert "PREVIOUS RESULT" in RP.narrative(r, proj)
    slot.undo()
    assert export_publication(proj, r.id, tmp_path / "again")                  # current again: exported
    from statexplore.core.project import Project

    other = Project(d)                                                        # result not held by any slot
    other.add_result(r, {})
    with pytest.raises(ExportError, match=r"sem\.state\.stale"):
        export_publication(other, r.id, tmp_path / "noslot")
