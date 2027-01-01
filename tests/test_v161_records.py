"""v1.6.1 pre-freeze records: version / build metadata (stable-label rule), README 1.6.1 private-candidate section, the
DRAFT release notes, the manual acceptance plan, and the generated v1.6.1 registers (qualification fields PENDING; G4
PENDING_OWNER, never PASS / DEFERRED before the owner's attended runs; nothing transferred from v1.6.0)."""
from __future__ import annotations

import csv
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.6.1"
AUD = ("AUD160-001", "AUD160-002", "AUD160-003")


def _gen(name="make_registers.py"):
    spec = importlib.util.spec_from_file_location("v161_" + name[:-3], D / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(name, d=D):
    return list(csv.DictReader((d / name).open(encoding="utf-8")))


def test_REL161_version_and_stable_label():
    import statexplore

    v = statexplore.__version__        # v1.6.2 successor rule: 1.6.2 (pinned exactly by the v1.6.2 records tests)
    assert v in ("1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss


def test_REL161_readme_private_candidate_section():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert any(f"**Current version: {v}**" in readme for v in ("1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0")) and "**New in 1.6.1**" in readme   # v1.6.2 / v1.6.3 / v1.7.0 successors
    assert readme.index("**New in 1.6.1**") < readme.index("**New in 1.6.0.**") < readme.index("**New in 1.5.1.**")
    assert "releases/tag/v1.6.0" in readme
    # private candidate (nothing published) until the owner authorizes; afterwards the README names the v1.6.1 release
    if "**New in 1.8.1** (private candidate" in readme:   # v1.8.1 successor: the private candidate is 1.8.1, 1.6.1 published
        assert "releases/tag/v1.6.1" in readme and "**Download (1.8.1):** not available yet" in readme
    elif "**New in 1.8.0** (private candidate" in readme:   # v1.8.0 successor: the private candidate is 1.8.0, 1.6.1 published
        assert "releases/tag/v1.6.1" in readme and "**Download (1.8.0):** not available yet" in readme
    elif "**New in 1.7.1** (private candidate" in readme:   # v1.7.1 successor: the private candidate is 1.7.1, 1.6.1 published
        assert "releases/tag/v1.6.1" in readme and "**Download (1.7.1):** not available yet" in readme
    elif "**New in 1.7.0** (private candidate" in readme:   # v1.7.0 successor: the private candidate is 1.7.0, 1.6.1 published
        assert "releases/tag/v1.6.1" in readme and "**Download (1.7.0):** not available yet" in readme
    elif "**New in 1.6.2** (private candidate" in readme:   # v1.6.2 successor: the private candidate is 1.6.2, 1.6.1 published
        assert "releases/tag/v1.6.1" in readme and "**Download (1.6.2):** not available yet" in readme
    else:
        assert ("(private candidate" in readme) != ("releases/tag/v1.6.1" in readme)
    assert not re.search(r"1\.6\.1 (?:stable )?(?:is|has been) published", readme, re.I)
    for i in AUD + ("SX-ACC-1.6.1-1", "d03.reshape.invalid_spec"):
        assert i in readme, i
    for m in re.finditer(r"\]\((docs/v1\.6\.1/[\w./\-]+)\)", readme):
        assert (ROOT / m.group(1)).exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", readme)


def test_REL161_release_notes_draft_pending_and_disclosures():
    notes = (D / "RELEASE_NOTES_v1.6.1.md").read_text(encoding="utf-8")
    assert "DRAFT" in notes and "private candidate, qualification pending" in notes
    assert all(f"| {g} |" in notes for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"))
    assert "PENDING_OWNER" in notes and "never PASS" in notes
    for i in AUD + ("R1-F1", "R1-F2", "R1-F3", "OWN-161-03", "OWN-161-04", "nested_declared", "Row count, not visits",
                    "d03.reshape.invalid_spec", "Performance note", "Missing visits"):
        assert i in notes, i
    for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv))\)", notes):
        assert (D / m.group(1)).resolve().exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", notes)
    manual = (D / "manual_acceptance_v1.6.1.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.6.1-1" in manual and "495" in manual and "PENDING_OWNER" in manual and "X161" in manual


def test_REL161_registers_generated_and_qualification_pending():
    built = _gen().build()
    for name, text in built.items():
        assert (D / name).read_text(encoding="utf-8") == text, f"{name} is stale: run docs/v1.6.1/make_registers.py"
    dec = {r["decision_id"]: r for r in _rows("decision_register_v1.6.1.csv")}
    assert {f"OWN-161-{i:02d}" for i in range(1, 5)} <= set(dec)
    assert all(dec[f"OWN-161-{i:02d}"]["status"] == "DECIDED" for i in range(1, 5))
    assert all(r["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for k, r in dec.items() if k.startswith("INT-161"))
    v160 = {r["decision_id"] for r in _rows("decision_register_v1.6.0.csv", ROOT / "docs" / "v1.6.0")}
    assert v160 <= set(dec)                                                         # every v1.6.0 decision carried
    assert all("RE-CONFIRMED (OWN-161-02)" in dec[f"OWN-160-{i:02d}"]["status"] for i in range(1, 26))
    assert "PROPOSED_PENDING_OWNER_RATIFICATION" in dec["INT-160-01"]["status"]      # not re-confirmed
    dfx = {r["id"]: r for r in _rows("defect_register_v1.6.1.csv")}
    for a in AUD:
        assert dfx[a]["severity"].startswith("P2") and "OWN-161-03" in dfx[a]["decision_ids"]
        assert dfx[a]["status"] == "FIXED_PENDING_QUALIFICATION"
    assert "OWN-161-04" in dfx["AUD160-001"]["decision_ids"]
    assert dfx["R1-F1"]["severity"].startswith("P2") and dfx["R1-F1"]["origin"] == "pre-existing since v1.6.0"
    assert {f"R1-F{i}" for i in range(1, 7)} <= set(dfx) and {f"ERR161-0{i}" for i in range(1, 8)} <= set(dfx)
    v160d = {r["id"]: r for r in _rows("defect_register_v1.6.0.csv", ROOT / "docs" / "v1.6.0")}
    assert all(dfx[i]["kind"] == v160d[i]["kind"] for i in v160d)                   # carried, kind kept
    gates = {r["gate"]: r for r in _rows("Gate_Register_v1.6.1.csv")}
    assert list(gates)[:7] == [f"G{i}" for i in range(7)]
    assert gates["G4"]["raw_status"] == "PENDING_OWNER" and gates["G4"]["qualification_pending"] == "PENDING_OWNER:G4"
    for g in ("G0", "G1", "G2", "G3", "G5", "G6"):
        assert gates[g]["raw_status"] == "NOT_RUN" and gates[g]["evidence"] == "PENDING"     # nothing transferred
    assert gates["G08"]["raw_status"] == "SCOPE_ONLY"
    runs = _rows("Run_Register_v1.6.1.csv")
    qual = [r for r in runs if r["kind"].startswith("QUALIFICATION")]
    assert {r["run_key"] for r in qual} >= {"PERF_MATCHED", "OFFLINE", "SUITE_OF_RECORD", "Q1", "Q2", "TRACE_V161_SOR",
                                            "PERF_V160_BASELINE_OPTIONAL"}
    # successor of the pre-freeze rule: bound results only for the frozen candidate, every bound row has evidence
    assert all(r["status"] in ("NOT_RUN", "PENDING_OWNER", "PASS", "REVIEW_REQUIRED", "FAIL") for r in qual)
    assert all((r["status"] in ("NOT_RUN", "PENDING_OWNER")) == (r["evidence_path"] == "PENDING") for r in qual)
    assert all(r["tree_or_commit"] in ("PENDING", _gen().FROZEN) for r in qual)
    assert all(r["status"] == "PENDING_OWNER" for r in qual if r["run_key"].startswith(("PERF_", "OFFLINE")))
    hist = {r["run_key"]: r for r in runs if r["kind"].startswith("HISTORY_V160")}
    assert set(hist) == {"V160_Q1_ATTEMPT_1", "V160_Q1_ATTEMPT_2", "V160_Q1_ATTEMPT_3"}
    assert all(r["status"] == "BLOCKED" and r["gate"] == "-" for r in hist.values())


def test_REL161_traceability_carries_the_released_rows():
    released = _rows("requirements_traceability_v1.6.0.csv", ROOT / "docs" / "v1.6.0")
    tr = _rows("requirements_traceability_v1.6.1.csv")
    assert len(released) == 703 and [r["route_id"] for r in tr[:703]] == [r["route_id"] for r in released]
    g = _gen()
    for old, new in zip(released, tr):
        keep = [k for k in old if k not in ("test_node_ids", "qualification_pending")]
        assert [old[k] for k in keep] == [new[k] for k in keep]                      # released text unchanged
        if new["route_id"] in g.APPLY:
            assert new["v161_change"].startswith("MAPPED_CANDIDATE") and new["test_node_ids"] != old["test_node_ids"]
        else:
            assert new["test_node_ids"] == old["test_node_ids"]
    assert "X04.offline_no_network" not in g.APPLY                                   # logic tests are not offline evidence
    assert next(r for r in tr if r["route_id"] == "X02.backlog_p4")["v161_change"].startswith("NO_EVIDENCE_FOUND")
    new_rows = tr[703:]
    assert [r["route_id"] for r in new_rows] == [r[0] for r in g.NEW_ROWS] and all(r["family_id"] == "D03" for r in new_rows)
    src = (ROOT / "tests" / "test_v161_aud160.py").read_text(encoding="utf-8")
    for r in new_rows:                                                                # every mapped node exists
        for n in r["test_node_ids"].split("; "):
            f, _, name = n.partition("::")
            assert (ROOT / f).exists(), n
            if f.endswith("test_v161_aud160.py"):
                assert re.search(r"^def " + name.replace("*", r"\w*") + r"\(", src, re.M), n
    assert all(r["qualification_pending"] == "PENDING" for r in tr)


def test_REL161_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(D / "make_capability_register.py"), "--check"], capture_output=True, text=True,
                       cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    cap = {x["id"]: x for x in _rows("capability_register_v1.6.1.csv")}
    old = {x["id"] for x in _rows("capability_register_v1.6.0.csv", ROOT / "docs" / "v1.6.0")}
    assert old <= set(cap) and set(cap) - old == {"reason:reiter_domain"}            # no capability added by v1.6.1
    assert "AUD160-003" in cap["d03.reshape.invalid_spec"]["v161_note"]
    assert "ERR161-02" in cap["v02.validation.clmm.uncalibrated"]["v161_note"]
