# StatExplore 1.8.1: qualification supplement

31 December 2026. Build `d0d2b185e13403be314f3ccc2cd767d976f616a4` (unchanged). Answers the follow-up request of the independent review of the same day.
**No product defect was found. No 1.8.2 is proposed. Formal acceptance stays with the owner.** Nothing in the published release was changed.

| Request | State |
|---|---|
| 1. Evidence mapping, audit tests, gate count | done |
| 2. Memory and crash | partly: cause narrowed, crash points repeated; **the repeat of the full stages on an idle computer is NOT RUN** |
| 3. Deviations, backward opening | done |
| 4. Pending decisions | listed below |

## 1. Evidence mapping

- **The four digests without a public file** belong to the original test reports. Public copies have the computer name replaced, so their hash differs. Same test ids and same outcomes in all of them, and the sanitizer run again gives the public bytes: [crosswalk](evidence_crosswalk_v1.8.1.csv).

| Original (cited) | Public | Report | Tests |
|---|---|---|---:|
| `aa12e47a…` | `b1649873…` | `v180_meta.xml` | 602 |
| `e41af816…` | `23af00d7…` | `v181_audit.xml` | 67 |
| `52bbcf44…` | `2cf4e6ac…` | `v181_plan.xml` | 8 |
| `94a54568…` | `6598dca8…` | `v180_fix.xml` | 144 |

  The crosswalk also covers the three reports cited only by rows that are not passed (`v181_gui`, `v180_disp`, `v180_kit`). The other four cited digests are public files with the same bytes.
- **All 69 checks**, with every test id including its parameters: [mapping](evidence_mapping_69_v1.8.1.csv). Every cited digest and every test id was found, and every mapped test case passed. This shows which tests stand behind a row; whether they are the right combinations stays a judgment of the reviewer.
- **The six audit tests** (`tests/test_v181_audit.py`, all passed):

| Test | MA-002, MA-056 | MA-004 |
|---|---|---|
| `test_audit_hold_unresolved[A180-01_cross_role-meta.dep.arm]` | direct | context |
| `test_audit_hold_unresolved[A180-01_same_row-meta.dep.same_arm]` | direct | context |
| `test_audit_hold_unresolved[A180-02_precision-meta.row.ci_asymmetric]` | context | direct |
| `test_audit_two_decimal_override` | not cited in the tracker; added here as context | direct |
| `test_audit_valid_inputs[independent-3]` | direct | context |
| `test_audit_valid_inputs[centered-2]` | context | direct |

- **Count:** 69 checks = **57 passed, 5 open for the reviewer** (MA-003, 033, 038, 043, 044) **and 7 for the owner or attended** (MA-028, 035, 039, 040, 041, 042, 045). The text of gate G1 named 17 open rows from the 1.8.0 list; it is corrected in the gate register.

## 2. Memory and crashes

**The low value of 552 MB is free physical memory, not the memory limit that makes a program fail.** At the same moment (05:46:18, round Q2, stage `suite_g8`) Windows could still give out 3,514 MB (free commit). No allocation failed and the stage passed.

| Stage | Q1 attempt 1 | Q1 repeat: peak / lowest free commit | Q2: peak / lowest free commit |
|---|---|---|---|
| `suite_g4` | crash | 6.24 GB / 4.6 GB | 6.25 GB / 5.4 GB |
| `suite_g5` | 3 failed tests | 5.96 GB / 5.6 GB | 5.90 GB / 5.8 GB |
| `suite_g8` | crash | 8.31 GB / 4.0 GB | 8.33 GB / 3.4 GB |
| `v150_migui` | crash | 3.73 GB / not among the lows | not in this round |
| `v160_integ2` | crash (also in 1.8.0) | 7.73 GB / 4.8 GB | not in this round |

Peaks are the committed memory of the whole process tree. Attempt 1 started with about 10 GB free, and Windows reported "no virtual memory" eight times.

**New focused repeats** of the tests that were running at the four crashes, and of cancellation and recovery, each in a new contained process tree (frozen source, 5 rounds, [raw values](crash_point_repeats_v1.8.1.csv)):

| Test | Passed | Peak, process tree |
|---|---:|---:|
| `v160_integ2`: drawing of `agree_kappa` | 5 of 5 | 0.52 GB |
| `suite_g4`: CSV status and reload | 5 of 5 | 0.69 GB |
| `suite_g8`: audit button | 5 of 5 | 0.45 GB |
| `v150_migui`: M11 | 5 of 5 | 0.92 GB |
| Stop a running meta-analysis, then fit again | 5 of 5 | 0.50 GB |
| Cancel a search; cancel a power simulation | 5 of 5 each | 0.89 GB |
| Cancel, then resume, each model exactly once | 5 of 5 | 0.51 GB |

