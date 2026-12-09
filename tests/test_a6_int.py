"""Alpha.6 workstream A (integrity): EXT-A4-07 (reopened), EXT-A5-03, EXT-A5-06, AUD23-04 public fixture derivatives,
cross-platform typed records. Each test is named after the ID it closes."""
from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from tests.test_a5_integrity import _bound_result, _small_ds  # noqa: E402


# ============================================================================== EXT-A4-07 (P1, reopened)
def _v(r, **kw):
    from statexplore.core.binding import verify_result

    return verify_result(r, **kw)


def test_ext_a4_07_missing_script_hash_is_unverifiable_never_verified(tmp_path):
    """Red on alpha.5: a result whose provenance records no script SHA-256 was returned as `verified`."""
    ds = _small_ds(tmp_path)
    for gone in ("drop", None, ""):
        r = _bound_result(ds)
        if gone == "drop":
            del r.values["analysis_provenance"]["script_sha256"]
        else:
            r.values["analysis_provenance"]["script_sha256"] = gone
        v = _v(r)
        assert v.status == "unverifiable" and not v.ok, v
        assert any("script fingerprint" in p for p in v.problems)
        # with every optional proof as well: still never verified
        from statexplore.core.binding import result_binding, sample_metadata

        assert _v(r, binding=result_binding(r), dataset=ds, sample=sample_metadata(r),
                  origin_identity={"rows": "IR", "response": "Y", "design": "D", "groups": "G", "n": 3}).status \
            == "unverifiable"


def test_ext_a4_07_changed_script_fingerprint_is_a_mismatch(tmp_path):
    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    r.values["analysis_provenance"]["script_sha256"] = "0" * 64
    assert _v(r).status == "mismatch"
    r2 = _bound_result(ds)
    r2.script = r2.script + "# edited\n"
    assert _v(r2).status == "mismatch"


def test_ext_a4_07_valid_control_is_verified_with_stable_check_counts(tmp_path):
    """Valid controls stay verified; the `checked` count per call shape is unchanged (ATA-205 freezes 5)."""
    from statexplore.core.binding import result_binding, sample_metadata

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    assert _v(r).ok and len(_v(r).checked) == 3
    assert len(_v(r, binding=result_binding(r), dataset=ds).checked) == 5
    full = _v(r, binding=result_binding(r), dataset=ds, sample=sample_metadata(r),
              origin_identity={"rows": "IR", "response": "Y", "design": "D", "groups": "G", "n": 3})
    assert full.ok and len(full.checked) == 7, full


def test_ext_a4_07_sample_n_and_plot_binding_must_be_complete(tmp_path):
    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    r.n_used = None
    r.values["identity"].pop("n")
    r.values["plot_data"].pop("n")
    assert _v(r).status == "unverifiable"           # no analysed n anywhere
    r = _bound_result(ds)
    r.values["plot_data"].pop("n")
    assert _v(r).status == "unverifiable"           # plot data without n
    r = _bound_result(ds)
    r.values["plot_data"]["n"] = 4
    assert _v(r).status == "mismatch"               # plot n differs from n used
    r = _bound_result(ds)
    r.values["plot_data"]["n"] = 3.0
    assert _v(r).ok                                  # same count, other numeric type
    r = _bound_result(ds)
    r.values["sample_flow"] = {}
    r.values["identity"]["rows"] = None
    r.values["plot_data"]["binding"]["rows"] = None
    assert _v(r).status == "unverifiable"           # no analysed rows, plot binding without rows


def test_ext_a4_07_expected_fit_identity_must_be_present_and_equal(tmp_path):
    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    exp = {"rows": "IR", "response": "Y", "design": "D", "groups": "G", "n": 3}
    assert _v(r, origin_identity=exp).ok
    assert _v(r, origin_identity={**exp, "n": 4}).status == "mismatch"
    assert _v(r, origin_identity={**exp, "rows": "IR2"}).status == "mismatch"
    r.values["identity"].pop("n")
    assert _v(r, origin_identity=exp).status == "unverifiable"     # the expected n cannot be proven
    r.values["identity"]["n"] = 3
    r.values["identity"]["design"] = None
    assert _v(r, origin_identity=exp).status == "unverifiable"
    assert _v(r, origin_identity={}).status == "unverifiable"


