# StatExplore 1.4.0-alpha.3 — W1.10 internal qualification evidence report (revision 2, after ALPHA3-AUD22)

Scope: the Alpha.3 candidate (Milestones A + B, all W1 groups implemented, audited and merged on `dev/alpha3` at
`0672759`), qualified on branch `a3/qual` against the owner's W1 authorization §5–§6
([W0_ACCEPTANCE_AND_W1_AUTHORIZATION.md](../w1/W0_ACCEPTANCE_AND_W1_AUTHORIZATION.md)). **Internal qualification is not
external acceptance.** A separate fresh-context cumulative audit, external verification and explicit owner approval
remain mandatory. Nothing here was published, tagged or pushed by the qualification.

Machine: the owner's Windows 10 PC (4 cores, ~3 GB free RAM). One heavy job at a time. All build, test and temp
output on E:. Raw logs: `E:\sx_a3_work\qual\` (`logs\`, `bench\`, `stress\`, `kitx\`, `atadry\`). The copies in
[`evidence/`](evidence/) have the Windows user name and computer name replaced by `<user>` / `<computer>`. This
affects the full-suite logs and JUnit host attribute and the ATA launcher log; the archives contain neither.

## 0. Delivered candidate (revision after ALPHA3-AUD22) — this section supersedes the identities and counts of sections 1–9

The final cumulative independent audit ALPHA3-AUD22 of `07d7365` returned **GO-with-fixes** (no P0–P2; six P3:
AUD22-01 … AUD22-06; report `E:\sx_a3_work\audit22\ALPHA3_AUDIT22_REPORT.md`). All six are corrected on `a3/qual`.
Each application fix has a red / green test (red on `07d7365`) and kills the auditor's surviving mutants. The candidate
was then rebuilt and fully re-qualified. Sections 1–9 below document the first qualification round (build `fc01c93`);
their artifacts are superseded (`E:\sx_a3_work\qual\release\superseded_07d7365\`, evidence `evidence/superseded_fc01c93/`).

| Item | Value |
|---|---|
| **Build commit** | **`8a31a62c1155b21b16616a544dd18cefc299e06a`**: AUD22 corrections `6fb288e` plus the historical-evidence redaction `8a31a62`. After it, only `qa/ata_adapter` and docs change (`8d1c934` adapter 0.4.5, `5b05e47` legacy test, then docs); `git diff 8a31a62 HEAD -- src packaging pyproject.toml` is empty |
| Embedded `_build.json` | commit `8a31a62…`, `clean: true`, src digest `e55630ab5d2df973cb4b2595f57844ac6554d94472b88c9d18d14682590c437a` (117 files) |
| Build privacy check (new, AUD22-06) | `privacy check: 10124 files, no builder identity`; `R/unins000.*` not bundled ([evidence/build/build_tail.txt](evidence/build/build_tail.txt)) |
| `StatExplore.exe` | `f16a48c8330b83303ea4c242c2f5662db848b77a19fb4301eed14d127334e9d6` |
| `StatExplore-1.4.0-alpha.3-portable.zip` | `5f40180b6128d3a2ee62f68de8859fb790bdaa5a1bbbfdfdb1c470be23718e35` |
| `StatExplore-1.4.0-alpha.3-Setup.exe` | `ee9f351e5444be15925e47082c202a1362cfb6689085c1080949109549bc8b7a` |
| `statexplore-1.4.0-alpha.3-source.zip` | `2b7d3c3fddc06cc7b6af9354e618d0c61e8abb506be0aed3f38d8222d724b4bf` (`git archive` of `8a31a62`) |
| `StatExplore-1.4.0-alpha.3-Acceptance-Kit.zip` | `1f5377302aba61fdd3508601cdf24e0d14747b8f99bcae059906202921a30251` |
| `StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit.zip` | `bb9623c033ae28f13f9fddcdb3de29d9982a5e18320308581d10298df097306f` (adapter **0.4.5**, controller digest `10a85915529f104ba1b05b134cbcd60b087c57d5fe924540c83ab435382c69ff`; `adapter_source` = the final qa tree `5b05e47`; `QA_BUILD_SHA256SUMS.txt` `60ac643de26d4c2b18171fcf23b35b32c600209247767f3591294bd186d8478d`) |
| Frozen ATA evidence `ATA_Pilot_20261202_193248_bc7846b6.zip` | in [evidence/ata/](evidence/ata/) with its review and the redacted launcher log |
| SR04 archive `ATA_Pilot_20261202_193535_db2338b7.zip`, candidate-source archive `ATA_Pilot_20261202_191209_bdf75a9c.zip` | in [evidence/ata/](evidence/ata/) |

`SHA256SUMS-1.4.0-alpha.3.txt` (in `E:\sx_a3_work\qual\release\`) covers every release artifact.

**Re-qualification of `8a31a62`.**

| Check | Result | Evidence |
|---|---|---|
| Provenance (`sx_provenance.py`) | **7 / 7 PASS** (876 archive files byte-identical to the commit; src digest equal) | [evidence/build/provenance_alpha3.txt](evidence/build/provenance_alpha3.txt) |
| Full suite, 89 files (`tests/test_alpha3_audit22.py` added), 8 groups | **2222 nodes: 1981 passed, 241 skipped, 0 failed, 0 errors**. Same 241 declared skips: 164 CoW, 70 no-op controls, 6 design, 1 screenshot | [evidence/full_suite_8a31a62_summary.txt](evidence/full_suite_8a31a62_summary.txt), [test inventory](evidence/test_inventory_8a31a62.csv), [skips](evidence/skips_8a31a62.csv), `evidence/full_suite/` |
| Frozen self-test `--selftest --full` | **OK** (37 checks) | [evidence/build/frozen_selftest.txt](evidence/build/frozen_selftest.txt) |
| Acceptance kit SX-ACC-1.4.0a3-1, fresh extraction of the portable | **185 / 185 PASS**, 0 FAIL, 0 BLOCKED, 10 / 10 cases | [evidence/acceptance/](evidence/acceptance/) |
| ATA owner-kit dry run, frozen build, **real display**, adapter 0.4.5 | **22 CONTRACT_PASS + 22 GUI_PASS, 2 REFUSAL_PASS, anchors 55 / 55; STRICT_REPLAY CONSISTENT, "All cases pass"**; 1709 QA build files and 8415 R / rlib files verified (the 2 R uninstall files omitted, as permitted) | `evidence/ata/ATA_Pilot_20261202_193248_bc7846b6.zip(.review.txt)` |
| Candidate-source pilot (`8d1c934`) | 24 / 24 pass | [evidence/ata/candidate_source_pilot_8d1c934.txt](evidence/ata/candidate_source_pilot_8d1c934.txt) |
| ATA adapter suite (final kit's tests, frozen archives of this build, Python 3.11 + 3.13, frozen controller) | **273 tests, OK, 0 skipped**; incl. `Legacy043`, `Legacy044` (the three 0.4.4 archives of fc01c93), `OptionalRuntime145` | [evidence/ata/adapter_suite_final.txt](evidence/ata/adapter_suite_final.txt) |
| Stress with the final kit controller | SR04 (2 s kills): 0 orphans. SR02 ×2 and SR08: rc 2, **0 orphans**, identical observations, peak 409–533 MB | [evidence/stress/](evidence/stress/) |

**AUD22 corrections** (`6fb288e`, `8a31a62`, `8d1c934`, `5b05e47`):

| Finding | Correction | Red on 07d7365 | Mutants killed (test file `tests/test_alpha3_audit22.py`) |
|---|---|---|---|
| AUD22-01 stored `cond_max` trusted | `plots._check_band` accepts only 1e8 (also when absent: legacy) and `WALD_COND_MAX` (1e10); anything else fails closed | 4 of 9 tampers verified clean (1.0, 1e-300, True, −1e10) | M8 (any value accepted), M9 (lower bound 1 only) |
| AUD22-02 O(n) `.iloc` loop | `(np.flatnonzero(keep) + 1).tolist()`; identical list (test vs the old construction with filter, holdout, missing values) | — (behaviour identical by design) | M10 (off by one) |
| AUD22-03 test strength; ok-interval rule | new tests for each surviving auditor mutant; "ok" needs **both** limits, "unavailable" neither | 4 (ci_high missing ×3, unavailable with a limit) | M1 verify_stored wrapper, M2 ok≠requested, M3 requested≠request, M4 failed draws, M5 status set, M6 BCa agreement, M7 ci_high not required |
| AUD22-04 Welch η² [low, 1] | note: "The interval is ONE-SIDED: 95% lower bound; the upper limit 1 is fixed by effectsize's default (not a two-sided interval)" (display only; CI choice stays with AUD10-06) | 1 | M13 |
| AUD22-05 stale kit sources | kit rebuilt from the final qa tree | — | — |
| AUD22-06 privacy | `R/unins000.*` excluded; `build.privacy_check` fails the build on the builder's computer name / home folder / user folder (names read from the environment; UTF-8 and UTF-16; a bare first name is not flagged — it occurs in third-party R authorship); 45 historical text evidence files redacted | 6 (privacy tests) | M11 (unins000 not excluded), M12 (UTF-16 not scanned) |

All 13 mutants KILLED by assertion failures ([evidence/aud22/](evidence/aud22/): `mutants.json`, `mutants_out.json`,
`mut_M*.txt`). Red run: 16 failed / 17 passed on `07d7365`
([evidence/aud22/red_aud22_on_07d7365.txt](evidence/aud22/red_aud22_on_07d7365.txt)). Green: 33 passed.

**QUAL-04 (found by this re-qualification).** The first frozen kit run on `8a31a62` was BLOCKED: `runtime payload
mismatch R/unins000.dat` (`E:\sx_a3_work\qual\logs\atadry.txt` at 19:10). Adapter 0.4.4 required every file of the
accepted alpha.2 `R/` to be present. **Adapter 0.4.5** (`verify_runtime`) lets a QA build omit exactly `R/unins000.dat` /
`R/unins000.exe`, the R installer's uninstall log and uninstaller; they are not runtime files. If present they must still
be byte-identical, and every other R / rlib file is checked exactly as before. The contract, scoring and
application-version rule are unchanged. The three 0.4.4 archives replay with `--legacy`. This is a test-tool decision
taken to reconcile AUD22-06 with the runtime-identity check, and it is reported for confirmation.

**A4 after AUD22-02** (same session, 3 repeats, 100,000 rows; [evidence/a4/remeasure_8a31a62/](evidence/a4/remeasure_8a31a62/)):

| Analysis | alpha.2 | alpha.3 before (fc01c93) | alpha.3 now (8a31a62) |
|---|---:|---:|---:|
| Pearson correlation | 0.059 s | 0.371 s | **0.056 s** (regression gone) |
| one-way ANOVA (Tukey) | 2.454 s | 3.764 s | **2.720 s** (+0.27 s, +11 %) |
| Welch ANOVA | 0.360 s | 0.931 s | **0.483 s** (+0.12 s: the new pairwise Welch family) |
| Welch t | 0.620 s | 0.602 s | 0.194 s |

The remaining one-way ANOVA increase is R-side W1 work, timed block by block on the generated script at 100k rows
(`anova_a3_timed.R`, warm):

- B-07 plot data: 0.11 s (a second `emmeans` call and per-level matching);
- the contrast-sum `lm` refit used for the exact-fit check and the residual assessment: 0.05 s;
- the `aov` refit for η² / ω²: 0.02 s.

None is a clear inefficiency that can be removed with bit-identical output, so they are documented, not changed.
Regression at n = 500 (+0.41 s) is a cold-start effect, per the auditor's warm measurements.

**Register:** 192 rows. CLOSED 177 (including the 15 closed by AUD22 and QUAL-01..03); CORRECTED_PENDING_FINAL_AUDIT 8
(AUD21-04, AUD22-01..06, QUAL-04); OPEN_OWNER_DECISION 5; ACCEPTED_DECISION 2. Unresolved P0–P2: **AUD10-06 only**
(owner decision).

**Remaining privacy note (not changed, owner decision):** two pinned or published binaries hold the user name in a path:

- `tests/fixtures/v1_0_project.sxp`, the genuine v1.0 project fixture, holds a temp path;
- `docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_*.zip` holds user paths in oracle scripts.

Both are in the source ZIP. Neither contains the computer name. The portable, installer, kits and evidence ZIP are clean.

## 1. Identity of what is delivered

| Item | Value |
|---|---|
| Build commit | `fc01c939817d581e6dc029140035891e2baf02a3` (a3/qual): version 1.4.0-alpha.3, kit case A3, adapter 0.4.4, A4 benchmark tool |
| Later commits on a3/qual | `0b9b38f`: frozen ATA controller spec (QUAL-02). `6ddc453`: adapter test pins (QUAL-03). Then the evidence / docs commit. **None touches `src/`, `packaging/` or `pyproject.toml`** (`git diff fc01c93 HEAD -- src packaging pyproject.toml` is empty), so the build is the program of the tip |
| Embedded `_build.json` | commit `fc01c93…`, `clean: true`, `dirty_paths: []`, src digest `4e564dd5ee04ed9093775acf37e95f99048e18276ead93fc033d3b2cfe896fbc` (117 files), Python 3.11.1, PyInstaller 6.22.3 ([evidence/build/portable_build.json](evidence/build/portable_build.json)); R 4.6.2 with the accepted package lock |
| `StatExplore.exe` | `c123a9cae9137bc7ba1aac8a630baa909798afde195e9c38d0f1e89797c1fcda` |
| `StatExplore-1.4.0-alpha.3-portable.zip` | `20fa24ada702bacc473eb4e7e4c9b5e618bde42aef8bf16f8bef1904db2e666b` |
| `StatExplore-1.4.0-alpha.3-Setup.exe` | `ac8111a79a3f869cc007e44bec192d0a63f656be433e332a7f554a89cad18e04` |
| `statexplore-1.4.0-alpha.3-source.zip` | `32c1c39a1740b29189c6e936766fd49262f4c3c2e96b06353b337b590c4b13e6` (`git archive` of `fc01c93`; zip comment = commit) |
| `StatExplore-1.4.0-alpha.3-Acceptance-Kit.zip` | `5f6f0479428f8cd676772fa90c5772a7900301253c58d872fbc60b46ba3e715d` (contract SX-ACC-1.4.0a3-1; `expected_build.json` pins the exe above) |
| `StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit.zip` | `490db1d31aa6eea3ed2e3dc69a17920345b95cbe372b592b659ddad225c62b80` (frozen controller of adapter 0.4.4; controller digest `eac9f448b99a13e49acffeb5da25c7ce2eadfcbf7cc1dad3a296dedfa03cff00`; `QA_BUILD_SHA256SUMS.txt` `4b69f4be04286f59803c61e4ad8b898abe09ba63f0b3cd21b9432a1253986f11`, 1709 program files outside R / rlib) |
| Frozen ATA evidence `ATA_Pilot_20261202_141858_2d949e28.zip` | `764030f6f4244fc00013303ef33dcc16570e3daea3b7bf2de685e1b2f7f4d10e` |
| SR04 forced-termination archive `ATA_Pilot_20261202_142202_be85cc1b.zip` | `02dfaca77c4c69cdcbe35a4fd334b5cf284e83f042df4da9317d0776b709fcb6` |
| Candidate-source ATA archive `ATA_Pilot_20261202_121758_d14188da.zip` | `1209eb10eb736b0a91dd81703d014714423667d4672c650a6eca9b16beb6e739` |
| Acceptance-kit results `StatExplore_v1.4.0-alpha.3_Acceptance_Results_20261202_135528_762.zip` | see `SHA256SUMS-1.4.0-alpha.3.txt` |

`SHA256SUMS-1.4.0-alpha.3.txt` in `E:\sx_a3_work\qual\release\` covers every release artifact and every evidence
archive. Baseline trust anchors are unchanged: the alpha.2 source `b9c24312…`, portable `b81784d2…` and fixtures v0.16.0
`959c42cc…`. The frozen controller verified every one of the 8417 bundled R / rlib files of the Alpha.3 portable
against the accepted alpha.2 portable.

**Source-to-build provenance** (`tools/sx_provenance.py`, [evidence/build/provenance_alpha3.txt](evidence/build/provenance_alpha3.txt)):
**7 / 7 PASS.** The checks:

- the archive is commit `fc01c93`;
- it has 117 program files;
- the build records commit `fc01c93` and `clean = True`;
- the 816 archive entries are byte-identical to the commit;
- the archive's source digest equals the build's;
- the archive commit equals the build commit.

## 2. Version, release notes, build

- Version 1.4.0-alpha.3 in `src/statexplore/__init__.py`, `pyproject.toml` (`1.4.0a3`) and `packaging/statexplore.iss`.
  The window title, export manifests and the kit read it from `__version__`.
- Release notes: [../RELEASE_NOTES_v1.4.0-alpha.3.md](../RELEASE_NOTES_v1.4.0-alpha.3.md).
- Build: `packaging/build.py` from the clean Windows-git worktree `E:\sx_a3_qual` (created with `core.autocrlf=false`),
  `STATEXPLORE_BUILD_DIR=E:\sx_a3_qbuild` ([evidence/build/build_tail.txt](evidence/build/build_tail.txt)). It produced
  the portable ZIP and the Inno Setup installer.
- **Frozen self-test** `StatExplore.exe --selftest --full`: **OK** — every analysis check including Poisson, NB2,
  HC3, bootstrap, Mann–Whitney, TOST and Research Design, the discovery workflows, exports (133 files), project
  save / reopen and the R console ([evidence/build/frozen_selftest.txt](evidence/build/frozen_selftest.txt)).

## 3. Cumulative automated regression (exact denominators)

| Run | Result | Evidence |
|---|---|---|
| Full suite at the build commit `fc01c93` (source, real R 4.6.2, bundled pandas 3.1.1), 88 files `tests/test_*.py` listed from the pinned tree, 8 groups, one at a time | **2189 nodes: 1948 passed, 241 skipped, 0 failed, 0 errors** (100k-row replay test included, passed in group 1) | [evidence/full_suite_fc01c93_summary.txt](evidence/superseded_fc01c93/full_suite_fc01c93_summary.txt), JUnit + console per group in [evidence/full_suite/](evidence/superseded_fc01c93/full_suite/) |
| Per-file inventory | 88 files, tests / passed / skipped / failed per file | [evidence/test_inventory_fc01c93.csv](evidence/superseded_fc01c93/test_inventory_fc01c93.csv) |
| Skips | 241 = 164 "pandas ≥ 3: copy-on-write is always on" + 70 declared no-op controls (test_v140a2) + 6 "mu exists only for the one-sample test" (W1 design skips, test_w1_01_contracts) + 1 screenshot-evidence test. None is an unexecuted functional check counted as a pass | [evidence/skips_fc01c93.csv](evidence/superseded_fc01c93/skips_fc01c93.csv) |
| ATA adapter suite (`qa/ata_adapter`, `unittest discover`, CPython 3.11 + 3.13 for the cross-version controls, frozen controller as a further runtime), at `6ddc453` | **268 tests, OK: 0 failures, 0 errors, 0 skipped.** The 36 tests skipped in every earlier run (frozen current archive / killed archive classes: `test_xver.CurrentReplay / SemanticTampering / KilledCurrent`, `test_process_records.CurrentMutations / CurrentInterrupted`) **executed and passed** against the frozen-build archives | [evidence/ata/adapter_suite.txt](evidence/ata/adapter_suite.txt) (0.4.4, superseded) |

The full suite was not repeated after `0b9b38f` / `6ddc453`: they change only `qa/ata_adapter` (test tool and its
tests), which the application suite does not import. The adapter suite covers them.

## 4. Application Testing Adapter on the frozen build

**Adapter 0.4.4 (contract unchanged, ATA-CONTRACT-1.4.3).** Three test-tool defects blocked a frozen run of the
candidate. Each was corrected with a red / green test (register QUAL-01..03):

- **QUAL-01.** Adapter 0.4.3 required the application version `1.4.0-alpha.2` in every mode, so a version-bumped
  candidate could not be run. Now the expected version follows the run mode: baseline source → alpha.2; candidate
  source and frozen QA → alpha.3. Earlier adapters' archives keep their own rule. The 0.4.3 archive `01b442ae` replays
  with `--legacy` (`test_x144`: `AppVersion144` ×5, `Legacy043`; red on 0.4.3: the module and rule do not exist there).
- **QUAL-02.** The frozen controller spec bundled only the 1.3 reference files. The first frozen kit run stopped with
  `FileNotFoundError … X14_Case_Map.csv` before any case ran (log `E:\sx_a3_work\qual\logs\atadry.txt`, first run), so
  the 0.4.0–0.4.3 owner kit could never have run the 1.4 cases. The spec now bundles every 1.4.x contract / x14 file
  and the dynamically imported modules. `test_frozen_controller_bundles_every_reference_file_it_reads` is red on the
  old spec and green now. The controller digest is unchanged (the spec is not part of it).
- **QUAL-03.** The 36 frozen-archive tests replayed every archive with the W0 QA-ATA3 program pins. On a current
  archive, 28 failed and 1 errored with "run mode / worker mismatch" (`E:\sx_a3_work\qual\logs\adapter_suite.txt`).
  Pins are now chosen per archive:
  - historical archives keep the W0 pins;
  - archives of this adapter use `ATA_CURRENT_QA_SHA256` / `ATA_CURRENT_TREE_SHA256`, trust anchors supplied from
    outside the archive (the kit's `RELEASE_HASHES.txt`);
  - a mutated copy uses the pins of the archive it was made from.

  One relabelling test (`test_w0d01_relabelled_as_older_adapter`) assumed a 1.3-contract archive. Its copy is now made
  fully 1.3-shaped (contract label, no 1.4 digests, the 1.3 case inventory), so the manifest-shape, process-record and
  rescore checks it targets are still reached; it previously stopped earlier at the contract check, still rejected. No
  expected reviewer outcome or assertion was relaxed (second run `adapter_suite2.txt`: 1 failure, this test; third
  run: OK).

**Results.**

| Run | Mode | Result | Evidence |
|---|---|---|---|
| Candidate-source pilot, `fc01c93` | `SOURCE_CANDIDATE_UNACCEPTED`, A1 + A3 offscreen, real R | 22 CONTRACT_PASS + GUI_PASS, ATA-R01 / R02 REFUSAL_PASS | [evidence/ata/candidate_source_pilot_fc01c93.txt](evidence/ata/candidate_source_pilot_fc01c93.txt), `…d14188da.zip` |
| **Owner-kit dry run on the frozen build** (fresh extraction of the kit ZIP and the portable ZIP, `Run_ATA_Pilot.cmd`, **real display**) | `FROZEN_QA_PILOT_UNACCEPTED_HOST`, `gui_offscreen: false`, worker = the delivered `StatExplore.exe` | **24 / 24 cases:** 22 CONTRACT_PASS (1351 / 1351 contract checks, 0 fail, 0 missing), 2 REFUSAL_PASS. **A3 GUI: 22 GUI_PASS** (display 1186 checks: 1085 pass, 101 not displayed by design, 0 fail / missing; GUI path 1209 / 1209). Anchors 55 / 55. **Independent review: STRICT_REPLAY CONSISTENT, "All cases pass."** | [evidence/ata/ATA_Pilot_20261202_141858_2d949e28.zip](evidence/ata/) + `.review.txt` + redacted launcher log |

## 5. Acceptance kit / testing launcher

Contract **SX-ACC-1.4.0a3-1** = the 173 alpha.2 checks (unchanged) + case **A3** (12 checks, 4 measurements).

**Case A3** runs on the delivered executable and checks:

- **Poisson GLM and HC3 robust SE** against independent R written in the kit: `glm` at the declared control, and the
  sandwich formula in base R. Maximum relative difference 0 and 2.8e-17 in the source run.
- **Research Design two-sample t** against `power.t.test(strict = TRUE)`: n 64, power at 64 within 1e-6.
- **Validated save** under two faults: an injected read-back failure and a real truncated write. In both, the
  previous file stays byte-identical, no temporary file is left, and 2 results remain.
- **Rolling backups:** 6 saves with 3 backups keep exactly the three most recently replaced versions.
- **Autosave recovery:** a copy is written, offered with its original path and result count, reopened with the
  unsaved edit, then cleared.
- **Save / reopen cycles:** 25 cycles with identical identities and typed records each time.
- **100k-row project:** saved and reopened.
- **Cancellation:** a 2000-draw bootstrap of 100k rows is cancelled 3 s after its request by killing the worker. It
  fails with an engine error, no orphan Rscript remains (Windows `tasklist`), and the next analysis restarts R and is
  correct.

The kit was built from the build by `tools/make_acceptance_kit.py`, which verifies the 10 pinned fixtures and pins
the exe SHA-256. It was then run through `Run_Acceptance.cmd` against a fresh extraction of the portable ZIP.

**Result: Overall PASS — 185 / 185 mandatory checks, 0 FAIL, 0 BLOCKED, all 10 cases completed** (D 39, I 23, 55 33,
56 31, 57 10, 58 8, 59 13, 60 9, 61 7, A3 12) — [evidence/superseded_fc01c93/acceptance/](evidence/superseded_fc01c93/acceptance/). A source run of A3 alone
also passed (`E:\sx_a3_work\qual\logs\kitsrc_A3_2.txt`).

The ATA owner kit (`StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit`, section 4) is the second self-contained Windows
launcher. Its QA program is the Alpha.3 portable itself, and it needs no Python or R installation.

## 6. A4 performance qualification

Both versions were measured in the same session on the same machine, one job at a time, 3 repeats, medians. The
baseline is the accepted alpha.2 source (`git archive` of `1e6b388`, extracted to E:). Each JSON records its version
and module path (`which.txt`: alpha.2 ran `…\base_a2\…\src`, alpha.3 ran `E:\sx_a3_qual\src`).
Evidence: [evidence/a4/](evidence/a4/).

**Workflow benchmarks (`tools/sx_bench134/135/136.py`, as for v1.3.6 / alpha.1):**

| Workload | v1.3.6 (2026-11, earlier session) | alpha.2 (this session) | alpha.3 | alpha.3 vs alpha.2 |
|---|---:|---:|---:|---:|
| 53A search 147 M space, mode D budget | 12.58 s | 15.36 s | 14.66 s | −5 % |
| 53C budget 100 | 5.55 s | 6.86 s | 6.43 s | −6 % |
| 53C cancel latency (3 runs) | — | 2.20 / 2.27 / 2.57 s | 2.18 / 2.11 / 2.21 s, 0 Rscript after | — |
| 54B 100k rows, 15 lmer fits | 45.14 s | 55.03 s | 53.44 s | −3 % |
| 52A fresh / reused (3 runs) | — | 5.18 / 4.16 / 4.36 s · 1.09–1.12 s | 3.99 / 3.97 / 4.02 s · 1.07–1.12 s | ≈ |
| 51H3 bootstrap (owner fixture) | 63.31 s | 71.84 s | 75.01 s | +4 % |
| FP identity fingerprints, 100k | 1.56 s | 1.92 s | 2.01 s | +5 % |
| VAL 55L validation pipeline | 2.23 s | 2.74 s | 2.74 s | 0 % |

The v1.3.6 numbers come from an earlier session (`E:\sx_v140_work\bench\v136`). The machine is ~20 % slower today
for both versions, so the version comparison is the alpha.2 column.

**Analyses (`tools/sx_bench140a3.py`, new; synthetic data seed 20261202, representative n = 500 and large n = 100,000):**

| Analysis | alpha.2 n=500 | alpha.3 n=500 | alpha.2 n=100k | alpha.3 n=100k | Note |
|---|---:|---:|---:|---:|---|
| data load into R | 0.06 | 0.08 | 1.40 | 1.55 | |
| Welch t | 0.43 | 0.11 | 0.72 | 0.60 | status "warning" at 100k in both |
| one-way ANOVA (Tukey) | 2.02 | 2.29 | 2.81 | **3.76** | **+34 % at 100k (+0.95 s)** |
| Pearson correlation | 0.013 | 0.017 | 0.068 | **0.371** | **+0.30 s at 100k** |
| linear regression | 0.74 | **1.15** | 58.57 | 59.30 | **+0.41 s at n = 500**; ~59 s at 100k in BOTH versions (inherited) |
| Welch ANOVA | 0.35 | 0.43 | 0.46 | **0.93** | adds the new pairwise Welch comparisons (W1.02 C06) |
| Project save (+3 backups, validated) / open | 0.035 / 0.007 | 0.050 / 0.006 | 0.146 / 0.025 | 0.190 / 0.024 | 5.1 MB project |
| Peak memory (python + Rscript), INH 100k | — | — | 593–598 MB | 599–606 MB | +1 % |

**New analyses** (alpha.3 only), n = 500 / 100k:

| Analysis | n = 500 | n = 100k |
|---|---:|---:|
| Poisson GLM | 0.14 s | 2.49 s |
| Gamma GLM | 0.10 s | 1.99 s |
| HC3 robust regression | 0.03 s | 0.84 s |
| Mann–Whitney ("warning" at 100k) | 0.02 s | 0.87 s |
| Kruskal–Wallis | 0.02 s | 0.93 s |
| TOST | 0.02 s | 0.45 s |
| Exact binomial | 0.02 s | 0.41 s |
| Bootstrap mean, B = 2000 | 0.09 s | 14.5 s |

Peak memory for the new analyses at 100k is 377–381 MB. Research Design minimal n takes ≤ 0.015 s for every design.
Kit measurements on the frozen build: 54B import 1.73 s (alpha.2 kit 1.65 s), search 43.4 s (43.2), peak 270.7 MB
(269.8), cancel 1.07 s (0.89); A3: reopen cycle 0.046 s, 100k project save 0.15 s / open 0.02 s, analysis cancel 0.31 s.

**Regressions (> 20 % or > 0.25 s, consistent across all 3 repeats).** All are sub-second:

- one-way ANOVA at 100k: +0.95 s;
- Pearson correlation at 100k: +0.30 s;
- regression at n = 500: +0.41 s;
- Welch ANOVA: +0.47 s at 100k, for the new pairwise comparisons.

The probe [evidence/a4/probe_payload.txt](evidence/a4/probe_payload.txt) shows the results are not larger (20–36 KB;
the plot PNGs are identical), so the cost is R-side computation added by W1. Candidates are the typed records, the
assessment and the plot payload computed from the fit, and the effect columns. **The exact cause was not profiled
(not done).**

Two observations:

- Inherited linear regression on 100k rows takes ~59 s in both versions. This is a pre-existing cost, not a W1
  regression; an owner-relevant observation.
- The workflow benchmarks show no regression (−6 % … +5 %).

## 7. Stress, recovery, cancellation, reliability

| Area | Evidence (this qualification) | Existing permanent tests reused (all passed in §3) |
|---|---|---|
| Autosave / recovery | kit A3.recovery on the frozen build | `test_w1_09_persistence.py` (autosave cycle, GUI recovery, AUD4B-07/08/11, AUD5-04/05/08, AUD6-06, AUD7-02, AUD8-01/02) |
| Backup rotation, atomic save, fault injection | kit A3.save.faults / A3.save.backups / A3.reopen.cycles | `test_w1_09_persistence.py` (write / validate / replace failures, truncated write, rotation, AUD4B-06/09/10, UNC / `#%` paths), `test_alpha3_audit*` persistence tests |
| Cancellation of long R jobs | kit A3.cancel.* (analysis killed mid-run: 0.31 s, no orphan, correct restart); kit 60 search cancel 1.07 s; bench 53C cancel ×3 (0 Rscript after) | `test_v132::test_stat31_cancel_long_task_no_orphan`, `test_v133::test_51_cancel_kills_running_batches_and_resume_completes_exactly_once`, `test_v131::test_28_timeout_and_cancel_are_never_complete`, `test_v135` cancel ×5, `test_v136` cancel ×2, `test_w1_09_interface::test_cancel_is_reported_without_a_modal_and_releases_the_page`, `test_console_packages::test_N_cancellation` |
| Forced termination of workers | **SR04**: frozen kit controller with `--timeout 2` — every worker killed, cases BLOCKED as designed, **0 orphans after 10 s**; its archive replays truthfully (adapter suite `KilledCurrent`, `CurrentInterrupted`: pass) | `test_process_records` |
| Repeated open / close of the real program | **SR02 ×2 + SR08**: three further complete frozen pilots (24 cases, 22 real GUI sessions each, i.e. 66 GUI open / close cycles + 72 worker processes): rc 2 each, **0 orphans**, identical observations across runs (`identical_observations: true`), peak working set 533–534 MB, elapsed 155 s each; kit A3: 25 project open / save cycles | — |
| Large data | kit 61 (54B 100k search) and A3.large.project; bench 100k analyses (§6); full suite `test_v140a1` 100k-row bootstrap replay (passed) | — |

