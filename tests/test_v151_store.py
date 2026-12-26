"""v1.5.1 store workstream: SX150-AUD-020 / -021 / -022 / -023 (imputation-set storage, export, replay status, damaged
archives) and the native MI storage verification of Outstanding_Verification_and_Acceptance.md.

Every native set comes from a real mice 3.20.0 run (statexplore.mi.engine, pinned R 4.6.2 library). Oracles are
independent of the code under test:
  * the synthetic generator (tests/v151_store_data.frame): every observed cell, user name and row order;
  * a plain-Rscript native replay of the set's chains (mice called in a fresh R process): every imputed cell;
  * Python's zipfile / zlib / pyarrow.parquet read directly: what the archive bytes contain and which low-level error a
    damaged archive raises;
  * a GENUINE v1.5.0 format-3 project (tests/fixtures/v151/store_v150_format3, produced by the released 241076d code)
    and the identities v1.5.0 recorded for it (expected.json);
  * mice::as.mids / with / pool in a fresh Rscript (educational code on the long export).
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import sqlite3
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.project import Project
from statexplore.core.schema import AnalysisResult, EngineInfo
from statexplore.mi import store
from statexplore.mi.capabilities import MIRefusal
from tests.v151_store_data import dataset, frame

FIX = Path(__file__).parent / "fixtures" / "v151" / "store_v150_format3"
EXPECTED = json.loads((FIX / "expected.json").read_text(encoding="utf-8"))
PF15 = json.loads((Path(__file__).parent / "fixtures" / "v150" / "V15-PF15" / "mi_cases.json").read_text(encoding="utf-8"))
USER = ["row_id", ".imp", ".id", "größe", "stufe", "y"]
TEXT = {".id"}


# ---- helpers ------------------------------------------------------------------------------------------------------------

def _rscript(code: str, folder: Path) -> None:
    from statexplore.rbridge.locate import find_rscript, r_library

    f = folder / "oracle.R"
    f.write_bytes(code.encode("utf-8"))
    lib = str(r_library()).replace("\\", "/")
    r = subprocess.run([str(find_rscript()), "--vanilla", "-e",
                        f".libPaths({json.dumps(lib)}); source({json.dumps(f.as_posix())}, encoding = 'UTF-8')"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-3000:]


def _native_replay(plan, view, streams, folder: Path) -> list[dict[str, dict[int, float | int]]]:
    """Per stream: user variable -> {0-based dataset row: imputed value (float) or 1-based level index}, from a FRESH
    Rscript running the set's chains (mice called directly; nothing of the app's Python side is involved)."""
    from statexplore.mi import engine

    folder.mkdir(parents=True, exist_ok=True)
    data, where = engine.data_files(plan, view)
    (folder / "data.csv").write_bytes(data)
    (folder / "where.csv").write_bytes(where)
    out = (folder / "replay.json").as_posix()
    _rscript(engine.reproduction_script(plan, view, folder.as_posix(), streams)
             + f"jsonlite::write_json(lapply(sx_chains, function(c) list(values = c$values, rows = c$rows)), "
               f"{json.dumps(out)}, digits = NA)\n", folder)
    back = {view.var(n).alias: n for n in plan.variables}
    res = []
    for ch in json.loads(Path(out).read_text(encoding="utf-8")):
        per = {}
        for a, vals in ch["values"].items():
            rows = ch["rows"][a]
            per[back[a]] = {int(r) - 1: (float.fromhex(v) if isinstance(v, str) else int(v)) for r, v in zip(rows, vals)}
        res.append(per)
    return res


def _cell(text: str, col: str):
    """A CSV cell (read as text) as the stored value: '' -> None, text categories as text, numbers as float."""
    if text == "":
        return None
    return text if col in TEXT else float(text)


def _oracle_value(col: str, row: int):
    v = frame()[col].iloc[row]
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v if col in TEXT else float(v)


def _check_rows(table: pd.DataFrame, rid_col: str, k: int, view, replay) -> None:
    """Every user cell of one exported/completed table equals the generator (observed) or the native replay of stream
    k (imputed; k = 0: the original, imputed cells empty)."""
    assert [int(x) for x in table[rid_col]] == list(range(len(frame())))
    for col in USER:
        imp = replay[k - 1].get(col, {}) if k else {}
        lev = view.var(col).levels
        for r, text in enumerate(table[col]):
            got = _cell(text, col)
            if r in imp:
                v = imp[r]
                want = (lev[v - 1] if lev is not None else v)
                want = want if col in TEXT else float(want)
            else:
                want = _oracle_value(col, r)
            assert got == want, (k, col, r, got, want)


def _read_text_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def _result_for(s) -> AnalysisResult:
    res = AnalysisResult(kind="mi_pooled_demo", title="pooled", engine=EngineInfo(engine="R", version="4.6.2"),
                         script="", inputs={})
    res.values["imputation_set"] = {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256}
    return res


def _blob(p: Path) -> tuple[str, str, bytes]:
    con = sqlite3.connect(p)
    try:
        sid, sha, blob = con.execute("SELECT id, manifest_sha256, archive FROM imputation_sets").fetchone()
        return sid, sha, bytes(blob)
    finally:
        con.close()


def _set_blob(p: Path, blob: bytes | None = None, sha: str | None = None) -> None:
    con = sqlite3.connect(p)
    try:
        if blob is not None:
            con.execute("UPDATE imputation_sets SET archive = ?", (blob,))
        if sha is not None:
            con.execute("UPDATE imputation_sets SET manifest_sha256 = ?", (sha,))
        con.commit()
    finally:
        con.close()


def _rezip(data: bytes, edit) -> bytes:
    zin = zipfile.ZipFile(io.BytesIO(data))
    members = {i.filename: zin.read(i) for i in zin.infolist()}
    edit(members)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in members.items():
            z.writestr(k, v)
    return buf.getvalue()


# raw ZIP surgery (structure preserved; the low-level effect is confirmed with Python's zipfile in each test)
def _central(data: bytes, name: str) -> int:
    i = data.find(b"PK\x01\x02")
    while i >= 0:
        n, e, c = struct.unpack("<HHH", data[i + 28:i + 34])
        if data[i + 46:i + 46 + n].decode("utf-8") == name:
            return i
        i = data.find(b"PK\x01\x02", i + 46 + n + e + c)
    raise KeyError(name)


def _member_data(data: bytes, name: str) -> tuple[int, int]:
    c = _central(data, name)
    csize, = struct.unpack("<I", data[c + 20:c + 24])
    off, = struct.unpack("<I", data[c + 42:c + 46])
    n, e = struct.unpack("<HH", data[off + 26:off + 30])
    return off + 30 + n + e, csize


def damage(data: bytes, case: str, member: str) -> bytes:
    b = bytearray(data)
    c = _central(data, member)
    if case == "crc":                                   # wrong CRC-32 recorded for intact member bytes
        crc, = struct.unpack("<I", b[c + 16:c + 20])
        b[c + 16:c + 20] = struct.pack("<I", crc ^ 0x5A5A5A5A)
    elif case == "flipped_byte":                       # one stored (compressed) byte changed, structure intact
        start, size = _member_data(data, member)
        b[start + size // 2] ^= 0xFF
    elif case == "truncated_member":                   # the member's compressed stream ends early
        cs, = struct.unpack("<I", b[c + 20:c + 24])
        b[c + 20:c + 24] = struct.pack("<I", max(1, cs // 2))
    elif case == "unsupported_method":
        b[c + 10:c + 12] = struct.pack("<H", 99)
    elif case == "encrypted_flag":
        fl, = struct.unpack("<H", b[c + 8:c + 10])
        b[c + 8:c + 10] = struct.pack("<H", fl | 0x1)
    elif case == "truncated_archive":
        return bytes(b[:-40])
    else:
        raise ValueError(case)
    return bytes(b)


def _low_level_error(data: bytes, member: str):
    """What Python's zipfile itself raises when reading `member` (independent of statexplore)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.read(member)
    except Exception as e:  # noqa: BLE001
        return e
    return None


