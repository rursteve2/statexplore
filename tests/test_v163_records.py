"""v1.6.3 pre-freeze records: version metadata, the DRAFT release notes, the manual acceptance plan with the real-Excel
checklist, the owner-attended steps (portable-first), the generated v1.6.3 registers (byte-identical regeneration;
qualification fields PENDING; G4 PENDING_OWNER, never PASS before the owner's runs; nothing transferred from v1.6.2;
every v1.6.2 row carried unchanged), the qualification register (the owner's 27 baseline rows byte-identical) and the
privacy of the records. Successor rule for the freeze: bound results only for the frozen candidate (FROZEN); the post-freeze branches are preset
in the build commit (lesson FREEZE162-06), so the frozen source carries the rule its records commit is checked with."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.6.3"
D162 = ROOT / "docs" / "v1.6.2"
HANDOFF = Path(os.environ.get("SX_V163_HANDOFF", r"E:\sx_v163_work\in"))


def _gen(name="make_registers.py"):
    spec = importlib.util.spec_from_file_location("v163_" + name[:-3], D / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows(name, d=D):
    with (d / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _lines(p: Path) -> list[str]:
    with p.open(encoding="utf-8", newline="") as f:
        return f.read().split("\n")


def test_REL163_version_and_stable_label():
    import statexplore

    v = statexplore.__version__        # v1.7.0 successor rule: 1.7.0 (pinned exactly by tests/test_v170_kit.py)
    assert v in ("1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_REL163_release_notes_manual_and_owner_steps():
    notes = (D / "RELEASE_NOTES_v1.6.3.md").read_text(encoding="utf-8")
    assert "DRAFT" in notes and "private candidate, qualification pending" in notes and "no publication claim" in notes
    assert all(f"| {g} |" in notes for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"))
    assert "PENDING_OWNER" in notes and "never PASS" in notes
    assert not re.search(r"1\.6\.3 (?:stable )?(?:is|has been) published", notes, re.I)
    for i in ("AUD162-001", "AUD162-002", "TIME-D1", "TIME-D2", "TIME-P4-01", "OBS162-01", "FREEZE162-05", "REV1-P3-2",
              "INT-163-03", "Behaviour change", "Impact analysis", "d03.reshape.invalid_spec", "SX-ACC-1.6.3-1",
              "PERF163-REV-1", "0.11.3"):
        assert i in notes, i
    for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv))\)", notes):
        assert (D / m.group(1)).resolve().exists(), m.group(1)
    assert not re.search(r"\b[0-9a-f]{40}\b", notes)
    manual = (D / "manual_acceptance_v1.6.3.md").read_text(encoding="utf-8")
    for i in ("SX-ACC-1.6.3-1", "509", "PENDING_OWNER", "X163", "2.24", "2020-01-01", "positive network control",
              "restoration proof", "PERF163-C1", "PERF163-C2"):
        assert i in manual, i
    steps = (D / "OWNER_ATTENDED_STEPS_v1.6.3.md").read_text(encoding="utf-8")
    # preset successor rule (build commit, lesson FREEZE162-06): the DRAFT with its placeholders before the freeze, or the
    # FINAL page of the frozen candidate with no placeholder left
    if "DRAFT" in steps:
        assert "@@BUILD_COMMIT@@" in steps and "@@PORTABLE_SHA256@@" in steps   # filled after the build
    else:
        assert "FINAL" in steps and not re.search(r"@@[A-Z0-9_]+@@", steps) and _gen().FROZEN in steps
    assert "PERF163-REV-1" in steps and "never disable it" in steps and "restoration proof" in steps
    assert "SX163OB" in steps and "Preflight.cmd" in steps and "EXCEL_CHECKLIST_v1.6.3.md" in steps
    excel = (D / "EXCEL_CHECKLIST_v1.6.3.md").read_text(encoding="utf-8")
    for owner_facing in (steps, excel):                          # portable-first: no developer drive / user paths
        assert not re.search(r"\b[A-Z]:[\\/]|/mnt/[a-z]/|\\Users\\|%USERPROFILE%", owner_facing)


def test_REL163_excel_checklist_cases_and_exact_texts():
    excel = (D / "EXCEL_CHECKLIST_v1.6.3.md").read_text(encoding="utf-8")
    for c in ("C1", "C2", "C3", "C4", "C5"):
        assert f"**{c} " in excel, c
    for t in ("ticks as times. Choose the Date / time coding with explicit units",
              "Rows with a missing time value (excluded from the visit checks below): 1",
              "text that is not a fixed, complete date ('now')", "Duplicate (person, time) cells: 1 (ties with different "
              "values: 1)", "(gaps between distinct times 2 to 2)", "repeated-measures eligible): y 1",
              "datetime origin 'now' is not a fixed, complete ISO date / time", "'today'", "Inspect / long → wide…",
              "File > Import Dataset…", "second time", "evidence\\excel\\"):
        assert t in excel, t


def test_REL163_excel_texts_match_the_live_inspector(tmp_path):
    """The quoted report lines are what the inspector shows for the checklist's workbooks (same calls as the dialog)."""
    import datetime as dt

    from openpyxl import Workbook

    from statexplore.analysis.structure_checks import inspect
    from statexplore.core.derive import DeriveRefused
    from statexplore.core.importers import import_xlsx
    from statexplore.core.structure import LongToWideSpec, TimeCoding

    def report(rows, kind, units, origin):
        wb = Workbook()
        ws = wb.active
        ws.append(["pid", "t", "y"])
        for r in rows:
            ws.append(list(r))
        p = tmp_path / f"w{len(list(tmp_path.iterdir()))}.xlsx"
        wb.save(p)
        ds = import_xlsx(p)
        try:
            tc = TimeCoding(kind, units=units, origin=origin, levels=None, continuous=True)
            tc.validate()
            s = LongToWideSpec(["pid"], "t", ["y"], tc, None)
            return "\n".join(inspect(ds, s.person, s.time, s.values, group=s.group, nested=s.nested,
                                     coding=s.time_coding).lines())
        except DeriveRefused as e:
            return f"Refused: {e}"

    excel = re.sub(r"\s+", " ", (D / "EXCEL_CHECKLIST_v1.6.3.md").read_text(encoding="utf-8"))
    d1, d3 = dt.datetime(2020, 1, 1), dt.datetime(2020, 1, 3)
    cases = [([(1, d1, 5), (1, None, 6)], "numeric", "days", None), ([(1, d1, 5), (1, None, 6)], "datetime", "days",
             "2020-01-01"), ([(1, "now", 5), (1, "now", 6)], "datetime", "seconds", "2020-01-01"),
             ([(1, d1, 5), (1, d1, 6)], "datetime", "seconds", "2020-01-01"),
             ([(1, d1, 5), (1, d3, 6)], "datetime", "days", "2020-01-01"), ([(1, d1, 5), (1, d3, 6)], "datetime", "days",
             "now"), ([(1, d1, 5), (1, d3, 6)], "datetime", "days", "today")]
    for rows, kind, units, origin in cases:
        a, b = report(rows, kind, units, origin), report(rows, kind, units, origin)
        assert a == b                                                       # identical on both presses
        if a.startswith("Refused: "):
            core = a.split(": ", 2)[2].split(" [d03.reshape.invalid_spec]")[0]
            assert core.replace("'today'", "'now'") in excel or core in excel, core
        else:
            for line in a.split("\n"):
                if line.startswith(("Duplicate (person", "Rows with a missing", "Persons with >= 2 distinct")):
                    assert line in excel or line.split(" -- ")[0] in excel, line


