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
