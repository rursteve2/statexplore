# Qualification of v1.8.0: reconciliation of the raw session files (MA-044)

Source: the sealed sessions of build `e94dbf2e` (original hashes; the public files are in `evidence_crosswalk_v1.8.0.csv`), the review gate files and the suite of record. Nothing was run again for sections 1, 2 and 4.

| Session | Stages | Pass | For review | Blocked | Sealed ZIP |
|---|---:|---:|---:|---:|---|
| Q1, first attempt, 28 Dec 2026 | 103 | 80 | 22 | 1 | `a103751a…` |
| Q1 after the retry, 29 Dec 2026 | 103 | 81 | 22 | 0 | `f068f523…` |
| Q2, 29 Dec 2026 | 50 | 40 | 10 | 0 | `32224181…` |

"For review" is never a pass. MA-044 stays open: the computer was not idle during Q1, no offline round and no matched timing were run, and the attended checks are not done.

## 1. Interruption of Q1 and its retry

| | First attempt | Retry |
|---|---|---|
| Stage | `v160_integ2` | the same, folder `retry_79e13cde` |
| Time (local) | 28 Dec, 12:43:36 to 12:45:13 | 29 Dec, about 00:30 to 00:32 |
| Result | `BLOCKED_OR_INTERRUPTED`: the test process ended with 0xC0000005 (access violation), no JUnit file | 88 of 88 pass, exit 0 |
| Memory | Windows event 2004 (no virtual memory left) in the same second. It names vmmem 8.3 GB, HD-Player 6.3 GB and this Python process 2.3 GB. Error reporting then failed: "The paging file is too small" | peak 8.3 GB for all processes of the stage |

- The retry is the runner's own `--retry-blocked`. A comparison of the two session files shows that only this one stage changed. The first attempt is kept in `prior_attempts` with its own hash list.
- The JUnit files of the two ZIPs hold 12,415 and 12,503 results: the difference is these 88.
- **Cause: low memory is probable, not proven.** The dump shows the drawing of a group box with a painter that has no engine, which fits a picture that could not be allocated. A destruction of an object on another thread at an earlier moment is not excluded.
- The comment in `Q1r.bat` ("after the documented runner fix") is wrong. No runner fix was made.
- The same 88 tests pass in the suite of record of this build.

## 2. The failed check in the stage `matched_power` (Q1 and Q2)

| | |
|---|---|
| Check | `Q2-POWER-ENV`, the only failure of 13 checks, in Q1 and in Q2 |
| Question | Are Python, NumPy, SciPy and the Windows version the same as on the older reference computer (`contracts/q1_anchor.json`, `18f2e88c…`)? |
| Expected | Python 3.14.6, NumPy 2.5.5, SciPy 1.18.1, Windows-11-10.0.26100-SP0 |
| Got | Python 3.11.1, NumPy 2.4.6, SciPy 1.17.1, Windows-10-10.0.19045-SP0 (all three programs: alpha.6, alpha.7, candidate) |
| Why | It compares names of versions, not results. On this computer it cannot pass |
| The other 12 checks | pass: exit, list of designs, and 10 of 10 designs give exactly the pinned numbers, without a tolerance |

| Release | Q1 | Q2 | Got | Result rows of the candidate |
|---|---|---|---|---|
| 1.6.3 | FAIL | FAIL | same values as above | identical |
| 1.7.0 | FAIL | FAIL | same | identical |
| 1.7.1 | FAIL | FAIL | same | identical |
| 1.8.0 | FAIL | FAIL | same | identical |

The reference file is byte-identical in all four runners. So this is the same failure, not a new one. The text stored with the check, "same … strings as Q1", is misleading: it means the older reference session, not the Q1 of this release. Decision OWN-163-04 accepts the equality of the ten designs only. The check stays a failure in the record.

## 3. The four open deviations

They are **two of NUM-7 and two of NUM-3**, not four of NUM-7. The same four appear in the suite of record, in Q1 (`v171_num`) and in Q2 (`q2_v171_num`). They are strict expected failures: a pass would be reported as an error. They are counted apart from passes and skips.

| Finding | Test (`tests/`) | Limit | v1.7.1: outside, largest | v1.8.0: outside, largest |
|---|---|---|---|---|
| NUM-7 | `test_v171_num_constraints.py::test_R4_3_constrained_mlr_fiml_and_groups_vs_reference[ML-fiml-2-active_bound]` | 1e-6 absolute | 3 of 42, 2.17e-6 | **16 of 42, 4.43e-6** |
| NUM-7 | the same, `[MLR-fiml-2-active_bound]` | 1e-6 absolute | 3 of 42, 2.17e-6 | **16 of 42, 4.43e-6** |
| NUM-3 | `test_v171_num_ml.py::test_V171_06_07_08_rmsea_interval_ends[num_fiml-num_fiml_listwise-listwise-MLR]` | 1e-6 relative | 7 of 30, 3.37e-6 | 7 of 30, 3.37e-6 |
| NUM-3 | the same, `[num_fiml-num_fiml-fiml-MLR]` | 1e-6 relative | 2 of 30, 1.31e-6 | 2 of 30, 1.31e-6 |