def test_ext_a4_07_changed_data_is_a_mismatch_and_data_without_identity_unverifiable(tmp_path):
    from statexplore.core.importers import import_file

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "s.csv").write_bytes(b"y,x\n1,2\n2,3\n4,4.5\n")
    assert _v(r, dataset=import_file(tmp_path / "c" / "s.csv")).status == "mismatch"
    h = _bound_result(ds)
    h.values.pop("analysis_provenance")
    assert _v(h, dataset=ds).status == "unverifiable"


@pytest.mark.parametrize("field,value", [("n", 4), ("rows", "S2"), ("fit_identity", {"rows": "IR2"}),
                                         ("content_id", "c2"), ("view_id", "v2"), ("identity_schema", 3),
                                         ("partition", "P-other")])
def test_ext_a4_07_changed_sample_metadata_is_a_mismatch(tmp_path, field, value):
    """The direct table helper's complete sample record: n, row fingerprint, fit / data / partition identity."""
    from statexplore.core.binding import sample_metadata

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    r.values["partition_identity"] = "P"
    good = sample_metadata(r)
    assert set(good) == {"sample_schema", "n", "rows", "fit_identity", "content_id", "view_id", "identity_schema",
                         "partition"}
    assert _v(r, sample=good).ok
    bad = copy.deepcopy(good)
    bad[field] = value
    v = _v(r, sample=bad)
    assert v.status == "mismatch" and field in v.text(), v
    # and the other way round: the stored result changed after the record was made
    r2 = copy.deepcopy(r)
    if field == "n":
        r2.n_used = 4
        r2.values["plot_data"]["n"] = 4
        r2.values["identity"]["n"] = 4
    elif field == "partition":
        r2.values["partition_identity"] = "P-other"
    elif field == "rows":
        r2.values["sample_flow"]["row_positions_sha256"] = "S2"
        r2.values["plot_data"]["binding"]["rows"] = "S2"
    else:
        return
    assert _v(r2, sample=good).status == "mismatch"


def test_ext_a4_07_incomplete_sample_metadata_is_unverifiable(tmp_path):
    from statexplore.core.binding import sample_metadata

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    s = sample_metadata(r)
    assert _v(r, sample={k: v for k, v in s.items() if k != "partition"}).status == "unverifiable"
    assert _v(r, sample={**s, "sample_schema": 0}).status == "unverifiable"
    assert _v(r, sample="x").status == "unverifiable"
    # a result that records no n: its own record is incomplete -> unverifiable even when both sides agree
    r.n_used = None
    r.values["identity"].pop("n")
    r.values["plot_data"].pop("n")
    assert _v(r, sample=sample_metadata(r)).status == "unverifiable"


def test_ext_a4_07_incomplete_consumer_binding_is_unverifiable(tmp_path):
    from statexplore.core.binding import result_binding

    ds = _small_ds(tmp_path)
    r = _bound_result(ds)
    r.n_used = None
    r.values["plot_data"]["status"] = "unavailable"     # n only in the fit identity
    assert _v(r).ok
    assert _v(r, binding=result_binding(r)).status == "unverifiable"     # the binding records no n


