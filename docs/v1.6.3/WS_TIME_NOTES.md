# v1.6.3 workstream TIME: time-handling audit (owner decision 11)

Branch `v163/time` from `dev/v163` 9486eefb (contains fix 86f493f1). Corrective scope only, no new features.

## Commits
- 3ba0762f: tests `tests/test_v163_time_audit.py` (28 tests, matrix rows TIME-01..14; row id in every name).
- 08dc7caf: application fix `src/statexplore/core/structure.py` (TIME-D1, TIME-D2), separate commit.
- (this commit): matrix `docs/v1.6.3/time_audit/Time_Audit_Matrix_v1.6.3.csv`, `ROUTE_EXPOSURE.md`, these notes.

## Results (raw)
| Run | Source | Result | Log |
|---|---|---|---|
| before (published build) | E:\sx_v163_base dc386fb | 16 failed / 12 passed | `E:\sx_v163_work\ev\time\before_dc386fb.log` |
| branch, before fix (red) | 3ba0762f | 6 failed (exactly the TIME-D1 / TIME-D2 tests) / 22 passed | `E:\sx_v163_work\ev\time\branch_prefix_red.log` |
| after | 08dc7caf | 28 passed in 91 s | `E:\sx_v163_work\ev\time\after_branch.log` |
| related regression after fix | 08dc7caf | test_v163_aud162 + test_v161_aud160 + test_v162_aud161 + test_v160_infra_d03: 123 passed; time audit + test_v162_kit_cases + test_mixed + test_v136: 108 passed | `E:\sx_v163_work\ev\time\after_related_regression.log` (the first set was run inline, no log file) |

The baseline failures are the expected AUD162-001 / AUD162-002 / INT-162-10 behaviour plus TIME-D1 / TIME-D2
("now" accepted, mixed time zones raised a raw pandas ValueError, numpy schedules stored as text, label collision
accepted, save TypeError).

Matrix: 9 PASS, 5 PASS_WITH_LIMITS (TIME-02, -03, -06, -12, -14), 0 FAIL / BLOCKED. One case NOT_APPLICABLE inside
TIME-14: cancellation, because the inspector is synchronous pure pandas with no cancel control (asserted in the test).
No inherited test was edited.

## Defects found
- **TIME-D1 (proposed P2, fixed in 08dc7caf).** `long_to_wide`: two differently written time values with the same
  encoded time (e.g. "2020-01-01" and "2020-01-01T00:00" under Date / time, or "1" and "01" under numeric) created a
  second, all-empty visit column recorded as structurally absent for every person, and `restore_long` rewrote the
  second spelling to the first (the source label was lost). GUI-reachable (longitudinal inspector, long -> wide).
  Root cause: the columns were the distinct (encoded time, label) pairs, but cells were placed by encoded time only,
  so two pairs sharing one time collapsed into the last column. Fix: typed refusal `d03.reshape.invalid_spec` naming
  both values. P2 reason: silent change of a reshaped dataset and its provenance on a supported GUI route; no fitted
  model affected.
- **TIME-D2 (proposed P3, fixed in 08dc7caf).** `wide_to_long` with declared date objects (Timestamp / date) or
  numpy numbers produced a dataset that could not be saved (raw `TypeError: not JSON serializable`; the atomic save
  leaves the existing file intact), and numpy integer schedules were stored as text labels ("0", "7"). API-only (the GUI
  passes floats or text). Root cause: the provenance recorded the declared values verbatim and the numeric-storage test
  used `isinstance(t, (int, float))`, which excludes numpy integers. Fix: numpy numbers become Python numbers before
  use; provenance records date objects as ISO text, which the Date / time coding reads back to the same times.
- Residual P4 (not fixed, API-only): other non-JSON declared values (e.g. `Decimal`) still make the reshaped dataset
  unsaveable. The fixed-date pattern's `\d` also matches non-ASCII digits (e.g. Arabic-Indic); they parse to the same
  fixed date, so the result is deterministic. Information only.

## AUD162-001 / AUD162-002 route exposure
See `docs/v1.6.3/time_audit/ROUTE_EXPOSURE.md`. AUD162-001 is GUI-reachable (inspector) and is fixed on API, GUI,
restored-project and generated-code routes. AUD162-002 is confirmed API-only: the wide -> long dialog and the
mixed-model page never supply an explicit time coding (offscreen test). The proposed severity is P3 for the shipped
exposure, or P2 if the owner counts the API as a supported route.

## Owner decisions (convention choices, not fixed)
- OWN-TIME-01 (TIME-02): CSV tokens such as `NA`, `n/a` and `null` become missing through the pandas default
  `na_values`, and the import report has no line for them. They are disclosed only as missing time rows at
  inspection. Options: keep and document, or add an import-report count (a new disclosure, so outside this corrective).
- OWN-TIME-02 (TIME-06): naive wall times are differenced as civil time with no zone or DST rule assumed, so a naive
  time inside a spring gap is accepted. Aware values and explicit offsets are compared as instants. Options: keep and
  document, or refuse naive times that carry a time of day.
- OWN-TIME-03 (TIME-03): SPSS DATE-format variables import as fixed ISO text (string storage), while DATETIME
  variables import as datetime storage. The values are exact. Confirm this is acceptable.
- OWN-TIME-04: ratify the TIME-D1 (P2) and TIME-D2 (P3) classifications and their fixes, and the AUD162-002 exposure
  conclusion.

## Limits of this audit
Offscreen Qt only (no real display). Memory was measured as Python allocations with tracemalloc, not process RSS; the
largest case was 200,000 rows and 40,000 persons, run three times. R used the bundled library (fresh Rscript for the
portable bundle and an independent lme4 oracle). A datetime column used as API-only categorical time was not fitted.
Linux / other pandas versions were not run.
