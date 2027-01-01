"""v1.6.0 pre-freeze records: version / build metadata (stable-label rule), README 1.6.0 section, the DRAFT release notes
and the generated v1.6.0 registers (qualification fields PENDING until bound evidence exists)."""
from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.6.0"
OWN09 = ("m01.random_slopes.unverified", "v02.validation.glmm.uncalibrated", "i05.pool.calibration_failed",
         "i06.efa.pooled_inference", "mi.route.r14.refused")
P4 = ("P4-R08-ALPHA-BIAS", "P4-PF112-C2-PHI", "P4-P02-GEE-NULL", "P4-I03-RANDOM-SLOPE")


def _gen():
    spec = importlib.util.spec_from_file_location("make_registers_v160", D / "make_registers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(name):
    return list(csv.DictReader((D / name).open(encoding="utf-8")))


def test_REL160_version_and_stable_label():
    import statexplore

    v = statexplore.__version__        # v1.6.1 successor rule: 1.6.1 (pinned exactly by tests/test_v161_records.py); v1.6.2: 1.6.2; v1.6.3: 1.6.3; v1.7.0: 1.7.0
    assert v in ("1.6.0", "1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None    # exe reports the version, no label
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss
    assert '"candidate": __candidate__' in (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")


def test_REL160_readme_current_version_new_section_downloads_and_limits():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert any(f"**Current version: {v}**" in readme for v in ("1.6.0", "1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0")) and "**New in 1.6.0.**" in readme   # v1.6.1 / v1.6.2 / v1.6.3 / v1.7.0 successors
    assert readme.index("**New in 1.6.0.**") < readme.index("**New in 1.5.1.**")             # history kept below
    for a in ("StatExplore-1.6.0-portable.zip", "statexplore-1.6.0-source.zip", "StatExplore-1.6.0-Acceptance-Kit.zip",
              "StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip", "releases/tag/v1.6.0", "releases/tag/v1.5.1"):
        assert a in readme, a
    for i in OWN09 + ("OWN-160-17", "OWN-160-19", "OWN-160-18", "KNOWN_ESTIMATOR_PROPERTIES.md"):
        assert i in readme, i
    for m in re.finditer(r"\]\((docs/v1\.6\.0/[\w./\-]+)\)", readme):
        assert (ROOT / m.group(1)).exists(), m.group(1)
    assert not re.search(r"1\.6\.0 (?:stable )?(?:is|has been) published", readme, re.I)       # state-neutral
    assert not re.search(r"\b[0-9a-f]{40}\b", readme)


def test_REL160_release_notes_draft_is_candidate_pending_and_lists_every_disclosure():
    notes = (D / "RELEASE_NOTES_v1.6.0.md").read_text(encoding="utf-8")
    assert "DRAFT" in notes and "candidate, qualification pending" in notes
    assert all(f"| {g} |" in notes and "PENDING" in notes for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"))
    for i in OWN09 + P4 + ("OWN-160-17", "OWN-160-11", "OWN-160-19", "OWN-160-07", "OWN-160-10", "PERF-REV-1"):
        assert i in notes, i
    for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv))\)", notes):
        assert (D / m.group(1)).exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", notes)
    src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "statexplore").rglob("*.py"))
    for i in OWN09:                                      # every listed refusal id is live in the code
        assert i in src, i


def test_REL160_registers_generated_and_qualification_pending():
    g = _gen()
    built = g.build()
    for name, text in built.items():
        assert (D / name).read_text(encoding="utf-8") == text, f"{name} is stale: run docs/v1.6.0/make_registers.py"
    chat = (D / "OWNER_DECISIONS_CHAT.md").read_text(encoding="utf-8")
    ids = set(re.findall(r"^\| ((?:OWN|INT)-\d{3}-\d{2}) \|", chat, re.M))
    dec = {r["decision_id"]: r for r in _rows("decision_register_v1.6.0.csv")}
    assert set(dec) == ids and {f"OWN-160-{i:02d}" for i in range(1, 21)} <= ids
    assert all(r["qualification_pending"] == "PENDING" for r in dec.values())
    assert dec["INT-160-01"]["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION"
    dfx = {r["id"]: r for r in _rows("defect_register_v1.6.0.csv")}
    assert set(OWN09) | set(P4) <= set(dfx) and all(dfx[i]["decision_ids"] == "OWN-160-09" for i in OWN09)
    gates = _rows("Gate_Register_v1.6.0.csv")
    assert [r["gate"] for r in gates] == [f"G{i}" for i in range(7)]
    # freeze records (docs/v1.6.0/WS_FREEZE_NOTES.md): bound results only; a gate is never complete before its review,
    # G4 (owner-attended) and G6 stay NOT_RUN until their evidence exists
    for r in gates:
        assert r["raw_status"] in ("NOT_RUN", "PASS", "REVIEW_REQUIRED", "FAIL", "DEFERRED", "READY"), r
        assert r["qualification_pending"] == f"PENDING:{r['gate']}" or (r["raw_status"] == "PASS" and not
                                                                        r["reviewer_disposition"].startswith("PENDING")) \
            or (r["raw_status"] == "DEFERRED" and r["qualification_pending"] == "DEFERRED_OWNER_APPROVED"
                and "OWN-160-23" in r["reviewer_disposition"])
        assert (r["raw_status"] == "NOT_RUN") == (r["evidence"] == "PENDING"), r
    assert {r["gate"]: r["raw_status"] for r in gates}["G4"] == "DEFERRED"            # OWN-160-23, never PASS
    runs = _rows("Run_Register_v1.6.0.csv")
    qual = [r for r in runs if r["kind"] == "QUALIFICATION"]
    assert {r["run_key"] for r in qual} >= {"PERF_MATCHED", "OFFLINE", "SUITE_OF_RECORD", "Q1", "Q2"}
    assert all(r["status"] in ("NOT_RUN", "PASS", "REVIEW_REQUIRED", "FAIL", "DEFERRED") for r in qual)
    assert all(r["status"] == "DEFERRED" for r in qual if r["run_key"].startswith(("PERF_", "OFFLINE")))
    assert all((r["status"] == "NOT_RUN") == (r["evidence_path"] == "PENDING") for r in qual)
    assert all(r["qualification_pending"] == "none" for r in runs if r["kind"].startswith("DEVELOPER"))
    tr = _rows("requirements_traceability_v1.6.0.csv")
    roster = list(csv.DictReader((D / "binding" / "ROUTE_ROSTER.csv").open(encoding="utf-8")))
    assert [r["route_id"] for r in tr] == [r["route_id"] for r in roster]
    t05 = next(r for r in tr if r["route_id"] == "T05.edu.mixed.mblogit")
    assert "tests/test_v160_prefreeze_educode.py::test_T05_mblogit_route_agrees_in_fresh_R" in t05["test_node_ids"]