# ---- native sets ----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def native(tmp_path_factory):
    """A complete native set over user columns named row_id / .imp / .id / größe / stufe / y, and its plain-R replay."""
    from statexplore.mi import engine, missingness
    from statexplore.mi import plan as PL

    tmp = tmp_path_factory.mktemp("v151_store")
    ds = dataset(tmp / "data.csv")
    assert ds.names() == USER                                         # names kept exactly by the importer
    view = missingness.freeze_view(ds, ds.names())
    rec = PL.recommend(view, ["y", "größe", ".id", "stufe"], auxiliaries=["row_id", ".imp"], seed=15121, maxit=3)
    plan = rec.plan.with_m(3, recommended=rec.plan.m)
    s = engine.run(plan, view, tmp / "run", ds=ds)
    replay = _native_replay(plan, view, s.manifest["streams"], tmp / "replay")
    return ds, view, plan, s, replay


pytestmark = pytest.mark.r


# ---- SX150-AUD-020 ------------------------------------------------------------------------------------------------------

def test_SX150_AUD_020_user_row_id_native_set_is_built_sealed_saved_reopened_and_exported(native, tmp_path):
    ds, view, plan, s, replay = native
    assert s.is_complete and s.m == 3 and list(plan.variables) == USER
    assert s.manifest["schema"] == "sx-mi-set/2"
    # the archive (read with zipfile + pyarrow directly): user columns exactly, row ids in their own member
    data = s.to_bytes()
    import pyarrow.parquet as pq

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert "row_ids.bin" in z.namelist()
        tbl = pq.read_table(io.BytesIO(z.read("original.parquet")))
        rid = np.frombuffer(z.read("row_ids.bin"), dtype="<i8")
    assert tbl.column_names == USER                                   # nothing internal in the user namespace
    assert rid.tolist() == list(range(60))                            # original row identity (dataset rows)
    assert [float(x) for x in tbl.column("row_id").to_pylist()] == frame()["row_id"].tolist()
    # completed data: observed cells = generator, imputed cells = native replay; recorded hashes reproduced
    for k in range(1, 4):
        df = s.completed(k)
        t = df.reset_index(drop=True).astype(object).where(df.reset_index(drop=True).notna(), None)
        table = pd.DataFrame({"rid": s.row_ids(), **{c: ["" if v is None else (v if c in TEXT else repr(float(v)))
                                                          for v in t[c]] for c in USER}})
        _check_rows(table, "rid", k, view, replay)
    # seal / atomic save / load with the trust root
    root = s.save(tmp_path / "set.sxmi")
    back = store.load(tmp_path / "set.sxmi", root)
    assert all(back.completed(k).equals(s.completed(k)) for k in range(1, 4))
    # project: save (format 3), reopen through Project.open, replay availability verified, export
    proj = Project(ds)
    raw_before = store.frame_sha256(ds.raw)
    store.attach(proj, s)
    res = _result_for(s)
    proj.results.append(res)
    p = tmp_path / "p.sxp"
    proj.save(p)
    again = Project.open(p)
    rs = store.replay_status(again, s.set_id)
    assert rs["available"] is True and rs["verified"] is True and rs["status"] == "complete"
    got = again.imputation_sets.get(s.set_id)
    assert got.manifest_sha256 == s.manifest_sha256 and got.manifest["original_sha256"] == s.manifest["original_sha256"]
    assert [store.frame_sha256(got.completed(k)) for k in range(1, 4)] == \
        [r["completed_sha256"] for r in s.manifest["imputations"]]
    assert store.frame_sha256(again.dataset.raw) == raw_before        # the original data are never modified
    rec = got.export_long(tmp_path / "long.csv", store.ExportConsent(row_level=True, include_original=True))
    long = _read_text_csv(tmp_path / "long.csv")
    assert list(long.columns) == [".sx_imp", ".sx_id"] + USER
    assert rec["metadata_columns"] == {"imputation": ".sx_imp", "row_id": ".sx_id"}
    for k in range(0, 4):
        _check_rows(long[long[".sx_imp"] == str(k)].reset_index(drop=True), ".sx_id", k, view, replay)


