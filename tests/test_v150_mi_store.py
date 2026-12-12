"""v1.5.0 M06 / M07 imputation-set storage (V15-PF16 storage part, adverse list mi_pf16_storage_cases.json).

Sets come from real mice runs (statexplore.mi.engine); every adverse archive must fail closed with its capability id.
"""
from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.project import Project
from statexplore.core.schema import AnalysisResult, EngineInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import defaults as D
from statexplore.mi import engine, store
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import recommend

FIX = Path(__file__).parent / "fixtures" / "v150"
CASES = {c["id"]: c["expect"] for c in json.loads((FIX / "mi_pf16_storage_cases.json").read_text())["cases"]}


def _ds(path: Path, measures: dict[str, Measure]) -> Dataset:
    raw = pd.read_csv(path)
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, measures.get(c, Measure.CONTINUOUS))
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path=path.name, format="csv"))


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("mi_store")
    ds = _ds(FIX / "V15-PF04" / "pf04_categorical.csv",
             {"grp": Measure.NOMINAL, "b": Measure.BINARY, "c": Measure.NOMINAL, "o": Measure.ORDINAL})
    view = freeze_view(ds, ["x", "grp", "b", "c", "o", "z"])
    plan = recommend(view, ["b", "c", "o", "z"], auxiliaries=["x", "grp"], seed=77, maxit=2).plan
    plan = plan.with_m(3, recommended=plan.m)
    s = engine.run(plan, view, tmp / "w")
    assert s.is_complete
    return ds, view, plan, s


def _rezip(data: bytes, edit) -> bytes:
    zin = zipfile.ZipFile(io.BytesIO(data))
    members = {i.filename: zin.read(i) for i in zin.infolist()}
    edit(members)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in members.items():
            z.writestr(k, v)
    return buf.getvalue()


def test_M06_roundtrip_lossless_with_trust_root_and_reconstructed_hashes(made):
    ds, view, plan, s = made
    data = s.to_bytes()
    back = store.from_bytes(data, s.manifest_sha256)
    assert back.manifest_sha256 == s.manifest_sha256 and back.m == 3 and back.is_complete
    for i in range(1, 4):
        a, b = s.completed(i), back.completed(i)
        assert a.equals(b)
        assert list(a.columns) == list(plan.variables) and list(a.dtypes) == list(s.original.dtypes)
        assert store.frame_sha256(b) == s.manifest["imputations"][i - 1]["completed_sha256"]
    assert s.to_bytes() == data                                    # deterministic archive
    mf = s.manifest
    for k in ("plan", "view", "engine", "inputs", "masks", "streams", "lineage", "privacy", "members", "estimate",
              "actual", "m_planned", "m_completed", "m_failed", "original_sha256", "imputations", "review"):
        assert k in mf
    assert mf["plan"]["plan_id"] == plan.plan_id and mf["view"]["view_hash"] == view.view_hash
    assert mf["engine"]["r_version"] and mf["engine"]["mice_installed"] == "3.20.0"
    assert mf["actual"]["elapsed_s"] > 0 and mf["estimate"]["estimated_seconds"] > 0
    stored = sum(len(v) for imp in s.imputed for v in imp.values())
    assert stored == 3 * sum(m["imputed_cells"] for m in mf["masks"].values())      # imputed cells only, per imputation


@pytest.mark.parametrize("case", ["tampered_member_bytes", "tampered_manifest", "missing_member", "extra_member"])
def test_M06_pf16_tampered_archives_fail_closed(made, case):
    s = made[3]
    data = s.to_bytes()

    def edit(mem):
        if case == "tampered_member_bytes":
            b = bytearray(mem["imp_0002.bin"]); b[3] ^= 0x01; mem["imp_0002.bin"] = bytes(b)
        elif case == "tampered_manifest":
            mf = json.loads(mem["manifest.json"]); mf["n_rows"] += 0; mf["m_failed"] = 0
            mf["imputations"][0]["stream"] = 99
            mem["manifest.json"] = store.manifest_bytes(mf)
        elif case == "missing_member":
            del mem["imp_0003.bin"]
        else:
            mem["notes.txt"] = b"hello"

    bad = _rezip(data, edit)
    for root in (s.manifest_sha256, None):
        if case == "tampered_manifest" and root is None:
            continue           # a consistent re-signed manifest is caught by the trust root (next test)
        with pytest.raises(MIRefusal) as e:
            store.from_bytes(bad, root)
        assert e.value.capability_id == CASES[case] == "mi.store.integrity"


