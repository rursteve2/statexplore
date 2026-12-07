"""Alpha.5 corrective release, workstream A (integrity): regression tests per external finding ID.

Each test is named after its ID. Red on 4a7ef82 (alpha.4) unless its docstring says otherwise.
"""
from __future__ import annotations

import csv
import io
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _res(tables, kind="x", **kw):
    return AnalysisResult(kind=kind, title=kw.pop("title", "x"), engine=EngineInfo("R", "x"), script="",
                          inputs=kw.pop("inputs", {}), tables=tables, status=Status.OK, **kw)


# ---- EXT-A3-02 / OWNER-DQ-01: spreadsheet-safe clipboard tables and presentation CSV -----------------------------------
_EVIL = Table("Group descriptives", ["group", "n", "mean"],
              [["a\tb", 3, -1.5], ["x\n=HYPERLINK(\"http://e\")", 4, 2.25], ["c\r@SUM(A1)", 5, -0.0],
               [" =1+1", -7, 1e-300], ["-1", 2, float("nan")], ["ok", 1, float("-inf")]],
              row_names=["r1", "r2\tq", "r3", "r4", "r5", "r6"], notes="note line 1\n=note line 2")


def _cells_formula(cells):
    return [c for c in cells if c.lstrip(" \t\r\n").startswith(("=", "@", "+", "-"))
            and c.lstrip(" \t\r\n")[:2] not in ("-1", "-7", "-0", "-1.")]


def test_ext_a3_02_shared_cell_writer_numbers_exact_text_protected():
    from statexplore.export.safe_text import cell_text, tsv_text

    assert cell_text(-1.5) == "-1.5" and cell_text(-7) == "-7" and cell_text(np.float64(-0.1)) == "-0.1"
    assert cell_text(1e-300) == "1e-300" and float(cell_text(0.1 + 0.2)) == 0.1 + 0.2       # round-trips exactly
    assert cell_text(np.int64(-3)) == "-3" and cell_text(None) == "" and cell_text(float("nan")) == ""
    assert cell_text(pd.NA) == "" and cell_text(True) == "True"
    assert cell_text(float("-inf")) == "'-inf"                     # text in a spreadsheet: protected, not a formula
    assert cell_text("-1") == "-1" and cell_text("+2.5") == "+2.5"   # numeric labels untouched (AUD14-03)
    assert cell_text("=1+1") == "'=1+1" and cell_text(" =1+1") == "' =1+1" and cell_text("\n@x") == "'\n@x"
    assert cell_text("a\tb\r\nc", flatten=True) == "a b c"
    assert cell_text("\n=cmd", flatten=True) == "' =cmd"
    text = tsv_text([["h1", "h2"], ["a\tb", "x\n=y"], [-1.5, 2]])
    assert text.split("\n") == ["h1\th2", "a b\tx =y", "-1.5\t2"]


def test_ext_a3_02_tables_tsv_keeps_cell_boundaries(qtbot):
    from statexplore.analysis.interpret import tables_tsv

    tsv = tables_tsv(_res([_EVIL]))
    lines = tsv.split("\n")
    # name, header, 6 rows, note, blank separator = 10 lines; every data line has exactly 4 cells
    assert len(lines) == 10, lines
    body = lines[2:8]
    assert all(len(ln.split("\t")) == 4 for ln in body), body
    cells = [c for ln in lines for c in ln.split("\t")]
    assert not _cells_formula(cells), _cells_formula(cells)
    assert body[0].split("\t")[1:] == ["a b", "3", "-1.5"]
    assert body[3].split("\t")[1:] == ["' =1+1", "-7", "1e-300"]
    assert body[4].split("\t")[1:] == ["-1", "2", ""]
    assert _EVIL.rows[1][0] == "x\n=HYPERLINK(\"http://e\")"               # stored value unchanged


def test_ext_a3_02_result_tables_dialog_copy_and_csv(qtbot):
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.widgets.result_actions import ResultTablesDialog, table_csv

    dlg = ResultTablesDialog(_res([_EVIL]))
    qtbot.addWidget(dlg)
    dlg.copy()
    lines = QApplication.clipboard().text().split("\n")
    assert len(lines) == 7 and all(len(ln.split("\t")) == 4 for ln in lines), lines
    assert not _cells_formula([c for ln in lines for c in ln.split("\t")])
    recs = list(csv.reader(io.StringIO(table_csv(_EVIL))))
    assert len(recs) == 7 and all(len(r) == 4 for r in recs)
    assert not _cells_formula([c for r in recs for c in r])
    assert recs[1][1] == "a\tb" and recs[4][1:] == ["' =1+1", "-7", "1e-300"]   # CSV quoting keeps the text exact


