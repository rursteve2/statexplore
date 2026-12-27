"""W1.08 B-04 missing data: sequential, mutually exclusive sample flow (filters, holdout, variables in analysis order),
per-variable counts, participants vs rows, stored with every ordinary result. Oracle: pandas boolean masks built here."""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.derive import FilterSpec
from statexplore.core.importers import import_file
from statexplore.core.missing import sample_flow
from statexplore.core.schema import Status


def _ds(tmp_path, df):
    p = tmp_path / "m.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("y", "x", "age"):
        if v in df and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _frame():
    rng = np.random.default_rng(101)
    n = 60
    df = pd.DataFrame({"y": rng.normal(0, 1, n), "x": rng.normal(0, 1, n), "age": rng.integers(18, 80, n).astype(float),
                       "g": rng.choice(["a", "b"], n)})
    df.loc[[1, 5, 9, 33], "y"] = np.nan
    df.loc[[5, 7, 40], "x"] = np.nan                # row 5 missing on both: counted once, at y (analysis order)
    df.loc[[2, 7], "age"] = np.nan
    return df


def test_sequential_flow_reconciles_and_matches_masks(tmp_path):
    df = _frame()
    ds = _ds(tmp_path, df)
    ds.add_filter(FilterSpec("age", ">=", 30.0))
    flow = sample_flow(ds, ["y", "x"])
    keep = df.age >= 30                               # missing age fails the filter (which() semantics)
    s = {st["step"]: st for st in flow["steps"]}
    assert s["imported rows"]["remaining"] == 60
    assert list(s)[1].startswith("filter:") and flow["steps"][1]["excluded"] == int((~keep).sum())
    after_y = keep & df.y.notna()
    after_x = after_y & df.x.notna()
    assert s["missing y"]["excluded"] == int((keep & df.y.isna()).sum())
    assert s["missing x"]["excluded"] == int((after_y & df.x.isna()).sum())
    assert flow["analysed_rows"] == int(after_x.sum())
    assert sum(x["excluded"] for x in flow["steps"]) == 60 - flow["analysed_rows"]
    assert flow["row_positions"] == [i + 1 for i in range(60) if after_x.iloc[i]]
    per = {r["variable"]: r["missing_in_filtered_rows"] for r in flow["per_variable"]}
    assert per == {"y": int((keep & df.y.isna()).sum()), "x": int((keep & df.x.isna()).sum())}


def test_every_ordinary_result_carries_its_flow(r_session, tmp_path):
    df = _frame()
    ds = _ds(tmp_path, df)
    res, _ = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x", "age"]}, {})
    assert res.status in (Status.OK, Status.WARNING)
    flow = res.values["sample_flow"]
    cc = df[["y", "x", "age"]].notna().all(axis=1)
    assert flow["analysed_rows"] == res.n_used == int(cc.sum())
    want = hashlib.sha256(",".join(str(i + 1) for i in range(60) if cc.iloc[i]).encode()).hexdigest()
    assert flow["row_positions_sha256"] == want and "row_positions" not in flow   # membership verifiable, not stored


def test_participants_and_rows_are_kept_apart(tmp_path):
    long = pd.DataFrame({"id": np.repeat(np.arange(10), 3), "cond": np.tile(["a", "b", "c"], 10),
                         "y": np.arange(30, dtype=float)})
    long.loc[[4, 5], "y"] = np.nan                        # participant 1 loses two rows, keeps one
    long.loc[[27, 28, 29], "y"] = np.nan                  # participant 9 loses all three rows
    ds = _ds(tmp_path, long)
    flow = sample_flow(ds, ["id", "cond", "y"], id_var="id")
    assert flow["steps"][0]["participants"] == 10 and flow["analysed_rows"] == 25 and flow["analysed_participants"] == 9