Evidence: [evidence/superseded_fc01c93/stress/](evidence/superseded_fc01c93/stress/) (per-run JSON, process samples, logs). The process listings before and
after are in `E:\sx_a3_work\qual\logs\procs_*.txt` (not copied: machine-specific).

## 8. Defect register, traceability

- [defect_register_v1.4.0-alpha.3.csv](defect_register_v1.4.0-alpha.3.csv) (generated by `make_register.py` from
  `w1_findings_source.csv`) has **185 rows**: every W1 finding (W0-D12..D14, W1-AUD-01..15, AUD-A3-01..10,
  AUD2..AUD21, F-01..F-04), the two owner design questions, and QUAL-01..03 of this qualification.
  - Severity: P1 9, P2 57, P3 117, N/A 2. P0: none.
  - Status:
    - CLOSED 159: corrected and closed by a later independent audit, or W1-AUD-11 verified here.
    - CORRECTED_PENDING_FINAL_AUDIT 19: the AUD8 / AUD18 / AUD20 / AUD21 corrections (integrator-verified only), the
      AUD5-08 / AUD6-08 / AUD7-04 remainders, and QUAL-01..03.
    - OPEN_OWNER_DECISION 5.
    - ACCEPTED_DECISION 2: F-04 and AUD21-02.
  - **Unresolved P0–P2: one — AUD10-06 (P2), an owner decision** (section 9).
