"""Builds the v1.4.0-beta.3 registers and Rev4 crosswalks (successor of docs/v1.4.0-beta.2/make_registers.py).
Run from the repository root:

    python docs/v1.4.0-beta.3/make_registers.py [--out <folder>]

Inputs (all in this repository):
- the beta.2 registers and Rev4 crosswalks (docs/v1.4.0-beta.2/*_v1.4.0-beta.2.csv, docs/v1.4.0-beta.2/rev4/*.csv);
- docs/v1.4.0-beta.3/STALE_PLACEHOLDER_REVIEW.csv (EVID: stale placeholders and errata of the beta.2 documents);
- once the integrator has imported them (see IMPORT): evidence_inputs/suite_nodes_<commit7>.csv (per-node outcome and
  skip / xfail reason of the final-commit source suite), evidence_inputs/kit_results_<commit7>.csv (per-check status of
  the frozen-portable kit run), final_evidence/ata/ (configured qualification run: nodes.csv, recon.json, ...) and the
  import record evidence_inputs/imports_<commit7>.json (commit, sha256 and counts of each import).

Rules (unchanged from beta.2):
- Every beta.2 record is carried forward: no row merged or deleted, every beta.2 field kept byte for byte except the
  `status` of a record that this cycle corrected or decided; beta.3 columns are appended.
- A crosswalk row is COVERED only with NAMED evidence: exact test function ids of tests/ and exact check ids of the kit
  contract. Once the final-commit suite / kit results are imported, a COVERED row whose named evidence is missing or
  did not pass becomes PARTIAL with the reason; until then its verification column says PENDING.
- BETA3-AUD-04 (beta.3 internal audit): while the final-commit evidence a row depends on is not imported (FINAL_COMMIT
  and the suite / kit / ATA node files PENDING) a row that would be COVERED is PENDING_FINAL_EVIDENCE, never COVERED;
  adapter node ids (qa/ata_adapter/...) are checked against the configured ATA run's node list; a row with nothing
  checkable is PENDING ("no checkable named evidence"), never "executed and passed".
- BETA3-AUD-05: registers state what the repository shows (README state derived from README.md; candidate / final
  evidence rows OPEN until they exist); the request's gate "no material open P0-P2, no unapproved P3, no mandatory
  coverage gaps" is a derived traceability row (B3-REQ-G1) computed from the defect register and the crosswalks.
- Favourable developer evidence closes nothing formally: corrected records stay CORRECTED_PENDING_VERIFICATION until
  independent qualification (Q1 / Q2) and owner authorization.
- Every output field is quoted (csv.QUOTE_ALL); ids are joined with ' ; ' only.

BETA3 re-audit (RA-03 / -04 / -05 / -06 / -13): a row is COVERED only when the evidence is COMPLETE - FINAL_COMMIT a
full 40-hex commit, all three imports present and exactly the bytes in the import record, the suite holding every
tests/test_*.py file, the kit every contract check, SUITE_COUNTS / KIT_RESULT / ATA_RESULT stating the imported counts -
and every cited item PASSED: each cited tests/ pattern has a passed node and no other outcome (a skip only as declared in
DECLARED_SKIPS with its exact reason; xfailed never), each carried kit cell matches its cited count all PASS, each
adapter pattern's nodes passed in the imported ATA run. Imported failures make a row PARTIAL even before the evidence is
complete. The gate (gate_state) counts every defect and every crosswalk row fail-closed, G25 / G27 included.

BETA3 second re-audit (RB-02 / -03 / -07): the suite import is matched to the collect-only list of FINAL_COMMIT and is
INCOMPLETE (nothing COVERED) unless the node sets are equal; the gate also needs every suite node passed or a declared
skip, the kit Overall PASS with every check PASS and the ATA run ACCOUNTED / qualifying (Evidence.gate_problems); an
ACCEPTED_DECISION parameter needs its approval text (approved()).

INTEGRATOR: set the constants in the block below (all default "PENDING"), import the evidence, re-run, commit the
outputs (WS_FXF_NOTES.md lists the exact procedure). IMPORT (from the private raw files; nothing private is copied):
    python docs/v1.4.0-beta.3/make_registers.py --import-junit <logs dir> <collect-only list> <group> [<group> ...]
    python docs/v1.4.0-beta.3/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>
    python docs/v1.4.0-beta.3/make_registers.py --import-ata <out folder of tools/ata_configured/run_configured_suite.bat>
"""
import csv
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import shutil
import sys
import zipfile
from collections import Counter

# =====================================================================================================================
# INTEGRATOR-SET VALUES. Every value is "PENDING" until the final candidate exists; re-run this script after setting them.
# =====================================================================================================================
FINAL_COMMIT = "0eaad5b1750abb05a8233f26363a86e6b41b451b"        # full 40-hex build commit of tag v1.4.0-beta.3 (selects the evidence_inputs files)
SUITE_COUNTS = "4083 unique nodes: 3842 passed, 241 declared skips, 0 xfailed, 0 failed"        # exactly "N unique nodes: a passed, b declared skips, c xfailed, d failed" (= the import)
KIT_RESULT = "Overall PASS 330/330 (B3 23/23), 12 measurements"          # starts "Overall PASS|FAIL <pass>/<total>", e.g. "Overall PASS 330/330 (B3 23/23), 12 measurements"
ATA_RESULT = "395/395 passed, 15 subtests (11 + 4) RECONCILED, ACCOUNTED; qualification mode, frozen controller, CPython 3.11.1 + 3.13.9 (3.13 direct run 115 OK)"          # starts "<passed>/<total> passed", e.g. "395/395 passed, 15 subtests (11 + 4) RECONCILED, ACCOUNTED"
IDLE_BENCH_OUTCOME = "LOADED matched run, 10 repeats + warm-up, beta.2 8f8621a vs beta.3 0eaad5b (session matched_20261209_233415, final_evidence/perf/): no flag in 264 metrics; cancellation median K.60 1.525 s [1.29-1.60] vs 1.62 s [1.05-1.74] (-5.9 %; the beta.2 +40.8 % flag is not reproduced: beta.2's own spread is bimodal), K.A3 0.565 vs 0.53 s (+6.6 %, +0.035 s, below the 0.05 s flag floor); every run LOADED (background CPU 18-24 %), so not acceptance evidence; owner idle run needed"  # matched idle-machine A4 + cancellation benchmark, pinned beta.2 baseline vs final candidate
AUD23_05_STATUS = "OPEN"     # register status of AUD23-05 after the idle run: OPEN / CLOSED / CORRECTED_PENDING_VERIFICATION
AUD23_03_RERUN = "11/11 PASS on statexplore-1.4.0-source.zip sha256 0642f176e207478c63b91d1cd1443e3dc9a5317c9027b24c2e26916631829b78 (results JSON final_evidence/aud23_03/aud23_03_beta3_results.json)"      # tools/run_aud23_03.py on the final source zip, e.g. "11/11 PASS (results JSON <path>)"
README_STATUS = "done"       # "done" once README.md names candidate beta.3 (STALE_PLACEHOLDER_REVIEW INTEGRATOR rows)
# G25 / G27: (disposition, missing). Only COVERED (its cited evidence still checked) or ACCEPTED_DECISION (owner-approved)
# satisfies the gate B3-REQ-G1 (BETA3-RA-06).
G25_DISPOSITION = ("PARTIAL", "A4 performance: matched idle-machine runs of the pinned baseline and the final candidate "
                   "(AUD23-05): the developer run of 0eaad5b was LOADED (background CPU 18-24 %), not acceptance evidence; owner "
                   "idle run per release notes section 9.6. The configured ATA qualification run of the final build passed.")
G27_DISPOSITION = ("PARTIAL", "Q1 / Q2 on the exact beta.3 artifact; physical portable steps (manual_acceptance_v1.4.0.md); "
                   "44C-44F and clean machine DEFERRED - OWNER APPROVED (not PASS).")
# =====================================================================================================================

HERE = pathlib.Path(__file__).resolve().parent
DOCS = HERE.parent
ROOT = DOCS.parent
B2DIR = DOCS / "v1.4.0-beta.2"
PENDING = "PENDING"
# BETA3-RA-13: anything but a full 40-hex commit is not a commit ('TBD', a short hash): main() refuses it
COMMIT_OK = re.fullmatch(r"[0-9a-f]{40}", FINAL_COMMIT) is not None
C7 = FINAL_COMMIT[:7] if COMMIT_OK else PENDING
INPUTS = HERE / "evidence_inputs"
SUITE = INPUTS / f"suite_nodes_{C7}.csv"
KIT = INPUTS / f"kit_results_{C7}.csv"
MANIFEST = INPUTS / f"imports_{C7}.json"   # import record: commit, file digests and counts of the three imports
ATA_DIR = HERE / "final_evidence" / "ata"
ATA_NODES = ATA_DIR / "nodes.csv"
DIR = "Beta.3 final consolidated correction request (Beta.2 -> next candidate, 2026-12-09)"
FIX, OPEN, CLOSED, DECIDED = "CORRECTED_PENDING_VERIFICATION", "OPEN", "CLOSED", "ACCEPTED_DECISION"
PFE = "PENDING_FINAL_EVIDENCE"      # BETA3-AUD-04: would be COVERED; the final-commit evidence is not imported yet
FPV, KOPEN, GAP, NOCHG, OWNER = ("fixed pending verification", "known open", "coverage gap", "verified no change needed",
                                 "needs owner decision")
N = "docs/v1.4.0-beta.3/WS_{}_NOTES.md"
SCR = "E:\\sx_b3_work\\{}\\"          # private scratch folders of the workstreams (raw outputs; not published)
KITV = "SX-ACC-1.4.0b3-1"


