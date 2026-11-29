"""Build the v1.4.0-alpha.1 defect register and requirement traceability from the ACTUAL JUnit results of the final runs.

Outputs (earlier registers are never rewritten):
  defect_register_v1.4.0-alpha.1.csv   4 AUD136 findings, V140-D* found during the work, then every v1.3.6 row
                                       re-gated on this build: 7 AUD135 + V136-D1..D6, 11 AUD134 + V135-D1..D3,
                                       17 V134 groups + 92 Appendix-A requirements, environment items
  traceability_v1.4.0-alpha.1.csv      one row per (requirement, EXACT JUnit node id incl. parameters) with its status
Mapping rules are those of docs/v1.3.6/make_register.py (a shortened name expands to every exact node it matches).
Gate: PASS = every exact node passed; FAIL = any failed / errored or nothing matched; PARTIAL = a mapped node skipped;
NOT RUN = an environment item without a test (owner-approved deferral, never PASS).
Usage: python make_register.py <junit.xml> [<junit2.xml> ...]"""
import csv
import importlib.util
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("reg136", HERE.parent / "v1.3.6" / "make_register.py")
reg136 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reg136)
reg135 = reg136.reg135

T = "tests/test_v140a1.py::"
EV = "docs/v1.4.0-alpha.1/evidence/"
OK = "not needed (fixed and tested)"

NEW = [
    ("AUD136-01", "P1 if reachable", "independent v1.3.6 audit (controlled probe)",
     "CONTROLLED (not a GUI path): same content + nominal holdout, other realized mask: view id and prepare signature "
     "equal, worker not reloaded (2 -> 2 calls), old CSV kept; reproduced on v1.3.6 Windows - " + EV
     + "G0_red_probe_v136.txt. Reachability: no supported workflow found (user-missing codes not editable after import; "
     "reopen / undo / rebuild / treatment views recompute deterministically) - see the evidence report",
     "identity schema 4: realized view (filter / holdout masks, derived values, effective coding) computed from the "
     "dataset's own objects every time (no nominal-spec memo); raw values frozen (read-only buffers) with a storage-"
     "identity guard on the digest cache; worker reuse = generation AND CSV AND prepare signature, cleared before a "
     "reload, set after success; provenance bound to the synchronized state; console load signature likewise; "
     "schema-3 records unverified (viewable, no reuse / resume / rebuild / runnable bundle)",
     [T + "test_aud136_01_", "tests/test_v136.py::test_historical_one_sample_t_real_r_seed_change",
      "tests/test_v136.py::test_historical_report_exports_the_original_view_or_refuses",
      "tests/test_v136.py::test_value_digest_is_computed_once_per_revision"],
     EV + "G0_red_probe_v136.txt; " + EV + "G1_green_probe_auditor.txt; " + EV + "G0_red_v140a1_tests_on_v136.txt",
     "v1.3.6 (schema 3) searches / results / validations become view-only: 'New search from this one' / rerun."),
    ("AUD136-02", "P2", "independent v1.3.6 audit (real-R relabel replay 189/189, exit 0)",
     "R-CONFIRMED by the auditor: 12,000 split + 18,000 draw labels prefixed '0' accepted by the generated script",
     "the reproduction script embeds the fit-time unit map (exact participant / cluster key per analysed row, from the "
     "verified view the manifests were built from); split and draw manifests compared field by field as exact text "
     "against it + grouping partition checks + map-vs-R-grouping checks; v1.3.6 validation records export results-only",
     [T + "test_aud136_02_", "tests/test_v136.py::test_each_field_family_tamper_fails_with_a_named_check",
      "tests/test_v136.py::test_complete_reproduction_verifies_every_field"],
     EV + "aud136_02_e2e_summary.json (fresh export: clean / relabel / merge / one-field / auditor files verbatim)",
     "Not cryptographic authenticity: a coordinated replacement of the script AND its manifests is out of scope. "
     "Pseudonymized exports are not supported (NOT APPLICABLE); manifests carry the analysed unit keys as before."),
    ("AUD136-03", "P2", "independent v1.3.6 audit (controlled silent case exit 0; weak assertions)",
     "CONTROLLED: D PASS + 55 silent -> exit 0 on v1.3.6 (" + EV + "G0_red_probe_v136.txt); 55 family check fell back "
     "to True; SUM negatives credited any nonzero exit; 61 timing PASS from wall > 0; launcher fell back to installed exe",
     "versioned predeclared inventory SX-ACC-1.4.0a1-1 (170 stable check ids, 6 measurements); coverage verification "
     "(missing / duplicate / unexpected / unknown / empty / crash / non-PASS -> exit 1); named-failure rejection rule; "
     "independent log-domain BH / Holm; 59 sample membership and app fits; 61 lm-oracle planted pair, adjusted-field "
     "order, family order; measurements separate; runtime identity (build, exe SHA-256, bundled R / library); "
     "PowerShell launcher without fallback; ZIP manifest = ZIP content; packaging errors keep logs",
     [T + "test_aud136_03_", "tests/test_v136.py::test_acceptance_checks_cannot_pass_vacuously",
      "tests/test_v136.py::test_acceptance_runner_source_mode_writes_evidence_zip"],
     EV + "G2_acc_probe.txt; full acceptance run on the final portable build (evidence report)",
     "GUI display and responsiveness remain owner checks (manual_acceptance_v1.4.0-alpha.1.md)."),
    ("AUD136-04", "P2", "independent v1.3.6 audit (controlled wrong-hash fixture copied)",
     "CONTROLLED: Ctx.fx copied a fixture whose pinned hash was wrong (" + EV + "G0_red_probe_v136.txt)",
     "release pin compiled into the package; preflight before R: hash-while-copy into a new private folder + re-hash, "
     "per-case required set, kit manifest compared with the pin, named failures, zero fits; Ctx.fx serves only "
     "verified staged copies and re-hashes them at each use",
     [T + "test_aud136_04_"], EV + "G2_acc_probe.txt", ""),
]

