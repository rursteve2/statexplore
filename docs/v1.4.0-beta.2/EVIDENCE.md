# Beta.2 developer evidence (candidate 1.4.0 / beta.2, build 8f8621a)

This file indexes the developer evidence for the consolidated Beta.2 candidate (directive 45C.2 §10). It is not an
acceptance verdict. No requirement is satisfied by a developer pass count alone. Independent qualification (Q1, Q2)
on the same bytes and explicit owner authorization are still required.

Everything listed under `final_evidence/` is a privacy-safe derivative. The raw private originals are retained by the
developer:

- JUnit XML with host names;
- console and environment listings with profile paths;
- the first frozen ATA round.

The permitted transformations are stated in `final_evidence/make_final_evidence.py`. `final_evidence/SHA256SUMS.txt`
lists every file in that folder.

## 1. Build and release files

| Item | Value |
|---|---|
| Build commit (tag `v1.4.0-beta.2`) | `8f8621a4db7aad4091d1f35e258663d3a82660b5`. Later commits on `dev/beta2` change only documentation and tools; the tools commit 146cca9 sets a neutral TEMP in `tools/ata_configured/frozen_pilots.bat`. |
| `_build.json` | `"version": "1.4.0"`, `"candidate": "beta.2"`, `clean = true`, source digest `35799f08a66c883f68e6bde6d7d2e4fe9a98f19ac22eef46c2e40555102720d0` |
| `StatExplore.exe` SHA-256 | `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd` |
| `StatExplore-1.4.0-portable.zip` SHA-256 | `7d5ee9c00243483e853217a17828e4d00a6e2a3da632d6de7550d707ff4b738d` |
| Installer `StatExplore-1.4.0-Setup.exe` | `afe86d67e5e12c271baf84fe1b390104e21c7a1679d7ee1f37dfb92fcc644604`. **Retained privately: not published, not qualified, no stable support claim** (45A-07: stable distribution is Windows x64 portable-only). |
| Acceptance kit, ATA pilot kit, evidence ZIP, source ZIP | `5d6cedd24767bc93810e471b1578d5940aa17a87bb63eac12be568b8074b08d1`, `dff724c94053ce30f286921b977c91a6bbb355bd5496d1715ab3deda7e6020e2`, see the release `SHA256SUMS.txt` (this file is inside the evidence ZIP), `02a6558dfc614feefa61bc6515504f75a9daa2aa10b40328cbb9bec45edb4895` |
| Release `SHA256SUMS.txt` | published with the release assets |
| Candidate R runtime | Inventory equals the pin `622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720`: 8,844 files, 157 packages. The rule `CANDIDATE_INVENTORY_1.4.0-alpha.7` is unchanged and the pinned JSON is not relabelled. |
| Build-time privacy check | 10,555 files and their compressed contents: no builder identity |
| Frozen self-test | `StatExplore.exe --selftest --full`: **OK**. All analyses, the discovery variants, transfer identity, 133 export files (longest full path 191, limit 259), project save / reopen and the R console all pass. Output: `final_evidence/selftest_full_8f8621a.txt`. |
| Change inventory against c311f9b | `final_evidence/change_inventory_c311f9b_8f8621a.csv`: 203 paths: 34 application source, 36 tests, 19 QA adapter, 12 tools / packaging, 1 build metadata, 101 documentation. Each path is classified separately. |

The version label is an owner decision of 2026-12-09 (BETA2-AUD-11): the executable reports 1.4.0, and the candidate
label exists only in `_build.json` / `__candidate__`. Identify the candidate by the build commit and the SHA-256 values
above, not by the version string.

## 2. Final-commit source suite

The suite ran in 8 groups. The 140 test files are listed per group in `final_evidence/suite/suite_groups_8f8621a.csv`.

- Groups f2_g1–g8 ran on d7f7570.
- d7f7570..8f8621a changes only `tests/test_a6_int.py` (B2-INT-02), and its group g6 was re-run on 8f8621a (f3_g6).
- The set is therefore the suite of 8f8621a.

