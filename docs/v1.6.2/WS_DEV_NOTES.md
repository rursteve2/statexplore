# v1.6.2 — application corrections (AUD161-001, wide-to-long coding probes, G5-04)

Branch `dev/v162` from main fd9c81eb (v1.6.1 published build e23cff2 + post-build records). Fix commit 867402c, kit case
ed166e1d. Evidence folder (private): `E:\sx_v162_work\ev\`. Synthetic data only.

## 1. Reproduction before the change (native Windows)

The auditor's `results/check.py` and `results/gui.py` (StatExplore_161_Independent_Audit.zip, read before running) were run
unchanged on native Windows, Python 3.11.1 (the portable build interpreter), pandas 3.1.1, NumPy 2.4.6, with the v1.6.1
source (`git archive e23cff2 src`) on PYTHONPATH. Output `ev/aud161_001/before_check.log`, `before_gui.log`: identical to the
auditor's Linux `dates311.log` / `gui.log` — numeric coding: 1 eligible person, gap 9.22495e+18; date/time control: 1
missing time, 0 eligible, no gap; occasion index ranks the missing date first ([2.0, 1.0]). **AUD161-001 is confirmed on
Windows at source level** (frozen-portable confirmation: kit case X162 on the frozen candidate, real display).

## 2. Root cause

`core/structure.py::_finite_times` (numeric and occasion-index coding, and the inspector's occasion-index pre-check)
called `pd.to_numeric` on the column first. For a `datetime64[*]` column this returns the int64 storage ticks, and NaT
becomes the finite sentinel -2**63 = -9.223372036854776e18; the "missing stays missing" check (`x.isna() & col.notna()`)
therefore saw no missing value. Consequences: a blank date became a valid time (a second "visit"), the gap was the tick
distance to the sentinel, valid dates were read as ticks in the requested units (micro- or nanoseconds, not days), and
the occasion index ranked the sentinel first. Time-zone aware dates under date/time coding with a naive origin raised a
raw TypeError (found while testing, same family); numbers under date/time coding were silently read as nanoseconds
since 1970.

## 3. Correction and semantics

- `_temporal_type(col)`: "date" for datetime64 at any resolution (s / ms / us / ns), time-zone aware or not, periods,
  and object columns whose non-missing values are dates / datetimes / times; "duration" for timedelta. Detected on the
  dtype (object columns via `infer_dtype(skipna=True)`) BEFORE any numeric conversion.
- Numeric and occasion-index coding of a date or duration: typed refusal `d03.reshape.invalid_spec` naming the column
  and dtype, telling the user to choose **Date / time coding with explicit units and an origin** (dates) or to convert
  durations to a number in declared units first. No origin is ever inferred. The existing refusal id is reused (no new
  roster route; the inspector shows it in its report pane, not a dialog).
- `_finite_times` additionally refuses any value that was missing before and numeric after coercion (lost missingness);
  introduced missingness and +/-inf were already refused (AUD160-003).
- Date/time coding (`TimeCoding._encode_datetime`): numbers and durations refused (not dates); periods use their start
  time; aware dates need an aware origin and naive dates a naive origin (refused otherwise, never assumed); value =
  (t − origin) in seconds / unit length (elapsed absolute time, so a DST day is 23 or 25 hours); the output must be
  finite for every observed date and missing exactly where the input is missing. Text dates keep the existing route.
- Wide-to-long: a declared `time_coding` (dict or TimeCoding) is now **binding**: the declared time values are encoded
  under it before a dataset is returned (`['0','bad','1']`, `['0','Inf']` → d03.reshape.invalid_spec; `[0,2,7]` with an
  occasion index → d03.time.equidistant_substitution; `[0,2,7]` numeric accepted). Stored values are unchanged (as
  declared) and the coding is still recorded in the provenance; without a coding the values stay uncoded labels (the
  Mixed-page Restructure dialog creates uncoded specs — unchanged behaviour).
- G5-04: `equally_spaced(gaps)` is the one spacing tolerance (atol 1e-12 × max(1, |first gap|), rtol 0) used by the
  occasion index and the inspector's irregular-gap count; raw gaps are still reported. [0,0.1,0.2,0.3] regular,
  [0,0.1,0.2,0.4] irregular. No deferral proposed.
- Input data and missing masks are never modified (tests compare deep copies before / after).

Behaviour change to disclose: long → wide and the inspector on a complete date column under the default numeric coding
were accepted in v1.6.1 (ordering by ticks, so the wide columns were in the right order, but gaps were in ticks) and are
now refused with the pointer to Date / time coding.

## 4. Downstream consumers — actual impact vs theoretical exposure

| Consumer | Path | v1.6.1 impact |
|---|---|---|
| Longitudinal inspector (Mixed & Longitudinal Models > Inspect) | `structure_checks.inspect` → `TimeCoding.encode` | **Actual**: false eligibility, sentinel gap and tick units for date columns under numeric coding; occasion index ranked a missing date (API only, the dialog has no occasion option) |
| Long → wide (same dialog) | `long_to_wide` | Missing date refused by the separate missing-time pre-check (no false row); complete dates under numeric coding: correct order, tick-valued order keys, ISO labels — no wrong data, now refused for clarity |
| Wide → long (API; GUI creates uncoded specs) | `wide_to_long` | Coding recorded as provenance only: the 5 audit probes were accepted (API observations, no GUI failure) |
| Growth / residual structure models | `analysis/long_struct._numeric_time` | None: refuses any non-NUMERIC storage (DATETIME columns never reach the model) |
| Mixed / longitudinal model pages, model editor, discovery, screening, EDA selectors | `Storage.DATETIME` excluded in the variable lists | None |
| Longitudinal pre-flight AR(1) gap note | `analysis/longitudinal_preflight.py:277` `pd.to_numeric(d[time])` | Theoretical only: the time selector excludes DATETIME; an API call with a date column would compute an advisory note on ticks. Not changed (no fitted-model effect; outside the corrective scope) — recorded as a P4 observation |

No fitted-model error was established by the audit or here.

## 5. Evidence (developer side, not qualification)

| Item | Result | Path (`E:\sx_v162_work\ev\`) |
|---|---|---|
| Auditor check.py / gui.py, v1.6.1 src | AUD161-001 reproduced (identical to dates311.log / gui.log) | `aud161_001/before_*.log` |
| Same, candidate src | numeric / occasion refused with the pointer; date/time control unchanged | `aud161_001/after_*.log` |
| Auditor probes.py (167 cases) | v1.6.1: 106 STRUCTURE_MATCH + 55 MATCH + **6 DIFFERENCE** (5 wide-to-long + decimal); candidate: **107 + 60, 0 DIFFERENCE** | `probes_before.*`, `probes_after.*` |
| keyed.py, reproduce*.py, oracles.py, stress.py, control.py (PF106) | all as the audit; keyed 167/167 match; PF106 control 3/3; stress 3 × 100 000 rows → 10 000 eligible | `*_after.log` |
| tests/test_v162_aud161.py | v1.6.1 src: **16 failed, 2 passed** (the two passing tests are the positive / numeric controls); candidate 18 passed | `redgreen_before.log` |
| Kit case X162 from source | 7 / 7 PASS | `E:\sx_v162_work\ev\redgreen\` (kit workstream) |
| Longitudinal pre-flight / infra GUI + hooks / long refusals + GUI / X161 kit cases incl. red controls / v1.2 longitudinal | 73 passed | `dev_b1.log` |
| Affected inherited suites (d03, v161 aud160 / kit / fq161, mixed, v136) | 159 passed, 1 failed: `test_v161_kit_fq161::test_F161_stage_rules_new_and_inherited_unchanged` — pre-existing on main (test_v161_pf0191.py added after the v1.6.1 build without a runner stage), FREEZE162-01, fixed in FQ162 | — |
