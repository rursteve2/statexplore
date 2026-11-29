"""StatExplore v1.4.0-alpha.2 (Milestone 0 corrective checkpoint): AUD140A1-01.

AUD140A1-01 (independent probe on alpha.1): with pandas 2.2.3 and copy-on-write OFF - a runtime inside the declared
range `pandas>=2.2` - `d.raw["num"].to_numpy()[0] = 9.0` succeeded on a dataset whose raw frame had been "frozen", the
content / view identities stayed the same, and RSession kept the old worker CSV. Root cause: `freeze` set the read-only
flag on the block view only; the imported frame already held writeable aliases of the same memory (the Series in its
item cache, created during import, and the writeable base array under the block view). Correction: a Dataset installs
a private deep copy whose owned buffers are made read-only, and the digest cache requires every array in a buffer's
base chain to be read-only.

These tests run under every supported runtime configuration: the copy-on-write switch is a parameter (pandas 2.x;
pandas >= 3 always has copy-on-write), and the module is run under pandas 2.2.3, 2.3.x and the bundled 3.1.1 (evidence
in docs/v1.4.0-alpha.2). Oracles are independent of the identity cache: the frame is compared with a deep snapshot
taken before the attempt (`DataFrame.equals`) and the digest of an uncached fresh copy. A mutation may be refused or
may replace storage (then the identity and the worker data must follow); changed values under an unchanged identity
always fail.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from statexplore.core import identity
from statexplore.core.dataset import Dataset
from statexplore.core.identity import content_id, values_digest, view_id
from statexplore.core.importers import _infer_meta, import_file

PANDAS3 = int(pd.__version__.split(".")[0]) >= 3


@pytest.fixture(params=[False, True], ids=["cow-off", "cow-on"])
def cow(request):
    """Run the test with pandas copy-on-write off and on (pandas 2.x); pandas >= 3 cannot disable it."""
    if PANDAS3:
        if not request.param:
            pytest.skip("pandas >= 3: copy-on-write is always on")
        yield True
        return
    old = pd.get_option("mode.copy_on_write")
    pd.set_option("mode.copy_on_write", request.param)
    try:
        yield request.param
    finally:
        pd.set_option("mode.copy_on_write", old)


class _Worker:
    alive, generation = True, 1

    def __init__(self):
        self.calls = []

    def run(self, body, **kw):
        self.calls.append(body)
        return SimpleNamespace(versions={"r_version": "CONTROL", "packages": {}}, warnings=[], elapsed=0.0,
                               result={"n_used": 3, "n_excluded": 0, "tables": []})


def _csv_dataset(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    f = tmp_path / "mix.csv"
    f.write_bytes(b"num,cnt,txt\n1.5,1,a\n2.5,2,b\n3.5,3,c\n")
    return import_file(f)


def _typed_dataset(tmp_path):
    """Masked integers, booleans, categoricals and datetimes next to the imported columns (other storage kinds)."""
    base = _csv_dataset(tmp_path)
    df = pd.DataFrame({
        "num": [1.5, 2.5, 3.5],
        "nint": pd.array([1, None, 3], dtype="Int64"),
        "flag": [True, False, True],
        "cat": pd.Categorical(["x", "y", "x"]),
        "when": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
        "txt": pd.array(["a", "b", "c"], dtype="string"),
    })
    return Dataset(df, [_infer_meta(i, n, df[n]) for i, n in enumerate(df.columns)], base.source)


def _new_value(col: pd.Series):
    if isinstance(col.dtype, pd.CategoricalDtype):
        return "y"
    if pd.api.types.is_bool_dtype(col.dtype):
        return False
    if pd.api.types.is_datetime64_any_dtype(col.dtype):
        return pd.Timestamp("1999-12-31")
    if pd.api.types.is_numeric_dtype(col.dtype):
        return 9
    return "z"


def _set(a, v):
    a[0] = v


# Every public way (and the internal block) to reach the values of a column and write into them in place.
ATTEMPTS = {
    "iloc": lambda r, c, v: r.iloc.__setitem__((0, r.columns.get_loc(c)), v),
    "iat": lambda r, c, v: r.iat.__setitem__((0, r.columns.get_loc(c)), v),
    "loc": lambda r, c, v: r.loc.__setitem__((r.index[0], c), v),
    "at": lambda r, c, v: r.at.__setitem__((r.index[0], c), v),
    "series_to_numpy": lambda r, c, v: _set(r[c].to_numpy(), v),
    "series_values": lambda r, c, v: _set(r[c].values, v),
    "series_array": lambda r, c, v: _set(r[c].array, v),
    "np_asarray": lambda r, c, v: _set(np.asarray(r[c]), v),
    "chained_iloc": lambda r, c, v: r[c].iloc.__setitem__(0, v),
    "chained_item": lambda r, c, v: r[c].__setitem__(r.index[0], v),
    "frame_values": lambda r, c, v: r.values.__setitem__((0, r.columns.get_loc(c)), v),
    "frame_to_numpy": lambda r, c, v: r.to_numpy(copy=False).__setitem__((0, r.columns.get_loc(c)), v),
    "block_values": lambda r, c, v: [_set(b.values.reshape(-1) if isinstance(b.values, np.ndarray) else b.values, v)
                                      for b in r._mgr.blocks if c in r.columns[b.mgr_locs.indexer]],
    "fillna_inplace": lambda r, c, v: r[c].fillna(v, inplace=True),
    "replace_inplace": lambda r, c, v: r.replace({c: {r[c].iloc[0]: v}}, inplace=True),
    "column_assign": lambda r, c, v: r.__setitem__(c, r[c].where(r.index != r.index[0], v)),
    "sort_inplace": lambda r, c, v: r.sort_values(c, ascending=False, inplace=True),
}


# A refusal: numpy's read-only error, pandas 2.2's internal AssertionError wrapping it, or a type refusal.
_REFUSALS = (ValueError, TypeError, AssertionError)


def _run(frame, how, col):
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ATTEMPTS[how](frame, col, _new_value(frame[col]))


def _require_effective(snapshot, how, col):
    """Control arm (review F6): the attempt must change an ordinary writeable frame in this pandas mode, else it
    proves nothing and is skipped (e.g. fillna without missing values, chained assignment under copy-on-write)."""
    ctl = snapshot.copy(deep=True)
    try:
        _run(ctl, how, col)
    except _REFUSALS:
        pass
    if ctl.equals(snapshot) and list(ctl.index) == list(snapshot.index):
        pytest.skip(f"{how} does not change a writeable frame here (no-op control)")


def _attempt(d, how, col):
    try:
        _run(d.raw, how, col)
    except _REFUSALS:          # refused: a valid outcome; any other exception is a test error
        pass


def _check_identity_follows_values(d, snapshot, before_c, before_v):
    """Changed values under an unchanged identity is the defect; a refused edit or a re-identified change is fine."""
    changed = not d.raw.equals(snapshot) or list(d.raw.index) != list(snapshot.index)
    assert values_digest(d.raw) == values_digest(d.raw.copy(deep=True)), "cached digest describes other values"
    if changed:
        assert content_id(d) != before_c and view_id(d) != before_v
    else:
        assert content_id(d) == before_c and view_id(d) == before_v
    return changed


@pytest.mark.parametrize("how", sorted(ATTEMPTS))
@pytest.mark.parametrize("col", ["num", "cnt", "txt"])
def test_aud140a1_01_imported_frame_edit_refused_or_reidentified(tmp_path, cow, how, col):
    d = _csv_dataset(tmp_path)
    snapshot = _csv_dataset(tmp_path / "ref").raw           # never d.raw.copy(): pandas 2 copy() clears the item cache
    before_c, before_v = content_id(d), view_id(d)
    _require_effective(snapshot, how, col)
    _attempt(d, how, col)
    _check_identity_follows_values(d, snapshot, before_c, before_v)


@pytest.mark.parametrize("how", sorted(ATTEMPTS))
@pytest.mark.parametrize("col", ["num", "nint", "flag", "cat", "when", "txt"])
def test_aud140a1_01_typed_storage_edit_refused_or_reidentified(tmp_path, cow, how, col):
    try:
        d = _typed_dataset(tmp_path)
        before_c, before_v = content_id(d), view_id(d)
    except identity.IdentityError as e:                    # a storage kind without an identity encoding
        pytest.skip(f"no identity encoding: {e}")
    snapshot = _typed_dataset(tmp_path / "ref").raw
    _require_effective(snapshot, how, col)
    _attempt(d, how, col)
    _check_identity_follows_values(d, snapshot, before_c, before_v)


def test_aud140a1_01_auditor_probe_numpy_alias(tmp_path, cow):
    """The auditor's exact access path: the Series cached by import must not be a writeable alias of the frozen data."""
    d = _csv_dataset(tmp_path)
    a = d.raw["num"].to_numpy()
    assert not a.flags.writeable
    with pytest.raises(ValueError):
        a[0] = 9.0
    assert d.raw.iloc[0, 0] == 1.5