def test_M06_pf16_resigned_manifest_rejected_by_trust_root(made):
    s = made[3]

    def edit(mem):
        mf = json.loads(mem["manifest.json"])
        mf["status_reason"] = "edited"
        mem["manifest.json"] = store.manifest_bytes(mf)

    bad = _rezip(s.to_bytes(), edit)
    store.from_bytes(bad)                                           # self-consistent without the trust root ...
    with pytest.raises(MIRefusal) as e:
        store.from_bytes(bad, s.manifest_sha256)                    # ... refused against the recorded root
    assert e.value.capability_id == CASES["manifest_trust_root"]


def test_M06_pf16_decompression_bound(made):
    s = made[3]
    bomb = _rezip(s.to_bytes(), lambda mem: mem.__setitem__("chains.json", b"0" * 5000))
    small = D.ResourceLimits(max_member_uncompressed_bytes=4000)
    with pytest.raises(MIRefusal) as e:
        store.from_bytes(bomb, None, small)
    assert e.value.capability_id == CASES["decompression_bomb"] == "mi.store.size_limit"
    with pytest.raises(MIRefusal) as e:
        store.from_bytes(s.to_bytes(), None, D.ResourceLimits(max_archive_bytes=100))
    assert e.value.capability_id == "mi.store.size_limit"


def test_M06_pf16_partial_set_cannot_masquerade_as_complete(made, tmp_path):
    ds, view, plan, s = made
    import threading

    cancel = threading.Event()
    part = engine.run(plan, view, tmp_path / "w", cancel=cancel,
                      progress=lambda info: cancel.set() if info["done"] == 1 else None)
    assert part.status == "incomplete" and part.m == 1

    def edit(mem):
        mf = json.loads(mem["manifest.json"])
        mf["status"] = "complete"
        mf["m_completed"] = mf["m_planned"]
        mem["manifest.json"] = store.manifest_bytes(mf)

    with pytest.raises(MIRefusal) as e:
        store.from_bytes(_rezip(part.to_bytes(), edit))
    assert e.value.capability_id == CASES["partial_masquerade"]
    with pytest.raises(MIRefusal) as e:
        part.require_poolable()
    assert e.value.capability_id == CASES["cancelled_set_pooling"]
    with pytest.raises(MIRefusal):
        part.r_list_script("x.csv")


def test_M06_pf16_atomic_write_failure_keeps_previous_file(made, tmp_path, monkeypatch):
    s = made[3]
    target = tmp_path / "set.sxmi"
    root = s.save(target)
    before = target.read_bytes()
    real = os.replace

    def boom(a, b):
        raise OSError("disk full (simulated)")

    monkeypatch.setattr(store.os, "replace", boom)
    with pytest.raises(OSError):
        s.save(target)
    monkeypatch.setattr(store.os, "replace", real)
    assert target.read_bytes() == before
    assert not list(tmp_path.glob("*.tmp"))
    assert store.load(target, root).manifest_sha256 == root


def test_M06_export_requires_explicit_consent_and_keeps_ids(made, tmp_path):
    s = made[3]
    for bad in (None, store.ExportConsent(row_level=False)):
        with pytest.raises(MIRefusal) as e:
            s.export_long(tmp_path / "long.csv", bad)
        assert e.value.capability_id == CASES["export_without_consent"]
    assert not (tmp_path / "long.csv").exists()
    rec = s.export_long(tmp_path / "long.csv", store.ExportConsent(row_level=True))
    long = pd.read_csv(tmp_path / "long.csv")
    assert list(long.columns[:2]) == [".imp", ".id"] and sorted(long[".imp"].unique()) == [1, 2, 3]
    assert (long[long[".imp"] == 2][".id"].to_numpy() == s.row_ids()).all()
    rec0 = s.export_long(tmp_path / "long0.csv", store.ExportConsent(row_level=True, include_original=True))
    long0 = pd.read_csv(tmp_path / "long0.csv")
    assert 0 in set(long0[".imp"]) and rec0["include_original"] and not rec["include_original"]
    orig = long0[long0[".imp"] == 0]
    assert orig["b"].isna().sum() == int(s.original["b"].isna().sum())       # .imp = 0 is the original, not imputed
    ind = s.export_individual(tmp_path / "ind", store.ExportConsent(row_level=True), which=[2])
    assert list(ind["files"]) == ["imputation_2.csv"]


