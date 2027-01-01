"""v1.6.0 D01: derived-variable lineage DAG (core.lineage, core.dataset, core.project format 4).

Oracles: independent numpy row-wise recomputation of every inherited op on PF105 data; the PF105 expected digests
(`expected_digests.json`, written from the documented byte layout by oracle_pf105.py before this code existed);
explicit adverse name / formula lists (adverse_names.json); file bytes for crash / backup checks."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core import persistence
from statexplore.core.dataset import Dataset, DatasetError, DerivedRefused, SourceInfo
from statexplore.core.derive import DerivedSpec
from statexplore.core.importers import _infer_meta
from statexplore.core.lineage import CURRENT, STALE, columns_digest, row_ids
from statexplore.core.project import PROJECT_VERSION_V160, Project, ProjectError

PF = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF105_scale_scoring"
ITEMS = [f"q{i:02d}" for i in range(1, 13)]


def pf105() -> Dataset:
    df = pd.read_csv(PF / "data.csv", dtype={"pid": str})
    return Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("pf105.csv", "csv"))


def raw_items() -> pd.DataFrame:      # oracle input: the CSV read independently (no statexplore)
    return pd.read_csv(PF / "data.csv", dtype={"pid": str})


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    assert np.array_equal(np.isnan(a), np.isnan(b))
    m = ~np.isnan(b)
    assert np.all(np.abs(a[m] - b[m]) <= 1e-10 * np.maximum(1, np.abs(b[m])))


def test_D01_rowwise_existing_ops_match_numpy():
    ds, raw = pf105(), raw_items()
    x = raw["q01"].to_numpy(float)
    m = raw[["q01", "q02", "q04"]].to_numpy(float)
    cases = [
        (DerivedSpec("m3", "mean_items", ["q01", "q02", "q04"], {"min_valid": 2}),
            np.where((~np.isnan(m)).sum(1) >= 2,
                     np.nansum(m, axis=1) / np.maximum((~np.isnan(m)).sum(1), 1), np.nan)),
        (DerivedSpec("s3", "sum_items", ["q01", "q02", "q04"]), np.where(np.isnan(m).any(1), np.nan, m.sum(1))),
        (DerivedSpec("lg", "log", ["q01"]), np.where(x > 0, np.log(np.where(x > 0, x, 1)), np.nan)),
        (DerivedSpec("sq", "sqrt", ["q01"]), np.where(x >= 0, np.sqrt(np.where(x >= 0, x, 0)), np.nan)),
        (DerivedSpec("zs", "zscore", ["q01"]), (x - np.nanmean(x)) / np.nanstd(x, ddof=1)),
        (DerivedSpec("ce", "center", ["q01"]), x - np.nanmean(x)),
        (DerivedSpec("sqr", "square", ["q01"]), x * x),
        (DerivedSpec("bin", "binarize", ["q01"], {"cutoff": 3, "strict": False}),
            np.where(np.isnan(x), np.nan, (x >= 3).astype(float))),
        (DerivedSpec("rec", "recode", ["q01"], {"mapping": [[1, 0], [2, 0]], "keep_other": True}),
            np.where(np.isin(x, [1, 2]), 0.0, x)),
        (DerivedSpec("rev", "reverse", ["q03"], {"min": 1, "max": 5}),
            np.where((raw["q03"] >= 1) & (raw["q03"] <= 5), 6.0 - raw["q03"].to_numpy(float), np.nan)),
    ]
    for spec, want in cases:
        ds.add_derived(spec, confirmed=True)
        _close(ds.column(spec.name), want)
        node = ds.lineage.node(spec.name)
        assert node.version == 1 and node.op == spec.op and node.confirmed_by_user and ds.lineage_status(spec.name)[0] == CURRENT
    # reverse: PF105 expected_reverse.csv (oracle)
    exp = pd.read_csv(PF / "expected_reverse.csv")
    _close(ds.column("rev"), exp["q03_rev"].to_numpy(float))


def test_D01_lineage_node_and_digests_match_oracle():
    ds = pf105()
    ds.add_derived(DerivedSpec("a6", "mean_items", [f"q{i:02d}" for i in range(1, 7)], {"min_valid": 6}), confirmed=True)
    node = ds.lineage.node("a6")
    exp = json.loads((PF / "expected_digests.json").read_text(encoding="utf-8"))
    assert node.source_digest == exp["sources_q01_q06"]
    assert node.source_ids == tuple(f"q{i:02d}" for i in range(1, 7)) and node.source_nodes == (None,) * 6
    assert node.output_digest == columns_digest([("a6", ds.column("a6"))], row_ids(ds.raw.index))
    assert node.row_map == hashlib.sha256(b"sx-lineage-rows/1\n" + np.arange(240, dtype="<i8").tobytes()).hexdigest()
    assert node.created.endswith("+00:00") and node.params == {"min_valid": 6} and node.sample_digest == ""
    # derived from derived: the source node id is recorded
    ds.add_derived(DerivedSpec("a6z", "zscore", ["a6"]))
    assert ds.lineage.node("a6z").source_nodes == (node.node_id,) and not ds.lineage.node("a6z").confirmed_by_user


def test_D01_refuse_reserved_and_colliding_names():
    ds = pf105()
    adv = json.loads((PF / "adverse_names.json").read_text(encoding="utf-8"))
    ds.add_derived(DerivedSpec(adv["existing_for_nfd"], "square", ["q01"]))         # "Café" (NFC)
    cases = ([(n, "d01.derive.reserved_name") for n in adv["reserved"] + adv["numeric_looking"] + adv["empty"]
              + adv["nfd_of_existing"]] + [(n, "d01.derive.overwrite_source") for n in adv["existing_source"]])
    for name, rid in cases:
        with pytest.raises(DerivedRefused) as e:
            ds.add_derived(DerivedSpec(name, "square", ["q02"]))
        assert e.value.rid == rid, name
        assert f"[{rid}]" in str(e.value) and "Supported alternative" in str(e.value)
        assert isinstance(e.value, DatasetError)
    assert list(ds.derived) == ["Café"] and len(ds.lineage.nodes) == 1


def test_D01_refuse_free_formula():
    ds = pf105()
    adv = json.loads((PF / "adverse_names.json").read_text(encoding="utf-8"))
    for op in adv["free_formula"]:
        with pytest.raises(DerivedRefused) as e:
            ds.add_derived(DerivedSpec("x1", op, ["q01"]))
        assert e.value.rid == "d01.derive.free_formula"
    with pytest.raises(DerivedRefused) as e:   # a formula smuggled into parameters is refused by the typed validation
        ds.add_derived(DerivedSpec("x1", "recode", ["q01"], {"mapping": [["system('x')", 1]]}))
    assert e.value.rid == "d01.derive.free_formula"
    assert ds.derived == {} and not ds.lineage and ds.changes == []


def test_D01_refuse_cycle_on_rederive():
    ds = pf105()
    ds.add_derived(DerivedSpec("A", "mean_items", ["q01", "q02"], {"min_valid": 1}))
    ds.add_derived(DerivedSpec("B", "zscore", ["A"]))
    before = (dict(ds.derived), dict(ds.lineage.current), len(ds.lineage.nodes))
    with pytest.raises(DerivedRefused) as e:
        ds.rederive("A", DerivedSpec("A", "mean_items", ["B", "q01"], {"min_valid": 1}))
    assert e.value.rid == "d01.derive.cycle" and "A -> B -> A" in e.value.detail
    assert (dict(ds.derived), dict(ds.lineage.current), len(ds.lineage.nodes)) == before


def test_D01_stale_source_detected_never_refreshed_and_refused():
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import AnalysisInputError, validate

    ds = pf105()
    ds.add_derived(DerivedSpec("z1", "zscore", ["q01"]), confirmed=True)
    frozen = ds.column("z1").copy()
    original = ds.raw
    changed = ds.raw.copy()
    changed.loc[5, "q01"] = 1.0 if changed.loc[5, "q01"] != 1.0 else 2.0
    ds.raw = changed                                                # the source data are replaced after derivation
    st, why = ds.lineage_status("z1")
    assert st == STALE and any("source" in w for w in why)
    pd.testing.assert_series_equal(ds.column("z1"), frozen)        # never refreshed silently
    with pytest.raises(DerivedRefused) as e:
        ds.require_current(["z1"])
    assert e.value.rid == "d01.derive.stale_source"
    with pytest.raises(AnalysisInputError, match=r"\[d01.derive.stale_source\]"):
        validate(BY_KEY["t_one_sample"], ds, {"dependent": ["z1"]}, {})
    ds.raw = original                                               # the original values -> current again
    assert ds.lineage_status("z1")[0] == CURRENT
    ds.raw = changed
    node = ds.rederive("z1", confirmed=True)                       # explicit new version
    assert node.version == 2 and node.supersedes is not None and ds.lineage_status("z1")[0] == CURRENT
    assert [n.version for n in ds.lineage.history("z1")] == [1, 2]
    x = ds.analysis_column("q01").to_numpy(float)
    _close(ds.column("z1"), (x - np.nanmean(x)) / np.nanstd(x, ddof=1))


def test_D01_rederived_source_makes_dependents_stale_and_keeps_results():
    ds = pf105()
    ds.add_derived(DerivedSpec("A", "mean_items", ["q01", "q02"], {"min_valid": 1}))
    ds.add_derived(DerivedSpec("B", "zscore", ["A"]))
    proj = Project(ds)
    from statexplore.core.schema import AnalysisResult, EngineInfo, Table
    res = AnalysisResult("describe", "B", EngineInfo("R", "x"), "", {"variables": {"x": [{"name": "B"}]}},
                         tables=[Table("t", ["mean"], [[float(ds.column("B").mean())]])])
    proj.results.append(res)
    stored = json.dumps(res.to_dict(), sort_keys=True)
    ds.rederive("A", DerivedSpec("A", "mean_items", ["q01", "q02"], {"min_valid": 2}))
    assert ds.lineage_status("B")[0] == STALE
    assert any("re-derived" in w for w in ds.lineage_status("B")[1])
    assert json.dumps(proj.results[0].to_dict(), sort_keys=True) == stored        # past results unchanged
    ds.undo()                                                                       # back to version 1 of A
    assert ds.lineage.node("A").version == 1 and ds.lineage_status("B")[0] == CURRENT


def test_D01_cancel_leaves_nothing():
    ds = pf105()
    with pytest.raises(DerivedRefused) as e:
        ds.add_derived(DerivedSpec("c1", "square", ["q01"]), cancel=lambda: True)
    assert e.value.rid == "d01.derive.cancelled"
    assert "c1" not in ds.variables and ds.derived == {} and not ds.lineage and ds.changes == []


def test_D01_persistence_format4_roundtrip(tmp_path):
    ds = pf105()
    ds.add_derived(DerivedSpec("a6", "mean_items", ITEMS[:6], {"min_valid": 6}), confirmed=True)
    ds.add_derived(DerivedSpec("a6z", "zscore", ["a6"]))
    out = tmp_path / "p.sxp"
    Project(ds).save(out)
    assert persistence.file_version(out) == PROJECT_VERSION_V160 == 4
    again = Project.open(out).dataset
    assert again.lineage.to_payload() == ds.lineage.to_payload()
    assert again.lineage_status("a6")[0] == CURRENT and again.lineage_status("a6z")[0] == CURRENT
    assert Project.open(out).loaded_version == 4


def test_D01_plain_project_stays_format2(tmp_path):
    out = tmp_path / "p.sxp"
    Project(pf105()).save(out)
    assert persistence.file_version(out) == 2


def _tamper(path: Path, fn) -> None:
    con = sqlite3.connect(path)
    meta = json.loads(con.execute("SELECT value FROM meta WHERE key = 'v160'").fetchone()[0])
    fn(meta)
    con.execute("UPDATE meta SET value = ? WHERE key = 'v160'", (json.dumps(meta),))
    con.commit()
    con.close()


def test_D01_unreadable_or_edited_lineage_refuses_project(tmp_path):
    ds = pf105()
    ds.add_derived(DerivedSpec("a6", "mean_items", ITEMS[:6], {"min_valid": 6}), confirmed=True)
    src = tmp_path / "p.sxp"
    Project(ds).save(src)
    variants = {
        "newer_payload": lambda m: m.update(schema="sx-project-v160/9"),
        "newer_lineage": lambda m: m["lineage"].update(schema="sx-lineage/9"),
        "unknown_field": lambda m: m["lineage"]["nodes"][0].update(future_field=1),
        "edited_digest": lambda m: m["lineage"]["nodes"][0].update(output_digest="0" * 64),
    }
    for name, fn in variants.items():
        p = tmp_path / f"{name}.sxp"
        p.write_bytes(src.read_bytes())
        _tamper(p, fn)
        with pytest.raises(ProjectError):
            Project.open(p)
    newer = tmp_path / "newer.sxp"
    newer.write_bytes(src.read_bytes())
    con = sqlite3.connect(newer)
    # v1.7.0 successor edit: format 5 (SEM models) is now readable
    # v1.8.0 successor edit: format 6 (syntheses) is now readable too; the first newer format is 7
    # v1.9.0 successor edit: format 7 (time to an event, counts, accuracy) is now readable too; the first newer format is 8
    con.execute("UPDATE meta SET value = '8' WHERE key = 'version'")
    con.commit()
    con.close()
    with pytest.raises(ProjectError, match="newer"):
        Project.open(newer)


def test_D01_recomputation_difference_on_reopen_is_stale(tmp_path):
    ds = pf105()
    ds.add_derived(DerivedSpec("z1", "zscore", ["q01"]), confirmed=True)
    p = tmp_path / "p.sxp"
    Project(ds).save(p)
    con = sqlite3.connect(p)                      # an outside edit of the source coding (no change-log entry)
    (meta,) = con.execute("SELECT meta FROM variables WHERE name = 'q01'").fetchone()
    m = json.loads(meta)
    m["missing_values"] = [1.0]                   # (user-missing codes come from the source file only)
    con.execute("UPDATE variables SET meta = ? WHERE name = 'q01'", (json.dumps(m),))
    con.commit()
    con.close()
    again = Project.open(p).dataset
    st, why = again.lineage_status("z1")
    assert st == STALE and any("differ from the confirmed derivation" in w for w in why)


def test_D01_backup_and_crash_safe_save(tmp_path, monkeypatch):
    v2 = tmp_path / "old.sxp"
    Project(pf105()).save(v2)
    v2_bytes = v2.read_bytes()
    proj = Project.open(v2)
    proj.dataset.add_derived(DerivedSpec("sq", "square", ["q01"]), confirmed=True)

    def boom(*a, **k):
        raise KeyboardInterrupt("simulated crash during the save")
    monkeypatch.setattr(persistence, "validate_written", boom)
    with pytest.raises(KeyboardInterrupt):
        proj.save(v2)
    assert v2.read_bytes() == v2_bytes and not list(tmp_path.glob("*.tmp"))
    monkeypatch.undo()
    proj.save(v2)                                   # format 2 -> 4: the old file is kept as a backup first
    backup = tmp_path / "old.v2-backup.sxp"
    assert backup.read_bytes() == v2_bytes and persistence.file_version(v2) == 4


@pytest.mark.r
def test_D01_R_twin_matches_python_for_v160_ops(r_session):
    ds = pf105()
    specs = [DerivedSpec("rev3", "reverse", ["q03"], {"min": 1, "max": 5}),
             DerivedSpec("gm", "group_mean", ["q01"], {"group": "employed", "eligible": []}),
             DerivedSpec("cw", "center_within", ["q01"], {"group": "employed",
                                                          "eligible": [{"variable": "q02", "op": ">=", "value": 2}]}),
             DerivedSpec("cg", "center_grand", ["q01"], {"weight": "observation", "eligible": []}),
             DerivedSpec("cgp", "center_grand", ["q01"], {"weight": "person", "group": "employed", "eligible": []}),
             DerivedSpec("bg", "between_grand", ["q01"], {"weight": "person", "group": "employed", "eligible": []})]
    for s in specs:
        ds.add_derived(s)
    r_session.ensure_data(ds)
    aliases = [ds.var(s.name).alias for s in specs]
    out = r_session.worker.run("sx_result <- list(cols = lapply(dat[, c(" + ", ".join(f'"{a}"' for a in aliases)
                               + ")], I))").result
    for s, a in zip(specs, aliases):
        r_vals = np.array([np.nan if v is None else v for v in out["cols"][a]], dtype=float)
        _close(r_vals, ds.column(s.name).to_numpy(float))