DISCOVERED = [
    ("V140-D1", "P3", "found while auditing AUD136-01 call sites (R Console)",
     "RConsole._load_data set its loaded signature only after a successful load but never cleared the previous one "
     "first: a failed load left the previous dataset's signature in place",
     "signature cleared before export / load, set only after success",
     [T + "test_aud136_01_console_failed_load_leaves_no_signature"], ""),
    ("V140-D2", "P3", "found while versioning the identity schema",
     "export/audit.py hard-coded 'identity schema >= 3' as verifiable and every legacy message named only 'StatExplore "
     "1.3.5 or earlier'; with schema 4 a v1.3.6 record would have been labelled wrongly",
     "one schema-aware legacy_identity() message; audit labels and history / historical-export refusals name schema 3 "
     "(v1.3.6) explicitly; audit verifiability uses IDENTITY_SCHEMA",
     [T + "test_aud136_01_schema3_records_are_unverified_everywhere"], ""),
    ("V140-D3", "P3", "found while auditing AUD136-02 (stored scripts)",
     "a v1.3.6 validation record stores its grouping-only reproduction script; only the data-signature check (which a "
     "schema change happens to break) kept it from being exported as a runnable reproduction",
     "explicit rule: a validation record older than the current identity schema is exported results-only with the "
     "reason named", ["tests/test_v135.py::test_validation_export_refuses_runnable_bundle_over_other_data",
                      "tests/test_v136.py::test_adversarial_round2_port_reused_folders_and_exact_cap"], ""),
    ("V140-D4", "P2", "independent second-opinion review (Fable) of 5f3193c; PRE-EXISTING since v1.3.3",
     "R writes a DOUBLE 100000 as '1e+05': validation bootstrap draws dropped every copy of row 100,000 (and 200,000, "
     "1,000,000, ...) and split folds left it unassigned (trained on, never evaluated); the new exact-identity lookup "
     "would also have failed clean replays on >= 100k rows. Red: " + EV + "G0_red_rowid_1e5_R.txt",
     "row ids emitted as integer literals / exact text; one R helper sx_rid() for every row-id comparison (bootstrap "
     "chunk, fold names, manifests, unit map)",
     [T + "test_review_row_ids_from_1e5_are_exact_in_r", T + "test_review_bootstrap_on_100k_rows_keeps_row_100000"],
     "Affects validations on data with at least 100,000 rows only."),
    ("V140-D5", "P2", "found while verifying the review's privacy finding; PRE-EXISTING (v1.3.6)",
     "validation bundles rank-replaced numeric participant ids in the data file only: with non-consecutive numeric ids "
     "(101, 108, ...) a clean replay FAILED 'predictions: participant' (fixtures with ids 1..N hid it). Red: " + EV
     + "G0_red_numeric_ids_v136.txt",
     "validation bundles never rank-replace ids; with data consent every identifier field is the recorded key",
     [T + "test_review_identifier_namespaces_recorded_with_consent_pseudonymized_without"], ""),
    ("V140-D6", "P2", "independent second-opinion review (Fable) of 5f3193c (privacy, AUD136-02 requirement)",
     "without data consent a validation export still carried original participant / cluster labels (manifests since "
     "v1.3.4; and the new unit map in the script)",
     "identifier namespaces: without consent every identifier field and the embedded unit map carry stable pseudonyms "
     "P<n> / C<n> (namespace recorded in validation_manifest.json); the script maps the supplied data's ids to the same "
     "pseudonyms by row and verifies them exactly",
     [T + "test_review_identifier_namespaces_recorded_with_consent_pseudonymized_without"],
     "Exports WITH data consent carry the recorded keys (as the data file does)."),
    ("V140-D7", "P3", "independent second-opinion review (Fable) of 5f3193c (acceptance runner)",
     "syntax-error control judged a None table (vacuous); a missing kit manifest did not fail; --expect-build matched "
     "a substring; docstrings overstated immutability / speed",
     "control reads the actual check table; missing manifest = failure; exact commit token (dirty builds refused); "
     "docs corrected; I.raw.inplace_refused accepts refused-or-re-identified (pandas copy-on-write)",
     [T + "test_aud136_04_preflight_rejects_before_any_case_or_r", T + "test_aud136_03_runtime_identity"], ""),
]

