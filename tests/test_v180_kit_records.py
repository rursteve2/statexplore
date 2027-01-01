"""v1.8.0 KIT: registers, owner documents and the version step. The registers are generated, carry v1.7.1 unchanged, and nothing passes
without evidence of the frozen build."""
from __future__ import annotations

import copy
import csv
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D, D171 = ROOT / "docs" / "v1.8.0", ROOT / "docs" / "v1.7.1"


def _load(path: Path):
    spec = importlib.util.spec_from_file_location("_sx180_" + path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(p: Path) -> list[list[str]]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def test_REC180_registers_are_generated_and_carry_v171_unchanged():
    r = subprocess.run([sys.executable, "-I", str(D / "make_registers.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    for name in ("decision_register", "defect_register", "requirements_traceability"):
        old, new = _rows(D171 / f"{name}_v1.7.1.csv"), _rows(D / f"{name}_v1.8.0.csv")
        assert new[0][:-1] == old[0] and [x[:-1] for x in new[1:] if not x[-1].startswith("NEW_V180")] == old[1:], name
    dec = {r[0]: r for r in _rows(D / "decision_register_v1.8.0.csv")}
    assert [i for i in dec if i.startswith("OWN-180")] == [f"OWN-180-{i:02d}" for i in range(1, 12)]
    assert "answered by OWN-180-01" in dec["PERF171-C1"][-1] and all("not ratified" in r[-1] for i, r in dec.items() if i.startswith("INT-171"))
    defects = {(r[0], r[10]): r for r in _rows(D / "defect_register_v1.8.0.csv")}
    assert defects["CR-1", "v1.7.1"][7] == "LIMIT_ACCEPTED_BY_OWNER" and defects["CR-1", "v1.7.1"][-1].endswith("SUPERSEDED_BY_V180_ROW")


def test_REC180_tracker_has_the_69_checks_and_no_pass_without_evidence():
    g = _load(D / "make_registers.py")
    rows = {r[0]: r for r in g.tracker()[1:]}
    assert list(rows) == [f"MA-{i:03d}" for i in range(1, 70)]
    assert "clean computer" in rows["MA-041"][-1] and "never a pass" in rows["MA-041"][-1]
    if not g.OUT["frozen"]:
        assert {r[4] for r in rows.values()} == {"NOT RUN"}
    ok = {"status": "PASS", "build": "a" * 40, "test_ids": "t", "value": "v", "evidence_sha256": "0" * 64, "reviewer": "r"}

    def data(frozen="a" * 40, **checks):
        o = copy.deepcopy(g.OUT)
        o.update(frozen=frozen, checks={k.replace("_", "-"): v for k, v in checks.items()})
        return o
    assert {r[0]: r for r in g.tracker(data(MA_001=ok))[1:]}["MA-001"][4] == "PASS"
    assert g.tracker(data(MA_041={**ok, "attended_on": "2027-01-02"}))
    for bad in (data(None, MA_001=ok), data("b" * 40, MA_001=ok), data(MA_001={**ok, "evidence_sha256": "x"}), data(MA_001={**ok, "reviewer": ""}),
                data(MA_001={"status": "OK"}), data(MA_041=ok), data(MA_045=ok), data(MA_099=ok)):
        with pytest.raises(SystemExit):
            g.tracker(bad)


def test_REC180_defects_and_gates_need_evidence():
    g = _load(D / "make_registers.py")
    o = copy.deepcopy(g.OUT)
    assert {"AUD171-001", "CR-1", "PRE-R4-1", "PRE-R4-2", "PRE-R4-3", "PRE-R3-5"} <= set(o["defects"])
    row = {**o["defects"]["CR-1"], "status": "CORRECTED", "fix_commit": "abc", "evidence": "log", "reviewer": "r", "tests": ["tests/test_v180_kit_records.py::test_REC180_*"]}
    o["defects"]["CR-1"] = row
    assert any(r[0] == "CR-1" and r[7] == "CORRECTED" for r in g.defects(o))
    for bad in ({"tests": []}, {"fix_commit": "-"}, {"reviewer": "-"}, {"status": "FIXED"}, {"tests": ["tests/test_v180_kit_records.py::test_no"]}):
        o["defects"]["CR-1"] = {**row, **bad}
        with pytest.raises(SystemExit):
            g.defects(o)
    for gate, status, evidence in (("G4", "EVIDENCE_RECORDED", "sha256 x"), ("G1", "PASS", "sha256 x"), ("G1", "EVIDENCE_RECORDED", "a log")):
        o = copy.deepcopy(g.OUT)
        o["frozen"] = "a" * 40
        o["gates"][gate].update(raw_status=status, evidence=evidence)
        with pytest.raises(SystemExit):
            g.gates(o)


def test_REC180_code_registers_equal_the_live_code():
    v181 = ROOT / "docs/v1.8.1"                       # v1.8.1 successor: the 1.8.0 list is published; its generator checks every carried row
    new = v181 if (v181 / "make_code_registers.py").is_file() else D
    r = subprocess.run([sys.executable, str(new / "make_code_registers.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, "run docs/v1.8.0/make_code_registers.py and review the diff: " + r.stdout + r.stderr
    from statexplore.analysis.meta.refusals import definitions

    rows = _rows(new / f"ROUTES_{new.name}.csv")
    i = rows[0].index("refusal_id")
    assert {r[i] for r in rows if r[i].startswith("meta.")} == set(definitions())


def test_REC180_excel_checklist_is_generated():
    v181 = ROOT / "docs/v1.8.1/make_excel_checklist_v181.py"      # v1.8.1 successor: case M6 asks for the decimals first (A180-02)
    r = subprocess.run([sys.executable, str(v181 if v181.is_file() else D / "make_excel_checklist_v180.py"), "--check"], capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    t = (D / "EXCEL_CHECKLIST_v1.8.0.md").read_text(encoding="utf-8")
    assert t.startswith("# StatExplore 1.8.0 — real Excel checklist §2.23") and "1.7.1" not in t and all(f"| M{i} |" in t for i in range(1, 7))


def test_REC180_owner_documents_say_what_is_open():
    t = (D / "OWNER_ATTENDED_STEPS_v1.8.0.md").read_text(encoding="utf-8")
    assert "UNRESOLVED SCOPE" in t and "Never a pass" in t and "NOT AUTHORIZED" in t and "separate Windows account" in t
    assert ("**DRAFT.**" in t) == bool(re.search(r"@@[A-Z0-9_]+@@", t))                    # no hash is missing once the draft mark is gone
    m = (D / "manual_acceptance_v1.8.0.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.8.0-1" in m and "581" in m and "unresolved scope, never a pass" in m
    plan = _load(D / "make_registers.py").plan()
    assert {r["id"] for r in plan if r["id"] in ("MA-039", "MA-040", "MA-041", "MA-042")} == {x for x in re.findall(r"MA-0\d\d", t)}


def test_REC180_version_step_is_exact():
    v = _load(ROOT / "tools/fq180/version_step.py")
    import statexplore

    state, texts = v.plan()
    if statexplore.__version__ in ("1.8.1", "1.9.0"):            # v1.8.1 / v1.9.0 successors: the step is history and can never be applied again (test_v181_kit.py: the next one)
        assert state.startswith("BLOCKED") and not texts
        return
    assert state == ("DONE" if statexplore.__version__ == "1.8.0" else "READY"), state
    assert len(texts) == 4 and all("1.8.0" in t for t in texts.values())


def test_REC180_new_public_files_have_no_host_paths_or_names():
    import os

    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?:Users|sx)|/mnt/|\\Users\\|/home/|sx_v1\d\d_work|@(?:yahoo|gmail|outlook)", re.I)
    who = [t for t in (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")) if t and len(t) >= 5]
    files = [p for p in D.iterdir() if p.suffix in (".md", ".csv", ".json", ".py") and not re.match(r"(decision|defect|requirements|capability)_", p.name)]
    files += [p for d in ("tools/platform180", "tools/fq180", "tests/fixtures/v180/bound_v1.7.1-ce067660") for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    files += sorted((ROOT / "tests").glob("test_v180_kit*.py"))
    for p in files:
        t = p.read_text(encoding="utf-8", errors="replace")
        assert not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, re.I) for w in who), (p.name, "identifier")
        if p.suffix in (".md", ".json", ".csv") or "platform180" in p.parts:
            assert not pat.search(t), (p.name, pat.search(t))
