"""v1.6.0 OWN-160-14 (X03 / INT-151-11 follow-up): identifier-scan gate, sanitized replacement fixtures, identifier-free
current tree.

Controls use a SYNTHETIC identifier. The real-identifier checks read the private identity file named by the environment
variable SX_PRIVACY_IDENTITY_FILE (kept outside the repository; the identifier is never written to any committed file
or report) and are a declared skip without it. Independent oracle for the fixtures: sqlite3 table-by-table comparison
with the v1.3.4 parents (no app code). v1.6.0 kit workstream: the two parents are removed from the tree (OWN-160-14,
ledger docs/v1.6.0/closeout/privacy/REMOVED_FROM_TREE_FIXTURES.csv); the parent comparisons read them from the private
folder named by SX_OWN16014_PARENTS (declared skip without it) and the current tree has NO residual."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import sqlite3
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAN = ROOT / "tests" / "fixtures" / "v160" / "OWN160_14_sanitized"
V134 = Path(os.environ.get("SX_OWN16014_PARENTS", ROOT / "tests" / "fixtures" / "v134"))   # private parents (removed from the tree)
PAIRS = [("StatExplore_Test50_Reproducibility.sxp", "StatExplore_Test50S_Reproducibility.sxp"),
         ("StatExplore_Test52D_Persistence.sxp", "StatExplore_Test52S_Persistence.sxp")]
RESIDUAL: list[str] = []          # v1.6.0 kit workstream: the kit uses 50S / 52S, the two parents are removed from the tree
REMOVED = ROOT / "docs" / "v1.6.0" / "closeout" / "privacy" / "REMOVED_FROM_TREE.csv"
REMOVED_FX = ROOT / "docs" / "v1.6.0" / "closeout" / "privacy" / "REMOVED_FROM_TREE_FIXTURES.csv"


def _parents():
    """The private copies of the removed parents (SHA-256 = the ledger), or a declared skip."""
    import csv

    rows = {r["path"].rsplit("/", 1)[-1]: r["sha256"] for r in csv.DictReader(REMOVED_FX.open(encoding="utf-8"))}
    if not all((V134 / a).is_file() for a, _ in PAIRS):
        pytest.skip("declared skip: SX_OWN16014_PARENTS (private copies of the removed v1.3.4 parents) not set")
    for a, _ in PAIRS:
        assert hashlib.sha256((V134 / a).read_bytes()).hexdigest() == rows[a], a


def _gate():
    spec = importlib.util.spec_from_file_location("identifier_gate", ROOT / "tools/v160_closeout/identifier_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _private_token():
    f = os.environ.get("SX_PRIVACY_IDENTITY_FILE")
    if not f or not Path(f).is_file():
        pytest.skip("declared skip: SX_PRIVACY_IDENTITY_FILE (private identity file) not set on this machine")
    return _gate().S.load_token(f, "allowed_folders")


# ---- the gate: synthetic positive / negative controls -------------------------------------------------------------------
def test_OWN_160_14_gate_self_test_synthetic_controls():
    assert _gate().self_test() == 0


def test_OWN_160_14_gate_cli_fails_on_hit_passes_clean_and_fails_closed(tmp_path, capsys):
    g = _gate()
    tok = "Vbnmq42"
    ident = tmp_path / "identity.json"
    ident.write_bytes(json.dumps({"allowed_folders": [tok]}).encode())
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("r/result.json", json.dumps({"code": f"setwd('C:/Users/{tok}/AppData/Local/Temp')"}))
    hit = tmp_path / "assets_hit.zip"
    with zipfile.ZipFile(hit, "w") as z:
        z.writestr("capture.zip", inner.getvalue())
    clean = tmp_path / "clean.txt"
    clean.write_bytes(b"C:/data/x.csv")
    rep = tmp_path / "rep.json"
    assert g.main(["--identity-file", str(ident), "--report", str(rep), str(hit), str(clean)]) == 1
    text = rep.read_text(encoding="utf-8") + capsys.readouterr().out
    assert tok.lower() not in text.lower()                          # the report never names the identifier
    r = json.loads(rep.read_text(encoding="utf-8"))
    assert r["verdict"] == "FAIL" and r["unexpected_hit_assets"] == ["assets_hit.zip"]
    assert any(h["member"].endswith("capture.zip!r/result.json") for h in r["hits"])
    assert g.main(["--identity-file", str(ident), str(clean)]) == 0
    assert g.main(["--identity-file", str(ident)]) == 2                                 # no assets: not a pass
    assert g.main(["--identity-file", str(ident), str(tmp_path / "missing.zip")]) == 2
    lst = tmp_path / "assets.txt"
    lst.write_bytes(f"# public assets\n{clean}\n{hit}\n".encode())
    assert g.main(["--identity-file", str(ident), "--list", str(lst)]) == 1
    assert g.main(["--identity-file", str(ident), "--list", str(lst), "--expect-residual", "assets_hit.zip"]) == 0


# ---- the sanitized replacement fixtures ---------------------------------------------------------------------------------
def _tables(p: Path) -> dict:
    con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    try:
        names = [r[0] for r in con.execute("select name from sqlite_master where type='table' order by name")]
        return {n: con.execute(f"select * from '{n}' order by rowid").fetchall() for n in names}
    finally:
        con.close()


@pytest.mark.parametrize("parent,child", PAIRS)
def test_OWN_160_14_sanitized_fixture_differs_only_in_import_path_prefix(parent, child):
    _parents()
    a, b = _tables(V134 / parent), _tables(SAN / child)
    assert list(a) == list(b)
    for t in a:
        if t != "meta":
            assert a[t] == b[t], t
    ma, mb = dict(a["meta"]), dict(b["meta"])
    assert set(ma) == set(mb) and all(ma[k] == mb[k] for k in ma if k != "source")
    sa, sb = json.loads(ma["source"]), json.loads(mb["source"])
    assert {k: v for k, v in sa.items() if k != "path"} == {k: v for k, v in sb.items() if k != "path"}
    assert sb["path"].startswith("C:\\StatExplore\\fixtures\\") and "Users" not in sb["path"]
    assert sa["path"].split("\\")[-1] == sb["path"].split("\\")[-1]                   # file name kept
    assert sa["path"].split("\\Documents\\", 1)[1] == sb["path"].split("\\fixtures\\", 1)[1]
    sums = dict(reversed(line.split("  ./")) for line in (SAN / "SHA256SUMS.txt").read_text().splitlines())
    assert sums[child] == hashlib.sha256((SAN / child).read_bytes()).hexdigest()


def test_OWN_160_14_sanitized_fixtures_open_with_the_same_history():
    from statexplore.core.project import Project

    _parents()

    for parent, child in PAIRS:
        p, q = Project.open(V134 / parent), Project.open(SAN / child)
        assert [r.to_dict() if hasattr(r, "to_dict") else r.id for r in p.results] == \
            [r.to_dict() if hasattr(r, "to_dict") else r.id for r in q.results]
        assert [(s.id, s.signature, len(s.rows)) for s in p.searches] == [(s.id, s.signature, len(s.rows))
                                                                           for s in q.searches]
        assert p.dataset.source.sha256 == q.dataset.source.sha256 and p.dataset.n_rows == q.dataset.n_rows


# ---- the real identifier (private identity file) -------------------------------------------------------------------------
def test_OWN_160_14_current_tree_has_the_identifier_only_in_the_declared_kit_originals():
    """Every tracked file of this work tree (the public source / source ZIP content) is clean, except the two v1.3.4
    fixtures still pinned by the acceptance kit (declared residual: the gate fails if they become clean without
    being undeclared, or if anything else carries the identifier). Positive control: the residuals ARE found."""
    tok = _private_token()
    g = _gate()
    files = g.tracked_files(ROOT)
    assert len(files) > 1000
    rep = g.run_gate(tok, [(p, p.relative_to(ROOT).as_posix()) for p in files if p.is_file()], set(RESIDUAL))
    assert rep["verdict"] == "PASS", (rep["unexpected_hit_assets"], rep["declared_residual_without_hit"], rep["errors"])
    assert sorted({h["asset"] for h in rep["hits"]}) == sorted(RESIDUAL) == []        # v1.6.0: no residual left
    if all((V134 / a).is_file() for a, _ in PAIRS):                               # positive control: the parents ARE found
        rp = g.run_gate(tok, [(V134 / a, a) for a, _ in PAIRS], {a for a, _ in PAIRS})
        assert rp["verdict"] == "PASS" and sorted({h["asset"] for h in rp["hits"]}) == sorted(a for a, _ in PAIRS)
    for rel in ("tests/test_v134.py", "tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test50S_Reproducibility.sxp",
                "tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp"):
        assert any(a["asset"] == rel and a["hits"] == 0 for a in rep["per_asset"]), rel


def test_OWN_160_14_removed_kit_fixtures_are_ledgered():
    """v1.6.0 kit workstream: the two v1.3.4 parents are gone from the tree, ledgered with their SHA-256 and replaced in the
    kit pin (SX-ACC-1.6.0-1) by the sanitized 50S / 52S."""
    import csv

    from statexplore.acceptance import contract

    rows = list(csv.DictReader(REMOVED_FX.open(encoding="utf-8")))
    assert [r["path"].rsplit("/", 1)[-1] for r in rows] == [a for a, _ in PAIRS]
    for r, (a, b) in zip(rows, PAIRS):
        assert r["action"] == "REMOVED_FROM_TREE" and not (ROOT / r["path"]).exists()
        assert contract.SUPERSEDED_FIXTURES[b] == (a, r["sha256"]) and b in contract.PINNED_FIXTURES and a not in contract.PINNED_FIXTURES
    note = ROOT / "tests" / "fixtures" / "v134" / "FIXTURES_REMOVED_OWN-160-14.txt"
    assert all(r["sha256"] in note.read_text(encoding="utf-8") for r in rows)


def test_OWN_160_14_removed_alpha_archives_are_ledgered():
    import csv

    rows = list(csv.DictReader(REMOVED.open(encoding="utf-8")))
    assert len(rows) == 4 and all(r["action"] == "REMOVED_FROM_TREE" for r in rows)
    for r in rows:
        assert not (ROOT / r["path"]).exists()
        note = (ROOT / r["path"]).parent / "ARCHIVE_REMOVED_OWN-160-14.txt"
        assert r["sha256"] in note.read_text(encoding="utf-8")