def test_ext_a3_02_plot_panel_csv_and_frame_csv():
    from statexplore.export.safe_text import frame_csv

    df = pd.DataFrame({"model": ["y ~ x", "-x + y", "@a"], "p": [0.5, -1.25, np.nan], "k": [1, -2, 3]})
    recs = list(csv.reader(io.StringIO(frame_csv(df))))
    assert recs == [["model", "p", "k"], ["y ~ x", "0.5", "1"], ["'-x + y", "-1.25", "-2"], ["'@a", "", "3"]]


def test_ext_a3_02_plot_panel_csv_lone_cr_stays_in_cell(qtbot):
    from statexplore.analysis import plots as std
    from statexplore.gui.widgets.plot_view import PlotsDialog

    r = _res([], kind="anova_welch", n_used=4)
    r.values["plot_data"] = {"schema": std.SCHEMA, "status": "ok", "kind": "cells", "analysis": "anova_welch", "n": 4,
                             "conf": 0.95, "factors": ["v002"], "factor_names": ["g"], "levels": [["a\r=1+1", "-1"]],
                             "mean": [1.0, -2.0], "lo": [0.5, -2.5], "hi": [1.5, -1.5], "df": [1.0, 1.0],
                             "raw_n": [2.0, 2.0], "raw_mean": [1.0, -2.0], "interval": "per-group t interval"}
    dlg = PlotsDialog(r)
    qtbot.addWidget(dlg)
    text = dlg.panel_csv()
    recs = list(csv.reader(io.StringIO(text, newline="")))
    assert len(recs) == 3 and len({len(x) for x in recs}) == 1, recs
    assert "a\r=1+1" in recs[1] and "-2.0" in recs[2] and "-1" in recs[2]
    assert "\r" not in text.replace('"a\r=1+1"', "")                     # the CR only inside its quoted cell


# ---- EXT-A4-14: failed / cancelled exports leave no sensitive staging files and no false bundle -------------------------
def _snapshot(folder):
    return sorted((p.relative_to(folder).as_posix(), p.read_bytes() if p.is_file() else None)
                  for p in folder.rglob("*"))


def _parent_with_old_bundle(tmp_path):
    parent = tmp_path / "out"
    old = parent / "statexplore_export_20200101-000000"
    old.mkdir(parents=True)
    (old / "bundle_inventory.json").write_bytes(b"{}")
    (old / "analysis_data.csv").write_bytes(b"id\n1\n")
    (parent / "notes.txt").write_bytes(b"mine")
    return parent


def test_ext_a4_14_read_only_staging_file_is_removed_on_failure(tmp_path):
    import stat

    from statexplore.export.bundle import export_transaction

    parent = _parent_with_old_bundle(tmp_path)
    before = _snapshot(parent)
    with pytest.raises(RuntimeError, match="boom"):
        with export_transaction(parent, "statexplore_export", True) as tx:
            p = tx.write_text("analysis_data.csv", "id,score\n1,secret\n", "data")
            os.chmod(p, stat.S_IREAD)                 # read-only (Windows refuses to delete it with plain rmtree)
            raise RuntimeError("boom")
    assert _snapshot(parent) == before                 # stage gone, nothing else touched, no new bundle folder


def test_ext_a4_14_cancelled_export_removes_stage_and_scratch(tmp_path):
    from statexplore.export.bundle import export_transaction

    parent = _parent_with_old_bundle(tmp_path)
    before = _snapshot(parent)
    seen = {}
    with pytest.raises(KeyboardInterrupt):
        with export_transaction(parent, "statexplore_export", False) as tx:
            tx.write_text("analysis.R", "x <- 1\n", "script")
            seen["scratch"] = tx.scratch()
            (seen["scratch"] / "analysis_data.csv").write_text("secret")
            raise KeyboardInterrupt                    # user cancellation
    assert _snapshot(parent) == before and not seen["scratch"].exists()