- **What this shows:** the crash points do not fail on their own, and one test needs far less memory than its stage. So the stage collects memory over many tests in one process. That the crashes came from memory exhaustion is well supported, still not proven.
- **What it does not show:** the computer was **not idle** (an emulator and browsers were open, 9 GB free commit). The full stages need up to 8.3 GB and were therefore not repeated; that could have stopped the owner's other programs.
- **Left to do, needs the owner:** close the emulator and browsers, at least 13 GB free commit (the limit of the test driver); then `suite_g4`, `suite_g5`, `suite_g8`, `v150_migui` and `v160_integ2` three times each, about 1.5 hours. Until then MA-044 stays open.
- Both verdicts of the Q2 gate are kept: STOP with the list made before the round, OK with the one number 147 corrected to 148 (INT-181-05).

## 3. Deviations and older versions

**NUM-3**, measured again on this build without the expected-failure mark. Both tests fail as declared; they are never counted as passes.

| Case | Values outside 1e-6 | Largest relative difference |
|---|---:|---:|
| `num_fiml`, listwise, MLR | 7 of 30 | 3.37e-6 |
| `num_fiml`, FIML, MLR | 2 of 30 | 1.31e-6 |

Same counts and sizes as 1.7.1 and 1.8.0. Cause: the root search of the engine for RMSEA confidence limits. The owner accepted it for 1.7.1 only.

**Matched power** is a different matter: no result differs. One check of 13 (`Q2-POWER-ENV`) compares the versions of Python, NumPy, SciPy and Windows with an older reference computer, and cannot pass on this one. The other 12 pass, with ten designs exactly equal to the pinned numbers. It stays recorded as FAIL in Q1 and Q2 (OWN-163-04).

**A 1.8.1 project in 1.8.0.** Tested with the code inside both published programs, on a disposable project: written decimals, four saved syntheses (plain; stated decimals; "entries show all decimals"; local arm label). 1.8.0 opened it, two names were edited there, saved, and 1.8.1 opened it again.

| Item | In 1.8.0 | After saving in 1.8.0, back in 1.8.1 |
|---|---|---|
| Data | same | same |
| Written decimals of the file | kept, not used | same |
| Plain and stated decimals | readable; a current result is shown as out of date, "the data changed" | same definitions; results current again |
| "Entries show all decimals", local arm label | listed as **not readable, with the reason**; not usable | same definitions, readable |

- **Nothing was lost and the original file was not changed by opening.** The 25 of 26 result of the earlier trial is kept; its failed line expected 1.8.0 to refuse the file, which was the wrong expectation because the project format is the same.
- **Two cautions:** the message "the data changed" in 1.8.0 is not accurate, because only the record of decimals is new. And 1.8.0 does not have the two corrections: a shared group or an unexplained interval is **not** stopped there. Do not run meta-analyses in 1.8.0.
- Not tested: clicking through the 1.8.0 window; removing an unreadable synthesis there by hand deletes it, as intended.

## 4. Pending decisions

None is decided by this page. The reviewer recommends to keep or accept all INT items.

| Id | Question in short | Reviewer |
|---|---|---|
| INT-180-01 to -03 | notices for saved 1.7.x results; no 1.7.2; light colors and Tab key | keep; -03 after the attended check |
| INT-180-04 | what an export contains at first | keep; check study names and free text before sharing |
| INT-180-05 to -08 | double-zero studies; withheld ambiguous fits; installer private, no timing or offline run; plot direction | keep |
| INT-180-09 | the skip added to the review list after Q1 of 1.8.0 | accept this declared skip only |
| INT-181-01 to -04 | local arm labels; question about decimals; old results out of date; size limits | keep |
| INT-181-05 | 147 corrected to 148 | accept for this run only |
| INT-181-06 | the CFA / SEM correction stays in | keep |
| NUM-3 | accept the two deviations for 1.8.1? | **accepted by the owner on 1 January 2027**; still not a pass |
| MA-035 | time and memory limits | agree before any timed run |
| MA-003, 033, 038, 043 | accept within the stated scope | accept within scope |
| MA-044 | accept, or wait for the idle repeat | keep open |
| MA-045 | formal acceptance of 1.8.1 | **accepted by the owner on 1 January 2027** |

**Attended by the owner** (about 2 hours, [checklist](OWNER_CHECKLIST_v1.8.1.md), isolated copy and invented data): plots (MA-028), scaling (MA-039), keyboard and Narrator (MA-040), real Excel. **Deferred, never a pass:** private installer (MA-041, 042), clean computer, offline round, timing. Those of 1.7.1 stay separate.

Not reviewed independently: this supplement was written by the developer.
