# Workstream FXF — corrections for the second beta.3 re-audit (registers and EVID tools)

Base: `dev/beta3` fef4274 (branch `b3/fxf`). Findings: the second beta.3 re-audit
(`E:\sx_b3_work\aud3\BETA3_REAUDIT2_REPORT.md`, private) and its reproductions (`aud3\docs\`, `aud3\evid\`).
Raw outputs: `E:\sx_b3_work\fxf\` (private scratch; written `fxf\` below). RB-01, RB-05 and RB-06 (product) belong to
another workstream. The integrator constants are still "PENDING".

## Items

### BETA3-RB-02 (P3): a suite with missing nodes gave COVERED rows and COMPLETE
- **Changed:** `docs/v1.4.0-beta.3/make_registers.py`.
  - `--import-junit <logs dir> <collect-only list> <group> ...` now takes the `pytest tests --collect-only -q` list of
    FINAL_COMMIT (`_collected`). The list is refused if its summary is not exactly `N tests collected in …` with N
    node lines, which rules out a collection error or a deselection.
  - Each JUnit testcase is matched to a collected node by pytest's own JUnit naming (`_junit_key`: dotted path, classes,
    and the parameters kept as one opaque bracket).
  - A collected node with no testcase is written as `missing`. A testcase that matches no collected node is written as
    `not_collected`.
  - The import record stores `collected` and `collected_sha256`.
  - `Evidence` marks the suite **INCOMPLETE** when either outcome is present or the collected count differs. Then no
    row is COVERED and the gate stays OPEN.
  - A cited wildcard needs every matched node, and therefore every collected node it matches, to be PASSED or a
    declared skip. A `missing` node is named on its rows.
- **Tests:**
  - `tests/test_b3_fxf.py::test_beta3_rb_02_suite_must_equal_the_collected_node_set`
  - `::test_beta3_rb_02_junit_names_match_real_pytest_and_deselection_is_incomplete`. Oracle: a real pytest collect
    list and JUnit file, with classes, a nested folder, parameters containing `::`, `.`, `/` and `[`, a call failure
    plus a teardown error, xfail and skip. Every node is matched. A `-k` run gives INCOMPLETE. A list that is
    deselected, has errors or is short is refused.
- **Red / green:** see "Re-audit simulations" below (`fxf\aud_docs\sim2_out.txt`, `sim5_out.txt`). The red file
  `fxf\red\red_test_b3_fxf_on_fef4274.out` fails at the first import, because fef4274 has no collect-list argument.
- **Status:** fixed pending verification.

### BETA3-RB-03 (P3): the gate was met while the evidence failed
- **Changed:** `make_registers.py`.
  - New `Evidence.gate_problems()`. Any of the following is a problem:
    - the evidence is not complete;
    - a suite node is neither passed nor a declared skip (failed, error, xfailed, an undeclared skip, missing);
    - the kit's `summary.md` verdict is not `**Overall: PASS**`, or any contract check is not PASS. The verdict is
      recorded at import, and `--import-kit` now requires `summary.md`, which the kit writes at the root of its
      results zip (`acceptance/__init__.py`);
    - the ATA `recon.json` is not ACCOUNTED and qualifying without reasons, or an ATA node is failed or error.
  - `gate_state(defects, xw, evidence)` and `gate_row` require the list to be empty and print `evidence problems: N
    [...]`.
  - `DECLARED_SKIPS` gains the by-design skips of the beta.2 final suite (`suite_skips_8f8621a.csv`), each limited to
    its file and exact reason:
    - `pandas >= 3: copy-on-write is always on`
    - the eight `… does not change a writeable frame here (no-op control)` reasons in `tests/test_v140a2.py`
    - the screenshot evidence test (`STATEXPLORE_SHOTS`)
  - The candidate-runtime skip (`ATA_CANDIDATE_PORTABLE_DIR / ATA_PORTABLE_ZIP not set`) is **not** declared. The final
    suite must run with those variables set (see the procedure), or the owner declares it.
- **Tests:**
  - `tests/test_b3_fxf.py::test_beta3_rb_03_gate_needs_passing_evidence` covers each single failure: an uncited failed
    node, an undeclared skip, an xfailed node, an uncited kit check FAIL, a kit summary that is not PASS, a failed ATA
    node, a failed cited node, and an open P3. In every case the gate is OPEN with its reason, and only the rows citing
    the item lose COVERED.
  - `tests/test_b3_docs.py::test_b3_docs_gate_row_is_derived_from_the_registers` recomputes the evidence side
    independently (`_evidence_passes`).
- **Red / green:** `fxf\aud_docs\sim6_out.txt` z1. With 57 failed nodes and the kit `Overall FAIL 296/330`, the gate
  is now OPEN with "suite: 57 nodes …" and "kit: Overall FAIL …"; on fef4274 it was met (`aud3\docs\sim6_out.txt`).
  `sim3_out.txt`, last case (all 2,823 uncited nodes failed): 214 COVERED, gate OPEN.
- **Status:** fixed pending verification.

### BETA3-RB-04 (P3): the integrator procedure broke `tests/test_b3_fxd.py`
- **Changed:** `tests/test_b3_fxd.py` `Sim.patched()`. The simulation injects its constants right after the integrator
  block, before `HERE = …`, whatever the live values are; it no longer substitutes `= "PENDING"`. `Sim.run` also writes
  the collect-only list and the kit `summary.md`, and builds JUnit names the pytest way. The honest base suite keeps
  only the declared beta.2 skips skipped.
- **Tests:** `tests/test_b3_fxf.py::test_beta3_rb_04_fixture_is_independent_of_the_live_constants`. The generator under
  test holds integrator values, in either quote style, and the all-pass simulation still gives COVERED with the gate
  met.
- **Demonstration:** `fxf\proc\proc_fxf.py` ran the procedure below through the command line on a `git archive` export
  of this branch (`fxf\proc\tree`) with synthetic evidence. The run used the real collect-only list (4,078 nodes), the
  sanitizer, all three imports and every constant. Result: `COMPLETE`, 214 COVERED, gate
  CORRECTED_PENDING_VERIFICATION (`fxf\proc\proc_out.txt`). On that tree:

  | Test file | Result | Output |
  |---|---|---|
  | `test_b3_fxd` | 11 passed | `fxf\proc\green_after_procedure_test_b3_fxd.out` |
  | `test_b3_docs` | 8 passed | `fxf\proc\green_after_procedure_test_b3_docs.out` |
  | `test_b3_fxb` | 17 passed | `fxf\proc\green_after_procedure_test_b3_fxb.out` |
  | `test_b3_fxf` | 5 passed | `fxf\proc\green_after_procedure_test_b3_fxf.out` |
  | `test_b3_evid` | 22 passed | `fxf\proc\green_after_procedure_test_b3_evid.out` |
  | red: fef4274's `test_b3_fxd.py` on the same tree | 5 errors, 1 failed, 5 passed | `fxf\proc\red_after_procedure_test_b3_fxd_fef4274.out` |
- **Status:** fixed pending verification.

### BETA3-RB-07 (P4): register hardening and procedure gaps
- **Changed:** `make_registers.py`.
  - **Approval text:** `approved()`. A G25 / G27 `ACCEPTED_DECISION` needs at least 12 characters naming the approval
    ("approv…") and no TBD / TODO / PENDING / XXX / FIXME / `??`. Otherwise the row becomes PENDING and the gate stays
    OPEN. `test_b3_docs` checks the same rule.
  - **Kit build:** the build must read exactly `<version> (commit <hex>)`, so `+ local changes` is refused.
  - **Kit zip:** a zip without `results.csv`, `environment.json` and `summary.md`, or that cannot be read, is a named
    refusal.
  - **Privacy:** the suite privacy scan runs on the bytes before anything is written, so a refused import leaves no
    file.
  - **ATA files:** every published file in `final_evidence/ata/` is re-hashed against the import record. A missing or
    replaced file makes the evidence incomplete.
  - **Testcase outcome:** error > failure > skipped / xfail > passed over a testcase's children, so a failure followed
    by a skipped element is a failure.
  - **Call failure plus teardown error:** the two testcases pytest writes are merged into one node with the worse
    outcome. Any other duplicate, or a node in two groups, is refused.
  - **Named refusals:** a missing or malformed XML and missing arguments give a named refusal, never a traceback.
  - **Procedure text:** the procedure is below. It covers groups, the repository root, sanitizing first, the collect
    list, `audit/` for B3-REQ-E2, and X14.
- **Tests:** `tests/test_b3_fxf.py::test_beta3_rb_07_register_hardening`.
- **Status:** fixed pending verification.

### BETA3-RB-08 (P4): sanitizer (`tools/sanitize_junit.py`)
- **Changed:**
  - **Malformed or truncated XML:** a named refusal, exit 1, nothing written. `main` / `_run` / `_refuse` turn any
    unexpected exception into "SANITIZATION FAILED (nothing written)".
  - **8.3 forms:** only exactly the first 7−d characters before a d-digit tail, plus the hashed form, and for
    replacement only as a path component. `model y~1+x failed` stays as it is.
  - **Stale outputs:** OUT_DIR must be absent, empty, or hold only the files this command writes. Those files are
    deleted first. Any other file is a refusal, and nothing is touched.
  - **Exotic encodings:** the residual scan normalises with NFKD, drops combining marks and case-folds. It decodes XML,
    URL and `\u` / `\x` escapes repeatedly until nothing changes. NFD, doubly escaped and doubly URL-encoded names are
    refused.
  - **Computer name:** replaced only as a token. A host name inside another word is refused.
- **Tests:** `tests/test_b3_fxf_evid.py::test_beta3_rb_08_*` (4).
- **Red / green:** `fxf\evid\red\red_test_b3_fxf_evid_on_fef4274.out` (all 8 fail for the reported reasons);
  `fxf\evid\red_b3_sanitize.out` → `green_b3_sanitize.out`; `red_b3_cli_traceback.out` → `green_b3_cli_traceback.out`.
- **Residual (stated):** a user whose name starts like `PROGRA` has `PROGRA~1` rewritten. That is the genuine 8.3
  form of their own profile folder, so the tool cannot tell the two apart, and it errs toward privacy. A user named like
  a common word ("runner") has that word replaced as a token. This is the existing design, not in the finding list.
- **Status:** fixed pending verification.

### BETA3-RB-09 (P4): deriver, reconciler, runner
- **Changed:**
  - **`tools/ata_configured/subtest_declaration.py`:**
    - Nested `subTest` ids now follow unittest's `_OrderedChainMap`: inner keys first, and the inner value wins. This
      was checked against a real pytest run with the `sx_subtest_record` plugin, and the honest run is ACCOUNTED.
    - These shapes are now refused with `file:line`: a reassigned loop variable, a class-body alias of a test method,
      `__test__`, a duplicate parent name, and an over-long int repr.
  - **`tools/ata_junit_reconcile.py`:** a parent with an unmodelled outcome shape gets only its one named reason, with
    no contradictory count lines (v11). The run stays REJECTED. An unreadable declaration is named once.
  - **`tools/ata_configured/run_configured_suite.bat`:** `ata_env.txt`, `run_mode.txt` and `py_versions.txt` are deleted
    with the other stale outputs.
- **Tests:** `tests/test_b3_fxf_evid.py::test_beta3_rb_09_*` (4; the batch test runs on Windows only).
- **Red / green:** red file above; `fxf\evid\green_b2_decl_e2e.out` (e9 now ACCOUNTED), `green_s3_v11.out`,
  `green_b6_bat_refused.out`. The auditors' `s3`, `s2_forge` and `s4_bat` give the same exit code per case as before.
- **Not changed:** `raise unittest.SkipTest` inside a subtest (auditor e6) is still counted by the deriver, and the
  reconciler rejects it with its one named reason. `raise` cannot be refused in general, because `raise ValueError`
  inside `assertRaises` is valid.
- **Status:** fixed pending verification.

## Register rows added
`B3_REAUDIT2` in `make_registers.py`: BETA3-RB-02, -03, -04, -07, -08 and -09, all CORRECTED_PENDING_VERIFICATION,
with notes in this file. **Integrator:** add RB-01, -05 and -06 with their workstream's notes.

## Re-audit simulations (the auditors' scripts, ported) and the simulated full import
The auditors' harness `aud3\docs\simlib3.py` and its `sim1`–`sim6` were copied to `fxf\aud_docs\` and pointed at this
tree. The port has three changes:
- the full collect-only list of this tree (`collect_now.txt`, 4,078 nodes) is passed with every `--import-junit`, so
  any node a scenario leaves out is `missing`;
- the synthetic kit zip gets a `summary.md` stating its verdict;
- `TREE` and `W` point at this tree and scratch folder.

Outputs: `fxf\aud_docs\sim1_out.txt`, `sim2_out.txt`, `sim3_out.txt`, `sim5_out.txt`, `sim6_out.txt`.

**Honest full evidence** (`sim1` S1, `proc_out.txt`): `COMPLETE`; 214 COVERED, 3 NOT_IN_V1_4_SCOPE, G27
ACCEPTED_DECISION; gate CORRECTED_PENDING_VERIFICATION with "evidence problems: 0". Two runs give identical output. At
PENDING the generator reproduces the 8 committed CSVs byte for byte.

Single failures:

| Scenario | Gate | Rows that lose COVERED |
|---|---|---|
| A missing node: one C23 function absent, 1 of 27 wildcard matches, 1 of 31 whole-file nodes, 1 of 9 parametrizations, every second node (`sim2`, `sim5`) | OPEN, `suite INCOMPLETE: N collected nodes without a JUnit result` | All of them (0 COVERED). The rows citing the missing nodes are PARTIAL and name `[missing]`. |
| A failed, error, skipped or xfailed cited node (`sim2` b*) | OPEN | Exactly C23 and both A-02 rows |
| A failed carried node | OPEN | Exactly ATA-W03 |
| A failed uncited node, or all 2,823 uncited nodes failed (`sim3`) | OPEN, "suite: N nodes neither passed nor a declared skip" | None |
| A failed kit check: one B3 check | OPEN | C23 and both A-02 rows |
| `55.L.partial.status` FAIL | OPEN | The 5 rows citing it |
| `D.diag.ran` FAIL | OPEN | ATA-W01 and X14 |
| A failed ATA node (`sim3`) | OPEN, `ATA: REJECTED` | Exactly NC01 |
| A partial import: suite only, suite + kit, kit + ATA (`sim5`) | OPEN | None COVERED; everything PENDING_FINAL_EVIDENCE |
| Open P3: AUD23-05 OPEN, G25 / G27 PENDING (`sim1` S1b) | OPEN, rows named | Only G25 / G27 are not COVERED |

**Auditor findings that no longer reproduce:**
- `sim6` z1 (57 failed nodes, kit `Overall FAIL 296/330`): gate OPEN.
- `--import-kit` with `+ local changes`: refused.
- A truncated or missing XML: named refusal.
- An ATA `recon.txt` / `run_mode.txt` replaced after import: incomplete.

**Remaining by design:** a suite CSV hand-edited to carry a BOM and its import record rewritten still makes the
generator raise `KeyError` (fail-closed, but not a named refusal). That needs a forged record; it is not in the RB-07
list.

**Not applicable after the port:** the auditors' "privacy refusal leaves the file" case in `sim3` now imports. Its
private text sat on a testcase of no collected node, so that row is kept without its reason, and the private text is
not written. The auditors' "holds the private text: True" is a substring check for `Users`, which matches the
collected node `…[C:/Users/probeuser/x]`. A private reason on a collected node is refused before anything is written
(`test_beta3_rb_07_register_hardening`).

## Integrator procedure (final evidence import)
Run every command from the **repository root of the final tree** (FINAL_COMMIT checked out, clean) with the project
venv (`python` below). Raw logs stay private and outside the repository.

1. **FINAL_COMMIT.** In `docs/v1.4.0-beta.3/make_registers.py` set `FINAL_COMMIT = "<full 40-hex build commit>"`.
   Every import is refused until this is set.
2. **Suite.**
   1. Collect-only list of the same commit:
      `python -m pytest tests --collect-only -q -p no:cacheprovider > <logs>\collect.txt`
      The last line must read `N tests collected in …`, with no errors and no deselection.
   2. Run the full suite in groups. Every group is one pytest call over a set of whole test files (for example, split
      the sorted `tests/test_*.py` list into chunks), from the repository root, with
      `--junitxml=<logs>\<group>.xml -p no:cacheprovider`, and with `ATA_CANDIDATE_PORTABLE_DIR` and
      `ATA_PORTABLE_ZIP` set to the candidate portable, so `tests/test_a6_ata.py` runs.
      - Use no `-k`, `--deselect` or `-x`. Every collected node must appear exactly once over all groups.
      - Set `B2FIX_RUN2` (or keep `E:\sx_b2_work\ata\configured\run2`) so the X14 / BETA2-AUD-05 tests that read the
        beta.2 configured run do not skip.
   3. Sanitize: `python tools/sanitize_junit.py <logs>\sanitized <logs>\<group>.xml …`. OUT_DIR must be new or empty.
      Exit 0 is required.
   4. Import: `python docs/v1.4.0-beta.3/make_registers.py --import-junit <logs>\sanitized <logs>\collect.txt <group1>
      <group2> …`. It must print `COMPLETE`. `INCOMPLETE: …` names the missing or uncollected nodes; re-run those
      groups.
   5. Set `SUITE_COUNTS = "N unique nodes: a passed, b declared skips, c xfailed, d failed"` with the printed numbers
      (b = every skipped node, d = failed + error).
   6. The gate needs c = d = 0 and every skip declared in `DECLARED_SKIPS` (exact reason). Any other skip is either
      fixed by running the test, or the owner declares it.
3. **Kit.**
   1. Run the frozen portable kit of the candidate (clean build).
   2. `python docs/v1.4.0-beta.3/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>`.
      `environment.json` must name a frozen `SX-ACC-1.4.0b3-1` run with build exactly `1.4.0 (commit <hex>)` of
      FINAL_COMMIT, and the zip must hold `summary.md`.
   3. Set `KIT_RESULT = "Overall PASS <pass>/<total> …"`, or `Overall FAIL …` when it failed. The gate needs PASS.
4. **ATA.**
   1. `tools\ata_configured\run_configured_suite.bat <env.bat> <new out folder> [<pinned tree>]` with
      `ATA_REQUIRE_FROZEN=1`.
   2. `python docs/v1.4.0-beta.3/make_registers.py --import-ata <out folder>`. It copies the published files to
      `docs/v1.4.0-beta.3/final_evidence/ata/`.
   3. Set `ATA_RESULT = "<passed>/<total> passed, …"`. The gate needs `recon.json` ACCOUNTED and qualifying.
5. **Other constants.**
   - `IDLE_BENCH_OUTCOME`
   - `AUD23_05_STATUS` (CLOSED / CORRECTED_PENDING_VERIFICATION / OPEN)
   - `AUD23_03_RERUN`
   - `README_STATUS`: "done" only once README.md carries every marker outside comments
   - `G25_DISPOSITION` / `G27_DISPOSITION`: `("COVERED", "")` only with the evidence, or
     `("ACCEPTED_DECISION", "<owner approval in words, e.g. 'owner approval of <date>: …'>")`. An empty or TBD text
     keeps the gate OPEN.
6. **Audit folder.** Create `docs/v1.4.0-beta.3/audit/` with the sanitized internal-audit and re-audit closure records.
   B3-REQ-E2 stays OPEN until it exists. B3-REQ-E2 is not part of the gate.
7. **Generate.**
   1. `python docs/v1.4.0-beta.3/make_registers.py`. Its first line must end `COMPLETE`; otherwise it lists what is
      missing. B3-REQ-G1 reads CORRECTED_PENDING_VERIFICATION only with "evidence problems: 0 []".
   2. Commit:
      - `evidence_inputs/suite_nodes_<c7>.csv`
      - `evidence_inputs/kit_results_<c7>.csv`
      - `evidence_inputs/imports_<c7>.json`
      - `final_evidence/ata/*`
      - the eight CSVs
      - the generator
   3. Run `tests/test_b3_docs.py`, `tests/test_b3_fxd.py` and `tests/test_b3_fxf.py`. They pass before and after this
      procedure.
   4. Editing an imported file afterwards makes the evidence incomplete until it is re-imported. Re-importing replaces
      that import's record.

## Test commands run (one at a time; `E:\sx_b3_work\t_fxf.bat`-style runners, outputs in `fxf\w\` / `fxf\evid\`)
| Command | Result |
|---|---|
| `tests\test_b3_docs.py` | 8 passed |
| `tests\test_b3_fxd.py` | 11 passed |
| `tests\test_b3_fxf.py` | 5 passed |
| `tests\test_b3_fxf_evid.py` | 8 passed |
| `tests\test_b3_fxb.py` | 17 passed |
| `tests\test_b3_evid.py` | 22 passed |
| `tests\test_b2_ata.py` | 23 passed |
| `tests\test_b2_fix.py -k aud_0` | 26 passed, 13 deselected |
| qa adapter `test_v090 / test_x16 / test_x17 / test_x18 / test_launcher_selection` (`fxf\evid\qa.bat`) | 80 passed, 38 skipped (evidence zips / PowerShell env not set, as at FXD) |
| red: `tests\test_b3_fxf.py` with `FXD_TREE=E:\sx_b3_aud3` | 1 failed, 4 errors (`fxf\red\red_test_b3_fxf_on_fef4274.out`) |
| red: `tests\test_b3_fxf_evid.py` with the tools of fef4274 | 8 failed (`fxf\evid\red\red_test_b3_fxf_evid_on_fef4274.out`) |

## Functions touched outside the obvious area (merge risk)
- `make_registers.py`:
  - `DECLARED_SKIPS` and the `Evidence` class (`__init__`, `gate_problems`)
  - `import_junit` (new signature) with its new helpers `_junit_key`, `_collected` and `RANK`
  - `import_kit`, `_import`
  - `approved`, `gate_state` / `gate_row` (new `evidence` argument), `build_trace`, `build_crosswalks` (PARAM branch)
  - `B3_REAUDIT2` / `audit_rows`
- `tests/test_b3_fxd.py`: `Sim` (`patched`, `run`, `_junit`, `_kit`, `_base_suite`) and the gate assertions of `ra_13`.
- `tests/test_b3_docs.py`: `_imported`, `_evidence_passes`, and the gate test.
- `tools/sanitize_junit.py`: `_short83`, `_norm`, `_decoded`, `Sanitizer.sanitize` / `scan`, `main` → `main` + `_run` +
  `_refuse`.
- `tools/ata_configured/subtest_declaration.py`: `_literal`, `_description`, `_Count`, `_module`.
- `tools/ata_junit_reconcile.py`: `reconcile` (subtest and console sections).
- `tools/ata_configured/run_configured_suite.bat`: the first `del` line.

## Kit suggestions
None. These are evidence tools and generator rules, not portable application behaviour.

## Open issues / owner decisions
- **Skips the gate now requires the integrator to clear.** With RB-03, every skip in the final suite must be declared.
  Undeclared beta.2 skips:
  - `tests/test_a6_ata.py` candidate runtime: run it with `ATA_CANDIDATE_PORTABLE_DIR` / `ATA_PORTABLE_ZIP` set.
  - any environment-dependent skip of the final run.

  Each such skip needs either a run that executes the test or an owner-approved entry in `DECLARED_SKIPS`.
- **X14** cites `tests/test_b3_evid.py` tests that skip without `E:\sx_b2_work\ata\configured\run2` (or `B2FIX_RUN2`).
  A skip there now keeps the gate OPEN, so the folder must be present for the final run.
- **Real kit zip.** `summary.md` is required at import. The real kit writes it into the results zip
  (`acceptance/__init__.py`), but this is not yet verified against a real beta.3 results zip.
