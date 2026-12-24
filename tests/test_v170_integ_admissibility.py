"""v1.7.0 integration, review B P1-1: a solution group B marks NOT INTERPRETABLE (`admissibility.interpretable`
False: under-identified df < 0, non-convergence, Heywood case, |r| > 1) is labelled NOT INTERPRETABLE on every
presentation surface - narrative, the three explanations, the compact / exported results tables (html, csv, block
CSVs, manifest), the diagram caption, the R views and the GUI header - and no fit judgment or interpretive estimate
text is given. Negative control: an interpretable CFA carries none of the marks. Cases = the reviewer's probe
p3_not_interpretable.py (designed B06 failures)."""
from __future__ import annotations

from pathlib import Path

import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import report as RP
from statexplore.core.importers import import_file

FIX = Path(__file__).resolve().parent / "fixtures" / "v170"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
CASES = {"heywood": ("inputs_oracle/b06_heywood.csv", "F =~ x1 + x2 + x3", dict(scaling="unit_variance")),
         "underidentified": ("inputs_oracle/b06_underidentified.csv", "F =~ u1 + u2", dict(scaling="unit_variance")),
         "nonconvergence": ("inputs/continuous.csv", CFA, dict(iter_max=2)),
         "r_gt_1": ("inputs/continuous.csv", CFA + "A ~~ 1.2*B", dict(scaling="unit_variance")),
         "control": ("inputs/continuous.csv", CFA, {})}
NI = RP.NOT_INTERPRETABLE


@pytest.fixture(scope="module")
def fits(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    w = RWorker()
    w.start()
    try:
        s = RSession(w, tmp_path_factory.mktemp("adm"))
        out = {}
        for name, (rel, text, opts) in CASES.items():
            res, _ = E.fit(s, import_file(FIX / rel), parse(text, SemOptions(**opts)))
            assert res.values["sem"]["state"] == "fitted", (name, res.messages)
            out[name] = res
        yield out
    finally:
        w.stop()


BAD = [k for k in CASES if k != "control"]


@pytest.mark.r
def test_INTEG_B06_group_b_verdict_is_the_one_read(fits):
    for k in BAD:
        assert fits[k].values["sem"]["admissibility"]["interpretable"] is False, k
        assert RP.not_interpretable(fits[k].values["sem"]), k
    assert fits["control"].values["sem"]["admissibility"]["interpretable"] is True
    assert RP.not_interpretable(fits["control"].values["sem"]) == ()


@pytest.mark.r
@pytest.mark.parametrize("case", BAD + ["control"])
def test_INTEG_B06_narrative_and_explanations_flag_and_do_not_interpret(fits, case):
    res = fits[case]
    nar = RP.narrative(res, None)
    exps = [RP.explanation(res, lv, None) for lv in RP.LEVELS]
    if case == "control":
        assert NI not in nar and all(NI not in e for e in exps)
        assert "admissibility: interpretable" in nar
        return
    assert nar.count(NI) >= 3                       # banner, results line, estimation line (+ limitations)
    assert "admissibility check passed" not in nar and "standardized loadings on" not in nar
    assert "RMSEA = " not in nar and "CFI = " not in nar          # no fit indices to interpret
    for e in exps:
        assert NI in e and "Standardized loadings run from" not in e and "RMSEA = " not in e


@pytest.mark.r
def test_INTEG_B06_underidentified_fit_sentence_has_no_indices(fits):
    s = RP.fit_sentence(fits["underidentified"].values["sem"])
    assert "not identified" in s and "RMSEA" not in s and "SRMR" not in s


@pytest.mark.r
@pytest.mark.parametrize("case", BAD + ["control"])
def test_INTEG_B06_tables_exports_diagram_views_and_gui_header(fits, case, tmp_path):
    from statexplore.analysis.sem.rviews import views
    from statexplore.export import sem_export as X
    from statexplore.gui.sem.results import header_html
    from statexplore.viz import sem_diagram as D

    res = fits[case]
    c = res.values["sem"]
    flagged = case != "control"
    assert (NI in RP.compact_table(c).name) is flagged
    assert (NI in X._html_table(c, case)) is flagged
    assert (NI in D.caption(c, 1, False)) is flagged
    svg = D.render(c, "svg", title=case).decode("utf-8", "replace")
    assert (NI in svg) is flagged
    assert (NI in header_html(c)) is flagged
    v = views(res, None, None)
    assert (NI in v["complete"].text) is flagged
    if flagged:
        assert "post-check passed · admissibility NOT INTERPRETABLE" in header_html(c) or \
            "post-check FAILED · admissibility NOT INTERPRETABLE" in header_html(c)


@pytest.mark.r
def test_INTEG_B06_publication_bundle_is_labelled(fits, tmp_path):
    """The bundle of a not-interpretable CURRENT fit: results_table.csv / html, block CSVs, narrative, explanations
    and the manifest all carry the verdict."""
    import json

    from statexplore.analysis.sem import state as S
    from statexplore.core.project import Project
    from statexplore.export.sem_export import MANIFEST, export_publication

    ds = import_file(FIX / "inputs" / "continuous.csv")
    res = fits["r_gt_1"]
    proj = Project(ds)
    slot = S.SemSlot(parse(CFA + "A ~~ 1.2*B", SemOptions(scaling="unit_variance")))
    proj.sem.add(slot)
    proj.results.append(res)
    assert slot.record_fit(res, ds)
    paths = export_publication(proj, res.id, tmp_path)
    root = Path(paths[0]).parent if Path(paths[0]).is_file() else Path(paths[0])
    while not (root / MANIFEST).exists():
        root = root.parent
    for name in ("results_table.csv", "results_table.html", "narrative.md", "explanation_beginner.md",
                 "explanation_intermediate.md", "explanation_advanced.md"):
        assert NI in (root / name).read_text(encoding="utf-8"), name
    blocks = sorted(root.glob("block_*.csv"))
    assert blocks and all(NI in b.read_text(encoding="utf-8") for b in blocks)
    man = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    assert man["interpretable"] is False and man["not_interpretable_reasons"]
