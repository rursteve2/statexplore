"""Builds the v1.6.0 registers from the repository records (never hand-edited), following the v1.5.1 make_registers
pattern (quoted CSV, LF, PENDING until a qualification run is bound). Qualification fields stay PENDING: this is the
pre-freeze generator; the qualification fills them from bound evidence only.

Usage:
    python docs/v1.6.0/make_registers.py [--check]

Outputs (docs/v1.6.0/):
- decision_register_v1.6.0.csv            every OWN-160-* / OWN-151-07 owner decision and INT-160-* integrator
                                          decision of OWNER_DECISIONS_CHAT.md (text verbatim, date from its section)
- defect_register_v1.6.0.csv              the disclosed items: OWN-160-09 calibration refusals, the four P4 known
                                          estimator properties (KNOWN_ESTIMATOR_PROPERTIES.md), owner-decided
                                          limitations and the PF v0.18.0 gaps
- Gate_Register_v1.6.0.csv                G0 - G6 (protocol 11), all PENDING
- Run_Register_v1.6.0.csv                 developer-side broad runs (never qualification) + every qualification run
                                          (PENDING until it ran)
- requirements_traceability_v1.6.0.csv    every route of binding/ROUTE_ROSTER.csv -> family -> planned disposition ->
                                          test node ids whose name carries the family id -> gate; qualification PENDING
`--check` exits 1 when a written file differs from what the records give now.
"""
from __future__ import annotations

