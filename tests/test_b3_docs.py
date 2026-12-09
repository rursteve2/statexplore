"""Beta.3 documentation deliverables (workstream DOCS).

- The acceptance kit builder (tools/make_acceptance_kit.py) ships the manual acceptance guide of the CURRENT candidate
  folder docs/v1.4.0-beta.3/ (before this guide existed it refused: no guide in the candidate folder), and the beta.2
  guide stays in place as history (selected only for candidate beta.2).
- The guide names the candidate, the kit contract and its counts, and embeds no commit hash (the commit is the one
  published for tag v1.4.0-beta.3).
- The beta.3 register generator is reproducible, carries every beta.2 row, and a crosswalk row is COVERED only with
  named evidence that exists (test functions in tests/, check ids in the kit contract). BETA3-AUD-04 / -05 / -08: no
  row is COVERED before its final evidence, every cited id of the eight CSVs exists, the request's gate row is derived.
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


REGISTERS = ("defect_register_v1.4.0-beta.3.csv", "capability_register_v1.4.0-beta.3.csv",
             "requirements_traceability_v1.4.0-beta.3.csv")
NODE = re.compile(r"((?:qa/ata_adapter/)?tests/[\w/]+\.py)((?:::[A-Za-z_][\w*]*)*)")
PATH = re.compile(r"(?<![\w/\\.])((?:src|tests|docs|tools|qa|packaging|scripts)/[\w./\-]+)")


def _gen():
    spec = importlib.util.spec_from_file_location("make_registers_b3_docs", B3 / "make_registers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _eight() -> list[tuple[str, dict]]:
    """(file name, row) of the three registers and the five Rev4 crosswalks."""
    out = [(f, r) for f in REGISTERS for r in _read(B3 / f)]
    return out + [(f"rev4/{p.name}", r) for p in sorted((B3 / "rev4").glob("*.csv")) for r in _read(p)]


_DEFS: dict[str, set[str] | None] = {}


def _defs(rel: str) -> set[str] | None:
    """Names defined in a test file (functions, classes, methods), None when the file does not exist."""
    import ast

    if rel not in _DEFS:
        f = ROOT / rel
        _DEFS[rel] = None if not f.is_file() else {
            n.name for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    return _DEFS[rel]


def _kit_ids() -> set[str]:
    from statexplore.acceptance import contract

    return {c for v in contract.INVENTORY.values() for c in v} | {m for v in contract.MEASUREMENTS.values() for m in v}


def _kit_cited(cell: str, prefixes: list[str]) -> list[str]:
    rx = re.compile(r"(?<![\w.\-/])((?:%s)\.[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_*\-]+)*\*?)" % "|".join(map(re.escape, prefixes)))
    return [m.group(1).rstrip(".") for m in rx.finditer(cell)]


def test_b3_docs_every_cited_id_exists():
    """BETA3-AUD-08: every test node (tests/ and qa/ata_adapter/tests/), kit check / measurement id and repository
    path cited anywhere in the eight register / crosswalk CSVs exists (the audited guard checked 4 crosswalk rows). A
    carried historical field that cites a missing path is allowed only with an erratum naming it and an existing
    replacement in the row's beta3_rationale (historical fields stay byte for byte)."""
    kit = _kit_ids()
    prefixes = sorted({k.split(".")[0] for k in kit}, key=len, reverse=True)
    errata = getattr(_gen(), "ERRATA", {})      # (the audited generator had none)
    for rid, text in errata.items():       # every erratum names a replacement that exists
        m = re.search(r"; the (?:file|test) is (\S+?)\.?$", text)
        assert m, rid
        f, _, name = m.group(1).partition("::")
        assert (ROOT / f).is_file() and (not name or name in _defs(f)), (rid, m.group(1))
    bad, n_nodes, n_kit, n_paths = [], 0, 0, 0
    for name, r in _eight():
        rid = r.get("id") or r.get("rev4_id")
        for col, cell in r.items():
            if not cell or col is None:
                continue
            for m in NODE.finditer(cell):
                n_nodes += 1
                defs = _defs(m.group(1))
                if defs is None:
                    bad.append((name, rid, col, m.group(0)))
                    continue
                for part in [x for x in m.group(2).split("::") if x]:
                    stem = part.split("[")[0]
                    ok = any(d.startswith(stem.rstrip("*")) for d in defs) if stem.endswith("*") else stem in defs
                    if not ok and m.group(0) not in errata.get(rid, ""):
                        bad.append((name, rid, col, m.group(0)))
            for k in _kit_cited(cell, prefixes):
                n_kit += 1
                if k not in kit and not (k.endswith("*") and any(x.startswith(k.rstrip("*")) for x in kit)):
                    bad.append((name, rid, col, k))
            for m in PATH.finditer(cell):
                path = m.group(1).rstrip(".,;:)")
                if path.endswith(".py") and path.startswith(("tests/", "qa/ata_adapter/tests/")) or "*" in path \
                        or "<" in path:
                    continue
                n_paths += 1
                if (ROOT / path).exists() or (ROOT / "qa" / "ata_adapter" / path).exists() \
                        or any((ROOT / path).parent.glob((ROOT / path).name + "*")):
                    continue
                if path not in errata.get(rid, ""):
                    bad.append((name, rid, col, path))
    assert n_nodes > 1500 and n_kit > 300 and n_paths > 200, (n_nodes, n_kit, n_paths)    # the scan is not vacuous
    assert not bad, bad[:20]