| Result | Count |
|---|---|
| Unique nodes | **3,889** |
| Passed | 3,646 |
| Declared skips | 242 |
| xfailed (strict) | 1: `tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle`, the pin of owner decision B2-STAT-D03 |
| Failed / errors | 0 / 0 |

- Per-node outcomes are in `evidence_inputs/suite_nodes_8f8621a.csv`.
- Every skip has its reason in `final_evidence/suite/suite_skips_8f8621a.csv`:
  - 234 pandas-2-only controls (pandas 3.1.1 is pinned; copy-on-write is always on);
  - 6 "mu exists only for the one-sample test";
  - 1 env-gated candidate-portable test, covered by the configured ATA run;
  - 1 screenshot-only evidence test.
- The group g6 run on d7f7570 had one failure, the B2-INT-02 fingerprint test. It was corrected in 8f8621a, and the
  raw failure is kept privately.

Red results on beta.1 (c311f9b) for every correction are named per ID in the workstream notes:
`WS_ISO_NOTES.md`, `WS_VAL_NOTES.md`, `WS_STAT_NOTES.md`, `WS_HIST_NOTES.md`, `WS_KIT_NOTES.md`, `WS_ATA_NOTES.md`
and `WS_FIX_NOTES.md`.

## 3. Acceptance kit on the frozen portable

Contract `SX-ACC-1.4.0b2-1`: the 276 checks and 12 measurements of b1-1, unchanged, plus case B2 (31 checks).

- **Overall PASS: 307 / 307 mandatory checks**, B2 31 / 31, 12 measurements. Cases: D, I, 55–61, A3, A5, A6, A7, B1
  and B2.
- Results ZIP `StatExplore_v1.4.0_Acceptance_Results_20261209_084430_430.zip`, SHA-256
  `2150edd78da2f0f6258b4f08c4bf69ba40574bfa5122cced63d861bd7dbe5b1f`.
- Its `results.csv`, `measurements.csv`, `summary.md`, `coverage.json` and `environment.json` are in
  `final_evidence/kit/`. The per-check status is also in `evidence_inputs/kit_results_8f8621a.csv`.
- The kit is rebuilt from the final documentation and re-run before publication. The final results ZIP replaces this
  line.

## 4. ATA adapter 0.9.0 (ATA-CONTRACT-1.8.0 unchanged)

### Archives of the final build

The published round is round 2. Mode `FROZEN_QA_PILOT_UNACCEPTED_HOST`; runtime `CANDIDATE_INVENTORY_1.4.0-alpha.7`,
8,844 files verified.

| Archive | SHA-256 | Outcome |
|---|---|---|
| Frozen normal pilot `ATA_Pilot_20261209_075123_ef56ccd9.zip` | `cd978c6e9dd67dbf073d0cc18faff05e912bae87b211031925be52ba7ac8177c` | 37 CONTRACT_PASS + 2 REFUSAL_PASS, real display, neutral TEMP, privacy clean |
| Frozen killed pilot (SR04, `--timeout 3`) `ATA_Pilot_20261209_075556_cc4effdc.zip` | `2ccba557be90e959a767c991abb559060b4c49d6b0d317b30e0d919b83a95496` | every non-pass is a controller kill; never all-pass |
| Candidate-source pilot `ATA_Pilot_20261209_062900_942ceae9.zip` | `1ed1f4b2667264af0e67f00df79ea45e1c133cf1cf17ee833295b30dc7291a1c` | 37 + 2, 32 GUI_PASS |
| Historical 0.6.0 killed source archive `ATA_Pilot_20261209_021920_c7d24f2a.zip` | `447a4cc0…` (full value in `final_evidence/ata/archives_sha256.txt`) | genuine run of the pinned 0.6.0 controller; replays `--legacy`, never current evidence |