def test_aud140a1_01_alias_made_before_install_cannot_reach_dataset(tmp_path, cow):
    """Edits through the frame (and its arrays) that were handed to the Dataset never reach the installed raw."""
    d0 = _csv_dataset(tmp_path)
    orig = d0.raw.copy(deep=True)
    alias = orig["num"].to_numpy()                          # writeable alias made BEFORE install
    d = Dataset(orig, list(d0.variables.values()), d0.source)
    before = content_id(d)
    if alias.flags.writeable:
        alias[0] = 9.0
    orig.iloc[1, 0] = 8.0
    assert d.raw["num"].tolist() == [1.5, 2.5, 3.5]
    assert content_id(d) == before


def test_aud140a1_01_index_and_columns_are_private_and_frozen(tmp_path, cow):
    """Review F1: DataFrame.copy(deep=True) shares the axes' arrays. An integer index and the column labels of the
    frame handed in (or of the installed frame) can no longer be edited behind the cached identity."""
    base = _csv_dataset(tmp_path)
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0]}, index=pd.Index([10, 11, 12]))
    d = Dataset(df, [_infer_meta(0, "x", df["x"])], base.source)
    c0 = content_id(d)
    for arr in (df.index.to_numpy(), df.columns.to_numpy(), df.index._data, df.columns._data):
        try:
            arr[0] = 99 if arr.dtype.kind in "iu" else "zz"
        except _REFUSALS:
            pass
    assert list(d.raw.index) == [10, 11, 12] and list(d.raw.columns) == ["x"] and content_id(d) == c0
    for arr in (d.raw.index.to_numpy(), d.raw.index._data, d.raw.columns._data):
        if isinstance(arr, np.ndarray):                     # numpy labels: refused
            with pytest.raises(ValueError):
                arr[0] = 77 if arr.dtype.kind in "iu" else "zz"
        else:                                               # Arrow labels (pandas 3): replaced -> re-identified
            try:
                arr[0] = "zz"
            except _REFUSALS:
                pass
    assert list(d.raw.index) == [10, 11, 12]
    if list(d.raw.columns) != ["x"]:
        # a private-buffer relabel leaves pandas' label engine inconsistent: identifying it must fail loudly or give
        # a new identity, never the old one
        try:
            assert content_id(d) != c0
        except KeyError:
            pass
    else:
        assert content_id(d) == c0 and values_digest(d.raw) == values_digest(d.raw.copy(deep=True))


