"""v1.6.2 pre-freeze records: version / build metadata (stable-label rule), README 1.6.2 private-candidate section (v1.6.1
stays the latest published download), the DRAFT release notes, the manual acceptance plan, the owner-attended steps, and
the generated v1.6.2 registers (qualification fields PENDING; G4 PENDING_OWNER, never PASS / DEFERRED before the
owner's attended runs; nothing transferred from v1.6.1; the 708 v1.6.1 traceability rows carried byte for byte)."""
from __future__ import annotations

import csv
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.6.2"
D161 = ROOT / "docs" / "v1.6.1"
W2L = tuple(f"W2L-0{i}" for i in range(1, 6))


def _gen(name="make_registers.py"):
    spec = importlib.util.spec_from_file_location("v162_" + name[:-3], D / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(name, d=D):
    return list(csv.DictReader((d / name).open(encoding="utf-8")))


def test_REL162_version_and_stable_label():
    import statexplore

    v = statexplore.__version__        # v1.6.3 successor rule: 1.6.3 (pinned exactly by the v1.6.3 records tests); v1.7.0: 1.7.0
    assert v in ("1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss


def test_REL162_readme_private_candidate_section():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    # successor rule: a later 1.6.x may be the current version once published
    assert re.search(r"\*\*Current version: (?:1\.6\.[2-9]|1\.7\.[01]|1\.8\.[01])\*\*", readme) and "**New in 1.6.2**" in readme   # v1.7.0 successor
    assert readme.index("**New in 1.6.2**") < readme.index("**New in 1.6.1**") < readme.index("**New in 1.6.0.**")
    # private candidate until the owner authorizes: v1.6.1 stays the latest published download, no v1.6.2 tag
    private = "**New in 1.6.2** (private candidate" in readme
    assert private != ("releases/tag/v1.6.2" in readme)
    if private:
        assert "**Download (1.6.2):** not available yet" in readme and "releases/tag/v1.6.1" in readme
        for a in ("StatExplore-1.6.1-portable.zip", "statexplore-1.6.1-source.zip", "StatExplore-1.6.1-Acceptance-Kit.zip"):
            assert a in readme, a
    assert not re.search(r"1\.6\.2 (?:stable )?(?:is|has been) published", readme, re.I)
    for i in ("AUD161-001", "G5-04", "SX-ACC-1.6.2-1", "d03.reshape.invalid_spec", "0.11.2"):
        assert i in readme, i
    for m in re.finditer(r"\]\((docs/v1\.6\.2/[\w./\-]+)\)", readme):
        assert (ROOT / m.group(1)).exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", readme)


def test_REL162_release_notes_draft_pending_and_disclosures():
    notes = (D / "RELEASE_NOTES_v1.6.2.md").read_text(encoding="utf-8")
    assert "DRAFT" in notes and "private candidate, qualification pending" in notes
    assert all(f"| {g} |" in notes for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"))
    assert "PENDING_OWNER" in notes and "never PASS" in notes
    for i in ("AUD161-001", "W2L-01", "W2L-05", "G5-04", "DEV162-01", "OBS162-01", "FREEZE162-01", "INT-162-01",
              "INT-162-05", "Behaviour change", "Impact analysis", "d03.reshape.invalid_spec",
              "d03.time.equidistant_substitution", "SX-ACC-1.6.2-1", "PERF162-REV-1"):
        assert i in notes, i
    for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv))\)", notes):
        assert (D / m.group(1)).resolve().exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", notes)
    manual = (D / "manual_acceptance_v1.6.2.md").read_text(encoding="utf-8")
    for i in ("SX-ACC-1.6.2-1", "502", "PENDING_OWNER", "X162", "2.23", "2020-01-01", "positive network control",
              "restoration proof"):
        assert i in manual, i
    steps = (D / "OWNER_ATTENDED_STEPS.md").read_text(encoding="utf-8")
    # successor of the pre-build rule (filled after the build): the DRAFT with its placeholders, or the FINAL page of the
    # frozen candidate with no placeholder left (FREEZE162-06)
    if "DRAFT" in steps:
        assert "@@BUILD_COMMIT@@" in steps and "@@PORTABLE_SHA256@@" in steps
    else:
        assert "FINAL" in steps and not re.search(r"@@[A-Z0-9_]+@@", steps) and _gen().FROZEN in steps
    assert "PERF162-REV-1" in steps and "never disable it" in steps and "restoration proof" in steps