ENV = {"PHYSICAL-DPI-150": ("NOT RUN: physical 150 % monitor scaling (simulated scaling tested)",
                            "previously deferred (owner); remains open"),
       "CLEAN-MACHINE-INSTALL": ("NOT RUN: clean-machine offline install", "owner-approved deferral; remains open"),
       "INSTALLER-UPGRADE-PROVENANCE": ("NOT RUN: installer upgrade provenance reconciliation",
                                        "owner-approved deferral; remains open (portable is the primary target)")}


def main() -> int:
    res = reg136.junit(sys.argv[1:])
    reg, trace = [], []

    def add(rid, sev, origin, src, base, fix, links, ev, lim, note=""):
        st, det, nodes = reg136.gate(links, res)
        reg.append({"id": rid, "severity": sev, "origin": origin, "source": src, "baseline_reproduction": base,
                    "correction": fix, "mapped_links": "; ".join(links), "exact_tests": len(nodes), "result": st,
                    "result_detail": det, "evidence": ev, "remaining_limitation": lim + (f" ({note})" if note else ""),
                    "approval": OK if st == "PASS" else "REQUIRED"})
        for k, v in sorted(nodes.items()):
            trace.append({"requirement": rid, "origin": origin, "test_node": k, "status": v})
    for rid, sev, src, base, fix, links, ev, lim in NEW:
        add(rid, sev, "v1.4.0-alpha.1 finding", src, base, fix, links, ev, lim)
    for rid, sev, src, base, fix, links, lim in DISCOVERED:
        add(rid, sev, "v1.4.0-alpha.1 discovered", src, base, fix, links, "", lim)
    for rid, sev, src, base, fix, links, ev, lim in reg136.NEW:
        add(rid, sev, "AUD135 (v1.3.6 fix)", src, base, fix, links, ev, lim)
    for rid, sev, src, base, fix, links, lim in reg136.DISCOVERED:
        add(rid, sev, "V136-D (v1.3.6 fix)", src, base, fix, links, "", lim)
    for rid, sev, src, base, fix, links, ev, lim in reg135.NEW:
        add(rid, sev, "AUD134 (v1.3.5 fix)", src, base, fix, links, ev, lim)
    for rid, sev, src, what, fix, links, lim, _ in reg135.DISCOVERED:
        add(rid, sev, "V135-D (v1.3.5 fix)", src, what, fix, links, "", lim)
    for r in csv.DictReader(open(HERE.parent / "v1.3.6" / "evidence" / "round3_traceability_input.csv", encoding="utf-8")):
        if not (r["origin"].startswith("inherited") or r["origin"].startswith("new (v1.3.4")):
            continue
        rid = r["id"]
        links = reg136.OVERRIDES.get(rid) or [x for x in r["developer_mapping"].split(";") if x.strip().startswith("tests/")]
        origin = "Appendix A (92 inherited)" if r["origin"].startswith("inherited") else "V134 issue group (17)"
        add(rid, r["priority"], origin, "inherited", "", r["requirement"], links, "", "", reg136.NOTE.get(rid, ""))
    for rid, (why, appr) in ENV.items():
        reg.append({"id": rid, "severity": "environment", "origin": "environment", "source": "owner deferral",
                    "baseline_reproduction": "", "correction": "", "mapped_links": "", "exact_tests": 0,
                    "result": "NOT RUN", "result_detail": why, "evidence": "", "remaining_limitation": why,
                    "approval": appr})
    with open(HERE / "defect_register_v1.4.0-alpha.1.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(reg[0]))
        w.writeheader()
        w.writerows(reg)
    with open(HERE / "traceability_v1.4.0-alpha.1.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0]))
        w.writeheader()
        w.writerows(trace)
    by = Counter((r["origin"], r["result"]) for r in reg)
    for k in sorted(by):
        print(f"{k[0]:32s} {k[1]:8s} {by[k]}")
    fails = [r["id"] for r in reg if r["result"] in ("FAIL", "PARTIAL")]
    print(f"{len(reg)} register rows, {len(trace)} exact test links ({len({t['test_node'] for t in trace})} distinct "
          f"tests); FAIL/PARTIAL: {fails or 'none'}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