def test_SX150_AUD_020_cancelled_set_with_reserved_names_stays_incomplete_after_save_and_reopen(native, tmp_path):
    import threading

    from statexplore.mi import engine

    ds, view, plan, s, replay = native
    cancel = threading.Event()
    part = engine.run(plan, view, tmp_path / "w", cancel=cancel, ds=ds,
                      progress=lambda info: cancel.set() if info["done"] == 1 else None)
    assert part.status == "incomplete" and part.m == 1 and part.manifest["schema"] == "sx-mi-set/2"
    proj = Project(ds)
    store.attach(proj, part)
    proj.save(tmp_path / "c.sxp")
    back = Project.open(tmp_path / "c.sxp").imputation_sets.get(part.set_id)
    assert back.status == "incomplete" and not back.eligible_for_pooling
    with pytest.raises(MIRefusal) as e:
        back.require_poolable()
    assert e.value.capability_id == "mi.store.incomplete"
    table = back.completed(1)
    assert table.index.tolist() == list(range(60)) and table["row_id"].tolist() == frame()["row_id"].tolist()
    assert back.completed(1).equals(part.completed(1))


def test_SX150_AUD_020_reserved_internal_and_unicode_names_round_trip_exactly(tmp_path):
    """Synthetic chains (no R): names that are internal to pandas / pyarrow / the archive / the R hand-off."""
    from statexplore.core.dataset import Dataset, SourceInfo
    from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
    from statexplore.mi import missingness
    from statexplore.mi import plan as PL

    names = ["row_id", "__index_level_0__", "index", "level_0", ".imp", ".id", "sx_id", "dat", "Ünïcødé ✓", "名前", "y"]
    rng = np.random.default_rng(3)
    df = pd.DataFrame({n: rng.normal(0, 1, 12).round(3) for n in names})
    df.loc[[2, 7], "y"] = np.nan
    ds = Dataset(df, [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.CONTINUOUS) for i, c in enumerate(df)],
                 SourceInfo(path="synthetic.csv", format="csv"))
    view = missingness.freeze_view(ds, names)
    plan = PL.recommend(view, ["y"], auxiliaries=names[:-1]).plan.with_m(2)
    chains = [{"status": "ok", "stream": i + 1, "imputed": {"y": np.array([0.5 + i, -0.25 - i])}} for i in range(2)]
    s = store.build(plan=plan, view=view, chains=chains, status="complete", status_reason="", engine_info={},
                    inputs={}, estimate={}, elapsed_s=0.0)
    back = store.from_bytes(s.to_bytes(), s.manifest_sha256)
    assert list(back.original.columns) == names and back.row_ids().tolist() == list(range(12))
    for k in (1, 2):
        c = back.completed(k)
        for n in names[:-1]:
            assert c[n].tolist() == df[n].tolist()                    # generator values, exact
        assert c["y"].iloc[[2, 7]].tolist() == [0.5 + k - 1, -0.25 - (k - 1)]
    rec = back.export_long(tmp_path / "l.csv", store.ExportConsent(row_level=True))
    long = pd.read_csv(tmp_path / "l.csv", encoding="utf-8")
    assert list(long.columns) == [".sx_imp", ".sx_id"] + names and rec["metadata_columns"]["row_id"] == ".sx_id"
    assert long[".imp"].tolist() == df[".imp"].tolist() * 2 and long[".id"].tolist() == df[".id"].tolist() * 2


