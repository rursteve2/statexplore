# Beta.3 workstream EVID: evidence accounting and evidence inputs

Branch `b3/evid` (base c87f3f9). Scratch and raw outputs are in `E:\sx_b3_work\evid\` (private).
Tests: `tests/test_b3_evid.py` (22 tests). Synthetic data only.

| Item | Status |
|---|---|
| 1. BETA2-AUD-05 (decision 5): parent / subtest accounting | fixed pending verification |
| 2. Sanitized Beta.2 raw JUnit | fixed pending verification (evidence input produced) |
| 3. AUD23-03 reviewer controls and runner | fixed pending verification (Beta.2 source 11/11 PASS; the integrator reruns it on the beta.3 zip) |
| 4. Stale documentation placeholders | fixed pending verification (review CSV; live docs fixed; errata for historical docs) |

## 1. BETA2-AUD-05: parent / subtest accounting (correction request decision 5)

**What changed**

- `tools/ata_junit_reconcile.py`:
  - **Historical archives.** An archive is historical only when the content digests of its XML and console are in the
    closed list `HISTORICAL_ARCHIVES` (SHA-256, CRLF read as LF so a checkout does not change it). A flag, a label or
    the archive's own description never makes an archive historical (lessons.md, "Process evidence must be validated").
    The four registered runs are:
    - Beta.1 configured run, `adapter_env.*`, non-verbose;
    - Beta.2 run2, verbose with only the summary total;
    - Beta.2 final qualification run, verbose with only the summary total;
    - Beta.2 final qualification repeat, verbose with only the summary total.
  - **Non-verbose historical archive.** `subtest_status = UNVERIFIABLE` (P4) and `subtests = None`. The header residual
    (15 for Beta.1) is reported as `unverifiable_subtest_residual`. It is attributed to the parents named in a
    declaration, where the count can be the word `UNVERIFIABLE`. A stated number must agree with the residual, or the
    run is rejected. No count is invented and no log is rewritten.
  - **Verbose summary-only historical archive.** The status is "TOTAL VERIFIED, PER-PARENT UNVERIFIABLE": the total
    comes from the console summary, but which parent each subtest belongs to cannot be checked.
  - **Current run (everything else).** A run with subtests must have a per-parent record. That is either
    `--subtest-record` (JSON from the new plugin) or per-subtest console lines. The run is REJECTED, with a named reason,
    when any of these fails:
    - an entry or the whole record is malformed or truncated (the `count` field must match the entries);
    - a parent is not a testcase;
    - a (parent, subtest id) pair is duplicated;
    - the recorded passed / failed subtests do not equal the summary and the implied failed count;
    - the records do not equal the header's excess over the testcases;
    - a failed subtest sits under a passed testcase;
    - a declaration file's per-parent expected counts do not equal the records exactly (`UNVERIFIABLE` is refused
      for a current run);
    - `--historical` is asserted for an unregistered archive.
  - Pre-existing gap fixed: real pytest 9 shows a failed unittest subTest only in the `-r` short summary
    (`SUBFAILED(n='b') <node> - ...`). The verbose comparison now reads that form too.
- New `tools/ata_configured/sx_subtest_record.py`: a pytest plugin that writes one record per subtest call report
  (parent node id, description, outcome; schema `sx-subtest-record/1`). It only observes and never changes an outcome.
- `tools/ata_configured/run_configured_suite.bat`:
  - loads the plugin (`PYTHONPATH` = the runner folder for the pytest step only) and writes `OUT\subtests.json`;
  - reconciles with `--subtest-record ... --current`.
- **Adapter.** The adapter is unchanged: 0.9.0, ATA-CONTRACT-1.8.0, and no file under `qa/ata_adapter/controller` or
  `qa/ata_adapter/tests` changed, so no version bump is needed. Only its README gained a paragraph.
- `tests/test_b2_ata.py` (existing test inputs, not assertions): the shared synthetic console now contains the three
  per-subtest lines. The failing-subtest variant drops the one line that becomes SUBFAILED. Both tests encoded the
  summary-only acceptance that decision 5 removes, and every assertion is unchanged.

**Tests** (`tests/test_b3_evid.py`)

- `test_beta2_aud_05_b3_current_run_reconciles_every_parent`: positive control, the failed-subtest case and the
  no-subtest case.
- `test_beta2_aud_05_b3_inconsistent_current_evidence_is_rejected[...]`: 12 tamper cases.
  - Count mismatch: 3 declared, 2 recorded.
  - Missing subtest.
  - Duplicated subtest id.
  - A parent that is not a testcase.
  - A failed subtest under a passed testcase.
  - A truncated record.
  - A record with an unknown field.
  - A record that is not JSON.
  - An inflated header.
  - An `UNVERIFIABLE` declaration in a current run.
  - A summary with no per-parent record (accepted by beta.2).
  - A current run relabelled historical.
- `test_beta2_aud_05_b3_historical_non_verbose_archive_is_unverifiable_not_counted`: the real Beta.1 archive gives
  UNVERIFIABLE with residual 15. A wrong stated total (16) is rejected, a missing declaration is still unaccounted, and
  the raw file hashes are unchanged.
- `test_beta2_aud_05_b3_historical_mode_cannot_be_borrowed`: each of these gives REJECTED:
  - `--current` on the registered archive;
  - one edited console byte together with `--historical`;
  - the registered console paired with another XML.

  The check also confirms that CRLF / LF conversion keeps the archive's identity.
- `test_beta2_aud_05_b3_beta2_verbose_runs_total_verified_per_parent_unverifiable`: uses the private real run2 and
  skips if it is absent.
- `test_beta2_aud_05_b3_real_pytest_run_with_the_record_plugin`: an end-to-end real pytest 9 run with subTest loops
  is RECONCILED with the exact per-parent split. A deleted or duplicated record, or a run without a record, is
  REJECTED.
- `test_beta2_aud_05_b3_configured_runner_records_and_reconciles_subtests` (Windows): the real
  `run_configured_suite.bat` on a fake adapter tree with subTest loops writes `subtests.json` and reports ACCOUNTED /
  RECONCILED.

**Red / green**

- Red on beta.2: `E:\sx_b3_work\evid\red_beta2_test_b3_evid.out`. The test file was run with the beta.2 tools from
  `E:\sx_b2_bld` via `red\red.bat`. All 18 AUD-05 tests fail:
  - the summary-only case was ACCOUNTED with no reason;
  - the beta.2 runner reports `subtests {...} (console)` with no record;
  - the other cases fail on the missing per-parent accounting API.

  The 4 non-AUD-05 tests pass. They are regression guards: the AUD23-03 probe on beta.2 src is expected to pass.
- Green: `E:\sx_b3_work\evid\green2.out` (22 passed).

**Residual.** The Beta.1 counts (11 + 4) from the Beta.2 controlled re-execution remain a separate observation and
are not used as verified counts of the archive. Its P4 classification follows decision 5.

## 2. Sanitized Beta.2 raw JUnit

**What changed**

- New `tools/sanitize_junit.py`. It replaces:
  - the computer name, with `<host>`;
  - the user profile and any `Users\<name>\` folder, with `<user>`;
  - this run's temp roots, with `<TEMP>`.

  It also removes the testsuite `hostname` attribute. In JUnit files the placeholders are XML-escaped
  (`&lt;user&gt;`) so the copy stays well-formed; this is a defect found and fixed by the test. The identity is read
  from the environment and is never printed or written.
- What the tool verifies:
  - **Positive control first:** a planted profile path, user folder, computer name and hostname attribute must be
    detected by both scanners and removed.
  - **Scanners:** the build privacy scanner (`packaging/build.py` `identity_patterns` / `_scan`) and the beta.2
    final-evidence scanner (`make_final_evidence.py` `BAD`) must report no hit.
  - **Identity:** the per-testcase (node id, outcome, type, time) is identical, and so is every testsuite attribute
    other than hostname.
  - **Consoles:** the line count and the pytest summary line are unchanged.
  - **Counts:** they equal `suite_groups_8f8621a.csv`.
  - **Originals:** their SHA-256 values are unchanged.
- Output: `docs/v1.4.0-beta.3/evidence_inputs/beta2_junit/`.
  - The final set is the XML and console log of f2_g1–g5, f3_g6, f2_g7 and f2_g8 (16 files).
  - f2_g6 is excluded: it was superseded by f3_g6 on 8f8621a, per `make_final_evidence.py` GROUPS / EVIDENCE.md §2.
  - `MANIFEST_beta2_junit.csv` lists group, kind, commit, original and sanitized SHA-256, counts,
    `node_ids_identical` and `groups_csv_match`.
  - `SHA256SUMS.txt` covers the folder.
  - `.gitattributes` gains `docs/v1.4.0-beta.3/evidence_inputs/** -text`, which freezes the bytes.
- Results: 3,889 testcases in total. All 8 groups match (`groups_csv_match yes`). Node ids and outcomes equal
  `docs/v1.4.0-beta.2/evidence_inputs/suite_nodes_8f8621a.csv` exactly. The originals in `E:\sx_b2_work\logs` were
  unchanged (`E:\sx_b3_work\evid\originals_before.sha256`, all 16 OK).
- Replacements:
  - computer name in hostname: 8 times, then the attribute was removed;
  - user profile: 4 times in the console logs (statsmodels / scipy warning paths);
  - the synthetic `Probeuser` node ids were kept.
- An independent WSL grep for the computer name, the user name and the e-mail handle over
  `docs/v1.4.0-beta.3`: 0 hits. The positive control (the original g1 XML) has 1 hit.

**Tests**

- `test_b3_evid_beta2_sanitized_junit_reconciles_with_the_published_suite_evidence`
- `test_b3_evid_sanitize_junit_tool_controls`: uses a synthetic identity and a sanitizer that leaves the identity in
  place, which is refused.

**Raw output:** `E:\sx_b3_work\evid\sanitize_beta2.out`.

## 3. AUD23-03 controls

- The reviewer's files were copied unmodified into `docs/v1.4.0-beta.3/evidence_inputs/aud23_03/original/` and
  `.../beta2/`, with `SHA256SUMS.txt`:
  - probe `4c467cf3…`;
  - Beta.2 probe `e5182055…`;
  - results `187980a3…` (both result files are identical).
- New `tools/run_aud23_03.py <source.zip> <expected_sha256> <root_prefix> [--out]`. It works as follows:
  - it checks the original probe's SHA-256;
  - it replaces only the Beta.1 hash literal and the `'statexplore-1.4.0-beta.1/'` root literal, each exactly once;
  - it runs the result in a fresh `python -I` with the archive as argv[1];
  - it writes JSON with the probe, substituted-probe and archive digests, the exit code and the 11 checks.
- Self-check: substituting the Beta.2 values reproduces the reviewer's `Verify_AUD23_03_Beta2.py` byte for byte. This
  proves nothing else is changed.
- Beta.2 rerun: `E:\sx_b2_work\release\statexplore-1.4.0-source.zip` (`02a6558d…`, root `statexplore-1.4.0/`) gives
  **11/11 PASS**. The checks are identical to the reviewer's Beta.2 results. The result is kept in
  `evidence_inputs/aud23_03/beta2_source_rerun_results.json`; raw output is in
  `E:\sx_b3_work\evid\aud23_03_beta2.out`.
- **Integrator:** rerun on the final zip with
  `python tools\run_aud23_03.py <statexplore-1.4.0-source.zip> <its sha256> statexplore-1.4.0/ --out ...`.
- Tests:
  - `test_aud23_03_inputs_are_the_reviewer_bytes_and_beta2_rerun_is_11_of_11`.
  - `test_aud23_03_original_probe_passes_on_the_working_tree`: the original logic runs on a zip of this tree's `src` plus
    the probe's fixture. Negative controls: a wrong hash fails, and an altered probe is refused.
- No red: the probe passes on beta.2, as the reviewer reported. The in-suite test is a regression guard.

## 4. Stale documentation placeholders

- `docs/v1.4.0-beta.3/STALE_PLACEHOLDER_REVIEW.csv` (file, line, text, match, verdict, action) has 350 rows. They
  come from a pattern scan and a check that every backticked file reference exists, across:
  - `README.md`, the beta.2 release notes, `docs/DEVELOPER.md`, `docs/architecture.md`;
  - every `docs/v1.4.0-beta.2/*.md` and `make_*.py`;
  - the `qa/ata_adapter` `.md` files;
  - `tools/*.py` / `*.bat`.

  Scanner and classifier: `E:\sx_b3_work\evid\stale\scan.py`, `mkcsv.py`.
- **Fixed (live docs).**
  - `qa/ata_adapter/README.md` gained the beta.3 subtest-accounting paragraph.
  - `tools/ata_configured/env_template.bat` now names Beta.2 and Beta.3 as candidates (adapter 0.9.0 unchanged).
- **Errata (historical docs are not edited).**
  - The release notes left the BETA1-AUD-03 / -06 impact "to be determined"; it is P3 in the register.
  - Several "pending" states that were actually done:
    - WS_ATA "frozen re-run pending" (done);
    - WS_PERF "Beta.2 pending" (inventory verified);
    - WS_KIT "pyproject 1.4.0b1" (now 1.4.0);
    - WS_VAL "pending the C-08 crosswalk" (done);
    - the register text "matched run pending" (LOADED runs done; the idle run is still open).
  - WS_FIX_NOTES points to `audit2/BETA2_REAUDIT_REPORT.md`; the published path is `audit/`.
  - EVIDENCE "No JUnit XML is published" and "AUD23-03 controls not supplied" are superseded by beta.3.
  - The BETA2-AUD-05 residual is P3 in the register and WS_FIX_NOTES but P4 in EVIDENCE.md and the release notes.
- **Not stale.** Status vocabulary, template text, release assets named elsewhere with their SHA-256, run-time output
  file names, Rev4 package paths and private scratch paths.
- **For the integrator.**
  - README lines 12, 21, 28, 60, 257 and 796 still say candidate beta.2.
  - Add to "New in beta.3": per-parent subtest accounting, the sanitized Beta.2 JUnit and the AUD23-03 rerun.
  - In the registers: change the BETA2-AUD-05 residual to P4 UNVERIFIABLE, and change 45C-D06 "matched run pending".
  - One unresolved reference: the contracts README cites `logs/glm_convergence_analysis.txt`, which is not in the
    repository. The contracts folder is frozen, so this is information only.

## Commands run (Windows venv, `t_evid.bat`)

| Command | Result |
|---|---|
| `tests\test_b3_evid.py` | 22 passed |
| `tests\test_b2_ata.py` | 23 passed |
| `tests\test_b2_fix.py -k aud_04` | 2 passed |
| `tests\test_b2_fix.py -k aud_05` | 6 passed, including the real run2 positive control |
| `tests\test_b2_fix.py -k aud_06` | 1 passed (real runner, real Python 3.13) |
| `tests\test_b2_fix.py -k ra_04` | 2 passed |
| `qa\ata_adapter\tests\test_v090.py` | 12 passed, 4 skipped (ATA_* archives not set) |
| Red: `red\red.bat` (beta.2 tools) | 18 failed, 4 passed |

## Functions touched outside the obvious area (merge risk)

- `tools/ata_configured/run_configured_suite.bat`: the pytest step and the reconcile line. This file is shared with
  whoever runs the configured ATA suite.
- `.gitattributes`: one line added.
- `qa/ata_adapter/README.md`: a documentation paragraph. The ATA kit copies this README into `adapter_source/`, so the
  kit bytes change; the adapter code and version do not.
- `tests/test_b2_ata.py`: the synthetic console fixture (see item 1).

## For the acceptance kit / configured ATA run (integrator)

- The beta.3 configured run must use the updated runner. `subtests.json` is part of the run output, and `recon.txt`
  should read `ACCOUNTED (QUALIFICATION RUN)` with `subtest_status RECONCILED` and 15 subtests split 11 + 4 (nc18 /
  x14).
- Publish `subtests.json` with the ATA final evidence. It holds node ids only; run the scanner anyway.
- Possible portable kit checks:
  - the reconciler rejects a summary-only subtest run;
  - the original AUD23-03 probe (via `run_aud23_03.py`) passes on the shipped source zip.

## Open issues / owner decisions

- None new. The decision-5 P4 classification is applied as instructed.
- Not run here: the full configured ATA suite with the new runner (heavy; the integrator's run).