The largest NUM-7 difference is the variance of factor B in group 1: 0.7024845 in v1.8.0, 0.7024779 in v1.7.1, reference 0.7024801.

### NUM-7 became worse in v1.8.0, and the release says it did not

- **What the numbers show:** more values outside the limit (16, before 3) and about twice the largest difference. In relative terms the largest is 8.2e-6 (error variance of `b1`, group 2). The chi-square is 67.134752, reference 67.134777: 3.7e-7 relative, inside its limit of 1e-6, but in v1.7.1 the difference was 2.7e-10.
- **Source of the numbers:** `v171_num_diffs.json`, written by the tests themselves in the work folders of the suite of record, Q1 and Q2 of v1.8.0, and Q1 and Q2 of v1.7.1. All runs of one version agree. A new run of the four tests on 30 Dec 2026 without the expected-failure mark (frozen source, R and library of the frozen portable) gives the same.
- **Cause, found by running single commits:** `73c479f7` still gives 3 of 42; the next one, `c79bd543` ("PRE-R4-3: a limit beside a linear equality is solved on the points that satisfy the equality"), gives 16 of 42. With `sx_num_constr` (`analysis/sem/numerics.py`) the loading with the limit `l2 > 1.2` ends at 1.1999998, not at 1.2: the solution lies 1.8e-7 outside its limit. The final Newton steps are used only when no limit is active, so nothing corrects this.
- **Why no check showed it:** an expected failure passes the gate for any size of the difference. The text "up to 2.6e-6" is a fixed sentence in the test, not a measured value.
- **Effect:** small. These solutions are shown as not interpretable, without standard errors, as before (checked in the new run).

| Statement of v1.8.0 | What the evidence shows |
|---|---|
| Release notes: NUM-3 and NUM-7 "differ from the reference by up to 3.4 parts per million" and are "unchanged from 1.7.1" | NUM-3: right. NUM-7: up to 8.2 parts per million, and changed |
| `WS_FIX_NOTES.md`: "NUM-7 is untouched" | wrong |
| Defect register and OWN-171-18: "5 of 42 estimates", largest 2.6e-6, accepted as "about 3e-6" | not true of v1.8.0 (16 of 42, 4.4e-6), so it lies outside what the owner accepted. The published v1.7.1 had 3 of 42 and 2.2e-6; "5 of 42" is from an earlier state of the code |

**For v1.8.1:** correct the active-limit case (or bring back the v1.7.1 search for it), or ask the owner for a new decision with the measured numbers; correct the published sentences; let the four tests fail when a difference grows beyond the accepted size.

### Acceptance


- **Scope of the acceptance:** OWN-171-11 and OWN-171-18 say "Accepted by the owner … for v1.7.1". The v1.8.0 register carries them "unchanged"; there is no acceptance for v1.8.0. The gate files of Q1 and Q2 and the suite of record still say "owner decision pending".

## 4. The list of accepted review stages, changed after Q1 (INT-180-09)

| | |
|---|---|
| Rule before the run | `review_expected_f180.json` (`46ef10b3…`), the 21 stages of v1.7.1 for Q1 and 10 for Q2. Its text: "v1.8.0 adds no entry: a v180_* or q2_v180_* stage must pass without a skip" |
| What Q1 gave | `v180_infra`: 12 pass, 1 skip. First verdict, 28 Dec 14:00: STOP, for this stage and for the interrupted `v160_integ2` |
| The skip | `tests/test_v180_infra.py::test_library_is_wired_last_and_merged_by_the_build`. The source ZIP has no folder `r/library_v180` |
| Declared before Q1? | Yes, as a skip: the sealed first attempt records `declared_skips` 1, `actual_skips` 1, `undeclared_skips` none. No, as a review stage: the list contradicted the declaration |
| Change | a supplement outside the runner with exactly one more entry, `v180_infra` (exactly 1 not run). Q1 now 22 entries; Q2 unchanged; no earlier entry changed. The runner file was not touched |
| Verdict with the supplement | GATE OK for Q1 (81 pass, 22 for review) and Q2 (40 and 10) |
| The skipped test | passed in the build tree of the frozen commit (13 of 13; public file `build_tree_infra_e94dbf2e.xml`, `0f889658…`) |

This is a change of an acceptance list after the result was known. It is disclosed in the release notes, and it hides no failure, but the predeclared rule was not met. INT-180-01 to INT-180-09 are in `DECISIONS_v1.8.0.md` only; `decision_register_v1.8.0.csv` has no row for them.

**For v1.8.1:** derive the review list from the declared skips when the runner is built, so that the two lists cannot contradict each other.