def test_ext_a4_07_export_writes_no_reproduction_for_an_unverifiable_result(tmp_path):
    """A result without a script fingerprint still exports its tables, labelled; no runnable bundle is written."""
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    ds = _small_ds(tmp_path)
    pr = Project(ds)
    r = _bound_result(ds)
    r.values["analysis_provenance"]["input_sha256"] = "0" * 64
    r.values["analysis_provenance"].pop("script_sha256")
    pr.add_result(r)
    out = export(pr, [r.id], tmp_path / "ex", {"R", "xlsx"}, include_history=False)
    names = [p.name for p in out]
    folder = out[0].parent if out[0].is_file() else out[0]
    allf = [p.name for p in Path(tmp_path / "ex").rglob("*")]
    assert "REPRODUCTION_UNAVAILABLE.txt" in allf and "statexplore_results.xlsx" in allf, (names, allf)
    txt = next(Path(tmp_path / "ex").rglob("REPRODUCTION_UNAVAILABLE.txt")).read_text(encoding="utf-8")
    assert "script fingerprint" in txt
    assert not [p for p in Path(tmp_path / "ex").rglob("*.R") if p.name != "recorded_code_not_runnable.R"]
    man = next(Path(tmp_path / "ex").rglob("bundle_inventory.json")).read_text(encoding="utf-8")
    assert "Binding unverifiable" in man and folder


def test_ext_a4_07_visualize_model_skips_an_unverifiable_stored_analysis(qtbot, tmp_path):
    from types import SimpleNamespace

    from statexplore.analysis import plots as std
    from statexplore.core.project import Project
    from statexplore.gui.pages.discovery import DiscoveryPage
    from statexplore.gui.state import AppState

    ds = _small_ds(tmp_path)
    st = AppState()
    st.set_project(Project(ds))
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    good, nohash = _bound_result(ds, "a"), _bound_result(ds, "b")
    nohash.values["analysis_provenance"].pop("script_sha256")
    for r in (good, nohash):
        r.values["discovery"] = {"run": "r1", "candidate": 3}
        r.values["plot_data"]["kind"] = "model"
    st.project.results += [good, nohash]
    run = SimpleNamespace(id="r1", settings=SimpleNamespace(participant=None))
    if not std.has_panels(good):
        pytest.skip("synthetic plot data has no panels in this build")
    assert page.stored_full_analysis(run, 3) is good          # the newer, unverifiable one is skipped
    assert page.stored_full_analysis(run, 3, {"rows": "IR", "response": "Y", "n": 3}) is good
    nohash.values["analysis_provenance"]["script_sha256"] = hashlib.sha256(nohash.script.encode()).hexdigest()
    assert page.stored_full_analysis(run, 3) is nohash
    st.cleanup()


