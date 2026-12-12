"""Alpha.6 workstream D: ANOVA group-level reporting (EXT-A5-04) and the reporting refinements of the alpha.5
consolidated directive section 2 (readable effect table, primary results first, linear-regression summary).

Oracles are computed here from the input rows (pandas / SciPy), never copied from application output; displayed text is
compared through the display rule (reporting.fmt_number).
"""
from __future__ import annotations

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import reporting as rep  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402

ONEWAY_FROZEN = ["ANOVA table", "Estimated marginal means: g", "Pairwise comparisons: g",
                 "Levene's test (median-centred, across cells)"]


def _load(tmp_path, df, name="d.csv", measures=None):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if v.startswith(("y", "x", "c")) and v != "code" and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    for v, m in (measures or {}).items():
        ds.set_variable_field(v, "measure", m)
    return ds


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _oracle(y: np.ndarray, conf: float) -> dict:
    n = len(y)
    m, sd = float(np.mean(y)), float(np.std(y, ddof=1))
    se = sd / math.sqrt(n)
    h = st.t.ppf(1 - (1 - conf) / 2, n - 1) * se
    return {"n": n, "mean": m, "sd": sd, "se": se, "ci_low": m - h, "ci_high": m + h}


def _check_rows(table, expected: dict, label_cols=("group",)):
    c = table.columns
    got = {tuple(str(r[c.index(k)]) for k in label_cols): dict(zip(c, r)) for r in table.rows}
    assert set(got) == set(expected), (sorted(got), sorted(expected))
    for key, e in expected.items():
        g = got[key]
        assert g["n"] == e["n"]
        for k in ("mean", "sd", "se", "ci_low", "ci_high"):
            assert g[k] == pytest.approx(e[k], rel=1e-10, abs=1e-12), (key, k)


# ============================================================================================ EXT-A5-04

@pytest.mark.r
@pytest.mark.parametrize("scenario", ["balanced", "unequal", "missing_and_unused"])
def test_ext_a5_04_oneway_group_descriptives_from_the_analysed_rows(r_session, tmp_path, scenario):
    from statexplore.analysis.effect_table import group_tables

    rng = np.random.default_rng({"balanced": 1, "unequal": 2, "missing_and_unused": 3}[scenario])
    sizes = {"balanced": (30, 30, 30), "unequal": (12, 31, 47), "missing_and_unused": (20, 25, 18)}[scenario]
    g = np.repeat(["a", "b", "c"], sizes)
    y = (rng.normal(0, 1, len(g)) + np.select([g == "b", g == "c"], [0.5, 1.2], 0)).round(5)
    df = pd.DataFrame({"y": y, "g": g})
    if scenario == "missing_and_unused":
        df.loc[[0, 5, 30], "y"] = np.nan                 # missing outcome (groups a, a, b)
        df.loc[[50], "g"] = np.nan                        # missing group
        df = pd.concat([df, pd.DataFrame({"y": [np.nan, np.nan], "g": ["d", "d"]})], ignore_index=True)  # no analysed row
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_oneway", {"conf": 0.9}, dependent="y", factors="g")
    assert [t.name for t in res.tables] == ONEWAY_FROZEN                    # ATA-003 / ATA-113 inventory unchanged
    cc = df.dropna()
    assert res.n_used == len(cc)
    (gt,) = group_tables(res)
    assert gt.name == "Group descriptives (observed): g"
    _check_rows(gt, {(k,): _oracle(cc.y[cc.g == k].to_numpy(), 0.9) for k in sorted(cc.g.unique())})
    assert sum(r[gt.columns.index("n")] for r in gt.rows) == res.n_used
    assert "Observed (raw)" in gt.notes and "90% t interval" in gt.notes and "Estimated marginal means" in gt.notes
    if scenario == "missing_and_unused":
        assert "Levels without analysed rows (not shown): d." in gt.notes
    if scenario == "balanced":
        assert [r[gt.columns.index("n")] for r in gt.rows] == [30, 30, 30]   # actual counts (here equal to n / k)


@pytest.mark.r
def test_ext_a5_04_codes_sharing_a_label_stay_separate_groups(r_session, tmp_path):
    from statexplore.analysis.effect_table import group_tables

    df = pd.DataFrame({"code": [1] * 6 + [2] * 9 + [3] * 7,
                       "y": np.r_[np.arange(6) * 0.5, 10 + np.arange(9) * 0.25, 5 + np.arange(7) * 0.3]})
    ds = _load(tmp_path, df, measures={"code": "nominal"})
    ds.var("code").value_labels = {1: "Same", 2: "Same", 3: "Other"}
    res = _run(r_session, ds, "anova_oneway", dependent="y", factors="code")
    (gt,) = group_tables(res)
    c = gt.columns
    rows = {r[c.index("group")]: r for r in gt.rows}
    assert len(rows) == 3                                                    # never pooled under one label
    by_n = sorted((r[c.index("n")], round(r[c.index("mean")], 10)) for r in gt.rows)
    want = sorted((int((df.code == k).sum()), round(df.y[df.code == k].mean(), 10)) for k in (1, 2, 3))
    assert by_n == want