def test_SX150_AUD_020_v150_format3_project_opens_without_downgrade_and_keeps_its_archive(tmp_path):
    """A genuine v1.5.0 project (sx-mi-set/1 archive, pooled result) opens, verifies, saves and exports unchanged."""
    p = tmp_path / "old.sxp"
    shutil.copyfile(FIX / "project.sxp", p)
    before = p.read_bytes()
    sid, sha, blob = _blob(p)
    assert (sid, sha) == (EXPECTED["set_id"], EXPECTED["manifest_sha256"])
    proj = Project.open(p)
    assert p.read_bytes() == before and proj.loaded_version == 3 == EXPECTED["project_format"]
    rs = store.replay_status(proj, sid)
    assert rs["available"] and rs["verified"]
    s = proj.imputation_sets.get(sid)
    assert s.manifest["schema"] == "sx-mi-set/1" and s.manifest_sha256 == EXPECTED["manifest_sha256"]
    assert s.manifest["original_sha256"] == EXPECTED["original_sha256"]
    assert [store.frame_sha256(s.completed(k)) for k in range(1, s.m + 1)] == EXPECTED["completed_sha256"]
    assert s.to_bytes() == blob                                       # schema-1 layout re-serialised byte for byte
    res = next(r for r in proj.results if r.id == EXPECTED["result_id"])
    assert [t["qbar"] for t in res.values["mi_pooled"]["terms"]] == [t["qbar"] for t in EXPECTED["pooled"]]
    # save (no silent downgrade, no rewrite of the stored archive), reopen
    proj.save(tmp_path / "saved.sxp")
    assert _blob(tmp_path / "saved.sxp") == (sid, sha, blob)
    again = Project.open(tmp_path / "saved.sxp")
    assert again.loaded_version == 3 and [r.id for r in again.results] == [r.id for r in proj.results]
    # export of the v1.5.0 set: user columns .imp / .id kept, metadata under collision-free names
    rec = s.export_long(tmp_path / "long.csv", store.ExportConsent(row_level=True, include_original=True))
    long = _read_text_csv(tmp_path / "long.csv")
    assert list(long.columns) == [".sx_imp", ".sx_id"] + EXPECTED["variables"]
    assert rec["metadata_columns"] == {"imputation": ".sx_imp", "row_id": ".sx_id"} and "metadata_note" in rec
    orig = frame(row_id=False)
    for k in range(0, s.m + 1):
        part = long[long[".sx_imp"] == str(k)]
        assert [float(x) for x in part[".imp"]] == orig[".imp"].tolist()      # user .imp (complete) unchanged
        obs = orig[".id"].notna().to_numpy()
        assert part[".id"].to_numpy()[obs].tolist() == orig[".id"][obs].tolist()
        assert [int(x) for x in part[".sx_id"]] == list(range(60))