def test_ext_a4_14_unremovable_staging_file_is_reported_not_ignored(tmp_path):
    from statexplore.export.bundle import CleanupError, export_transaction, remove_tree

    if os.name != "nt":
        pytest.skip("an open file blocks deletion only on Windows")
    parent = _parent_with_old_bundle(tmp_path)
    fh = None
    try:
        with pytest.raises(CleanupError, match="could not be removed") as ei:
            with export_transaction(parent, "statexplore_export", True) as tx:
                p = tx.write_text("analysis_data.csv", "id\n1\n", "data")
                fh = open(p, "rb")                     # a process still holds the file
                raise RuntimeError("boom")
        assert "analysis_data.csv" in str(ei.value) and isinstance(ei.value.__cause__, RuntimeError)
    finally:
        if fh is not None:
            fh.close()
    for stage in parent.glob(".statexplore_export.incomplete-*"):
        assert remove_tree(stage) == []
    assert sorted(p.name for p in parent.iterdir()) == ["notes.txt", "statexplore_export_20200101-000000"]


def test_ext_a4_14_shared_staged_folder_helper(tmp_path):
    from statexplore.export.bundle import staged_folder

    parent = _parent_with_old_bundle(tmp_path)
    before = _snapshot(parent)
    with pytest.raises(ValueError):
        with staged_folder(parent, "figure") as sf:
            (sf.stage / "plot_data.csv").write_text("x\n1\n")
            (sf.stage / ".render").mkdir()
            raise ValueError("renderer failed")
    assert _snapshot(parent) == before
    with pytest.raises(KeyboardInterrupt):
        with staged_folder(parent, "figure") as sf:
            (sf.stage / "figure.png").write_bytes(b"x")
            raise KeyboardInterrupt
    assert _snapshot(parent) == before
    with staged_folder(parent, "../escape/fig") as sf:
        (sf.stage / "figure.png").write_bytes(b"png")
    assert sf.final.parent == parent and sf.final.name.startswith("_escape_fig_")
    assert sf.final.parent == parent and (sf.final / "figure.png").read_bytes() == b"png"
    assert [p for p in parent.iterdir() if ".incomplete-" in p.name] == []


def test_ext_a4_14_portable_bundle_failure_after_data_written(tmp_path, monkeypatch):
    from statexplore.core.importers import import_file
    from statexplore.export import exporters as ex

    src = tmp_path / "d.csv"
    src.write_bytes(b"id,score\n1,10\n2,20\n3,30\n")
    ds = import_file(src)
    parent = _parent_with_old_bundle(tmp_path)
    before = _snapshot(parent)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(ex, "required_packages", boom)
    with pytest.raises(OSError, match="disk full"):
        ex.write_portable("x <- 1\n", parent, ds, name="analysis", include_data=True)
    assert _snapshot(parent) == before


# ---- EXT-A4-15: malformed worker messages -> controlled protocol failure, cleanup, recovery, no stale result -------------
_FAKE_WORKER = r'''
import json, sys
P = "@@SX@@ "
def send(x, end="\n"):
    sys.stdout.write(P + (x if isinstance(x, str) else json.dumps(x)) + end); sys.stdout.flush()
send({"id": "ready", "ok": True, "result": {"r_version": "fake"}})
for line in sys.stdin:
    req = json.loads(line)
    rid, mode = req["id"], (req.get("args") or {}).get("script", "")
    if req["cmd"] == "shutdown":
        send({"id": rid, "ok": True, "result": "bye"}); break
    if mode == "GARBLED":
        send('{"id": "' + rid + '", "ok": tru')
    elif mode == "NONOBJ":
        send("[1, 2]")
    elif mode == "BADSHAPE":
        send({"id": rid, "ok": "yes", "result": 1})
    elif mode == "PARTIAL":
        send('{"id": "' + rid + '", "ok": true, "result": "par', end=""); sys.exit(0)
    elif mode == "OVERSIZE":
        send({"id": rid, "ok": True, "result": "x" * 5000})
    elif mode == "FORGE":       # a success for the NEXT sequential id, then this request's own reply
        nxt = str(int(rid.split("-")[0]) + 1)
        send({"id": nxt, "ok": True, "result": "STALE"})
        send({"id": rid, "ok": True, "result": "forge-own"})
    elif mode == "PRE":         # script output without a final newline, then the reply on the same line
        sys.stdout.write("partial output"); send({"id": rid, "ok": True, "result": "pre-ok"})
    elif mode == "INVALIDREQ":
        send({"id": "invalid", "ok": False, "error": "Malformed request"})
    else:
        send({"id": rid, "ok": True, "result": "ok:" + mode, "warnings": [], "elapsed": 0.0})
'''


@pytest.fixture
def fake_worker(tmp_path):
    import sys

    from statexplore.rbridge import worker as W

    if os.name != "nt":
        pytest.skip("Windows launcher fixture")
    (tmp_path / "fake.py").write_text(_FAKE_WORKER, encoding="utf-8")
    bat = tmp_path / "fakeR.bat"
    bat.write_text(f'@echo off\r\n"{sys.executable}" -u "%~dp0fake.py"\r\n', encoding="utf-8")
    w = W.RWorker(rscript=bat, startup_timeout=60)
    yield w
    w.stop()