def test_code_dialog_highlights_and_saves_the_shown_view(qtbot, tmp_path):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from statexplore.gui.pages.eda import CodeDialog

    script = 'x <- c(1, 2)  # numbers\nstats::t.test(x, mu = 0.5)\nif (TRUE) print("ok")\n'
    dlg = CodeDialog(None, None, title="t", script=script, educational="# simple\nmean(x)\n")
    qtbot.addWidget(dlg)
    block = dlg.text.document().firstBlock()
    qtbot.waitUntil(lambda: bool(block.layout().formats()), timeout=3000)  # applied on the next event-loop pass
    kinds = {f.format.foreground().color().name() for f in block.layout().formats()}
    assert {"#6b6b6b", "#b35c00"} <= kinds                                 # the comment and the numbers (v1.8.0 successor: comment grey, contrast)
    dlg._save_r(str(tmp_path / "a"))
    assert (tmp_path / "a.R").read_text(encoding="utf-8") == script
    dlg.mode.setCurrentIndex(1)
    dlg._save_r(str(tmp_path / "b.R"))
    assert (tmp_path / "b.R").read_text(encoding="utf-8") == "# simple\nmean(x)\n"


def test_result_view_states_the_sample_flow(r_session, tmp_path):
    from statexplore.gui.result_view import sample_flow_text

    df = _frame()
    ds = _ds(tmp_path, df)
    res, _ = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
    text = sample_flow_text(res)
    n_y = int(df.y.isna().sum())
    n_x = int((df.y.notna() & df.x.isna()).sum())
    assert text.startswith("60 rows imported") and f"missing y: −{n_y}" in text and f"missing x: −{n_x}" in text
    assert text.split("→")[-1].strip().startswith(f"{res.n_used} analysed")
    res.values["sample_flow"]["analysed_rows"] += 1          # a flow that does not describe n used is not shown
    assert sample_flow_text(res) == ""


def test_analysis_search_filters_the_tree(qtbot):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)

    def shown():
        out = []
        for i in range(page.tree.topLevelItemCount()):
            fam = page.tree.topLevelItem(i)
            out += [fam.child(j).data(0, Qt.UserRole) for j in range(fam.childCount())
                    if not fam.isHidden() and not fam.child(j).isHidden()]
        return set(out)

    everything = shown()
    page.analysis_search.setText("count")
    assert {"glm_poisson", "glm_nb2", "glm_quasipoisson"} <= shown() and "t_welch" not in shown()
    page.analysis_search.setText("mann whitney")
    assert shown() == {"mann_whitney"}
    page.analysis_search.setText("")
    assert shown() == everything


def test_highlighter_reads_strings_before_comments(qtbot):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from statexplore.gui.pages.eda import CodeDialog

    script = 'x <- "a # not a comment \\" still string"  # real comment\n'
    dlg = CodeDialog(None, None, title="t", script=script, educational=script)
    qtbot.addWidget(dlg)
    block = dlg.text.document().firstBlock()
    qtbot.waitUntil(lambda: bool(block.layout().formats()), timeout=3000)
    fmts = {(r.start, r.length): r.format.foreground().color().name() for r in block.layout().formats()}
    s_end = script.index('"  #') + 1
    assert fmts.get((script.index('"a'), s_end - script.index('"a'))) == "#2e7d32"       # the whole string, escapes included
    c0 = script.index("# real")
    assert fmts.get((c0, len(script.rstrip("\n")) - c0)) == "#6b6b6b"                     # only the real comment


def test_save_as_r_reports_write_errors(qtbot, tmp_path):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from statexplore.gui.pages.eda import CodeDialog

    dlg = CodeDialog(None, None, title="t", script="x <- 1\n", educational="x <- 1\n", single_view="Design script")
    qtbot.addWidget(dlg)
    assert dlg.mode.count() == 1 and "self-checking" not in dlg.mode.itemText(0)
    dlg._save_r(str(tmp_path / "missing_dir" / "a.R"))
    assert dlg.copy_note.text().startswith("Not saved")


def test_aud4b_16_pairwise_analyses_show_no_sample_line(r_session, tmp_path):
    from statexplore.gui.result_view import sample_flow_text

    df = _frame()
    ds = _ds(tmp_path, df)
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_matrix"], {"variables": ["y", "x", "age"]}, {})
    assert res.values["sample_flow"]["applies"] is False and sample_flow_text(res) == ""


def test_aud4b_19_search_matches_word_prefixes(qtbot):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    page.analysis_search.setText("sign")
    shown = {page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())
             if not page.tree.topLevelItem(i).isHidden() and not page.tree.topLevelItem(i).child(j).isHidden()}
    assert "sign_one_sample" in shown and "glm_poisson" not in shown            # "design" no longer matches "sign"
    page.analysis_search.setText("power")
    assert "Research Design" in page.analysis_search.toolTip()