import csv
import io
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
VERSION = "1.6.0"
PENDING = "PENDING"
GATES = {   # protocol 11 (handoff) gates G0-G6; the scope text is the binding plan, the status comes from RESULTS only
    "G0": "identity: v1.5.1 baseline / ancestry and the exact frozen candidate (portable, exe, source, kit, ATA, runtime, "
          "PF v0.18.0, roster, runner manifests; build metadata 1.6.0, candidate null, clean)",
    "G1": "science: route registry CORE / VERIFY dispositions, native R and independent oracles, refusals (source suite "
          "v1.6 stages, PF v0.18.0, route crosswalk)",
    "G2": "integration: acceptance kit SX-ACC-1.6.0-1 on the real display (483 / 12, N1) and ATA adapter 0.11.0 / "
          "ATA-CONTRACT-1.10.0 (frozen + killed pilots, configured suite)",
    "G3": "regression: entire source suite of record on the frozen roster (runner F160, JUnit reconciled, declared skips "
          "only)",
    "G4": "matched performance (PERF_OFFLINE_PROTOCOL Part A + revisions PERF-REV-1 / PERF-REV-2, OWN-160-20 / -21) and actual offline "
          "firewall-block qualification (Part B, OWN-160-02)",
    "G5": "Q1 / Q2 on the same frozen build + fresh-context AI review (developer side; not independent certification)",
    "G6": "acceptance: no open P0-P2, dispositions, identifier gate on every public asset (OWN-160-14), owner authorization "
          "(OWN-160-01)",
}
QUAL_RUNS = [   # (run_key, scope, gate)
    ("G0_IDENTITY", "frozen candidate identity manifest + binding (hashes, provenance, inventory)", "G0"),
    ("ATA_PILOTS", "ATA source / frozen / killed pilots (adapter 0.11.0)", "G2"),
    ("SUITE_OF_RECORD", "source suite of record (clean extract, frozen roster, ATA env)", "G3"),
    ("KIT_REAL_DISPLAY", "acceptance kit SX-ACC-1.6.0-1, real display", "G2"),
    ("ATA_CONFIGURED", "configured ATA", "G2"),
    ("PERF_MATCHED", "matched performance v1.4.0 / v1.5.0 / v1.5.1 / v1.6.0, 2 + 20 in 3 blocks (PERF-REV-1)", "G4"),
    ("PERF_NEW_CALIBRATION", "new-workload calibration A 2 + 5: LM-W02, MI-W11, ME-W01, PW-W01 (PERF-REV-2)", "G4"),
    ("PERF_NEW_TIMING", "new-workload timing A 2 + 5: the same four (PERF-REV-2)", "G4"),
    ("PERF_NEW_SMOKE", "functional smoke of the other new-only workloads, no timing claim (PERF-REV-2, developer-run)", "G4"),
    ("OFFLINE", "firewall-block offline run (OWN-160-02)", "G4"),
    ("Q1", "Q1 round (runner F160, operator agent)", "G5"),
    ("Q2", "Q2 round (runner F160, operator agent)", "G5"),
    ("IDENTIFIER_GATE", "identifier gate over the staged release assets", "G6"),
]
# Bound results (filled from evidence only; anything absent stays PENDING / NOT_RUN). Values:
# (commit, artifact_sha256, evidence, raw_result, status) for runs; (commit, artifact_sha256, evidence, raw_status,
# reviewer_disposition) for gates.
FROZEN = "3b4309b47641b6deb65977f7d58f5e85f158ab63"   # frozen candidate (attempt 4; WS_FREEZE_NOTES.md section 2)
RUN_RESULTS: dict[str, tuple[str, str, str, str, str]] = {   # key -> (commit, evidence, raw_result, status, note)
    "G0_IDENTITY": (FROZEN, "freeze/candidate_SHA256SUMS.txt; E:/sx160fq/BINDING_F160.json (hashes, provenance, inventory)",
                    "portable 92c336a7..., exe 5066ef98..., source b6f3f2be..., kit 9aa72e7a..., ATA kit e15a8ca3...; "
                    "_build.json 1.6.0 / candidate null / clean; ancestry 2d8f5fd + 241076d + fa919a9 checked; runtime "
                    "inventory = INVENTORY_PIN_160 (8882 files, 159 packages)", "PASS",
                    "developer-side binding; the runner's identity_g0 stage re-checks in Q1"),
    "ATA_PILOTS": (FROZEN, "freeze/ata/pilots (source, frozen, killed)", "source and frozen: 49 CONTRACT_PASS + 2 REFUSAL_PASS, "
                   "32 A3 GUI_PASS, runtime 8882 files verified; killed pilot (--timeout 3): genuine BLOCKED cases",
                   "PASS", "adapter 0.11.0, controller digest d4fda1f6..."),
    "SUITE_OF_RECORD": (FROZEN, "freeze/sor/run (junit/, logs/, reconciliation.json, suite_manifest.json)",
                        "RECONCILED: 9957 roster nodes, 9693 PASS, 0 FAIL, 0 ERROR, 264 declared skips, 0 NOT_RUN",
                        "PASS", "clean source extract, frozen roster F160, ATA env; earlier attempts kept as evidence"),
    "KIT_REAL_DISPLAY": (FROZEN, "freeze/kitx/.../results (StatExplore_v1.6.0_Acceptance_Results_20261216_012825_072.zip "
                         "999d9ccb...; native_dialogs_results_20261216_014611.json)",
                         "SX-ACC-1.6.0-1 real display: 483 / 483 PASS, 0 FAIL, 0 BLOCKED, 12 measurements recorded, 16 native "
                         "dialog interactions, 0 Qt widget dialogs; standalone N1 9 / 9", "PASS",
                         "automated real display (UI Automation), not a person's session"),
    "ATA_CONFIGURED": (FROZEN, "freeze/ata/out_q (recon.json, adapter_configured.xml, py313_unittest.txt)",
                       "ACCOUNTED (QUALIFICATION RUN): 447 testcases passed + 15 subtests, ATA_REQUIRE_FROZEN=1, "
                       "CPython 3.11 + 3.13", "PASS", ">= the inherited configured inventory 429 (bind_f160 ata check)"),
    "Q1": (FROZEN, "E:/sx160fq/Results/SX_F160_Q1_20261216_053307_7eb35a02.zip (20ebb6c6...)",
           "62 stages: 46 PASS_WITHIN_SCOPE, 16 REVIEW_REQUIRED (13 skip-only suites, matched_power host anchor, pf017 "
           "inherited NOT_RUN, pf018 identity only), 0 FAIL / BLOCKED stages; raw check-level FAIL Q2-POWER-ENV (historical "
           "anchor host); 2 BLOCKED stages of Q1 053010 (runner defect) retried with --retry-blocked", "REVIEW_REQUIRED",
           "dispositioned by the G5 review (GO, f6cee02)"),
    **{k: ("not run", "not run before the release (post-release: docs/v1.6.0/OWNER_ATTENDED_STEPS.md)", "not run",
            "DEFERRED", "DEFERRED_OWNER_APPROVED (OWN-160-23); not PASS")
       for k in ("PERF_MATCHED", "PERF_NEW_CALIBRATION", "PERF_NEW_TIMING", "PERF_NEW_SMOKE", "OFFLINE")},
    "Q2": (FROZEN, "E:/sx160fq/Results/SX_F160_Q2_20261216_071603_4fad25b9.zip (803bf2cb...)",
           "40 stages: 32 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED (path_long inherited long-path refusal, matched_power host "
           "anchor, 3 declared-skip suites, pf017, pf018, q2_v160_adversarial declared skips), 0 FAIL / BLOCKED stages; raw "
           "check-level FAIL Q2-POWER-ENV (historical anchor host)",
           "REVIEW_REQUIRED", "dispositioned by the G5 review (GO, f6cee02)"),
}
GATE_RESULTS = {   # gate -> (commit, artifact_sha256, evidence, raw_status, reviewer_disposition)
    "G4": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647",
           "not run before the release; post-release procedure docs/v1.6.0/OWNER_ATTENDED_STEPS.md", "DEFERRED",
           "DEFERRED_OWNER_APPROVED (OWN-160-23): offline and matched performance deferred to post-release manual "
           "owner testing; not PASS"),
    "G0": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647", "G0_IDENTITY; Q1 identity_g0",
           "PASS", "GO (G5 fresh review, docs/v1.6.0/qualification/G5_REVIEW.md, f6cee02)"),
    "G1": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647",
           "SUITE_OF_RECORD v160 stages; Q1 route_registry_crosswalk; Q1 / Q2 pf018", "PASS",
           "GO (G5 review f6cee02); PF v0.18.0 identity only and PF121 / PF128 / PF130 absent accepted as a known gap (OWN-160-25)"),
    "G2": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647",
           "KIT_REAL_DISPLAY; ATA_PILOTS; ATA_CONFIGURED", "PASS", "GO (G5 fresh review, docs/v1.6.0/qualification/G5_REVIEW.md, f6cee02)"),
    "G3": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647", "SUITE_OF_RECORD", "PASS",
           "GO (G5 fresh review, docs/v1.6.0/qualification/G5_REVIEW.md, f6cee02)"),
    "G5": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647", "Q1; Q2 (raw REVIEW_REQUIRED stages dispositioned)", "PASS",
           "GO (G5 fresh review, docs/v1.6.0/qualification/G5_REVIEW.md, f6cee02)"),
    "G6": (FROZEN, "92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647",
           "no open P0-P2; P3-1..3 closed (OWN-160-25, ledger, evidence); P4 dispositioned; identifier gate PASS on the "
           "bundle", "READY", "PENDING: owner publication authorization (OWN-160-01) on the exact bundle"),
}
DEV_RUNS = [   # developer-side broad runs recorded in the workstream notes (never qualification evidence)
    ("DEV_IFIX3_BROAD", "ws ifix3 broad run (all test_v160_* + 20 inherited files)", "fd24a8c",
     "logs/ifix3.txt, logs/ifix3.xml", "3548 passed, 11 skipped, 1 failed (FQ160 stage rule: integ2)",
     "docs/v1.6.0/WS_IFIX_NOTES.md (Round 3 result)"),
    ("DEV_PREFREEZE_BROAD", "ws prefreeze broad run (runprefreeze.bat)", "v16/prefreeze",
     "logs/prefreeze.txt, logs/prefreeze.xml", "see docs/v1.6.0/WS_PREFREEZE_NOTES.md", "docs/v1.6.0/WS_PREFREEZE_NOTES.md"),
]
OWN09 = [   # OWN-160-09 calibration failures shipped as typed refusals (evidence: workstream notes)
    ("m01.random_slopes.unverified", "M01", "multilevel mediation with random a / b paths",
     "K5 joint MC coverage J30 0.817 / 0.796, J100 0.945 / 0.921 (between FAIL)", "docs/v1.6.0/WS_MED_NOTES.md"),
    ("v02.validation.glmm.uncalibrated", "V02", "GLMM (binary, Laplace) predictive validation",
     "mean(y - p_hat) 0.00224 = 7.2 MCSE (> 4)", "docs/v1.6.0/WS_AMD_NOTES.md; "
     "tests/fixtures/v160/PF125_amd_group_time/CALIBRATION.md"),
    ("i05.pool.calibration_failed", "I05", "pooled alpha, ICC(1) and variance components",
     "C3 FAIL: alpha bias 5.5 / 8.8 MCSE, ICC bias -0.025 / -0.039, I1 withheld 7.8 %",
     "docs/v1.6.0/WS_MI_NOTES.md; tests/fixtures/v160/PF123_mi_calibration/RESULTS.md"),
    ("i06.efa.pooled_inference", "I06", "pooled factor-loading inference",
     "C4 FAIL: 43 % withheld (Heywood bootstrap fits), loading bias up to 6 MCSE", "docs/v1.6.0/WS_MI_NOTES.md"),
    ("mi.route.r14.refused", "I08", "survey-design imputation (OWN-160-08)",
     "C5 REVIEW: mean coverage 0.914 (z 3.70); every check must pass", "docs/v1.6.0/WS_MI_NOTES.md"),
]
LIMITS = [   # owner-decided limitations / scope (id, area, summary, decision)
    ("SX160-KL-I04-MMRM-GEE", "MI pooled mixed models", "MMRM / GEE pooling after MI is not implemented: typed refusal "
     "i04.pool.unsupported_model with the LMM / GLMM alternative (roadmap backlog)", "OWN-160-17"),
    ("SX160-KL-I03-CATEGORICAL", "MI two-level imputation", "two-level imputation of ordinal / nominal variables with "
     "more than two categories is refused (i03.multilevel_categorical) with alternatives; jomo not added",
     "OWN-160-11"),
    ("SX160-KL-R-BIFACTOR", "reliability", "omega hierarchical via Schmid-Leiman and exploratory bifactor only; "
     "confirmatory bifactor refused with reason", "OWN-160-07"),
    ("SX160-KL-F03-SMOOTHING", "EFA matrices", "consented smoothing is a sensitivity display only; KMO / Bartlett / EFA on "
     "the smoothed matrix stay refused; no eigenvalue floor", "OWN-160-19"),
    ("SX160-KL-EDU-NA", "Your analysis in R", "AMD validation, Statistical Screening (non-count), internal stability "
     "summaries and R Console results keep NOT_AVAILABLE with reasons", "OWN-160-10"),
    ("SX160-KL-PERF-REV2", "performance (G4)", "PERF-REV-2: only LM-W02, MI-W11, ME-W01 and PW-W01 of the new-only "
     "workloads are calibrated and timed; the other new-only and inherited-new workloads (SC, RE, AG, FA, LM-W01 / W03, ED, "
     "AM, MI-W01..W10, TE-W01..W03) get a functional smoke run only, no timing claim", "OWN-160-21"),
    ("SX160-KL-RUNNER-POSTFREEZE", "qualification runner", "runner tool fixes after the freeze commit (d662610, 86168db, "
     "c15635e) applied to the bound runner; product bytes unchanged; the source ZIP of 3b4309b carries the pre-fix tools; "
     "diffs and frozen copies kept", "OWN-160-22"),
    ("SX160-KL-PF018-GAPS", "Permanent Fixtures v0.18.0", "PF121, PF128 and PF130 have no fixture folder; present "
     "campaigns lack per-campaign verifiers and acceptance addenda (CAMPAIGN_INVENTORY_v0180.csv); nothing fabricated",
     "OWN-160-25"),
]
REVIEW_P4 = [   # G5 review (docs/v1.6.0/qualification/G5_REVIEW.md, f6cee02) P4 findings -> disposition
    ("G5-P4-1", "records", "Q1 / Q2 stage-level summary omitted the raw check-level FAIL Q2-POWER-ENV (historical anchor host) "
     "and the 2 BLOCKED stages of Q1 053010 retried after a runner patch", "DISCLOSED: stated in the release body, run register "
     "and acceptance record"),
    ("G5-P4-2", "records", "suite_g4's 12 NOT_RUN in Q1 were labelled declared skips; 11 are HRS-data-absent skips (runner "
     "real-data exclusion), 1 declared", "FIXED: relabelled in WS_FREEZE_NOTES 4.4"),
    ("G5-P4-3", "EFA", "oblimin / geomin default uses Kaiser normalization (labelled), which differs from the psych::fa "
     "default", "DISCLOSED: release notes 4.2"),
    ("G5-P4-4", "privacy", "public author identity (LICENSE copyright holder, AppPublisher, commit e-mail in an old audit "
     "doc) in published assets; pre-existing, published before", "ACCEPTED: OWN-160-24 (owner awareness; tree cleaned after "
     "publication)"),
    ("G5-P4-5", "records", "host-specific local path in release notes 4.1", "FIXED: removed; raw calibration replicates now in "
     "the evidence ZIP"),
]