@pytest.mark.parametrize("mode", ["GARBLED", "NONOBJ", "BADSHAPE", "PARTIAL", "OVERSIZE", "INVALIDREQ"])
def test_ext_a4_15_malformed_message_is_controlled_failure_and_recovers(fake_worker, monkeypatch, mode):
    import time

    from statexplore.rbridge import worker as W

    monkeypatch.setattr(W, "MAX_MESSAGE_CHARS", 1000)
    w = fake_worker
    assert w.run("first").result == "ok:first"
    gen, proc = w.generation, w._proc
    t0 = time.monotonic()
    with pytest.raises(W.RProtocolError if mode != "PARTIAL" else W.REngineError):
        w.run(mode, timeout=20)
    assert time.monotonic() - t0 < 15                       # failed at once, not at the timeout
    assert proc.poll() is not None                          # the worker was stopped (cleanup)
    assert w.run("next").result == "ok:next" and w.generation == gen + 1     # safe recovery, new generation


def test_ext_a4_15_no_stale_or_forged_result_for_a_later_request(fake_worker):
    w = fake_worker
    assert w.run("FORGE").result == "forge-own"
    assert w.run("after").result == "ok:after"              # old: received the forged "STALE" reply
    assert w.run("PRE").result == "pre-ok"                  # a reply after unterminated output is still read


# ---- EXT-A3-06: AIC / BIC deltas only for compatible, recorded identities ---------------------------------------------------
def _ml_fit(aic, bic, response="R1", rows="S1", options=None, exposure=None):
    r = _res([Table("Model fit", ["logLik", "AIC", "BIC"], [[-aic / 2, aic, bic]])], kind="glm_poisson")
    r.values["identity"] = {"rows": "I" + rows, "response": response} if response is not None else {"rows": "I" + rows}
    r.values["sample_flow"] = {"row_positions_sha256": rows}
    r.inputs = {"options": options or {}, "variables": {"exposure": [{"name": exposure, "alias": exposure}]}
                if exposure else {}}
    return r


def _crit(fits, likelihoods=("ml", "ml")):
    from types import SimpleNamespace as NS

    from statexplore.analysis import compare_approaches as ca

    items = [NS(label=f"A{i}", approach=NS(likelihood=lk)) for i, lk in enumerate(likelihoods)]
    t = ca._criteria(NS(group=NS(id="counts")), list(zip(items, fits)))
    return [dict(zip(t.columns, r)) for r in t.rows]


def test_ext_a3_06_shared_rule():
    from statexplore.analysis.ic_compat import signature, why_not_comparable

    a = signature(response="r", rows="s", coding="default", likelihood="ml", offset="none")
    assert why_not_comparable([a, dict(a)]) == ""
    for part, other in (("response", "r2"), ("rows", "s2"), ("coding", '{"event": 1}'), ("offset", "log(e)")):
        assert "differ" in why_not_comparable([a, {**a, part: other}]), part
    for part in ("response", "rows", "coding", "likelihood", "offset"):
        assert "not recorded" in why_not_comparable([a, {**a, part: None}]), part
    assert "quasi" in why_not_comparable([a, {**a, "likelihood": "quasi"}])
    assert "reml" in why_not_comparable([{**a, "likelihood": "reml"}] * 2)
    assert why_not_comparable([{**a, "likelihood": "reml"}] * 2, allow_reml=True) == ""


def test_ext_a3_06_compare_approaches_suppresses_incompatible_deltas():
    ok = _crit([_ml_fit(100.0, 110.0), _ml_fit(103.5, 112.0)])
    assert [r["delta_AIC"] for r in ok] == [0.0, 3.5] and [r["delta_BIC"] for r in ok] == [0.0, 2.0]
    cases = {"response": [_ml_fit(100.0, 110.0), _ml_fit(103.5, 112.0, response="R2")],
             "missing response": [_ml_fit(100.0, 110.0), _ml_fit(103.5, 112.0, response=None)],
             "coding": [_ml_fit(100.0, 110.0, options={"event": 1}), _ml_fit(103.5, 112.0, options={"event": 2})],
             "offset": [_ml_fit(100.0, 110.0, exposure="t"), _ml_fit(103.5, 112.0)],
             "rows": [_ml_fit(100.0, 110.0), _ml_fit(103.5, 112.0, rows="S2")]}
    for what, fits in cases.items():
        rows = _crit(fits)
        assert all(r["delta_AIC"] is None and r["delta_BIC"] is None for r in rows), what
        assert all(r["not_available_reason"] for r in rows), what
    q = _crit([_ml_fit(100.0, 110.0), _ml_fit(103.5, 112.0)], likelihoods=("ml", "quasi"))
    assert q[0]["delta_AIC"] is None and q[0]["not_available_reason"] == "only one likelihood fit"