def test_REL163_registers_regenerate_byte_identically():
    g = _gen()
    for name, text in g.build().items():
        assert (D / name).read_bytes() == text.encode("utf-8"), f"{name} is stale: run docs/v1.6.3/make_registers.py"
    assert g.FROZEN is None or re.fullmatch(r"[0-9a-f]{40}", g.FROZEN)


def test_REL163_decisions_table_ids_and_carried_rows():
    g = _gen()
    ids = [i for i, _ in g.decision_rows()]
    assert len(ids) == len(set(ids))
    own = {f"OWN-163-{i:02d}" for i in range(1, 12)} | {f"OWN-163-08.{i}" for i in range(1, 7)} | \
        {f"OWN-163-09.{i}" for i in range(1, 8)}
    ints = {f"INT-163-{i:02d}" for i in range(1, 17)}
    opens = {f"OWN-TIME-0{i}" for i in range(1, 5)} | {"PERF163-C1", "PERF163-C2"}
    assert set(ids) == own | ints | opens
    dec = {r["decision_id"]: r for r in _rows("decision_register_v1.6.3.csv")}
    assert all(dec[i]["status"] == "DECIDED" and dec[i]["kind"] == "OWNER_DECISION" for i in own)
    assert all(dec[i]["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for i in ints)
    assert all(dec[i]["status"] == "OPEN_PENDING_OWNER" for i in opens)
    body = {i: b for i, b in g.decision_rows()}
    assert "API only" in body["INT-163-02"] and "owner's disposition" in body["INT-163-02"]
    for t in ("relative", "time-only", "partial", "locale", "UTC offsets", "mixed ISO forms", "20200101"):
        assert t in body["INT-163-03"], t
    assert "PERF163-C2" in body["INT-163-12"] and "SX-ACC-1.6.3-1" in body["INT-163-10"] and "0.11.3" in body["INT-163-11"]
    old, new = _lines(D162 / "decision_register_v1.6.2.csv"), _lines(D / "decision_register_v1.6.3.csv")
    carried = new[1 + len(ids):]
    assert len(carried) == len(old) - 1 and all(n.startswith(o + ",") for o, n in zip(old[1:-1], carried[:-1]))
    assert new[0].startswith(old[0] + ",")


def test_REL163_defects_gates_runs_pending():
    dfx = {r["id"]: r for r in _rows("defect_register_v1.6.3.csv")}
    for i, sev in (("AUD162-001", "P2"), ("AUD162-002", "P2"), ("TIME-D1", "P2"), ("TIME-D2", "P3"), ("TIME-P4-01", "P4"),
                   ("FREEZE162-05", "P4"), ("OBS162-01", "P4"), ("REV1-P3-1", "P3"), ("REV1-P3-2", "P3")):
        assert dfx[i]["severity"].startswith(sev) and dfx[i]["register"] == "v1.6.3", i
    assert "BLOCKING_PENDING_OWNER_DISPOSITION" in dfx["AUD162-002"]["status"]
    assert "API only" in dfx["AUD162-002"]["severity"]
    assert {f"REV1-P4-0{i}" for i in range(1, 7)} <= set(dfx)
    frozen = _gen().FROZEN          # preset successor rule (build commit): pre-build state, or bound to the frozen build
    v163 = [r for r in dfx.values() if r["register"] == "v1.6.3"]
    ok = ("CORRECTED_PENDING_FREEZE", "OPEN_DISCLOSED", "DISCLOSED") + (("CORRECTED_IN_FROZEN_BUILD",) if frozen else ())
    assert all(r["status"].startswith(ok) for r in v163)
    assert not any("PASS" in r["status"] or r["status"].startswith("FIXED") for r in v163)   # nothing passed pre-build
    open_p0_p2 = [i for i, r in dfx.items() if re.match(r"P[012]\b", r["severity"]) and "OPEN" in r["status"]]
    assert not open_p0_p2, open_p0_p2
    old = _lines(D162 / "defect_register_v1.6.2.csv")
    new = _lines(D / "defect_register_v1.6.3.csv")
    assert all(n.startswith(o + ',"carried from v1.6.2 unchanged') for o, n in zip(old[1:-1], new[1:len(old) - 1]))
    assert new[0].startswith(old[0] + ",")
    gates = {r["gate"]: r for r in _rows("Gate_Register_v1.6.3.csv")}
    assert list(gates)[:7] == [f"G{i}" for i in range(7)] and gates["G08"]["raw_status"] == "SCOPE_ONLY"
    assert gates["G4"]["raw_status"] == "PENDING_OWNER" and gates["G4"]["qualification_pending"] == "PENDING_OWNER:G4"
    for x in ("G0", "G1", "G2", "G3", "G5", "G6"):
        if frozen and gates[x]["raw_status"] != "NOT_RUN":   # evidence recorded; the verdict stays the reviewer's
            assert gates[x]["raw_status"] == "EVIDENCE_RECORDED" and gates[x]["candidate_commit"] == frozen
            assert gates[x]["evidence"] != "PENDING" and gates[x]["reviewer_disposition"].startswith("PENDING")
            assert gates[x]["qualification_pending"] == f"PENDING:{x}"
        else:
            assert gates[x]["raw_status"] == "NOT_RUN" and gates[x]["evidence"] == "PENDING"
    runs = _rows("Run_Register_v1.6.3.csv")
    qual = [r for r in runs if r["kind"].startswith("QUALIFICATION")]
    assert {r["run_key"] for r in qual} >= {"SUITE_OF_RECORD", "Q1", "Q2", "EXCEL_ATTENDED", "PERF_MATCHED", "OFFLINE",
                                            "TRACE_V163_SOR", "CONDITIONAL_MAP_SOR", "QUAL_REGISTER", "PF130_SUCCESSOR",
                                            "TIME_AUDIT_CANDIDATE", "POWER_RECHECK", "PERF_V161_BASELINE_OPTIONAL"}
    for r in qual:
        if frozen and r["status"] not in ("NOT_RUN", "PENDING_OWNER"):   # a freeze run of the frozen build only
            assert r["tree_or_commit"] == frozen and r["evidence_path"] != "PENDING" and r["raw_result"] != "PENDING"
        else:
            assert r["status"] in ("NOT_RUN", "PENDING_OWNER") and r["evidence_path"] == "PENDING"
    owner = [r for r in qual if r["run_key"].startswith(("PERF_", "OFFLINE", "EXCEL"))]
    assert all(r["status"] == "PENDING_OWNER" and r["evidence_path"] == "PENDING" for r in owner)
    dev = [r for r in runs if r["kind"].startswith("DEVELOPER_SIDE")]
    assert dev and all(r["gate"] == "-" and "never qualification" in r["notes"] for r in dev)
    hist = [r for r in runs if r["kind"].startswith("HISTORY_V162")]
    assert hist and all(r["gate"] == "-" and r["qualification_pending"] == "none" for r in hist)


def test_REL163_traceability_carries_the_711_v162_rows():
    g = _gen()
    old_lines = _lines(D162 / "requirements_traceability_v1.6.2.csv")
    new_lines = _lines(D / "requirements_traceability_v1.6.3.csv")
    assert len(old_lines) == 713 and old_lines[-1] == ""                             # header + 711 rows
    tr = _rows("requirements_traceability_v1.6.3.csv")
    old = _rows("requirements_traceability_v1.6.2.csv", D162)
    assert [r["route_id"] for r in tr[:711]] == [r["route_id"] for r in old]
    for i, (o, n) in enumerate(zip(old_lines[:712], new_lines[:712])):
        rid = tr[i - 1]["route_id"] if i else None
        if rid in g.REMAP:
            assert tr[i - 1]["v163_change"].startswith("REMAP_V163")
        else:
            assert n.startswith(o + ","), (i, rid)
    assert set(g.REMAP) == {"X02.backlog_p4"}
    new_rows = tr[711:]
    assert [r["route_id"] for r in new_rows] == [r[0] for r in g.NEW_ROWS]
    srcs: dict[str, str] = {}
    for r in new_rows + [x for x in tr if x["route_id"] in g.REMAP]:              # every mapped node exists, exactly
        for n in r["test_node_ids"].split("; "):
            f, _, name = n.partition("::")
            srcs.setdefault(f, (ROOT / f).read_text(encoding="utf-8"))
            assert "*" not in name and re.search(r"^def " + re.escape(name) + r"\(", srcs[f], re.M), n
    from statexplore.acceptance import cases_v163
    kit_ids = {c[0] for c in cases_v163.X163_CHECKS}
    for r in new_rows:
        assert r["v163_change"].startswith("NEW_V163") and r["family_id"] == "D03"
        for k in re.findall(r"X163\.[\w.]+", r["v163_change"]):
            assert k in kit_ids or any(x.startswith(k.rstrip(".") + ".") for x in kit_ids), k


def test_REL163_qualification_register_27_baseline_rows_byte_identical():
    g = _gen()
    src = (D / "qualification" / "Qualification_27_owner.csv").read_bytes()
    assert hashlib.sha256(src).hexdigest() == g.Q27_SHA256
    owner = list(csv.reader(io.StringIO(src.decode("utf-8-sig"), newline="")))
    out_text = (D / "qualification" / "Qualification_Register_v1.6.3.csv").read_bytes().decode("utf-8")
    assert out_text.startswith("\ufeff")
    reg = list(csv.reader(io.StringIO(out_text[1:], newline="")))
    assert reg[0][:11] == owner[0] and len(owner) == 28
    raw_owner = src.decode("utf-8-sig").split("\r\n")
    raw_reg = out_text[1:].split("\r\n")
    for k in range(1, 28):
        o, n = owner[k], reg[k]
        assert n[:6] == o[:6], k
        buf = io.StringIO()
        csv.writer(buf, lineterminator="").writerow(o[:6])
        prefix = buf.getvalue() + ","
        assert raw_owner[k].startswith(prefix) and raw_reg[k].startswith(prefix), k     # baseline bytes identical
        row = dict(zip(reg[0], n))
        if g.FROZEN is None:
            assert row["v1.6.3 stage"] == "" and row["Raw result"] == "NOT RUN" and row["Disposition"] == "PENDING_FREEZE"
            assert row["Evidence path and hash"] == ""
        assert row["Independent review"] == "PENDING"
        assert row["Register row"] == f"B{k:02d}"
    new = [dict(zip(reg[0], r)) for r in reg[28:] if r]
    assert new and all(r["Origin"] == "New" for r in new)
    if g.FROZEN is None:
        assert all(r["Raw result"] == "NOT RUN" for r in new)
    stages = {r["Prior stage"] for r in new}
    assert {"v163_aud162/stage.json", "v163_time/stage.json", "v163_kit/stage.json", "v163_records/stage.json",
            "q2_v163_aud162/stage.json"} <= stages
    allrows = [dict(zip(reg[0], r)) for r in reg[1:] if r]
    assert not any("PASS" in r["Disposition"] for r in allrows)          # the disposition is the reviewer's
    for r in allrows:      # never transferred: a raw PASS only from a v1.6.3 run of the frozen build, with its evidence hash
        if g.FROZEN is None:
            assert "PASS" not in r["Raw result"]
        elif "PASS" in r["Raw result"]:
            assert re.search(r"F163|v163|v1\.6\.3", r["Evidence path and hash"]), r["Register row"]
            assert re.search(r"\b[0-9a-f]{64}\b", r["Evidence path and hash"]), r["Register row"]
            assert "SX_F162_" not in r["Evidence path and hash"], r["Register row"]
    mp = [r for r in allrows if r["Prior stage"].startswith("matched_power")]
    assert mp and all("Q2-POWER-ENV" in r["Original failure / test ids preserved"] and "not a runtime pass"
                      in r["Scope-specific approval (not a runtime pass)"] for r in mp)
    kit = next(r for r in allrows if r["Prior stage"] == "v162_kit/stage.json")
    assert "test_F162_final_manifest_written_after_binding_and_clean_preflight" in kit["Original failure / test ids preserved"]


def test_REL163_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(D / "make_capability_register.py"), "--check"], capture_output=True, text=True,
                       cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    cap = {x["id"]: x for x in _rows("capability_register_v1.6.3.csv")}
    assert set(cap) == {x["id"] for x in _rows("capability_register_v1.6.2.csv", D162)}   # no capability added
    assert all(x["v163_note"].startswith("unchanged since v1.6.2") for x in cap.values())
    assert "AUD162-001" in cap["d03.reshape.invalid_spec"]["v163_note"]


def test_REL163_records_privacy():
    """No user / computer names, user-profile paths or the owner's name in the v1.6.3 records and the new tests."""
    files = [p for p in D.rglob("*") if p.is_file() and p.suffix in (".md", ".csv", ".py", ".json")]
    files += [ROOT / "tests" / "test_v163_records.py", ROOT / "tests" / "test_v163_records_reconciliation.py"]
    tokens = {t for t in (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME"), os.environ.get("USER")) if t
              and len(t) >= 4}
    msg = HANDOFF / "StatExplore_v1.6.3_Developer_Message.md"
    if msg.is_file():                                          # the owner's signature line, read at run time only
        sig = [ln.strip() for ln in msg.read_text(encoding="utf-8").splitlines() if ln.strip()][-1]
        tokens |= {sig} | {w for w in sig.split() if len(w) >= 4}
    for p in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        assert not re.search(r"[A-Za-z]:[\\/]+Users[\\/]", text), p
        assert not any("@" + d in text for d in ("yahoo", "gmail", "outlook", "hotmail")), p
        for t in tokens:
            assert not re.search(r"(?<![\w])" + re.escape(t) + r"(?![\w])", text, re.I), (p, "identifier")