def test_SX150_AUD_020_positive_control_older_projects_open_unchanged_without_dropped_data(tmp_path):
    """v1.0 / v1.3.x / v1.4.x-era project fixtures: open read-only, no imputation sets, save-as keeps format 2 and every
    result, variable and data row (the source file is never touched)."""
    from statexplore.core import persistence

    fixtures = sorted(p for p in (Path(__file__).parent / "fixtures").rglob("*.sxp")
                      if not {"v151", "v171"} & set(p.parts))      # those are written by v1.5.0 and v1.7.0: newer formats
    assert len(fixtures) >= 13
    for f in fixtures:
        src = tmp_path / f.name
        shutil.copyfile(f, src)
        before = src.read_bytes()
        proj = Project.open(src)
        assert src.read_bytes() == before and proj.loaded_version <= 2 and len(proj.imputation_sets) == 0, f.name
        out = tmp_path / f"copy_{f.name}"
        proj.save(out, as_copy=True)
        assert persistence.file_version(out) == 2 and src.read_bytes() == before, f.name
        back = Project.open(out)
        assert [r.id for r in back.results] == [r.id for r in proj.results], f.name
        assert list(back.dataset.variables) == list(proj.dataset.variables), f.name
        assert back.dataset.raw.equals(proj.dataset.raw), f.name


# ---- SX150-AUD-021 ------------------------------------------------------------------------------------------------------

def _synthetic(name: str):
    """The auditor's boundary (rounds/remaining/reproduce.py sample_set): a set with matching completed hashes."""
    frame_ = pd.DataFrame({name: [11.0, 22.0], "y": [1.0, np.nan]}, index=pd.Index([0, 1], name="row_id"))
    s = store.ImputationSet({"set_id": "synthetic", "status": "complete", "m_completed": 2, "m_planned": 2,
                             "m_failed": 0, "variables": [{"name": name, "levels": None}, {"name": "y", "levels": None}],
                             "imputations": [{}, {}]}, frame_, np.zeros((2, 2), dtype="int8"), {"y": np.array([1])},
                            [{"y": np.array([2.0])}, {"y": np.array([3.0])}])
    for i in (1, 2):
        s.manifest["imputations"][i - 1]["completed_sha256"] = store.frame_sha256(s.completed(i, verify=False))
    return s