def test_ext_a4_07_historical_project_loads_displays_and_is_unverifiable(qtbot, tmp_path):
    """Genuine historical results (StatExplore 1.0 project) still load and render; none is verified."""
    import shutil

    from statexplore.core.binding import verify_result
    from statexplore.core.project import Project
    from PySide6.QtGui import QTextDocument

    from statexplore.gui.result_view import build_html

    f = tmp_path / "old.sxp"
    shutil.copy2(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", f)
    pr = Project.open(f)
    assert len(pr.results) == 4
    for r in pr.results:
        assert verify_result(r).status == "unverifiable"
        assert r.tables and r.title in build_html(QTextDocument(), r, pr.artifacts)


@pytest.mark.r
@pytest.mark.parametrize("key,roles,opts", [
    ("lm", {"dependent": ["y"], "predictors": ["x"]}, {}),
    ("logistic", {"dependent": ["b"], "predictors": ["x"]}, {}),
    ("glm_poisson", {"dependent": ["c"], "predictors": ["x"]}, {}),
    ("t_independent", {"dependent": ["y"], "group": ["g"]}, {}),
    ("t_one_sample", {"dependent": ["y"]}, {}),
    ("anova_oneway", {"dependent": ["y"], "factors": ["g3"]}, {}),
])
def test_ext_a4_07_genuine_current_fits_are_verified_and_lose_it_without_script_hash(r_session, tmp_path, key, roles,
                                                                                     opts):
    import numpy as np

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.binding import result_binding, sample_metadata, verify_result
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(7)
    n = 60
    x = rng.normal(size=n).round(4)
    df = pd.DataFrame({"x": x, "y": (1 + x + rng.normal(size=n)).round(4), "g": np.repeat(["a", "b"], n // 2),
                       "g3": np.tile(["p", "q", "r"], n // 3), "b": (x + rng.normal(size=n) > 0).astype(int),
                       "c": rng.poisson(np.exp(0.5 + 0.3 * x))})
    df.loc[[4, 9], "y"] = np.nan
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("x", "y", "c"):
        ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY[key], roles, opts)
    assert res.status.value in ("ok", "warning"), res.messages
    v = verify_result(res, binding=result_binding(res), dataset=ds, sample=sample_metadata(res))
    assert v.ok, v.problems
    h = copy.deepcopy(res)
    h.values["analysis_provenance"].pop("script_sha256")
    assert verify_result(h).status == "unverifiable"


@pytest.mark.r
def test_ext_a4_07_genuine_mixed_model_fit_is_verified(r_session, tmp_path):
    import numpy as np

    from statexplore.analysis import mixed
    from statexplore.core.binding import result_binding, sample_metadata, verify_result
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(5)
    ids = np.repeat(np.arange(1, 31), 3)
    y = 5 + rng.normal(0, 1, 30).repeat(3) + np.tile([0, 1.0, 1.5], 30) + rng.normal(0, 1, 90)
    df = pd.DataFrame({"id": ids, "t": np.tile([0, 1, 2], 30), "y": y.round(4)})
    df.loc[[5, 40], "y"] = np.nan
    p = tmp_path / "long.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "continuous")
    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="id", time="t", time_type="continuous"))
    assert res.status.value in ("ok", "warning"), res.messages
    assert (res.values.get("plot_data") or {}).get("status") == "ok"
    v = verify_result(res, binding=result_binding(res), dataset=ds, sample=sample_metadata(res))
    assert v.ok, v.problems


# ============================================================================== EXT-A5-06 (P2 provisional)
def _deep(base: Path, total: int) -> Path:
    """A folder with spaces and nesting whose absolute path has exactly `total` characters (created)."""
    p = base / "nested folder with spaces"
    while len(str(p)) + 26 <= total:
        p = p / "nested folder with spaces"
    p = Path(str(p) + "x" * (total - len(str(p))))
    assert len(str(p)) == total
    return p


def _project_for_export(tmp_path):
    from statexplore.core.project import Project

    ds = _small_ds(tmp_path)
    pr = Project(ds)
    r = _bound_result(ds)
    r.title = "Linear regression of y on x"
    pr.add_result(r)
    return pr, r


def _leftovers(parent: Path) -> list[str]:
    return sorted(p.name for p in parent.iterdir()) if parent.exists() else []


@pytest.fixture
def win_limit(monkeypatch):
    """The Windows limits without long-path support, on any platform (the real check is RtlAreLongPathsEnabled)."""
    from statexplore.export import bundle

    monkeypatch.setattr(bundle, "path_limit", lambda: bundle.WIN_MAX_PATH)
    return bundle


def test_ext_a5_06_too_long_destination_is_refused_before_anything_is_written(tmp_path, win_limit):
    """Red on alpha.5: a raw FileNotFoundError ([Errno 2] / [WinError 206]) from inside the export."""
    from statexplore.export.exporters import export

    pr, r = _project_for_export(tmp_path)
    base = tmp_path / "dest"
    base.mkdir()
    for total in (len(str(base)) + 120, 210, 240):
        if total <= len(str(base)) + 30:
            continue
        parent = _deep(base, total)
        parent.mkdir(parents=True, exist_ok=True)
        with pytest.raises(win_limit.PathTooLongError) as ei:
            export(pr, [r.id], parent, {"xlsx", "docx", "R", "py"}, include_history=True, include_data=True)
        msg = str(ei.value)
        assert "Nothing was exported" in msg and f"this one has {total}" in msg and "at most" in msg, msg
        assert _leftovers(parent) == []           # no stage, no partial bundle, no data file


