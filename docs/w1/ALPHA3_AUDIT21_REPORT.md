# ALPHA3-AUD21: independent audit of the ATA expansion (adapter 0.4.0 → 0.4.1, ATA-CONTRACT-1.4 / 1.4.1) and its application corrections

Target: `a3/ata` @ `a893f9b` (11 commits on `dev/alpha3` `88af0d5`: plan `6ff99c4`, contract `b63eddf`, `3bccd74`,
adapter 0.4.0 `eae991f` / `4325136`, report `2632260`, corrections `3fe9a94` / `f85b6ad` / `d1222d6`, adapter 0.4.1
`99455e4`, report `a893f9b`), pinned read-only at `E:\sx_a3_aud21` (Windows git worktree, detached,
`core.autocrlf=false`, R library junction; clean tree). Red tree: `git archive 2632260` at `E:\sx_tmp\aud21\red2632`.
Diff `88af0d5..a893f9b`: 48 files, +62,920 / −106 (adapter/controller/reference 25 files, application `src/` 17 files,
tests 6 files; 51,266 lines are the genuine 0.9 fixture).

Scope (as tasked): (1) oracle independence and correctness of all 15 new cases, freeze order, tolerance classes;
(2) scoring / review integrity (tampered archives, STRICT / `--legacy` / `--rescore` for 0.3.x / 0.4.0 / 0.4.1, frozen
1.3 files, ATA-001…008 unchanged); (3) application corrections (red / green, TypedRecordDefect, reopen, schema 0.9,
emmeans notes, F-03, SetErrorMode); (4) mutants; (5) runs (adapter suite, 47-file app set, one full A1 + A3 pilot).

Auditor: independent, fresh context; I did not write or change any code under review. `E:\sx_a3_dev_ata` and the
developer evidence `E:\sx_a3_work\ata` were only read (archives were copied before tampering). Nothing was written to
C: except the worktree registration that `mkdev.bat`-style pinning implies. No process I did not start was stopped.
R-heavy work one process at a time (the light, I/O-only tamper harness ran next to the pilot).