@pytest.mark.r
def test_ext_a5_04_factorial_marginal_and_cell_descriptives_unbalanced(r_session, tmp_path):
    from statexplore.analysis.effect_table import group_tables

    rng = np.random.default_rng(7)
    a = np.repeat(["p", "q"], [26, 19])
    b = np.r_[rng.choice(["u", "v", "w"], 26), rng.choice(["u", "v", "w"], 19)]
    df = pd.DataFrame({"y": rng.normal(0, 1, 45).round(5), "A": a, "B": b})
    df.loc[[3, 40], "y"] = np.nan
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_factorial", {"ss_type": "2"}, dependent="y", factors=["A", "B"])
    assert [t.name for t in res.tables] == [                                 # ATA-102 inventory unchanged
        "ANOVA table", "Estimated marginal means: A", "Pairwise comparisons: A", "Estimated marginal means: B",
        "Pairwise comparisons: B", "Estimated marginal means: all cells", "Levene's test (median-centred, across cells)",
        "Assumption assessment"]
    cc = df.dropna()
    ga, gb, cells = group_tables(res)
    assert (ga.name, gb.name, cells.name) == ("Group descriptives (observed): A", "Group descriptives (observed): B",
                                              "Group descriptives (observed): all cells")
    _check_rows(ga, {(k,): _oracle(cc.y[cc.A == k].to_numpy(), 0.95) for k in cc.A.unique()})
    _check_rows(gb, {(k,): _oracle(cc.y[cc.B == k].to_numpy(), 0.95) for k in cc.B.unique()})
    assert cells.columns[:2] == ["A", "B"]
    _check_rows(cells, {(i, j): _oracle(cc.y[(cc.A == i) & (cc.B == j)].to_numpy(), 0.95)
                        for i, j in cc.groupby(["A", "B"]).size().index}, label_cols=("A", "B"))
    assert "differ from the equally weighted marginal means" in cells.notes


@pytest.mark.r
def test_ext_a5_04_welch_anova_descriptives_add_se_and_interval(r_session, tmp_path):
    rng = np.random.default_rng(9)
    g = np.repeat(["a", "b", "c"], [8, 15, 11])
    df = pd.DataFrame({"y": (rng.normal(0, 1, 34) * np.select([g == "a", g == "b"], [0.5, 3], 1)).round(5), "g": g})
    res = _run(r_session, _load(tmp_path, df), "anova_welch", {"conf": 0.9}, dependent="y", factor="g")
    assert [t.name for t in res.tables] == ["Welch one-way ANOVA", "Effect size", "Group descriptives",
                                            "Pairwise Welch t-tests"]           # ATA-101 inventory unchanged
    t = next(t for t in res.tables if t.name == "Group descriptives")
    assert t.columns[:4] == ["group", "n", "mean", "sd"]                      # frozen columns first, unchanged
    _check_rows(t, {(k,): _oracle(df.y[df.g == k].to_numpy(), 0.9) for k in "abc"})
    assert "own SD" in t.notes and "90%" in t.notes


@pytest.mark.r
def test_ext_a5_04_ancova_raw_descriptives_are_labelled_unadjusted(r_session, tmp_path):
    from statexplore.analysis.effect_table import group_tables

    rng = np.random.default_rng(12)
    g = np.repeat(["a", "b"], [14, 20])
    df = pd.DataFrame({"y": rng.normal(0, 1, 34).round(5), "g": g, "cv": rng.normal(0, 1, 34).round(5)})
    res = _run(r_session, _load(tmp_path, df), "ancova", dependent="y", factors="g", covariates="cv")
    (gt,) = group_tables(res)
    _check_rows(gt, {(k,): _oracle(df.y[df.g == k].to_numpy(), 0.95) for k in "ab"})
    assert "NOT adjusted for the covariates" in gt.notes