def test_ext_a5_06_boundary_measured_both_sides(tmp_path, win_limit):
    """The longest usable destination exports (full paths <= 259); one character more is refused."""
    from statexplore.export.exporters import export

    pr, r = _project_for_export(tmp_path)
    base = tmp_path / "b"
    base.mkdir()
    probe = _deep(base, 200)
    probe.mkdir(parents=True)
    with pytest.raises(win_limit.PathTooLongError) as ei:
        export(pr, [r.id], probe, {"xlsx", "R"}, include_history=True)
    import re

    room = int(re.search(r"at most (\d+) characters \(this one", str(ei.value)).group(1))
    ok_parent = _deep(base / "ok", room)
    ok_parent.mkdir(parents=True)
    out = export(pr, [r.id], ok_parent, {"xlsx", "R"}, include_history=True)
    assert max(len(str(p)) for p in out) <= win_limit.WIN_MAX_PATH
    bad_parent = _deep(base / "no", room + 1)
    bad_parent.mkdir(parents=True)
    with pytest.raises(win_limit.PathTooLongError):
        export(pr, [r.id], bad_parent, {"xlsx", "R"}, include_history=True)
    assert _leftovers(bad_parent) == []


def test_ext_a5_06_unplanned_long_file_is_refused_and_the_stage_removed(tmp_path, win_limit):
    from statexplore.export.bundle import export_transaction

    parent = _deep(tmp_path / "t", len(str(tmp_path / "t")) + 60)
    with pytest.raises(win_limit.PathTooLongError):
        with export_transaction(parent, "statexplore_export", True) as tx:
            tx.write_text("short.txt", "x", "metadata")
            tx.write_data("d/" + "a" * 250 + "_data.csv", lambda p: p.write_text("1"))
    assert _leftovers(parent) == []


def test_ext_a5_06_staged_folder_and_parent_preflight(tmp_path, win_limit):
    from statexplore.export.bundle import staged_folder

    parent = _deep(tmp_path / "s", 245)
    with pytest.raises(win_limit.PathTooLongError):
        with staged_folder(parent, "studio_export"):
            pass
    assert not parent.exists()                  # refused before the folder was even created


def test_ext_a5_06_path_limit_reads_the_process_capability_only():
    from statexplore.export.bundle import WIN_MAX_PATH, path_limit

    v = path_limit()
    assert v is None or v == WIN_MAX_PATH
    if os.name != "nt":
        assert v is None


# ============================================================================== EXT-A5-03 (P2): typed-record schema 0.10
A3 = Path(__file__).parent / "fixtures" / "a3"
FDE = ("rfde7ec8/fde7ec8_records.json", "48d4823450968b5c8cff3240c6ef0a627e3735618bed6fe7d66cdd4652685e29")
A5_09 = ("r8d0a0c6/8d0a0c6_records.json", "472c096c08f8b77259330bef8bc32d233ae83e6b9e147f9886afcb0f4198b830")


def _fx(rel, sha):
    import json

    p = A3 / rel
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, f"fixture bytes changed: {rel}"
    return json.loads(p.read_text(encoding="utf-8"))


def _pis(rec):
    return [(x["prediction_interval"].get("status"), x["prediction_interval"].get("review"))
            for x in rec["predictions"]["rows"]]