**Round 1 is kept private.** Round 1 (frozen normal archive `1c6bd9c0`) gave the same results. It is not published
because its GUI results embed the user's `%TEMP%` path: the pilot helper did not yet set a neutral TEMP. The helper
was then corrected and the pilots were re-run, giving the round-2 archives above. Nothing was redacted or relabelled.

### Configured suite in qualification mode (`ATA_REQUIRE_FROZEN=1`)

| Result | Value |
|---|---|
| Testcases | **395: 395 passed, 0 failed, 0 errors, 0 skipped**, plus 15 subtests passed |
| JUnit header | 410 = 395 + 15 subtests |
| Reconciliation | **ACCOUNTED (QUALIFICATION RUN)** (`recon.txt`, `recon.json`) |
| Runner exit | 0 (`runner_exit.txt`) |
| Mode | `run_mode.txt`: "MODE=QUALIFICATION: frozen controller, frozen current / killed archives and two interpreters required" |
| Reviewer runtimes | CPython 3.11.1, CPython 3.13.9 (direct unittest of the stdlib reviewer modules: 115 OK, `py313_unittest.txt`), frozen `ATA_Controller.exe` (controller digest `bba787b8890b33891fd0fa7e16a801d3581cc699feef8c76ead6aba39eb6d73e`) |
| Retained nodes | all 378 beta.1 nodes; 62 / 62 `test_nc*` nodes passed |

Publishable outputs: `final_evidence/ata/` (`nodes.csv`, `collect.txt`, `recon.*`, `run_mode.txt`,
`py313_unittest.txt`, `archives_sha256.txt`, `runner_exit.txt`). `adapter_configured.xml` / `.txt` and `ata_env.txt`
are **not** published: they contain the host name or the profile path.

**JUnit 393 vs 378 (beta.1).** pytest counts each passing `subTest` in the suite header but writes one `<testcase>` per
node. The two beta.1 subTest nodes account for exactly the difference: 11 + 4 = 15. Details are in `WS_ATA_NOTES.md`
§5; the original XML is unchanged.

## 5. Performance (SX-BENCH-FROZEN 1.0.0; 42A-05, no automatic exception)

Both sessions ran on the same machine. Beta.1 (exe `3566a441…`, c311f9b) and beta.2 (exe `dd8f909e…`, 8f8621a) were
interleaved.

| Session | Content |
|---|---|
| `matched_20261209_071456` | 3 repetitions; tiers E (exe entry points), B (frozen bytecode, 100,000-row A4 workloads: Pearson, Welch t, one-way and Welch ANOVA and others) and K (kit cases) |
| `matched_20261209_074337` | 10 repetitions; tier K, case 60 (investigation of the flag) |

Comparison reports: `final_evidence/perf/<session>_comparison.md` / `.csv`. The `.json` files are not published,
because they record the host interpreter path under the user profile.

- **Every run is labelled LOADED.** Other processes were running on the shared machine. These are **not**
  idle-machine acceptance measurements.
- **Results are identical.** All numerical and identity results are IDENTICAL between beta.1 and beta.2: the base-R
  oracle values, the packaged replays, Research Design minimal n and the project reopen.
- **One flag: `K.60.cancel_latency_s`** (3 repetitions: median 0.75 s beta.1 vs 1.15 s beta.2).
  - With 10 interleaved repetitions, both artifacts show the same two modes, about 0.76 s and about 1.13 s; the
    latency depends on whether the cancel lands during a fit.
    - beta.1: 0.75, 0.75, 0.76, 0.76, 0.77, 0.80, 0.80, 1.13, 1.14, 1.14
    - beta.2: 0.73, 0.76, 0.76, 0.78, 1.10, 1.11, 1.12, 1.14, 1.14, 1.17
  - Slow-mode share: 3 / 10 vs 6 / 10 (Fisher exact p ≈ 0.37).
  - The discovery engine and the R worker are unchanged between c311f9b and 8f8621a. In `core/`, only persistence,
    the registry and the typed adapters changed.
  - **Disposition:** investigated, no code regression found. This is **not** an approved exception. The reviewer
    should remeasure on an idle machine.