def test_SX150_AUD_021_long_export_never_overwrites_user_imp_and_accepts_user_id(tmp_path):
    c = store.ExportConsent(row_level=True, include_original=True)
    s = _synthetic(".imp")
    rec = s.export_long(tmp_path / "a.csv", c)
    # hand-written oracle: original (0) then imputations 1, 2; user .imp values 11, 22 in every block
    assert (tmp_path / "a.csv").read_bytes() == (b".sx_imp,.id,.imp,y\n0,0,11.0,1.0\n0,1,22.0,\n"
                                                b"1,0,11.0,1.0\n1,1,22.0,2.0\n2,0,11.0,1.0\n2,1,22.0,3.0\n")
    assert rec["metadata_columns"] == {"imputation": ".sx_imp", "row_id": ".id"} and "'.imp'" in rec["metadata_note"]
    s2 = _synthetic(".id")
    rec2 = s2.export_long(tmp_path / "b.csv", c)
    b = pd.read_csv(tmp_path / "b.csv")
    assert list(b.columns) == [".imp", ".sx_id", ".id", "y"] and b[".id"].tolist() == [11.0, 22.0] * 3
    assert b[".imp"].tolist() == [0, 0, 1, 1, 2, 2] and rec2["metadata_columns"]["row_id"] == ".sx_id"
    ind = s2.export_individual(tmp_path / "ind", c)
    i1 = pd.read_csv(tmp_path / "ind" / "imputation_1.csv")
    assert list(i1.columns) == [".sx_id", ".id", "y"] and i1[".id"].tolist() == [11.0, 22.0]
    assert ind["metadata_columns"] == {"row_id": ".sx_id"}
    # positive control: an ordinary column keeps mice's names and the v1.5.0 bytes
    s3 = _synthetic("x")
    rec3 = s3.export_long(tmp_path / "c.csv", store.ExportConsent(row_level=True))
    assert (tmp_path / "c.csv").read_bytes() == \
        b".imp,.id,x,y\n1,0,11.0,1.0\n1,1,22.0,2.0\n2,0,11.0,1.0\n2,1,22.0,3.0\n"
    assert rec3["metadata_columns"] == {"imputation": ".imp", "row_id": ".id"} and "metadata_note" not in rec3


def test_SX150_AUD_021_metadata_names_are_collision_free_for_every_combination():
    f = store.export_metadata_names
    assert f(["x", "y"]) == {"imputation": ".imp", "row_id": ".id"}
    assert f([".imp"]) == {"imputation": ".sx_imp", "row_id": ".id"}
    assert f([".id"]) == {"imputation": ".imp", "row_id": ".sx_id"}
    assert f([".imp", ".id", ".sx_imp", ".sx_id"]) == {"imputation": ".sx_imp_2", "row_id": ".sx_id_2"}
    assert f([".imp", ".sx_imp", ".sx_imp_2", ".sx_imp_3"]) == {"imputation": ".sx_imp_4", "row_id": ".id"}
    for cols in ([".imp", ".id"], [".IMP", ".Id"], ["row_id", ".sx_id"], []):
        got = f(cols)
        assert len(set(got.values())) == 2 and not set(got.values()) & set(cols)


def test_SX150_AUD_021_native_individual_and_long_exports_preserve_every_user_value(native, tmp_path):
    ds, view, plan, s, replay = native
    raw_sha, set_sha = store.frame_sha256(ds.raw), s.manifest_sha256
    for orig in (False, True):
        c = store.ExportConsent(row_level=True, include_original=orig)
        r1 = s.export_long(tmp_path / f"l{orig}.csv", c)
        r2 = s.export_long(tmp_path / f"l{orig}_again.csv", c)               # repeated export: identical bytes
        assert r1["files"] == {f"l{orig}.csv": r2["files"][f"l{orig}_again.csv"]}
        long = _read_text_csv(tmp_path / f"l{orig}.csv")
        assert list(long.columns) == [".sx_imp", ".sx_id"] + USER and r1["include_original"] is orig
        assert sorted(set(long[".sx_imp"])) == (["0", "1", "2", "3"] if orig else ["1", "2", "3"])
        for k in range(0 if orig else 1, 4):
            _check_rows(long[long[".sx_imp"] == str(k)].reset_index(drop=True), ".sx_id", k, view, replay)
        ind = s.export_individual(tmp_path / f"ind{orig}", c)
        assert ind["metadata_columns"] == {"row_id": ".sx_id"} and "'.id'" in ind["metadata_note"]
        assert sorted(ind["files"]) == (["imputation_0_original.csv"] if orig else []) + \
            ["imputation_1.csv", "imputation_2.csv", "imputation_3.csv"]
        for k in range(0 if orig else 1, 4):
            name = "imputation_0_original.csv" if k == 0 else f"imputation_{k}.csv"
            t = _read_text_csv(tmp_path / f"ind{orig}" / name)
            assert list(t.columns) == [".sx_id"] + USER
            _check_rows(t, ".sx_id", k, view, replay)
    assert store.frame_sha256(ds.raw) == raw_sha and s.manifest_sha256 == set_sha      # nothing mutated
    with pytest.raises(MIRefusal) as e:                                                  # consent flow unchanged
        s.export_long(tmp_path / "no.csv", store.ExportConsent(row_level=False))
    assert e.value.capability_id == "mi.store.export_consent" and not (tmp_path / "no.csv").exists()