def test_ext_a3_06_amd_ranking_requires_same_outcome_values():
    from types import SimpleNamespace as NS

    from statexplore.discovery import engine

    run = NS(family="gaussian", settings=NS(participant=None, workflow="predictors"))
    base = {"status": "ok", "n": 50, "loglik": -10.0, "bic": 30.0, "idx": 0, "n_params": 3}
    df = pd.DataFrame([{**base, "aic": 26.0, "idx": 0, "identity": {"rows": "S", "response": "Y1"}},
                       {**base, "aic": 24.0, "idx": 1, "identity": {"rows": "S", "response": "Y1"}}])
    out, _note = engine.model_comparison(df, run)
    assert sorted(out["d_aic"].tolist()) == [0.0, 2.0]
    df.at[1, "identity"] = {"rows": "S", "response": "Y2"}
    out, note = engine.model_comparison(df, run)
    assert out["d_aic"].isna().all() and out["d_bic"].isna().all() and "outcome values" in note
    df.at[1, "identity"] = {"rows": "S"}
    out, note = engine.model_comparison(df, run)
    assert out["d_aic"].isna().all() and "not recorded" in note
    legacy = df.copy()
    legacy["identity"] = [{"rows": "S"}, {"rows": "S"}]                 # historical rows: run-bound outcome, unchanged
    out, _note = engine.model_comparison(legacy, run)
    assert sorted(out["d_aic"].tolist()) == [0.0, 2.0]


# ---- EXT-A3-08: two groups chosen from a larger grouping variable: actual rows, exclusions, identities ------------------
def _three_groups(tmp_path):
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(8)
    g = ["a"] * 12 + ["b"] * 10 + ["c"] * 8
    y = list(rng.normal(0, 1, 30).round(3))
    y[3] = None                                                    # one missing outcome in group a
    p = tmp_path / "g3.csv"
    pd.DataFrame({"y": y, "g": g}).to_csv(p, index=False)
    ds = import_file(p)
    if ds.var("y").measure.value != "continuous":
        ds.set_variable_field("y", "measure", "continuous")
    return ds


def _codes(ds, *labels):
    return [next(c for c in ds.levels("g") if ds.level_label("g", c) == lb) for lb in labels]


def test_ext_a3_08_sample_flow_records_two_group_selection(tmp_path):
    import hashlib

    from statexplore.core.missing import flow_record, sample_flow

    ds = _three_groups(tmp_path)
    a, c = _codes(ds, "a", "c")
    flow = sample_flow(ds, ["y", "g"], groups=("g", [c, a]))
    expect = [i + 1 for i in list(range(0, 3)) + list(range(4, 12)) + list(range(22, 30))]
    assert flow["row_positions"] == expect and flow["analysed_rows"] == 19
    sel = flow["group_selection"]
    assert sel["labels"] == ["c", "a"] and sel["rows_per_group"] == [8, 11]
    assert sel["excluded_rows_other_groups"] == 10 and [e["label"] for e in sel["excluded_groups"]] == ["b"]
    assert flow["steps"][-1]["excluded"] == 10 and "two compared groups" in flow["steps"][-1]["step"]
    rec = flow_record(flow)
    assert rec["row_positions_sha256"] == hashlib.sha256(",".join(map(str, expect)).encode()).hexdigest()
    assert "group_selection" not in sample_flow(ds, ["y", "g"])        # no selection -> unchanged record


@pytest.mark.r
@pytest.mark.parametrize("key,opts", [
    ("mann_whitney", {"group1": "A", "group2": "C"}),
    ("equivalence_tost", {"design": "welch", "first_group": "A", "second_group": "C", "lower": -1.0, "upper": 1.0}),
    ("noninferiority", {"design": "welch", "first_group": "A", "second_group": "C", "margin": -1.0,
                        "direction": "higher_better"}),
])
def test_ext_a3_08_two_group_results_record_analysed_rows(r_session, tmp_path, key, opts):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    ds = _three_groups(tmp_path)
    a, c = _codes(ds, "a", "c")
    o = {k: (a if v == "A" else c if v == "C" else v) for k, v in opts.items()}
    res, _ = run_analysis(r_session, ds, BY_KEY[key], {"dependent": ["y"], "group": ["g"]}, o)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    flow = res.values["sample_flow"]
    assert res.n_used == 19 == flow["analysed_rows"]                    # old: 29 (all three groups' complete cases)
    sel = flow["group_selection"]
    assert sel["labels"] == ["a", "c"] and sel["rows_per_group"] == [11, 8] and sel["excluded_rows_other_groups"] == 10