- **AUD23-05 stays OPEN** until an idle-machine pinned measurement exists.

## 6. Registers, crosswalks and records

All CSVs are fully quoted and machine-readable. The generator is `make_registers.py`.

| File | Rows |
|---|---|
| `defect_register_v1.4.0-beta.2.csv` | 310 = 257 beta.1 (carried) + 53 new |
| `capability_register_v1.4.0-beta.2.csv` | 49 = 42 + 7 |
| `requirements_traceability_v1.4.0-beta.2.csv` | 32 = 22 + 10 |
| **Register total** | **391 = beta.1 321 + 70** |
| `rev4/rev4_capability_crosswalk.csv` (82 C/P/X) | 80 COVERED, 2 PARTIAL (C23 standardized residuals; C42 / B2-STAT-D03) |
| `rev4/rev4_acceptance_groups_crosswalk.csv` (40) | 39 COVERED, 1 PARTIAL (A-02: C23 standardized residuals) |
| `rev4/rev4_decision_execution_crosswalk.csv` (40) | 39 COVERED, 1 PARTIAL (A-02) |
| `rev4/rev4_inherited_gaps_crosswalk.csv` (27) | 22 COVERED, 2 PARTIAL (G25: idle-machine A4 pending; G27: independent Q1 / Q2 pending), 3 NOT_IN_V1_4_SCOPE (G15, G18, G21) |
| `rev4/nc_ata_w_crosswalk.csv` (29 NC / ATA-W) | 29 COVERED |

Defect statuses:

| Status | Rows |
|---|---|
| CLOSED (carried) | 189 |
| CORRECTED_PENDING_VERIFICATION | 114 |
| ACCEPTED_DECISION | 3 |
| OPEN | 4: AUD23-05, B2-STAT-D03, B2-VAL-O01, M-01 |

A crosswalk row is COVERED only when its named evidence executed and passed at the final commit. The named evidence
is one of: source nodes in the final suite, kit checks on the frozen portable, or adapter nodes of the
qualification-mode configured run.

Other records:

- `CONTEXT_AUDIT_INVENTORY.csv` (46 reviewed paths);
- `STAT_COVERAGE.csv` (452 rows);
- `historical_dispositions.csv` (216 rows);
- `REV4_GOVERNING_EXTRACTS.md`;
- the internal audit and re-audit reports in `audit/`.

## 7. Privacy

- Build-time check of the shipped files: 10,555 files, clean.
- Every file in `final_evidence/` was scanned by `make_final_evidence.py` for user and computer names, profile paths
  and host-name attributes, and the run fails on any hit. It was then scanned again with the independent byte-level
  scanner of the beta.1 release. Both scans were clean.
- No JUnit XML is published.
- The `C:\Users\Probeuser\…` strings in node ids are synthetic test parameters of the privacy-check tests.

## 8. Open items (none reported as PASS)

- **Owner decisions:**
  - OD-B2-01 (multinomial scope confirmation);
  - B2-STAT-D03 (multinomial convergence at extreme scale ratios);
  - C23-SR (standardized residuals);
  - B2-VAL-O01 (fit budget inside a bootstrap draw);
  - BETA2-AUD-05 P4 residual (archived non-verbose subtest counts are a declaration).
- **Records not supplied:**
  - the primary owner records of 45A-03, 44C–44F and 45A-07;
  - the reviewer's AUD23-03 controls (equivalent controls were re-created).
- **Idle-machine A4 remeasurement:** AUD23-05 stays open.
- **DEFERRED — OWNER APPROVED (not PASS):**
  - display scaling and 1536 × 864 (44C);
  - accessibility (44D);
  - installer / upgrade (44E);
  - rollback / uninstall (44F);
  - clean-machine qualification.
- **Still required:** independent Q1 / Q2 on these exact bytes, the physical steps of `manual_acceptance_v1.4.0.md`,
  and explicit owner authorization.
