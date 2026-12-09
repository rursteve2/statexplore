"""Builds the v1.4.0-beta.2 registers and Rev4 crosswalks (directive 45C.2 §7 / §10.4). Run from the repository root:

    python docs/v1.4.0-beta.2/make_registers.py

Inputs (all in this repository):
- the beta.1 registers (docs/v1.4.0-beta.1/*_v1.4.0-beta.1.csv), the beta.1 register crosswalk and the five Rev4
  crosswalks (docs/v1.4.0-beta.1/final_evidence/), the addendum of the beta.1 final evidence;
- the beta.2 workstream records: CONTEXT_AUDIT_INVENTORY.csv, STAT_COVERAGE.csv, historical_dispositions.csv;
- evidence_inputs/suite_nodes_8f8621a.csv: per-node outcome of the final-commit source suite (sanitized from the
  integrator's JUnit XML: node id, group, outcome only; see IMPORT below);
- evidence_inputs/kit_results_8f8621a.csv: per-check status of the frozen-portable acceptance kit run (case, check id,
  status only).

Rules:
- Every beta.1 record is carried forward unchanged (no row merged or deleted); beta.2 columns are appended.
- A crosswalk row is COVERED only when named evidence was executed and passed at the final commit (source nodes in
  suite_nodes, kit checks in kit_results, adapter nodes in final_evidence/ata/nodes.csv = the qualification-mode
  configured adapter run against the frozen 8f8621a candidate).
- Favourable developer evidence closes nothing formally: corrected records stay CORRECTED_PENDING_VERIFICATION until
  independent qualification (Q1 / Q2) and owner authorization.
- Every output field is quoted (csv.QUOTE_ALL); node ids are joined with ' ; ' only, never inside a field of their own.

IMPORT (one-off, by the integrator / docs workstream, from the private raw files):
    python docs/v1.4.0-beta.2/make_registers.py --import-junit <logs dir> f2_g1 f2_g2 f2_g3 f2_g4 f2_g5 f3_g6 f2_g7 f2_g8
    python docs/v1.4.0-beta.2/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>
The JUnit groups f2_g1..g8 ran on d7f7570; d7f7570..8f8621a changes only tests/test_a6_int.py, whose group g6 was re-run
on 8f8621a (f3_g6), so the imported set is the suite of 8f8621a. The raw XML carries a host name and stays private."""
import csv
import io
import pathlib
import re
import sys
import zipfile
from collections import Counter

HERE = pathlib.Path(__file__).parent
DOCS = HERE.parent
B1 = DOCS / "v1.4.0-beta.1"
FE = B1 / "final_evidence"
INP = HERE / "evidence_inputs"
SUITE = INP / "suite_nodes_8f8621a.csv"
KIT = INP / "kit_results_8f8621a.csv"
BUILD = "8f8621a"
DIR = "Beta.2 consolidated correction directive FINAL Rev1 (45C.2, 2026-12-09)"
AUDIT = "docs/v1.4.0-beta.2/audit/BETA2_INTERNAL_AUDIT_REPORT.md"
REAUDIT = "docs/v1.4.0-beta.2/audit/BETA2_REAUDIT_REPORT.md"
B1AUDIT = "docs/v1.4.0-beta.1/final_evidence/audit/BETA1_FINAL_AUDIT_REPORT.md"
FIX, OPEN, CLOSED, DECIDED = "CORRECTED_PENDING_VERIFICATION", "OPEN", "CLOSED", "ACCEPTED_DECISION"
FPV, KOPEN, GAP, NOCHG, OWNER, UNSUP = ("fixed pending verification", "known open", "coverage gap",
                                        "verified no change needed", "needs owner decision",
                                        "unsupported by approved contract")
ATA_RUN = "configured adapter qualification run (frozen controller + CPython 3.11.1 / 3.13.9, frozen 8f8621a archives)"
ATA_NODES = HERE / "final_evidence" / "ata" / "nodes.csv"
N = "docs/v1.4.0-beta.2/WS_{}_NOTES.md"
SCR = "E:\\sx_b2_work\\{}\\"            # private scratch folders of the workstreams (raw outputs; not published)