def test_M06_project_persistence_format3_reopen_verify_delete_and_replay(made, tmp_path):
    ds, view, plan, s = made
    proj = Project(ds)
    p2 = tmp_path / "plain.sxp"
    proj.save(p2)
    assert _version(p2) == 2                                             # no sets: format unchanged
    store.attach(proj, s)
    res = AnalysisResult(kind="mi_pooled_demo", title="pooled", engine=EngineInfo(engine="R", version="4.6.2"), script="", inputs={})
    res.values["imputation_set"] = {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256}
    proj.results.append(res)
    proj.save(p2)
    assert _version(p2) == 3 and (tmp_path / "plain.v2-backup.sxp").exists()       # migration backup of the v2 file
    back = Project.open(p2)
    got = back.imputation_sets.get(s.set_id)
    assert got.manifest_sha256 == s.manifest_sha256 and got.completed(2).equals(s.completed(2))
    with pytest.raises(MIRefusal) as e:
        store.delete_set(back, s.set_id)
    assert e.value.capability_id == "mi.store.delete_dependents"
    tomb = store.delete_set(back, s.set_id, confirm=True, reason_text="space")
    assert tomb["dependents"] == [res.id]
    st = store.replay_status(back, s.set_id)
    assert not st["available"] and st["capability_id"] == CASES["deleted_set_replay"]
    with pytest.raises(MIRefusal) as e:
        back.imputation_sets.get(s.set_id)
    assert e.value.capability_id == "mi.store.deleted"
    assert back.results[-1].values["imputation_set"]["set_id"] == s.set_id         # result stays viewable
    back.save(p2)
    again = Project.open(p2)
    assert store.replay_status(again, s.set_id)["capability_id"] == "mi.store.deleted"   # never recreated


def test_M06_project_tampered_set_blob_refused_on_open_use(made, tmp_path):
    ds, view, plan, s = made
    proj = Project(ds)
    store.attach(proj, s)
    p = tmp_path / "t.sxp"
    proj.save(p)
    con = sqlite3.connect(p)
    (blob,) = con.execute("SELECT archive FROM imputation_sets").fetchone()
    bad = _rezip(bytes(blob), lambda mem: mem.__setitem__("where.json", mem["where.json"].replace(b"1", b"2", 1)))
    con.execute("UPDATE imputation_sets SET archive = ?", (bad,))
    con.commit()
    con.close()
    back = Project.open(p)
    with pytest.raises(MIRefusal) as e:
        back.imputation_sets.get(s.set_id)
    assert e.value.capability_id == "mi.store.integrity"


def test_M06_size_limits_checked(made):
    ds, view, plan, s = made
    proj = Project(ds)
    with pytest.raises(MIRefusal) as e:
        store.attach(proj, s, D.ResourceLimits(max_project_mi_bytes=10))
    assert e.value.capability_id == "mi.store.size_limit"


def test_M06_r_list_script_writes_exact_completed_data_into_r(made, tmp_path):
    ds, view, plan, s = made
    csv = tmp_path / "long.csv"
    code, long = s.r_list_script(csv.as_posix(), ds=ds)
    long.to_csv(csv, index=False, lineterminator="\n")
    out = tmp_path / "out.json"
    script = code + (f"jsonlite::write_json(lapply(sx_mi_data, function(d) list(id = d$sx_id, z = sprintf('%a', d$v006), "
                     f"o = as.character(d$v005), lev = levels(d$v005))), {json.dumps(out.as_posix())}, auto_unbox = FALSE)\n")
    f = tmp_path / "s.R"
    f.write_text(script, encoding="utf-8")
    from statexplore.rbridge.locate import find_rscript, r_library

    env = dict(os.environ, R_LIBS=str(r_library()))
    r = subprocess.run([str(find_rscript()), "--vanilla", "-e", f".libPaths({json.dumps(str(r_library()).replace(chr(92), '/'))}); source({json.dumps(f.as_posix())})"],
                       capture_output=True, text=True, timeout=120, env=env)
    assert r.returncode == 0, r.stderr
    got = json.loads(out.read_text())
    assert len(got) == 3
    labs = [str(ds.level_label("o", c)) for c in view.var("o").levels]
    for i, g in enumerate(got):
        df = s.completed(i + 1)
        assert g["id"] == df.index.tolist()
        assert [float.fromhex(x) for x in g["z"]] == df["z"].tolist()
        assert g["lev"] == labs
        assert g["o"] == [labs[view.var("o").levels.index(v)] for v in df["o"]]


def _version(p: Path) -> int:
    con = sqlite3.connect(p)
    try:
        return json.loads(con.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()[0])
    finally:
        con.close()


def test_M06_old_project_opens_unchanged_and_foreign_set_refused(made, tmp_path):
    import shutil

    ds, view, plan, s = made
    old = tmp_path / "v1_0_project.sxp"
    shutil.copyfile(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", old)
    before = old.read_bytes()
    p = Project.open(old)
    assert len(p.imputation_sets) == 0 and old.read_bytes() == before            # opened read-only, unchanged
    with pytest.raises(MIRefusal) as e:
        store.attach(p, s)                                                       # made from other data
    assert e.value.capability_id == "mi.plan.view_mismatch"
    p.save(tmp_path / "copy.sxp")
    assert old.read_bytes() == before                                            # migration only on the copy