Evidence is in `E:\sx_a3_work\audit21\` (scratch `E:\sx_tmp\aud21\`):
- independent oracle: `oracle\aud21_oracle.R` (my own base-R code, fresh `Rscript --vanilla` R 4.6.2: own Welch F, own
  Type II SS by nested RSS, own OLS / HC3 sandwich, own exact binomial and exact Mann–Whitney enumeration, own KW with tie
  correction, own TOST, **own IRLS for Poisson-with-offset and Gamma (no `glm()`)**, own noncentral-t inversion, own
  power / minimal n / MDE, own BCa) → `oracle\aud21_oracle.csv` (325 keys) + `aud21_oracle_draws.csv`; comparison
  `oracle\cmp_oracle.py`; **pure-Python R-RNG reimplementation** `oracle\rrng.py` (my own `set.seed` scrambling,
  MT19937, `R_unif_index` rejection); roster recomputation (inline, §1); emmeans NOTE oracle `p07.R` → `p07.out`;
- tamper harness `tamper\tamper21.py` → `tamper\tamper21.out`, `tamper\tamper21_rerun.out`; review matrix
  `matrix21.py` → `matrix21.out`; old-case comparison `cmp_old21.py`;
- probes `test_aud21_probes.py` → `probes_pin.out`;
- mutants `mutants21.py` → `mutants21.out` (runners `mut_app.bat`, `mut_ada.bat`, `mut_tamper.bat`; baseline
  `mut_baseline_app.out`, `tamper\tamper_mut_baseline.out`);
- runs: `suite47.out` / `suite47.xml`, `suite_ata.out`, `red_2632_on_a893tests.out`, pilot `pilot21.log` +
  `runs\aud21\ATA_Pilot_*.zip`, its review `review_aud21_pilot.out`, comparison `cmp_pilot21.out`.

Oracles (none is the application's output): my own R / Python code from the estimand definitions (annex A §4–7,
PF conventions), the permanent fixtures v0.16.0 (hash-checked), tampers whose effect is known by construction, and the
`88af0d5` / `2632260` / `f85b6ad` trees as "before" behaviour.

## 0. Verdict summary

| Area | Verdict |
|---|---|
| 1. Oracle independence / correctness / freeze order / tolerances | **PASS** (1 P3 observation, AUD21-05) |
| 2. Scoring and review integrity | **PASS with P3** (AUD21-03, pre-existing) |
| 3. Application corrections | **PASS with P3** (AUD21-01, AUD21-02) |
| 4. Mutants | **PASS with P3 test gaps** (AUD21-04) |
| 5. Runs | **PASS** (47-file set 931 / 0 failed; adapter suite 247 OK; own pilot 24 / 24 pass, STRICT CONSISTENT, identical to the developer's) |
| **Overall** | **GO-with-fixes** (no P0 / P1 / P2; four P3, none blocks the merge; fix or disposition before the W1 gate) |

## 1. Oracle independence and correctness (focus 1)

**Every new case re-derived.** `oracle\cmp_oracle.py`: 325 of the 434 frozen `ATA_X14_expected.csv` keys recomputed by my
own code; **0 outside the frozen tolerance**; worst error / allowed per case:

| Case | Keys | Worst err / tol | What my code does (independently) |
|---|---:|---:|---|
| ATA-101 Welch ANOVA + pairs | 34 | 2.0e-7 | Welch 1951 F / df2 by formula (= `oneway.test`), Welch t / df by Satterthwaite, Holm, η² = df1·F / (df1·F + df2) |
| ATA-102 factorial Type II | 18 | 0 | SS(A\|B), SS(B\|A), SS(AB\|A,B) from nested RSS; partial η²; Shapiro on residuals |
| ATA-103 hierarchical | 28 | 3.6e-3 | normal equations by hand; ΔR², F change, f², partial R² |
| ATA-104 exact binomial | 7 | 8.9e-7 | dbinom sum with the 1 + 1e-7 relErr rule; Clopper–Pearson by qbeta |
| ATA-105 MW exact | 5 | 4.0e-7 | U by pair counting; exact p by **enumerating all 126 splits**; PS, rank-biserial |
| ATA-106 KW + ε² | 10 | 5.7e-5 | H with tie correction; ε² = (H − k + 1)/(n − k); mean ranks, medians |
| ATA-107 TOST | 12 | 2.1e-6 | Welch SE / df, both one-sided t and p, 90 % CI |
| ATA-108 HC3 + band | 38 | 4.1e-6 | (X'X)⁻¹X'diag(e²/(1−h)²)X(X'X)⁻¹; band = fit ± qt·sqrt(x'V_HC3 x) on 60 points min..max (the band uses the HC3 covariance, not the classical one: classical lower limit at point 1 would be 46.072 vs frozen 46.201) |
| ATA-109 bootstrap | 15 | 0 | R `set.seed(20261202)`, `sample.int(n, n, TRUE)` per draw; type-7 quantiles; z0 strict "<"; leave-one-out jackknife acceleration; adjusted levels |
| ATA-110 Poisson + offset | 64 | 4.6e-6 | **own IRLS** to a 1e-15 step, own deviance, Pearson X², logLik, AIC/BIC, LR test of the interaction (own reduced IRLS), overdispersion (X², df, p) and excess zeros (O/E, z = (O − E)/sqrt(Σp0(1−p0)), two-sided p) |
| ATA-111 Gamma log | 41 | 2.3e-2 | own IRLS (variance μ²), Pearson φ, deviance, deviance-F of the interaction |
| ATA-112 Student t + d / g | 13 | 2.2e-6 | pooled t; d; g with exact J = Γ(df/2)/(sqrt(df/2)Γ((df−1)/2)); **own `uniroot` noncentral-t inversion**; Levene median-centred (mean-centred would be F 8.270 vs frozen 8.121) |
| ATA-113 one-way effects | 22 | 0 | SS, η², ω² = (SSb − dfb·MSE)/(SST + MSE); pooled contrasts, Holm p, Bonferroni-simultaneous CIs (qt(1 − 0.05/6, 297)) |
| ATA-114 power | 8 | 6.8e-8 | own two-sided noncentral-t power (both tails), min n by search, recruit = 2·ceil(n/0.85), MDE by `uniroot` |

**Bootstrap draws, two legs of my own.** All 2000 R draws from my R script equal `ATA_X14_boot_draws.csv` exactly
(max |Δ| = 0); my pure-Python reimplementation of R's RNG (`oracle\rrng.py`, no NumPy, written from R's C sources'
conventions, not from `verify_x14.py`) reproduces them to 8.9e-16 (summation order).

**Rosters.** Recomputed from the pinned fixture members (complete cases of the assigned variables after the declared
filter): all 13 Analysis Builder cases identical to `ATA_X14_rosters.csv` (row number and identity), n = 300, 95, 300,
300, 9, 300, 49, 300, 120, 800, 800, 180, 300.

**1.4.1 additions.** The 51 typed checks of ATA-108 / -109 point at `X14:` keys (verified above). The ATA-102 note row
(`contains_text` "NOTE: Results may be misleading due to involvement in interactions") is the one expected value taken
from observed output (the 0.4.0 run's stderr); my fresh-R oracle (`p07.out`) confirms emmeans itself emits exactly this
message for `~ A` and `~ B` of `y ~ A * B` on the SX022 unbalanced data, and nothing for the all-cells or one-way EMMs —
so the expectation is correct and its placement (A, B, not "all cells") is right.

**Freeze order / leakage.** Plan `6ff99c4` 04:22 → contract + dual-leg references `b63eddf` 04:32 → first application
run of the new cases `x14_1` 04:43 → `3bccd74` + `eae991f` 04:51:02 → run `840d64bd` 04:51:13. `3bccd74` changed only
the class / abs-tol of three `ATA-113 …p.value` keys (CLOSED 1e-12 + 1e-9·|e| → PROB 0 + 1e-9·|e|; **no expected value
changed**, verified by diff) and added the 11 `typed.record` rows. That reclass happened after an application value
had been seen (contrary to the plan's own rule, disclosed in the report §4); it is **tighter** on the stored surface for
p < 1e-3 (2.6e-18 vs 1e-12 allowed at p = 2.6e-9) and only changes the A3 display rule from the numeric to the p-value
rule, which is the correct rule for a p column. Not a finding; noted in AUD21-05. Since my own oracle agrees with every
frozen value, leakage of application values into the contract is excluded regardless of timing.

**Tolerance looseness scan** (every contract row, allowed error / |expected|): no X14 row above 1e-6 relative. The PFX
rows keep the archive's tolerance (by the plan): PF009 GLM covariances at abs 1e-7 are up to 2e-3 relative for entries
of ~5e-5; coefficient p-values are relative 2e-5 (no absolute floor). See AUD21-05.

## 2. Scoring and review integrity (focus 2)

**Frozen 1.3 files.** `git diff 88af0d5 a893f9b` touches no 1.3 file: `ATA_Contract_v1.csv` (SHA-256 7d3f0337…),
SUP-1, anchors, rosters, case maps, PF034C(-R1), `controller/contract.py`, `display.py`, `pf034c.py` byte-identical; only
additions under `reference/` (15 files). The seam copies `worker/pilot_worker.py` / `gui_worker.py` are byte-identical to
`src/statexplore/ata_pilot.py` / `ata_gui.py`.

**Old cases.** `cmp_old21.py` (developer 0.3.3 run `60324b66` on `88af0d5` vs 0.4.1 run `2778eeeb`): ATA-001…008 and R01
summaries, `contract_checks.json`, `gui_checks.json`, `gui_path_checks.json` and every stored result table (names,
columns, rows, **notes**) identical; 55 / 55 anchor records identical. My own pilot `238cf614` (§5) vs the developer's `2778eeeb`: every one of the 24 case summaries, every per-case check file and every stored table (incl. notes) identical, 55 / 55 anchors identical.

**Review matrix** (`matrix21.out`, my pinned reviewer; the 0.3.3 reviewer from `git archive 88af0d5`, the 0.4.0 reviewer
from `git archive f85b6ad`):

| Archive | Adapter | Own reviewer STRICT | 0.4.1 STRICT | 0.4.1 `--legacy` | 0.4.1 `--rescore` | own vs legacy per case |
|---|---|---|---|---|---|---|
| ede208ad (W0 owner) | 0.3.3 | rc 2, all pass | rc 1 rejected | rc 2 consistent, all pass | rc 4 | IDENTICAL |
| 22135fdd (C4 frozen dry run) | 0.3.3 | rc 2 | rc 1 | rc 2 | rc 4 | IDENTICAL |
| dfec12bf (SR04 killed) | 0.3.3 | rc 2, 3 BLOCKED, A3 5 BLOCKED | rc 1 | rc 2, same outcome | rc 4 | IDENTICAL |
| cc885940 (C4 candidate) | 0.3.3 | rc 2 | rc 1 | rc 2 | rc 4 | IDENTICAL |
| 60324b66 (88af0d5) | 0.3.3 | rc 2 | rc 1 | rc 2 | rc 4 | IDENTICAL |
| 340ded39 (QA-ATA.4) | 0.3.2 | — | rc 1 | rc 2 consistent | rc 4 | — |
| a30a5377 (QA-ATA.3) | 0.3.1 | — | rc 1 | rc 2 consistent | rc 4 | — |
| 840d64bd | 0.4.0 | rc 2, 1 FAIL (110), 1 REVIEW (102), A3 1 BLOCKED, 1 INCOMPLETE | rc 1 | rc 2, same outcome | rc 4 (scored under 1.4.1: 4 FAIL — documented as diagnostic) | IDENTICAL |
| 6d59570a | 0.4.0 | rc 2, all pass | rc 1 | rc 2, all pass | rc 4 | IDENTICAL |
| 2778eeeb (developer 0.4.1) | 0.4.1 | — | **rc 2 STRICT CONSISTENT, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS, 55/55** | rc 1 (not pinned) | rc 4 | — |

**Tampers of a copy of the real 0.4.1 archive** (`tamper\tamper21.out`, `tamper21_rerun.out`; manifest
`RESULT_SHA256SUMS.txt` recomputed in every tamper as a forger would; "+FORGED" = the claimed `summary.json` also
rewritten to the recomputed outcome so the replay is CONSISTENT and only the recomputed verdict can stop it):

| Tamper | Outcome |
|---|---|
| T00 untampered, re-zipped | CONSISTENT, all pass (harness control) |
| T01 ATA-108 typed robust SE × (1 + 1e-6) | 108 FAIL, INCONSISTENT; +FORGED: CONSISTENT but **108 FAIL, not all pass** |
| T02 duplicated typed hypothesis / T03 coef keys swapped (relabel) | FAIL (ambiguous / wrong value) |
| T04 typed covariance label HC0 / T05 sign of a covariance off-diagonal | FAIL |
| T06 typed record replaced by an error / T07 typed.json deleted | FAIL / EVIDENCE_INVALID |
| T08 seed as string / T09 RNG label changed / T10 BCa lower + 1e-6 / T11 draws_failed = False | FAIL (type confusion included) |
| T12 two bootstrap draws swapped (A1 + GUI) / T13 draws sorted | A1 FAIL + A3 FAIL; +FORGED: still FAIL |
| T14 ATA-102 note removed (A1) / T15 removed A1 + GUI result / T17 note moved to the pairwise table | FAIL (A1; A3 too in T15); +FORGED: still FAIL |
| T16 displayed note moved under the next table's title (page text only) | A1 PASS, **A3 FAIL** |
| T18 ATA-110 `rate_ratio` relabelled `count_ratio` (A1 + GUI) | INCOMPLETE (A1), FAIL (A3), never pass |
| T19 analysed rows permuted / T20 one row duplicated (capture) | EVIDENCE_INVALID (+FORGED too) |
| T21 ATA-114 power at n × (1 + 1e-6) | FAIL (A1 and A3) |
| T22 key-fact line duplicated / T23 d in the key facts changed | FAIL |
| T24 per-case `contract_checks.json` observed values × 1.5 (claim file only) | **CONSISTENT, all pass** → AUD21-03 |
| T25 run manifest relabelled 0.4.0 / 1.4 (dropping the 1.4.1 digest) | STRICT rejected; `--legacy` rejected (archive SHA not pinned); `--rescore` diagnostic only |
| T26 ATA-110 dropped from the plan | rejected (run contract mismatch) |
| T27 ATA-109 configuration seed 1 | EVIDENCE_INVALID (configuration mismatch) |
| T28 ATA-113 pairwise p Bonferroni instead of Holm (A1 + GUI) | FAIL |

No wrong, missing, duplicated or relabelled **value** passed; the only undetected change is to a claim file that the
reviewer does not read (AUD21-03).

## 3. Application corrections (focus 3)

- **Red / green.** `red_2632_on_a893tests.out` (`2632260` src, `a893f9b` tests): **30 failed, 6 passed, 2 errors**
  (the developer's 24 + 2 of round 1 plus the 6 round-2 tests; the 2 errors are the GUI teardowns of the uncaught slot
  exception; the 6 passes are the controls by design). Green on the pin: in the 47-file run (931 passed).
  Two red results are vacuous by construction (`test_f01_a_plain_refusal…` fails on the missing class import,
  `test_f01_reopened_old_result_refusal_stays_quiet` on the missing method) — acceptable, they guard behaviour that did
  not exist.
- **F-01 root cause.** `glm.ratio_column(family, exposure)` is now the single rule used by builder and adapter; the
  adapter refuses any Coefficients layout whose ratio column set is not exactly `{ratio}` or lacks the statistic column
  (M01, M07 killed). My own IRLS oracle confirms the offset fit values (ATA-110 above).
- **TypedRecordDefect.** Not a blanket catch: it wraps only the adapter call and the B-01 assessment, converts non-typed
  exceptions into a `TypedResultError` subclass with the original chained (`from e`) and logged with traceback, so
  every caller fails closed; plain refusals stay `TypedResultError` (P01). Two gaps: the wrap is **too narrow** (a
  defect before or after it still kills the slot, AUD21-01) and the **session / reopen** surfaces treat refusals
  differently (AUD21-02).
- **Reopen.** `typed_error` derives the record lazily, reports only `TypedRecordDefect` for a reopened result,
  caches per session, persists nothing (P01, dev tests; M05 / M06 killed). Behaviour after a program fix (note
  disappears) verified by the developer test and reasoning; acceptable design.
- **Schema 0.9.** `TYPED_SCHEMA` 0.9, `SCHEMA_08` reader = relabel projection, `verify_stored` refuses a 0.4–0.8 label on
  a C13 / C14 record. Probes P04 (every 0.9 genuine `lm_robust` / `boot_*` record verifies; relabelled 0.4…0.8 refused;
  a 1e-6 change refused) and P05 (all 42 genuine 0.8 `af23913` records verify) pass; the 0.5–0.7 genuine-fixture tests
  (`test_alpha3_audit16/18`) pass in the 47-file run. The genuine 0.9 fixture (SHA-256 0ff9ff30…af7d, 47 results, all
  0.9) was generated from an export of `3fe9a94` (`gen3fe9.txt`: "imported from …\exp3fe9\src"), timestamps consistent
  (07:44:20, between `3fe9a94` and `f85b6ad`). M15 / M16 killed.
- **emmeans notes.** Capture is `withCallingHandlers(…, message = …)` only: recorded, then muffled. Probe P06: an
  emmeans **error** fails the analysis ("R error: aud21 probe error"), an emmeans **warning** still reaches the result
  messages (3 times) — nothing swallowed (M18, M19 killed). Frozen tables: ATA-001…008 tables incl. notes identical
  (§2); `notes = sx_emnote("")` yields "" exactly as before for tables without a note.
- **F-03.** Rows plain text, escaped once at render; numeric cells now also escaped (harmless). M20 killed.
- **C13 / C14 typed adapters.** Values verified through the 1.4.1 typed checks against my oracle (§1). Consistency
  checks without a negative test: AUD21-04.
- **SetErrorMode (adapter 0.4.1).** `SetErrorMode(0x8003)` with declared `UINT` signature as the first statement of
  `main()`, replacing (not OR-ing) the inherited mode, inherited by every worker / GUI worker / Rscript. Side effects:
  no WER box (and no WER crash dialog) for a crashing worker or R — intended (it would otherwise hold the worker until
  the case time-out); critical-error and open-file boxes become error returns — harmless for the harness; it affects
  only the controller's process tree (the application outside the harness is untouched; `review.py` does not call it).
  `test_x141.ErrorMode` passes on my pin without a wrapper; `test_w0d03_worker_that_cannot_start` passes in my adapter
  suite run. A08 / A09: see §4.

## 4. Mutants (focus 4) — `mutants21.out`

App mutants were run against `tests/test_alpha3_ata_x14_fixes.py` + my probes (`-x`); adapter mutants against
`test_x14*.py` and my tamper subset (T00, T06, T10, T12, T14, T16, T17, T22, T25) with the controller digest accepted
(so the mutation, not the digest, decides). For adapter mutants the developer's archive tests error on the digest under
any controller change; kills below are counted only from test **failures** or a **changed tamper outcome**. (The runner rewrites files with
Windows line ends; after each mutant the tree equals `a893f9b` modulo CR, checked with `tr -d '\r'` + `diff`.)

| Mutant | Result | Killed by |
|---|---|---|
| M01 ratio column ignores exposure | KILLED | dev `test_f01_a_ratio_column…` |
| M02 defect conversion removed | KILLED | dev `test_f01_adapter_defect…` |
| M03 defect raised as plain refusal | KILLED | dev reopen test |
| M04 add_result drops the reason | KILLED | dev |
| M05 typed_error never derives after reopen | KILLED | dev |
| M06 typed_error reports refusals after reopen | KILLED | dev `…refusal_stays_quiet` |
| M07 `_glm` layout check removed | KILLED | dev |
| M08 `_glm` t / z flipped | KILLED | auditor P05; in the 47-file set by `test_alpha3_audit13/15` genuine 0.6 records (4 failed) |
| M09 lm_robust covariance-type check off | KILLED | dev |
| **M10 lm_robust SE = sqrt(diag V) check off** | **SURVIVED** (also the 47-file set) | — (AUD21-04) |
| M11 classical SE reads robust SE | KILLED | dev |
| M12 boot settings / draws vs request (whole clause) off | **SURVIVED** | — (AUD21-04) |
| **M12b boot seed vs request not compared** | **SURVIVED** (also the 47-file set) | — (AUD21-04) |
| M13 BCa z0 / acceleration tuple order | equivalent mutant (dict keyed by name) | — |
| M13b BCa z0 read from acceleration | KILLED | dev ATA-109 reference test |
| **M14 boot interval status / limit consistency off** | **SURVIVED** (also the 47-file set) | — (AUD21-04) |
| M15 0.9 kinds accepted under older schemas | KILLED | dev |
| M16 0.8 reader removed | KILLED | auditor P05; 47-file set: `test_aud18_01_every_older_version_has_a_reader…` |
| M17 note muffled without recording | KILLED | dev |
| **M18 sx_emq also muffles warnings** | KILLED only by **auditor P06**; **SURVIVES the whole 47-file set** | (AUD21-04) |
| M19 sx_emq swallows errors | KILLED | dev |
| M20 F-03 double escape restored | KILLED | dev |
| M21 builder page never shows the note | KILLED | dev GUI test |
| M22 export omits the note | KILLED | dev |
| M23 plot-data note dropped | KILLED | dev |

Adapter 0.4.1 mutants (`mutants21.out`; undetermined ones re-run with the developer's `test_x14*.py` and the controller
digest pinned, `mutants21_patched.out`, baseline 36 / 36 pass):

| Mutant | Result | Killed by |
|---|---|---|
| A01 `contains_text` always true | KILLED | dev `test_x141` (1 failure); tampers T14, T17 become all-pass |
| A02 displayed note searched in the whole page | KILLED | dev (1 failure); tamper T16 becomes all-pass |
| A03 ambiguous typed entry → first match | KILLED | dev `Scoring141.test_typed_bootstrap_interval_and_protocol` |
| A04 bootstrap draws compared sorted | KILLED | tamper T12 (two draws swapped) becomes all-pass — **not by a dev test** (dev controls: one draw + 1e-7, one missing) |
| A05 1.4.1 rows also loaded under revision 1.4 (legacy) | KILLED | dev `Legacy040` (3 failures) |
| A06 typed record error accepted | KILLED | dev (3 failures); tamper T06 |
| A07 p range check (0 < p ≤ 1) off | SURVIVED — near-equivalent: every bound p has relative tolerance without absolute floor (or GLM14 p ≈ 0.2 / 0.87), so p = 0 still fails on tolerance | — |
| A08 error mode never set / A09 flags 0 | KILLED | dev `ErrorMode` (A09: the non-PE start blocks until the 60 s timeout) |
| A10 legacy 0.4.0 file digests not required | SURVIVED — redundant check: `--legacy` already requires the pinned archive SHA-256 | — |
| A11 STRICT does not require the 1.4.1 digest | KILLED | dev (1 failure) |
| A12 GUI path skips `table_notes` | KILLED | every genuine archive becomes INCONSISTENT (claimed GUI-path counts include the 2 note rows) |
| A13 parity ignores bootstrap draws | SURVIVED — redundant: the GUI-path contract checks the GUI result's draws against the frozen reference (`values` surface) | — |

Summary: app 25 mutants → 20 killed, 1 equivalent (M13), **4 survivors** (M10, M12, M12b, M14) + M18 killed only by the
auditor probe; adapter 13 mutants → 10 killed, 3 survivors that are equivalent / redundant checks (A07, A10, A13); A04
killed only by the auditor tamper.

## 5. Runs (focus 5)

| Run | Tree | Result |
|---|---|---|
| 47-file app set (`suite47.out`, `suite47.xml`; list generated from the pin) | `a893f9b` pin | **931 passed, 6 skipped, 0 failed** (191 s) — equals the developer's count |
| Adapter suite `python -m unittest discover -s tests` (`suite_ata.out`; env as the developer's `suite_994.bat`, `ATA_EVIDENCE_ZIP` = `2778eeeb`, `ATA_LEGACY40_ZIPS` = both 0.4.0 archives, **no error-mode wrapper**) | pin | **247 tests OK, 36 skipped** (535 s); `test_w0d03_worker_that_cannot_start` and `test_x141.ErrorMode` pass; the 36 skips are the frozen-current-archive classes (`ATA_CURRENT_ARCHIVE` / `_KILLED` unset), not passes |
| Red (`red_2632_on_a893tests.out`) | `2632260` src + pin tests | **30 failed, 6 passed, 2 errors** (§3) |
| Auditor probes (`probes_pin.out`) | pin | 7 passed (P01–P06 as reported in §3 / §6) |
| **Pilot A1 + A3 (offscreen Qt, real R 4.6.2, accepted portable runtime), candidate source = my pin** (`pilot21.log`) | pin | `runs\aud21\ATA_Pilot_20261202_090427_238cf614.zip` (SHA-256 1c9170e1…23ed), adapter 0.4.1, controller digest a8c3f4fb… (= the developer run's): **ATA-001…008 CONTRACT_PASS + GUI_PASS, ATA-R01 / R02 REFUSAL_PASS, ATA-101…114 CONTRACT_PASS + GUI_PASS** |
| Review of my pilot (`review_aud21_pilot.out`) | pin reviewer | **rc 2 STRICT_REPLAY CONSISTENT**, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS, anchors 55 / 55 |
| My pilot vs the developer's `2778eeeb` (`cmp_pilot21.out`) | — | all 24 summaries, all per-case check files, all stored tables incl. notes, 55 anchors **identical** |
| Review matrix / tampers | pin reviewer | §2 |

Check counts of my pilot (new cases): 1.4 + 1.4.1 = 570 checks per the summaries (ATA-108 73, -109 53, -102 29, …), all
PASS; their expected values are the frozen references I re-derived in §1.

## 6. Findings

### AUD21-01 (P3, CONFIRMED): the TypedRecordDefect conversion covers only the adapter call; a defect elsewhere in `typed_record` still kills the result slot
**Where.** `core/typed_result.py` `typed_record` (the `try` starts after `_configuration`, `test_identity` and the
record construction, and ends before the `pi_assumptions` block); `core/project.py` `add_result` (catches only
`TypedResultError`); `gui/pages/analysis_builder.py` `_done` (`state.add_result` before `_show`).
**Observed.** Probe P02: `test_identity` raising `KeyError` → `Project.add_result` raises `KeyError`, the result is
**not** added (`result kept: False`); P03: the same for `_configuration` (`TypeError`). In the Analysis Builder this is
exactly the ATA-X14-F01 failure mode (uncaught exception in the Qt slot, no result shown).
**Impact.** The "F-01 systemic" claim ("any exception other than a typed refusal → TypedRecordDefect, every caller fails
closed") holds only for the adapter / assessment part. No current defect is known in the uncovered code (it is older,
well exercised code), so this is robustness, not a wrong number.
**Fix.** Put the whole derivation after the explicit refusal guards inside the conversion (or convert in
`Project.add_result` / `typed_error`: `except Exception as e: raise TypedRecordDefect(...) from e`), and add a test with a
defect in `test_identity`.

### AUD21-02 (P3, CONFIRMED; DESIGN QUESTION): ordinary refusals are shown as "Typed record not created" in the session, and silently dropped after reopening
**Where.** `Project.add_result` stores every `TypedResultError` text in `typed_errors`; `Project.typed_error` returns
it; `analysis_builder._show` and `exporters._typed_into` show / export whatever `typed_error` returns; after
save / reopen `typed_error` reports only `TypedRecordDefect`.
**Observed (P01).** A Poisson result with an undeclared option: in the session `typed_error` = "glm_poisson: undeclared
option(s) ['undeclared']", the page note is the red "Typed record not created for this result: …", the export notes
"result …: no typed record (…)". After `save` + `Project.open`: `typed_error` = None, export notes empty.
**Impact.** The same project exports different notes before and after a reopen; an ordinary, by-design refusal is
presented in the same red style as a program defect in the session (the defect text says "(program defect)", the
refusal text does not). The developer's statement "an ordinary refusal stays an ordinary refusal" is true for the
exception type only.
**Fix (owner decision).** Either show only defects in both states (store the class with the reason; `typed_error`
returns session reasons only for `TypedRecordDefect`), or show refusals in both states (derive them after reopen as
well, in a neutral style). Add a test that the export of a project is identical before and after save / reopen.

### AUD21-03 (P3, CONFIRMED, pre-existing since 1.3, now also for the 1.4 / 1.4.1 surfaces): the reviewer does not compare the per-case claimed check files
**Where.** `controller/review.py` (compares `summary.json` per case and the top-level `checks.json` — the 1.3 anchor
records — but not `cases/*/contract_checks.json`, `gui_checks.json`, `gui_path_checks.json`; the evaluation overwrites
them in the temporary extraction).
**Observed.** T24: every float `observed` in ATA-110's `contract_checks.json` × 1.5, manifest recomputed →
`STRICT_REPLAY CONSISTENT: every claimed record matches the recomputation … All cases pass.`
**Impact.** Verdicts are recomputed from raw evidence, so no wrong value can pass; but the archive's per-check records
— what a human reads to see *which* value passed with what error — can be forged without detection, and the verdict
line overclaims ("every claimed record").
**Fix.** In STRICT / legacy mode require each per-case check file to equal the recomputed records (as `checks.json`), or
drop them from the returned evidence and say so; add the T24 control.

### AUD21-04 (P3, CONFIRMED): consistency refusals of the new C13 / C14 adapters have no negative test (surviving mutants)
**Where.** `core/typed_adapters.py` `_lm_robust` (robust SE = sqrt of the covariance diagonal), `_boot` (seed and draw
count vs the request; interval status vs limits).
**Observed.** M10, M12 / M12b, M14 survive `test_alpha3_ata_x14_fixes.py`, my probes and the whole 47-file set. Also: M18 (emmeans *warnings* muffled by `sx_emq`) survives the 47-file set and is killed only by my probe P06; A04 (bootstrap draws compared as sorted lists) is killed only by my tamper T12, not by an adapter test.
**Impact.** These are fail-closed guards against inconsistent tables (none occurs today); without a negative test a
future regression would silently type inconsistent results. The *values* are pinned by the 1.4.1 typed checks.
**Fix.** One synthetic negative test per guard (edit the genuine 0.9 result: SE ≠ sqrt(V_jj); seed ≠ request;
status "ok" with a missing limit); adopt P06 (emmeans error / warning not swallowed) and a two-draws-swapped control in
`test_x14`.

### AUD21-05 (P3 observation / DESIGN): GLM tolerances and the post-observation reclass
**Where.** `reference/x14/classes_x14.py` (`GLM14` = 1e-9 + 1e-7·|e| assigned to every ATA-110 / -111 key before the
p-value rule, so GLM p-values get an absolute floor of 1e-9); `build_contract_x14.py` binds ATA-110 / -111 to the PF009
archive keys instead.
**Observed.** None of the 154 dual-leg GLM14 keys of ATA-110 / -111 is bound by the contract (only the 7 B-01
assessment keys are); bound PF009 coefficient p-values use relative 2e-5 (fine), covariance entries abs 1e-7 (up to 2e-3
relative). Separately, `3bccd74` reclassed three emmeans p-values after an application value had been seen (tighter, no
value changed; §1).
**Impact.** No wrong value demonstrated: every frozen value equals my oracle and the archive tolerances are the accepted
PF tolerances. The tighter independent X14 GLM keys simply go unused, and a future binding of GLM14 p-values would carry
a 1e-9 floor.
**Fix.** In a future revision bind the X14 GLM14 keys in addition to PF009 (tighter), and route `p` tails to PROB before
the case rule in `klass`; record in the plan that reclassing after observation is allowed only when it tightens.

## 7. Other observations (no finding)

- Key-fact checks (ATA-112) read `reporting.key_facts(gather(res))` computed in the A1 worker — the same function the
  report's "Key facts" section uses (typed records do not change it) — not text read from a GUI page; "displayed" in the
  report means display rule, not A3 capture.
- `--rescore` of a 0.4.0 archive scores it under 1.4.1 (840d64bd: 4 FAIL vs 1 under `--legacy`); documented and
  diagnostic only (rc 4).
- The 36 skipped adapter tests (frozen-current-archive classes) remain skips, not passes, as the developer states.

## 8. Verdict

| Area | Verdict |
|---|---|
| 1. Oracles | **PASS.** Every new case re-derived by my own code (325 keys, 0 outside tolerance), all 2000 draws by R and by my own Python RNG, all 13 rosters, the 1.4.1 note by fresh emmeans; contract frozen before the first application run; no tolerance class loose enough to pass a meaningful error (AUD21-05 is a tightening suggestion). |
| 2. Scoring / review | **PASS with P3.** 28 tampers + forged-claim variants: no wrong, missing, duplicated or relabelled value passes; STRICT / `--legacy` / `--rescore` boundaries hold for 0.3.1 / 0.3.2 / 0.3.3 / 0.4.0 / 0.4.1; per-case outcomes identical to each archive's own reviewer; 1.3 files byte-identical; ATA-001…008 identical. AUD21-03 (claim files not compared) is pre-existing. |
| 3. App corrections | **PASS with P3.** Red 30 / green 931; F-01 root cause fixed and pinned to PF009 / own IRLS; defect handling fails closed for the adapter part and distinguishes refusals from defects, but does not cover all of `typed_record` (AUD21-01) and treats refusals inconsistently between session and reopen (AUD21-02); schema 0.9 versioning and the 0.5–0.8 readers verified on genuine fixtures; emmeans capture swallows neither errors nor warnings and leaves frozen tables unchanged; F-03 correct; SetErrorMode side effects confined to the harness. |
| 4. Mutants | **PASS with P3** (AUD21-04: four app survivors on defensive guards, one gap closed only by the auditor probe). |
| 5. Runs | **PASS.** |

**Overall: GO-with-fixes.** No P0 / P1 / P2. AUD21-01 … 05 are P3 and do not block merging `a3/ata` into `dev/alpha3`;
AUD21-01, -03 and -04 should be fixed (small, test-first) and AUD21-02 / -05 dispositioned by the owner / integrator
before the W1 gate. Still open by design (not findings): frozen QA mode for the new cases (36 skipped adapter tests),
physical-display / owner Windows run, AUD10-06 (η² intervals).