def test_SX150_AUD_021_educational_code_pools_the_collision_free_long_export_in_fresh_r(native, r_worker, tmp_path):
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from statexplore.mi import edu_binding, results, routes
    from tests import v150_rcode_harness as H

    ds, view, plan, s, replay = native
    spec = routes.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["größe", ".id", "row_id"]}, {})
    rec = routes.run(r_worker, ds, spec, s.completed_all(), results.set_identity(s), workdir=tmp_path / "pool")
    assert rec["status"] == "ok", rec.get("message")
    res = results.pooled_result(rec, s, spec, ds, edu_binding.edu_values(plan, s, spec, ds, rec))
    edu = for_result(res)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, edu.reason
    assert 'mice::as.mids(long, .imp = ".sx_imp", .id = ".sx_id")' in edu.code
    assert 'names(long)[match(c(".imp", ".id", ' in edu.code and '<- c("imp_col", "id_col", ' in edu.code   # mice-reserved
    (tmp_path / "analysis.R").write_bytes(edu.code.encode("utf-8"))
    s.export_long(tmp_path / "imputations_long.csv", store.ExportConsent(row_level=True, include_original=True))
    run = H.run_fresh(tmp_path, PF15["probes"])
    assert run.returncode == 0, run.stderr[-3000:]
    tol = PF15["tolerance"]["closed_form"]                            # the PF15 lm class, unchanged
    terms = rec["terms"]
    k = len(terms)
    assert run.values["m"][0] == s.m == rec["m"]
    est, se, df = (run.values[n][-k:] for n in ("est", "se", "df"))
    for j, t in enumerate(terms):
        for got, want in ((est[j], t["qbar"]), (se[j], t["se"]), (df[j], t["df"])):
            assert abs(got - want) <= max(tol["abs"], tol["rel"] * max(abs(got), abs(want))), (t["term"], got, want)


# ---- SX150-AUD-022 ------------------------------------------------------------------------------------------------------

def _damaged_project(tmp_path: Path, case: str) -> tuple[Path, str]:
    p = tmp_path / f"{case}.sxp"
    shutil.copyfile(FIX / "project.sxp", p)
    sid, sha, blob = _blob(p)
    if case == "member_checksum":                                     # valid ZIP, one member's bytes changed
        bad = _rezip(blob, lambda m: m.__setitem__("imp_0002.bin", bytes([m["imp_0002.bin"][0] ^ 0x01])
                                                     + m["imp_0002.bin"][1:]))
        _set_blob(p, bad)
    elif case == "flipped_byte":                                      # raw corruption inside a compressed member
        _set_blob(p, damage(blob, "flipped_byte", "original.parquet"))
    elif case == "trust_root":                                        # archive intact, recorded root changed
        _set_blob(p, sha=("0" if sha[0] != "0" else "1") + sha[1:])
    elif case == "not_an_archive":
        _set_blob(p, b"not a zip")
    return p, sid


@pytest.mark.parametrize("case", ["member_checksum", "flipped_byte", "trust_root", "not_an_archive"])
def test_SX150_AUD_022_project_open_never_advertises_replay_for_a_damaged_set(tmp_path, case):
    p, sid = _damaged_project(tmp_path, case)
    stored = _blob(p)
    # independent oracle: the stored bytes really are damaged (or the root really differs)
    if case == "trust_root":
        with zipfile.ZipFile(io.BytesIO(stored[2])) as z:
            assert z.testzip() is None and hashlib.sha256(z.read("manifest.json")).hexdigest() != stored[1]
    elif case == "member_checksum":
        with zipfile.ZipFile(io.BytesIO(stored[2])) as z:
            mf = json.loads(z.read("manifest.json"))
            assert hashlib.sha256(z.read("imp_0002.bin")).hexdigest() != mf["members"]["imp_0002.bin"]["sha256"]
    else:
        assert _low_level_error(stored[2], "original.parquet") is not None
    proj = Project.open(p)                                            # the project itself opens
    assert sid in proj.imputation_sets.entries and any(r.id == EXPECTED["result_id"] for r in proj.results)
    rs = store.replay_status(proj, sid)
    assert rs["available"] is False and rs["verified"] is False
    assert rs["capability_id"] == "mi.store.integrity" and "integrity" in rs["reason"]
    assert rs["recorded_status"] == "complete"                        # the history is kept and shown with its reason
    with pytest.raises(MIRefusal) as e:
        proj.imputation_sets.get(sid)
    assert e.value.capability_id == "mi.store.integrity"
    assert sid not in proj.imputation_sets._cache                     # nothing partial is kept
    # saving keeps the damaged entry and the result exactly (never rewritten, never deleted)
    proj.save(tmp_path / "resaved.sxp")
    assert _blob(tmp_path / "resaved.sxp") == stored
    back = Project.open(tmp_path / "resaved.sxp")
    assert store.replay_status(back, sid)["available"] is False and any(r.id == EXPECTED["result_id"] for r in back.results)