def test_aud140a1_01_unrecognised_storage_is_never_cached(tmp_path, cow):
    """Review F2: a storage kind whose buffers the guard does not know (SparseArray keeps `_sparse_values`) is hashed
    every time, so an in-place edit is re-identified instead of hidden behind a cached digest (fail closed)."""
    base = _csv_dataset(tmp_path)
    sp = pd.DataFrame({"s": pd.arrays.SparseArray([1.0, 0.0, 2.0], fill_value=0.0)})
    d = Dataset(sp, [_infer_meta(0, "s", pd.Series([1.0, 0.0, 2.0], name="s"))], base.source)
    try:
        c0 = content_id(d)
    except identity.IdentityError as e:
        pytest.skip(f"no identity encoding: {e}")
    assert id(d.raw) not in identity._VALUES
    try:
        d.raw["s"].array.sp_values[0] = 9.0
    except _REFUSALS:
        pass
    changed = d.raw["s"].iloc[0] != 1.0
    assert (content_id(d) != c0) == changed
    assert values_digest(d.raw) == values_digest(d.raw.copy(deep=True))


def test_aud140a1_01_installed_buffers_are_owned_and_read_only(tmp_path, cow):
    """Every numpy buffer of an installed frame is read-only along its whole base chain."""
    for d in (_csv_dataset(tmp_path), _typed_dataset(tmp_path)):
        bufs = identity._numpy_buffers(identity._storage(d.raw))
        assert bufs
        for b in bufs:
            assert identity._read_only(b)