def _load_b2():
    """The beta.2 generator, for its readers / writer and node-pattern matching (historical file, never edited)."""
    spec = importlib.util.spec_from_file_location("make_registers_b2", B2DIR / "make_registers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B2 = _load_b2()
read, write, split = B2.read, B2.write, B2.split


# ---- evidence ----------------------------------------------------------------------------------------------------------
# BETA3-RA-03: a source node counts only when it PASSED. A skip is accepted (never counted as a pass) only when it is
# declared here with its exact reason: the parametrizations that skip by design inside a cited test function.
# BETA3-RB-03: the gate also needs EVERY suite node passed or declared here. The other entries are the by-design skips
# of the beta.2 final suite (final_evidence/suite/suite_skips_8f8621a.csv), each limited to its test file and exact reason.
_A2 = r"tests/test_v140a2\.py::test_aud140a1_01_\w+(?:\[[^\]]*\])?"
DECLARED_SKIPS = [
    (re.compile(r"tests/test_w1_01_contracts\.py::test_option_perturbation_refused_by_builder_and_registry_alike"
                r"\[bad[67]-t_(?:independent|welch|paired)\]"), "mu exists only for the one-sample test"),
    (re.compile(_A2), "pandas >= 3: copy-on-write is always on"),
    (re.compile(r"tests/test_v132_gui\.py::test_cd12_screenshots(?:\[[^\]]*\])?"),
     "screenshots only when STATEXPLORE_SHOTS is set (evidence run, not a functional test)"),
] + [(re.compile(_A2), f"{how} does not change a writeable frame here (no-op control)") for how in (
    "chained_iloc", "chained_item", "fillna_inplace", "frame_to_numpy", "frame_values", "np_asarray", "series_to_numpy",
    "series_values")]
KIT_CELL = re.compile(r"([A-Za-z0-9_.\-*]+) \((\d+)/(\d+) PASS\)")     # carried kit cells: '55.L.partial.* (2/2 PASS)'
ATA_FILES = ("nodes.csv", "recon.json", "recon.txt", "run_mode.txt", "collect.txt", "py313_unittest.txt",
             "archives_sha256.txt", "subtests.json", "subtests_expected.csv")   # published; ata_env.txt and the XML not
SUITE_RX = re.compile(r"^(\d+) unique nodes: (\d+) passed, (\d+) declared skips, (\d+) xfailed, (\d+) failed\b")
KIT_RX = re.compile(r"^Overall (PASS|FAIL) (\d+)/(\d+)\b")
ATA_RX = re.compile(r"^(\d+)/(\d+) passed\b")


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


SUCCESSOR_CASES = ("F1",)   # kit cases added after beta.3 (SX-ACC-1.4.0-1): not part of the beta.3 (b3-1) evidence
SUCCESSOR_TESTS = ("tests/test_f140",)   # successor (v1.4.0 final) test files: covered by docs/v1.4.0, not beta.3


def _contract():
    """The kit contract module (src/statexplore/acceptance/contract.py, loaded by path: standard library only)."""
    spec = importlib.util.spec_from_file_location("sx_acc_contract_b3reg", ROOT / "src" / "statexplore" / "acceptance"
                                                  / "contract.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _test_files() -> set[str]:
    """tests/test_*.py files that define a test function or Test class (each must have nodes in the imported suite)."""
    import ast
    out = set()
    for f in sorted((ROOT / "tests").glob("test_*.py")):
        if f"tests/{f.name}".startswith(SUCCESSOR_TESTS):
            continue   # successor (v1.4.0 final) files: covered by docs/v1.4.0 registers, not by this beta.3 history
        tree = ast.parse(f.read_bytes())
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
               or isinstance(n, ast.ClassDef) and n.name.startswith("Test") for n in ast.walk(tree)):
            out.add(f"tests/{f.name}")
    return out


def _declared_skip(node: str, reason: str) -> bool:
    return any(rx.fullmatch(node) and reason == why for rx, why in DECLARED_SKIPS)


class Evidence(B2.Evidence):
    """The final-commit evidence: imported suite nodes, kit results and configured ATA nodes. A row can be COVERED only
    when the evidence is COMPLETE (BETA3-RA-13: commit, all three imports bound to it by the import record, complete
    against the tree / the kit contract / the qualification run, and the integrator's result lines agree with them) and
    every cited item PASSED (BETA3-RA-03 source nodes, RA-04 carried kit cells, RA-05 adapter nodes). Data that is
    imported is always checked: a failure makes a row PARTIAL even while another import is missing."""

    def __init__(self):
        self.nodes, self.reason, self.kit, self.ata = {}, {}, {}, {}
        self.why: list[str] = []            # why the final evidence is not complete (empty = complete)
        man = {}
        if not COMMIT_OK:
            self.why.append(f"FINAL_COMMIT {FINAL_COMMIT}")
        elif not MANIFEST.is_file():
            self.why.append(f"no import record {MANIFEST.name}")
        else:
            man = json.loads(MANIFEST.read_text(encoding="utf-8"))
            if man.get("commit") != FINAL_COMMIT:
                self.why.append(f"import record is for commit {man.get('commit')}, not FINAL_COMMIT")
                man = {}
        self.man = man
        self.suite_ok = self._bind("suite", SUITE, man)
        self.kit_ok_ = self._bind("kit", KIT, man)
        self.ata_ok_ = self._bind("ATA", ATA_NODES, man)
        if self.suite_ok:
            rows = read(SUITE)
            self.nodes = {r["node_id"]: r["outcome"] for r in rows}
            self.reason = {r["node_id"]: r.get("reason", "") for r in rows}
            # BETA3-RB-02: the import holds exactly the collected node set (collect-only list of FINAL_COMMIT): a collected
            # node without a JUnit testcase is 'missing', a testcase that was not collected is 'not_collected'
            gap = Counter(o for o in self.nodes.values() if o in ("missing", "not_collected"))
            col = man.get("suite", {}).get("collected")
            if gap or col != sum(o != "not_collected" for o in self.nodes.values()):
                self.why.append(f"suite INCOMPLETE: {gap['missing']} collected nodes without a JUnit result, "
                                f"{gap['not_collected']} JUnit results not collected (collected {col})")
            files = {n.split("::")[0] for n, o in self.nodes.items() if o != "not_collected"
                     and not n.startswith(SUCCESSOR_TESTS)}   # successor (v1.4.0 final) files: not beta.3 evidence
            want = _test_files()
            if files != want:
                self.why.append(f"suite incomplete: test files without nodes {sorted(want - files)[:5]}, nodes of "
                                f"unknown files {sorted(files - want)[:5]}")
            c = Counter(self.nodes.values())
            got = (len(self.nodes), c["passed"], c["skipped"], c["xfailed"], c["failed"] + c["error"])
            m = SUITE_RX.match(SUITE_COUNTS)
            if not m or tuple(map(int, m.groups())) != got:
                self.why.append(f"SUITE_COUNTS does not state the imported suite ({got[0]} unique nodes: {got[1]} passed, "
                                f"{got[2]} declared skips, {got[3]} xfailed, {got[4]} failed)")
        if self.kit_ok_:
            self.kit = {r["check_id"]: r["status"] for r in read(KIT)}
            want = {c for k, v in _contract().INVENTORY.items() if k not in SUCCESSOR_CASES for c in v}
            if set(self.kit) != want:
                self.why.append(f"kit results incomplete: {len(want - set(self.kit))} contract checks missing, "
                                f"{len(set(self.kit) - want)} unknown")
            ok = sum(v == "PASS" for v in self.kit.values())
            m = KIT_RX.match(KIT_RESULT)
            if not m or (m.group(1) == "PASS") != (ok == len(self.kit)) or (int(m.group(2)), int(m.group(3))) != (
                    ok, len(self.kit)):
                self.why.append(f"KIT_RESULT does not state the imported kit run (Overall "
                                f"{'PASS' if ok == len(self.kit) else 'FAIL'} {ok}/{len(self.kit)})")
        if self.ata_ok_:
            self.ata = {r["node_id"]: r["outcome"] for r in read(ATA_NODES)}
            rec = man.get("ATA", {})
            bad = [f for f in ATA_FILES if not (ATA_DIR / f).is_file()
                   or (rec.get("files") or {}).get(f) != _sha(ATA_DIR / f)]       # BETA3-RB-07: every published file
            if bad or sorted(rec.get("files") or {}) != sorted(ATA_FILES):
                self.why.append(f"final_evidence/ata files missing or not the imported bytes: {bad}")
            ok = sum(v == "passed" for v in self.ata.values())
            m = ATA_RX.match(ATA_RESULT)
            if not m or (int(m.group(1)), int(m.group(2))) != (ok, len(self.ata)):
                self.why.append(f"ATA_RESULT does not state the imported ATA run ({ok}/{len(self.ata)} passed)")

    def _bind(self, kind: str, path: pathlib.Path, man: dict) -> bool:
        """True when the file is there to be checked; complete only when the import record names its exact bytes."""
        if not COMMIT_OK or not path.is_file():
            self.why.append(f"{kind} not imported")
            return False
        e = man.get(kind)
        if not e or e.get("sha256") != _sha(path):
            self.why.append(f"{kind} file {path.name} is not the imported one (no import record or edited after import)")
        return True

    @property
    def complete(self) -> bool:
        return not self.why

    def gate_problems(self) -> list[str]:
        """BETA3-RB-03: what keeps the gate OPEN on the evidence side (empty = the evidence meets it): the evidence is
        complete; every suite node PASSED or is a declared skip; the kit run is Overall PASS (its summary) with every
        contract check PASS; the configured ATA run is ACCOUNTED and qualifying with no failed / error node."""
        out = [] if self.complete else ["final evidence not complete (" + "; ".join(self.why) + ")"]
        bad = [f"{n} [{o}]" for n, o in self.nodes.items()
               if o != "passed" and not (o == "skipped" and _declared_skip(n, self.reason.get(n, "")))]
        if bad:
            out.append(f"suite: {len(bad)} nodes neither passed nor a declared skip {bad[:5]}")
        if self.kit_ok_:
            fail = sorted(k for k, v in self.kit.items() if v != "PASS")
            overall = (self.man.get("kit") or {}).get("overall")
            if fail or overall != "PASS":
                out.append(f"kit: Overall {overall} with {len(fail)} checks not PASS {fail[:5]}")
        if self.ata_ok_:
            recon = (json.loads((ATA_DIR / "recon.json").read_text(encoding="utf-8"))
                     if (ATA_DIR / "recon.json").is_file() else {})
            fail = sorted(f"{n} [{o}]" for n, o in self.ata.items() if o not in ("passed", "skipped"))
            if fail or recon.get("status") != "ACCOUNTED" or recon.get("qualifying") is not True or recon.get("reasons"):
                out.append(f"ATA: {recon.get('status')} (qualifying {recon.get('qualifying')!r}) with "
                           f"{len(fail)} nodes failed {fail[:5]}")
        return out

    def describe(self, patterns) -> str:
        pats = [p for p in patterns if p.strip()]
        if not pats:
            return ""
        if not self.suite_ok:
            return f"PENDING: final-commit suite ({FINAL_COMMIT}) not imported"
        c, missing, _ata = self.source(pats)
        parts = []
        if c:
            parts.append(f"pytest@{C7}: {sum(c.values())} nodes: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))
        if missing:
            parts.append(f"NOT FOUND at {C7}: " + " ; ".join(missing))
        return " | ".join(parts)

    def kit_status(self, ids) -> str:
        if not ids:
            return ""
        if not self.kit_ok_:
            return " ; ".join(f"{k} [PENDING]" for k in ids)
        return " ; ".join(f"{k} [{self.kit.get(k, 'NOT FOUND')}]" for k in ids)

    @staticmethod
    def kit_cells(*cells) -> list[tuple[str, int]]:
        """(pattern, cited count) of carried kit cells ('55.L.partial.* (2/2 PASS); ...'), BETA3-RA-04."""
        out = []
        for cell in cells:
            for m in KIT_CELL.finditer(cell or ""):
                if (m.group(1), int(m.group(3))) not in out:
                    out.append((m.group(1), int(m.group(3))))
        return out

    def problems(self, tests, kit_ids, kit_pats=()) -> list[str]:
        """Named evidence that is missing or did not pass, checked on whatever is imported."""
        out = []
        src = [p.strip() for p in tests if p.strip().startswith("tests/")]
        ata = [p.strip() for p in tests if p.strip().startswith("qa/")]
        if self.suite_ok and src:       # BETA3-RA-03 / -05: only cited tests/ patterns; each needs a PASSED node
            missing, bad, nopass = [], [], []
            for p in src:
                for q in self.expand(p):
                    ms = self.match(q)
                    if not ms:
                        missing.append(q)
                        continue
                    bad += [f"{n} [{self.nodes[n]}]" for n in ms if self.nodes[n] != "passed"
                            and not (self.nodes[n] == "skipped" and _declared_skip(n, self.reason.get(n, "")))]
                    if not any(self.nodes[n] == "passed" for n in ms):
                        nopass.append(q)
            if missing:
                out.append("tests not found: " + " ; ".join(missing))
            if bad:
                out.append("tests not passed: " + " ; ".join(dict.fromkeys(bad)))
            if nopass:
                out.append("no passed node: " + " ; ".join(nopass))
        if self.ata_ok_ and ata:        # BETA3-RA-05: adapter nodes of the configured qualification run
            miss = [p for p in ata if not self.ata_match(p)]
            bad = [f"{n} [{self.ata[n]}]" for p in ata for n in self.ata_match(p) if self.ata[n] != "passed"]
            if miss or bad:
                out.append("ATA nodes not found / not passed: " + " ; ".join(miss + list(dict.fromkeys(bad))))
        if self.kit_ok_:
            bad = [f"{k} [{self.kit.get(k, 'NOT FOUND')}]" for k in kit_ids if self.kit.get(k) != "PASS"]
            for pat, n in kit_pats:     # BETA3-RA-04: carried kit cells re-checked on the beta.3 kit run
                rx = self._rx(pat)
                got = [k for k in self.kit if rx.match(k)]
                ok = sum(self.kit[k] == "PASS" for k in got)
                if len(got) != n or ok != n:
                    bad.append(f"{pat} ({ok}/{len(got)} PASS; cited {n})")
            if bad:
                out.append("kit not PASS: " + " ; ".join(bad))
        return out

    def check(self, tests, kit_ids, kit_pats=()) -> tuple[str, str, list[str]]:
        """(state, verification text, problems): state NONE (nothing checkable), FAIL, PENDING (evidence not complete)
        or PASS (complete and every cited item passed)."""
        src = [p for p in tests if p.strip().startswith(("tests/", "qa/"))]
        if not (src or kit_ids or kit_pats):
            return "NONE", "PENDING: no checkable named evidence (no tests/ node, adapter node or kit check is cited)", []
        p = self.problems(tests, kit_ids, kit_pats)
        if p:
            return "FAIL", "NOT VERIFIED: " + " | ".join(p), p
        if not self.complete:
            return "PENDING", ("PENDING: final-commit evidence not complete (" + "; ".join(self.why) + f"; commit: "
                               f"{FINAL_COMMIT}; suite: {SUITE_COUNTS}; kit: {KIT_RESULT}; ATA: {ATA_RESULT})"), []
        return "PASS", f"executed and passed at {C7} (suite, kit and configured ATA run)", []

    def verification(self, tests, kit_ids, kit_pats=()) -> str:
        return self.check(tests, kit_ids, kit_pats)[1]


# ---- named beta.3 evidence (exact test function ids of tests/, exact kit check ids) ------------------------------------
T_C23 = [f"tests/test_b3_c23.py::{f}" for f in (
    "test_c23_adjusted_residuals_vs_native_r_and_formula", "test_c23_yates_request_gives_the_same_residuals_as_pearson",
    "test_c23_fisher_mc_rxc_reports_the_residuals_of_the_table", "test_c23_category_orientation_permutes_and_transposes",
    "test_c23_zero_margin_category_is_omitted_and_never_a_zero_or_nan_residual",
    "test_c23_builder_guard_turns_an_undefined_cell_into_a_stated_missing_value",
    "test_c23_typed_undefined_cells_are_unavailable_with_reason_and_a_stored_zero_is_refused",
    "test_c23_no_weights_option_and_complete_cases", "test_c23_typed_record_equals_table_and_reads_as_stored",
    "test_c23_export_bundle_replays_the_residuals_in_fresh_r", "test_c23_generated_script_parses_in_r",
    "test_c23_historical_beta2_records_unchanged_read_as_not_recorded",
    "test_c23_every_other_historical_record_reads_as_stored", "test_c23_older_schema_cannot_claim_an_association_kind",
    "test_c23_schema_011_changes_only_the_assoc_table_layout",
    "test_c23_existing_statistics_identical_to_genuine_beta2_results")]
K_C23 = ["B3.c23.stdres_rxc", "B3.c23.stdres_2x2_tests", "B3.c23.orientation", "B3.c23.zero_margin", "B3.c23.typed",
         "B3.c23.historical_not_recorded", "B3.c23.replay"]
T_D03 = [f"tests/test_b3_d03.py::{f}" for f in (
    "test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios",
    "test_b2_stat_d03_orientation_reference_factor_interaction_k4",
    "test_b2_stat_d03_pf024_sx001_within_unchanged_tolerance_and_at_the_mle",
    "test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged",
    "test_b2_stat_d03_separation_and_singular_information", "test_b2_stat_d03_model_comparison_fits_are_the_mle",
    "test_b2_stat_d03_discovery_rows_tests_and_selection_are_the_mle", "test_b2_stat_d03_fit_rules_are_family_scoped",
    "test_b2_stat_d03_historical_search_stays_history_and_is_not_reused",
    "test_b2_stat_d03_historical_candidate_script_replays_under_its_original_rule",
    "test_b2_stat_d03_historical_validation_record_replays_with_its_own_script",
    "test_b2_stat_d03_new_validation_refits_use_rule_2",
    "test_b2_stat_d03_generated_r_parses_and_educational_code_states_the_rule")] + [
    "tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle"]
K_D03 = ["B3.d03.ill_scaled_mle", "B3.d03.ratio_1e8", "B3.d03.type2_k4", "B3.d03.not_at_mle_flagged",
         "B3.d03.history_search", "B3.d03.history_candidate_replay", "B3.d03.history_validation_replay",
         "B3.d03.family_scope"]
T_VAL = [f"tests/test_b3_val.py::{f}" for f in (
    "test_b2_val_o01_verifier_budget_interrupted_selection_makes_no_claim_and_fails_closed_otherwise",
    "test_b2_val_o01_budget_before_during_after_draw_boundaries",
    "test_b2_val_o01_true_selection_error_inside_a_draw_still_fails",
    "test_b2_val_o01_cancel_mid_draw_is_cancelled_not_partial",
    "test_b2_val_o01_record_claiming_the_interrupted_draw_or_altering_counters_fails_verification",
    "test_b2_val_o01_mid_draw_selection_is_partial_with_exact_counters_and_replays",
    "test_b2_val_o01_refit_refused_after_a_completed_selection_is_partial",
    "test_b2_val_o01_boundaries_inside_a_chunk_and_after_the_last_draw",
    "test_b2_val_o01_genuine_selection_error_inside_a_draw_still_fails",
    "test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay",
    "test_b2_val_o01_generated_r_parses",
    "test_b2_val_o01_historical_records_unchanged_and_pass_the_ledger_and_budget_checks")]
K_VAL = ["B3.val.mid_draw_partial", "B3.val.mid_draw_replay", "B3.val.tamper_fails", "B3.val.multinomial_partial",
         "B3.val.cap_total_complete"]
T_ISO = "tests/test_b3_iso.py::"
T_S = {"S-08": [T_ISO + "test_s08_studio_copy_rows_nothing_copied_after_drawing_withdrawn_inside_question"],
       "S-11": [T_ISO + "test_s11_mixed_preset_not_applied_to_form_reloaded_for_another_project"],
       "S-12": [T_ISO + "test_s12_assistant_open_target_no_log_or_navigation_for_another_project"],
       "S-13": [T_ISO + "test_s13_studio_versions_completion_after_switch_draws_nothing",
                T_ISO + "test_s13_studio_versions_completion_positive_control_draws_once"]}
T_ISO01 = [T_ISO + "test_b3_iso_01_code_window_saves_nothing_after_project_switch"]
K_ISO01 = ["B3.iso01.positive_saves", "B3.iso01.switch_refused"]
T_AUD05 = [f"tests/test_b3_evid.py::{f}" for f in (
    "test_beta2_aud_05_b3_current_run_reconciles_every_parent",
    "test_beta2_aud_05_b3_inconsistent_current_evidence_is_rejected",
    "test_beta2_aud_05_b3_historical_non_verbose_archive_is_unverifiable_not_counted",
    "test_beta2_aud_05_b3_historical_mode_cannot_be_borrowed",
    "test_beta2_aud_05_b3_beta2_verbose_runs_total_verified_per_parent_unverifiable",
    "test_beta2_aud_05_b3_real_pytest_run_with_the_record_plugin",
    "test_beta2_aud_05_b3_configured_runner_records_and_reconciles_subtests")]
T_AUD2303 = ["tests/test_b3_evid.py::test_aud23_03_inputs_are_the_reviewer_bytes_and_beta2_rerun_is_11_of_11",
             "tests/test_b3_evid.py::test_aud23_03_original_probe_passes_on_the_working_tree"]
T_JUNIT = ["tests/test_b3_evid.py::test_b3_evid_beta2_sanitized_junit_reconciles_with_the_published_suite_evidence",
           "tests/test_b3_evid.py::test_b3_evid_sanitize_junit_tool_controls"]
T_RRR = ["tests/test_b3_d03.py::test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios[ratio1e+06-centred]",
         "tests/test_b3_d03.py::test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios[ratio1e+06-offset50sd]"]
T_KIT = ["tests/test_b3_kit.py"]
T_DOCS = ["tests/test_b3_docs.py"]

# ---- defect register -----------------------------------------------------------------------------------------------------
B3_FIELDS = ["beta3_category", "beta3_rationale", "beta3_red_evidence", "beta3_green_evidence",
             "beta3_final_suite_outcomes", "beta3_kit_checks"]


def J(xs) -> str:
    return " ; ".join(xs)


CARRIED_UPDATES = {  # id: (new status or None, beta3 category, rationale, tests, kit ids, red, green)
    "B2-STAT-D03": (FIX, FPV, "Request decision 2: multinomial fitting rule 2 (analysis/multinom_rule.py): nnet's "
                    "estimate is the start of Newton-Raphson on the exact log-likelihood (equilibrated information, "
                    "step halving, at most 50 steps); converged only when the Newton decrement <= 1e-6 (every reported "
                    "estimate within 1e-6 SE of the maximum), otherwise flagged [multinom.fit.not_at_mle] and never "
                    "shown as converged. Ordinary fit, Model Comparison, Discovery rows and reduced models, AMD "
                    "validation refits and generated code; covariance from the equilibrated Hessian; own Type II tests "
                    "(car::Anova definition, reduced models by rule 2). Discovery FIT_RULES 5, family-scoped "
                    "(multinomial only); rules-4 multinomial searches stay history (not continued, never reused, "
                    "replayed under rule 1). Compared with an independent tightly converged, scaled Newton MLE over "
                    "scale ratios 1..1e8 (worst 1.8e-10 SE vs 0.47..6.2 SE under rule 1); PF024 tolerances unchanged; "
                    "the strict xfail is now a genuine pass (same node id). Displayed Discovery example (rcode.py) "
                    "states it is didactic. Only oracle change: tests/test_pb_d10.py multinomial oracle now MLE-grade "
                    "(listed in WS_D03_NOTES). Separation: the beta.3 internal audit (BETA3-AUD-02, workstream FXA) "
                    "replaced the earlier scale-dependent heuristic; a separated fit is flagged multinom.fit.separation "
                    "and never shown as converged.", T_D03, K_D03,
                    SCR.format("d03") + "red_beta2.out (22 failed, 4 passed)",
                    "tests/test_b2_stat_multinom.py + tests/test_b3_d03.py: 26 passed; kit B3.d03.* 8/8 from source"),
    "B2-VAL-O01": (FIX, FPV, "Request decision 4: a fit-budget stop inside a bootstrap draw's selection is a committed "
                   "budget draw and the run PARTIAL (beta.2: FAILED with a roster finding and lower-bound counters). "
                   "Roster 'selected' flag (sx_val_boot), verify_boot_roster accepts an interrupted selection only for "
                   "a budget draw whose chunk refused >= 1 fit (fail-closed otherwise; a genuine error still FAILED), "
                   "verify_accounting checks ledger status and exact counters, the replay embeds the recorded counters "
                   "with two new 'fit budget:' checks. Committed draws kept, counters exact, no fitted / selected claim "
                   "for the budget draw; cancellation still CANCELLED; historical records unchanged. Not reachable from "
                   "the Validation tab (a budget below the conservative bound is refused before the run): covered by "
                   "source tests and kit B3.val.* (manual_acceptance §4.5).", T_VAL, K_VAL,
                   SCR.format("val") + "red_beta2.out (18 of 23 new tests fail; the 5 passing are preservation "
                   "controls)", SCR.format("val") + "FINAL_GREEN_b3_val.out (27 passed)"),
    "BETA2-AUD-05": (FIX, FPV, "Request decision 5. Residual reclassified P4 (was P3 in the beta.2 register and "
                     "WS_FIX_NOTES; P4 in EVIDENCE.md and the beta.2 release notes): historical non-verbose subtest "
                     "counts are recorded UNVERIFIABLE (archive identity by a closed content-digest list "
                     "HISTORICAL_ARCHIVES; no invented count, no log rewritten). Current runs: per-parent record "
                     "(tools/ata_configured/sx_subtest_record.py, sx-subtest-record/1, subtests.json) reconciled "
                     "against the JUnit header, the summary and the testcases; inconsistent evidence REJECTED with a "
                     "named reason.", T_AUD05, [], SCR.format("evid") + "red_beta2_test_b3_evid.out (18 failed, 4 "
                     "passed = regression guards)", SCR.format("evid") + "green2.out (22 passed)"),
    "AUD23-03": (None, FPV, "Beta.3: the reviewer's original controls supplied with the request are kept unmodified "
                 "(docs/v1.4.0-beta.3/evidence_inputs/aud23_03/, SHA-256); tools/run_aud23_03.py substitutes only the "
                 "archive hash and root prefix (self-check reproduces the reviewer's beta.2 probe byte for byte); "
                 "beta.2 source zip 11/11 PASS. Rerun on the final beta.3 source zip: " + AUD23_03_RERUN + ".",
                 T_AUD2303, [], "", SCR.format("evid") + "aud23_03_beta2.out (11/11 PASS)"),
}
for _s in ("S-08", "S-11", "S-12", "S-13"):
    CARRIED_UPDATES[f"B2-SYS-{_s}"] = (
        None, FPV, f"Request decision 6: the beta.2 code-review-only fix {_s} now has a deterministic GUI regression "
        "control (real MainWindow, real modal exec, real background import held by ImportGate; positive control in "
        "the same flow). Red on beta.1 (c311f9b), green on beta.2 and beta.3. No code change. Not in the frozen kit "
        "(WS_KIT_NOTES: source-suite coverage).", T_S[_s], [],
        SCR.format("iso") + "out\\s_red_beta1.out (S-tests: 6 failed, 1 passed = S-13 positive control)",
        SCR.format("iso") + "out\\s_green_beta2.out (7 passed); b3/iso 10 passed")
_AUD2305 = AUD23_05_STATUS if AUD23_05_STATUS != PENDING else None
CARRIED_UPDATES["AUD23-05"] = (
    _AUD2305, KOPEN if _AUD2305 in (None, OPEN) else (FPV if _AUD2305 == FIX else "closed"),
    "Beta.3 evidence item: matched LOADED runs of beta.1 vs beta.2 were done at beta.2 (not acceptance evidence); the "
    "matched idle-machine A4 and cancellation benchmark of the pinned baseline vs the final candidate (and the "
    "+40.8 % cancellation-median flag) is the integrator's: outcome " + IDLE_BENCH_OUTCOME + "; register status "
    + AUD23_05_STATUS + " (integrator parameter AUD23_05_STATUS).", [], [], "", "")

NEW_DEFECTS = [
    B2.D("B3-ISO-01", "P3", "View Code window (gui/pages/eda.py CodeDialog, opened by every page's View Code) saved "
         "the previous project's script, manifest and README - and, after the include-data question asked after the "
         "switch, its data columns - when a background import opened another project while the modal window or its "
         "folder / file dialog was open (same class as ISO-33 / S-14; privacy-adjacent). Found by the beta.3 re-scan.",
         "CodeDialog binds the opening page's AppState context (_owner_state); _withdrawn() re-checks it before the "
         "save, after the folder / file dialog and after the include-data question; after a switch nothing is "
         "written and WITHDRAWN_CODE_NOTE is shown. Copy unchanged; a window opened without a project is not bound; "
         "same-project data changes allowed (bundles resolved by data SHA).", J(T_ISO01), FPV,
         "Real Welch fit, real CodeDialog.exec(), real background import held and released (window open / inside "
         "the folder dialog / inside the .R dialog); positive controls write analysis.R and analysis_data.csv.",
         red=SCR.format("iso") + "out\\full_beta2.out (3/3 failed); out\\full_beta1.out (3/3 failed)",
         green="tests/test_b3_iso.py 10 passed; kit B3.iso01.* from source", impact="LOW-MEDIUM (re-scan)",
         origin="beta.3 workstream ISO re-scan (CONTEXT_AUDIT_ADDENDUM.csv ADD-05)", source=DIR,
         notes=N.format("ISO")),
    B2.D("B3-D03-RRR", "P3 (provisional)", "analysis/interpret.py brief(): a non-finite relative risk ratio (exp(B) "
         "overflow for the per-unit coefficient of a tiny-scale predictor) raised TypeError, so the multinomial "
         "result was lost (reproduced on beta.2 at scale ratio 1e6). Pre-existing; found by the D03 tests.",
         "The RRR branch states 'exp(B) (not representable)' instead of formatting a non-finite value.", J(T_RRR), FPV,
         "Exercised through run_analysis by the ratio 1e6 rows of the D03 scale-ratio test (crash on beta.2); no "
         "separate unit test of the sentence (coverage remark).",
         red=SCR.format("d03") + "red_beta2.out (ratio 1e6: crash in interpret.brief)",
         green="tests/test_b3_d03.py ratio1e+06 rows passed", origin="beta.3 workstream D03", source=DIR,
         notes=N.format("D03")),
]


README_MARKERS = ("Current version: 1.4.0, candidate beta.3", "New in 1.4.0-beta.3", "subtest accounting",
                  "sanitized beta.2 JUnit", "AUD23-03")
# The v1.4.0 final README replaces the beta.3 current-version line (beta.3 is then history; its "New in 1.4.0-beta.3"
# entry and the other markers stay). The beta.3 record keeps reading "done" for that successor README.
SUCCESSOR_README = "**Current version: 1.4.0**"   # the state-neutral v1.4.0 README (FAUD-08, F140-QUAL-03)
# v1.5.0 (decision INT-150-13): a later stable README that keeps the beta.3 history entry and markers is read the same way.
SUCCESSOR_READMES = (SUCCESSOR_README, "**Current version: 1.5.0**", "**Current version: 1.5.1**",
                     "**Current version: 1.6.0**", "**Current version: 1.6.1**",
                     "**Current version: 1.6.2**",
                     "**Current version: 1.6.3**",
                     "**Current version: 1.7.0**",
                     "**Current version: 1.7.1**",
                     "**Current version: 1.8.0**",
                     "**Current version: 1.8.1**")   # v1.5.1: INT-151-12; v1.6.0 to v1.8.1 successors
SCAN_COMMIT = "c87f3f9"     # STALE_PLACEHOLDER_REVIEW.csv line numbers refer to this tree (beta.3 base)


def readme_state() -> str:
    """BETA3-AUD-05 / RA-13: derived from README.md itself, HTML comments removed (a marker inside a comment is not
    shown); README_STATUS "done" is the integrator's confirmation and never overrides a missing marker."""
    text = re.sub(r"<!--.*?-->", "", (DOCS.parent / "README.md").read_text(encoding="utf-8"), flags=re.S)
    lacks = [m for m in README_MARKERS if m not in text
             and not (m == README_MARKERS[0] and any(x in text for x in SUCCESSOR_READMES))]
    if "Current version: 1.4.0, candidate beta.2" in text:
        lacks.append("(still names candidate beta.2)")
    if lacks:
        return "PENDING (README.md lacks: " + "; ".join(lacks) + ")"
    return "done" if README_STATUS == "done" else "done (derived from README.md)"


ERRATA = {   # carried rows whose historical fields cite something that does not exist (fields stay byte for byte)
    "W1-AUD-11": "Erratum (beta.3 internal audit BETA3-AUD-08): disposition_source cites "
                 "docs/v1.4.0-alpha.3/evidence/full_suite_fc01c93_summary.txt; the file is "
                 "docs/v1.4.0-alpha.3/evidence/superseded_fc01c93/full_suite_fc01c93_summary.txt.",
    "A7-D02": "Erratum (beta.3 internal audit BETA3-AUD-08): regression_tests cites "
              "tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power; the test is "
              "tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power_only.",
}
AUD_REPORT = "beta.3 internal audit (E:\\sx_b3_work\\aud\\BETA3_INTERNAL_AUDIT_REPORT.md, commit ad0010f)"
T_FXB = "tests/test_b3_fxb.py"
T_FXB_ISO = "tests/test_b3_iso.py"
T = "tests/test_b3_fxa.py"
FXA = ("Owned by workstream FXA (b3/fxa); OPEN in this register until the integrator merges the correction and sets "
       "its status.")
# (id, severity, summary, correction, tests, category, rationale, status)
B3_AUDIT = [
    ("BETA3-AUD-01", "P3", "Model Comparison with two observed outcome categories: every multinomial fit flagged "
     "'not converged' with a misleading reason (multinom_rule.py sx_mn_polish K = 2).", "multinom_rule.py: sx_mn_polish handles K = 2 (nnet's single weight row); checked against glm(binomial), statsmodels Logit and the numpy reference.", f"{T}::test_beta3_aud_01_*", FPV, "See WS_FXA_NOTES.md.", FIX),
    ("BETA3-AUD-02", "P3", "Complete / quasi separation reported converged = TRUE; the module docstring and the "
     "release-notes summary say such fits are flagged.", "multinom_rule.py: exact Konis LP separation check (lpSolveAPI, already shipped) when the fit is not stationary or the information collapses; separated fits get converged = FALSE and multinom.fit.separation; docstring, C42 limitation and release notes corrected.", f"{T}::test_beta3_aud_02_*", FPV, "See WS_FXA_NOTES.md. The detector is part of rule 2; owner confirmation requested in the release notes (not a waiver).", FIX),
    ("BETA3-AUD-03", "P3", "A current configured ATA run's per-parent subtest split was not verified (the runner passed "
     "no declaration): all 15 subtests under one parent, or 11 / 4 swapped, reconciled.",
     "tools/ata_configured/subtest_declaration.py derives the expected split from the tested tree's source; "
     "run_configured_suite.bat passes --subtests ... --require-subtest-declaration; the reconciler matches parents by "
     "full path and compares the split per parent (named reason).",
     f"{T_FXB}::test_beta3_aud_03_*", FPV, "See WS_FXB_NOTES.md.", FIX),
    ("BETA3-AUD-04", "P3", "Crosswalk rows read 'executed and passed at PENDING' and all 211 rows were COVERED while "
     "the final commit, suite and kit were PENDING.", "make_registers.py: PENDING_FINAL_EVIDENCE until the evidence is "
     "imported; adapter ids checked against the ATA node list; nothing checkable = PENDING.",
     "tests/test_b3_docs.py::test_b3_docs_no_row_is_covered_before_its_final_evidence", FPV, "See WS_FXB_NOTES.md.",
     FIX),
    ("BETA3-AUD-05", "P3", "Register rows stale or ahead of the evidence (B3-DOC-README, B3-REQ-E2 / E4 / E5); no row for "
     "'no material open P0-P2, no unapproved P3, no mandatory coverage gaps'.", "README state derived from README.md; "
     "E2 / E5 OPEN until the final evidence / candidate exist; derived gate row B3-REQ-G1; scan commit recorded.",
     "tests/test_b3_docs.py::test_b3_docs_gate_row_is_derived_from_the_registers", FPV, "See WS_FXB_NOTES.md.", FIX),
    ("BETA3-AUD-06", "P3", "Wald p, CI and the new Type II p not checked by the kit; Type II p asserted by no source "
     "test.", "cases_b3.py: Wald z / p / CI, model LR and Type II LR / df / p against scipy; tests/test_b3_d03.py asserts them; mutation evidence.", "tests/test_b3_d03.py; tests/test_b3_kit.py", FPV, "See WS_FXA_NOTES.md.", FIX),
    ("BETA3-AUD-07", "P3", "Two of the five B3-ISO-01 guards (eda.py: before the .R file dialog, after the include-data "
     "question) never fired in any test or kit route.", "Two GUI routes that reach exactly those guards (real widgets, "
     "real background import); mutation evidence.", f"{T_FXB_ISO}::test_beta3_aud_07_*", FPV, "See WS_FXB_NOTES.md.",
     FIX),
    ("BETA3-AUD-08", "P3", "test_b3_docs.py enforced 'COVERED only with named evidence' for 4 rows only.", "The guard "
     "checks every cited test node, adapter node, kit id and path of all eight CSVs; erratum for the carried alpha.3 "
     "path (W1-AUD-11).", "tests/test_b3_docs.py::test_b3_docs_every_cited_id_exists", FPV, "See WS_FXB_NOTES.md.",
     FIX),
    ("BETA3-AUD-09", "P4", "The S-13 tests passed with the is_current(ctx) half of the studio.py guard removed.",
     "A variant holds the page generation fixed across a real switch; mutation evidence.",
     f"{T_FXB_ISO}::test_beta3_aud_09_*", FPV, "See WS_FXB_NOTES.md.", FIX),
    ("BETA3-AUD-10", "P4", "verify_record accepted denied > 0 with used < cap; verify_boot_roster accepted NaN / "
     "negative denied.", "partition.py: a refused fit requires the cap (and the chunk's remaining budget) used up; a "
     "budget-stopped part needs the counters; denied must be an exact positive count.",
     f"{T_FXB}::test_beta3_aud_10_*", FPV, "A fully consistent relabelling stays the replay's to detect (disclosed).",
     FIX),
    ("BETA3-AUD-11", "P4", "Reconciler / plugin / sanitizer / runner gaps (status name for verbose archives, zero-test "
     "XML accounted, valid runs refused, bare user name left, SHA256SUMS incomplete, runner hygiene).", "See "
     "WS_FXB_NOTES.md.", f"{T_FXB}::test_beta3_aud_11_*", FPV, "See WS_FXB_NOTES.md.", FIX),
    ("BETA3-AUD-12", "P4", "Minor kit oracle weaknesses (family list, forged-claim fact, all-not-applicable replay).",
     "cases_b3.py: all engine families named; forged-claim fact needs the exact error; replay checks need every check PASS with stated exceptions and a minimum PASS count.", "tests/test_b3_kit.py", FPV, "See WS_FXA_NOTES.md.", FIX),
    ("BETA3-AUD-13", "P4", "Stale statements (README AUD23-03 rerun, adapter README / launcher README name beta.2, "
     "kit README oracle-R kind, register severity of BETA2-AUD-05, registry car package).", "See WS_FXB_NOTES.md "
     "(items outside this workstream's files are listed there).", "", NOCHG, "See WS_FXB_NOTES.md.", FIX),
]


REAUDIT_REPORT = "beta.3 re-audit (E:\\sx_b3_work\\aud2\\BETA3_REAUDIT_REPORT.md, commit f5d1337)"
TD = "tests/test_b3_docs.py"
TX = "tests/test_b3_fxd.py"
# (id, severity, summary, correction, tests, workstream notes). Rows of the re-audit findings owned by other workstreams
# (RA-01, -02, -07, -14 outside this generator, -15) are added by the integrator with their notes.
TC = "tests/test_b3_fxc.py"
B3_REAUDIT = [
    ("BETA3-RA-01", "P3", "The separation LP accepted solver noise (max(Zc) 1.9e-7, |c| ~5e-8) as a direction: a "
     "legitimate fit at the MLE was flagged multinom.fit.separation (2 of 75 extreme sets).", "multinom_rule.py: "
     "'separated' needs a point on the box (max|c| >= 1 - 1e-6) whose certificate re-checks in double precision; "
     "'not separated' needs the optimum at the origin; anything else is inconclusive. Re-auditor's 2,578 sets: 0 "
     "disagreements with the independent oracle.", f"{TC}::test_beta3_ra_01_*", "FXC"),
    ("BETA3-RA-02", "P4", "lpSolve 'infeasible' on legitimate near-separated sets showed a fit at the MLE as not "
     "converged ('the separation check failed').", "Retries with other solver settings; if still inconclusive a "
     "stationary full-rank fit converges only when an information bound proves the maximum exists, otherwise "
     "not_at_mle with the reason.", f"{TC}::test_beta3_ra_02_*", "FXC"),
    ("BETA3-RA-07", "P4", "lpSolveAPI (used by rule 2) was not in the recorded package list; car was recorded though "
     "unused.", "Multinomial package lists nnet + lpSolveAPI (builders, comparison, registry C42); Discovery fit "
     "identity depends on lpSolveAPI for the multinomial family only (FAMILY_PACKAGES). Historical records unchanged.",
     f"{TC}::test_beta3_ra_07_*", "FXC"),
    ("BETA3-RA-14", "P4", "Stale separation statements (registry C42 said 'refused' and 'flagged'; 'exact' check; "
     "register texts).", "Registry C42 limitations, docstrings, release notes and register texts state the verified "
     "certificate and the not_at_mle outcome.", f"{TC}::test_beta3_ra_14_*", "FXC"),
    ("BETA3-RA-15", "P4", "The eda.py _save start guard and the generation half of the studio.py S-13 guard could be "
     "removed with all test_b3_iso tests passing.", "Two real-widget tests; mutation evidence (each removal fails "
     "exactly its test).", "tests/test_b3_iso.py::test_beta3_ra_15_*", "FXC"),
    ("BETA3-RA-03", "P3", "After an import, skipped or xfailed evidence read 'executed and passed' and the row became "
     "COVERED (one pooled counter; one pass anywhere sufficed).", "make_registers.py Evidence.problems: every cited "
     "tests/ pattern needs a PASSED node and every matched node PASSED (a skip only when declared with its exact reason, "
     "DECLARED_SKIPS); xfailed never counts.", f"{TX}::test_beta3_ra_03_*", "FXD"),
    ("BETA3-RA-04", "P3", "Carried kit checks (kit_checks / b2_kit_checks) were never re-checked against the beta.3 kit "
     "run: with all 307 non-B3 checks failing 192 rows stayed COVERED.", "Every carried kit cell pattern is re-evaluated "
     "on the imported kit results (count as cited, all PASS).", f"{TX}::test_beta3_ra_04_*", "FXD"),
    ("BETA3-RA-05", "P3", "A fully passing import left the 21 ATA-only rows PARTIAL (no import path for the configured "
     "ATA run).", "--import-ata <run folder>: recon.json ACCOUNTED / qualifying, nodes.csv equal to the reconciled run, "
     "published files copied to final_evidence/ata/ and bound by the import record; the source check runs only for "
     "cited tests/ patterns.", f"{TX}::test_beta3_ra_05_*", "FXD"),
    ("BETA3-RA-06", "P3", "The gate row B3-REQ-G1 excluded G25 / G27 ('rows not COVERED: 0' while both PENDING).",
     "gate_state counts every crosswalk row; G25 / G27 only COVERED or ACCEPTED_DECISION pass.",
     f"{TX}::test_beta3_ra_06_*", "FXD"),
    ("BETA3-RA-08", "P4", "The subtest declaration deriver guessed on control flow, inheritance, helpers, aliases and "
     "parametrize (wrong counts at exit 0); BOM / syntax error gave a traceback.", "subtest_declaration.py refuses every "
     "shape it cannot count exactly (named file:line); derives the subtest ids.", f"{TX}::test_beta3_ra_08_*", "FXD"),
    ("BETA3-RA-09", "P4", "node_id() took the first test_ path part as the module (a test_ folder broke a valid run).",
     "The module is resolved against the collection list.", f"{TX}::test_beta3_ra_09_*", "FXD"),
    ("BETA3-RA-10", "P4", "sanitize_junit.py: silent leaks (escape sequences, glued text, %XX, 8.3 ~NN, non-ASCII case, "
     "a space) and over-replacement of short user names; ParseError after writing.", "Bounded replacement (word "
     "boundaries after escapes / %XX), names shorter than 5 refused, a fail-closed residual scan (case-insensitive, "
     "escapes decoded, separators ignored); nothing is written unless every file passes.",
     f"{TX}::test_beta3_ra_10_*", "FXD"),
    ("BETA3-RA-11", "P4", "A stale nodes.csv survived a rejected rerun; a missing declaration file gave a traceback.",
     "run_configured_suite.bat deletes nodes.csv / recon.txt first; the reconciler names a missing declaration.",
     f"{TX}::test_beta3_ra_11_*", "FXD"),
    ("BETA3-RA-12", "P4", "Subtest ids were not verified (invented or exchanged ids reconciled); expectedFailure / "
     "skipTest-in-subtest shapes rejected with contradictory reasons.", "The declaration carries the derived ids; the "
     "reconciler compares them per parent; the unmodelled shapes are refused by the deriver and named once by the "
     "reconciler.", f"{TX}::test_beta3_ra_12_*", "FXD"),
    ("BETA3-RA-13", "P4", "Register guards: exact-match gate parsing, a partial import gave 180 COVERED, FINAL_COMMIT "
     "'TBD' gave E5 PRESERVED, test_b3_docs trusted hand-set COVERED rows and generator errata, README markers in an "
     "HTML comment read done.", "Complete-evidence rule with an import record; fail-closed gate; 40-hex commit; README "
     "comments stripped; test_b3_docs recomputes COVERED and the gate from the imported evidence and reads errata from "
     "the CSV.", f"{TD} ; {TX}::test_beta3_ra_13_*", "FXD"),
]


REAUDIT2_REPORT = "beta.3 second re-audit (E:\\sx_b3_work\\aud3\\BETA3_REAUDIT2_REPORT.md, commit fef4274)"
TF, TFE = "tests/test_b3_fxf.py", "tests/test_b3_fxf_evid.py"
# Second re-audit findings of this generator / the EVID tools (workstream FXF). RB-01, -05, -06 (product) are added by
# the integrator with their workstream's notes.
TE = "tests/test_b3_fxe.py"
B3_REAUDIT2 = [
    ("BETA3-RB-01", "P3", "A quasi-separated fit with a nearly aliased predictor pair was reported converged (max|coef| "
     "4e14) in Model Comparison and Discovery: an LP retry's 'origin' answer was accepted after an earlier attempt had "
     "returned a box point.", "multinom_rule.py sx_mn_separated: after any box point the check is only 'separated' "
     "(verified certificate) or inconclusive; guard: information collapsed to rounding (flatness <= 1e-15) is never "
     "converged. Auditors' sweeps: no separated set reported converged.", f"{TE}::test_beta3_rb_01_*", "FXE"),
    ("BETA3-RB-06", "P4", "Portable bundles of multinomial results declared only nnet (lpSolveAPI not checked).",
     "export/exporters.py FAMILY_PACKAGES multinomial = nnet + lpSolveAPI (new exports only).",
     f"{TE}::test_beta3_rb_06_*", "FXE"),
    ("BETA3-RB-02", "P3", "A suite import with missing nodes (1 of 27 wildcard matches, every second node) gave COVERED "
     "rows and COMPLETE: completeness was one node per test file.", "--import-junit takes the collect-only list of "
     "FINAL_COMMIT; the imported node set must equal it exactly (a collected node without a result is 'missing', a "
     "result of no collected node 'not_collected'; either makes the suite INCOMPLETE, no row COVERED).",
     f"{TF}::test_beta3_rb_02_*", "FXF"),
    ("BETA3-RB-03", "P3", "The gate B3-REQ-G1 was met with 57 failed suite nodes and the kit 'Overall FAIL 296/330'.",
     "gate_state also needs Evidence.gate_problems() empty: complete evidence, every suite node passed or a declared "
     "skip, kit summary Overall PASS with every contract check PASS, ATA run ACCOUNTED and qualifying with no failure.",
     f"{TF}::test_beta3_rb_03_* ; {TD}", "FXF"),
    ("BETA3-RB-04", "P3", "After the integrator procedure test_b3_fxd.py gave 5 errors (its fixture required the "
     "constants to read PENDING).", "The test fixtures inject their constants after the constants block (independent "
     "of the live values); demonstrated on a tree after the full synthetic procedure.", f"{TF}::test_beta3_rb_04_*",
     "FXF"),
    ("BETA3-RB-07", "P4", "Register hardening: empty / 'TBD' approval met the gate; a '+ local changes' kit build was "
     "accepted; a privacy-refused suite import left its file; only recon.json was re-hashed; failure-then-skipped read "
     "skipped; malformed XML gave a traceback; call failure + teardown error could not be imported; procedure gaps.",
     "approved() for ACCEPTED_DECISION; exact clean build string; privacy scan before writing; every ATA file "
     "re-hashed; worst-outcome rule and merged double testcase; named refusals; procedure in WS_FXF_NOTES.md.",
     f"{TF}::test_beta3_rb_07_*", "FXF"),
    ("BETA3-RB-08", "P4", "sanitize_junit.py: KeyError traceback on malformed XML, 8.3 over-replacement, stale output "
     "files after a refused run, exotic leaks (NFD, doubly escaped / URL-encoded), host name replaced inside words.",
     "Named refusals, bounded replacement, fail-closed residual scan; see WS_FXF_NOTES.md.", f"{TFE}::test_beta3_rb_08_*",
     "FXF"),
    ("BETA3-RB-09", "P4", "Nested subTest ids derived in the wrong order (honest run refused); other wrong-id shapes at "
     "exit 0; contradictory reconciler count lines; ata_env.txt / run_mode.txt survived a refused run.",
     "See WS_FXF_NOTES.md.", f"{TFE}::test_beta3_rb_09_*", "FXF"),
]


def audit_rows() -> list[dict]:
    return [B2.D(i, sev, summ, corr, tests, cat, why, status=st, origin=AUD_REPORT, source=DIR,
                 notes=N.format("FXB")) for i, sev, summ, corr, tests, cat, why, st in B3_AUDIT] + [
        B2.D(i, sev, summ, corr, tests, FPV, f"See WS_{ws}_NOTES.md.", status=FIX, origin=REAUDIT_REPORT, source=DIR,
             notes=N.format(ws)) for i, sev, summ, corr, tests, ws in B3_REAUDIT] + [
        B2.D(i, sev, summ, corr, tests, FPV, f"See WS_{ws}_NOTES.md.", status=FIX, origin=REAUDIT2_REPORT, source=DIR,
             notes=N.format(ws)) for i, sev, summ, corr, tests, ws in B3_REAUDIT2] + [
        B2.D("BETA3-RB-05", "P4", "Overlaps of about 1e-9 SD or less are treated as separated ('no finite MLE') "
             "although an MLE exists; 1e-8 to 1e-7 SD may end not_at_mle (numerical resolution limit of the LP "
             "certificate; the independent oracle cannot resolve that scale either).", "Documented: C42 limitation and "
             "release notes known limitations; no code change (loosening the tolerances only moves the band).",
             "tests/test_b3_fxe.py", KOPEN, "Owner acknowledgement requested (P4).", status=OPEN,
             origin=REAUDIT2_REPORT, source=DIR, notes=N.format("FXE"))]


def placeholder_rows() -> list[dict]:
    """One row per stale / superseded / inconsistent placeholder of STALE_PLACEHOLDER_REVIEW.csv (historical documents
    are never edited: the erratum is this record), plus one row for the integrator-owned README references."""
    out, readme = [], []
    for r in read(HERE / "STALE_PLACEHOLDER_REVIEW.csv"):
        v = r["verdict"]
        if v.startswith("not stale"):
            continue
        if v == "INTEGRATOR":
            if r["line"] != "0":
                readme.append(f"README.md:{r['line']}")
            continue
        fixed = "FIXED" in v
        info = v.startswith("unresolved")
        out.append(B2.D(f"B3-DOC-{len(out) + 1:02d}", "P4 (docs)",
                        f"{r['file']}:{r['line']} (line at {SCAN_COMMIT}): {r['text'][:200]}",
                        r["action"], "", NOCHG if info else FPV,
                        f"{v}; " + ("live file corrected in beta.3" if fixed else "information only (frozen folder)"
                                    if info else "erratum recorded here; the historical document stays unchanged"),
                        status=CLOSED if info else FIX, origin="beta.3 workstream EVID (STALE_PLACEHOLDER_REVIEW.csv)",
                        source=DIR, notes=N.format("EVID")))
    done = readme_state().startswith("done")
    out.append(B2.D("B3-DOC-README", "P4 (docs)", f"At {SCAN_COMMIT} README.md named candidate beta.2 ("
                    + ", ".join(readme) + ") and lacked the beta.3 items (per-parent subtest accounting, sanitized "
                    "beta.2 JUnit, AUD23-03 rerun); its 'Since 1.4.0-beta.2' limitation called B2-STAT-D03 an open "
                    "owner decision.",
                    "README.md is integrator-owned: candidate label, links and 'New in beta.3' (state: "
                    + readme_state() + ").", "", FPV if done else KOPEN, "",
                    status=FIX if done else OPEN, origin="beta.3 workstream EVID "
                    "(STALE_PLACEHOLDER_REVIEW.csv INTEGRATOR rows)", source=DIR, notes=N.format("EVID")))
    return out


def build_defects(ev: Evidence) -> tuple[list[dict], list[str], int]:
    rows = read(B2DIR / "defect_register_v1.4.0-beta.2.csv")
    fields = list(rows[0].keys()) + B3_FIELDS
    n_old = len(rows)
    for r in rows:
        if r["id"] in CARRIED_UPDATES:
            st, cat, why, tests, kit, red, green = CARRIED_UPDATES[r["id"]]
            if st:
                r["status"] = st
            r.update(beta3_category=cat, beta3_rationale="Updated in beta.3. " + why, beta3_red_evidence=red,
                     beta3_green_evidence=green, beta3_final_suite_outcomes=ev.describe(tests),
                     beta3_kit_checks=ev.kit_status(kit))
        elif r["id"] in ERRATA:
            r.update(beta3_category=r["beta2_category"], beta3_rationale="Carried from beta.2 unchanged. "
                     + ERRATA[r["id"]], beta3_red_evidence="", beta3_green_evidence="", beta3_final_suite_outcomes="",
                     beta3_kit_checks="")
        else:
            r.update(beta3_category=r["beta2_category"], beta3_rationale="Carried from beta.2 unchanged.",
                     beta3_red_evidence="", beta3_green_evidence="", beta3_final_suite_outcomes="", beta3_kit_checks="")
    have = {r["id"] for r in rows}
    kit_of = {"B3-ISO-01": K_ISO01}
    for t in NEW_DEFECTS + placeholder_rows() + audit_rows():
        assert t["id"] not in have, t["id"]
        have.add(t["id"])
        cat, why = t.pop("beta2_category"), t.pop("beta2_rationale")
        for k in fields:
            t.setdefault(k, "")
        t.update(beta3_category=cat, beta3_rationale="New in beta.3. " + why, beta3_red_evidence=t["red_evidence"],
                 beta3_green_evidence=t["green_evidence"],
                 beta3_final_suite_outcomes=ev.describe(split(t["regression_tests"])),
                 beta3_kit_checks=ev.kit_status(kit_of.get(t["id"], [])))
        rows.append(t)
    return rows, fields, n_old


# ---- capability register -------------------------------------------------------------------------------------------------
CAP_NOTE = {
    "C-08": "beta.3: OD-B2-01 confirmed by the owner (request decision 1): category-specific multinomial bootstrap "
            "coefficient summaries stay UNAVAILABLE, no new estimand, G21 outside v1.4. B2-VAL-O01: a fit-budget stop "
            "inside a bootstrap draw is PARTIAL with exact counters and replay checks; validation refits of "
            "multinomial searches use fitting rule 2 (B2-STAT-D03).",
    "amd.validation.estimand.multinomial_coefficients": "beta.3: scope confirmed by the owner (OD-B2-01, request "
            "decision 1); unchanged.",
    "TYPED-ASSOC": "beta.3: superseded for C23 - the adjusted standardized Pearson residuals are now reported (C23-ADJRES, "
                   "typed schema 0.11); 'C23 standardized residuals not reported' above is the beta.2 state.",
    "ATA-0.9.0": "beta.3: adapter unchanged (0.9.0, ATA-CONTRACT-1.8.0); the configured runner records subtests per "
                 "parent (ATA-SUBTEST-RECORD). Final configured qualification run: " + ATA_RESULT + ".",
    "KIT-B2": "beta.3: unchanged inside SX-ACC-1.4.0b3-1 (KIT-B3).",
}
CAP_NEW = [
    ("C23-ADJRES", "C23 adjusted standardized Pearson residuals (table 'Adjusted standardized residuals (Pearson)')",
     "IMPLEMENTED", "analysis/builders.py _assoc_table (ADJ_RESID_TABLE, ADJ_RESID_R); core/typed_adapters.py "
     "_adjusted_residuals; analysis/reporting.py adjusted_residual_lines", J(T_C23),
     "chisq.test(correct = FALSE)$stdres, checked at every run against the closed form (rel 1e-10); labelled as "
     "distinct from the ordinary Pearson residuals (not shown); identical under Yates / Fisher / Monte Carlo; undefined "
     "cells missing with a stated reason; historical results 'not recorded' (never recomputed). Kit " + J(K_C23) + "."),
    ("TYPED-SCHEMA-0.11", "Typed record schema 0.11-provisional (adds descriptives.adjusted_residuals to assoc_table)",
     "IMPLEMENTED (versioned; explicit 0.10 reader)", "core/typed_result.py TYPED_SCHEMA, SCHEMA_010, _as_schema_010; "
     "tests/fixtures/a3/layout_fingerprints.json; tests/fixtures/a3/r78eeac9/",
     "tests/test_b3_c23.py::test_c23_schema_011_changes_only_the_assoc_table_layout ; "
     "tests/test_alpha3_audit16.py ; tests/test_alpha3_audit18.py",
     "Only assoc_table layouts changed; 0.10 records read unchanged; a 0.10 record claiming residuals refused."),
    ("MULTINOM-FIT-RULE-2", "Multinomial fitting rule 2 (Newton-Raphson to the MLE, stationarity check; flag "
     "multinom.fit.not_at_mle); Discovery FIT_RULES 5 (family-scoped)", "IMPLEMENTED",
     "analysis/multinom_rule.py; analysis/builders.py; analysis/comparison.py; discovery/rcode.py; discovery/engine.py; "
     "discovery/validate.py; export/audit.py; core/registry.py (C42 engine / limitation)", J(T_D03),
     "Converged = Newton decrement <= 1e-6 and no separation (multinom.fit.separation, BETA3-AUD-02); otherwise "
     "flagged and never converged; rule-1 history replayable "
     "(sx_disc_mn_rule 1, fit-rules-4). Kit " + J(K_D03) + "."),
    ("multinom.fit.not_at_mle", "Flag: multinomial fit not at the maximum likelihood (Newton decrement > 1e-6)",
     "WARNING (capability identifier; never converged)", "analysis/multinom_rule.py; core/registry.py C42 limitations",
     "tests/test_b3_d03.py::test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged",
     "Status warning, converged FALSE in the table, stored diagnostics and typed record. Kit B3.d03.not_at_mle_flagged."),
    ("multinom.fit.separation", "Flag: complete or quasi-complete separation in a multinomial fit (exact Konis LP on "
     "the expanded rows; the maximum likelihood does not exist)", "WARNING (capability identifier; never converged)",
     "analysis/multinom_rule.py; analysis/builders.py; core/registry.py C42 limitations",
     "tests/test_b3_fxa.py::test_beta3_aud_02_separation_is_flagged_and_agrees_with_an_independent_lp",
     "Status warning, converged FALSE; zero false flags on the D03 sweep and PF024 "
     "(tests/test_b3_fxa.py::test_beta3_aud_02_no_false_flags_on_the_d03_sweep_and_pf024). Kit B3.d03.not_at_mle_flagged."),
    ("ATA-SUBTEST-RECORD", "Per-parent subtest accounting of the configured ATA suite (sx-subtest-record/1)",
     "IMPLEMENTED", "tools/ata_configured/sx_subtest_record.py; tools/ata_configured/run_configured_suite.bat; "
     "tools/ata_junit_reconcile.py (HISTORICAL_ARCHIVES, --subtest-record, --current)", J(T_AUD05),
     "Historical non-verbose archives UNVERIFIABLE (P4); current runs RECONCILED or REJECTED with a named reason."),
    ("KIT-B3", "Acceptance kit SX-ACC-1.4.0b3-1 (b2-1 checks unchanged + case B3, 23 checks)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_b3.py, b3_data.py", "tests/test_b3_kit.py",
     "Frozen portable run of the final build: " + KIT_RESULT + ". See WS_KIT_NOTES.md."),
    ("ISO-CODE-WINDOW", "View Code window saves bound to the opening project (B3-ISO-01)", "IMPLEMENTED",
     "gui/pages/eda.py CodeDialog._withdrawn, _owner_state, WITHDRAWN_CODE_NOTE", J(T_ISO01),
     "Refused visibly after a project switch; kit " + J(K_ISO01) + "."),
]


def build_capabilities() -> tuple[list[dict], list[str], int]:
    cap = read(B2DIR / "capability_register_v1.4.0-beta.2.csv")
    cf = list(cap[0].keys()) + ["beta3_note"]
    n_old = len(cap)
    for r in cap:
        r["beta3_note"] = CAP_NOTE.get(r["id"], "")
    have = {r["id"] for r in cap}
    for t in CAP_NEW:
        assert t[0] not in have, t[0]
        cap.append(dict(zip(cf, t + ("new in beta.3",))))
    return cap, cf, n_old


# ---- requirements traceability ---------------------------------------------------------------------------------------------
TRACE_B3 = ["beta3_disposition", "beta3_status_note", "beta3_final_suite_outcomes"]
TRACE_UPDATE = {  # id: (new status or None, beta.3 disposition, note, evidence patterns)
    "OD-B2-01": (DECIDED, "Owner-confirmed scope (request decision 1)", "Multinomial category-specific bootstrap "
                 "coefficient summaries remain explicitly UNAVAILABLE; supported metrics, selection stability, exact "
                 "historical records, disclosures and non-vacuous replay preserved; no new estimand; G21 outside v1.4. "
                 "Verified unchanged by tests/test_b2_val.py and the multinomial budget variant (WS_VAL_NOTES).",
                 ["tests/test_b2_val.py",
                  "tests/test_b3_val.py::test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay"]),
    "C23-SR": (FIX, "Implemented (request decision 3)", "Adjusted standardized Pearson residuals, labelled and "
               "distinguished from ordinary Pearson residuals; verified against fresh native R and the closed form; "
               "typed schema 0.11; historical records 'not recorded'. See C23-ADJRES.", T_C23),
    "45C-D06": (None, "Harness implemented; matched LOADED runs done (beta.2, not acceptance evidence); matched "
                "idle-machine run: " + IDLE_BENCH_OUTCOME, "Erratum of the beta.2 wording 'matched run pending' "
                "(STALE_PLACEHOLDER_REVIEW.csv): the LOADED matched sessions were run; the idle-machine A4 and "
                "cancellation benchmark (pinned baseline vs final candidate) is the open part (AUD23-05: "
                + AUD23_05_STATUS + ").", []),
    "45C-D05": (None, "Implemented (see crosswalks); beta.2 owner decisions B2-STAT-D03 and C23-SR answered by the "
                "request (decisions 2 and 3) and implemented", "", T_D03 + T_C23),
    "45C-D03": (None, "Corrected; scope confirmed (OD-B2-01)", "", []),
}
_E2_MISSING = [x for x, ok in (("final_evidence/ folder", (HERE / "final_evidence").is_dir()),
                               ("audit/ folder (internal audit and re-audit closure)", (HERE / "audit").is_dir()),
                               ("final-commit suite counts", SUITE_COUNTS != PENDING),
                               ("configured ATA qualification run", ATA_RESULT != PENDING)) if not ok]
TRACE_NEW = [  # (id, source, requirement, disposition, implementation, positive, negative, evidence, status, gaps)
    ("B3-REQ-D1", DIR + " decision 1", "OD-B2-01: confirm the multinomial bootstrap coefficient scope", "Confirmed by "
     "the owner; no change", "", "tests/test_b2_val.py",
     "tests/test_b3_val.py::test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay",
     "WS_VAL_NOTES.md", DECIDED, ""),
    ("B3-REQ-D2", DIR + " decision 2", "B2-STAT-D03: correct multinomial convergence on every path; independent MLE "
     "reference; no PF024 relaxation; resolve the strict xfail; preserve historical fit identity", "Corrected "
     "(multinomial fitting rule 2)", "see B2-STAT-D03, MULTINOM-FIT-RULE-2, B3-D03-RRR", J(T_D03[:7]),
     J(T_D03[7:13]), "WS_D03_NOTES.md; kit B3.d03.*", FIX, "Separation is flagged multinom.fit.separation, never converged "
     "(BETA3-AUD-02, WS_FXA_NOTES.md); the earlier open observations (scale-dependent heuristic; converged under "
     "complete separation) are superseded."),
    ("B3-REQ-D3", DIR + " decision 3", "C23: adjusted standardized Pearson residuals, labelled and distinguished; "
     "native R and formula; 2x2 / r x c, orientation, sparse / zero cells, margins; history preserved",
     "Implemented", "see C23-SR, C23-ADJRES, TYPED-SCHEMA-0.11", J(T_C23[:5]), J(T_C23[5:]),
     "WS_C23_NOTES.md; kit B3.c23.*", FIX, "Only adjusted residuals are shown (documented decision)."),
    ("B3-REQ-D4", DIR + " decision 4", "B2-VAL-O01: fit-budget exhaustion inside a bootstrap draw is PARTIAL with "
     "exact counters, identity and replay scope; true failures, cancellation and tamper still detected", "Corrected",
     "see B2-VAL-O01", J(T_VAL[5:8]), J(T_VAL[:5] + T_VAL[8:9]), "WS_VAL_NOTES.md; kit B3.val.*", FIX,
     "Split-part vs draw asymmetry for a genuine selection error (owner may align later)."),
    ("B3-REQ-D5", DIR + " decision 5", "BETA2-AUD-05: historical subtest counts UNVERIFIABLE (P4); current runs "
     "reconcile parent / subtest accounting and reject inconsistent evidence", "Corrected", "see BETA2-AUD-05, "
     "ATA-SUBTEST-RECORD", J(T_AUD05[:1] + T_AUD05[5:]), J(T_AUD05[1:5]), "WS_EVID_NOTES.md", FIX,
     "Final configured run with the new runner: " + ATA_RESULT + "."),
    ("B3-REQ-D6", DIR + " decision 6", "Deterministic controls for S-08 / S-11 / S-12 / S-13; investigate further "
     "material findings; preserve cumulative controls", "Controls added; one new finding fixed (B3-ISO-01)",
     "see B2-SYS-S-08 / -11 / -12 / -13, B3-ISO-01; CONTEXT_AUDIT_ADDENDUM.csv (28 rows)",
     J([t for v in T_S.values() for t in v]), J(T_ISO01), "WS_ISO_NOTES.md; kit B3.iso01.*", FIX,
     "ISO-41 / ISO-43 unchanged (beta.2 notes, 45A-04)."),
    ("B3-REQ-E1", DIR + " evidence", "Matched idle-machine A4 and cancellation benchmarks, pinned baseline vs final "
     "candidate; investigate the +40.8 % cancellation-median flag; raw timings preserved; no automatic exception",
     "Integrator: " + IDLE_BENCH_OUTCOME, "tools/sx_bench_frozen.py", "", "", "PERF_PLAN.md (beta.2); final evidence",
     OPEN if IDLE_BENCH_OUTCOME == PENDING or AUD23_05_STATUS in (PENDING, OPEN) else FIX,   # a LOADED run stays OPEN
     "AUD23-05 status: " + AUD23_05_STATUS + "."),
    ("B3-REQ-E2", DIR + " evidence", "Complete sanitized per-node JUnit and logs, group / commit mapping, skip / "
     "warning reasons, strict xfail disposition, configured ATA under distinct interpreters and frozen controller, "
     "crosswalks / registers, internal audit and re-audit closure; missing beta.2 raw sanitized JUnit",
     "Beta.2 JUnit supplied sanitized; beta.3 final evidence: integrator", "tools/sanitize_junit.py; this generator",
     J(T_JUNIT[:1]), J(T_JUNIT[1:]), "evidence_inputs/beta2_junit/; final suite " + SUITE_COUNTS + "; ATA "
     + ATA_RESULT, FIX if not _E2_MISSING else OPEN, "Strict xfail resolved as a genuine pass (B2-STAT-D03)."
     + (" Missing until the integrator imports it: " + "; ".join(_E2_MISSING) + "." if _E2_MISSING else "")),
    ("B3-REQ-E3", DIR + " evidence", "Retain the original AUD23-03 controls and rerun them on the final source",
     "Controls kept unmodified; beta.2 11/11 PASS; final rerun: " + AUD23_03_RERUN, "tools/run_aud23_03.py",
     J(T_AUD2303[:1]), J(T_AUD2303[1:]), "evidence_inputs/aud23_03/", FIX, ""),
    ("B3-REQ-E4", DIR + " evidence", "Correct stale documentation placeholders; explain and map outstanding "
     "requirements", "Reviewed (STALE_PLACEHOLDER_REVIEW.csv, 350 rows, lines at " + SCAN_COMMIT + "); errata "
     "B3-DOC-*; README: " + readme_state(),
     "", "", "", "STALE_PLACEHOLDER_REVIEW.csv; defect register B3-DOC-*", FIX, ""),
    ("B3-REQ-E5", DIR + " evidence", "One immutable corrected candidate with source / portable / evidence / "
     "acceptance / ATA kit assets and SHA256SUMS; earlier scope preserved (45A-03, 45A-07, 44C-44F to v1.8, "
     "clean-machine deferral, portable-only Windows x64); no discretionary features, precision changes or "
     "dependency upgrades", "Candidate commit: " + FINAL_COMMIT, "", J(T_KIT + T_DOCS), "",
     "manual_acceptance_v1.4.0.md §6; release notes", "PRESERVED" if COMMIT_OK else OPEN,
     ("" if COMMIT_OK else "No candidate yet (FINAL_COMMIT PENDING): the immutable candidate, its assets "
      "and SHA256SUMS do not exist; earlier scope preserved in source. ") + "44C-44F and clean machine: DEFERRED - "
     "OWNER APPROVED (not PASS)."),
    ("B3-REQ-E6", DIR + " evidence", "Two complementary independent Windows qualification rounds on the exact bytes; "
     "explicit owner GO before stable promotion; no rebuild for label removal", "Pending by definition", "", "", "",
     "manual_acceptance_v1.4.0.md", OPEN, "Q1 / Q2 and owner GO."),
]


def _sev(x: str) -> int | None:
    """P0..P4 named at the start of a severity cell ('P3', 'p3', 'P3 (docs)', 'P3 / owner ...'); None otherwise."""
    m = re.match(r"\s*P([0-4])\b", x or "", re.I)
    return int(m.group(1)) if m else None


NOT_OPEN = (CLOSED, DECIDED, FIX)       # exact statuses; anything else (blank, 'open', 'REOPENED', ...) is open
GATE_OK = ("COVERED", "NOT_IN_V1_4_SCOPE")      # crosswalk dispositions that are not a gap
PARAM_OK = ("COVERED", DECIDED)                 # G25 / G27: covered, or owner-approved (ACCEPTED_DECISION)


def approved(text: str) -> bool:
    """BETA3-RB-07: an ACCEPTED_DECISION parameter needs the owner's approval in words: at least 12 characters naming
    the approval ('approv...') and no placeholder (TBD / TODO / PENDING / XXX / FIXME / '??')."""
    t = (text or "").strip()
    return (len(t) >= 12 and re.search(r"approv", t, re.I) is not None
            and re.search(r"\b(?:TBD|TODO|PENDING|XXX|FIXME)\b|\?\?", t, re.I) is None)


def gate_state(defects: list[dict], xw: dict[str, list[dict]], evidence: list[str]) -> tuple[bool, str]:
    """BETA3-AUD-05 / RA-06 / RA-13: the gate over EVERY defect and EVERY crosswalk row, fail-closed. A defect is open
    unless its status is exactly CLOSED / ACCEPTED_DECISION / CORRECTED_PENDING_VERIFICATION; an open defect blocks when
    it is P0-P3 or its severity is not a P0-P4 grade (e.g. 'HIGH (systemic audit class)', blank). A crosswalk row is a
    gap unless COVERED or NOT_IN_V1_4_SCOPE; the integrator-parameter rows G25 / G27 count too, unless COVERED or
    ACCEPTED_DECISION (owner-approved). BETA3-RB-03: evidence is Evidence.gate_problems() - any failed suite node, kit
    check or ATA node, an incomplete import, a kit run not Overall PASS or an ATA run not ACCOUNTED keeps it OPEN."""
    opened = [r for r in defects if r["status"] not in NOT_OPEN]
    open_p02 = sorted(r["id"] for r in opened if _sev(r["severity"]) in (0, 1, 2))
    open_p3 = sorted(r["id"] for r in opened if _sev(r["severity"]) == 3)
    open_unk = sorted(r["id"] for r in opened if _sev(r["severity"]) is None)
    pend = sum(1 for r in defects if r["status"] == FIX and _sev(r["severity"]) in (0, 1, 2, 3))
    rows = [r for v in xw.values() for r in v]
    gaps = sorted(f"{r['rev4_id']} ({r['b3_disposition']})" for r in rows if r["b3_disposition"] != PFE and (
        r["b3_disposition"] not in (PARAM_OK if r["rev4_id"] in PARAM else GATE_OK)))
    pfe = sum(1 for r in rows if r["b3_disposition"] == PFE)
    ok = not (open_p02 or open_p3 or open_unk or gaps or pfe or evidence)
    more = f" (+{len(gaps) - 10} more)" if len(gaps) > 10 else ""
    return ok, (f"open P0-P2: {len(open_p02)} {open_p02}; open (unapproved) P3: {len(open_p3)} {open_p3}; "
                f"open with an unrecognised severity: {len(open_unk)} {open_unk}; "
                f"P0-P3 corrected pending verification: {pend}; crosswalk rows not COVERED (G25 / G27 included): "
                f"{len(gaps)} {gaps[:10]}{more}; rows PENDING_FINAL_EVIDENCE: {pfe}; evidence problems: "
                f"{len(evidence)} {[x[:300] for x in evidence]}")


def gate_row(defects: list[dict], xw: dict[str, list[dict]], evidence: list[str]) -> tuple:
    """BETA3-AUD-05: "No material open P0-P2, no unapproved P3, no mandatory coverage gaps" (request, Evidence and
    performance), derived from the registers by gate_state (CORRECTED_PENDING_VERIFICATION = corrected, verified by
    Q1 / Q2)."""
    ok, state = gate_state(defects, xw, evidence)
    return ("B3-REQ-G1", DIR + " evidence", "No material open P0-P2, no unapproved P3, no mandatory coverage gaps",
            "Derived from the defect register and the Rev4 crosswalks by make_registers.py: " + state,
            "docs/v1.4.0-beta.3/make_registers.py gate_state", "tests/test_b3_docs.py::"
            "test_b3_docs_gate_row_is_derived_from_the_registers", "", "defect_register_v1.4.0-beta.3.csv; rev4/*.csv",
            FIX if ok else OPEN, "" if ok else "Gate not met yet: see the derived counts.")


def build_trace(ev: Evidence, defects: list[dict] | None = None,
                xw: dict[str, list[dict]] | None = None) -> tuple[list[dict], list[str], int]:
    rows = read(B2DIR / "requirements_traceability_v1.4.0-beta.2.csv")
    fields = list(rows[0].keys()) + TRACE_B3
    n_old = len(rows)
    for r in rows:
        if r["id"] in TRACE_UPDATE:
            st, disp, note, tests = TRACE_UPDATE[r["id"]]
            if st:
                r["status"] = st
            r.update(beta3_disposition=disp, beta3_status_note=note, beta3_final_suite_outcomes=ev.describe(tests))
        else:
            r.update(beta3_disposition="carried from beta.2", beta3_status_note="", beta3_final_suite_outcomes="")
    for t in TRACE_NEW + ([gate_row(defects, xw, ev.gate_problems())] if defects is not None else []):
        d = dict(zip(fields[:10], t))
        d["final_suite_outcomes"] = ""
        d["beta2_note"] = ""
        d.update(beta3_disposition="new in beta.3", beta3_status_note="",
                 beta3_final_suite_outcomes=ev.describe(split(d["positive_tests"]) + split(d["negative_tests"])))
        rows.append(d)
    return rows, fields, n_old


# ---- Rev4 crosswalks ---------------------------------------------------------------------------------------------------------
B3_COVER = {  # rev4 id -> (named beta.3 tests, kit check ids, reason)
    "C23": (T_C23, K_C23, "beta.3 (request decision 3, C23-ADJRES): adjusted standardized Pearson residuals reported, "
            "labelled and distinguished from ordinary Pearson residuals; vs fresh native R chisq.test()$stdres and the "
            "closed form, 2x2 / r x c, orientation, sparse / zero cells, zero margins, Yates / Fisher / MC invariance, "
            "typed record 0.11, export replay, historical records not recomputed."),
    "C42": (T_D03, K_D03, "beta.3 (request decision 2, MULTINOM-FIT-RULE-2): every multinomial fit at the MLE within "
            "1e-6 SE or flagged multinom.fit.not_at_mle; independent Newton MLE over scale ratios 1..1e8, K = 4 Type "
            "II, PF024 unchanged, Model Comparison / Discovery / validation / generated code; history replays under "
            "rule 1; the strict xfail is a genuine pass."),
    "A-02": (T_C23, K_C23, "beta.3: the C23 standardized residuals missing at beta.2 are implemented (C23-ADJRES); the "
             "other A-02 evidence is carried from beta.2."),
}
B3_EXTRA = {  # rev4 id -> (additional named beta.3 evidence on a row whose disposition is carried)
    "C-08": (T_VAL, K_VAL), "ATA-W02": (T_VAL[4:6], K_VAL[1:3]), "X14": (T_AUD05, []),
}
PARAM = {"G25": G25_DISPOSITION, "G27": G27_DISPOSITION}
XW_NEW = ["b3_disposition", "b3_new_tests", "b3_kit_checks", "b3_final_suite_outcomes", "b3_carried_tests_at_final",
          "b3_verification", "b3_reason", "b3_missing"]


def build_crosswalks(ev: Evidence) -> dict[str, list[dict]]:
    out = {}
    for name in B2.XW_FILES:
        rows = read(B2DIR / "rev4" / name)
        fields = list(rows[0].keys()) + XW_NEW
        for r in rows:
            rid, b2d = r["rev4_id"], r["b2_disposition"]
            old = [p for p in split(r["exact_tests"]) + split(r["b2_new_tests"]) if p.startswith(("tests/", "qa/"))]
            tests, kit, reason = B3_COVER.get(rid, B3_EXTRA.get(rid, ([], [])) + ("",))
            cells = ev.kit_cells(r["kit_checks"], r["b2_kit_checks"])        # BETA3-RA-04: carried kit cells
            state, text, probs = ev.check(tests + old, kit, cells)
            r["b3_new_tests"] = J(tests)
            r["b3_kit_checks"] = ev.kit_status(kit)
            r["b3_final_suite_outcomes"] = ev.describe(tests)
            r["b3_carried_tests_at_final"] = ev.describe(old)
            r["b3_verification"] = text
            if rid in PARAM:                # integrator-set; its cited evidence is still checked
                disp, miss = PARAM[rid]
                r["b3_disposition"] = "PARTIAL" if disp == "COVERED" and probs else disp
                if disp == DECIDED and not approved(miss):      # BETA3-RB-07: no approval text, no decision
                    r["b3_disposition"] = PENDING
                    probs = probs + ["ACCEPTED_DECISION without the owner's approval text (see approved())"]
                r["b3_missing"] = " | ".join([miss] * bool(miss) + probs)
                r["b3_reason"] = f"integrator parameter (beta.2: {b2d}; {r['b2_missing']})"
            elif rid in B3_COVER:
                r["b3_disposition"] = "PARTIAL" if probs else "COVERED"
                r["b3_reason"], r["b3_missing"] = reason, " | ".join(probs)
            elif b2d == "COVERED" and probs:
                r["b3_disposition"], r["b3_reason"] = "PARTIAL", "named evidence not reproduced at the final commit"
                r["b3_missing"] = " | ".join(probs)
            else:
                r["b3_disposition"], r["b3_missing"] = b2d, r["b2_missing"]
                r["b3_reason"] = "carried from beta.2" + (" with added beta.3 evidence" if tests else "")
            # BETA3-AUD-04 / RA-13: COVERED only when the complete final evidence was checked and passed
            if r["b3_disposition"] == "COVERED" and state != "PASS":
                r["b3_disposition"] = PFE
                r["b3_reason"] = ("COVERED only once the named evidence is executed and passes at the final commit ("
                                  + text + "); " + r["b3_reason"])
        write(OUTDIR / "rev4" / name, fields, rows)
        out[name] = rows
    return out


# ---- import of the private raw evidence (integrator) -------------------------------------------------------------------------
def _privacy(data: bytes, where: str) -> None:
    """The beta.2 final-evidence privacy patterns (user / computer names, profile paths, host attributes)."""
    spec = importlib.util.spec_from_file_location("b2_final_evidence_b3reg", B2DIR / "final_evidence"
                                                  / "make_final_evidence.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hits = [i for i, rx in enumerate(mod.BAD) if re.search(rx, data)]
    if hits:
        raise SystemExit(f"import refused: {where} matches privacy pattern(s) {hits} (sanitize the input first)")


def _record(kind: str, path: pathlib.Path, info: dict) -> None:
    """Import record evidence_inputs/imports_<commit7>.json: binds each imported file (sha256) to FINAL_COMMIT."""
    man = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {"commit": FINAL_COMMIT}
    if man.get("commit") != FINAL_COMMIT:
        raise SystemExit(f"import refused: {MANIFEST.name} records commit {man.get('commit')}, not FINAL_COMMIT")
    man[kind] = dict(info, file=path.relative_to(HERE).as_posix(), sha256=_sha(path))
    MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _junit_key(node: str) -> tuple[str, str]:
    """(classname, name) that pytest's JUnit writer gives a node id (_pytest.junitxml.mangle_test_address): the file
    path dotted without '.py', the classes, then the function name with its parameters as one opaque bracket."""
    path, _, rest = node.partition("::")
    i = rest.find("[")
    head, params = (rest, "") if i < 0 else (rest[:i], rest[i:])
    parts = head.split("::")
    return ".".join([re.sub(r"\.py$", "", path).replace("/", ".")] + parts[:-1]), parts[-1] + params


def _collected(path: str) -> list[str]:
    """Node ids of a `pytest --collect-only -q` list run from the repository root: one 'tests/...::...' line per node and
    the summary 'N tests collected in ...' with N equal to the lines; a collection error, a deselection or another
    summary is refused."""
    try:
        lines = [x.strip() for x in pathlib.Path(path).read_text(encoding="utf-8", errors="strict").splitlines()]
    except (OSError, UnicodeError) as e:
        raise SystemExit(f"import refused: collect-only list {path} cannot be read ({type(e).__name__})")
    nodes = [x for x in lines if x.startswith("tests/") and "::" in x]
    summ = [x for x in lines if re.search(r"\btests? collected\b|\berrors?\b|\bdeselected\b|\bno tests ran\b", x)
            and not x.startswith("tests/")]
    m = re.fullmatch(r"(\d+) tests? collected in [\d.]+s(?: \([^)]*\))?", summ[-1]) if len(summ) == 1 else None
    if not m or int(m.group(1)) != len(nodes) or len(set(nodes)) != len(nodes):
        raise SystemExit(f"import refused: {path} is not a complete collect-only list ({len(nodes)} node lines, "
                         f"summary {summ[-3:]}); run `python -m pytest tests --collect-only -q` from the repository root")
    return nodes


RANK = {"passed": 0, "skipped": 1, "xfailed": 1, "failed": 2, "error": 3}


def import_junit(folder: str, collected: str, groups: list[str]) -> None:
    """Per-node outcome (passed / skipped / xfailed / failed / error) and the skip / xfail reason of every testcase of
    the final-commit suite's group JUnit files, matched to the collect-only list of the same commit (BETA3-RB-02): every
    collected node gets its testcase or the outcome 'missing'; a testcase of no collected node is kept as
    'not_collected' (either makes the suite INCOMPLETE). Outcome of a testcase: error > failure > skipped / xfail >
    passed over its children; the two testcases pytest writes for a call failure plus a teardown error are one node (the
    worse outcome). Refused with a named reason: an unreadable or malformed XML, a node in two groups or twice without
    a failure, an empty group, a privacy-pattern hit (checked before anything is written)."""
    import xml.etree.ElementTree as ET
    want = _collected(collected)
    key = {}
    for n in want:
        if _junit_key(n) in key:
            raise SystemExit(f"import refused: collected nodes {key[_junit_key(n)]} and {n} have the same JUnit name")
        key[_junit_key(n)] = n
    got, src = {}, {}
    for g in groups:
        f = pathlib.Path(folder) / f"{g}.xml"
        try:
            src[g] = _sha(f)
            cases = list(ET.parse(f).getroot().iter("testcase"))
        except (OSError, ET.ParseError) as e:
            raise SystemExit(f"import refused: {g}.xml cannot be read as JUnit XML ({type(e).__name__}: {e})")
        if not cases:
            raise SystemExit(f"import refused: group {g} has no testcase")
        for tc in cases:
            cn, name = tc.get("classname") or "", tc.get("name") or ""
            nid = key.get((cn, name), f"{cn}::{name}")
            out, why = "passed", ""
            for c in tc:
                o = {"failure": "failed", "error": "error"}.get(c.tag) or (
                    ("xfailed" if "xfail" in (c.get("type") or "") else "skipped") if c.tag == "skipped" else None)
                if o and RANK[o] > RANK[out]:
                    out, why = o, " ".join((c.get("message") or "").split()) if c.tag == "skipped" else ""
            if nid in got:
                g0, o0, w0 = got[nid]
                if g0 != g or max(RANK[o0], RANK[out]) < 2:
                    raise SystemExit(f"import refused: node {nid} recorded twice ({g0}, {g}) without a failure")
                out, why = max((o0, w0), (out, why), key=lambda x: RANK[x[0]])
            got[nid] = (g, out, why)
    rows = [{"node_id": n, "group": got[n][0] if n in got else "", "outcome": got[n][1] if n in got else "missing",
             "reason": got[n][2] if n in got else ""} for n in want]
    rows += [{"node_id": "junit:" + n, "group": v[0], "outcome": "not_collected", "reason": ""}
             for n, v in got.items() if n not in set(want)]
    buf = io.StringIO()
    w = csv.DictWriter(buf, ["node_id", "group", "outcome", "reason"], quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    _privacy(buf.getvalue().encode("utf-8"), SUITE.name)        # BETA3-RB-07: before anything is written
    INPUTS.mkdir(parents=True, exist_ok=True)
    write(SUITE, ["node_id", "group", "outcome", "reason"], rows)
    c = Counter(r["outcome"] for r in rows)
    _record("suite", SUITE, {"groups": src, "collected": len(want), "collected_sha256": _sha(pathlib.Path(collected)),
                             "nodes": len(rows), "outcomes": dict(sorted(c.items()))})
    print(SUITE, len(rows), dict(c), "COMPLETE" if not (c["missing"] or c["not_collected"]) else
          f"INCOMPLETE: {c['missing']} collected nodes without a JUnit result, {c['not_collected']} JUnit results "
          "not collected")


def import_kit(zip_path: str) -> None:
    """results.csv of the frozen portable kit run; its environment.json must name a frozen run of FINAL_COMMIT under
    the beta.3 kit contract, built from a clean tree (BETA3-RB-07: the build must read exactly '<version> (commit <hex>)',
    so '+ local changes' is refused); its summary.md states the run's Overall verdict (BETA3-RB-03)."""
    try:
        with zipfile.ZipFile(zip_path) as z:
            rows = list(csv.DictReader(io.TextIOWrapper(z.open("results.csv"), encoding="utf-8-sig")))
            env = json.loads(z.read("environment.json"))
            summary = z.read("summary.md").decode("utf-8")
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        raise SystemExit(f"import refused: {zip_path} is not a kit results zip with results.csv, environment.json and "
                         f"summary.md ({type(e).__name__}: {e})")
    ov = re.findall(r"^\*\*Overall: (\w+)\*\*", summary, re.M)
    m = re.fullmatch(r"\S+ \(commit ([0-9a-f]{7,40})\)", str(env.get("build", "")))
    if len(ov) != 1 or not {"case", "check_id", "status"} <= set(rows[0] if rows else {}):
        raise SystemExit(f"import refused: summary.md states no single Overall verdict ({ov}) or results.csv has no rows")
    if not (m and FINAL_COMMIT.startswith(m.group(1)) and env.get("frozen") is True and env.get("contract") == KITV):
        raise SystemExit(f"import refused: the kit run is not a frozen {KITV} run of {FINAL_COMMIT} (build "
                         f"{env.get('build')!r}, frozen {env.get('frozen')!r}, contract {env.get('contract')!r})")
    ids = [r["check_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("import refused: a check id is recorded twice in results.csv")
    INPUTS.mkdir(parents=True, exist_ok=True)
    write(KIT, ["case", "check_id", "status"], [{k: r[k] for k in ("case", "check_id", "status")} for r in rows])
    c = Counter(r["status"] for r in rows)
    _record("kit", KIT, {"zip_sha256": _sha(pathlib.Path(zip_path)), "build": env.get("build"), "overall": ov[0],
                         "executable_sha256": env.get("executable_sha256"), "checks": len(rows),
                         "status": dict(sorted(c.items()))})
    print(KIT, len(rows), dict(c))


def import_ata(run_dir: str) -> None:
    """BETA3-RA-05: the configured qualification run of tools/ata_configured/run_configured_suite.bat (its <out folder>).
    Accepted only when recon.json is a qualification-mode reconciliation whose only possible reason is the --require-pass
    rejection of failed nodes (kept as facts), with a RECONCILED (or no) subtest record, the runner added no REJECTED
    line of its own, and nodes.csv equals the reconciled testcases. The published files
    (ATA_FILES; never the XML, console or ata_env.txt) are copied to final_evidence/ata/ after a privacy scan."""
    d = pathlib.Path(run_dir)
    missing = [f for f in ATA_FILES if not (d / f).is_file()]
    if missing:
        raise SystemExit(f"import refused: the ATA run folder lacks {missing}")
    recon = json.loads((d / "recon.json").read_text(encoding="utf-8"))
    nodes = read(d / "nodes.csv")
    c = Counter(r["outcome"] for r in nodes)
    why = []
    # failed adapter nodes are facts (rows citing them become PARTIAL): the only reconciliation reason accepted is the
    # runner's --require-pass rejection; every other reason means the run's accounting is not evidence
    other = [x for x in recon.get("reasons", []) if not re.fullmatch(r"outcomes: \d+ failed / \d+ errors "
                                                                      r"\(--require-pass\)", x)]
    if recon.get("status") not in ("ACCOUNTED", "REJECTED") or other or (recon.get("status") == "REJECTED") != bool(
            recon.get("reasons")):
        why.append(f"recon.json status {recon.get('status')!r} {other[:3]}")
    if recon.get("evidence_mode") != "qualification" or recon.get("qualifying") is not (not recon.get("reasons")):
        why.append(f"not a qualification run (mode {recon.get('evidence_mode')!r}, qualifying {recon.get('qualifying')!r})")
    if recon.get("subtest_status") not in ("RECONCILED", "NONE"):
        why.append(f"subtest_status {recon.get('subtest_status')!r}")
    if not (d / "run_mode.txt").read_text(encoding="utf-8").startswith("MODE=QUALIFICATION:"):
        why.append("run_mode.txt is not MODE=QUALIFICATION")
    if any(x.startswith("REJECTED:") for x in (d / "recon.txt").read_text(encoding="utf-8").splitlines()):
        why.append("recon.txt has a runner REJECTED line (declaration, collection or second-interpreter run)")
    ids = [r["node_id"] for r in nodes]
    if len(ids) != len(set(ids)) or len(ids) != recon.get("testcases") or dict(c) != recon.get("outcomes"):
        why.append(f"nodes.csv ({len(ids)} rows {dict(c)}) is not the reconciled run ({recon.get('testcases')} "
                   f"{recon.get('outcomes')})")
    if why:
        raise SystemExit("import refused: " + "; ".join(why))
    for f in ATA_FILES:
        _privacy((d / f).read_bytes(), f"ATA {f}")
    ATA_DIR.mkdir(parents=True, exist_ok=True)
    for f in ATA_FILES:
        shutil.copyfile(d / f, ATA_DIR / f)
    _record("ATA", ATA_NODES, {"recon_sha256": _sha(ATA_DIR / "recon.json"), "testcases": len(ids),
                               "outcomes": dict(sorted(c.items())), "subtests": recon.get("subtests"),
                               "files": {f: _sha(ATA_DIR / f) for f in ATA_FILES}})
    print(ATA_NODES, len(ids), dict(c))


def _import(kind: str, args: list[str]) -> None:
    if len(args) < {"junit": 3}.get(kind, 1):
        raise SystemExit("usage: --import-junit <logs dir> <collect-only list> <group> [<group> ...] | --import-kit "
                         "<results zip> | --import-ata <out folder>")
    if not COMMIT_OK:
        raise SystemExit("set FINAL_COMMIT (the full 40-hex build commit) first: the imports are bound to it")
    {"junit": lambda: import_junit(args[0], args[1], args[2:]), "kit": lambda: import_kit(args[0]),
     "ata": lambda: import_ata(args[0])}[kind]()


OUTDIR = HERE


def main() -> None:
    global OUTDIR
    a = sys.argv[1:]
    if FINAL_COMMIT != PENDING and not COMMIT_OK:
        raise SystemExit(f"FINAL_COMMIT {FINAL_COMMIT!r} is not a full 40-hex commit (or \"PENDING\")")
    for flag, kind in (("--import-junit", "junit"), ("--import-kit", "kit"), ("--import-ata", "ata")):
        if a[:1] == [flag]:
            return _import(kind, a[1:])
    if a[:1] == ["--out"]:
        OUTDIR = pathlib.Path(a[1])
    ev = Evidence()
    defects, df, nd = build_defects(ev)
    write(OUTDIR / "defect_register_v1.4.0-beta.3.csv", df, defects)
    cap, cf, nc = build_capabilities()
    write(OUTDIR / "capability_register_v1.4.0-beta.3.csv", cf, cap)
    xw = build_crosswalks(ev)
    trace, tf, nt = build_trace(ev, defects, xw)
    write(OUTDIR / "requirements_traceability_v1.4.0-beta.3.csv", tf, trace)
    print(f"evidence: suite {'imported' if ev.suite_ok else 'PENDING'}, kit {'imported' if ev.kit_ok_ else 'PENDING'}, "
          f"ATA {'imported' if ev.ata_ok_ else 'PENDING'} (FINAL_COMMIT {FINAL_COMMIT}); "
          + ("COMPLETE" if ev.complete else "not complete: " + "; ".join(ev.why)))
    print(f"defects: {nd} carried + {len(defects) - nd} new = {len(defects)}")
    print(f"capabilities: {nc} carried + {len(cap) - nc} new = {len(cap)}")
    print(f"requirements: {nt} carried + {len(trace) - nt} new = {len(trace)}")
    print("defect status:", dict(Counter(r["status"] for r in defects)))
    print("defect beta3_category:", dict(Counter(r["beta3_category"] for r in defects)))
    for k, rows in xw.items():
        print(k, len(rows), dict(Counter(r["b3_disposition"] for r in rows)))


if __name__ == "__main__":
    main()