def test_SX150_AUD_022_positive_control_intact_copy_is_verified_and_available(tmp_path):
    p, sid = _damaged_project(tmp_path, "intact")
    rs = store.replay_status(Project.open(p), sid)
    assert rs["available"] is True and rs["verified"] is True and rs["manifest_sha256"] == EXPECTED["manifest_sha256"]


def test_SX150_AUD_022_in_memory_table_with_invalid_bytes_is_not_available():
    """The auditor's reproduction (rounds/remaining/reproduce.py): ProjectSets.read of an invalid archive."""
    con = sqlite3.connect(":memory:")
    con.execute(store.PROJECT_TABLE_DDL)
    con.execute("INSERT INTO imputation_sets VALUES (?,?,?,?,?,?)", (0, "bad", "0" * 64, "complete", b"not a zip", None))
    ps = store.ProjectSets.read(con)
    rs = ps.replay_status("bad")
    assert rs["available"] is False and rs["capability_id"] == "mi.store.integrity" and rs["verified"] is False
    assert len(ps) == 1 and ps.entries["bad"].archive == b"not a zip"


# ---- SX150-AUD-023 ------------------------------------------------------------------------------------------------------

CASES_023 = [("crc", "manifest.json"), ("crc", "original.parquet"), ("crc", "imp_0001.bin"),
             ("flipped_byte", "manifest.json"), ("flipped_byte", "chains.json"), ("truncated_member", "original.parquet"),
             ("truncated_member", "manifest.json"), ("unsupported_method", "states.bin"),
             ("encrypted_flag", "where.json"), ("truncated_archive", "manifest.json")]


@pytest.mark.parametrize("source", ["v150_schema1", "native_schema2"])
@pytest.mark.parametrize("case,member", CASES_023, ids=[f"{c}-{m}" for c, m in CASES_023])
def test_SX150_AUD_023_damaged_zip_members_are_typed_refusals_with_no_partial_state(request, source, case, member):
    if source == "v150_schema1":
        _, sha, good = _blob(FIX / "project.sxp")
    else:
        s = request.getfixturevalue("native")[3]
        sha, good = s.manifest_sha256, s.to_bytes()
    bad = damage(good, case, member)
    low = _low_level_error(bad, member)                               # oracle: Python's zipfile fails on these bytes
    assert low is not None and not isinstance(low, MIRefusal), (case, member)
    assert isinstance(low, (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError)), repr(low)
    for root in (sha, None):
        with pytest.raises(MIRefusal) as e:
            store.from_bytes(bad, root)
        assert e.value.capability_id == "mi.store.integrity" and e.value.reason
    ps = store.ProjectSets()
    ps.entries["x"] = store.StoredSet("x", sha, "complete", bad)
    with pytest.raises(MIRefusal):
        ps.get("x")
    assert "x" not in ps._cache and ps.replay_status("x")["available"] is False
    # positive control: the undamaged archive reads and verifies
    assert _low_level_error(good, member) is None
    assert store.from_bytes(good, sha).manifest_sha256 == sha


def test_SX150_AUD_023_auditor_stored_member_crc_case_is_a_typed_refusal():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json", b"known_payload")
    bad = buf.getvalue().replace(b"known_payload", b"broken_payload"[:13], 1)
    with pytest.raises(zipfile.BadZipFile):                           # oracle: zipfile itself reports the bad CRC
        zipfile.ZipFile(io.BytesIO(bad)).read("manifest.json")
    with pytest.raises(MIRefusal) as e:
        store.from_bytes(bad)
    assert e.value.capability_id == "mi.store.integrity" and "CRC" in e.value.detail
