"""Beta.3 request decision 3, C23: the adjusted standardized Pearson residuals of the chi-square independence analysis
(assoc_table; Rev4 Milestone A L77 "standardized residuals").

The app's table "Adjusted standardized residuals (Pearson)" is compared with a FRESH native R process
(stats::chisq.test(correct = FALSE)$stdres, not the app's worker) and with an independent numpy closed form
(O - E) / sqrt(E (1 - row_i / n) (1 - col_j / n)); 2 x 2 and r x c, every test request, category orientation (renamed /
reordered categories, swapped roles), sparse tables with zero cells, an empty category (zero margin), missing values,
the typed record (schema 0.11), report text, the exported R bundle replayed in fresh R, and the genuine historical
records (schema 0.10, beta.2) that read as "not recorded" without any recomputation.

Tolerances: app vs fresh R rel 1e-12 (same R, same algorithm; JSON at 17 digits); app vs numpy closed form rel 1e-10 (the
builder's own run-time check); typed record vs table: exact; replay vs stored: rel 1e-12.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess

import numpy as np
import pandas as pd
import pytest

from b2_stat_util import fit, load, rjson, rscript, table
from statexplore.core.schema import AnalysisResult
from w103_util import A3

pytestmark = pytest.mark.r

RESID = "Adjusted standardized residuals (Pearson)"          # the table name (C23 label contract)
NOT_RECORDED = ("not recorded in this historical result (computed before StatExplore 1.4.0-beta.3); not "
                "recomputed")
TABLES = {"2x2": [[30, 70], [15, 85]], "3x4": [[12, 5, 9, 4], [7, 11, 6, 10], [3, 8, 14, 6]],
          "2x2_zero_cell": [[0, 20], [6, 14]], "3x4_sparse_zero_cells": [[0, 2, 1, 3], [4, 0, 0, 1], [1, 2, 3, 0]]}
REE01 = ("ree01adb/ee01adb_assoc_records.json", "8d0ba57322218966f6bf360f35fc7d253916c383d2e915fe70b91955fea14d59")
FDE = ("rfde7ec8/fde7ec8_records.json", "48d4823450968b5c8cff3240c6ef0a627e3735618bed6fe7d66cdd4652685e29")


def _rxc(counts, rows=None, cols=None) -> pd.DataFrame:
    rows = rows or [f"r{i + 1}" for i in range(len(counts))]
    cols = cols or [f"c{j + 1}" for j in range(len(counts[0]))]
    out = [(rows[i], cols[j]) for i, r in enumerate(counts) for j, k in enumerate(r) for _ in range(k)]
    return pd.DataFrame(out, columns=["r", "c"])


def adjusted(obs) -> np.ndarray:
    """Independent closed form (Agresti 2013, eq. 2.5 / Haberman 1973)."""
    o = np.asarray(obs, float)
    n = o.sum()
    rs, cs = o.sum(1), o.sum(0)
    e = np.outer(rs, cs) / n
    return (o - e) / np.sqrt(e * np.outer(1 - rs / n, 1 - cs / n))


def pearson(obs) -> np.ndarray:
    o = np.asarray(obs, float)
    e = np.outer(o.sum(1), o.sum(0)) / o.sum()
    return (o - e) / np.sqrt(e)


def r_stdres(obs, tmp_path, name="sr.R") -> dict:
    o = np.asarray(obs)
    return rjson(f"m <- matrix(c({', '.join(map(str, o.ravel(order='F')))}), nrow = {o.shape[0]})\n"
                 "a <- suppressWarnings(chisq.test(m, correct = FALSE)); b <- suppressWarnings(chisq.test(m))\n"
                 "out <- list(stdres = unclass(a$stdres), stdres_default = unclass(b$stdres), pearson = unclass(a$residuals),"
                 " ver = R.version.string)", tmp_path, name)


def resid_table(res):
    t = next(t for t in res.tables if t.name == RESID)
    return t, np.array([[np.nan if v is None else v for v in r] for r in t.rows], float)


# ------------------------------------------------------------------------------------- values vs native R / formula

@pytest.mark.parametrize("test", ["chisq", "chisq_yates", "fisher"])
@pytest.mark.parametrize("name", list(TABLES))
def test_c23_adjusted_residuals_vs_native_r_and_formula(r_session, tmp_path, name, test):
    obs = TABLES[name]
    ds, _ = load(tmp_path, _rxc(obs), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": test}, row="r", col="c")
    assert res.status.value in ("ok", "warning"), res.messages
    t, got = resid_table(res)
    assert t.row_names == [f"r{i + 1}" for i in range(len(obs))] and t.columns == [f"c{j + 1}" for j in range(len(obs[0]))]
    o = r_stdres(obs, tmp_path)
    np.testing.assert_allclose(got, np.array(o["stdres"]), rtol=1e-12, atol=1e-14)
    np.testing.assert_allclose(got, adjusted(obs), rtol=1e-10, atol=1e-12)
    # R's $stdres does not depend on the continuity correction (2 x 2 default correct = TRUE gives the same values)
    assert o["stdres_default"] == o["stdres"]
    # distinct from the ordinary Pearson residuals (O - E) / sqrt(E), which are smaller in magnitude
    np.testing.assert_allclose(np.array(o["pearson"]), pearson(obs), rtol=1e-12)
    assert np.all(np.abs(got) > np.abs(pearson(obs)) - 1e-15) and np.max(np.abs(got - pearson(obs))) > 1e-3
    assert "NOT the ordinary Pearson residuals (O - E) / sqrt(E)" in t.notes and "chisq.test(correct = FALSE)$stdres" \
        in t.notes and "Adjusted standardized Pearson residual" in t.notes
    # every existing table is still there, unchanged in name and order, the new one appended last
    assert [x.name for x in res.tables] == ["Contingency table (observed counts)", "Expected counts (under independence)",
                                            "Test of independence", "Association measures", RESID]


def test_c23_yates_request_gives_the_same_residuals_as_pearson(r_session, tmp_path):
    ds, _ = load(tmp_path, _rxc(TABLES["2x2"]), measures={"r": "nominal", "c": "nominal"})
    a = resid_table(fit(r_session, ds, "assoc_table", {"test": "chisq"}, row="r", col="c"))[1]
    b = resid_table(fit(r_session, ds, "assoc_table", {"test": "chisq_yates"}, row="r", col="c"))[1]
    c = resid_table(fit(r_session, ds, "assoc_table", {"test": "fisher_mc", "seed": 3}, row="r", col="c"))[1]
    assert np.array_equal(a, b) and np.array_equal(a, c)


def test_c23_fisher_mc_rxc_reports_the_residuals_of_the_table(r_session, tmp_path):
    obs = TABLES["3x4_sparse_zero_cells"]
    ds, _ = load(tmp_path, _rxc(obs), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher_mc", "seed": 11}, row="r", col="c")
    np.testing.assert_allclose(resid_table(res)[1], np.array(r_stdres(obs, tmp_path)["stdres"]), rtol=1e-12, atol=1e-14)


# ------------------------------------------------------------------------------------------------------ orientation

def test_c23_category_orientation_permutes_and_transposes(r_session, tmp_path):
    obs = np.array(TABLES["3x4"])
    base = resid_table(fit(r_session, load(tmp_path, _rxc(obs.tolist()), "a.csv",
                                           {"r": "nominal", "c": "nominal"})[0], "assoc_table", {}, row="r", col="c"))
    # renamed categories whose sort order differs: rows r1, r2, r3 -> "z", "b", "m"; columns c1..c4 -> "q", "d", "x", "a"
    rn, cn = ["z", "b", "m"], ["q", "d", "x", "a"]
    ds2, _ = load(tmp_path, _rxc(obs.tolist(), rn, cn), "b.csv", {"r": "nominal", "c": "nominal"})
    res2 = fit(r_session, ds2, "assoc_table", {}, row="r", col="c")
    t2, got2 = resid_table(res2)
    obs_t = table(res2, "Contingency table (observed counts)")
    pr = [rn.index(x) for x in t2.row_names]
    pc = [cn.index(x) for x in t2.columns]
    assert t2.row_names == sorted(rn) and t2.columns == sorted(cn)          # category order of the shown table
    assert obs_t.drop(index="Total", columns="Total").to_numpy().tolist() == obs[np.ix_(pr, pc)].tolist()
    np.testing.assert_allclose(got2, base[1][np.ix_(pr, pc)], rtol=1e-13, atol=1e-15)
    # swapped roles: the transposed matrix, rows / columns as in the contingency table
    res3 = fit(r_session, ds2, "assoc_table", {}, row="c", col="r")
    t3, got3 = resid_table(res3)
    assert t3.row_names == t2.columns and t3.columns == t2.row_names
    np.testing.assert_allclose(got3, got2.T, rtol=1e-13, atol=1e-15)
    from statexplore.core.typed_result import typed_record
    ar = typed_record(res3)["descriptives"]["adjusted_residuals"]
    assert ar["rows"] == t3.row_names and ar["columns"] == t3.columns and ar["values"] == [list(r) for r in t3.rows]


# ------------------------------------------------------------------------------- sparse, zero margin, missing values

def test_c23_zero_margin_category_is_omitted_and_never_a_zero_or_nan_residual(r_session, tmp_path):
    """A category with no complete rows is omitted from the table (existing C23 / C24 rule), so every shown residual is
    defined. Native R on the UNREDUCED table gives NaN for the empty row (positive control): the app never shows it."""
    d = _rxc([[2, 3, 1], [4, 0, 2]])
    d = pd.concat([d, pd.DataFrame({"r": ["r3", "r3", np.nan], "c": [np.nan, np.nan, "c1"]})], ignore_index=True)
    ds, _ = load(tmp_path, d, measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {}, row="r", col="c")
    t, got = resid_table(res)
    assert t.row_names == ["r1", "r2"] and res.n_used == 12          # complete cases on both variables only
    np.testing.assert_allclose(got, np.array(r_stdres([[2, 3, 1], [4, 0, 2]], tmp_path)["stdres"]), rtol=1e-12)
    assert np.isfinite(got).all()
    full = r_stdres([[2, 3, 1], [4, 0, 2], [0, 0, 0]], tmp_path, "full.R")
    assert all(v is None for v in full["stdres"][2])                  # R: NaN (JSON null) for the zero-margin row


def test_c23_builder_guard_turns_an_undefined_cell_into_a_stated_missing_value(tmp_path):
    """The builder's residual lines run in fresh R on a table WITH an empty row (which the analysis never keeps): the
    undefined cells become NA with a note, never 0 and never a silent NaN."""
    from statexplore.analysis.builders import ADJ_RESID_R

    code = ("sx_tab <- as.table(matrix(c(3, 0, 4, 2, 0, 5), nrow = 3, dimnames = list(c('a', 'b', 'c'), c('u', 'v'))))\n"
            + "\n".join(ADJ_RESID_R) + "\n"
            "out <- list(v = unname(as.matrix(sx_adjres)), note = sx_adjres_note)\n")
    o = rjson(code, tmp_path, "guard.R")
    assert o["v"][1] == [None, None] and all(v is not None for v in o["v"][0] + o["v"][2])
    assert "2 cell(s) undefined" in o["note"] and "not 0" in o["note"]


def test_c23_typed_undefined_cells_are_unavailable_with_reason_and_a_stored_zero_is_refused(r_session, tmp_path):
    from statexplore.core.typed_result import TypedResultError, typed_record

    ds, _ = load(tmp_path, _rxc([[2, 3], [4, 1]]), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {}, row="r", col="c")
    rec = typed_record(res)["descriptives"]["adjusted_residuals"]
    assert rec["status"] == "recorded" and rec["unavailable"] == [] and rec["reason"] is None
    # a hand-made layout with an empty column: undefined residuals stored as missing -> typed unavailable with a reason
    d = res.to_dict()
    for t in d["tables"]:
        if t["name"] == "Contingency table (observed counts)":
            t["columns"] = ["c1", "c2", "c3", "Total"]
            t["rows"] = [[2, 3, 0, 5], [4, 1, 0, 5], [6, 4, 0, 10]]
        if t["name"] == RESID:
            t["columns"] = ["c1", "c2", "c3"]
            z = adjusted([[2, 3], [4, 1]])
            t["rows"] = [[float(z[0, 0]), float(z[0, 1]), None], [float(z[1, 0]), float(z[1, 1]), None]]
    bad = AnalysisResult.from_dict(json.loads(json.dumps(d)))
    import statexplore.core.typed_adapters as ta
    rows, cols, cells = ta._observed(bad)
    out = ta._adjusted_residuals(bad, rows, cols, cells)
    assert [(u["row"], u["column"]) for u in out["unavailable"]] == [("r1", "c3"), ("r2", "c3")]
    assert all("never 0" in u["reason"] for u in out["unavailable"]) and out["values"][0][2] is None
    for t in d["tables"]:
        if t["name"] == RESID:
            t["rows"][0][2] = 0.0
    with pytest.raises(TypedResultError, match="undefined"):
        ta._adjusted_residuals(AnalysisResult.from_dict(d), rows, cols, cells)
    # an edited (stored) residual is refused: the record is never built over values that do not match the counts
    e = res.to_dict()
    for t in e["tables"]:
        if t["name"] == RESID:
            t["rows"][0][0] += 1e-6
    with pytest.raises(TypedResultError, match="does not match"):
        typed_record(AnalysisResult.from_dict(e))


def test_c23_no_weights_option_and_complete_cases(r_session, tmp_path):
    """The analysis is unweighted (no weight role or option; survey-weighted tables are C46 svychisq) and uses
    complete cases on both variables: the residuals are those of the complete-case table."""
    from statexplore.analysis.builders import BY_KEY

    spec = BY_KEY["assoc_table"]
    assert [s.key for s in spec.slots] == ["row", "col"] and not any("weight" in o.key for o in spec.options)
    rng = np.random.default_rng(7)
    d = _rxc(TABLES["3x4"])
    d.loc[rng.choice(len(d), 9, replace=False), "c"] = np.nan
    d.loc[rng.choice(len(d), 5, replace=False), "r"] = np.nan
    ds, _ = load(tmp_path, d, measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {}, row="r", col="c")
    cc = d.dropna()
    obs = pd.crosstab(cc.r, cc.c).to_numpy()
    assert res.n_used == len(cc) == obs.sum()
    np.testing.assert_allclose(resid_table(res)[1], adjusted(obs), rtol=1e-10)


# ------------------------------------------------------------------------------------------- typed record, report

def test_c23_typed_record_equals_table_and_reads_as_stored(r_session, tmp_path):
    from statexplore.analysis import reporting as rep
    from statexplore.core import typed_result as tr
    from statexplore.core.project import Project

    ds, _ = load(tmp_path, _rxc(TABLES["3x4"]), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {}, row="r", col="c")
    proj = Project(ds)
    proj.add_result(res)
    rec = proj.typed[res.id]
    t, _ = resid_table(res)
    ar = rec["descriptives"]["adjusted_residuals"]
    assert rec["schema"] == tr.TYPED_SCHEMA == "sx-typed-result/0.11-provisional" and rec["origin"] == "at_fit"
    assert ar["status"] == "recorded" and ar["values"] == [list(r) for r in t.rows]
    assert ar["rows"] == t.row_names and ar["columns"] == t.columns
    assert ar["quantity"] == "adjusted standardized Pearson residual" and "(O - E) / sqrt(E)" in ar["distinct_from"]
    assert tr.verify_stored(rec, res)["descriptives"]["adjusted_residuals"] == ar
    edited = json.loads(json.dumps(rec))
    edited["descriptives"]["adjusted_residuals"]["values"][1][2] = 0.5
    with pytest.raises(tr.TypedResultError, match="differs"):
        tr.verify_stored(edited, res)
    with pytest.raises(tr.TypedResultError, match="no reader for them"):       # a 0.10 label over a 0.11 result
        tr.verify_stored({**rec, "schema": tr.SCHEMA_010}, res)
    text = rep._results(rep.gather(res, rec), "apa", None)
    i = int(np.argmax(np.abs(np.array(ar["values"]))))
    big = ar["values"][i // 4][i % 4]
    assert ("Cell residuals: adjusted standardized Pearson residuals" in text and "not the ordinary Pearson residuals"
            in text and f"largest in absolute value {rep.fmt_number(big)} (row r1, column c1" in text)


# ------------------------------------------------------------------------------------------------ export / replay

def test_c23_export_bundle_replays_the_residuals_in_fresh_r(r_session, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export import exporters
    from statexplore.rbridge.locate import find_rscript

    ds, _ = load(tmp_path, _rxc(TABLES["3x4_sparse_zero_cells"]), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher"}, row="r", col="c")
    proj = Project(ds)
    proj.add_result(res)
    written = exporters.export(proj, [res.id], tmp_path / "export", {"R"}, include_data=True)
    sub = f"{exporters.slug(res.title)}_{res.id}"
    folder = written[-1].parent / sub
    assert "$stdres" in (folder / f"{sub}.R").read_text(encoding="utf-8")
    from b2_stat_util import ROOT
    env = dict(os.environ, R_LIBS=str(ROOT / "r" / "library"), OPENBLAS_NUM_THREADS="1")
    done = subprocess.run([str(find_rscript()), "--vanilla", f"{sub}.R"], cwd=folder, env=env, capture_output=True,
                          text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    out = json.loads((folder / f"result_{res.id}.json").read_text(encoding="utf-8"))
    ft = next(t for t in out["tables"] if t["name"] == RESID)
    t, got = resid_table(res)
    replay = np.array([ft["data"][c] for c in t.columns], float).T
    np.testing.assert_allclose(replay, got, rtol=1e-12, atol=1e-15)
    typed = json.loads((written[-1].parent / exporters.TYPED_EXPORT).read_text(encoding="utf-8"))
    (rec,) = typed["records"]
    assert rec["descriptives"]["adjusted_residuals"]["values"] == [list(r) for r in t.rows]


@pytest.mark.parametrize("test", ["chisq", "chisq_yates", "fisher", "fisher_mc"])
def test_c23_generated_script_parses_in_r(r_session, tmp_path, test):
    ds, _ = load(tmp_path, _rxc(TABLES["3x4"]), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": test, "seed": 5}, row="r", col="c")
    (tmp_path / "s.R").write_text(res.script, encoding="utf-8")
    r = rscript(f"invisible(parse(file = '{(tmp_path / 's.R').as_posix()}')); cat('PARSED')", tmp_path, "p.R")
    assert "PARSED" in r.stdout and "sx_adjres" in res.script


# ------------------------------------------------------------------------------------------------ historical records

def _fixture(rel, sha):
    p = A3 / rel
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, f"historical fixture bytes changed: {rel}"
    return json.loads(p.read_text(encoding="utf-8"))


def test_c23_historical_beta2_records_unchanged_read_as_not_recorded():
    from statexplore.analysis import reporting as rep
    from statexplore.core import typed_result as tr

    data = _fixture(*REE01)
    seen = 0
    for case, d in data.items():
        res = AnalysisResult.from_dict(d["result"])
        assert d["typed"]["schema"] == tr.SCHEMA_010 == "sx-typed-result/0.10-provisional"
        assert all(t.name != RESID for t in res.tables)                       # the historical tables, as stored
        back = tr.verify_stored(d["typed"], res)
        if d["kind"] != "assoc_table":
            assert "adjusted_residuals" not in (back.get("descriptives") or {})
            continue
        seen += 1
        assert "adjusted_residuals" not in d["typed"]["descriptives"]         # the stored record is not rewritten
        ar = back["descriptives"]["adjusted_residuals"]
        assert ar["status"] == "not_recorded" and ar["values"] is None and ar["reason"] == NOT_RECORDED
        # the other facts are exactly the stored ones
        assert {k: v for k, v in back["descriptives"].items() if k != "adjusted_residuals"} == d["typed"]["descriptives"]
        assert f"Cell residuals: {NOT_RECORDED}." in rep._results(rep.gather(res, back), "apa", None)
        # a stored 0.10 record that claims residuals is refused (0.10 never wrote them)
        forged = json.loads(json.dumps(d["typed"]))
        forged["descriptives"]["adjusted_residuals"] = {"status": "recorded", "values": [[0.0]]}
        with pytest.raises(tr.TypedResultError):
            tr.verify_stored(forged, res)
    assert seen == 4


def test_c23_every_other_historical_record_reads_as_stored():
    from statexplore.core import typed_result as tr

    for case, d in _fixture(*FDE).items():
        assert d["typed"]["schema"] == tr.SCHEMA_010
        tr.verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))


def test_c23_older_schema_cannot_claim_an_association_kind():
    from statexplore.core import typed_result as tr

    d = _fixture(*REE01)["assoc_table_chisq_rxc"]
    for schema in (tr.SCHEMA_09, tr.SCHEMA_08):
        with pytest.raises(tr.TypedResultError, match="no adapter"):
            tr.verify_stored({**d["typed"], "schema": schema}, AnalysisResult.from_dict(d["result"]))


def test_c23_schema_011_changes_only_the_assoc_table_layout():
    """Versioning rule (ALPHA3-AUD18-01): the C23 layout change got schema 0.11, a recorded per-case fingerprint, an
    explicit 0.10 reader and a genuine 0.11 fixture; every other kind's 0.10 layout is unchanged."""
    from statexplore.core import typed_result as tr

    fp = json.loads((A3 / "layout_fingerprints.json").read_text(encoding="utf-8"))
    old, new = fp[tr.SCHEMA_010], fp[tr.TYPED_SCHEMA]
    assert sorted(k for k in old if new.get(k) != old[k]) == ["assoc_table_chisq_rxc", "assoc_table_chisq_yates_2x2",
                                                             "assoc_table_fisher_2x2", "assoc_table_fisher_mc_rxc"]
    assert set(new) - set(old) == {"assoc_table_chisq_3x4_zero_cells"} and len(tr.schema_projections(tr.SCHEMA_010)) == 1