def test_ext_a5_03_new_schema_version_with_pinned_layout_fingerprint():
    """Red on alpha.5: the status / review layout change kept the 0.9 label (no new version, no fingerprint)."""
    import json

    from statexplore.core import typed_result as tr

    # beta.3 (C23): 0.11 is the current schema; 0.10 (this test's version) is read by its explicit reader
    assert tr.SCHEMA_010 == "sx-typed-result/0.10-provisional" and tr.SCHEMA_09 == "sx-typed-result/0.9-provisional"
    assert tr.READABLE_SCHEMAS[:3] == (tr.TYPED_SCHEMA, tr.SCHEMA_010, tr.SCHEMA_09)
    fp = json.loads((A3 / "layout_fingerprints.json").read_text(encoding="utf-8"))
    old, new = fp[tr.SCHEMA_09], fp[tr.SCHEMA_010]
    assert sorted(k for k in old if new.get(k) != old[k]) == ["lm"]          # only the lm layout changed
    # Beta.2 (B2-INT-01): the five C23/C24/C27 typed kinds added by the read-only legacy adapters had no earlier layout;
    # they are new kinds, not changes of an existing layout (every 0.9 layout except lm is still identical, above).
    b2_new_kinds = {"assoc_2x2", "assoc_table_chisq_rxc", "assoc_table_chisq_yates_2x2", "assoc_table_fisher_2x2",
                    "assoc_table_fisher_mc_rxc"}
    assert set(new) - set(old) == {"lm_pi_extrapolated"} | b2_new_kinds
    assert len(tr.schema_projections(tr.SCHEMA_09)) == 1                     # an explicit 0.9 reader


def test_ext_a5_03_genuine_current_fit_records_carry_status_and_review():
    from statexplore.core import typed_result as tr
    from statexplore.core.schema import AnalysisResult

    data = _fx(*FDE)
    for case in ("lm", "lm_pi_extrapolated"):
        d = data[case]
        assert d["typed"]["schema"] == tr.SCHEMA_010 and d["typed"]["origin"] == "at_fit"   # 0.10 (current until C23)
        back = tr.verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))
        assert _pis(back) == _pis(d["typed"])
    ext = _pis(data["lm_pi_extrapolated"]["typed"])
    assert ext[0][0] == "no_detected_concern" and ext[1][0] == "review_recommended"
    assert "extrapolation beyond the observed predictor range" in ext[1][1]
    # every other kind keeps its exact layout (no prediction rows) and reads as stored
    for case, d in data.items():
        tr.verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))


@pytest.mark.parametrize("edit", ["status", "review", "drop", "relabel_09"])
def test_ext_a5_03_edited_status_or_review_is_refused(edit):
    from statexplore.core import typed_result as tr
    from statexplore.core.schema import AnalysisResult

    d = _fx(*FDE)["lm_pi_extrapolated"]
    rec = copy.deepcopy(d["typed"])
    pi = rec["predictions"]["rows"][1]["prediction_interval"]
    if edit == "status":
        pi["status"] = "no_detected_concern"
    elif edit == "review":
        pi["review"] = ""
    elif edit == "drop":
        pi.pop("status"), pi.pop("review")
    else:                                   # a 0.10 record relabelled 0.9 derives with the C library: not as stored
        rec["schema"] = tr.SCHEMA_09
        pi.pop("status"), pi.pop("review")
    with pytest.raises(tr.TypedResultError):
        tr.verify_stored(rec, AnalysisResult.from_dict(d["result"]))


def test_ext_a5_03_alpha5_09_records_remain_immutable_and_readable():
    """Genuine alpha.5 (8d0a0c6) 0.9 records with status / review read as stored by the explicit 0.9 reader; a 0.9
    record that omits screens its result recorded, or the same record relabelled 0.8, is refused."""
    from statexplore.core import typed_result as tr
    from statexplore.core.schema import AnalysisResult

    data = _fx(*A5_09)
    for case, d in data.items():
        assert d["typed"]["schema"] == tr.SCHEMA_09
        tr.verify_stored(d["typed"], AnalysisResult.from_dict(d["result"]))
    d = data["lm_pi_extrapolated"]
    assert [s for s, _ in _pis(d["typed"])] == ["no_detected_concern", "review_recommended"]
    stripped = copy.deepcopy(d["typed"])
    for row in stripped["predictions"]["rows"]:
        row["prediction_interval"].pop("status"), row["prediction_interval"].pop("review")
    with pytest.raises(tr.TypedResultError):
        tr.verify_stored(stripped, AnalysisResult.from_dict(d["result"]))
    with pytest.raises(tr.TypedResultError):
        tr.verify_stored({**stripped, "schema": "sx-typed-result/0.8-provisional"}, AnalysisResult.from_dict(d["result"]))