def test_aud140a1_01_writeable_base_is_never_cached():
    """A read-only view over a writeable base can still change: such a frame is hashed every time, never cached."""
    base = np.array([[1.0, 2.0, 3.0]])
    fr = pd.DataFrame({"x": [0.0, 0.0, 0.0]})
    blk = fr._mgr.blocks[0]
    blk.values = base[:, :]                                  # a view whose base stays writeable
    blk.values.flags.writeable = False
    first = values_digest(fr)
    assert id(fr) not in identity._VALUES
    base[0, 0] = 7.0
    assert values_digest(fr) != first
    assert values_digest(fr) == values_digest(pd.DataFrame({"x": [7.0, 2.0, 3.0]}))


@pytest.mark.parametrize("how", ["series_to_numpy", "iloc", "column_assign", "chained_iloc"])
def test_aud140a1_01_worker_reloads_exactly_when_values_change(tmp_path, cow, how):
    """Production RSession: after a refused edit the worker and CSV are reused; after a replaced-storage edit the CSV
    is rewritten with the new values and read again (never the old CSV under a changed frame)."""
    from statexplore.analysis.session import RSession

    d = _csv_dataset(tmp_path)
    w = _Worker()
    s = RSession(w, tmp_path / "session")
    s.ensure_data(d)
    csv = tmp_path / "session" / "data.csv"
    first, n = csv.read_bytes(), len(w.calls)
    snapshot = _csv_dataset(tmp_path / "ref").raw
    _require_effective(snapshot, how, "num")
    _attempt(d, how, "num")
    s.ensure_data(d)
    changed = not d.raw.equals(snapshot)
    if changed:
        assert len(w.calls) > n and csv.read_bytes() != first
        assert s.bound["content_id"] == content_id(d)
    else:
        assert len(w.calls) == n and csv.read_bytes() == first


def test_aud140a1_01_valid_cache_reuse_preserved(tmp_path, cow, monkeypatch):
    """No change: the digest is computed once per installed revision and the worker is not reloaded."""
    from statexplore.analysis.session import RSession

    d = _csv_dataset(tmp_path)
    content_id(d)
    assert id(d.raw) in identity._VALUES
    calls = []
    real = identity._column_bytes
    monkeypatch.setattr(identity, "_column_bytes", lambda *a: calls.append(1) or real(*a))
    for _ in range(3):
        content_id(d)
        view_id(d)
        d.raw["num"].to_numpy()                               # reads do not invalidate
        d.raw.iloc[0, 0]
    assert calls == []
    w = _Worker()
    s = RSession(w, tmp_path / "session")
    s.ensure_data(d)
    n = len(w.calls)
    s.ensure_data(d)
    assert len(w.calls) == n


def test_aud140a1_01_replacing_raw_is_reidentified(tmp_path, cow):
    """The supported way to change data (install a modified copy) changes the identity and reloads the worker."""
    from statexplore.analysis.session import RSession

    d = _csv_dataset(tmp_path)
    w = _Worker()
    s = RSession(w, tmp_path / "session")
    s.ensure_data(d)
    before, n = content_id(d), len(w.calls)
    r = d.raw.copy()
    r.iloc[0, 0] = 9.0
    d.raw = r
    s.ensure_data(d)
    assert content_id(d) != before and len(w.calls) > n
    assert "9" in (tmp_path / "session" / "data.csv").read_text().splitlines()[1]


