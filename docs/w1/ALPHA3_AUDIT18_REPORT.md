# ALPHA3-AUD18: corrective re-audit of AUD16-01 / AUD16-02 (mutants N19, K05, K18, K20; Mauchly provenance, schema 0.8, layout fingerprint)

**Target:** `a3/stats` @ `af23913`, pinned read-only at `E:\sx_a3_aud18b` (clean; only the untracked `r/library` junction).
**Predecessor:** `686c4a6` (AUD16 target), exported with `git archive` to `E:\sx_tmp\aud18\p686` (own `r\library` junction).
Older exports reused read-only: b01506e `E:\sx_tmp\aud16\pb015`, 577908e `E:\sx_tmp\aud15\p577`, 41491ee `E:\sx_tmp\aud13\prev41`,
a82cda5 `E:\sx_tmp\aud12\prev`, the 0.4 build `E:\sx_tmp\aud10\base`.

**Scope:** `git diff 686c4a6 af23913`, 8 files, +2831 / -11:
- `builders.py` (`_anova_rm`: dead `sx_ssp` flag removed, the SSP warning is still muffled);
- `typed_adapters.py` (`MAUCHLY_ALGORITHM`, `mauchly_method`, the `mauchly_method` fact in RM records);
- `assessment.py` (B-01 sphericity algorithm label from the same method);
- `typed_result.py` (schema 0.8, `SCHEMA_07` reader `_as_schema_07`, `_drop_08` in the 0.6 (both layouts) / 0.5 / 0.4 projections);
- the b01506e fixture (`tests/fixtures/a3/rb01506e`) and its generator;
- the new `tests/test_alpha3_audit16.py`;
- report §12.

**Requirements:** W1_A+B.md (W1.01 persistence / W1.02 / W1.07 B-01 / W1.09); Statistical_Edge_Case_Register_rev2; Fable_Audit_Protocol.md
(passes 1-4 and 7 executed; 5-6 not in scope).