def test_ext_a5_03_result_without_screens_types_none_never_an_invented_status():
    import json

    from statexplore.core import typed_result as tr
    from statexplore.core.schema import AnalysisResult

    d = json.loads((A3 / "r3fe9a94" / "3fe9a94_records.json").read_text(encoding="utf-8"))["lm"]
    res = AnalysisResult.from_dict(d["result"])
    assert d["typed"]["schema"] == tr.SCHEMA_09
    tr.verify_stored(d["typed"], res)                                      # historical 0.9 (no screens) still reads
    fresh = tr.typed_record(res, origin="migrated")
    assert fresh["schema"] == tr.TYPED_SCHEMA and set(_pis(fresh)) == {(None, None)}


@pytest.mark.r
def test_ext_a5_03_live_fit_status_review_round_trip_through_project(r_session, tmp_path):
    import numpy as np

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core import typed_result as tr
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project

    rng = np.random.default_rng(3)
    x = rng.normal(size=50).round(4)
    df = pd.DataFrame({"x": x, "y": (2 + x + rng.normal(size=50)).round(4)})
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("x", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    res, art = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]},
                            {"predict_at": "x = 0, 8"})
    proj = Project(ds)
    proj.add_result(res, art)
    rec = proj.typed[res.id]
    assert rec["schema"] == tr.TYPED_SCHEMA and [s for s, _ in _pis(rec)] == ["no_detected_concern",
                                                                              "review_recommended"]
    f = tmp_path / "p.sxp"
    proj.save(f)
    q = Project.open(f)
    back, how = q.typed_record(q.results[0])
    assert how == "stored" and _pis(back) == _pis(rec) and back == rec


# ============================================================================== cross-platform typed records (§5)
def test_xplat_derived_values_are_platform_independent_from_010():
    """0.10 derives log10 p / log / Fisher-z with libmpdec (pinned bit patterns, identical on every platform); records
    of 0.9 and older are re-derived with the C library they were written with (their exact identity is unchanged)."""
    import math

    from statexplore.core import typed_math as tm

    pins = {("log10", 0.05): "-0x1.4d104d427de80p+0", ("log10", 1e-300): "-0x1.2c00000000000p+8",
            ("log10", 0.6789): "-0x1.58763238f71b5p-3", ("atanh", 0.5936948682623372): "0x1.5de0717a27ef7p-1",
            ("log", 2.5): "0x1.d5240f0e0e078p-1"}
    for (fn, x), h in pins.items():
        v = getattr(tm, fn)(x)
        if h is not None:
            assert v.hex() == h, (fn, x, v.hex())
        with tm.libm():
            assert getattr(tm, fn)(x) == getattr(math, fn)(x)
        assert abs(v - getattr(math, fn)(x)) <= 2 * math.ulp(v)           # the same number up to the C library's ulps
    assert tm.atanh(0.0) == 0.0 and tm.square(1.1) == 1.1 * 1.1
    with pytest.raises(ValueError):
        tm.log10(0.0)
    with pytest.raises(ValueError):
        tm.atanh(1.0)


# ============================================================================== AUD23-04 (owner decision 2)
ROOT = Path(__file__).resolve().parents[1]
PUBLIC = {"tests/fixtures/v1_0_project.sxp": "b8d8fbc0140c776bdc6383919f26635c34a56ba16bb052c691db2a793f8d6399",
          "docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.public-1.zip":
              "bb0a2f3c95ef1d1938c4e83ba9657988eece89e1c6936ee2486521d266135b82"}
ORIGINAL = {"tests/fixtures/v1_0_project.sxp": "208f6d192643ec500669ec737f80679141b7c7ae54edfa6e2beac51c20018d51",
            "docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip":
                "7f65ed90c1f247828f52b47cfd6c09d8f2eca4d945e17e6dc9a421b84ba898c8"}