def write(path: pathlib.Path, fields, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read(path: pathlib.Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8", newline="")))


# ---- one-off import of the private raw evidence into sanitized inputs ---------------------------------------------------
def import_junit(folder: str, groups: list[str]) -> None:
    import xml.etree.ElementTree as ET
    rows, seen = [], set()
    for g in groups:
        for tc in ET.parse(pathlib.Path(folder) / f"{g}.xml").getroot().iter("testcase"):
            parts = tc.get("classname", "").split(".")
            klass = "::".join(parts[2:])
            nid = f"tests/{parts[1]}.py::" + (klass + "::" if klass else "") + tc.get("name", "")
            out = "passed"
            for c in tc:
                if c.tag in ("failure", "error"):
                    out = "failed" if c.tag == "failure" else "error"
                elif c.tag == "skipped":
                    out = "xfailed" if "xfail" in (c.get("type") or "") else "skipped"
            assert nid not in seen, nid
            seen.add(nid)
            rows.append({"node_id": nid, "group": g, "outcome": out})
    write(SUITE, ["node_id", "group", "outcome"], rows)
    print(SUITE, len(rows), Counter(r["outcome"] for r in rows))


def import_kit(zip_path: str) -> None:
    with zipfile.ZipFile(zip_path) as z:
        rows = list(csv.DictReader(io.TextIOWrapper(z.open("results.csv"), encoding="utf-8")))
    write(KIT, ["case", "check_id", "status"], [{k: r[k] for k in ("case", "check_id", "status")} for r in rows])
    print(KIT, len(rows), Counter(r["status"] for r in rows))


# ---- evidence lookups ---------------------------------------------------------------------------------------------------
class Evidence:
    def __init__(self):
        self.nodes = {r["node_id"]: r["outcome"] for r in read(SUITE)}
        self.kit = {r["check_id"]: r["status"] for r in read(KIT)}
        self.ata = {r["node_id"]: r["outcome"] for r in read(ATA_NODES)}

    def ata_match(self, pattern: str) -> list[str]:
        """Adapter references as written in beta.1 (node, Class, file, folder, 'file, other_file (remark)')."""
        pattern = re.sub(r"\s+\([^\[\]]*\)$", "", pattern.strip())
        heads = [x.strip() for x in pattern.split(",") if x.strip()]
        base = heads[0].rsplit("/", 1)[0] if "/" in heads[0] else ""
        out = []
        for h in heads:
            h = h if "/" in h or not base else f"{base}/{h}"
            rx = self._rx(h) if "*" in h else None
            out += [n for n in self.ata if (rx.match(n) if rx else (n == h or n.startswith(h + "::")
                    or n.startswith(h + "[") or n.startswith(h.rstrip("/") + "/")))]
        return list(dict.fromkeys(out))

    @staticmethod
    def _rx(pattern: str):
        return re.compile("^" + ".*".join(re.escape(p) for p in pattern.split("*")) + "$")

    @staticmethod
    def expand(pattern: str) -> list[str]:
        """Beta.1 shorthand 'tests/f.py::test_ext_a7_03_switch_*, _save_reopen_*' (one stem, comma-separated tails) and
        a trailing '(remark)'."""
        pattern = re.sub(r"\s+\([^\[\]]*\)$", "", pattern.strip())
        if ", _" not in pattern or "::" not in pattern:
            return [pattern]
        head, *tails = [x.strip() for x in pattern.split(",")]
        file, fn = head.split("::", 1)
        stem = re.match(r"test_(?:ext_)?[a-z0-9]+_[a-z0-9]+", fn)
        return [head] + [f"{file}::{stem.group(0) if stem else ''}{t}" for t in tails]

    def match(self, pattern: str) -> list[str]:
        pattern = pattern.strip()
        if pattern in self.nodes:
            return [pattern]
        if "::" not in pattern and "*" in pattern:                   # a file glob
            rx = self._rx(pattern)
            return [n for n in self.nodes if rx.match(n.split("::")[0])]
        if "*" in pattern:
            rx = self._rx(pattern)
            return [n for n in self.nodes if rx.match(n)]
        if "::" not in pattern and pattern.endswith(".py"):          # a whole file
            return [n for n in self.nodes if n.startswith(pattern + "::")]
        return [n for n in self.nodes if n.startswith(pattern + "[")]  # all parametrizations of a function

    def source(self, patterns) -> tuple[Counter, list[str], list[str]]:
        """Outcome counts of the matched source nodes, unmatched source patterns, adapter patterns (ATA)."""
        c, missing, ata, seen = Counter(), [], [], set()
        for p in patterns:
            p = p.strip()
            if not p:
                continue
            if p.startswith("qa/"):
                ata.append(p)
                continue
            if not p.startswith("tests/"):
                continue
            m = []
            for q in self.expand(p):
                got = self.match(q)
                if not got:
                    missing.append(q)
                m += got
            for n in m:
                if n not in seen:
                    seen.add(n)
                    c[self.nodes[n]] += 1
        return c, missing, ata

    def describe(self, patterns) -> str:
        c, missing, ata = self.source(patterns)
        parts = []
        if c:
            parts.append(f"pytest@{BUILD}: {sum(c.values())} nodes: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))
        if missing:
            parts.append("NOT FOUND at " + BUILD + ": " + " ; ".join(missing))
        if ata:
            parts.append(self.ata_describe(ata))
        return " | ".join(parts)

    def ata_describe(self, patterns) -> str:
        got, missing = [], []
        for p in patterns:
            m = self.ata_match(p)
            if not m:
                missing.append(p)
            got += [n for n in m if n not in got]
        c = Counter(self.ata[n] for n in got)
        txt = (f"{ATA_RUN}: {len(got)} nodes: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items()))) if got else ""
        if missing:
            txt += (" | " if txt else "") + "ADAPTER NODE NOT FOUND: " + " ; ".join(missing)
        return txt

    def ata_ok(self, patterns) -> bool:
        got = [n for p in patterns for n in self.ata_match(p)]
        return bool(got) and all(self.ata[n] == "passed" for n in got) and all(self.ata_match(p) for p in patterns)

    def kit_describe(self, cell: str) -> str:
        """Re-evaluates the beta.1 kit cell ('A3.cancel.* (3/3 PASS); D.* (39/39 PASS) [...]') on the frozen b2 kit run."""
        out = []
        for m in re.finditer(r"([A-Za-z0-9_.\-*]+) \(\d+/\d+ PASS\)", cell or ""):
            pat = m.group(1)
            rx = self._rx(pat)
            got = [k for k in self.kit if rx.match(k)]
            ok = sum(self.kit[k] == "PASS" for k in got)
            out.append(f"{pat} ({ok}/{len(got)} PASS)")
        return ("; ".join(out) + f" [frozen portable {BUILD}, SX-ACC-1.4.0b2-1]") if out else ""

    def kit_ids(self, prefix: str) -> str:
        got = [k for k in self.kit if k.startswith(prefix)]
        ok = sum(self.kit[k] == "PASS" for k in got)
        return f"{prefix}* ({ok}/{len(got)} PASS) [frozen portable {BUILD}]" if got else f"{prefix}*: NOT FOUND"

    def all_pass(self, patterns) -> bool:
        c, missing, _ = self.source(patterns)
        return bool(c) and not missing and set(c) <= {"passed", "skipped", "xfailed"} and c["passed"] > 0


def split(cell: str) -> list[str]:
    """Items separated by ';' outside brackets (a parametrized node id may itself contain '; ')."""
    out, cur, depth = [], "", 0
    for ch in cell or "":
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(0, depth - 1)
        if ch == ";" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [p.strip() for p in out if p.strip()]


# ---- defect register ---------------------------------------------------------------------------------------------------
B1_FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source",
             "notes", "alpha6_category", "alpha6_rationale", "alpha7_category", "alpha7_rationale", "beta1_category",
             "beta1_rationale"]
FIELDS = B1_FIELDS + ["provisional_impact", "red_evidence", "green_evidence", "final_suite_outcomes", "beta2_category",
                      "beta2_rationale"]


def D(i, sev, summ, corr, tests, cat, why, red="", green="", status=FIX, origin=None, notes="", impact="",
      source=DIR):
    return {"id": i, "severity": sev, "origin": origin or source, "summary": summ, "correction": corr,
            "regression_tests": tests, "status": status, "disposition_source": source, "notes": notes,
            "provisional_impact": impact, "red_evidence": red, "green_evidence": green,
            "beta2_category": cat, "beta2_rationale": why}


ISO_T, ISO_D, ISO_V, ISO_I, ISO_C, ISO_A = (
    "tests/test_b2_iso.py", "tests/test_b2_iso_discovery.py", "tests/test_b2_iso_validation.py",
    "tests/test_b2_iso_import.py", "tests/test_b2_iso_coding.py", "tests/test_b2_iso_audit.py")
FIXT = "tests/test_b2_fix.py"
RED_ISO = SCR.format("iso") + "red\\"

NEW_DEFECTS = [
    # -- the six application findings of the beta.1 internal audit (directive §3 / §4) ----------------------------------
    D("BETA1-AUD-01", "P2", "Analysis Builder Compare approaches: result captured before the modal CompareDialog, "
      "dataset / destination project read after it; a background import completing inside the dialog let project A's "
      "comparison be fitted and recorded in project B (gui/pages/analysis_builder.py:622-660 at c311f9b).",
      "Context (AppState.context + revision) captured before CompareDialog.exec(); start_comparison(src, keys, mode, "
      "ctx) refuses before planning / submitting unless the project, its data revision and the source result are "
      "unchanged ('was not started'); _compared re-checks the submission.",
      f"{ISO_T}::test_beta1_aud_01_*", FPV, "Real MainWindow, real background import held by a barrier and released "
      "inside the real modal loop; worker submissions, rosters, revision and dirty state asserted.",
      red=f"{RED_ISO}aud01_red.out (4 failed: fit submitted for A's request in B / after a data change)",
      green=f"{ISO_T}: 8/8; kit B2.aud01.* on the frozen portable", impact="potential P1 (directive §3)",
      origin=f"{B1AUDIT} §8", notes=N.format("ISO")),
    D("BETA1-AUD-02", "P2", "Discovery Large search / New search from this one: settings, run and dataset captured "
      "before the confirmation; after a project switch inside it, A's search (or A's lineage) was appended to and "
      "launched in B (gui/pages/discovery.py:1467-1550 at c311f9b).",
      "_start / _restart bind context, dataset object, settings and parent run before the question; _request_current "
      "re-validates before create_run / restart_from, append, dirty mark and launch; old run immutable, lineage kept, "
      "45A-04 isolated completion unchanged.", f"{ISO_D}::test_beta1_aud_02_*", FPV,
      "Both branches, Yes / No, project replacement, same-project revision, repeated switches.",
      red=f"{RED_ISO}aud02_red.out (5 failed: every Yes branch)", green=f"{ISO_D}: 8/8; kit B2.aud02.*",
      impact="potential P1 (directive §3)", origin=f"{B1AUDIT} §8", notes=N.format("ISO")),
    D("BETA1-AUD-03", "P3", "Validation-panel export re-checked the record before its modal dialogs, not after: "
      "after a switch an unhandled AttributeError; retarget to the newly shown record; export written after a "
      "same-project data change (gui/widgets/validation_panel.py:461-489 at c311f9b).",
      "Record, search, dataset and context captured before the folder dialog; _export_current re-checks after the "
      "folder dialog and after the consent question, immediately before writing; the captured record is exported; "
      "unusable destination -> 'Nothing was exported'; no partial folder.", f"{ISO_V}::test_beta1_aud_03_*", FPV,
      "On-disk manifest / record / data fingerprints, consent yes / no, invalid destination; synthetic data.",
      red=f"{RED_ISO}aud03_red.out (6 failed + 4 teardown errors)", green=f"{ISO_V}: 8/8; kit B2.aud03.*",
      impact="to be determined from reproduction (directive §3)", origin=f"{B1AUDIT} §8", notes=N.format("ISO")),
    D("BETA1-AUD-04", "P2", "Background import replaced the same project after intervening edits: the discard answer "
      "given at the start also covered later edits (results, metadata, searches, plot list, models), silently lost; "
      "an older import could overwrite a newer one (gui/main_window.py:417-457 at c311f9b).",
      "Authorization = (context, AppState.revision) taken right after the discard answer; renewed 'Import finished - "
      "unsaved changes' (Save / Discard / Cancel) or 'Import finished' (Yes / No) when the project changed; only the "
      "newest import opens; superseded imports reported; close supersedes; recovery copy cleared only on real "
      "replacement.", f"{ISO_I}::test_beta1_aud_04_*", FPV,
      "Clean / dirty starts, edits during import, save in between, failure, A->B->A, multiple in flight, options "
      "stage, close; saved A.sxp reopened and checked.",
      red=f"{RED_ISO}aud04_red.out (21 failed + 2 teardown errors; recovery-copy test added after the red run)",
      green=f"{ISO_I}: 27/27; kit B2.aud04.*", impact="potential P1 (directive §3)", origin=f"{B1AUDIT} §8",
      notes=N.format("ISO")),
    D("BETA1-AUD-05", "P2", "Multinomial bootstrap coefficient estimands: sx_val_coef read names(coef(m)) of a class x "
      "term matrix; every draw recorded n_coef = 0, stability cells NaN, no estimand table, no disclosure, and the "
      "replay credited coefficient identity over zero records (discovery/validate.py:914-929 at c311f9b).",
      "Typed status UNAVAILABLE (amd.validation.estimand.multinomial_coefficients; core/registry.py), per-draw "
      "coef_status, record schema 3 / evidence schema 2, bootstrap_estimand_status.csv, manifest coefficient_estimands, "
      "disclosure before / at analysis, in results, report, audit export, README / release notes; replay recomputes "
      "the status and reports NOT APPLICABLE; historical records labelled, never rewritten. No new estimand.",
      "tests/test_b2_val.py::test_beta1_aud_05_*", FPV,
      "Scope: REV4_GOVERNING_EXTRACTS.md §1 found no binding clause requiring category-specific multinomial bootstrap "
      "coefficient summaries; confirmation OD-B2-01 requested (not a waiver).",
      red=SCR.format("val") + "red_beta1_test_b2_val.out (22 failed, 5 passed = preservation controls)",
      green="tests/test_b2_val.py: 27 passed; kit B2.aud05.*", impact="P2 misleading availability (directive §3)",
      origin=f"{B1AUDIT} §8", notes=N.format("VAL") + "; see also BETA2-AUD-08"),
    D("BETA1-AUD-06", "P3", "Model editor event / reference category not cleared on a dataset / project replacement "
      "when the editor's model was invalid at the switch (teaching._reload); stale coding carried into another "
      "project; a Teaching draw with an explicit event failed ('object sx_lv not found') or labelled the wrong "
      "category (gui/model_editor.py:57-159 at c311f9b).",
      "ModelEditor.set_dataset(ds, keep_coding) clears coding and model origin on another dataset; same project keeps "
      "a coding only while the category exists; explicit valid coding never replaced; teaching._plot_code labels the "
      "modelled event (label only).", f"{ISO_C}::test_beta1_aud_06_*", FPV,
      "Fitted event, coefficient sign and generated code checked against an independent NumPy ML fit; supported "
      "multinomial reference route checked against closed-form log odds ratios.",
      red=f"{RED_ISO}aud06_red.out (10 failed)", green=f"{ISO_C}: 13/13; kit B2.aud06.*",
      impact="to be determined from reproduction (directive §3)", origin=f"{B1AUDIT} §8", notes=N.format("ISO")),
    D("BETA1-AUD-07", "P2 (evidence)", "REQ-01..REQ-12 traceability rows had empty positive / negative test cells.",
      "Exact positive and negative node ids per REQ (no globs) in historical_dispositions.csv and in "
      "requirements_traceability_v1.4.0-beta.2.csv.", "docs/v1.4.0-beta.2/historical_dispositions.csv (REQ-01..12)",
      FPV, "Evidence correction, not execution: the nodes are re-executed in the final-commit suite (see the REQ rows).",
      origin=f"{B1AUDIT} §8", notes=N.format("HIST") + "; REQ-09 negative shares a node with REQ-08 (coverage remark)"),
    D("BETA1-AUD-08", "P3 (evidence)", "Warnings unclassified; env-gated node coverage and JUnit publication of the "
      "beta.1 evidence.", "Corrected in the beta.1 final evidence (warnings_c311f9b.csv, junit/); statsmodels oracle "
      "warnings re-checked against tight R references in beta.2.", "tests/test_b2_stat_warnings.py", FPV,
      "All six test-side oracle warnings verified; assertions remain valid (WS_STAT_NOTES).",
      origin=f"{B1AUDIT} §8", notes=N.format("STAT")),
    D("BETA1-AUD-09", "P3 (docs)", "Stale register texts (A7-P01 alpha.7 timings, A7-D02 node name, WS_PERF_NOTES "
      "'~11 s').", "Corrected texts in historical_dispositions.csv and the A7-P01 / A7-D02 notes of this register; "
      "historical files unchanged.", "", FPV, "Documentation item.", origin=f"{B1AUDIT} §8", notes=N.format("HIST")),
    # -- ATA (directive §5) -----------------------------------------------------------------------------------------------
    D("BETA1-ATA-01", "P3 (QA tool)", "qa/ata_adapter/controller/x18.py:252 summed the ATA-214 delta-method quadratic "
      "form with built-in float sum(): CPython >= 3.12 compensated vs 3.11 left-to-right summation; strict replay "
      "INCONSISTENT on 3.13 (test_xver02_*, test_proc01_*). Breaks ATA-ARITH-1.",
      "_contrast_se uses the existing pf034c._seqsum (ATA-ARITH-1, left-to-right IEEE double, version independent); "
      "contract, reference values and tolerances unchanged; adapter 0.9.0 (ATA-CONTRACT-1.8.0 unchanged).",
      "tests/test_b2_ata.py::test_beta1_ata_01_* ; qa/ata_adapter/tests/test_v090.py::Arith090 ; "
      "qa/ata_adapter/tests/test_v090.py::Legacy080", FPV,
      "Independent exact-rational recomputation; mutated-SE, identity and manifest controls; both beta.1 archives "
      "CONSISTENT under 3.11 and 3.13.",
      red=SCR.format("ata") + "red\\red_beta1.txt; ata01\\red_*_py313.json", green=f"source configured run2 (394/394, "
      "non-qualifying source-only); qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/)", origin="beta.1 configured adapter run",
      notes=N.format("ATA")),
    D("BETA1-ATA-02", "P3 (QA tests)", "Four adapter tests not updated for 0.8.0 (test_baseline_unmodified, "
      "test_gui_cases_pass: KeyError ATA-210; test_xver01_relabelled_legacy_archive_is_not_current_evidence, "
      "test_w0d01_relabelled_as_older_adapter: stopped at an earlier unrelated check).",
      "Case inventories / GUI dispatch cover x17 / x18; each adverse mutation reaches its intended safeguard and "
      "asserts its named reason; positive controls.",
      "tests/test_b2_ata.py::test_beta1_ata_02_* ; qa/ata_adapter/tests/test_negative_controls.py ; "
      "qa/ata_adapter/tests/test_x16.py ; qa/ata_adapter/tests/test_xver.py ; "
      "qa/ata_adapter/tests/test_process_records.py", FPV, "", red=SCR.format("ata") + "red\\red_beta1.txt",
      green="qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/)", origin="beta.1 configured adapter run",
      notes=N.format("ATA") + "; JUnit 393 vs 378 explained (15 passing subtests of two subTest nodes), validator "
      "tools/ata_junit_reconcile.py"),
    # -- statistical coverage (directive §6) ------------------------------------------------------------------------------
    D("B2-STAT-D01", "P3", "assoc_table fisher_mc on a 2 x 2 table labelled 'Monte Carlo p, 100,000 tables, seed s'; R "
      "never simulates 2 x 2 tables, so the p is exact (C24: distinguish simulation from exact inference).",
      "analysis/builders.py _assoc_table: label depends on the table shape; tables / columns unchanged.",
      "tests/test_b2_stat.py::test_b2_stat_d01_fisher_mc_2x2_is_exact_and_labelled_exact", FPV, "",
      red=SCR.format("stat") + "red\\red_d01_d02.out", green="kit B2.stat.d01_label", origin="beta.2 workstream STAT",
      notes=N.format("STAT")),
    D("B2-STAT-D02", "P2", "Mediation bootstrap dropped resamples with a non-estimable a*b silently: SE blank, "
      "percentile CI on fewer draws, note still 'B resamples', status OK.",
      "analysis/builders.py _mediation: valid / failed draws counted; Summary columns boot_requested / boot_valid / "
      "boot_failed added; note 'N valid of B (k failed)'; status warning.",
      "tests/test_b2_stat.py::test_b2_stat_d02_* ; tests/test_b2_stat.py::test_c47_*", FPV,
      "Matched draws (fresh-R indices, own OLS per draw).", red=SCR.format("stat") + "red\\red_d01_d02.out",
      green="kit B2.stat.d02_failed_draws", origin="beta.2 workstream STAT", notes=N.format("STAT")),
    D("B2-STAT-D03", "P2 (provisional)", "nnet::multinom (reltol 1e-8) reports convergence = 0 and the app shows "
      "converged = TRUE although the coefficients are not the MLE when predictor scale ratios are ~1e4 or more (up "
      "to ~0.9 SE / ~20 % relative error); contradicts CON-C42 'non-convergence never presented as converged'. "
      "Canonical fixtures and ordinary scales within the PF024 tolerance.",
      "None (owner decision): options A keep + disclose, B tighter reltol 1e-12 (fingerprint / pin impact), C centre and "
      "scale with back-transformation.",
      "tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle",
      OWNER, "Pinned by a strict xfail (xfailed = the defect is still present) so that any behaviour change needs a decision; measured in STAT_COVERAGE.csv "
      "(KNOWN_OPEN / MEASURED rows).", status=OPEN, origin="beta.2 workstream STAT", notes=N.format("STAT")),
    D("B2-STAT-D04", "P2", "Survey page: every FPC design failed ('missing value where TRUE/FALSE needed') when the "
      "FPC or a few-valued numeric weight imported as categorical; an FPC varying within a stratum was used silently.",
      "analysis/survey.py _numeric_codes restores numeric codes; _check_fpc refuses non-numeric, <= 0, mixed fraction "
      "/ count and within-stratum-varying FPC before R (survey.design.fpc_invalid).",
      "tests/test_b2_stat_survey.py", FPV, "PF019 fpc.mean.1 / .2 executed; see BETA2-AUD-01 / -02 / -09, BETA2-RA-02.",
      red=SCR.format("stat") + "red\\red_survey.out (3 failed)", green="kit B2.stat.d04_*",
      origin="beta.2 workstream STAT", notes=N.format("STAT")),
    # -- historical (directive §7) ----------------------------------------------------------------------------------------
    D("B2-HIST-D01", "P3", "core/persistence.clean_stale_temps stopped at the first stale entry it could not remove "
      "(AUD4B-12(b) residual).", "Each entry judged on its own; age and name scope unchanged.",
      "tests/test_b2_hist.py::test_aud4b_12b_*", FPV, "", red=SCR.format("hist") + "red_beta1_c311f9b.txt",
      green="kit B2.hist.d01_stale_cleanup", origin="beta.2 workstream HIST", notes=N.format("HIST")),
    D("B2-HIST-D02", "P3", "Registry C44 (NB2) / C45 (quasi-Poisson) did not declare the all-zero count refusal they "
      "perform; C45 lacked 'log link only'.", "Shared limitation _ZERO_COUNT_REFUSAL for C43 / C44 / C45; 'log link "
      "only' on C45.", "tests/test_b2_hist.py::test_aud2_09_count_glm_limitations_name_the_refusals_they_perform", FPV,
      "", red=SCR.format("hist") + "red_beta1_c311f9b.txt", origin="beta.2 workstream HIST", notes=N.format("HIST")),
    D("B2-HIST-D03", "P3", "The AUD2-09 correction never took effect: registry _build() overwrote operations with "
      "_surfaces(spec), which never set prediction; prediction False for every analysis, pinned by an existing "
      "contract test.", "PREDICTION_KEYS derived from the builders; _build refuses a declared prediction operation "
      "the builder lacks; contract test asserts parity. Metadata only.",
      "tests/test_b2_hist.py::test_aud2_09_glm_prediction_operation_is_the_predicted_means_table ; "
      "tests/test_b2_hist.py::test_aud2_09_prediction_operation_is_exactly_where_a_prediction_table_is_produced", FPV,
      "REGISTRY_VERSION bump left to the integrator.", red=SCR.format("hist") + "red_beta1_c311f9b.txt",
      origin="beta.2 workstream HIST", notes=N.format("HIST")),
    # -- beta.2 internal audit and re-audit ------------------------------------------------------------------------------
    D("BETA2-AUD-01", "P2", "Screening survey route lacked the D04 numeric-code restoration (coded FPC / weight still "
      "failed in R).", "analysis/survey.py design_r_lines(): one producer of the design R lines for Survey and "
      "Screening; Survey code byte-identical.", f"{FIXT}::test_beta2_aud_01_*", FPV, "",
      red=SCR.format("fix") + "red_ee01adb.out; red_beta1.out", green=f"{FIXT}: 39 passed", origin=AUDIT,
      notes=N.format("FIX")),
    D("BETA2-AUD-02", "P2", "Replicate-weight design with a declared FPC: FPC silently not applied while the "
      "explanation claimed it.", "check_design refuses FPC + replicate weights (survey.design.fpc_replicate); "
      "explain_design and historical report wording corrected; no new estimation.", f"{FIXT}::test_beta2_aud_02_*",
      FPV, "", red=SCR.format("fix") + "red_ee01adb.out; red_beta1.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-03", "P2", "New typed Fisher MC 2 x 2 record carried a false 'earlier version' provenance note.",
      "Exact whole-label classification of Fisher labels; unknown label refused (TypedResultError).",
      f"{FIXT}::test_beta2_aud_03_*", FPV, "Regression of this fix: BETA2-RA-01.",
      red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-04", "P2", "Configured ATA suite could report a full pass without frozen evidence.",
      "Qualification switch ATA_REQUIRE_FROZEN=1 (QualificationEvidence node, runner pre-check exit 65, reconciler "
      "--mode qualification); source-only runs labelled NON-QUALIFYING.", f"{FIXT}::test_beta2_aud_04_*", FPV,
      "Adapter suite gains one node (395).", red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT,
      notes=N.format("FIX")),
    D("BETA2-AUD-05", "P3", "JUnit reconciler accepted some inconsistent inputs (stray testcase, unknown children, "
      "duplicate summary lines).", "tools/ata_junit_reconcile.py stricter; per-node -v line comparison; "
      "--require-verbose.", f"{FIXT}::test_beta2_aud_05_*", FPV,
      "Residual known open (P3): declared subtest counts of an archived non-verbose run stay an explicit declaration.",
      red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-06", "P3", "Configured-suite runner exit code ignored the 3.13 and collect-only results.",
      "RC combines reconciliation, --collect-only and 3.13 unittest exits; named REJECTED lines.",
      f"{FIXT}::test_beta2_aud_06_*", FPV, "Collect-only failure path covered by code reading (and the roster check).",
      red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-07", "P3", "Kit case B2 only logged unexpected dialogs / slot exceptions.",
      "_WindowChecks: a window with an unexpected dialog or slot exception fails all its checks; ids / contract "
      "unchanged.", f"{FIXT}::test_beta2_aud_07_*", FPV, "", red=SCR.format("fix") + "red_ee01adb.out",
      green="tests/test_b2_kit.py 9 passed; frozen kit B2 31/31", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-08", "P3", "AUD-05 residual strictness: planted not-applicable files accepted by the replay; record "
      "schema not checked strictly; export accepted a schema-3 record without evidence_schema.",
      "(a) replay FAILs a present not-applicable file (new records); (b) estimand_availability marks unknown / "
      "downgraded schemas invalid; (c) export refuses before writing; (d) n_coef 0 on failed draws: no change "
      "(coef_status disambiguates).", f"{FIXT}::test_beta2_aud_08_*", FPV, "",
      red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-09", "P3", "FPC over-refusal: checked on all rows instead of the design rows, exact equality.",
      "_check_fpc on the design rows (complete cases); FPC_REL_TOL = 1e-12 (representation noise only).",
      f"{FIXT}::test_beta2_aud_09_*", FPV, "Genuine inconsistencies still refused.",
      red=SCR.format("fix") + "red_ee01adb.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-10", "P3", "Discard deleted the recovery copy before the action completed (open_dialog, "
      "recover_dialog, closeEvent).", "_discard_answer(): the copy is cleared only after the project was really "
      "replaced or the window really closes.", f"{FIXT}::test_beta2_aud_10_*", FPV, "",
      red=SCR.format("fix") + "red_ee01adb.out; red_beta1.out", origin=AUDIT, notes=N.format("FIX")),
    D("BETA2-AUD-11", "P3 / owner confirmation", "Version label: the executable reports 1.4.0; the candidate label "
      "beta.2 exists only in __candidate__ / _build.json; manifests and ATA cannot tell candidates apart by version.",
      "None: owner decision 2026-12-09 (exact bytes promotable; label in build metadata).", "", NOCHG,
      "Primary written owner record to be attached to the qualification record; reviewers identify the candidate by "
      "build commit / SHA-256 (expected_build.json, candidate_src_digest).", status=DECIDED, origin=AUDIT,
      notes=N.format("FIX")),
    D("BETA2-RA-01", "P2", "Regression of the AUD-03 fix: typed Fisher MC records refused for valid seeds rendered "
      "by R in scientific notation (1e+05, 1e+09) with a false reason.", "Label pattern accepts R's exact paste0 "
      "rendering of an integer seed 1..1e9 (_r_seed_text); other renderings refused.", f"{FIXT}::test_beta2_ra_01_*",
      FPV, "", red=SCR.format("fix") + "red_ra_b1898e1.out", origin=REAUDIT, notes=N.format("FIX")),
    D("BETA2-RA-02", "P3", "Noise-level FPC accepted by the new tolerance still produced survey's 'fpc varies within "
      "strata' warning.", "_fpc_noise_only(): one FPC per stratum (first design row's value) only in that case; "
      "ordinary generated code byte-identical.", f"{FIXT}::test_beta2_ra_02_*", FPV, "",
      red=SCR.format("fix") + "red_ra02_b1898e1.out", origin=REAUDIT, notes=N.format("FIX")),
    D("BETA2-RA-03", "P3", "Test gap: nothing pinned that the discarded copy is cleared after a successful recover.",
      "Tests added (code was correct).", f"{FIXT}::test_beta2_ra_03_*", GAP, "Coverage gap closed; mutation M1 "
      "killed.", red=SCR.format("fix") + "red_ra03_mutation_m1.out (mutant)", origin=REAUDIT, notes=N.format("FIX")),
    D("BETA2-RA-04", "P3", "'Two interpreters' in qualification mode satisfied by one interpreter listed twice.",
      "interpreter_problem(): distinct resolved paths and major.minor versions; runner pre-check exit 65.",
      f"{FIXT}::test_beta2_ra_04_*", FPV, "", red=SCR.format("fix") + "red_ra_b1898e1.out", origin=REAUDIT,
      notes=N.format("FIX")),
    # -- integration ------------------------------------------------------------------------------------------------------
    D("B2-INT-01", "P3 (tests)", "Typed-kind corpus lacked the beta.2 association kinds (assoc_table / assoc_2x2): "
      "tests/test_alpha3_audit18.py::test_aud18_01_corpus_covers_every_typed_kind failed in the preliminary suite.",
      "Genuine fixture tests/fixtures/a3/ree01adb/ee01adb_assoc_records.json (5 records written at fit time by "
      "ee01adb), pinned; five additive layout fingerprints; nothing weakened.",
      "tests/test_alpha3_audit18.py", FPV, "", red=SCR.format("fix") + "red_int01_ee01adb.out",
      origin="integration (preliminary full suite)", notes=N.format("FIX")),
    D("B2-INT-02", "P3 (tests)", "tests/test_a6_int.py fingerprint test did not list the five new typed kinds "
      "(failed in the final suite group g6 at d7f7570).", "Commit 8f8621a lists the five C23 / C24 / C27 typed kinds.",
      "tests/test_a6_int.py::test_ext_a5_03_new_schema_version_with_pinned_layout_fingerprint", FPV, "",
      red="integrator logs f2_g6.txt (1 failed at d7f7570)", green="integrator logs f3_g6.txt (group g6 at 8f8621a: "
      "328 passed, 234 skipped)", origin="integration (final full suite)"),
    # -- open residuals -----------------------------------------------------------------------------------------------------
    D("B2-VAL-O01", "P3 (provisional)", "Fit budget exhausted inside a bootstrap draw (cap reached during the draw's "
      "selection) makes the whole validation FAILED ('the selection did not run on exactly the drawn rows') instead "
      "of PARTIAL with a budget-stopped draw. Fail-closed; identical on beta.1.",
      "None (owner decision: accept as residual P3 or require a correction).", "", OWNER,
      "Reproduced on beta.1 and beta.2 (scripts\\budget_mid_draw.py); never a false pass.", status=OPEN,
      red=SCR.format("val") + "budget_mid_draw_beta1_retry.out; budget_mid_draw_beta2.out",
      origin="beta.2 workstream VAL (observed outside scope)", notes=N.format("VAL")),
    D("M-01", "P4", "discovery/engine.py:1317-1319 fillna on all-missing float columns: Pandas4Warning under the pinned "
      "pandas 3.1.1 (correct result); would raise under a future pandas.", "None (directive §6: record only; no "
      "dependency change).", "", KOPEN, "Maintenance item; pinned pandas behaviour favourable.", status=OPEN,
      origin="docs/v1.4.0-beta.1/final_evidence/register_addendum_final.csv"),
]

# systemic identity audit: one row per defect class of CONTEXT_AUDIT_INVENTORY.csv
SYS_ROWS = {  # finding label -> (id, audit severity, short title)
    "S-01": ("HIGH", "R Console 'Import resulting dataset': A's console data replaced the project opened inside the "
             "confirmation."),
    "S-02": ("HIGH", "Discovery candidate actions (refit original, Visualize, add, send, code) used A's candidate in B "
             "after the historical-view question."),
    "S-03": ("MEDIUM", "Main window _confirm_discard / Save As / Open: an answer given for one state applied to "
             "another; A could be saved under B's name."),
    "S-04": ("MEDIUM", "Dataset Explorer filter / derived variable written into the orphaned A while B was marked "
             "changed."),
    "S-05": ("MEDIUM", "Measurement Review level / order change applied to the orphaned A."),
    "S-06": ("MEDIUM", "Validation holdout reservation applied to the orphaned A."),
    "S-07": ("MEDIUM", "Mixed-model reshape: B reshaped with columns chosen in A and then replaced."),
    "S-NEW": ("MEDIUM", "Treat-as-continuous acknowledgement bound to B's coding."),
    "O-3": ("MEDIUM", "Model dialogs (Model Comparison new / edit copy, Validation new model) added the model to "
            "another project; the 'Codes and labels' window stayed open on another dataset."),
    "S-08": ("LOW", "Studio Copy rows copied after the drawing was withdrawn."),
    "S-09": ("LOW", "Discovery result-table CSV written with B's table under the name chosen for A."),
    "S-10": ("LOW", "Discovery audit export of B written into the folder chosen for A."),
    "S-11": ("LOW", "Mixed preset applied to a form reloaded for another project (form only)."),
    "S-12": ("LOW", "Assistant open_target logged / navigated for another project (log only)."),
    "S-13": ("LOW", "Studio versions callback drew an unrequested drawing after a switch."),
    "S-14": ("LOW", "Exports from a result window withdrawn inside the save dialog (inconsistent with Reports)."),
}


def systemic_rows() -> list[dict]:
    inv = read(HERE / "CONTEXT_AUDIT_INVENTORY.csv")
    out = []
    for key, (sev, title) in SYS_ROWS.items():
        tag = "Systemic S-new" if key == "S-NEW" else ("Audit O-3" if key == "O-3" else f"Systemic {key}")
        rows = [r for r in inv if r["finding"].startswith(tag)]
        assert rows, key
        tests = []
        for r in rows:
            tests += re.findall(r"tests/[\w/]+\.py::[\w\[\]|\-]+", r["evidence"])
        tests = sorted({t.split("[")[0] for t in tests})
        reasoning = [f"{r['id']}: {r['evidence']}" for r in rows if not re.search(r"tests/", r["evidence"])]
        out.append(D(f"B2-SYS-{key}", f"{sev} (systemic audit class)", title,
                     "Request bound before the modal (context + object), re-checked after each modal immediately "
                     "before acting, refused visibly (isolation.still / confirm_still); paths: "
                     + " ; ".join(f"{r['id']} {r['path']}" for r in rows),
                     " ; ".join(tests), FPV if tests else GAP,
                     "Invariant: " + " / ".join(r["safety_invariant"] for r in rows)
                     + ((" | no GUI test (reasoning): " + " ; ".join(reasoning)) if reasoning else "")
                     + ("" if tests else " | Code corrected; no executed test (coverage gap)."),
                     red=RED_ISO + "audit_red.out (14 of 15 failed; positive control passed)" if tests else "",
                     green=(f"{ISO_A}: 15/15" if any(t.startswith(ISO_A) for t in tests) else ""),
                     impact="to be determined by independent review",
                     origin="beta.2 systemic identity audit (CONTEXT_AUDIT_INVENTORY.csv)",
                     notes="Rows " + ", ".join(r["id"] for r in rows) + "; " + N.format("ISO")))
    return out


CARRIED_UPDATES = {  # id: (status or None, category, rationale)
    "AUD23-03": (FIX, FPV, "Beta.1 addendum: closed by the reviewer's 11 controls (not supplied to the developer). "
                 "Beta.2: equivalent controls re-created (tests/test_b2_hist.py::test_aud23_03_*), evidence docstring "
                 "corrected to the true red set (1.0, 1e-300, True, -1e10; 0 and 1e9 passed old code); historical "
                 "logs unchanged. Reviewer to re-run its own controls on beta.2."),
    "AUD23-05": (OPEN, KOPEN, "Relabelled (alpha.3 'now' column = unpinned working-tree context only). Remains open "
                 "until the matched frozen A4 benchmark of beta.1 vs the final beta.2 artifact exists "
                 "(tools/sx_bench_frozen.py, PERF_PLAN.md)."),
    "A7-D02": (None, FPV, "Reference corrected: tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_"
               "through_power_only (BETA1-AUD-09)."),
    "A7-P01": (None, FPV, "Text corrected (BETA1-AUD-09): the 100k node passed in 29.4 s in the pinned beta.1 suite; "
               "matched direct-run 7.77 / 7.81 / 7.89 s (median 7.81); frozen kit B1.replay_direct_s at 8f8621a "
               "2.495 s vs source() 2.425 s."),
    "QUAL-03": (None, FPV, f"Beta.1 crosswalk RESOLVED_WITH_FAILURE (BETA1-ATA-01 / -02; 4 killed-archive skips). "
                f"Beta.2: failures corrected, genuine 0.9.0 killed archive; source configured run2 394/394 "
                "(non-qualifying); qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/)."),
    "EXT-A5-07": (None, FPV, f"The six beta.1 failures were adapter defects (BETA1-ATA-01 / -02), not runtime-rule "
                  f"defects; runtime rule verified unchanged (8,844 files / 157 packages, pin 622b2490...); "
                  "tests/test_a6_ata.py::test_ext_a5_07_* updated for 0.9.0; qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/)."),
    "A4-L01": (None, FPV, "Adapter 0.9.0 expects candidate 1.4.0 (CANDIDATE_RULE['0.8.0'] keeps 1.4.0-beta.1)."),
}


def build_defects(ev: Evidence) -> tuple[list[dict], int]:
    rows = read(B1 / "defect_register_v1.4.0-beta.1.csv")
    n_old = len(rows)
    xw = {r["id"]: r for r in read(FE / "register_crosswalk_c311f9b.csv") if r["register"] == "defect"}
    hist = {}
    for h in read(HERE / "historical_dispositions.csv"):
        hist.setdefault(h["id"], []).append(h)
    for r in rows:
        for k in FIELDS[len(B1_FIELDS):]:
            r[k] = ""
        nodes = split(xw.get(r["id"], {}).get("node_ids", ""))
        hn = [h["evidence"] for h in hist.get(r["id"], [])
              if re.match(r"(tests|qa)/[\w/]+\.py::\S", h["evidence"])]
        r["final_suite_outcomes"] = ev.describe(nodes + [n for n in hn if n not in nodes]) if (nodes or hn) else \
            "no test named (see beta2_rationale)"
        cat = r["beta1_category"]
        why = "Carried from beta.1" + (", updated in beta.2." if r["id"] in CARRIED_UPDATES else " unchanged.")
        if r["id"] in hist:
            cls = Counter(h["disposition_class"] for h in hist[r["id"]])
            why += (" Beta.2 individual disposition (historical_dispositions.csv): "
                    + ", ".join(f"{v} x {k}" for k, v in sorted(cls.items())) + ".")
        if r["id"] in CARRIED_UPDATES:
            st, cat, extra = CARRIED_UPDATES[r["id"]]
            if st:
                r["status"] = st
            r["disposition_source"] = (r["disposition_source"] + " | " + DIR).strip(" |")
            why += " " + extra
        r["beta2_category"], r["beta2_rationale"] = cat, why
    have = {r["id"] for r in rows}
    new = NEW_DEFECTS + systemic_rows()
    for t in new:
        assert t["id"] not in have, t["id"]
        have.add(t["id"])
        for k in ("alpha6_category", "alpha6_rationale", "alpha7_category", "alpha7_rationale", "beta1_category",
                  "beta1_rationale"):
            t[k] = ""
        t["final_suite_outcomes"] = ev.describe(split(t["regression_tests"])) or \
            "no test node named (decision / documentation / open item; see regression_tests / beta2_rationale)"
        rows.append(t)
    return rows, n_old


# ---- capability register ----------------------------------------------------------------------------------------------
CAP_UPDATE = {
    "C-06": (None, "beta.2: FPC designs executed (PF019) and corrected (B2-STAT-D04, BETA2-AUD-01 / -09, BETA2-RA-02); "
             "controlled refusals survey.design.fpc_invalid (non-numeric, <= 0, mixed fractions / counts, varying "
             "within a stratum beyond representation noise) and survey.design.fpc_replicate (FPC with replicate "
             "weights); Rao-Scott checked against own computation and native svychisq."),
    "C-08": ("IMPLEMENTED (expanded; verified partitions; ordinal / multinomial metrics); GLMM / CLMM / MMRM / survey "
             "deferred (decision 42A-02); multinomial bootstrap coefficient estimands UNAVAILABLE "
             "(amd.validation.estimand.multinomial_coefficients)",
             "beta.2 (BETA1-AUD-05): AMD validation of multinomial searches reports held-out class-probability metrics "
             "(log loss, multiclass Brier, accuracy, per-class) and bootstrap selection frequency / stability. "
             "Category-specific bootstrap coefficient summaries are UNAVAILABLE: typed status distinct from failed "
             "draw, empty valid draw, missing data and supported estimand; stated before the run, in results, report, "
             "audit export, export manifest (coefficient_estimands) and bootstrap_estimand_status.csv; the replay "
             "recomputes the status and reports NOT APPLICABLE (never a pass over zero records). Record schema 3 / "
             "evidence schema 2; historical records labelled, never rewritten. Confirmation OD-B2-01 requested "
             "(REV4_GOVERNING_EXTRACTS.md §1: no conflicting clause)."),
    "ATA-0.6.0": (None, "beta.2: 0.6.0 archives replay --legacy, including the genuine 0.6.0 interruption archive "
                  "(ATA_KILLED_SOURCE_ZIP, 447a4cc0...; test_x16.py::InterruptedRun16, test_x17.py::Legacy060)."),
    "ATA-0.8.0": (None, "beta.2: superseded as current by ATA-0.9.0; 0.8.0 archives replay --legacy "
                  "(test_v090.py::Legacy080)."),
}
CAP_NEW = [
    ("ATA-0.9.0", "Testing adapter for beta.2 (ATA-CONTRACT-1.8.0 unchanged, candidate 1.4.0, ATA-ARITH-1 in x18)",
     "IMPLEMENTED", "qa/ata_adapter (controller digest bba787b8...), tools/ata_junit_reconcile.py, "
     "tools/ata_configured/", "qa/ata_adapter/tests; tests/test_b2_ata.py; tests/test_b2_fix.py::test_beta2_aud_04_*",
     "BETA1-ATA-01 / -02 corrected; both killed-worker contracts (frozen SR04 2ccba557..., historical 0.6.0 "
     "447a4cc0...); qualification mode ATA_REQUIRE_FROZEN=1; qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/). See WS_ATA_NOTES.md."),
    ("KIT-B2", "Acceptance kit SX-ACC-1.4.0b2-1 (b1-1 checks unchanged + case B2, 31 checks)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_b2.py", "tests/test_b2_kit.py",
     f"Frozen portable {BUILD}: Overall PASS 307/307 (B2 31/31), 12 measurements. See WS_KIT_NOTES.md."),
    ("ISO-REVISION", "Project-state revision and modal re-validation (BETA1-AUD-01..04 / 06, systemic audit)",
     "IMPLEMENTED", "gui/state.py AppState.revision; gui/isolation.py still / confirm_still; gui/main_window.py",
     "tests/test_b2_iso*.py", "Requests bound before a modal and re-checked after it; refused visibly; never "
     "retargeted. See CONTEXT_AUDIT_INVENTORY.md."),
    ("TYPED-ASSOC", "Typed records of retained-legacy C23 / C24 / C27 results (assoc_table, assoc_2x2)", "IMPLEMENTED "
     "(retained_legacy; read-only versioned adapters)", "core/registry.py, core/typed_adapters.py",
     "tests/test_b2_stat.py; tests/test_alpha3_audit18.py",
     "No storage migration, tables unchanged; zero-cell effects typed nonestimable; C23 standardized residuals not "
     "reported (owner decision)."),
    ("survey.design.fpc_invalid", "Controlled refusal: invalid or inconsistent finite population correction",
     "REFUSAL (capability identifier)", "analysis/survey.py _check_fpc", "tests/test_b2_stat_survey.py; "
     "tests/test_b2_fix.py::test_beta2_aud_09_*", "Refused before R: non-numeric, <= 0, fractions mixed with counts, "
     "varying within a stratum of the design rows beyond FPC_REL_TOL = 1e-12. Not in RANK_CAPABILITIES."),
    ("survey.design.fpc_replicate", "Controlled refusal: FPC declared with replicate weights",
     "REFUSAL (capability identifier)", "analysis/survey.py check_design",
     "tests/test_b2_fix.py::test_beta2_aud_02_*", "No FPC-with-replicates estimation; historical records reported "
     "'recorded, but NOT applied'. Not in RANK_CAPABILITIES."),
    ("amd.validation.estimand.multinomial_coefficients", "Typed UNAVAILABLE status: category-specific multinomial "
     "bootstrap coefficient summaries", "UNAVAILABLE (typed status of an eligible validation; not a refusal)",
     "core/registry.py AMD_VALIDATION_UNAVAILABLE_ESTIMANDS; discovery/validate.py",
     "tests/test_b2_val.py; tests/test_b2_fix.py::test_beta2_aud_08_*", "See C-08. Never returned by refusals() / "
     "deferred(); multinomial stays an eligible AMD validation family."),
]


def build_capabilities() -> tuple[list[dict], list[str], int]:
    cap = read(B1 / "capability_register_v1.4.0-beta.1.csv")
    n_old = len(cap)
    for r in cap:
        if r["id"] in CAP_UPDATE:
            st, note = CAP_UPDATE[r["id"]]
            if st:
                r["status"] = st
            r["notes"] = (r["notes"] + " | " + note).strip(" |")
    cf = list(cap[0].keys())
    have = {r["id"] for r in cap}
    for t in CAP_NEW:
        assert t[0] not in have
        cap.append(dict(zip(cf, t)))
    return cap, cf, n_old


# ---- requirements traceability ----------------------------------------------------------------------------------------
TRACE_FIELDS = ["id", "source", "requirement", "disposition", "implementation", "positive_tests", "negative_tests",
                "evidence", "status", "remaining_gaps", "final_suite_outcomes", "beta2_note"]
TRACE_NEW = [
    ("45C-D01", DIR + " §2", "Beta.1 HOLD; one consolidated candidate; internal iteration before freeze",
     "Implemented", "", "", "", "release notes; WS_*_NOTES.md; audit/ (internal audit + re-audit)", FIX,
     "Independent Q1 / Q2 and owner authorization."),
    ("45C-D02", DIR + " §2 / §3", "Correct AUD-01 / 02 / 03 / 04 / 06 and audit the identity / modal / callback class",
     "Corrected", "see BETA1-AUD-01..04 / 06, B2-SYS-*", "tests/test_b2_iso*.py (positive controls)",
     "tests/test_b2_iso*.py", "WS_ISO_NOTES.md; CONTEXT_AUDIT_INVENTORY.csv; kit B2", FIX, ""),
    ("45C-D03", DIR + " §2 / §4", "AUD-05 disclosure, reporting / export and non-vacuous replay; conditional "
     "limited deferral of multinomial coefficient summaries", "Corrected; unavailability typed and disclosed",
     "see BETA1-AUD-05", "tests/test_b2_val.py::test_beta1_aud_05_multinomial_supported_metrics_class_order_and_"
     "stability_preserved", "tests/test_b2_val.py::test_beta1_aud_05_missing_or_altered_unavailability_status_is_"
     "detected", "WS_VAL_NOTES.md; REV4_GOVERNING_EXTRACTS.md §1", FIX, "Owner confirmation OD-B2-01."),
    ("45C-D04", DIR + " §2 / §5", "ATA-01 / 02, six failures, both interruption archive contracts, cross-runtime "
     "replay", "Corrected", "see BETA1-ATA-01 / -02; ATA-0.9.0", "tests/test_b2_ata.py",
     "tests/test_b2_ata.py::test_beta1_junit_01_*", "WS_ATA_NOTES.md; final_evidence/ata/", FIX, "qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/)."),
    ("45C-D05", DIR + " §2 / §6 / §7", "Close mandatory statistical and historical qualification gaps",
     "Implemented (see crosswalks)", "", "tests/test_b2_stat*.py; tests/test_b2_hist*.py", "",
     "STAT_COVERAGE.csv; historical_dispositions.csv; rev4/*.csv", FIX,
     "Owner decisions B2-STAT-D03, C23-SR."),
    ("45C-D06", DIR + " §2 / §8", "Pinned A4 beta.1 baseline and matched beta.2 measurements", "Harness implemented; "
     "matched run pending", "tools/sx_bench_frozen.py", "tests/test_b2_perf.py", "", "PERF_PLAN.md; WS_PERF_NOTES.md",
     OPEN, "Matched idle-machine run of the frozen beta.1 and beta.2 artifacts (AUD23-05)."),
    ("45C-D07", DIR + " §2 / §6", "G21 full model-refitting power: verify scope; preserve analytic clustered design",
     "Verified: not in v1.4 scope", "", "", "", "REV4_GOVERNING_EXTRACTS.md §3", "NOT_IN_V1_4_SCOPE", ""),
    ("45C-D08", DIR + " §2 / §9", "Preserve prior decisions, v1.8 physical deferrals, portable-only, numerical pins, "
     "privacy, two complementary rounds", "Preserved", "", "", "", "manual_acceptance_v1.4.0.md §6; release notes",
     "PRESERVED", "44C-44F and clean machine: DEFERRED - OWNER APPROVED (not PASS); primary owner records of 45A-03, "
     "44C-44F, 45A-07 to be attached."),
    ("OD-B2-01", "REV4_GOVERNING_EXTRACTS.md §1.3", "Confirm the multinomial bootstrap coefficient scope boundary "
     "(ATA-W02 applies to summaries the application produces)", "Owner confirmation requested", "", "", "",
     "release notes §7", OPEN, "Not a waiver; no conflicting clause found."),
    ("C23-SR", "Milestone A L77 (REV4_GOVERNING_EXTRACTS.md §2)", "C23 standardized residuals of the chi-square "
     "independence test", "Not implemented (corrective scope 42A-06)", "", "", "", "WS_STAT_NOTES.md", OPEN,
     "Owner decision: approve the addition or record a deferred limitation."),
]


def build_trace(ev: Evidence) -> tuple[list[dict], int]:
    rows = read(B1 / "requirements_traceability_v1.4.0-beta.1.csv")
    n_old = len(rows)
    hist = {}
    for h in read(HERE / "historical_dispositions.csv"):
        hist.setdefault(h["id"], []).append(h)
    for r in rows:
        r["beta2_note"] = ""
        if r["id"].startswith("REQ-"):
            pos = [h["evidence"] for h in hist.get(r["id"], []) if h["evidence_kind"] == "positive node"]
            neg = [h["evidence"] for h in hist.get(r["id"], []) if h["evidence_kind"] == "negative node"]
            assert pos and neg, r["id"]
            r["positive_tests"], r["negative_tests"] = " ; ".join(pos), " ; ".join(neg)
            r["beta2_note"] = ("Exact node ids supplied (BETA1-AUD-07) from historical_dispositions.csv; "
                               f"{len(pos)} positive / {len(neg)} negative.")
            if r["id"] == "REQ-09":
                r["remaining_gaps"] = ("No separate refusal node: the negative is the 'nothing changes' block inside "
                                       "the REQ-08 / 09 node (coverage remark).")
            if r["id"] == "REQ-05":
                r["beta2_note"] += " C-08 multinomial coefficient estimands UNAVAILABLE (BETA1-AUD-05)."
        elif r["id"] in hist:
            r["beta2_note"] = "historical_dispositions.csv: " + ", ".join(
                sorted({h["disposition_class"] for h in hist[r["id"]]}))
        r["final_suite_outcomes"] = ev.describe(split(r["positive_tests"]) + split(r["negative_tests"]))
    for t in TRACE_NEW:
        d = dict(zip(TRACE_FIELDS[:10], t))
        d["final_suite_outcomes"] = ev.describe(split(d["positive_tests"]) + split(d["negative_tests"]))
        d["beta2_note"] = "new in beta.2"
        rows.append(d)
    return rows, n_old


# ---- Rev4 crosswalks --------------------------------------------------------------------------------------------------
def stat_nodes() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for r in read(HERE / "STAT_COVERAGE.csv"):
        if r["status"] != "COVERED":
            continue
        for rid in re.split(r"\s*;\s*", r["rev4_rows"]):
            rid = rid.split(" ")[0]
            out.setdefault(rid, [])
            if r["test_node"] not in out[rid]:
                out[rid].append(r["test_node"])
    return out


B2_EXTRA = {   # rev4 id -> (extra named evidence patterns, kit prefixes)
    "C01": ([], []),
    "C23": (["tests/test_b2_fix.py::test_beta2_aud_03_*", "tests/test_b2_fix.py::test_beta2_ra_01_*"], []),
    "C24": (["tests/test_b2_stat.py::test_b2_stat_d01_*", "tests/test_b2_fix.py::test_beta2_aud_03_*",
             "tests/test_b2_fix.py::test_beta2_ra_01_*"], ["B2.stat.d01"]),
    "C27": ([], []),
    "C42": (["tests/test_b2_stat_multinom.py"], []),
    "C47": (["tests/test_b2_stat.py::test_b2_stat_d02_*"], ["B2.stat.d02"]),
    "C55": (["tests/test_b2_stat_survey.py"], []),
    "C-06": (["tests/test_b2_stat_survey.py", "tests/test_b2_fix.py::test_beta2_aud_01_*",
              "tests/test_b2_fix.py::test_beta2_aud_02_*", "tests/test_b2_fix.py::test_beta2_aud_09_*",
              "tests/test_b2_fix.py::test_beta2_ra_02_*"], ["B2.stat.d04"]),
    "C-08": (["tests/test_b2_val.py", "tests/test_b2_fix.py::test_beta2_aud_08_*"], ["B2.aud05"]),
    "G08": (["tests/test_b2_stat.py::test_b2_stat_d01_*"], ["B2.stat.d01"]),
    "G19": (["tests/test_b2_stat_survey.py", "tests/test_b2_fix.py::test_beta2_aud_09_*"], ["B2.stat.d04"]),
    "A-02": (["tests/test_b2_stat.py"], ["B2.stat.d01"]),
    "X14": (["tests/test_b2_ata.py::test_beta1_ata_01_*"], []),
    "G25": (["tests/test_b2_ata.py"], []),
    "ATA-W02": (["tests/test_b2_val.py::test_beta1_aud_05_*"], ["B2.aud05"]),
}
OVERRIDE = {  # rev4 id -> (disposition, reason, missing)
    "C01": ("COVERED", "beta.2 STAT closure: independent d / g, noncentral-t inversion, n = 3 / n = 2, nonzero null, "
            "one / two-sided, near-zero / large effects, invalid inputs (STAT_COVERAGE.csv C01).", ""),
    "C24": ("COVERED", "beta.2: r x c exact p vs enumeration and fresh R; fisher_mc B = 100,000 seeded replay; 2 x 2 MC "
            "labelled exact (B2-STAT-D01); typed record (TYPED-ASSOC).", ""),
    "C42": ("PARTIAL", "beta.2: fresh-R MLE, SE / interval; adverse singular information, sparse category, "
            "separation, two categories executed.", "B2-STAT-D03 (owner decision): converged = TRUE although not the "
            "MLE at extreme predictor scale ratios; strict xfail pins it."),
    "C47": ("COVERED", "beta.2: percentile CI / SD from matched draws, invalid roles, missingness, seeded replay, "
            "failed draws counted (B2-STAT-D02).", ""),
    "C55": ("COVERED", "beta.2: archived PF036, own second-order Rao-Scott F / df / p (r x c, sparse), native "
            "svychisq incl. domain, mis-declarations.", ""),
    "C23": ("PARTIAL", "beta.2: Pearson / Yates / r x c / Cramer V / phi executed against references; typed record via "
            "read-only adapter (TYPED-ASSOC).", "Standardized residuals listed by Milestone A L77 never reported "
            "(owner decision C23-SR: approve addition or record deferred limitation)."),
    "C27": ("COVERED", "beta.2: RD / OR / RR / conditional OR with orientation reversals and zero cells; typed record "
            "via read-only adapter.", ""),
    "X14": ("COVERED", "Correction BETA1-ATA-01 (ATA-ARITH-1 via pf034c._seqsum); qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/); strict replay identical "
            "under CPython 3.11.1, 3.13.9 and the frozen controller.", ""),
    "A-02": ("PARTIAL", "beta.2: C24 Fisher MC executed, r x c exact p referenced, C23 / C27 typed records.",
             "C23 standardized residuals (owner decision C23-SR)."),
    "C-06": ("COVERED", "beta.2: wrong / omitted PSU and strata adverse controls, FPC designs executed (PF019), "
             "Rao-Scott referenced; D04 / BETA2-AUD-01 / -02 / -09 / RA-02 corrections.", ""),
    "G08": ("COVERED", "beta.2: fisher_mc executed with seeded replay; r x c exact p vs enumeration.", ""),
    "G19": ("COVERED", "beta.2: PF019 fpc.mean.1 / .2 executed (counts, fractions, coded); domain, proportion, lonely "
            "PSU + FPC vs native; invalid FPC refused.", ""),
    "G25": ("PARTIAL", "BETA1-ATA-01 / -02 corrected; both killed-worker contracts supplied; qualification-mode configured run: 395/395 passed, 15 subtests, ACCOUNTED (final_evidence/ata/).",
            "A4 performance: matched frozen runs (SX-BENCH-FROZEN 1.0.0) were all LOADED (shared machine); idle-machine "
            "remeasurement by the reviewer pending (AUD23-05)."),
    "G27": ("PARTIAL", "Independent Windows acceptance (Q1 / Q2) of the beta.2 bytes pending by definition.",
            "Q1 / Q2 on the exact beta.2 artifact; physical portable steps (manual_acceptance_v1.4.0.md); 44C-44F and "
            "clean machine DEFERRED - OWNER APPROVED (not PASS)."),
    "G21": ("NOT_IN_V1_4_SCOPE", "Analytic P01-P12 preserved (whole-cluster rounding, 1 + (m - 1)ICC); PF054 full "
            "refitting is future roadmap (REV4_GOVERNING_EXTRACTS.md §3).", ""),
    "G15": ("NOT_IN_V1_4_SCOPE", "Inherited linear mediation retained and verified under C47 (REV4_GOVERNING_EXTRACTS.md "
            "§5).", ""),
    "G18": ("NOT_IN_V1_4_SCOPE", "Existing Cronbach alpha retained (REV4_GOVERNING_EXTRACTS.md §5).", ""),
}
XW_FILES = ["rev4_capability_crosswalk.csv", "rev4_acceptance_groups_crosswalk.csv",
            "rev4_decision_execution_crosswalk.csv", "rev4_inherited_gaps_crosswalk.csv", "nc_ata_w_crosswalk.csv"]
XW_NEW = ["b2_disposition", "b2_new_tests", "b2_final_suite_outcomes", "b2_beta1_tests_at_final", "b2_kit_checks",
          "b2_adapter_outcome", "b2_reason", "b2_missing"]


def build_crosswalks(ev: Evidence) -> dict[str, Counter]:
    stat = stat_nodes()
    counts = {}
    for name in XW_FILES:
        rows = read(FE / "rev4" / name)
        fields = list(rows[0].keys()) + XW_NEW
        for r in rows:
            rid = r["rev4_id"]
            old = split(r["exact_tests"])
            extra, kitp = B2_EXTRA.get(rid, ([], []))
            new = list(dict.fromkeys(stat.get(rid, []) + extra))
            r["b2_new_tests"] = " ; ".join(new)
            r["b2_final_suite_outcomes"] = ev.describe(new) if new else ""
            r["b2_beta1_tests_at_final"] = ev.describe(old) if old else ""
            kit = ev.kit_describe(r.get("kit_checks", ""))
            kit_new = " ; ".join(ev.kit_ids(p) for p in kitp)
            r["b2_kit_checks"] = " ; ".join(x for x in (kit, kit_new) if x)
            _c, _m, ata = ev.source(old + new)
            r["b2_adapter_outcome"] = ev.ata_describe(ata) if ata else ""
            src_ok = (not old or ev.all_pass([p for p in old if p.startswith("tests/")]) or
                      not [p for p in old if p.startswith("tests/")]) and (not new or ev.all_pass(new))
            kit_ok = "NOT FOUND" not in r["b2_kit_checks"] and all(
                a == b and a != "0" for a, b in re.findall(r"\((\d+)/(\d+) PASS\)", r["b2_kit_checks"]))
            missing = []
            for col in ("b2_beta1_tests_at_final", "b2_final_suite_outcomes"):
                if "NOT FOUND" in r[col] or re.search(r"\d+ (failed|error)", r[col]):
                    missing.append(f"{col}: {r[col]}")
            if not kit_ok:
                missing.append("kit: " + r["b2_kit_checks"])
            if ata and not ev.ata_ok(ata):
                missing.append("adapter: " + r["b2_adapter_outcome"])
            if rid in OVERRIDE:
                disp, reason, miss = OVERRIDE[rid]
                if disp == "COVERED" and (missing or not src_ok):
                    disp, miss = "PARTIAL", (miss + " ; " if miss else "") + " ; ".join(missing)
                r["b2_disposition"], r["b2_reason"], r["b2_missing"] = disp, reason, miss
            elif r["disposition"] == "COVERED":
                if missing or not src_ok:
                    r["b2_disposition"], r["b2_reason"] = "PARTIAL", "beta.1 evidence not reproduced at the final commit"
                    r["b2_missing"] = " ; ".join(missing)
                else:
                    r["b2_disposition"] = "COVERED"
                    r["b2_reason"] = ("beta.1 named evidence re-executed and passed at the final commit (source suite"
                                      + (", frozen kit" if r["b2_kit_checks"] else "")
                                      + (", qualification-mode adapter run" if ata else "") + ")")
                    r["b2_missing"] = ""
            else:
                r["b2_disposition"], r["b2_reason"], r["b2_missing"] = r["disposition"], r["decision_or_reason"], \
                    r["missing"]
        write(HERE / "rev4" / name, fields, rows)
        counts[name] = Counter(r["b2_disposition"] for r in rows)
        counts[name]["_rows"] = len(rows)
    return counts


def main() -> None:
    if sys.argv[1:2] == ["--import-junit"]:
        return import_junit(sys.argv[2], sys.argv[3:])
    if sys.argv[1:2] == ["--import-kit"]:
        return import_kit(sys.argv[2])
    ev = Evidence()
    defects, nd = build_defects(ev)
    write(HERE / "defect_register_v1.4.0-beta.2.csv", FIELDS, defects)
    cap, cf, nc = build_capabilities()
    write(HERE / "capability_register_v1.4.0-beta.2.csv", cf, cap)
    trace, nt = build_trace(ev)
    write(HERE / "requirements_traceability_v1.4.0-beta.2.csv", TRACE_FIELDS, trace)
    xw = build_crosswalks(ev)
    old, new = nd + nc + nt, len(defects) + len(cap) + len(trace)
    print(f"defects: {nd} carried + {len(defects) - nd} new = {len(defects)}")
    print(f"capabilities: {nc} carried + {len(cap) - nc} new = {len(cap)}")
    print(f"requirements: {nt} carried + {len(trace) - nt} new = {len(trace)}")
    print(f"register rows: beta.1 {old} + new {new - old} = {new}")
    print("defect status:", dict(Counter(r["status"] for r in defects)))
    print("defect beta2_category:", dict(Counter(r["beta2_category"] for r in defects)))
    for k, v in xw.items():
        print(k, dict(v))


if __name__ == "__main__":
    main()