# ---- EXT-A4-07 (core): exact fit / sample / result binding before Studio, model transfer and export ----------------------
def _bound_result(ds, rid="r1"):
    import hashlib

    from statexplore.core.identity import IDENTITY_SCHEMA, content_id, view_id

    script = "x <- 1\n"
    r = _res([Table("Model fit", ["n", "AIC"], [[3, 10.0]])], kind="lm", n_used=3)
    r.id, r.script = rid, script
    r.values["analysis_provenance"] = {"schema": 1, "identity_schema": IDENTITY_SCHEMA, "content_id": content_id(ds),
                                       "view_id": view_id(ds), "script_sha256": hashlib.sha256(script.encode()).hexdigest()}
    r.values["sample_flow"] = {"row_positions_sha256": "S"}
    r.values["identity"] = {"rows": "IR", "response": "Y", "design": "D", "groups": "G", "n": 3}
    r.values["plot_data"] = {"status": "ok", "n": 3, "binding": {"result_id": rid, "rows": "S"}}
    return r


def _small_ds(tmp_path):
    from statexplore.core.importers import import_file

    p = tmp_path / "s.csv"
    p.write_bytes(b"y,x\n1,2\n2,3\n4,4\n")
    return import_file(p)


def test_ext_a4_07_verifier_accepts_exact_binding_and_rejects_mismatches(tmp_path):
    import copy

    from statexplore.core.binding import BindingError, require_verified, result_binding, verify_result

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    b = result_binding(r)
    good = verify_result(r, binding=b, dataset=ds, origin_identity={"rows": "IR", "response": "Y", "design": "D",
                                                                     "groups": "G", "n": 3})
    assert good.ok, good.problems
    assert len(good.checked) == 6
    # a binding saved for another result / other rows / an older revision
    other = _bound_result(ds, "r2")
    assert verify_result(r, binding=result_binding(other)).status == "mismatch"
    stale = copy.deepcopy(b)
    stale["rows"] = "S-old"
    assert verify_result(r, binding=stale).status == "mismatch"
    # the expected fit differs (another candidate / data revision)
    v = verify_result(r, origin_identity={"rows": "IR", "response": "Y2", "design": "D", "groups": "G"})
    assert v.status == "mismatch" and "response" in v.text()
    # plot data bound to another result or other rows
    r2 = copy.deepcopy(r)
    r2.values["plot_data"]["binding"]["result_id"] = "zz"
    assert verify_result(r2).status == "mismatch"
    r2.values["plot_data"]["binding"] = {"result_id": "r1", "rows": "S2"}
    assert verify_result(r2).status == "mismatch"
    # an edited script
    r3 = copy.deepcopy(r)
    r3.script += "y <- 2\n"
    assert verify_result(r3).status == "mismatch"
    # other data
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "s.csv").write_bytes(b"y,x\n1,2\n2,3\n4,5\n")
    from statexplore.core.importers import import_file

    assert verify_result(r, dataset=import_file(tmp_path / "x" / "s.csv")).status == "mismatch"
    # historical identity schema / no binding fields -> unverifiable, never verified
    h = copy.deepcopy(r)
    h.values["analysis_provenance"]["identity_schema"] = 3
    assert verify_result(h).status == "unverifiable"
    assert verify_result(r, binding={"result_id": "r1"}).status == "unverifiable"
    with pytest.raises(BindingError):
        require_verified(h)