def _users_names(b: bytes) -> set[bytes]:
    import re

    return {m.group(1).lower() for m in re.finditer(rb"(?i)Users(?:\\+|/|%5C|%2F)([A-Za-z0-9._ -]{1,40}?)(?=[\\/%])", b)}


def test_aud23_04_public_derivatives_are_pinned_and_documented():
    for rel, h in PUBLIC.items():
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == h, rel
    assert not (ROOT / "docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip").exists()
    note = (ROOT / "docs/v1.3.6/acceptance/PUBLIC_DERIVATIVE_NOTE.md").read_text(encoding="utf-8")
    assert all(h in note for h in list(PUBLIC.values()) + list(ORIGINAL.values()))


def test_aud23_04_no_user_folder_name_remains_in_any_form():
    """Every user-folder path in the derivatives names only the neutral placeholder; the build privacy check (with this
    machine's identity, AUD23-02 escaped / compressed / UTF-16 forms) finds nothing."""
    import importlib.util
    import zipfile

    blobs = {"sxp": (ROOT / "tests/fixtures/v1_0_project.sxp").read_bytes()}
    z = zipfile.ZipFile(ROOT / list(PUBLIC)[1])
    blobs.update({n: z.read(n) for n in z.namelist()})
    names = set().union(*(_users_names(b) for b in blobs.values()))
    assert names <= {b"user000", b"user0"}, names       # placeholders of the two user folders found
    spec = importlib.util.spec_from_file_location("sx_build_a6", ROOT / "packaging" / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    if b.identity_patterns():
        for rel in PUBLIC:
            b.privacy_check(ROOT / rel)                 # SystemExit on any hit


def test_aud23_04_archive_derivative_keeps_structure_and_its_checksums_verify():
    import zipfile

    z = zipfile.ZipFile(ROOT / list(PUBLIC)[1])
    names = z.namelist()
    assert len(names) == 317 and names[-1] == "PUBLIC_DERIVATIVE_NOTE.md"
    lines = [ln.split(None, 1) for ln in z.read("SHA256SUMS.txt").decode().splitlines() if ln.strip()]
    assert len(lines) == 315
    for h, fn in lines:
        assert hashlib.sha256(z.read(fn.lstrip("*"))).hexdigest() == h, fn
    note = z.read("PUBLIC_DERIVATIVE_NOTE.md").decode()
    assert note.count("\n| ") == 25 and ORIGINAL[list(ORIGINAL)[1]] in note       # header + 24 changed members
    assert b"131 PASS" in z.read("summary.md") or b"131" in z.read("results.json")


def test_aud23_04_sanitizer_is_equal_length_and_refuses_other_forms():
    import importlib.util

    spec = importlib.util.spec_from_file_location("sx_sanitize_a6", ROOT / "tools" / "sanitize_public_fixtures.py")
    s = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s)
    raw = (b'{"path": "C:\\\\Users\\\\Probeuser\\\\AppData\\\\x.csv"} C:/Users/Probeuser/AppData '
           b'C:\\\\\\\\Users\\\\\\\\Probeuser\\\\\\\\x cwd: C:\\Users\\Probeuser\\Temp')
    out, n = s.sanitize(raw, "Probeuser")
    assert n == 4 and len(out) == len(raw) and b"Probeuser" not in out and out.count(b"user00000") == 4
    with pytest.raises(SystemExit):
        s.sanitize(b"Author: Probeuser Smith; C:/Users/Probeuser/x", "Probeuser")    # a bare name: inspect by hand


def test_aud23_04_project_fixture_integrity_and_identical_content_apart_from_the_paths():
    import sqlite3

    f = ROOT / "tests/fixtures/v1_0_project.sxp"
    con = sqlite3.connect(f"file:{f.as_posix()}?mode=ro", uri=True)
    try:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        con.close()
    assert {"results"} <= tables
