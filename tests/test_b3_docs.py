"""Beta.3 documentation deliverables (workstream DOCS).

- The acceptance kit builder (tools/make_acceptance_kit.py) ships the manual acceptance guide of the CURRENT candidate
  folder docs/v1.4.0-beta.3/ (before this guide existed it refused: no guide in the candidate folder), and the beta.2
  guide stays in place as history (selected only for candidate beta.2).
- The guide names the candidate, the kit contract and its counts, and embeds no commit hash (the commit is the one
  published for tag v1.4.0-beta.3).
- The beta.3 register generator is reproducible, carries every beta.2 row, and a crosswalk row is COVERED only with
  named evidence that exists (test functions in tests/, check ids in the kit contract).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
B3 = ROOT / "docs" / "v1.4.0-beta.3"
B2 = ROOT / "docs" / "v1.4.0-beta.2"
GUIDE = B3 / "manual_acceptance_v1.4.0.md"


def _kit_tool():
    spec = importlib.util.spec_from_file_location("make_acceptance_kit_b3docs", ROOT / "tools" / "make_acceptance_kit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_kit(tmp_path: Path, monkeypatch, candidate: str | None = None) -> bytes:
    """Runs the real kit builder on a stand-in app folder; the fixture pin is emptied (the fixtures are release data,
    not part of the repository), everything else is the builder's own code path."""
    import statexplore
    from statexplore.acceptance import contract

    monkeypatch.setattr(contract, "PINNED_FIXTURES", {})
    if candidate is not None:
        monkeypatch.setattr(statexplore, "__candidate__", candidate)
    app = tmp_path / "app"
    (app / "_internal" / "statexplore").mkdir(parents=True)
    (app / "StatExplore.exe").write_bytes(b"stand-in")
    (app / "_internal" / "statexplore" / "_build.txt").write_text("commit 000000000000", encoding="utf-8")
    (tmp_path / "fx").mkdir()
    z = _kit_tool().main(app, tmp_path / "fx", tmp_path / "out")
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.endswith("manual_acceptance_v1.4.0.md")]
        assert len(names) == 1, names
        return zf.read(names[0])


def test_b3_docs_kit_builder_ships_the_beta3_guide(tmp_path, monkeypatch):
    import statexplore

    assert (statexplore.__version__, statexplore.__candidate__) == ("1.4.0", "beta.3")
    assert _build_kit(tmp_path, monkeypatch) == GUIDE.read_bytes()


def test_b3_docs_beta2_guide_stays_history_and_is_shipped_only_for_beta2(tmp_path, monkeypatch):
    got = _build_kit(tmp_path, monkeypatch, candidate="beta.2")
    assert got == (B2 / "manual_acceptance_v1.4.0.md").read_bytes()
    t = got.decode("utf-8")
    assert "candidate beta.2" in t and "SX-ACC-1.4.0b2-1" in t and "307 mandatory" in t


def test_b3_docs_guide_names_candidate_contract_and_no_commit_hash():
    t = GUIDE.read_text(encoding="utf-8")
    assert "(candidate beta.3)" in t and '"candidate": "beta.3"' in t and "v1.4.0-beta.3" in t
    assert "SX-ACC-1.4.0b3-1" in t and "330 mandatory" in t and "23 checks of the new case B3" in t
    assert "307 checks and 12 measurements of `SX-ACC-1.4.0b2-1`" in t
    assert not re.search(r"\b[0-9a-f]{40}\b", t), "the guide must not embed a commit hash"
    assert "8f8621a4db7a" not in t and "dd8f909e" not in t and "7d5ee9c0" not in t   # beta.2 identity not reused
    # every B3 kit check is named, in full or as a suffix of its group
    from statexplore.acceptance import contract

    for cid in contract.INVENTORY["B3"]:
        assert cid in t or "`." + cid.split(".", 2)[-1] + "`" in t or "." + cid.split(".", 2)[-1] in t, cid
    # deferrals exactly as approved
    for item in ("44C", "44D", "44E", "44F"):
        assert re.search(item + r"[^|]*\| \*\*DEFERRED — OWNER APPROVED\*\* \(to v1\.8\)", t), item
    assert "Clean-machine / VM qualification | **DEFERRED — OWNER APPROVED**" in t
    assert "kept privately, unqualified and unpublished" in t
    for sec in ("4.9 C23", "4.10 D03", "4.11 B3-ISO-01", "VAL 4 (B2-VAL-O01)"):
        assert sec in t, sec


# ---- registers --------------------------------------------------------------------------------------------------------
def _read(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(encoding="utf-8", newline="")))


@pytest.fixture(scope="module")
def regen(tmp_path_factory):
    """The generator re-run into a scratch folder must reproduce the committed outputs byte for byte."""
    out = tmp_path_factory.mktemp("regs")
    r = subprocess.run([sys.executable, str(B3 / "make_registers.py"), "--out", str(out)], capture_output=True,
                       text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    return out


def test_b3_docs_registers_are_reproducible(regen):
    files = sorted(p.relative_to(regen) for p in regen.rglob("*.csv"))
    assert len(files) == 8, files
    for f in files:
        assert (regen / f).read_bytes() == (B3 / f).read_bytes(), f


def test_b3_docs_registers_carry_every_beta2_row():
    for kind in ("defect_register", "capability_register", "requirements_traceability"):
        old = _read(B2 / f"{kind}_v1.4.0-beta.2.csv")
        new = _read(B3 / f"{kind}_v1.4.0-beta.3.csv")
        ids = [r["id"] for r in new]
        assert len(ids) == len(set(ids)), kind
        assert [r["id"] for r in old] == ids[:len(old)], kind
        for o, n in zip(old, new):
            for k, v in o.items():
                if k not in ("status",):
                    assert n[k] == v, (kind, o["id"], k)


def _test_functions() -> set[str]:
    out = set()
    for f in (ROOT / "tests").glob("test_*.py"):
        for m in re.finditer(r"^(?:    )?def (test_\w+)", f.read_text(encoding="utf-8"), re.M):
            out.add(f"tests/{f.name}::{m.group(1)}")
    return out


def test_b3_docs_crosswalk_covered_only_with_named_existing_evidence():
    from statexplore.acceptance import contract

    funcs = _test_functions()
    kit = {c for v in contract.INVENTORY.values() for c in v}
    seen = 0
    for f in sorted((B3 / "rev4").glob("*.csv")):
        for r in _read(f):
            if r["b3_disposition"] != "COVERED" or r["b2_disposition"] == "COVERED":
                continue
            seen += 1
            named = [x.strip() for x in r["b3_new_tests"].split(" ; ") if x.strip()]
            assert named, (f.name, r["rev4_id"])
            for n in named:
                base = n.split("[")[0]
                assert base in funcs, (f.name, r["rev4_id"], n)
            for k in [x.strip() for x in r["b3_kit_checks"].split(" ; ") if x.strip()]:
                assert k.split(" ")[0] in kit, (f.name, r["rev4_id"], k)
    assert seen == 4          # C23, C42 (capabilities) and A-02 (groups, decisions): PARTIAL at beta.2, COVERED now
