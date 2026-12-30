"""v1.7.0 records (workstream rec7): decision / defect / traceability registers (docs/v1.7.0/make_registers.py), the
capability register (docs/v1.7.0/make_capability_register.py), the decisions file, the manual acceptance plan, the
release-notes and README drafts, and the OWN-170-10 owner deferral in the qualification register.

- every register is the generator's output (never hand-edited); the v1.6.3 rows are carried byte for byte;
- decisions OWN-170-01 .. -10 (owner), INT-170-01 .. -12 (pending ratification), open owner questions;
- every review finding (R164-*, R170B/C/D/E/G-*) is a row with a valid status; CORRECTED needs a fix commit and
  existing test nodes; FREEZE163-02 / -03 stay OPEN until the frozen Q1 (INT-170-09);
- red controls: a missing test node and an unreviewed historical capability id are refused;
- the offline G4 row is OWNER_DEFERRED with OWN-170-10, never a pass; no host paths in the new public records.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.7.0"
D163 = ROOT / "docs" / "v1.6.3"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_REC170_registers_are_generated_and_carry_v163_byte_for_byte():
    r = subprocess.run([sys.executable, "-I", str(D / "make_registers.py"), "--check"], capture_output=True, text=True,
                       cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    for name, extra in (("decision_register", 1), ("defect_register", 3), ("requirements_traceability", 3)):
        old = (D163 / f"{name}_v1.6.3.csv").read_text(encoding="utf-8").splitlines()
        new = (D / f"{name}_v1.7.0.csv").read_text(encoding="utf-8").splitlines()
        o, n = list(csv.reader(io.StringIO("\n".join(old)))), list(csv.reader(io.StringIO("\n".join(new))))
        assert n[0][:-extra] == o[0]
        carried = {tuple(x[:-extra]) for x in n[1:]}
        assert all(tuple(x) in carried for x in o[1:]), name          # every v1.6.3 row, every field unchanged


def test_REC170_decisions():
    dec = {r["decision_id"]: r for r in _rows(D / "decision_register_v1.7.0.csv")}
    for i in range(1, 11):
        assert dec[f"OWN-170-{i:02d}"]["status"] == "DECIDED"
    for i in range(1, 13):
        assert dec[f"INT-170-{i:02d}"]["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION"
    for q in ("OWN-164-01", "OWN-164-02", "OQ170-01", "OQ170-02", "PERF170-C1", "PERF170-C2"):
        assert dec[q]["status"] == "OPEN_PENDING_OWNER", q
    rel = dec["OWN-170-09"]["decision"]
    assert "CONDITIONAL" in rel and "zero open P0–P2" in rel and "qualified frozen candidate" in rel
    assert "OWNER_DEFERRED" in dec["OWN-170-10"]["decision"]
    for t in ("OWN-TIME-01", "OWN-TIME-02", "OWN-TIME-03"):
        assert "still open in v1.7.0" in dec[t]["v170_note"], t
    for k in ("DEV-170-01", "DEV-170-02", "DEV-170-03", "DEV-170-B02", "DEV-170-D01", "DEV-170-D02"):
        assert any(k in r["decision"] for i, r in dec.items() if i.startswith("INT-170")), k


def test_REC170_defects():
    g = _load(D / "make_registers.py", "v170_make_registers")
    rows = _rows(D / "defect_register_v1.7.0.csv")
    new = {r["id"]: r for r in rows if r["register"] == "v1.7.0"}
    for i in range(1, 13):
        assert f"R164-{i:02d}" in new
    for k in ("R170B-P1-1", "R170C-P2-1", "R170D-P2-2", "R170E-P1-1", "R170G-1", "R170G-10", "AUD163-001",
              "AUD163-002", "REC7-01", "REC7-02"):
        assert k in new, k
    for r in new.values():
        assert r["status"].split(" ")[0] in g.STATUSES, r["id"]
        assert r["qualification_pending"] == "PENDING"
        if r["status"] == "CORRECTED":
            assert r["fix_commit"] not in ("", "-") and r["test_ids"] != "-", r["id"]
        for node in r["test_ids"].split("; "):
            assert g.node_problem(node) is None, (r["id"], node)
    for k in ("FREEZE163-02", "FREEZE163-03", "R164-04"):      # freeze preset: CORRECTED only from the frozen Q1
        if g.FROZEN is None or new[k]["status"] == "OPEN":
            assert new[k]["status"] == "OPEN", k
        else:
            assert new[k]["status"] == "CORRECTED" and g.FROZEN in new[k]["fix_commit"] and "Q1" in new[k]["evidence"], k
    assert new["REC7-01"]["status"] == "CORRECTED" and "a6b69294" in new["REC7-01"]["fix_commit"]   # freeze: fixed by integ
    carried = [r for r in rows if r["register"] != "v1.7.0" and r["id"] in ("FREEZE163-02", "FREEZE163-03")]
    assert len(carried) == 2 and all("SUPERSEDED_BY_V170_ROW" in r["v170_note"] for r in carried)
    assert new["R164-11"]["status"] == "OWNER_DECISION" and new["R170G-7-LABELS"]["status"] == "DISCLOSED"


def test_REC170_red_controls():
    g = _load(D / "make_registers.py", "v170_make_registers_red")
    assert g.node_problem("tests/test_v170_register.py::test_V170REG_no_such_test") is not None
    assert g.node_problem("tests/test_no_such_file.py::test_x") is not None
    assert g.node_problem("tests/test_v170_register.py::test_V170REG_*") is None
    g.D.append(("X-1", "K", "P4", "a", "s", "e", "none", "CORRECTED", "o", "-", ["-"]))
    with pytest.raises(SystemExit):
        g.defects()                                                      # CORRECTED without a fix / tests
    g.D[-1] = ("X-1", "K", "P4", "a", "s", "e", "none", "FIXED", "o", "abc", ["-"])
    with pytest.raises(SystemExit):
        g.defects()                                                      # unknown status
    g.D.pop()
    g.TR.append(("SEM.X.01", "SEM-X", "s", "IMPLEMENT", "", "w", ["tests/test_v170_register.py::test_nope"], "G1",
                 "src/statexplore", "A01"))
    with pytest.raises(SystemExit):
        g.traceability()                                                 # missing test node


def test_REC170_traceability_covers_spec_sections_and_tracker_rows():
    rows = [r for r in _rows(D / "requirements_traceability_v1.7.0.csv") if r["v170_change"].startswith("NEW_V170")]
    fams = {r["family_id"] for r in rows}
    assert {"SEM-A", "SEM-B", "SEM-C", "SEM-D", "SEM-E", "V164"} == fams
    tracker = {t.strip() for r in rows for t in r["v170_tracker_row"].split(";")}
    want = {"C01", "C02", "C03", "C04", "A01", "A02", "A03", *(f"B0{i}" for i in range(1, 9)),
            "C05", "C06", "C07", "C08", "D01", "D02", "D03", "D04", "E01", "E02", "E03"}
    assert want <= tracker, sorted(want - tracker)
    assert all(r["qualification_pending"] == "PENDING" and r["test_node_ids"] for r in rows)


def test_REC170_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(D / "make_capability_register.py"), "--check"], capture_output=True,
                       text=True, cwd=ROOT)
    # v1.7.1 successor: the v1.7.0 register is history once v1.7.1 adds reviewed refusal ids (docs/v1.7.1/outcomes_v171.json);
    # then the live code is checked by the v1.7.1 register, which refuses a missing v1.7.0 id and an unreviewed new one
    added = set(json.loads((ROOT / "docs/v1.7.1/outcomes_v171.json").read_text(encoding="utf-8"))["new_refusal_ids"])
    v180 = set(json.loads((ROOT / "docs/v1.8.0/outcomes_v180.json").read_text(encoding="utf-8"))["new_sem_refusal_ids"])            # v1.8.0 successor: the same one version further
    added |= v180
    if added:
        r = subprocess.run([sys.executable, str(ROOT / (("docs/v1.8.1/make_code_registers.py" if (ROOT / "docs/v1.8.1/make_code_registers.py").is_file() else "docs/v1.8.0/make_code_registers.py") if v180 else "docs/v1.7.1/make_capability_register.py")), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    cap = {x["id"]: x for x in _rows(D / "capability_register_v1.7.0.csv")}
    old = {x["id"] for x in _rows(D163 / "capability_register_v1.6.3.csv")}
    assert old <= set(cap)
    g = _load(D / "make_capability_register.py", "v170_capreg")
    hist = {k for k, x in cap.items() if x["v170_note"].startswith("NEW since v1.6.3")}
    assert hist <= g.V170_NEW_IDS
    import importlib
    import pkgutil

    import statexplore.analysis.sem as S
    for m in pkgutil.iter_modules(S.__path__):
        importlib.import_module(f"statexplore.analysis.sem.{m.name}")
    from statexplore.analysis.sem import refusals
    sem = {k for k, x in cap.items() if x["family"] == "V170_SEM_REFUSAL"}
    assert sem == set(refusals.definitions()) - added and "sem.model.latent_interaction" in sem
    assert {"sem.estimator:ML", "sem.estimator:MLR", "sem.estimator:WLSMV"} <= set(cap)
    assert "edu.sem" in cap
    assert not any("PASS" in x["live_status"] for x in cap.values())


def test_REC170_capability_register_refuses_unreviewed_historical_growth(monkeypatch):
    g = _load(D / "make_capability_register.py", "v170_capreg_red")
    # integ successor edit (REC7-01 fixed: no reviewed growth left): the red control injects a historical-hook id
    real = g._v163

    class _Grown:
        @staticmethod
        def build():
            fields, rows = real().build()
            return fields, rows + [dict(rows[0], id="edu.unreviewed_growth")]

    monkeypatch.setattr(g, "_v163", lambda: _Grown)
    with pytest.raises(SystemExit, match="unreviewed"):
        g.build()


def test_REC170_offline_owner_deferral_in_the_qualification_register():
    with (D / "register_v1.7.0.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = {r["Register row"]: r for r in csv.DictReader(f)}
    f8 = rows["F008"]
    assert "offline" in f8["Prior stage"] and f8["Status"] == "OWNER_DEFERRED" and "OWN-170-10" in f8["Evidence"]
    assert f8["Actual"] == "" and "PASS" not in f8["Disposition"]
    for k in ("F009", "F010"):                                           # timing and Excel continue (not deferred)
        assert rows[k]["Status"] == "PENDING", k


def test_REC170_documents():
    man = (D / "manual_acceptance_v1.7.0.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.7.0-1" in man and "532" in man and "OWNER_DEFERRED" in man and "OWN-170-10" in man
    notes = (D / "RELEASE_NOTES_v1.7.0.md").read_text(encoding="utf-8")
    # freeze successor (records commit): the draft became the notes of the frozen candidate (no placeholder left)
    assert notes.startswith(("# StatExplore 1.7.0: release notes (DRAFT", "# StatExplore 1.7.0: release notes (frozen candidate"))
    if not notes.startswith("# StatExplore 1.7.0: release notes (DRAFT"):
        assert "@@" not in notes and "private candidate" not in notes and "PENDING the freeze" not in notes
    for s in ("R170G-7-LABELS", "session only", "No BCa", "without SE", "multigroup and ordered bootstrap are refused",
              "FIML multigroup invariance", "theta parameterization is untested", "POSIX", "OWNER_DEFERRED",
              "PENDING_OWNER"):
        assert s in notes, s
    readme = (D / "README_v1.7.0_draft.md").read_text(encoding="utf-8")
    assert "**New in 1.7.0**" in readme and "**Current version: 1.7.0**" in readme
    assert "**Download (1.7.0):** not available yet" in readme
    live = (ROOT / "README.md").read_text(encoding="utf-8")       # freeze successor: the freeze applied the draft
    # publication successor: once v1.7.0 is published the live README names its tagged downloads instead
    published = "**Download (1.7.0):** the [release v1.7.0](https://github.com/rursteve2/statexplore/releases/tag/v1.7.0)" in live
    # v1.7.1 successor: 1.7.1 is the private candidate; 1.7.0 stays the current (published) version until 1.7.1 is published
    v171 = "**New in 1.7.1** (private candidate" in live
    v180_out = "releases/tag/v1.8.0" in live                      # v1.8.0 publication successor
    v181_out = "releases/tag/v1.8.1" in live                      # v1.8.1 publication successor
    assert f"**Current version: {'1.8.1' if v181_out else '1.8.0' if v180_out else '1.7.0' if v171 or '**New in 1.7.1**' not in live else '1.7.1'}**" in live and published != ("**Download (1.7.0):** not available yet" in live)
    v180 = "**New in 1.8.0** (private candidate" in live          # v1.8.0 successor: the private candidate is 1.8.0
    assert published != ("private candidate" in live) or (v171 and "**Download (1.7.1):** not available yet" in live) \
        or (v180 and "**Download (1.8.0):** not available yet" in live) \
        or ("**New in 1.8.1** (private candidate" in live and "**Download (1.8.1):** not available yet" in live)          # v1.8.1 successor
    assert "**New in 1.7.0**" in live and live.index("**New in 1.7.0**") < live.index("**New in 1.6.3**")


def test_REC170_new_public_records_have_no_host_paths():
    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/mnt/|\\Users\\|/home/|sx_v1\d\d_work", re.I)
    for name in ("DECISIONS_v1.7.0.md", "make_registers.py", "make_capability_register.py", "RELEASE_NOTES_v1.7.0.md",
                 "manual_acceptance_v1.7.0.md", "README_v1.7.0_draft.md"):
        assert not pat.search((D / name).read_text(encoding="utf-8")), name
    for r in _rows(D / "decision_register_v1.7.0.csv"):                  # carried history rows keep their wording
        if r["v170_note"] == "NEW_V170":
            assert not pat.search(" ".join(r.values())), r["decision_id"]
    for r in _rows(D / "defect_register_v1.7.0.csv"):
        if r["register"] == "v1.7.0":
            assert not pat.search(" ".join(r.values())), r["id"]
    for r in _rows(D / "requirements_traceability_v1.7.0.csv"):
        if r["v170_change"].startswith("NEW_V170"):
            assert not pat.search(" ".join(r.values())), r["route_id"]