def q(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows(rows)
    return buf.getvalue()


def decisions() -> list[list[str]]:
    text = (HERE / "OWNER_DECISIONS_CHAT.md").read_text(encoding="utf-8")
    out = [["decision_id", "date", "kind", "decision", "status", "evidence", "qualification_pending"]]
    date = ""
    for line in text.splitlines():
        m = re.match(r"^#.*?(\d{4}-\d{2}-\d{2})", line)
        if m:
            date = m.group(1)
        m = re.match(r"^\| ((?:OWN|INT)-\d{3}-\d{2}) \| (.*) \|$", line)
        if m:
            did, body = m.groups()
            kind = "OWNER_DECISION" if did.startswith("OWN") else "INTEGRATOR_DECISION"
            status = "DECIDED" if kind == "OWNER_DECISION" else "PROPOSED_PENDING_OWNER_RATIFICATION"
            out.append([did, date, kind, body.strip(), status,
                        "docs/v1.6.0/OWNER_DECISIONS_CHAT.md", PENDING])
    return out


def defects() -> list[list[str]]:
    out = [["id", "kind", "area", "summary", "evidence", "decision_ids", "status", "qualification_pending"]]
    for rid, req, what, result, ev in OWN09:
        out.append([rid, "CALIBRATION_REFUSAL", f"{req}: {what}", f"predeclared calibration failed ({result}); shipped "
                    "as a typed refusal with the failed evidence attached", ev, "OWN-160-09", "ACCEPTED_DECISION",
                    PENDING])
    kp = (HERE / "KNOWN_ESTIMATOR_PROPERTIES.md").read_text(encoding="utf-8")
    for line in kp.splitlines():
        m = re.match(r"^\| (P4-[A-Z0-9-]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", line)
        if m:
            pid, route, check, result = (x.strip() for x in m.groups())
            out.append([pid, "KNOWN_ESTIMATOR_PROPERTY", route, f"{check}: {result}",
                        "docs/v1.6.0/KNOWN_ESTIMATOR_PROPERTIES.md", "OWN-160-18", "DISCLOSED", PENDING])
    for rid, area, summary, disp in REVIEW_P4:
        out.append([rid, "REVIEW_FINDING_P4", area, summary, "docs/v1.6.0/qualification/G5_REVIEW.md",
                    "OWN-160-24" if disp.startswith("ACCEPTED") else "-", disp, "none"])
    for lid, area, summary, dec in LIMITS:
        out.append([lid, "KNOWN_LIMITATION", area, summary, "docs/v1.6.0/RELEASE_NOTES_v1.6.0.md", dec,
                    "DISCLOSED", PENDING])
    return out


def gates() -> list[list[str]]:
    out = [["gate", "scope", "candidate_commit", "artifact_sha256", "evidence", "raw_status", "reviewer_disposition",
            "qualification_pending"]]
    for g, scope in GATES.items():
        if g in GATE_RESULTS:
            c, sha, ev, raw, disp = GATE_RESULTS[g]
            done = raw == "PASS" and not disp.startswith("PENDING")
            out.append([g, scope, c, sha, ev, raw, disp, "none" if done else ("DEFERRED_OWNER_APPROVED" if raw == "DEFERRED"
                                                                                else f"PENDING:{g}")])
        else:
            out.append([g, scope, PENDING, PENDING, PENDING, "NOT_RUN", PENDING, f"PENDING:{g}"])
    return out


def runs() -> list[list[str]]:
    out = [["run_key", "scope", "kind", "tree_or_commit", "evidence_path", "raw_result", "status", "gate",
            "qualification_pending", "notes"]]
    for key, scope, tree, ev, res, note in DEV_RUNS:
        out.append([key, scope, "DEVELOPER_SIDE (not candidate qualification)", tree, ev, res, "REVIEW_REQUIRED", "-",
                    "none", f"never qualification evidence; {note}"])
    for key, scope, g in QUAL_RUNS:
        if key in RUN_RESULTS:
            c, ev, raw, status, note = RUN_RESULTS[key]
            pend = "none" if status == "PASS" else ("DEFERRED_OWNER_APPROVED" if status == "DEFERRED" else f"PENDING:{key}")
            out.append([key, scope, "QUALIFICATION", c, ev, raw, status, g, pend,
                        note])
        else:
            out.append([key, scope, "QUALIFICATION", PENDING, PENDING, PENDING, "NOT_RUN", g, f"PENDING:{key}", ""])
    return out


def traceability() -> list[list[str]]:
    roster = list(csv.DictReader((HERE / "binding" / "ROUTE_ROSTER.csv").open(encoding="utf-8")))
    nodes: dict[str, list[str]] = {}
    for f in sorted((ROOT / "tests").glob("test_v160_*.py")):
        for m in re.finditer(r"^def (test_([A-Z][0-9]{2})_\w*)\(", f.read_text(encoding="utf-8"), re.M):
            nodes.setdefault(m.group(2), []).append(f"tests/{f.name}::{m.group(1)}")
    out = [["route_id", "family_id", "scope", "planned_disposition", "refusal_or_flag_id", "workstream", "pf_campaign",
            "test_node_ids", "gate", "qualification_pending"]]
    for r in roster:
        fam = r["family_id"]
        t = nodes.get(fam, [])
        out.append([r["route_id"], fam, r["scope"], r["planned_disposition"], r["refusal_or_flag_id"], r["workstream"],
                    r["pf_campaign"], "; ".join(t) if t else "none named by family id (see the workstream notes)",
                    "G1", PENDING])
    return out


FILES = {
    f"decision_register_v{VERSION}.csv": decisions,
    f"defect_register_v{VERSION}.csv": defects,
    f"Gate_Register_v{VERSION}.csv": gates,
    f"Run_Register_v{VERSION}.csv": runs,
    f"requirements_traceability_v{VERSION}.csv": traceability,
}


def build() -> dict[str, str]:
    return {name: q(fn()) for name, fn in FILES.items()}


def main(argv: list[str]) -> int:
    built = build()
    if "--check" in argv:
        bad = [n for n, t in built.items() if not (HERE / n).is_file() or (HERE / n).read_text(encoding="utf-8") != t]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for n, t in built.items():
        (HERE / n).write_text(t, encoding="utf-8", newline="\n")
        print(f"wrote {n}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