- [traceability_v1.4.0-alpha.3.csv](traceability_v1.4.0-alpha.3.csv) (generated by `make_traceability.py`): 2450
  links. They cover every full-suite node (mapped to its W1 group / B-item / finding, or "inherited regression"), every
  kit check, and every ATA case (A1 and A3) mapped to its capability.

## 9. Release confidence scorecard

Revision 2: identities and counts of the delivered build `8a31a62` are in section 0. Row 6 is now 177 closed, 8 corrected and
awaiting re-audit (AUD21-04, AUD22-01..06, QUAL-04). The other rows are unchanged in status.

| Requirement (authorization §6) | Status | Basis |
|---|---|---|
| 1. Updated source and portable build | MET | §1–2; clean build of `fc01c93`; frozen self-test OK |
| 2. Expanded ATA + self-contained Windows launcher | MET | §4–5: 24 / 24 frozen, real display, STRICT CONSISTENT; kit 185 / 185; ATA owner kit |
| 3. Independent statistical verification incl. real R and generated-code reproduction | MET (internal) | ATA dual-leg references, kit oracle-R / script-R, suite oracles |
| 4. Cumulative regression with exact inventories | MET | §3: 1948 / 241 / 0; adapter 268 / 0 / 0 |
| 5. D12–D14 corrections and permanent regression | MET | register rows W0-D12..14 CLOSED; tests in the suite |
| 6. Independent audit findings, corrections, re-audits | PARTIAL | 159 closed; **19 corrected, awaiting the final cumulative audit** (incl. QUAL-01..03) |
| 7. Traceability, progress, scorecard | MET | §8–9, ledger |
| 8. Performance, stress, cancellation, reliability | MET with observations | §6–7; 4 sub-second regressions, cause not profiled |
| 9. Checksums, source-to-build identity, provenance | MET | §1, provenance 7 / 7 |
| 10. Stop report | MET | [W1_STOP_REPORT.md](W1_STOP_REPORT.md) |
| Zero unresolved P0–P2 | **NOT MET pending owner** | AUD10-06 (P2) awaits the owner's decision; no unresolved engineering P0–P2 |
| Clean-machine installation | **NOT CLAIMED** (owner-approved deferral) | — |
| Physical display scaling | NOT RUN (deferred) | simulated scaling tested |

Overall: internally qualified **subject to** the final independent cumulative audit and the owner decisions listed in
the stop report. Not externally accepted.