def test_c23_existing_statistics_identical_to_genuine_beta2_results(r_session, tmp_path):
    """Same data as the genuine beta.2 (ee01adb) records: every table beta.2 produced is reproduced exactly (names,
    columns, rows, values, notes) in every request variant; only the residual table is added."""
    rng = np.random.default_rng(2611)
    n = 90
    d = pd.DataFrame({"r3": rng.choice(["a", "b", "c"], n), "c3": rng.choice(["u", "v", "w"], n),
                      "y": rng.choice(["yes", "no"], n), "g": rng.choice(["A", "B"], n)})
    ds, _ = load(tmp_path, d, measures={k: "nominal" for k in d})
    hist = _fixture(*REE01)
    for case in ("assoc_table_chisq_rxc", "assoc_table_chisq_yates_2x2", "assoc_table_fisher_2x2",
                 "assoc_table_fisher_mc_rxc"):
        old = AnalysisResult.from_dict(hist[case]["result"])
        o = old.inputs["options"]
        v = {k: [x["name"] if isinstance(x, dict) else x for x in vs] for k, vs in old.inputs["variables"].items()}
        new = fit(r_session, ds, "assoc_table", {"test": o["test"], "seed": o.get("seed", 1)}, **v)
        assert [t.name for t in new.tables] == [t.name for t in old.tables] + [RESID]
        for a, b in zip(old.tables, new.tables):
            assert (a.columns, a.row_names, a.rows, a.notes) == (b.columns, b.row_names, b.rows, b.notes), (case, a.name)
        assert new.n_used == old.n_used
