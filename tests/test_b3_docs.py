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
SUCCESSOR_CASES = ("F1", "C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # kit cases of SX-ACC-1.4.0-1 (F1), SX-ACC-1.5.0-1 SX-ACC-1.5.1-1 (X151), SX-ACC-1.6.0-1 (V16, G16, I16, A16, W16), SX-ACC-1.6.1-1 (X161), SX-ACC-1.6.2-1 (X162) and SX-ACC-1.6.3-1 (X163): not part of the beta.3 (b3-1) evidence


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
    monkeypatch.setattr(statexplore, "__version__", "1.4.0")   # v1.5.0: the v1.4.0 candidate history stays buildable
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

    assert statexplore.__version__ in ("1.4.0", "1.5.0", "1.5.1", "1.6.0", "1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0")
    # v1.4.0 final: the stable build has no candidate label; the beta.3 guide stays selectable for candidate beta.3
    assert _build_kit(tmp_path, monkeypatch, candidate="beta.3") == GUIDE.read_bytes()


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


# v1.5.0 (historical binding): these tests rebuild the v1.4.0 records, which are bound to the v1.4.0 build's source
# (BUILD_SRC_DIGEST b1393266...). On any later tree the generator correctly refuses (src differs), so they run only on
# the v1.4.0 build/records tree; evidence: 20/20 passed on records commit ceca7f1 (docs/v1.5.0/HISTORICAL_TEST_BINDING.md).
# test_f140_docs_generator_refuses_a_non_build_tree asserts that refusal on this tree instead.
def _on_v140_build() -> bool:
    import hashlib as _h, importlib.util as _iu
    _s = _iu.spec_from_file_location("make_registers_v140_binding", ROOT / "docs" / "v1.4.0" / "make_registers.py")
    _m = _iu.module_from_spec(_s)
    _s.loader.exec_module(_m)
    return _m.SRC_DIGEST == _m.BUILD_SRC_DIGEST


V140_BUILD_ONLY = pytest.mark.skipif(not _on_v140_build(), reason="historical v1.4.0 records: bound to the v1.4.0 build source "
                                "(verified on records tree ceca7f1; see docs/v1.5.0/HISTORICAL_TEST_BINDING.md)")


@V140_BUILD_ONLY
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

    old = lambda d: {k: v for k, v in d.items() if k not in SUCCESSOR_CASES}           # noqa: E731
    return {c for v in old(contract.INVENTORY).values() for c in v} | \
        {m for v in old(contract.MEASUREMENTS).values() for m in v}


def _kit_cited(cell: str, prefixes: list[str]) -> list[str]:
    rx = re.compile(r"(?<![\w.\-/])((?:%s)\.[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_*\-]+)*\*?)" % "|".join(map(re.escape, prefixes)))
    return [m.group(1).rstrip(".") for m in rx.finditer(cell)]


ERRATUM = re.compile(r"Erratum \([^)]*\): (\w+) cites (\S+?); the (?:file|test) is (\S+?)\.(?:\s|$)")


def _errata() -> dict[tuple[str, str], tuple[str, str]]:
    """BETA3-RA-13: errata read from the defect register CSV itself (not the generator): (row id, historical column) ->
    (the exact missing citation, its existing replacement). Only carried beta.2 rows whose named column is byte for byte
    the beta.2 field can hold an erratum; it excuses exactly that citation in exactly that column."""
    b2 = {r["id"]: r for r in _read(B2 / "defect_register_v1.4.0-beta.2.csv")}
    out = {}
    for r in _read(B3 / REGISTERS[0]):
        for m in ERRATUM.finditer(r.get("beta3_rationale", "")):
            col, cited, repl = m.groups()
            if r["id"] in b2 and col in b2[r["id"]] and b2[r["id"]][col] == r[col] and cited in r[col]:
                out[(r["id"], col)] = (cited, repl)
    return out


def _excused(errata: dict, rid: str, col: str, cited: str) -> bool:
    """The erratum's own column, or the erratum sentence itself (beta3_rationale) naming the missing citation."""
    return errata.get((rid, col), ("",))[0] == cited or col == "beta3_rationale" and any(
        r == rid and c == cited for (r, _), (c, _) in errata.items())


def test_b3_docs_every_cited_id_exists():
    """BETA3-AUD-08: every test node (tests/ and qa/ata_adapter/tests/), kit check / measurement id and repository
    path cited anywhere in the eight register / crosswalk CSVs exists (the audited guard checked 4 crosswalk rows). A
    carried historical field that cites a missing path is allowed only with an erratum naming it and an existing
    replacement in the row's beta3_rationale (historical fields stay byte for byte)."""
    kit = _kit_ids()
    prefixes = sorted({k.split(".")[0] for k in kit}, key=len, reverse=True)
    errata = _errata()
    for (rid, col), (cited, repl) in errata.items():      # every erratum names a replacement that exists
        f, _, name = repl.partition("::")
        assert (ROOT / f).is_file() and (not name or name in _defs(f)), (rid, repl)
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
                    if not ok and not _excused(errata, rid, col, m.group(0)):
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
                if not _excused(errata, rid, col, path):
                    bad.append((name, rid, col, path))
    assert n_nodes > 1500 and n_kit > 300 and n_paths > 200, (n_nodes, n_kit, n_paths)    # the scan is not vacuous
    assert not bad, bad[:20]


def _imported():
    """The imported final evidence read here directly (BETA3-RA-13): None unless FINAL_COMMIT is a full commit, the import
    record names it and the suite / kit / ATA files are exactly the recorded bytes."""
    import hashlib
    import json

    g = _gen()
    fc = g.FINAL_COMMIT
    if not re.fullmatch(r"[0-9a-f]{40}", fc):
        return None
    man_p = B3 / "evidence_inputs" / f"imports_{fc[:7]}.json"
    files = {"suite": B3 / "evidence_inputs" / f"suite_nodes_{fc[:7]}.csv",
             "kit": B3 / "evidence_inputs" / f"kit_results_{fc[:7]}.csv", "ATA": B3 / "final_evidence" / "ata" / "nodes.csv"}
    if not man_p.is_file() or not all(f.is_file() for f in files.values()):
        return None
    man = json.loads(man_p.read_text(encoding="utf-8"))
    if man.get("commit") != fc or any(man.get(k, {}).get("sha256") != hashlib.sha256(f.read_bytes()).hexdigest()
                                      for k, f in files.items()):
        return None
    ata_files = man["ATA"].get("files") or {}        # BETA3-RB-07: every published ATA file is the imported one
    if not ata_files or any(not (B3 / "final_evidence" / "ata" / f).is_file() or hashlib.sha256(
            (B3 / "final_evidence" / "ata" / f).read_bytes()).hexdigest() != h for f, h in ata_files.items()):
        return None
    suite = {r["node_id"]: (r["outcome"], r.get("reason", "")) for r in _read(files["suite"])}
    # BETA3-RB-02: the suite is the collected node set exactly (no 'missing' / 'not_collected' node)
    if any(o in ("missing", "not_collected") for o, _ in suite.values()) or man["suite"].get("collected") != len(suite):
        return None
    return (suite, {r["check_id"]: r["status"] for r in _read(files["kit"])},
            {r["node_id"]: r["outcome"] for r in _read(files["ATA"])}, g)


def _evidence_passes() -> bool:
    """BETA3-RB-03, recomputed here: the imported evidence is complete and every suite node passed or is a declared skip,
    the kit run's summary is Overall PASS with exactly the contract checks all PASS, and the configured ATA run is
    ACCOUNTED and qualifying with no failed node."""
    import json

    ev = _imported()
    if ev is None:
        return False
    nodes, kit, ata, g = ev
    from statexplore.acceptance import contract

    man = json.loads((B3 / "evidence_inputs" / f"imports_{g.FINAL_COMMIT[:7]}.json").read_text(encoding="utf-8"))
    recon = json.loads((B3 / "final_evidence" / "ata" / "recon.json").read_text(encoding="utf-8"))
    return (all(o == "passed" or o == "skipped" and any(rx.fullmatch(n) and w == why for rx, why in g.DECLARED_SKIPS)
                for n, (o, w) in nodes.items())
            and set(kit) == {c for k, v in contract.INVENTORY.items() if k not in SUCCESSOR_CASES for c in v}
            and set(kit.values()) == {"PASS"}
            and man["kit"].get("overall") == "PASS"
            and recon.get("status") == "ACCOUNTED" and recon.get("qualifying") is True and not recon.get("reasons")
            and all(o in ("passed", "skipped") for o in ata.values()))


def test_b3_docs_no_row_is_covered_before_its_final_evidence():
    """BETA3-AUD-04 / RA-13: a crosswalk row may say COVERED only when the final evidence is imported and bound to
    FINAL_COMMIT, and - recomputed here from the imported files and the row's own citation cells, not from its
    disposition - every cited source node PASSED (a skip only as declared), every cited kit check / carried kit cell
    PASSED with its cited count, and every cited adapter node PASSED. Without imported evidence no row is COVERED and
    no verification reads "executed and passed". (Red at ad0010f: 211 COVERED rows; at f5d1337 hand-set COVERED rows and
    skipped / failed-kit states passed once FINAL_COMMIT was set.)"""
    g = _gen()
    rows = [r for p in sorted((B3 / "rev4").glob("*.csv")) for r in _read(p)]
    assert len(rows) == 218       # 82 + 40 + 40 + 27 + 29
    ev = _imported()
    covered = [r for r in rows if r["b3_disposition"] == "COVERED"]
    if ev is None:
        assert not [r["rev4_id"] for r in covered]
        assert not [r["rev4_id"] for r in rows if "executed and passed" in r["b3_verification"]]
        assert all(r["b3_verification"].startswith("PENDING") for r in rows if r["b3_disposition"] == g.PFE)
    else:
        nodes, kit, ata, g = ev
        b2 = g.B2
        m = b2.Evidence.__new__(b2.Evidence)          # the frozen beta.2 pattern matchers, on the imported ids
        m.nodes, m.ata = nodes, ata
        bad = []
        for r in covered:
            pats = b2.split(r["b3_new_tests"]) + [p for p in b2.split(r["exact_tests"]) + b2.split(r["b2_new_tests"])
                                                  if p.startswith(("tests/", "qa/"))]
            for p in (x for x in pats if x.startswith("tests/")):
                for q in m.expand(p):
                    hit = m.match(q)
                    if not any(nodes[n][0] == "passed" for n in hit) or any(
                            nodes[n][0] != "passed" and not (nodes[n][0] == "skipped" and any(
                                rx.fullmatch(n) and nodes[n][1] == why for rx, why in g.DECLARED_SKIPS)) for n in hit):
                        bad.append((r["rev4_id"], q))
            for p in (x for x in pats if x.startswith("qa/")):
                hit = m.ata_match(p)
                if not hit or any(ata[n] != "passed" for n in hit):
                    bad.append((r["rev4_id"], p))
            for k in (x.split(" [")[0] for x in b2.split(r["b3_kit_checks"])):
                if kit.get(k) != "PASS":
                    bad.append((r["rev4_id"], k))
            for cell in (r["kit_checks"], r["b2_kit_checks"]):
                for c in re.finditer(r"([A-Za-z0-9_.\-*]+) \((\d+)/(\d+) PASS\)", cell):
                    rx = re.compile("^" + ".*".join(map(re.escape, c.group(1).split("*"))) + "$")
                    got = [kit[k] for k in kit if rx.match(k)]
                    if len(got) != int(c.group(3)) or set(got) != {"PASS"}:
                        bad.append((r["rev4_id"], c.group(1)))
            if not r["b3_verification"].startswith("executed and passed"):
                bad.append((r["rev4_id"], r["b3_verification"][:80]))
        assert not bad, bad[:10]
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
    # BETA3-RA-06 / -13: recomputed here, fail-closed - open = any status but exactly CLOSED / ACCEPTED_DECISION /
    # CORRECTED_PENDING_VERIFICATION; a blocking severity = P0-P3 or no P grade; every crosswalk row incl. G25 / G27
    opened = [r for r in defects if r["status"] not in ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION")]
    grade = {r["id"]: (re.match(r"\s*[Pp]([0-4])\b", r["severity"]) or [None, None])[1] for r in opened}
    open02 = sorted(i for i, v in grade.items() if v in ("0", "1", "2"))
    open3 = sorted(i for i, v in grade.items() if v == "3")
    unk = sorted(i for i, v in grade.items() if v is None)
    assert f"open P0-P2: {len(open02)} {open02}" in gate["disposition"]
    assert f"open (unapproved) P3: {len(open3)} {open3}" in gate["disposition"]
    assert f"open with an unrecognised severity: {len(unk)} {unk}" in gate["disposition"]
    xw = [r for p in (B3 / "rev4").glob("*.csv") for r in _read(p)]
    pfe = sum(1 for r in xw if r["b3_disposition"] == g.PFE)
    gaps = [r["rev4_id"] for r in xw if r["b3_disposition"] != g.PFE and r["b3_disposition"] not in (
        ("COVERED", "ACCEPTED_DECISION") if r["rev4_id"] in ("G25", "G27") else ("COVERED", "NOT_IN_V1_4_SCOPE"))]
    assert f"crosswalk rows not COVERED (G25 / G27 included): {len(gaps)} " in gate["disposition"]
    for r in xw:        # BETA3-RB-07: an owner decision carries the owner's approval in words, not a placeholder
        if r["rev4_id"] in ("G25", "G27") and r["b3_disposition"] == "ACCEPTED_DECISION":
            t = r["b3_missing"].split(" | ")[0].strip()
            assert len(t) >= 12 and "approv" in t.lower() and not re.search(r"(?i)\b(TBD|TODO|PENDING)\b", t), t
    assert f"rows PENDING_FINAL_EVIDENCE: {pfe}" in gate["disposition"]
    ev_ok = _evidence_passes()
    assert ("evidence problems: 0 []" in gate["disposition"]) == ev_ok
    assert gate["status"] == ("OPEN" if open3 or open02 or unk or gaps or pfe or not ev_ok
                              else "CORRECTED_PENDING_VERIFICATION")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    doc_readme = next(r for r in defects if r["id"] == "B3-DOC-README")
    names_b3 = "Current version: 1.4.0, candidate beta.3" in readme
    assert (doc_readme["status"] == "OPEN") == (not g.readme_state().startswith("done"))
    if names_b3 and g.readme_state().startswith("done"):
        assert doc_readme["status"] != "OPEN"
    if g.FINAL_COMMIT == g.PENDING:
        assert trace["B3-REQ-E5"]["status"] == "OPEN" and trace["B3-REQ-E2"]["status"] == "OPEN"
