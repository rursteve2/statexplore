"""v1.7.1 REC: the registers of docs/v1.7.1 are generated, carry v1.7.0 byte for byte, and no row closes without evidence."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D, D170 = ROOT / "docs" / "v1.7.1", ROOT / "docs" / "v1.7.0"
OWNER_TEMPLATE_SHA256 = "c8ebf076bf618a10f9092894aebf3b90878b94ba681974062f52117d9308ccd5"     # 01_Closure_tracker.csv of the handoff


def _gen(name="make_registers"):
    spec = importlib.util.spec_from_file_location(f"_sx171_{name}", D / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(p: Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_REC171_registers_are_generated_and_carry_v170_unchanged():
    r = subprocess.run([sys.executable, "-I", str(D / "make_registers.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    for name, extra in (("decision_register", 1), ("defect_register", 1), ("requirements_traceability", 3)):
        o, n = (list(csv.reader(io.StringIO(p.read_text(encoding="utf-8")))) for p in (D170 / f"{name}_v1.7.0.csv", D / f"{name}_v1.7.1.csv"))
        assert n[0][:-extra] == o[0] and len({len(x) for x in n}) == 1
        carried = [x[:-extra] for x in n[1:] if not x[-1].startswith("NEW_V171") and not x[-extra].startswith("NEW_V171")]
        want = [x if len(x) == len(o[0]) else x[:-1] + ["-", x[-1]] for x in o[1:]]     # v1.7.0 decision rows lack one cell (WS_REC_NOTES.md)
        assert carried == want, name


def test_REC171_decisions_of_the_handoff():
    dec = {r["decision_id"]: r for r in _rows(D / "decision_register_v1.7.1.csv")}
    assert all(dec[f"OWN-171-{i:02d}"]["status"] == "DECIDED" for i in range(1, 10))
    for i, words in (("OWN-171-01", "approved"), ("OWN-171-02", "not ratified as a group"), ("OWN-171-03", "separate owner authorization"),
                     ("OWN-171-04", "on hold"), ("OWN-171-05", "OWNER_DEFERRED"), ("OWN-171-06", "confirmed with the owner before any run")):
        assert words in dec[i]["decision"], i
    asked = {i: r for i, r in dec.items() if i.startswith("OWN-171-") and int(i[-2:]) >= 10 and i not in ("OWN-171-16", "OWN-171-20", "OWN-171-21")}
    assert set(asked) == {f"OWN-171-{i}" for i in (10, 11, 12, 13, 14, 15, 17, 18, 19)}            # decided one by one on 2026-12-27
    assert dec["OWN-171-16"]["status"] == "DECIDED" and "Nothing else is approved" in dec["OWN-171-16"]["decision"]     # the v1.7.0 notice only
    assert all((r["status"], r["kind"], r["date"]) == ("DECIDED", "OWNER_DECISION", "2026-12-27") for r in asked.values())
    assert all(r["decision"].count("**Accepted by the owner on 2026-12-27 for v1.7.1:** ") == 1 for r in asked.values())
    assert all("not a pass and not a skip" in asked[i]["decision"] for i in ("OWN-171-11", "OWN-171-18"))                  # accepted, still open deviations
    assert "documented limits" in asked["OWN-171-19"]["decision"] and "next release" in asked["OWN-171-19"]["decision"]
    go = dec["OWN-171-20"]                                                       # the publication has a condition and names what is not done
    assert (go["status"], go["date"]) == ("DECIDED", "2026-12-27") and "OWN-171-03" in go["decision"]
    assert all(w in go["decision"] for w in ("once the independent completion review is clean", "not yet done", "Excel", "timing", "offline", "None of them is reported as a pass"))
    late = dec["OWN-171-21"]                                                     # found after the decisions of 27 December: not covered by them
    assert "CR-1" in late["decision"] and (late["status"] == "PROPOSED / PENDING_OWNER" or
                                           (late["status"] == "DECIDED" and "**Accepted by the owner on " in late["decision"]))
    assert not [i for i, r in dec.items() if i not in {**asked, "OWN-171-21": 0} and "Accepted by the owner on" in r["decision"]]                # nothing else was accepted
    for i, words in (("OWN-171-10", "NUM-1"), ("OWN-171-11", "NUM-3"), ("OWN-171-12", "DEV-171-N4"), ("OWN-171-13", "poster-size"), ("OWN-171-14", "DEV-170-01"),
                     ("OWN-171-15", "without a fit test"), ("OWN-171-17", "5 of 34"), ("OWN-171-18", "NUM-7"),
                     ("OWN-171-19", "PRE-R4-1"), ("OWN-171-19", "PRE-R4-2"), ("OWN-171-19", "PRE-R4-3"), ("OWN-171-19", "PRE-R3-5")):
        assert words in asked[i]["decision"], i
    assert dec["PERF171-C1"]["status"] == dec["PERF171-C2"]["status"] == "OPEN_PENDING_OWNER"
    assert all(r["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for i, r in dec.items() if i.startswith("INT-171"))
    # no blanket ratification: every open v1.7.0 row keeps its status
    for r in _rows(D170 / "decision_register_v1.7.0.csv"):
        assert dec[r["decision_id"]]["status"] == r["status"]
        if "PENDING_OWNER" in r["status"]:
            assert "still open, not ratified" in dec[r["decision_id"]]["v171_note"]
    assert "v1.7.0 build only" in dec["OWN-170-09"]["v171_note"] and "continues" in dec["OWN-170-10"]["v171_note"]


def test_REC171_defects_and_tracker_rows():
    rows = _rows(D / "defect_register_v1.7.1.csv")
    new = {r["id"]: r for r in rows if r["register"] == "v1.7.1"}
    assert set(new) == {"AUD170-001", "AUD170-002", "R170E-P3-5", "R170G-7-LABELS", "R164-05", *(f"PRE-F{i}" for i in range(1, 8)), *(f"NUM-{i}" for i in range(1, 8)),
                        "NUM-R2-1", "NUM-R2-3", "NUM-R3-1", *(f"STOP-F{i}" for i in range(1, 6)), "STOP-R2-1", "STOP-R3-1", "STOP-ORPHAN",
                        "REC-S1", "REC-F1", "REC-F2", *(f"PRE-V{i}" for i in range(1, 5)), *(f"PRE-R2-{i}" for i in range(1, 7)),
                        *(f"PRE-R3-{i}" for i in range(1, 6)), *(f"PRE-R4-{i}" for i in range(1, 4)),
                        *(f"NUM-{x}" for x in ("R2-4", "R2-5", "R3-2", "R3-3", "R4-1", "R4-2", "R4-3", "R4-4")), "STOP-F6", "STOP-R2-2", "STOP-R4-1",
                        "REC-R2-1", "REC-R2-4", "REC-R3", "CR-1", "CR-P4", *(f"V171-{i:02d}" for i in range(6, 11))}
    assert new["AUD170-001"]["severity"].startswith("P2") and new["AUD170-002"]["severity"].startswith("P3")
    for i in ("PRE-R4-1", "PRE-R4-2", "PRE-R4-3", "PRE-R3-5"):                   # documented limits, accepted in one decision
        assert new[i]["status"] == "LIMIT_ACCEPTED_BY_OWNER" and new[i]["decision_ids"] == "OWN-171-19", i
    assert new["NUM-3"]["status"] == new["NUM-7"]["status"] == "OPEN_DEVIATION_ACCEPTED_BY_OWNER"
    decided = {r["decision_id"]: r["status"] for r in _rows(D / "decision_register_v1.7.1.csv")}["OWN-171-21"] == "DECIDED"
    assert new["CR-1"]["status"] == ("LIMIT_ACCEPTED_BY_OWNER" if decided else "OPEN") and new["CR-1"]["decision_ids"] == "OWN-171-21"
    assert not [i for i, r in new.items() if i not in ("CR-1", "CR-P4") and r["status"] in ("OPEN", "OWNER_DECISION", "RESTRICTION_PROPOSED", "CORRECTED_PENDING_REVIEW")]
    old = {r["id"]: r for r in rows if r["register"] == "v1.7.0"}
    for i in ("R170E-P3-5", "R170G-7-LABELS", "R164-05"):                       # history kept as it was, marked as taken up again
        assert old[i]["status"] == "DISCLOSED" and "SUPERSEDED_BY_V171_ROW" in old[i]["v171_note"]
    tr = {r["route_id"]: r for r in _rows(D / "requirements_traceability_v1.7.1.csv") if r["v171_change"] == "NEW_V171"}
    assert set(tr) == {f"V171-{i:02d}" for i in range(1, 13)} and all(r["qualification_pending"] == "PENDING" for r in tr.values())


def test_REC171_closure_tracker_is_the_owners_file_plus_recorded_outcomes():
    assert hashlib.sha256((D / "closure_tracker_owner_template.csv").read_bytes()).hexdigest() == OWNER_TEMPLATE_SHA256
    own, now = _rows(D / "closure_tracker_owner_template.csv"), _rows(D / "closure_tracker_v1.7.1.csv")
    assert [(r["ID"], r["Check"]) for r in own] == [(r["ID"], r["Check"]) for r in now] and len(now) == 17
    done = json.loads((D / "outcomes_v171.json").read_text(encoding="utf-8"))["tracker"]
    for r in now:
        if r["ID"] == "V171-16":
            assert r["Disposition"] == "OWNER_DEFERRED"
        elif r["Disposition"] != "PENDING":
            assert r["ID"] in done and all(r[k] for k in ("Build", "Test IDs", "After", "Evidence and digest", "Reviewer")), r
    disp = {r["ID"]: r["Disposition"] for r in now}
    assert disp["V171-17"] == disp["V171-15"] == "PENDING"                             # owner acceptance and owner checks are never set by the developer
    assert {i for i, x in disp.items() if x == "PASS_WITH_ACCEPTED_DEVIATION"} <= {"V171-06", "V171-07", "V171-08"}         # NUM-3 and NUM-7
    for r in now:
        if r["Disposition"].startswith("PASS"):
            assert r["Build"] == "ce067660" and "sha256 " in r["Evidence and digest"], r["ID"]


def test_REC171_gate_register_never_passes_a_gate():
    g = _gen()
    rows = {r["gate"]: r for r in _rows(D / "Gate_Register_v1.7.1.csv")}
    assert set(rows) == {"G0", "G1", "G2", "G3", "G4", "G5", "G6", "G08"} and not [r for r in rows.values() if r["raw_status"].startswith("PASS")]
    assert rows["G4"]["raw_status"] == "PENDING_OWNER" and rows["G4"]["evidence"] == "PENDING"
    for gate, change in (("G4", {"raw_status": "EVIDENCE_RECORDED"}), ("G1", {"raw_status": "PASS"}), ("G1", {"evidence": "a log"})):
        d = json.loads(json.dumps(g.OUT)); d["gates"][gate].update(change)
        with pytest.raises(SystemExit):
            g.gates(d)


def test_REC171_red_controls_nothing_closes_without_evidence():
    g = _gen()

    def data(**kw):
        return json.loads(json.dumps({**g.OUT, **kw}))
    ok = {"build": "a" * 8, "test_ids": "t", "after": "x", "evidence": "f sha", "reviewer": "r", "disposition": "PASS"}
    assert g.tracker(data(tracker={"V171-16": {"disposition": "OWNER_DEFERRED"}, "V171-01": ok}))
    for bad in ({"V171-16": {"disposition": "PASS"}}, {"V171-16": {"disposition": "OWNER_DEFERRED"}, "V171-01": {**ok, "evidence": ""}},
                {"V171-16": {"disposition": "OWNER_DEFERRED"}, "V171-01": {"disposition": "PASS"}},
                {"V171-16": {"disposition": "OWNER_DEFERRED"}, "V171-15": {"disposition": "OWNER_DEFERRED"}},
                {"V171-16": {"disposition": "OWNER_DEFERRED"}, "V171-99": ok}):
        with pytest.raises(SystemExit):
            g.tracker(data(tracker=bad))
    base = {"fix_commit": "abc", "tests": ["tests/test_v171_rec_registers.py::test_REC171_*"], "evidence": "log", "reviewer": "r"}
    for bad in ({**base, "status": "FIXED"}, {**base, "status": "CORRECTED", "fix_commit": "-"}, {**base, "status": "CORRECTED", "tests": ["-"]},
                {**base, "status": "VERIFIED", "evidence": "-"}, {**base, "status": "CORRECTED", "tests": ["tests/test_v171_rec_registers.py::test_no"]},
                {**base, "status": "RESTRICTION_PROPOSED", "evidence": "-"}):
        d = data(); d["defects"]["AUD170-001"] = bad
        with pytest.raises(SystemExit):
            g.defects(d)
    d = data(); d["defects"]["AUD170-001"] = {**base, "status": "LIMIT_ACCEPTED_BY_OWNER"}        # its decision (OWN-171-01) accepts no limit
    with pytest.raises(SystemExit, match="without a decision in which the owner accepted it"):
        g.defects(d)
    d = data(); d["defects"]["AUD170-001"] = {**base, "status": "CORRECTED"}
    assert any(r[0] == "AUD170-001" and r[7] == "CORRECTED" for r in g.defects(d))


def _live(name: str) -> Path:
    """v1.8.0 successor: once v1.8.0 adds SEM refusal ids (docs/v1.8.0/outcomes_v180.json), the v1.7.1 lists are history and the live code
    is checked by the v1.8.0 generator, which starts from this one."""
    new = json.loads((ROOT / "docs/v1.8.0/outcomes_v180.json").read_text(encoding="utf-8"))["new_sem_refusal_ids"]
    return ROOT / ("docs/v1.8.1/make_code_registers.py" if (ROOT / "docs/v1.8.1/make_code_registers.py").is_file() else "docs/v1.8.0/make_code_registers.py") if new else D / name      # v1.8.1 successor


def test_REC171_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(_live("make_capability_register.py")), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    with pytest.raises(SystemExit, match="reviewed but absent"):
        _gen("make_capability_register").build(reviewed=["sem.data.never_declared"])


def test_REC171_route_roster_has_every_live_refusal_id_with_a_test():
    r = subprocess.run([sys.executable, str(_live("make_routes.py")), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    rows = _rows(D / "ROUTES_v1.7.1.csv")
    new = {x["refusal_id"] for x in rows if x["v171_note"] == "NEW_V171"}
    assert new == set(json.loads((D / "outcomes_v171.json").read_text(encoding="utf-8"))["new_refusal_ids"]) and len(new) == len(rows) - len(
        _rows(D170 / "binding" / "ROUTES_v1.7.0.csv"))
    assert all(x["test_ids"] for x in rows if x["disposition"] == "REFUSE_WITH_REASON")
    for x in rows:
        for t in (t for t in x["test_ids"].split("; ") if t.startswith("test_v171_") and x["v171_note"] == "NEW_V171"):
            f, name = t.split("::")
            assert f"def {name}(" in (ROOT / "tests" / f"{f}.py").read_text(encoding="utf-8"), t


def test_REC171_documents_of_the_release_state_what_is_open():
    notes = (D / "RELEASE_NOTES_v1.7.1.md").read_text(encoding="utf-8")
    assert notes.splitlines()[0] == "# StatExplore 1.7.1: release notes"
    packed = "was written before the publication and still calls 1.7.1 a private candidate"                      # CR-2: true of the README inside the ZIP files
    assert notes.count(packed) == 1 and not re.search(r"DRAFT|private candidate|PRIVATE_CANDIDATE|not approved", notes.replace(packed, ""))
    assert set(re.findall(r"@@[A-Z0-9_]+", notes)) <= {"@@Q2", "@@POST", "@@REVIEW"}                    # results that did not exist yet when this was written
    assert notes.count("**Not yet done**") == 3 and "never reported as a pass" in notes                    # Excel, timing, the owner's offline test
    for i in ("OWN-171-10", "OWN-171-11", "OWN-171-12", "OWN-171-13", "OWN-171-14", "OWN-171-15", "OWN-171-17", "OWN-171-18", "OWN-171-19",
              "OWN-171-20", "OWN-171-21", "CR-1", "OPEN_DEVIATION", "not a pass and not a skip", "repeated", "NOT_RECONCILED", "Q2-POWER-ENV"):      # decisions, deviations and failed attempts stay visible
        assert i in notes, i
    for i in ("AUD170-001", "AUD170-002", "R170E-P3-5", "R170G-7-LABELS", "R164-05", "SX-ACC-1.7.1-1"):
        assert i in notes, i
    steps = (D / "OWNER_ATTENDED_STEPS_v1.7.1.md").read_text(encoding="utf-8")
    assert "SX171OB" in steps and "OWNER_DEFERRED (OWN-170-10" in steps and "To be confirmed by the owner before the first block" in steps
    assert "never disable it" in steps and "restoration proof" in steps and "EXCEL_CHECKLIST_v1.7.1.md" in steps
    if "DRAFT" in steps:
        assert all(x in steps for x in ("@@BUILD_COMMIT@@", "@@PORTABLE_SHA256@@", "@@BUNDLE_SUMS_SHA256@@"))
    else:
        assert not re.search(r"@@[A-Z0-9_]+@@", steps)
    for n in ("ee5e5e07", "005c96d1"):                                               # the protocol hashes of the committed files
        assert n in steps
    for p, h in (("perf_protocol_v171_rev1.json", "ee5e5e07"), ("perf_protocol_v171_rev1_opt_v163.json", "005c96d1")):
        assert hashlib.sha256((ROOT / "tools" / p).read_bytes()).hexdigest().startswith(h)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.index("**New in 1.7.1**") < readme.index("**New in 1.7.0**")
    if "**New in 1.7.1** (private candidate" in readme:                              # review F5: the published version stays the current one
        assert "**Download (1.7.1):** not available yet" in readme and "releases/tag/v1.7.1" not in readme
        assert "**Current version: 1.7.0**" in readme and "**Current version: 1.7.1**" not in readme and "not a result" in readme
    else:
        cur = next(v for v in ("1.9.0", "1.8.1", "1.8.0", "1.7.1") if f"releases/tag/v{v}" in readme)                     # v1.8.0 / v1.8.1 publication successors
        assert f"**Current version: {cur}**" in readme
    assert "releases/tag/v1.7.0" in readme and "StatExplore-1.7.0-portable.zip" in readme
    assert not re.search(r"1\.7\.1 (?:stable )?(?:is|has been) published|not published yet", readme, re.I)
    for text, base in ((notes, D), (readme, ROOT)):
        for m in re.finditer(r"\]\(((?:docs/v1\.7\.1/|\.\./)?[\w./\-]+\.(?:md|csv))\)", text):
            assert (base / m.group(1)).resolve().exists(), m.group(1)


def test_REC171_public_records_have_no_host_paths_or_identifiers():
    import os

    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?:Users|sx)|/mnt/|\\Users\\|/home/|sx_v1\d\d_work|@(?:yahoo|gmail|outlook)", re.I)
    who = [t for t in (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")) if t and len(t) >= 5]
    files = [p for p in D.rglob("*") if p.is_file() and p.suffix in (".md", ".csv", ".py", ".json")]
    files += [p for d in ("tools/fq171", "tools/provenance171", "tests/fixtures/v171") for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    for p in files:
        t = p.read_text(encoding="utf-8", errors="replace")
        assert not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, re.I) for w in who), (p.name, "identifier")
        if p.suffix in (".md", ".json") or p.name.startswith("closure_tracker"):
            assert not pat.search(t), (p.name, pat.search(t))