@pytest.mark.r
def test_ext_a5_04_display_export_clipboard_and_report_agree(r_session, tmp_path, qtbot):
    import docx
    import openpyxl
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.effect_table import group_tables
    from statexplore.analysis.interpret import tables_tsv
    from statexplore.ata_gui import displayed_tables
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.gui.result_view import build_html

    rng = np.random.default_rng(90)
    g = np.repeat(["a", "b", "c"], 30)                                       # the reported balanced n = 90 example
    df = pd.DataFrame({"y": (rng.normal(0, 1, 90) + (g == "c")).round(5), "g": g})
    res = _run(r_session, _load(tmp_path, df), "anova_oneway", dependent="y", factors="g")
    (gt,) = group_tables(res)
    c = gt.columns
    # displayed: the frozen tables keep their headings; the group block is an unheaded table BEFORE them
    doc = QTextDocument()
    html_ = build_html(doc, res, {})
    doc.setHtml(html_)
    shown = displayed_tables(doc)
    assert [t["title"] for t in shown if t["title"] is not None] == ONEWAY_FROZEN
    assert html_.index("Group descriptives (observed): g") < html_.index("<h3>ANOVA table")
    grp = next(t for t in shown if t["title"] is None and t["rows"][0][:3] == ["group", "n", "mean"])
    for row, disp in zip(gt.rows, grp["rows"][1:]):
        assert disp[0] == row[0] and disp[1] == str(row[c.index("n")])
        assert disp[2] == rep.fmt_number(row[c.index("mean")]) and disp[3] == rep.fmt_number(row[c.index("sd")])
    # exported: its own xlsx sheet (full precision) and docx section
    write_xlsx([res], tmp_path / "r.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "r.xlsx")
    ws = wb[next(n for n in wb.sheetnames if n.endswith("groups"))]
    cells = [[x.value for x in r] for r in ws.iter_rows()]
    assert cells[0] == c and [r[:2] for r in cells[1:]] == [[r[0], r[1]] for r in gt.rows]
    assert [r[c.index("sd")] for r in cells[1:]] == pytest.approx([r[c.index("sd")] for r in gt.rows], rel=1e-14)
    write_docx([res], {}, tmp_path / "r.docx", include_code=False)
    d = docx.Document(str(tmp_path / "r.docx"))
    assert any(p.text == gt.name for p in d.paragraphs)
    # clipboard (Copy tables): the block with full-precision numbers
    tsv = tables_tsv(res)
    assert gt.name in tsv and repr(gt.rows[0][c.index("mean")]) in tsv
    # report: actual group n, mean and SD in key facts and results, every level and style
    for level in rep.LEVELS:
        for style in rep.STYLES:
            r = rep.render(res, level, style)
            want = "; ".join(f"{row[0]}: n = 30, mean = {rep.fmt_number(row[c.index('mean')])}, "
                             f"SD = {rep.fmt_number(row[c.index('sd')])}" for row in gt.rows)
            assert want in r.sections["Key facts (from this result)"]
            assert want in r.sections["Results"]


def test_ext_a5_04_malformed_group_block_is_skipped_not_repaired():
    from statexplore.analysis.effect_table import group_html, group_tables

    r = AnalysisResult(kind="anova_oneway", title="t", engine=EngineInfo("R", "4"), script="", inputs={})
    r.values["supplement"] = {"group_descriptives": [
        {"name": "Group descriptives (observed): g", "columns": ["group", "n"], "data": {"group": ["a", "b"], "n": [3]}},
        {"name": "x", "columns": ["group"], "data": "bad"}]}
    assert group_tables(r) == [] and group_html(r) == ""
    r.values = {}                                          # historical results: no block, nothing invented
    assert group_tables(r) == [] and rep.group_desc_lines(r) == []


# ============================================================================================ reporting refinements

@pytest.mark.r
def test_reporting_effect_table_moves_long_texts_to_notes_and_keeps_them_in_export(r_session, tmp_path, qtbot):
    import openpyxl
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.effect_table import TITLE, effect_rows
    from statexplore.ata_gui import displayed_tables
    from statexplore.export.exporters import write_xlsx
    from statexplore.gui.result_view import build_html

    rng = np.random.default_rng(5)
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 15), "y": rng.normal(0, 1, 45).round(5)})
    res = _run(r_session, _load(tmp_path, df), "anova_oneway", dependent="y", factors="g")
    rows = effect_rows(res)
    doc = QTextDocument()
    doc.setHtml(build_html(doc, res, {}))
    eff = next(t for t in displayed_tables(doc) if t["title"] is None and t["rows"][0][0] == "effect")
    head = eff["rows"][0]
    assert "definition" not in head and "reason" not in head and "ci_method" not in head and "note" in head
    text = doc.toPlainText()
    assert TITLE in text
    for r in rows:                                        # every long text is still on the page, word for word
        for k in ("definition", "reason"):
            if r[k]:
                assert r[k] in text.replace(" ", "\n").replace("\n", " ")
        disp = next(x for x in eff["rows"][1:] if x[0] == r["effect"])
        if r["reason"] or r["definition"]:
            assert disp[head.index("note")].startswith("[")
    write_xlsx([res], tmp_path / "r.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "r.xlsx")
    ws = wb[next(n for n in wb.sheetnames if n.endswith("effect sizes"))]
    hdr = [x.value for x in next(ws.iter_rows())]
    assert {"definition", "ci_method", "reason"} <= set(hdr)    # the export keeps the full columns


def _lm_result(kind="lm", terms=(("x1", 0.8, 0.5, 1.1, 0.001), ("x2", -0.3, -0.6, -0.05, 0.02),
                                 ("x3", 0.1, -0.2, 0.4, 0.5)), fit=True):
    r = AnalysisResult(kind=kind, title="Linear regression", engine=EngineInfo("R", "4"), script="",
                       inputs={"options": {"conf": 0.9}})
    r.tables.append(Table("Coefficients", ["term", "estimate", "se", "t", "p", "ci_low", "ci_high"],
                          [["(Intercept)", 1.0, 0.1, 10.0, 1e-9, 0.8, 1.2]]
                          + [[t, b, 0.1, b / 0.1, p, lo, hi] for t, b, lo, hi, p in terms]))
    if fit:
        r.tables.append(Table("Model fit", ["n", "R2", "adj_R2", "F", "df1", "df2", "p", "sigma"],
                              [[60, 0.41, 0.378, 12.9, 3, 56, 1.6e-6, 0.9]]))
    r.status = Status.OK
    return r


def test_reporting_linear_regression_summary_is_overall_model_and_every_predictor():
    from statexplore.analysis.interpret import brief

    text = brief(_lm_result())
    assert "smallest p-value" not in text and "Strongest" not in text
    assert "Overall model: R² = 0.410 (adjusted R² = 0.378); overall F(3, 56) = 12.900" in text and "n = 60" in text
    i1, i2, i3 = text.index("x1: 0.800"), text.index("x2: -0.300"), text.index("x3: 0.100")
    assert i1 < i2 < i3                                    # model order, not ranked by p
    assert "x1: 0.800 (90% CI 0.500 to 1.100; positive, the interval excludes 0)" in text
    assert "x2: -0.300 (90% CI -0.600 to -0.050; negative, the interval excludes 0)" in text
    assert "x3: 0.100 (90% CI -0.200 to 0.400; direction not established, the interval includes 0)" in text
    assert "not causal effects" in text and "not evidence of no effect" in text
    # many terms: the first six in model order, the rest pointed to; an interaction makes them conditional
    many = [(f"z{i}", 0.1 * i, 0.05 * i, 0.2 * i, 0.01) for i in range(1, 9)] + [("z1:z2", 0.2, -0.1, 0.5, 0.3)]
    t2 = brief(_lm_result(terms=many))
    assert "z6:" in t2 and "z7:" not in t2 and "3 further term(s)" in t2 and "conditional effects" in t2
    # without a Model fit table (older layouts) the previous sentence is kept
    assert "Tested term" in brief(_lm_result(terms=(("x1", 0.8, 0.5, 1.1, 0.001),), fit=False))


def test_reporting_key_facts_state_the_overall_model_test():
    r = _lm_result()
    facts = rep.render(r, "intermediate", "apa").sections["Key facts (from this result)"]
    assert "Overall model test (Model fit): F(3, 56) = 12.900, p < .001" in facts or \
        f"Overall model test (Model fit): F(3, 56) = 12.900, {rep.fmt_p_text(1.6e-6)}" in facts


@pytest.mark.r
def test_reporting_linear_regression_native_summary_matches_the_tables(r_session, tmp_path):
    rng = np.random.default_rng(31)
    n = 80
    df = pd.DataFrame({"x1": rng.normal(size=n).round(5), "x2": rng.normal(size=n).round(5)})
    df["y"] = (0.6 * df.x1 - 0.4 * df.x2 + rng.normal(size=n)).round(5)
    res = _run(r_session, _load(tmp_path, df), "lm", dependent="y", predictors=["x1", "x2"])
    text = res.values["interpretation"]
    co = next(t for t in res.tables if t.name == "Coefficients")
    mf = dict(zip(*(lambda t: (t.columns, t.rows[0]))(next(t for t in res.tables if t.name == "Model fit"))))
    from statexplore.core import numfmt

    with numfmt.v14_profile():          # A11 (v1.5): the STORED interpretation keeps the v1.4 number text
        assert f"R² = {rep.fmt_number(mf['R2'])}" in text
        c = co.columns
        for row in co.rows[1:]:
            assert f"{row[0]}: {rep.fmt_number(row[c.index('estimate')])} (95% CI {rep.fmt_number(row[c.index('ci_low')])}" in text
    assert text.index("x1:") < text.index("x2:")
