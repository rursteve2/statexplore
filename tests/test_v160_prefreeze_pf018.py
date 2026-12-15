"""PF v0.18.0 (handoff 10): reproducible assembly of the append-only private library and its public-1 derivative by
tools/pf018/build_pf018.py, its verifier and pins (tools/pf018/*.sha256, f160_rules.PF018_SHA256).

The rebuild tests need the PRIVATE v0.17.0 parent (SX_PF017_PRIVATE, else the v1.5.1 qualification input location);
the public-1 rebuild also needs the private identity file (SX_PRIVACY_IDENTITY_FILE). Without them they are declared
skips; the pins and the source-input check run everywhere."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import os
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PF = ROOT / "tools" / "pf018"
PARENT = Path(os.environ.get("SX_PF017_PRIVATE",
                             "E:/sx_v151_work/fq/inputs/StatExplore_Permanent_Fixtures_v0.17.0.zip"))
IDENTITY = os.environ.get("SX_PRIVACY_IDENTITY_FILE", "")


def _load(name, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


B = _load("build_pf018", PF / "build_pf018.py")
V = _load("verify_pf018", PF / "verify_pf018.py")


def _pin(name):
    return (PF / name).read_text(encoding="utf-8").split()[0]


def test_PF018_source_inputs_pinned_and_unchanged():
    """The campaign folders the pinned archive was assembled from are exactly the tree's tests/fixtures/v160."""
    base = ROOT / "tests" / "fixtures" / "v160"
    want = dict(ln.split("  ", 1)[::-1] for ln in (PF / "source_inputs.sha256").read_text(encoding="utf-8").splitlines()
                if ln)
    got = {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
           for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}
    assert got == want, sorted(set(got.items()) ^ set(want.items()))[:5]


def test_PF018_pins_agree_with_the_runner_rule():
    sys.path.insert(0, str(ROOT / "tools" / "fq160"))
    import f160_rules as R

    assert R.PF018_SHA256 == _pin("expected_zip.sha256") and R.PF018_PUBLIC_SHA256 == _pin("expected_public_zip.sha256")
    assert R.ARCHIVES["pf018"] == B.PRIVATE_NAME and R.ARCHIVES["pf018_public"] == B.PUBLIC_NAME
    assert "R.PF018_SHA256" in (ROOT / "tools" / "fq160" / "bind_f160.py").read_text(encoding="utf-8")
    assert B.PARENT_SHA256 == _pin("../pf017/expected_zip.sha256")


def test_PF018_inventory_lists_every_id_and_never_fills_gaps(tmp_path):
    src = {"PF105_x": {"README.md": b"r", "contract.json": b"{}", "data.csv": b"a\n1\n", "gen_pf105.py": b"",
                       "expected.json": b"{}", "oracle_pf105.py": b""},
           "PF127_y": {"README.md": b"r"}, "X01_EXPORT": {"README.md": b"r"}}
    rows = B.inventory(src)
    assert [r["pf"] for r in rows if r["folder"]] == ["PF105", "PF127", "PF129"]
    assert {r["pf"] for r in rows} == {f"PF{i}" for i in range(105, 131)}
    absent = {r["pf"] for r in rows if r["status"] == "ABSENT"}
    assert "PF128" in absent and "PF105" not in absent and all(r[c] == "GAP" for r in rows if r["status"] == "ABSENT"
                                                               for c in B.COMPONENTS)
    r105 = next(r for r in rows if r["pf"] == "PF105")
    assert r105["verifier"] == "GAP" and r105["acceptance_addendum"] == "GAP" and r105["status"] == "PRESENT_WITH_GAPS"
    assert r105["manifest"].startswith("generated at assembly") and r105["generator"].startswith("present")
    with pytest.raises(B.Refusal):
        B.pf_of("PF131_new")
    bad = tmp_path / "p.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("StatExplore_Permanent_Fixtures_v0.17.0/a.txt", b"x")
    with pytest.raises(B.Refusal, match="accepted private"):
        B.read_parent(bad)                       # adverse: only the accepted private parent is a valid parent


@pytest.mark.skipif(not PARENT.is_file(), reason="declared skip: private PF v0.17.0 parent not available (SX_PF017_PRIVATE)")
def test_PF018_private_rebuild_is_byte_identical_and_append_only(tmp_path):
    out1, out2 = tmp_path / "a", tmp_path / "b"
    assert B.main(["--parent", str(PARENT), "--out", str(out1)]) == 0
    assert B.main(["--parent", str(PARENT), "--out", str(out2)]) == 0
    a, b = (out1 / B.PRIVATE_NAME).read_bytes(), (out2 / B.PRIVATE_NAME).read_bytes()
    assert a == b and hashlib.sha256(a).hexdigest() == _pin("expected_zip.sha256")
    with zipfile.ZipFile(io.BytesIO(a)) as z:
        infos = z.infolist()
        assert all(i.date_time == (2026, 12, 15, 0, 0, 0) and i.create_system == 3 for i in infos)
        assert [i.filename for i in infos] == sorted(i.filename for i in infos)
    r = V.verify(out1, PARENT, ROOT, None)
    assert r["parent_members_identical"] == 993 and r["absent_campaigns"] == ["PF121", "PF128", "PF130"]
    assert B.main(["--parent", str(PARENT), "--out", str(out1)]) == 1          # refuses a non-empty output folder


@pytest.mark.skipif(not (PARENT.is_file() and IDENTITY and Path(IDENTITY).is_file()),
                    reason="declared skip: private parent / identity file (SX_PRIVACY_IDENTITY_FILE) not available")
def test_PF018_public_derivative_rebuild_passes_gate_and_verifier(tmp_path):
    out = tmp_path / "p"
    assert B.main(["--parent", str(PARENT), "--out", str(out), "--identity-file", IDENTITY]) == 0
    assert hashlib.sha256((out / B.PUBLIC_NAME).read_bytes()).hexdigest() == _pin("expected_public_zip.sha256")
    assert V.verify(out, PARENT, ROOT, Path(IDENTITY))["public_verified"]