def test_b3_docs_no_row_is_covered_before_its_final_evidence():
    """BETA3-AUD-04: while FINAL_COMMIT and the suite / kit / ATA results are PENDING no crosswalk row is COVERED and no
    verification reads "executed and passed"; a row with nothing checkable says so. (Red at ad0010f: 211 COVERED rows,
    21 "executed and passed at PENDING".)"""
    g = _gen()
    rows = [r for p in sorted((B3 / "rev4").glob("*.csv")) for r in _read(p)]
    assert len(rows) == 218       # 82 + 40 + 40 + 27 + 29
    if g.FINAL_COMMIT == g.PENDING:
        assert not [r["rev4_id"] for r in rows if r["b3_disposition"] == "COVERED"]
        assert not [r["rev4_id"] for r in rows if "executed and passed" in r["b3_verification"]]
        assert all(r["b3_verification"].startswith("PENDING") for r in rows if r["b3_disposition"] == g.PFE)
    ev = g.Evidence()
    assert ev.verification([], []).startswith("PENDING: no checkable named evidence")


def test_b3_docs_gate_row_is_derived_from_the_registers():
    """BETA3-AUD-05: the request's gate "no material open P0-P2, no unapproved P3, no mandatory coverage gaps" has a
    traceability row whose counts equal the defect register and the crosswalks, OPEN while anything is open; the
    register rows on README / final evidence / the candidate state what exists."""
    g = _gen()
    defects = _read(B3 / REGISTERS[0])
    trace = {r["id"]: r for r in _read(B3 / REGISTERS[2])}
    gate = trace["B3-REQ-G1"]
    sev = {r["id"]: g._sev(r["severity"]) for r in defects}
    open3 = sorted(r["id"] for r in defects if r["status"] == "OPEN" and sev[r["id"]] == 3)
    open02 = sorted(r["id"] for r in defects if r["status"] == "OPEN" and sev[r["id"]] in (0, 1, 2))
    assert f"open (unapproved) P3: {len(open3)} {open3}" in gate["disposition"]
    assert f"open P0-P2: {len(open02)} {open02}" in gate["disposition"]
    pfe = sum(1 for p in (B3 / "rev4").glob("*.csv") for r in _read(p) if r["b3_disposition"] == g.PFE)
    assert gate["status"] == ("OPEN" if open3 or open02 or pfe else "CORRECTED_PENDING_VERIFICATION")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    doc_readme = next(r for r in defects if r["id"] == "B3-DOC-README")
    names_b3 = "Current version: 1.4.0, candidate beta.3" in readme
    assert (doc_readme["status"] == "OPEN") == (not g.readme_state().startswith("done"))
    if names_b3 and g.readme_state().startswith("done"):
        assert doc_readme["status"] != "OPEN"
    if g.FINAL_COMMIT == g.PENDING:
        assert trace["B3-REQ-E5"]["status"] == "OPEN" and trace["B3-REQ-E2"]["status"] == "OPEN"