# ==== source-to-build provenance (tools/sx_provenance.py, packaging/build.py _build.json) ================================

def _prov():
    import importlib
    import sys
    from pathlib import Path

    tools = str(Path(__file__).resolve().parents[1] / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    return importlib.import_module("sx_provenance")


def test_provenance_tree_digest_rules():
    p = _prov()
    a = [("src/statexplore/a.py", b"x = 1\n"), ("src/statexplore/r/w.R", b"1\n")]
    d, n = p.tree_digest(a)
    assert n == 2
    assert p.tree_digest(list(reversed(a)))[0] == d                          # order independent
    assert p.tree_digest([("src/statexplore/a.py", b"x = 1\r\n"), a[1]])[0] == d   # CRLF checkout = same source
    noise = a + [("src/statexplore/__pycache__/a.cpython-311.pyc", b"\0"), ("src/statexplore/_build.txt", b"c"),
                 ("src/statexplore/_build.json", b"{}"), ("tests/t.py", b"t"), ("README.md", b"r")]
    assert p.tree_digest(noise) == (d, 2)                                    # caches, build records, non-src ignored
    assert p.tree_digest([("src/statexplore/a.py", b"x = 2\n"), a[1]])[0] != d    # one byte of source differs
    assert p.tree_digest(a + [("src/statexplore/extra.py", b"")])[0] != d        # an added (e.g. untracked) file


def _fake_release(tmp_path, files, record, comment=b"c" * 40):
    import json
    import zipfile

    tmp_path.mkdir(parents=True)
    sz = tmp_path / "src.zip"
    with zipfile.ZipFile(sz, "w") as z:
        z.comment = comment
        for rel, data in files:
            z.writestr(f"statexplore-x/{rel}", data)
    port = tmp_path / "StatExplore"
    (port / "_internal" / "statexplore").mkdir(parents=True)
    (port / "_internal" / "statexplore" / "_build.json").write_text(json.dumps(record), encoding="utf-8")
    (port / "_internal" / "statexplore" / "_build.txt").write_text(f"commit {record['commit'][:12]}", encoding="utf-8")
    return sz, port


def test_provenance_verify_pass_and_fail(tmp_path):
    p = _prov()
    files = [("src/statexplore/a.py", b"x = 1\n"), ("README.md", b"r")]
    d, n = p.tree_digest(files)
    good = {"schema": 1, "commit": "c" * 40, "clean": True, "dirty_paths": [], "src_digest": d, "src_files": n}
    sz, port = _fake_release(tmp_path / "ok", files, good)
    out = p.verify(sz, port, None)
    assert out["ok"], out["checks"]
    # the archive's source differs from what was compiled
    sz, port = _fake_release(tmp_path / "src", [("src/statexplore/a.py", b"x = 2\n")], good)
    out = p.verify(sz, port, None)
    assert not out["ok"] and {c["check"] for c in out["checks"] if c["result"] == "FAIL"} == {"source.digest_equals_build"}
    # a dirty build, and a build of another commit, never pass
    sz, port = _fake_release(tmp_path / "dirty", files, dict(good, clean=False, dirty_paths=["?? src/statexplore/x.py"]))
    assert not p.verify(sz, port, None)["ok"]
    sz, port = _fake_release(tmp_path / "other", files, dict(good, commit="d" * 40))
    fails = {c["check"] for c in p.verify(sz, port, None)["checks"] if c["result"] == "FAIL"}
    assert fails == {"source.commit_equals_build"}
    # no recorded digest and no repository: the relation cannot be shown -> FAIL, never a silent PASS
    sz, port = _fake_release(tmp_path / "old", files, {"commit": "c" * 40, "clean": True})
    assert not p.verify(sz, port, None)["ok"]


def test_provenance_rejects_empty_and_hostile_inputs(tmp_path):
    """Review F3/F4: zero program files never PASS (also for a root-level archive layout), and a zip comment or build
    commit that is not a hex commit id is a FAIL and is never handed to git."""
    import zipfile

    p = _prov()
    d0, _ = p.tree_digest([])
    empty = {"schema": 1, "commit": "c" * 40, "clean": True, "dirty_paths": [], "src_digest": d0, "src_files": 0}
    sz, port = _fake_release(tmp_path / "empty", [("README.md", b"r")], empty)
    out = p.verify(sz, port, None)
    assert not out["ok"] and "source.nonempty" in {c["check"] for c in out["checks"] if c["result"] == "FAIL"}
    root = tmp_path / "root.zip"                                  # entries start at src/: nothing is stripped
    with zipfile.ZipFile(root, "w") as z:
        z.writestr("src/statexplore/a.py", b"x = 1\n")
    with zipfile.ZipFile(root) as z:
        prefix, files = p._zip_files(z)
    assert prefix == "" and p.tree_digest(files)[1] == 1
    files = [("src/statexplore/a.py", b"x = 1\n")]
    d, n = p.tree_digest(files)
    rec = {"schema": 1, "commit": "--remote=x", "clean": True, "dirty_paths": [], "src_digest": d, "src_files": n}
    sz, port = _fake_release(tmp_path / "hostile", files, rec, comment=b"--output=/tmp/x")
    calls = []
    real = p._git
    p._git = lambda *a, **k: calls.append(a) or real(*a, **k)
    try:
        out = p.verify(sz, port, tmp_path)
    finally:
        p._git = real
    assert not out["ok"] and calls == []
    assert {"archive.commit", "build.record"} <= {c["check"] for c in out["checks"] if c["result"] == "FAIL"}


# ==== pandas-2 decimal parsing (found by the alpha.2 full suite under pandas 2.2.3) ======================================

_DECIMALS = ["-0.00723334868841347", "71.7246265795263", "0.1", "2.675", "1e-300", "-1.7976931348623157e308",
             "4.9406564584124654e-324", "123456789.123456789", "0.30000000000000004", "9007199254740993", "+3.5",
             "1.", ".5", "-0", "1E5", "3.0000000000000003", "0.0072333486884134695"]


def test_v140a2_import_parses_decimals_correctly_rounded(tmp_path):
    """Every imported number is the correctly rounded double of its text (= Python float = R's strtod). pandas 2.x
    to_numeric was 1 ulp off for e.g. -0.00723334868841347 (51C), so 23 of 69 fixture CSVs imported other values on
    a pandas-2 source install than on the bundled pandas 3 (and a real-R lme4 log-likelihood differed by 0.014)."""
    import struct

    f = tmp_path / "dec.csv"
    f.write_bytes(("x\n" + "\n".join(_DECIMALS) + "\n").encode("ascii"))
    got = import_file(f).raw["x"].to_numpy()
    bits = [struct.pack("<d", v) for v in got]
    assert bits == [struct.pack("<d", float(t)) for t in _DECIMALS]


def test_v140a2_exact_numeric_keeps_to_numeric_validity():
    from statexplore.core.importers import exact_numeric

    s = pd.Series(["1.5", None, "abc", " 2.25 ", "-0.00723334868841347", "", "inf", "1,000", "1_000", "１２",
                   "True", "0x10", "+.5", "-9223372036854775809"], dtype="string")
    out = exact_numeric(s)
    ref = pd.to_numeric(s, errors="coerce")
    assert out.dtype == "float64" and (out.isna().to_numpy() == ref.isna().to_numpy()).all()
    assert out.iloc[4] == float("-0.00723334868841347") and out.iloc[3] == 2.25
    ok = ref.notna().to_numpy()
    assert all(out[ok].to_numpy()[i] == float(str(t)) for i, t in enumerate(s[ok]))     # every accepted cell exact
    assert exact_numeric(pd.Series([True, False])).tolist() == [1.0, 0.0]
    assert exact_numeric(pd.Series([1.0, None, 3.0], dtype=object)).tolist()[::2] == [1.0, 3.0]
