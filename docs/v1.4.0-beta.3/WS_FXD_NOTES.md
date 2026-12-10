# Workstream FXD — corrections for the beta.3 re-audit (registers and EVID tools)

Base: `dev/beta3` f5d1337 (branch `b3/fxd`). Findings: the beta.3 re-audit report
(`E:\sx_b3_work\aud2\BETA3_REAUDIT_REPORT.md`, private) and its reproductions (`aud2\docs\`, `aud2\evid\`).
Raw outputs of this workstream: `E:\sx_b3_work\fxd\` (private scratch; written `fxd\` below).

Red runs: the new tests were run against the AUDITED tree f5d1337 (`E:\sx_b3_aud2`, read-only) with
`FXD_TREE=E:\sx_b3_aud2` (`fxd\red\red.bat`). The corrected code did not exist at beta.2, so beta.2 is not the red
baseline here.

## Items

### BETA3-RA-03 (P3) — skipped / xfailed evidence read "executed and passed"
- **Changed:** `docs/v1.4.0-beta.3/make_registers.py` `Evidence.problems` / `Evidence.check`. Each cited `tests/` pattern
  (after the beta.2 shorthand expansion) must match nodes, have at least one PASSED node, and every matched node must be
  PASSED. A skip is accepted (never counted as a pass) only when listed in `DECLARED_SKIPS` with its exact reason (today
  the six by-design `bad6` / `bad7` parametrizations cited by X07, "mu exists only for the one-sample test"). xfailed
  never counts. The suite import now records each node's skip / xfail reason.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_03_skipped_or_xfailed_source_evidence_is_not_a_pass`.
- **Red / green:** `fxd\red\red_test_b3_fxd_on_f5d1337.out` (one skipped C23 node: no row lost COVERED);
  `fxd\green_fxd.out`; simulation s1 / s2 / s3 / s3b / s3c (`fxd\sim\sim_final_out.txt`).
- **Status:** fixed pending verification.

### BETA3-RA-04 (P3) — carried kit checks never re-checked
- **Changed:** `Evidence.kit_cells` and `problems`: every pattern in the carried `kit_checks` / `b2_kit_checks` cells
  (`55.L.partial.* (2/2 PASS)`) is re-evaluated on the imported beta.3 kit results; the matched count must equal the
  cited count (all 103 cited patterns match the b3-1 contract with exactly their cited counts) and every match must PASS.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_04_carried_kit_checks_are_rechecked_on_the_beta3_kit_run`.
- **Red / green:** red file (one failed `55.L.partial.*` check: every row stayed COVERED); simulation s4 / s4b.
- **Status:** fixed pending verification.

### BETA3-RA-05 (P3) — honest evidence could not cover the 21 ATA-only rows
- **Format found:** the configured runner (`tools/ata_configured/run_configured_suite.bat`) writes `nodes.csv`,
  `recon.json`, `recon.txt`, `run_mode.txt`, `collect.txt`, `py313_unittest.txt`, `archives_sha256.txt`, `subtests.json`
  and `subtests_expected.csv` to its out folder. Beta.2's `make_final_evidence.py` copied the privacy-safe ones to
  `final_evidence/ata/` (never the XML, the console or `ata_env.txt`); the beta.2 generator read `nodes.csv`.
- **Changed:** new `--import-ata <out folder>` (`import_ata`). Accepted only when `recon.json` is a qualification-mode
  reconciliation (`run_mode.txt` `MODE=QUALIFICATION:`) whose only possible reason is the `--require-pass` rejection of
  failed nodes (kept as facts: exactly the rows citing them become PARTIAL); `subtest_status` RECONCILED or NONE; no
  `REJECTED:` line added by the runner itself (declaration, collection, second interpreter); `nodes.csv` equal to the
  reconciled testcases. The published files pass the beta.2 privacy patterns and are copied to
  `docs/v1.4.0-beta.3/final_evidence/ata/`. The source check runs only for cited `tests/` patterns; adapter patterns use
  the beta.2 `ata_match` on the imported nodes and must all be PASSED.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_05_configured_ata_run_is_imported_and_checked`.
- **Red / green:** red file (all-pass import: 21 PARTIAL); simulation s0 (all COVERED), s5 (one failed adapter node:
  only NC01 loses COVERED).
- **Status:** fixed pending verification.

### BETA3-RA-06 (P3) — the gate excluded G25 / G27
- **Changed:** `gate_state` (used by `gate_row`) counts every crosswalk row. G25 / G27 pass only as COVERED (their cited
  evidence is still checked: a COVERED parameter row with a failure becomes PARTIAL) or ACCEPTED_DECISION
  (owner-approved). AUD23-05 and every other open P3 count through the defect register.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_06_gate_counts_g25_g27_and_aud23_05`;
  `tests/test_b3_docs.py::test_b3_docs_gate_row_is_derived_from_the_registers` (recomputed independently).
- **Red / green:** red file; `fxd\red\red_test_b3_docs_on_f5d1337.out` (the new gate test fails on f5d1337);
  simulation s7 / s8.
- **Status:** fixed pending verification.

### BETA3-RA-13 (P4) — register guards
- **Generator:** a row is COVERED only when the evidence is COMPLETE (`Evidence.why` empty): `FINAL_COMMIT` is a full
  40-hex commit (anything else, e.g. `TBD`, is refused by `main`; B3-REQ-E5 uses the same test); the import record
  `evidence_inputs/imports_<commit7>.json` names this commit and the exact sha256 of the suite / kit / ATA files (a file
  edited after import is not complete); the suite has nodes of exactly the `tests/test_*.py` files that define tests;
  the kit holds exactly the contract checks; `SUITE_COUNTS`, `KIT_RESULT`, `ATA_RESULT` state the imported counts. A
  partial import gives PENDING_FINAL_EVIDENCE or PARTIAL, never COVERED. The kit import requires `environment.json` to
  name a frozen run of FINAL_COMMIT under `SX-ACC-1.4.0b3-1`. Gate: a defect is open unless its status is exactly
  CLOSED / ACCEPTED_DECISION / CORRECTED_PENDING_VERIFICATION; an open defect without a P grade ("HIGH (systemic audit
  class)", blank) blocks; "p3" is P3. `readme_state()` ignores HTML comments; `README_STATUS = "done"` no longer
  overrides a missing marker.
- **Test:** `tests/test_b3_docs.py` recomputes every COVERED row from the imported files and the row's own citation
  cells (not from its disposition), recomputes the gate fail-closed, and reads errata from the defect CSV (an erratum
  excuses exactly its cited id in exactly its historical column of a carried beta.2 row, plus its own sentence).
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_13_partial_or_unbound_evidence_never_gives_covered`,
  `::test_beta3_ra_13_gate_is_fail_closed_and_readme_markers_in_comments_do_not_count`; `tests/test_b3_docs.py`.
- **Red / green:** red file; `fxd\red\probe_docs.out` (all rows hand-set COVERED with FINAL_COMMIT set: passes the
  f5d1337 test, caught by the new one); simulation s6 / s6b / s6c / s6d / s6e / s6f.
- **Limit (stated):** the suite JUnit and the ATA run carry no commit; their binding to FINAL_COMMIT is the integrator's
  import under that commit (recorded in the import record). Someone who rewrites a file AND its import record is caught
  by `test_b3_docs` only where a cited item did not pass.
- **Status:** fixed pending verification.

### BETA3-RA-08 (P4) — the declaration deriver guessed
- **Changed:** `tools/ata_configured/subtest_declaration.py` rewritten: it counts only exactly countable shapes and
  refuses the rest with a named `file:line` (see its docstring): if / try / while / other-with / for-else ancestors,
  break / continue / return / yield, skipTest / pytest.skip / xfail, expectedFailure and parametrize, inheritance and
  mixins, helpers, aliases, receivers other than self, nested definitions, set literals, subtests in modules pytest does
  not collect (helpers, default norecursedirs such as `build/`), invalid source, a missing folder. Source is parsed from
  bytes (BOM and coding cookies as Python reads them). A module-level `need_x = unittest.skipUnless(...)` alias is
  accepted as a class decorator (the real adapter uses one).
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_08_declaration_deriver_refuses_what_it_cannot_count`.
- **Red / green:** red file; the auditor's 36 cases (`aud2\evid\decl_cases`) re-run in this session: none derives a
  wrong count (c00 / c05 / c06 / c17 / c18 / c29 / c30 / c35 give the true count, all others are refused; the latin-1
  file parses). Real adapter tree: nc18 = 11, x14 = 4.
- **Status:** fixed pending verification.

### BETA3-RA-09 (P4) — a `test_`-prefixed folder broke `node_id()`
- **Changed:** `tools/ata_junit_reconcile.py` `node_id(tc, prefix, collected)`: the module split of the classname is the
  one candidate that is a collected node; without the collection list (or when ambiguous) the previous rule applies.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_09_test_prefixed_folder_is_resolved_with_the_collection_list`.
- **Status:** fixed pending verification.

### BETA3-RA-10 (P4) — sanitizer leaks and over-replacement
- **Changed:** `tools/sanitize_junit.py`. The user name is replaced as a token of its own (also right after `\n`, `\t`,
  `%5C`, `\x5c`, `\u005c`; followed by digits; any Unicode case; XML-escaped) and its 8.3 forms (any name prefix,
  multi-digit suffix, hashed form). A name glued to other letters is NOT rewritten (that would change unrelated words):
  a fail-closed residual scan (any case, XML / URL / `\u` escapes decoded, separators and line breaks ignored) refuses
  the run instead. USERNAME / COMPUTERNAME shorter than 5 characters are refused. Everything is sanitized, parsed and
  scanned in memory: on any failure nothing is written (no ParseError traceback).
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_10_sanitizer_replaces_bounded_forms_and_fails_closed`; the earlier
  `test_b3_evid_sanitize_junit_tool_controls` and `test_beta3_aud_11_sanitizer_removes_the_user_name_outside_profile_paths`
  still pass.
- **Red / green:** red file; the auditor's 23 cases re-run on the new tool: `fxd\san\s5_green.out` — no silent leak
  (A1-A3, A5-A8, C1, C2 replaced at exit 0; A4, A9, A10, B7, C3 refused with nothing written; B1-B6, B8-B10 refused as
  too short).
- **Status:** fixed pending verification.

### BETA3-RA-11 (P4) — stale `nodes.csv`; missing declaration traceback
- **Changed:** `run_configured_suite.bat` deletes every output of an earlier run (`nodes.csv`, `recon.json`,
  `recon.txt`, `subtests*`, XML / console, `collect.txt`, ...) right after creating the out folder, before the
  environment is read and before a refused qualification run exits. The reconciler reports an unreadable declaration,
  skips or collection file as a named reason.
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_11_stale_outputs_are_removed_and_a_missing_declaration_is_named`
  (static order check of the batch file + real pytest run); the batch end-to-end test of `test_b3_evid` still passes.
- **Status:** fixed pending verification.

### BETA3-RA-12 (P4) — subtest ids not verified; unmodelled shapes
- **Changed:** the deriver writes an `ids` column (JSON list of the descriptions pytest 9 records: `[msg] (k=repr(v))`,
  enclosing subTest parameters first, `(<subtest>)`, repeats numbered `#2`). The reconciler compares recorded ids per
  parent (passed parent: equal; failed parent: a subset) and, with `--require-subtest-declaration`, requires ids. An
  expected-failure / skipped parent with subtests and a skipped / xfailed subtest are refused by the deriver and named
  once by the reconciler ("outcome shape this accounting does not model"), without contradictory count lines.
- **Verified against the real adapter:** the two real subTest parents run with the plugin (`fxd\realids\run.out`, 15
  subtests) record exactly the derived ids (`fxd\realids\compare.out`: True).
- **Tests:** `tests/test_b3_fxd.py::test_beta3_ra_12_subtest_ids_are_verified_against_the_source`;
  `tests/test_b3_fxb.py::test_beta3_aud_03_real_beta2_run_with_forged_splits` updated (records carry the derived ids).
- **Status:** fixed pending verification.

### AUD-13 residuals / RA-14 (P4) — stale statements in this workstream's files
- **Changed:** `make_registers.py` B2-STAT-D03 rationale, B3-REQ-D2 gaps and the MULTINOM-FIT-RULE-2 note no longer list
  "converged under complete separation" as open (separation is flagged `multinom.fit.separation`, BETA3-AUD-02);
  `qa/ata_adapter/launcher/Run_ATA_Pilot.ps1` line 1 comment and the folder-picker label, and the `build_kit.py` KIT
  comment no longer say Beta.2 kit / Beta.2 portable.
- **Erratum (WS_FXB_NOTES.md, AUD-05 paragraph, line 49):** it names open P3 "AUD23-05, BETA3-AUD-01, -02, -06"; at
  f5d1337 the register had one open P3 (AUD23-05; FXA's rows are CORRECTED_PENDING_VERIFICATION). Recorded here; the
  FXB notes are left as written.
- **Left for others:** `core/registry.py:690 / 694` (FXC), `packaging/acceptance_kit/README.md:90` and the release notes
  (integrator / FXC). The release-notes sentence "COVERED only if its named evidence ran and passed" (`:193-195`) is
  now true. `{{PENDING}}` placeholders and the integrator constants are unchanged.
- **Status:** fixed pending verification (listed exceptions: other owners).

## Register rows added
`B3_REAUDIT` in `make_registers.py`: BETA3-RA-03, -04, -05, -06, -08 … -13 (CORRECTED_PENDING_VERIFICATION, notes this
file). **Integrator:** add the other workstreams' re-audit findings (RA-01, -02, -07, -14 outside this generator, -15) to
the same list.

## Simulated full import (synthetic evidence, scratch only)
`fxd\sim\sim.py` (`python3 sim.py /mnt/e/sx_b3_fxd <out>`) copies the generator inputs to a scratch tree, builds
synthetic group JUnit XML (the beta.2 node list plus every test of the current tree, all passed except the beta.2
by-design skips), a synthetic kit results zip (every contract check) and a synthetic configured ATA out folder (the
beta.2 node list), and runs the generator's OWN `--import-junit` / `--import-kit` / `--import-ata`. The rows each change
should affect are computed independently (frozen beta.2 matchers on the raw citation cells). Result
`fxd\sim\sim_final_out.txt`: 27 / 27 expectations met.
- all-pass (G25 COVERED, G27 ACCEPTED_DECISION, AUD23-05 CLOSED): every row COVERED, gate CORRECTED_PENDING_VERIFICATION;
- one skipped / one xfailed / one failed source node (first C23 test): exactly C23 and both A-02 rows PARTIAL, gate
  OPEN; a skipped carried node: exactly ATA-W03; a declared-skip node with another reason: exactly X07;
- one failed carried kit check (`55.L.partial.status`): exactly the 5 COVERED rows citing it PARTIAL; G27 keeps its
  owner disposition and names the failure; one failed B3 kit check: exactly C23 / A-02;
- one failed ATA node (nc01): exactly NC01 PARTIAL, gate OPEN;
- partial imports (no ATA; suite only; no suite), SUITE_COUNTS not matching, a test file missing from the suite: no row
  COVERED, gate OPEN; FINAL_COMMIT `TBD`: refused;
- G25 PENDING, AUD23-05 OPEN: gate OPEN, the row named.
The same scenarios (fewer) run in `tests/test_b3_fxd.py`.

## Integrator procedure (final evidence import)
Run from the repository root of the final tree with the project venv (`python` below).
1. Set `FINAL_COMMIT` in `docs/v1.4.0-beta.3/make_registers.py` to the full 40-hex build commit of the candidate (the
   imports are bound to it and refused before it is set).
2. **Suite:** run the full source suite at FINAL_COMMIT with one JUnit XML per group (`--junitxml=<logs>\<group>.xml`),
   then `python docs/v1.4.0-beta.3/make_registers.py --import-junit <logs dir> <group1> <group2> ...`
   It writes `evidence_inputs/suite_nodes_<commit7>.csv` (node, group, outcome, skip / xfail reason; refused on a
   duplicate node, an empty group or a privacy-pattern hit) and prints the counts. Set
   `SUITE_COUNTS = "N unique nodes: a passed, b declared skips, c xfailed, d failed"` with exactly those numbers
   (b = every skipped node, d = failed + error); text may follow.
3. **Kit:** run the frozen portable kit of the candidate, then
   `python docs/v1.4.0-beta.3/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>`
   (refused unless `environment.json` names a frozen `SX-ACC-1.4.0b3-1` run of FINAL_COMMIT). Set
   `KIT_RESULT = "Overall PASS <pass>/<total> ..."` (or `Overall FAIL ...`) with the imported numbers.
4. **ATA:** run `tools\ata_configured\run_configured_suite.bat <env.bat> <out folder> [<pinned tree>]` with
   `ATA_REQUIRE_FROZEN=1`, then `python docs/v1.4.0-beta.3/make_registers.py --import-ata <out folder>`
   (copies the published files to `docs/v1.4.0-beta.3/final_evidence/ata/`). Set
   `ATA_RESULT = "<passed>/<total> passed, ..."`.
5. Set the other constants: `IDLE_BENCH_OUTCOME`, `AUD23_05_STATUS` (CLOSED / CORRECTED_PENDING_VERIFICATION / OPEN),
   `AUD23_03_RERUN`, `README_STATUS` ("done" only once README.md carries every marker outside comments),
   `G25_DISPOSITION` / `G27_DISPOSITION` (`("COVERED", "")` only with the evidence, or
   `("ACCEPTED_DECISION", "<owner approval>")`; anything else keeps the gate OPEN).
6. `python docs/v1.4.0-beta.3/make_registers.py` — its first output line must end `COMPLETE`, otherwise it lists what is
   missing. Commit `evidence_inputs/suite_nodes_<commit7>.csv`, `kit_results_<commit7>.csv`, `imports_<commit7>.json`,
   `final_evidence/ata/*` and the eight CSVs; run `tests/test_b3_docs.py` (it recomputes every COVERED row and the gate
   from these files). Re-importing replaces that import's record; editing an imported file afterwards makes the
   evidence incomplete (no COVERED row) until it is re-imported.

## Test commands run (one at a time; `E:\sx_b3_work\t_fxd.bat <label> <args>`)
| Command | Result | Output |
|---|---|---|
| `tests\test_b3_docs.py` | 8 passed | `fxd\green_docs.out` |
| `tests\test_b3_fxd.py` | 11 passed | `fxd\green_fxd.out` |
| `tests\test_b3_evid.py` | 22 passed | `fxd\green_test_b3_evid.out` |
| `tests\test_b3_fxb.py` | 17 passed | `fxd\green_test_b3_fxb.out` |
| `tests\test_b2_ata.py` | 23 passed | `fxd\green_test_b2_ata.out` |
| `tests\test_b2_fix.py -k aud_0` | 26 passed, 13 deselected | `fxd\green_test_b2_fix_aud0.out` |
| qa adapter `test_v090 / test_x16 / test_x17 / test_x18 / test_launcher_selection` (`fxd\qa.bat`) | 80 passed, 38 skipped (evidence zips / PowerShell env not set) | `fxd\green_qa_adapter_launcher.out` |
| red: `tests\test_b3_fxd.py` with `FXD_TREE=E:\sx_b3_aud2` | 11 failed | `fxd\red\red_test_b3_fxd_on_f5d1337.out` |
| red: `test_b3_docs.py` on f5d1337 | 1 failed (gate), 7 passed | `fxd\red\red_test_b3_docs_on_f5d1337.out` |

## Functions touched outside the obvious area (merge risk)
- `make_registers.py`: `Evidence` (rewritten: `check`, `kit_cells`, `problems`, `complete`), `build_crosswalks`,
  `gate_state` / `gate_row`, `readme_state`, `audit_rows` (+ `B3_REAUDIT`), imports (`import_junit`, `import_kit`,
  `import_ata`, `_record`, `_privacy`), `main`; texts of B2-STAT-D03 / B3-REQ-D2 / MULTINOM-FIT-RULE-2.
- `tests/test_b3_docs.py` (register tests); `tests/test_b3_fxb.py::test_beta3_aud_03_real_beta2_run_with_forged_splits`.
- `tools/ata_junit_reconcile.py`: `node_id` (+ `_node_id_at`), `read_csv`, `reconcile` (collection list read earlier,
  ids, unmodelled shapes). `tools/ata_configured/subtest_declaration.py` (rewritten; output gains an `ids` column).
  `tools/sanitize_junit.py`: `Sanitizer.__init__`, `sanitize`, `scan`, `main`.
- `qa/ata_adapter/launcher/Run_ATA_Pilot.ps1`, `build_kit.py`: comment / label text only (the QA tree hash pin changes).

## Kit suggestions
None: these are evidence tools and generator rules, not portable application behaviour.

## Open issues / owner decisions
- `DECLARED_SKIPS` holds only the six X07 parametrizations needed by today's citations; a new by-design skip under a
  cited pattern needs an entry (with its exact reason) or the row stays PARTIAL.
- Re-audit forge case 12 (a record parent with an extra leading folder, `evil/qa/ata_adapter/tests/...`, accepted by
  the suffix match in `Roster.resolve`) is not in this workstream's finding list and is unchanged.