def test_ext_a4_07_export_refuses_a_mismatched_binding(tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.bundle import ExportError
    from statexplore.export.exporters import export

    ds = _small_ds(tmp_path)
    pr = Project(ds)
    r = _bound_result(ds)
    pr.add_result(r)
    out = tmp_path / "ex"
    first = export(pr, [r.id], out, set(), include_history=False)
    assert first
    r.values["plot_data"]["binding"]["rows"] = "other rows"
    before = sorted(p.name for p in out.iterdir())
    with pytest.raises(ExportError, match="MISMATCH"):
        export(pr, [r.id], out, set(), include_history=False)
    assert sorted(p.name for p in out.iterdir()) == before


def test_ext_a4_07_visualize_model_skips_a_stored_analysis_of_another_fit(qtbot, tmp_path):
    from types import SimpleNamespace

    from statexplore.core.project import Project
    from statexplore.gui.pages.discovery import DiscoveryPage
    from statexplore.gui.state import AppState

    ds = _small_ds(tmp_path)
    st = AppState()
    st.set_project(Project(ds))
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    old, new = _bound_result(ds, "a"), _bound_result(ds, "b")
    for r, resp in ((old, "Y"), (new, "Y-changed")):
        r.values["discovery"] = {"run": "r1", "candidate": 3}
        r.values["plot_data"]["kind"] = "model"
        r.values["identity"]["response"] = resp
    st.project.results += [old, new]
    run = SimpleNamespace(id="r1", settings=SimpleNamespace(participant=None))
    from statexplore.analysis import plots as std

    if not std.has_panels(new):
        pytest.skip("synthetic plot data has no panels in this build")
    assert page.stored_full_analysis(run, 3, {"rows": "IR", "response": "Y"}) is old
    assert page.stored_full_analysis(run, 3) is new
    st.cleanup()


# ---- AUD21-02: neutral 'unavailable' wording, distinct causes, truthful provenance, valid history --------------------------
def test_aud21_02_distinct_causes_one_neutral_wording_same_after_reopen(monkeypatch, tmp_path):
    import json

    from statexplore.core import typed_adapters
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.export.exporters import export
    from tests.test_alpha3_ata_x14_fixes import AF

    def genuine(kind):
        return AnalysisResult.from_dict(json.loads(AF.read_text(encoding="utf-8"))[kind]["result"])

    def broken(*_a, **_k):
        raise KeyError("transformed")

    p = tmp_path / "d.csv"
    p.write_bytes(b"x\n1\n2\n")
    project = Project(import_file(p))
    refused = genuine("glm_poisson")
    refused.inputs["options"] = {**refused.inputs["options"], "undeclared": 1}
    historical = genuine("t_welch")
    historical.id = "hist0001"
    historical.values["analysis_provenance"] = {}                  # computed before data identities existed
    monkeypatch.setitem(typed_adapters.ADAPTERS, "glm_gamma", broken)
    defect = genuine("glm_gamma")
    ok = genuine("lm")
    for r in (refused, historical, defect, ok):
        project.add_result(r)
    info = {r.id: project.typed_unavailable(r) for r in (refused, historical, defect, ok)}
    assert info[refused.id]["cause"] == "not_typeable"
    assert info[historical.id]["cause"] == "historical_data_identity"
    assert info[defect.id]["cause"] == "program_defect"
    assert info[ok.id] is None
    for r in (refused, historical, defect):
        t = info[r.id]["text"]
        assert t.startswith("Typed record unavailable (") and "not created" not in t and "StatExplore" in t
        assert "no test ID" in t                                       # the restriction is stated
    labels = [project.typed_history_label(r) for r in (refused, historical, defect, ok)]
    assert labels[0].startswith("unavailable (") and labels[2] == "unavailable (program defect, reported)"
    assert labels[3].startswith("stored (at_fit")
    project.save(tmp_path / "p.sxp")
    loaded = Project.open(tmp_path / "p.sxp")
    again = {r.id: loaded.typed_unavailable(r) for r in loaded.results}
    assert again == info                                               # one rule, one text, before and after reopen
    assert [loaded.typed_history_label(r) for r in loaded.results] == labels
    out = export(loaded, [r.id for r in loaded.results], tmp_path / "ex", set(), include_history=True)
    hist = pd.read_csv(next(x for x in out if x.name == "analysis_history.csv"))
    assert list(hist["typed_record"]) == labels


# ---- AUD23-02 (AUD22-06): the build privacy check also catches escaped / compressed / UTF-16-BE forms ---------------------
def _build_module():
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("sx_build_a5", root / "packaging" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ENV = {"USERNAME": "Probeuser", "COMPUTERNAME": "PROBE-PC42", "USERPROFILE": r"C:\Users\Probeuser"}


def _zip_bytes(name, data):
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data)
    return buf.getvalue()


def _leaks():
    import bz2
    import gzip
    import json
    import lzma
    import zlib

    path = r"C:\Users\Probeuser\AppData\Local\Temp\x.csv"
    return {
        "json_escaped": json.dumps({"p": path}).encode(),                       # C:\\Users\\Probeuser\\...
        "r_escaped_twice": json.dumps(json.dumps({"p": path})).encode(),
        "utf16_be": "PROBE-PC42".encode("utf-16-be"),
        "gzip_rds": gzip.compress(b"\x00X\n" + path.encode()),
        "zlib_in_pyz": b"PYZ\x00" + b"\x00" * 50 + zlib.compress(b"co_filename " + path.encode() * 3) + b"tail",
        "zip_member": _zip_bytes("logs/run.log", b"cwd: " + path.encode()),
        "zip_in_zip": _zip_bytes("inner.zip", _zip_bytes("a.txt", b"host PROBE-PC42")),
        "bzip2": bz2.compress(b"PROBE-PC42"),
        "xz": lzma.compress(b"C:/Users/probeuser/x"),
        "url_encoded": b"file:///C:%5CUsers%5CProbeuser%5Cx",
    }


@pytest.mark.parametrize("form", list(_leaks()))
def test_aud23_02_privacy_check_catches_escaped_compressed_and_utf16be(tmp_path, form):
    b = _build_module()
    (tmp_path / "R").mkdir()
    (tmp_path / "R" / "clean.txt").write_bytes(b"nothing here")
    (tmp_path / "R" / "leak.bin").write_bytes(b"\x01\x02" + _leaks()[form] + b"\x03")
    with pytest.raises(SystemExit, match="leak.bin"):
        b.privacy_check(tmp_path, _ENV)


def test_aud23_02_privacy_check_clean_tree_and_release_only_runs_it(tmp_path, capsys):
    import gzip
    from pathlib import Path

    b = _build_module()
    (tmp_path / "DESCRIPTION").write_bytes(b"Author: Probeuser Smith [aut]")       # a bare first name is not identity
    (tmp_path / "pkg.rds").write_bytes(gzip.compress(b"Probeuser wrote this package"))
    (tmp_path / "x.zip").write_bytes(_zip_bytes("a.txt", b"C:\\\\Users\\\\Someoneelse\\\\x"))
    b.privacy_check(tmp_path, _ENV)
    assert "no builder identity" in capsys.readouterr().out
    src = (Path(__file__).resolve().parents[1] / "packaging" / "build.py").read_text(encoding="utf-8")
    rel = src[src.index("def release_artifacts"):src.index("if __name__")]
    assert rel.index("privacy_check(DIST)") < rel.index("make_archive")             # no --release-only bypass
    assert "privacy_check(Path(f\"{zip_base}.zip\"))" in rel                         # the shipped zip itself


# ---- AUD23-01: valid public derivatives of redacted evidence; originals verifiable by hash ---------------------------------
def _sanitizer():
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("sx_sanitize_a5", root / "tools" / "sanitize_evidence.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, root


def test_aud23_01_shipped_evidence_xml_parses_and_manifests_verify():
    s, root = _sanitizer()
    assert s.xml_problems(root / "docs") == []                      # red at 4a7ef82: 26 JUnit files did not parse
    assert s.manifest_problems(root / "docs") == []                 # red at 4a7ef82: v1.3.4 SHA256SUMS, 3 FAILED


def test_aud23_01_sanitizer_makes_valid_derivatives_and_keeps_original_hashes(tmp_path):
    import hashlib

    s, _root = _sanitizer()
    ev = tmp_path / "v9" / "evidence"
    ev.mkdir(parents=True)
    orig = b'<?xml version="1.0"?><testsuites><testsuite hostname="HOST1"><testcase name="t"/></testsuite></testsuites>'
    red = orig.replace(b"HOST1", b"<computer>")
    (ev / "a_junit.xml").write_bytes(red)
    (ev / "notes.txt").write_bytes(b"cwd <user> ok")
    (ev / "SHA256SUMS.txt").write_bytes(f"{hashlib.sha256(orig).hexdigest()}  a_junit.xml\n"
                                        f"{hashlib.sha256(b'cwd <user> ok').hexdigest()}  notes.txt\n".encode())
    assert s.main([str(tmp_path)]) == 0
    out = (ev / "a_junit.xml").read_bytes()
    assert out == orig.replace(b"HOST1", b"REDACTED-COMPUTER")
    assert (ev / "notes.txt").read_bytes() == b"cwd <user> ok"           # text evidence is left as it is
    note = (ev / "REDACTION_NOTE.md").read_text(encoding="utf-8")
    assert hashlib.sha256(orig).hexdigest() in note and hashlib.sha256(out).hexdigest() in note
    assert s.main(["--check", str(tmp_path)]) == 0