def test_REL162_registers_generated_and_qualification_pending():
    g = _gen()
    for name, text in g.build().items():
        assert (D / name).read_text(encoding="utf-8") == text, f"{name} is stale: run docs/v1.6.2/make_registers.py"
    dec = {r["decision_id"]: r for r in _rows("decision_register_v1.6.2.csv")}
    assert {f"OWN-162-{i:02d}" for i in range(1, 8)} <= set(dec)
    assert all(dec[f"OWN-162-{i:02d}"]["status"] == "DECIDED" for i in range(1, 8))
    assert {f"INT-162-{i:02d}" for i in range(1, 11)} <= set(dec)
    assert all(r["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for k, r in dec.items() if k.startswith("INT-162"))
    v161 = {r["decision_id"]: r for r in _rows("decision_register_v1.6.1.csv", D161)}
    assert set(v161) <= set(dec) and all(dec[k]["status"] == v161[k]["status"] for k in v161)   # carried unchanged
    dfx = {r["id"]: r for r in _rows("defect_register_v1.6.2.csv")}
    a = dfx["AUD161-001"]
    assert a["severity"].startswith("P2") and "INT-162-01" in a["decision_ids"]
    assert a["status"] == "FIXED_PENDING_QUALIFICATION"
    for w in W2L:
        assert dfx[w]["severity"].startswith("P3") and dfx[w]["status"] == "FIXED_PENDING_QUALIFICATION", w
    assert dfx["G5-04"]["severity"].startswith("P4") and dfx["G5-04"]["status"] == "FIXED_PENDING_QUALIFICATION"
    assert dfx["DEV162-01"]["severity"].startswith("P3") and dfx["FREEZE162-01"]["severity"].startswith("P4")
    assert dfx["OBS162-01"]["severity"].startswith("P4")
    v161d = {r["id"]: r for r in _rows("defect_register_v1.6.1.csv", D161)}
    assert all(dfx[i]["kind"] == v161d[i]["kind"] for i in v161d)                  # carried, kind kept
    open_p0_p2 = [i for i, r in dfx.items() if re.match(r"P[012]\b", r["severity"]) and "OPEN" in r["status"]]
    assert not open_p0_p2, open_p0_p2
    gates = {r["gate"]: r for r in _rows("Gate_Register_v1.6.2.csv")}
    assert list(gates)[:7] == [f"G{i}" for i in range(7)]
    assert gates["G4"]["raw_status"] == "PENDING_OWNER" and gates["G4"]["qualification_pending"] == "PENDING_OWNER:G4"
    for x in ("G0", "G1", "G2", "G3", "G5", "G6"):
        assert gates[x]["raw_status"] == "NOT_RUN" and gates[x]["evidence"] == "PENDING"     # nothing transferred
    assert gates["G08"]["raw_status"] == "SCOPE_ONLY"
    runs = _rows("Run_Register_v1.6.2.csv")
    qual = [r for r in runs if r["kind"].startswith("QUALIFICATION")]
    assert {r["run_key"] for r in qual} >= {"PERF_MATCHED", "OFFLINE", "SUITE_OF_RECORD", "STRESS_REGRESSION", "Q1", "Q2",
                                            "TRACE_V162_SOR", "REVIEW_REGISTER_26", "AUD161_ATTENDED_EXCEL",
                                            "PERF_V161_BASELINE_OPTIONAL"}
    # pre-freeze: no qualification result yet (successor rule: bound results only for the frozen candidate)
    assert all(r["status"] in ("NOT_RUN", "PENDING_OWNER", "PASS", "REVIEW_REQUIRED", "FAIL") for r in qual)
    assert all((r["status"] in ("NOT_RUN", "PENDING_OWNER")) == (r["evidence_path"] == "PENDING") for r in qual)
    assert all(r["tree_or_commit"] in ("PENDING", g.FROZEN) and r["tree_or_commit"] != g.BASE for r in qual)
    assert all(r["status"] == "PENDING_OWNER" for r in qual if r["run_key"].startswith(("PERF_", "OFFLINE")))
    dev = [r for r in runs if r["kind"].startswith("DEVELOPER_SIDE")]
    assert dev and all(r["gate"] == "-" and "never qualification" in r["notes"] for r in dev)
    hist = [r for r in runs if r["kind"].startswith("HISTORY_V161")]
    assert hist and all(r["gate"] == "-" and r["qualification_pending"] == "none" for r in hist)


def test_REL162_traceability_carries_the_708_v161_rows():
    with (D161 / "requirements_traceability_v1.6.1.csv").open(encoding="utf-8", newline="") as f:
        old_lines = f.read().split("\n")
    with (D / "requirements_traceability_v1.6.2.csv").open(encoding="utf-8", newline="") as f:
        new_lines = f.read().split("\n")
    assert len(old_lines) == 710 and old_lines[-1] == ""                             # header + 708 rows
    g = _gen()
    old = _rows("requirements_traceability_v1.6.1.csv", D161)
    tr = _rows("requirements_traceability_v1.6.2.csv")
    assert [r["route_id"] for r in tr[:708]] == [r["route_id"] for r in old]
    for i, (o, n) in enumerate(zip(old_lines[:709], new_lines[:709])):
        rid = tr[i - 1]["route_id"] if i else None
        if rid in g.REMAP:
            assert tr[i - 1]["v162_change"] != "UNCHANGED (v1.6.1 row)"
        else:
            assert n.startswith(o + ","), (i, rid)                                    # byte for byte + v162_change
    assert all(r["v162_change"] == "UNCHANGED (v1.6.1 row)" for r in tr[:708] if r["route_id"] not in g.REMAP)
    new_rows = tr[708:]
    assert [r["route_id"] for r in new_rows] == [r[0] for r in g.NEW_ROWS] and all(r["family_id"] == "D03" for r in new_rows)
    srcs = {f: (ROOT / f).read_text(encoding="utf-8") for f in ("tests/test_v162_aud161.py", "tests/test_v162_kit_cases.py")}
    for r in new_rows:                                                                # every mapped node exists, exactly
        assert r["v162_change"].startswith("NEW_V162") and "X162" in r["v162_change"]
        for n in r["test_node_ids"].split("; "):
            f, _, name = n.partition("::")
            assert "*" not in name and f in srcs, n
            assert re.search(r"^def " + re.escape(name) + r"\(", srcs[f], re.M), n
    from statexplore.acceptance import cases_v162
    ids = {c[0] for c in cases_v162.X162_CHECKS}
    for r in new_rows:
        for k in re.findall(r"X162\.[\w.]+", r["v162_change"]):
            assert k in ids, k
    assert all(r["qualification_pending"] == "PENDING" for r in tr)


def test_REL162_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(D / "make_capability_register.py"), "--check"], capture_output=True, text=True,
                       cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    cap = {x["id"]: x for x in _rows("capability_register_v1.6.2.csv")}
    old = {x["id"] for x in _rows("capability_register_v1.6.1.csv", D161)}
    assert set(cap) == old                                                            # no capability added by v1.6.2
    assert all(x["v162_note"].startswith("unchanged since v1.6.1") for x in cap.values())
    assert "AUD161-001" in cap["d03.reshape.invalid_spec"]["v162_note"]
    assert "G5-04" in cap["d03.time.equidistant_substitution"]["v162_note"]