**Auditor:** independent. No code under review was changed. The developer's report was used only to locate claims.
- Probes, outputs and runners: `E:\sx_a3_work\audit18\`. Scratch: `E:\sx_tmp\aud18\`.
- Runners: `py.bat` / `pt.bat` / `pt2.bat` / `pt3.bat` (pin), `py686.bat` / `pt686.bat` (686c4a6 source; `pt686` uses the pin's tests),
  `pyb015.bat`, `py577.bat`, `py41.bat`, `pya82.bat` (older builds), `rs.bat` (Rscript 4.6.2 `--vanilla`), `mut18.bat` /
  `mut18all.bat` / `mutF.bat` (mutants), `py_r0N.bat` / `pt_r0N.bat` (simulated future schema bumps, §2 AUD18-01).
- Oracles (none from application output): `rmo.py` + `p20_sph_matrix.py` (AUD16, unchanged), a fresh-Rscript
  `stats::mauchly.test(lm(Y %*% C ~ 1 | g))` (`p21_mauchly.py`), and for persistence the records written by the OLD builds themselves.

## 1. Closure table (AUD16)

| Item | Verdict | Evidence |
|---|---|---|
| AUD16-01 (P3): N19, K05, K18, K20 survive | **VERIFIED_FIXED** | All four are now KILLED, each by its own new test (`mutants18_phase1.out`). See notes. |
| AUD16-01 (observation): dead `sx_ssp` | **VERIFIED_FIXED** | Removed (`builders.py:563-565`); the warning is still muffled. RM output byte-identical to 686c4a6 over 60 designs (§4). |
| AUD16-02 (P3): Mauchly provenance names car although the p is not car's | **VERIFIED_FIXED** (labels and fact); the versioning-rule enforcement added with it is partial → **AUD18-01**, its tests are partly non-discriminating → **AUD18-02** | See notes. |
| AUD16 observation: incorrect M03 kill claim | **VERIFIED (withdrawn)** | §12 now records M03 as equivalent; M03 survives again (`mutants18_phase1.out`). |
| AUD10-06 / AUD10-07 (owner) | OPEN (owner) | Unchanged. |

**Evidence: AUD16-01.**
- `mutants18_phase1.out` (32 files: the AUD16 31-file set + `test_alpha3_audit16.py`, first):
  - N19 (b = 0 override off) → `test_aud16_01_n19_genuine_b01506e_mcnemar_b_zero_verifies[mcnemar_b0_c5]`.
  - K05 (Mauchly n = `nrow(wide) - 1`) → `test_aud16_01_k05_mixed_mauchly_uses_n_minus_groups`. K16 / K17 are now also killed by it.
  - K18 (message lists first term) and K20 (note lists first term) → `test_aud16_01_k18_k20_every_noncomputable_term_is_listed`.
- The N19 fixture is genuine: I regenerated it with the developer's generator on my own b01506e export
  (`g_b015.py` → `E:\sx_tmp\aud18\recs\b015_devgen.json`). The typed records of all 3 cases are identical; the results differ only in
  elapsed time and the script / load-script hashes (`p30_b015_fixture_genuine.out`). Fixture SHA-256 `7465ceb1…df76` equals the pinned value.
  b01506e stored the b = 0 matched OR as `0, ok`, which is what the test asserts first.
- The K05 test's oracle (`mauchly.test` on `lm(Y %*% C ~ g)`, 3 groups 6/7/8, k = 4) is independent of the app; my own p21 run over
  30 rows in 13 designs again agrees to ≤ 3.5e-14 (the 2.5e-8 case is the known 1e9-offset loss in the uncentred R oracle) (`p21_mauchly.out`).
- Red / green: with the pin's tests on 686c4a6 source (`pt686.bat`, `red16_on_686.out`) the four AUD16-01 tests pass (they are mutant
  guards, as the report says) and the two AUD16-02 tests fail, as claimed.

**Evidence: AUD16-02 (labels and the `mauchly_method` fact).**
- `mauchly_method` is read from the result's own Sphericity note: "stats::mauchly.test" appears there from 686c4a6 on, unconditionally
  whenever the table exists (`builders.py:617-620`). It is set only when the table exists (`typed_adapters.py:330`).
- `p31_readers.py` over **every generation** (§3): 582 Mauchly-labelled records, **0 inconsistencies** between `mauchly_method`, the note,
  the B-01 algorithm and the diagnostic algorithm (`p31_cmp.out`, last line):
  - b01506e, 577908e, 41491ee, a82cda5 and alpha.2 RM results → `car`, label "Mauchly W and p from car … before 686c4a6";
  - 686c4a6 and af23913 results → `stats_contrasts`, label "Mauchly W from car …; p as stats::mauchly.test …";
  - RM results without a Sphericity table (two-level-only) → no field, no label.
- Tampers (`p32_tamper_roundtrip.out`): on a 0.8 record, changing or removing `mauchly_method` is refused; adding it to a 0.7 or 0.6
  record is refused; a 0.8 record relabelled 0.7 with the field kept is refused; a b01506e record relabelled 0.8 claiming
  `stats_contrasts` is refused. Layout-equal forgeries (relabel + the true value) are accepted — by design, records are verified
  against their result, `origin` is not tamper-proof (W1-AUD-09).
- Save / `Project.open` with 0.6 (577908e), 0.7 (b01506e, 686c4a6) and 0.8 records in one project: 10 / 10 written back verbatim, schema
  column keeps 0.6 / 0.7 / 0.8, all resolve "stored" with the right method (`p32_tamper_roundtrip.out` (b)).

**Evidence: the fingerprint test fails on an unversioned layout change — for the kinds in its corpus only.**
- I recomputed the 0.8 fingerprint independently (`fpcalc.py`): `af756641…8b16` over 340 key paths, equal to the test's constant.
- Unversioned layout changes applied to copies of the pin (schema left at 0.8), `mutants18_phase1.out` / `mutF.out`:
  - **fails as intended:** F01 new top-level key in every record (killed already by the 0.7 reader test), F04 new key in rank-test
    records (mann_whitney is in the corpus) → fingerprint test, F08 `mauchly_method` dropped, P03 not recorded, P14 schema label back to 0.7;
  - **passes (not detected):** F02 new key in ordinal-regression records, F03 in correlation-matrix records, F05 in hierarchical-lm
    records, F06 in multinomial records (re-run against their killing candidates in `mutF.out`: 103 passed each); P13 (the field
    written also for RM results with no Sphericity table) → **AUD18-01**.

## 2. New findings

### AUD18-01 (P3, CONFIRMED): the layout-fingerprint test enforces only part of the versioning rule
**Requirement:** report §12 ("every change of the typed-record LAYOUT gets its own schema version with a reader for the previous one …
The rule is now enforced by a test"); W1.01 / W1.09 backward compatibility; protocol pass 4.

**Where:** `tests/test_alpha3_audit16.py:127-141` (`LAYOUT_FINGERPRINTS`, `test_aud16_02_layout_fingerprint_per_schema_version`);
`src/statexplore/core/typed_result.py:30` (`READABLE_SCHEMAS`) and `:395-397` (projection table, default identity).

**Observed:**
1. **Corpus coverage.** The corpus is the 20 results of the 577908e fixture plus two b01506e results. It contains no result of
   `ordinal_reg`, `multinom_reg`, `cor_matrix`, `lm_hierarchical`, `cor_partial`, `likert_sensitivity` (whole adapters) nor of
   many `_w103` / `_w103_rest` / C01-C04 kinds. An unversioned layout change in those records passes the test and the 32-file
   suite: F02 (ordinal), F03 (cor_matrix), F05 (lm_hierarchical), F06 (multinom) SURVIVE (`mutants18_phase1.out` for F06; F02 / F03 / F05
   were first reported KILLED by unrelated tests under heavy load and SURVIVE on re-run, `mutF.out`, see §3).
2. **Union of paths.** The fingerprint is the union of key paths over the corpus, so adding an existing key to more records, or
   dropping it from some, is invisible. Example: P13 (`mauchly_method` written also when there is no Sphericity table, i.e. a NEW
   two-level-only RM record would claim `car` = "p from car, before 686c4a6") SURVIVES.
3. **The "reader for the previous one" half is not enforced.** Simulated future bump (copies `E:\sx_tmp\aud18\r03`, `r04`):
   schema 0.9, a new top-level field, the 0.9 fingerprint added to the test, every existing projection (0.7 / 0.6 / 0.5 / 0.4)
   updated to drop the field — exactly what the failing tests tell a developer to do — but
   - r03: 0.8 not added to `READABLE_SCHEMAS`;
   - r04: 0.8 added but without a projection (the default is identity, `typed_result.py:397`).
   The reader-related tests (10 files: audit10/12/13/15/16, backward_compat, w1_09_persistence, w1_01_contracts, w1_06_effects,
   project) give **218 passed, 6 skipped, 0 failed** for both (`ptR_r03.out`, `ptR_r04.out`), while **67 / 67 genuine 0.8 records
   written by af23913 are refused** ("schema … not readable" for r03, "differs from its result (edited or stale record)" for r04)
   (`p33_read08.py`; transcript `p33_p34_console_transcript.out`). No test holds a genuine 0.8 record, and nothing ties the keys of `LAYOUT_FINGERPRINTS` to
   `READABLE_SCHEMAS` or to the projection table. (A naive bump that does not update the old projections IS caught, by the
   genuine 0.4-0.7 fixtures: r01 / r02, 42 failed each, `ptR_r01.out`, `ptR_r02.out`.)

**Impact:** no wrong output at af23913. The regression class the rule exists to prevent (a layout change that leaves stored records
unreadable or "edited") can still pass the suite for about a third of the typed kinds, for per-kind key moves, and for the very
next schema bump (0.8 → 0.9). The report's claim "the rule is now enforced by a test" is too strong.

**Fix (narrow):**
- Make the corpus cover every key of `ADAPTERS` and `_TEST_TABLE`, and assert that coverage in the test (a genuine stored result per kind;
  a missing kind fails).
- Fingerprint per production key (kind → sorted paths), not one union.
- Freeze a genuine 0.8 fixture written by af23913 (as for 0.6 / 0.7) and assert that every schema listed in `LAYOUT_FINGERPRINTS`
  other than the current one is in `READABLE_SCHEMAS` and has an explicit projection (no identity default for a non-current schema).

### AUD18-02 (P3, CONFIRMED): AUD16-02 tests are partly non-discriminating; four real mutants of the correction survive
**Requirement:** protocol pass 4 (verifier strength); the W1 red / green rule.

**Where:** `tests/test_alpha3_audit16.py:107-108`; code under test `typed_adapters.py:267-276, 325-331`, `assessment.py:233-238`,
`typed_result.py:467` (0.5 projection).

**Observed (`mutants18_phase1.out`; P-series built for this audit):**
- Lines 107-108 assert `"stats::mauchly.test" in x["algorithm"]` for the NEW record's B-01 items and diagnostics. Both labels contain
  that substring (the `car` label says "p differs from stats::mauchly.test …", `typed_adapters.py:270-271`), so the assertions
  pass for either label. Consequences:
  - **P12** (diagnostics always use the `car` label → every NEW RM record's diagnostics say "the version before 686c4a6") SURVIVES.
  - **P11** (diagnostics always use the `stats_contrasts` label → OLD records' diagnostics claim stats::mauchly.test) SURVIVES:
    old diagnostics are not asserted at all. (`algorithm` is metadata, `_METADATA["diagnostics"]`, so no verification catches it.)
  - P10 (the same for B-01 items) is killed only through the OLD-record assertion on line 101.
- **P13** (method recorded without a Sphericity table) SURVIVES (no two-level-only RM case; see also AUD18-01 item 2).
- **P08** (the 0.5 projection keeps `mauchly_method`) SURVIVES. It is reachable: a82cda5 (schema 0.5) typed `anova_rm` /
  `anova_mixed`. Of my 67 genuine a82cda5 RM records, the pin and 686c4a6 both read 42 as "stored"; with P08 all 67 are refused
  (`p34_p08.py`, transcript `p33_p34_console_transcript.out`: pin `{'stored': 42, refused: 25}`, P08 `{refused: 67}`). No 0.5 fixture contains an RM record.
- P09 (0.4 projection keeps the field) is equivalent: a 0.4 record can only be C01-C04 (`typed_result.py:490-491`).

**Impact:** no wrong output at af23913 (all 582 labelled records consistent, §1). The provenance labels of NEW records and of OLD
diagnostics, and the 0.5 RM reader path, could regress without a red test.

**Fix:** assert the exact label (or a discriminating prefix: "Mauchly W from car (summary.Anova.mlm); p as" vs "Mauchly W and p from
car") for new AND old records, in both `assessment` and `diagnostics`; add a two-level-only RM case asserting no `mauchly_method`;
add a genuine a82cda5 (0.5) RM record to the fixtures (generator already exists for a82cda5) and verify it as stored.

### Observations (no finding)
- The `car` label embeds a commit id ("the version before 686c4a6"). `algorithm` strings are not shown in the GUI or exports
  (no use outside `core/`), but they are in the persisted typed record; a release name ("before 1.4.0-alpha.3") would be clearer.
  Cosmetic.
- `mauchly_method` is derived from free text of the result's note. Editing the stored RESULT's note flips it, and a 0.7 record still
  verifies (`p32` last line). The result itself is the source of truth and is outside typed-record verification for every fact, so this
  is not specific to this change. The wording is guarded: a note edit that drops "stats::mauchly.test" would fail line 106.
- Pre-existing, unchanged: 25 / 67 genuine a82cda5 (0.5) and 19 / 67 genuine 41491ee and 577908e (0.6) RM records are refused as
  "differs from its result" by BOTH 686c4a6 and the pin (identical per case, `p31_cmp.out`). The RM numbers of those builds changed in
  later corrections (AUD12 exact strata, AUD13 scale invariance, AUD15 sphericity availability). Not a regression of this change.
- Under heavy parallel load (4 mutant jobs + 2 full suites + R generators), three mutants were "killed" by unrelated tests
  (`test_w1_06_effects::test_mixed_design_typing_between_vs_within_terms`, `test_w1_03_margin::test_noninferiority_…`,
  `test_w1_02_stats::test_c07_three_factor_…`); each passes on re-run (`mutF.out`). Load sensitivity of those tests is
  suspected, not confirmed.

## 3. Mutants (`mutants18.py`; the AUD16 runner re-pointed at af23913)

**92 mutants** (`mutants18_phase1.out`), on the 32-file set (`test_alpha3_audit16/15/13` first, then the AUD16 31 files):
- the AUD16 71 mutants minus M09b (its `sx_ssp` target no longer exists), with N18 / K07 re-targeted to the new `READABLE_SCHEMAS` /
  projection lines;
- 14 P-series mutants of the AUD16-02 correction and 8 F-series unversioned layout changes (§1, AUD18-01).

**Result: 82 KILLED, 10 SURVIVED;** F02 / F03 / F05 kills were spurious (see observations) → effectively **79 KILLED, 13 SURVIVED**:
- AUD16-01 targets: **N19, K05, K18, K20 all KILLED** by their new tests.
- Equivalent, as in AUD16: M03 (≤ 4.3e-7 rel), N02, W03, K19.
- Real, new: P08, P11, P12, P13 → AUD18-02; F02, F03, F05, F06 → AUD18-01. P09 equivalent.

**All-files run of the survivors: NOT COMPLETED.** The phase-2 run of the 13 survivors against all 72 test files
(`mut18all.bat`, `MUT_ALL=1`) started at about 17:25; Windows interop from WSL then failed (`UtilAcceptVsock: accept4 failed 110`,
every `cmd.exe` call timing out, a `MemoryError` in a probe just before) and did not recover in 40 minutes, so no Windows process could
be started. Kills are final (a kill on a subset is a kill on all files). The 13 survivors are confirmed only against the 32-file set,
which contains every reader / RM / AUD test file. The 40 test files outside it (older v1.x, GUI, export, discovery suites) do not
import the changed modules' new names, but this was not executed. **Remaining action: run `mut18all.bat` (2 jobs) once.**

## 4. Regression: nothing statistical moved

- **RM / mixed oracle sweep** (`p24_oracle.out`): the AUD16 60 random designs through `p20.check` on the pin: every number, note,
  message, typed correction and B-01 status against the independent oracle — **0 failures**, max rel 1.1e-15 (largest per design).
- **Cell by cell pin vs 686c4a6** (`p24_cmp_pin_vs_686.out`): the full dumps (status, messages, every table's name / columns / notes /
  rows) of the 60 designs are **byte-identical** (`E:\sx_tmp\aud18\sweep_pin.json` = `sweep_686.json`). No status, message, note or
  value changed; the `sx_ssp` removal is behaviour-neutral.
- **Mauchly** (`p21_mauchly.out`): unchanged vs AUD16, W / p ≤ 3.5e-14 against fresh-Rscript `mauchly.test`.
- **ATA frozen inventories:** `inv_pin18.json` (ATA-001..005: tables, columns, notes, cells, value keys) is byte-identical to
  `inv_pin16.json` / `inv_pin15.json` (SHA-256 `9d452d64…1ab6`). ATA-006..008 (mixed / GEE / survey) use `mixed.py` / `survey.py`,
  not in the diff; `assessment.py` changed only in the `anova_rm` / `anova_mixed` branch.

## 5. Backward compatibility: every earlier record generation (`p31_readers.py`, `p31_cmp.out`)

Each set was resolved by the pin AND by 686c4a6; per case the outcome (`stored` / `migrated` / refusal reason) and the facts hash
(facts minus `schema` / `mauchly_method`) were compared. **0 differences in every set** (the only difference is the 0.8 set, which
686c4a6 correctly refuses as a newer schema).

| Generation | Source (genuine, written by that build) | Cases | Pin result |
|---|---|---|---|
| 0.4 | AUD10 base project (`E:\sx_tmp\aud10\old_base.json`) | 17 | 5 stored, 12 migrated |
| 0.5 | AUD12 a82cda5 project; dev a82cda5 fixture; **new** a82cda5 RM set (67) | 11 / 6 / 67 | 9+2 / 6 / 42 stored + 25 refused (pre-existing, = 686c4a6) |
| 0.6 41491ee layout | dev fixture; AUD13 project; AUD15 p16; **new** RM set (67) | 15 / 18 / 7 / 67 | 15 / 18 / 1+5 mig+1 ref / 48 + 19 ref (= 686c4a6) |
| 0.6 577908e layout | dev fixture; AUD16 regeneration; AUD15 p16; **new** RM set (67) | 20 / 20 / 7 / 67 | 20 / 20 / 4 + 3 accepted refusals / 48 + 19 ref (= 686c4a6) |
| 0.7 b01506e | dev rb01506e fixture; my regeneration; AUD16 p16 + 20 kinds; **new** RM set (67) | 3 / 3 / 7 / 20 / 67 | all stored |
| 0.7 686c4a6 | **new**: 20 kinds, p16 set, McNemar boundaries (10), RM set (67) | 20 / 7 / 10 / 67 | all stored |
| alpha.2 historical (results only) | dev alpha2 fixture; AUD10 alpha.2 project | 8 / 17 | all migrated (RM → `car`) |
| 0.8 af23913 | **new** RM set (67), own records | 67 | all stored; save / open verbatim (§1) |

The new RM sets are `g_rm.py` (the 60 sweep designs + 3x3, k4, mixed 3g × k4, all-singular n2 3x3, 2x2-only, k3, mixed 2g 3x2) run under
each old build.

## 6. Test runs
- **Pin, full suite (72 files): INCOMPLETE.** `suite18.out` reached ~37 % (about 1 000 tests) with **0 failures** when interop
  failed. Note: one of my targeted re-runs accidentally used the same `--basetemp` as this run (pytest refused to clear a locked file,
  so the run was not disturbed in any visible way, but it is a further reason to repeat it). Not re-run.
- **Pin, 32-file set:** every SURVIVED line in `mutants18_phase1.out` is a full 32-file pass (722 passed, 6 skipped). P09 is
  behaviour-identical to the pin (it only changes the unreachable 0.4 RM path), so its line is effectively a pin run: **722 passed,
  6 skipped, 0 failed**. The 6 skips are the declared W1 design skips.
- `test_alpha3_audit16.py` on af23913 source: 6 passed (implied by every mutant run); on 686c4a6 source: 4 passed, 2 failed (`red16_on_686.out`).
- Developer's claim (46 files: 874 passed, 6 skipped) was not re-executed.
- **Remaining action:** run `pt3.bat tests` once on a quiet machine.

## 7. Verdict
**Closed:**
- AUD16-01: N19, K05, K18, K20 are killed by genuine-data tests; the b01506e fixture is genuine (regenerated, identical typed records);
  `sx_ssp` removed with no behaviour change.
- AUD16-02: provenance labels and the `mauchly_method` fact are correct and consistent on every record generation (582 labelled records,
  0 inconsistencies); schema 0.8 with a 0.7 reader reads every earlier generation (0.4, 0.5, 0.6 in both layouts, 0.7 from b01506e and
  from 686c4a6, alpha.2) with outcomes identical case by case to 686c4a6; save / open keeps records verbatim.
- No statistic moved: the 60-design RM / mixed dump is byte-identical to 686c4a6 and passes the independent oracle; Mauchly agrees
  with fresh-Rscript `mauchly.test`; ATA-001..005 inventories byte-identical.
- The M03 claim is withdrawn as requested.

**Open:**
- AUD18-01 (P3): the layout-fingerprint test covers only the corpus kinds, a union of paths, and not the "reader for the previous
  version" half of the rule (a 0.9 bump that drops the 0.8 reader passes the reader tests while refusing 67 / 67 genuine 0.8 records).
- AUD18-02 (P3): non-discriminating label assertions (`test_alpha3_audit16.py:107-108`); P08, P11, P12, P13 survive (P08 reachable
  through genuine a82cda5 0.5 RM records).
- AUD10-06 / AUD10-07 (owner).
- Execution gaps (environment): the full 72-file suite on the pin and the all-files survivor run were interrupted (§3, §6).

There is no P0-P2 finding.

**Overall: HOLD (minor) for `af23913`.** Both new findings are non-cosmetic P3 coverage gaps (no wrong output today). Expected to become
**GO-with-owner-items** once the AUD18-01 / -02 tests are added, AUD10-06 is dispositioned, and the two interrupted runs are repeated green.

**Limitations:** no frozen build, installer, GUI-interactive or ATA candidate-source run; at most two within factors; the near-singular
threshold is car's; the full suite and the all-files survivor run were not completed (Windows interop failure); no guarantee of zero
remaining errors.
