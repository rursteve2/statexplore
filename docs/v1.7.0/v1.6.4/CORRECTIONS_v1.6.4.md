# Internal v1.6.4 corrections: AUD163-001 and AUD163-002

Internal correction level only (never released separately). Base: v1.6.3 build 45b4b87 (published, unchanged).
Branch `v164/fix` from 2f3a4ec9 (= 45b4b87 + records / README; `src` identical to 45b4b87).

- Corrective commit: **ce425e22** "AUD163-001/002: validate UTC offset fields before parsing; keep distinct fall-back
  instants in object dates" (application code + permanent tests, one commit).
- Review round 1 corrective commit: **eb0a2603** (R164-01..09, see `docs/v1.7.0/WS_FIX_NOTES.md`, "Review round 1").
- Docs commit: this file, `time_audit_matrix_v1.6.4.csv`, `docs/v1.7.0/WS_FIX_NOTES.md`.

```
 src/statexplore/core/structure.py |  64 +++++-
 tests/test_v164_aud163.py         | 429 ++++++++++++++++++++++++++++++++++++++
 2 files changed, 488 insertions(+), 5 deletions(-)
```

No other application file changed. No inherited test was edited. `worker.R` untouched.

## Evidence (`evidence/fix/`)

`evidence/` is the private evidence root of the v1.7.0 work (kept outside the repository; not published). Every
evidence path in these v1.6.4 records is relative to it: `evidence/fix/` (AUD163 fixes), `evidence/fix_r1/` (review
round 1), `evidence/run/` (runner).

| File | Content |
|---|---|
| `env.txt` | Python 3.11.1 (64-bit, MSC v.1934), pandas 3.1.1, numpy 2.4.6, tzdata 2026.6, pyarrow 26.0.1, openpyxl 3.1.5, pyreadstat 1.3.8, PySide6 6.12.0, pytest 9.2.0, pytest-qt 4.5.0; Windows 10.0.19045.6456 (AMD64); zoneinfo TZPATH empty, so America/New_York comes from the tzdata package |
| `red.txt` | `tests/test_v164_aud163.py` copied as `tests/test_zz_fix164_red.py` into the read-only v1.6.3 build tree (45b4b87), run with `t_base.bat`, then deleted (base tree left clean): **32 failed, 20 passed** |
| `green.txt` | HEAD ce425e22: new tests + all inherited time regressions **222 passed**; runner-isolation test **1 passed**; per-test `-vv` listing of the new file **52 passed**; neighbouring suites (pre-commit on identical bytes) **113 passed** |
| `neighbour_regression.txt` | test_b3_d03, test_v162_kit_cases, test_v163_records, test_mixed, test_v136: 113 passed |
| `probes_before.txt` / `probes_after.txt` | the supplied probes (in/hist163/out: offsets, excel, boundaries, extra, fixed, gui, million) run unchanged with PYTHONPATH = the `src` folder of the 45b4b87 tree and of the v164/fix worktree (`run_probes.py`) |

The 20 tests that pass on 45b4b87 are deliberate controls that must hold on both builds: the 15 valid-offset cases
(minute 59, hour boundaries), Z / fractional seconds, the plain-Python fold oracle, the tz-aware pandas / explicit
offset-text controls, naive civil time and the production-route documentation test. All 32 defect assertions fail on
45b4b87. One nuance: `+24:00`, `-24:00`, `+2400`, `-2400`, `+99:00`, `+9900` and `+24:60` were already refused on 45b4b87
(pandas raised, reported as "not a valid calendar date"). Those 7 red cases fail on the message, not on acceptance: the
new refusal names the offset and the field ("hours must be 00-23").

## Before / after (supplied probes)

| Probe | 45b4b87 (before) | ce425e22 (after) |
|---|---|---|
| offsets.py `+01:60` value / origin | -7200 / 7200 (read as +02:00) | d03.reshape.invalid_spec / d03.reshape.invalid_spec |
| offsets.py `+00:99` | -5940 / 5940 (read as +01:39) | refused / refused |
| offsets.py `-0060`, `+0160` | 3600 / -3600, -7200 / 7200 | refused / refused |
| offsets.py `+01:59`, `+02:00`, `Z` | -7140, -7200, 0 | unchanged |
| offsets.py `+24:00` | refused | refused (now names the hour field) |
| excel.py workbook 05:30Z / 08:30+01:60 | 2 visits, gap 3600, eligible 1 | `Refused: ... invalid UTC offset '+01:60' ... minutes must be 00-59 ... [d03.reshape.invalid_spec]` |
| excel.py `+00:99` | gap 4860, eligible 1 | refused |
| excel.py `+02:00` control, `-04:00` / `-05:00` text | gap 3600, eligible 1 | unchanged |
| boundaries.py objects (fold 0, fold 1) | [0, 0], no gap, eligible 0, 1 duplicate | [0, 3600], gap 3600, eligible 1, 0 duplicates |
| boundaries.py reverse order | [3600, 3600], eligible 0, 1 duplicate | [3600, 0], gap 3600, eligible 1, 0 duplicates |
| boundaries.py native tz-aware, offset text, 1 ns..1 ms precision | correct | unchanged |
| boundaries.py text `+01:60` / `+00:99` | gaps 3600 / 4860 | refused |
| extra.py, fixed.py, gui.py | (as before) | identical output |
| million.py (1,000,000 rows x 5) | eligible 100,000 each run, 10.3-12.4 s | identical results, 10.2-11.5 s |

## AUD163-001: what changed

`_FIXED_DATETIME` now captures the offset (`(?P<offset>Z|[+-]\d{2}:?\d{2})`) and `_offset_problem` checks it **before**
pandas sees the text: hours 00-23 (the range a UTC offset can represent; Python / pandas refuse 24 and above), minutes
00-59, both signs, compact `+HHMM` and colon `+HH:MM`. `Z` is UTC. The time-of-day fields were already range-checked by
pandas (hour 24, minute 60 and second 60 raise; probed) so they needed no change. One check serves observations
(`_encode_datetime`, all callers: inspector, long -> wide, wide -> long declared values and stored read-back) and origins
(`TimeCoding.validate`, which now gives the offset reason instead of the generic "not a fixed, complete ISO date").

Refusal (typed `d03.reshape.invalid_spec`), e.g. for the review workbook:
`t: a time value is text with an invalid UTC offset '+01:60' ('2025-11-02T08:30:00+01:60'; minutes must be 00-59); a UTC
offset is Z or a sign with hours 00-23 and minutes 00-59, as +HH:MM or +HHMM (e.g. +02:00, -0530) (1 row(s)); ...`

Covered routes: CSV import, XLSX import (real openpyxl workbook with text cells), inspector API and GUI dialog
(offscreen; refused before the confirmation question, no dataset created), long -> wide, wide -> long (declared value and
origin), project save / reopen (source text byte-identical, still refused), replay of recorded provenance labels (valid
+02:00 replays identically; a label with +01:60 as an earlier build could have recorded it is refused, never re-read as
+02:00). Source immutability: workbook / CSV SHA-256 and imported frames compared before and after every refusal.

Supported range chosen: hours 00-23. Real-world offsets lie between -12:00 and +14:00; narrowing to that range would be a
further convention change and is left as owner question OWN-164-01. `-00:00` stays accepted as UTC (pandas behaviour,
unchanged).

## AUD163-002: what changed

Root cause confirmed: the per-value cache key `(type(v), v)` merged two plain `datetime` objects that share one tzinfo
and differ only in `fold`, because Python equality and hashing ignore `fold` within one zone (`F0 == F1` and equal hashes,
asserted in `test_AUD163_002_plain_python_oracle`). `pd.Timestamp` itself honours `fold`; only the cache collapsed.

Fix: `_instant_key` keys a plain aware `datetime` by (wall time with microseconds, `utcoffset()` - which honours fold -,
the tzinfo object); every other value keeps the type-qualified value key (text, date objects, naive datetimes, pandas
Timestamps, which already compare as instants with nanoseconds). `_fixed_timestamp` converts a plain aware datetime with
Python's own `astimezone(UTC)`, so the instant and the key always agree. Naive values are never given a zone (naive
fold 0 / fold 1 stay one civil time).

Review round 1 (R164-02, R164-03, R164-08, R164-09): ce425e22 also refused an aware wall time that does not exist in its
zone (spring-forward gap) through a round trip back into the zone. That refusal was outside the brief, applied to object
storage only (native tz-aware storage, `pd.Timestamp` objects and a save / reopen of the refused dataset all accepted the
same value) and the round trip raised a raw `ValueError` for a tzinfo whose `dst()` is `None`. It is reverted: a
spring-gap value keeps the 45b4b87 result (Python's instant: pre-transition offset for fold 0, post-transition offset
for fold 1; also as an origin), a `dst() = None` tzinfo encodes as on 45b4b87 (`[0, 3600]`), `pd.NaT` is again "a
missing date" in `_fixed_timestamp`, and an aware value whose instant Python cannot express in UTC
(year 1 / 9999 at the range end) keeps the 45b4b87 pandas value instead of the "outside the representable range" refusal. The refusal is proposed to the owner as OWN-164-02.

Later steps audited: `inspect` groups on the encoded times (`analysis/structure_checks.py:136-180`), `long_to_wide`
orders and places cells by encoded time and labels with `str(v)` (which includes the fold-aware offset), `wide_to_long`
broadcasts aware declared values into tz-aware storage before sorting (sorted as instants) and stores text with the
offset; content identity and lineage hash `isoformat()` / `str()` (offset included). No further merge point was found;
each is exercised by the new tests (both orders, duplicates of each fold, three persons with a filter excluding one fold,
same instant via fixed -05:00 / UTC / pandas Timestamp, microsecond difference, long -> wide both orders with
restore_long, wide -> long declared folds, save / reopen).

## AUD163-002 route exposure (API vs production)

Production routes that build a dataset, at ce425e22 (line numbers of `src/statexplore`):

| Route | How the time column is stored | Can it supply object-dtype aware datetimes? |
|---|---|---|
| CSV import | `pd.read_csv(..., dtype=str)` `core/importers.py:109`, then `_normalise_frame` | No: text. Offsets in text are parsed under the coding (AUD163-001 applies). |
| XLSX import | `pd.read_excel(engine="openpyxl")` `core/importers.py:135`; Excel date cells have no zone, so pandas gives naive `datetime64`; any other object column is stringified in `_normalise_frame` `core/importers.py:218-221` | No: naive datetime64 or text (asserted in the route test). |
| SAV import | `pyreadstat.read_sav` `core/importers.py:151-157`; DATETIME -> naive datetime64, DATE -> ISO text via `_normalise_frame` | No (asserted for DATETIME). |
| R console import | `pd.read_csv(..., dtype=str)` `core/console_import.py:55`; columns become numbers or `string` | No. |
| Project reopen / autosave recovery | parquet `core/project.py:349`; pyarrow writes aware objects as a timestamp with zone and reads them back as tz-aware `datetime64` | No: typed tz-aware storage, which was always correct (asserted: reopen gives datetime64 with tz and the same times). |
| Wide -> long dialog | `gui/pages/mixed.py:102-110` passes floats or text, never a time coding or datetime objects | No. |
| Derived variables | `core/derive.py` produces no datetime values | No. |

Conclusion: **no production (GUI / import / reopen) route supplies object-dtype time-zone-aware datetimes**; AUD163-002 is
reachable only through the Python API (a `Dataset` built directly from Python `datetime` objects with a `ZoneInfo`, or
`wide_to_long` called with such declared values and an explicit coding - the latter was refused on 45b4b87 as "the same
time"). This confirms the review's "demonstrated at the source/API layer; no ordinary Excel import failure". Proposed
severity: P3 for the shipped exposure, P2 only if the owner counts the public API as a supported route (same rule as
AUD162-002, OWN-TIME-04). Fixed either way. AUD163-001 is GUI-reachable (inspector on an imported workbook / CSV, the
review's reproduction); P2 as proposed. Neither finding affects a fitted model: the model pages take numeric time only
(TIME-12 limit, unchanged).

## Time audit repeat (14 areas)

`time_audit_matrix_v1.6.4.csv` (columns of in/Time_Audit_Matrix.csv; Build = eb0a2603, the final corrective commit). Every v1.6.3 matrix test plus
the new AUD163 tests passes on eb0a2603 (`evidence/fix_r1/green_aud163.txt`; first run on ce425e22, `evidence/fix/green.txt`); statuses: 9 PASS, 5 PASS_WITH_LIMITS (TIME-02, -03, -06, -12, -14: the
v1.6.3 limits and owner questions OWN-TIME-01..03 are unchanged and still open). Original regressions repeated:
blank Excel date (test_v162_aud161 `test_AUD161_001_blank_excel_date_is_no_second_visit`), relative dates
(test_v163_aud162 AUD162-001 cases, TIME-01 / TIME-05), mixed / numeric schedules (AUD162-002 cases, TIME-09),
date-derived duration tests (test_v162_aud161 `test_AUD161_001_durations_and_numbers_are_not_dates` and the AUD161 date / duration cases), irregular schedules (test_v161_aud160), d03 infrastructure
(test_v160_infra_d03), FREEZE162-05 runner isolation (`test_F163_runner_assembly_isolated_from_preloaded_runner_modules`).
Unsupported combinations refuse with typed refusals (invalid offsets, mixed aware / naive, aware / naive origin
mismatch, numbers / durations / relative text under date coding). Source immutability (frame
snapshots, file hashes), missingness (missing time rows, missing visits, absent cells), ordering (both row orders,
declared order) and the analysis sample (eligible persons and distinct visits per outcome; filtered rows reported) are
asserted in the listed tests. TIME-11 / TIME-12 include the fresh-Rscript fit and independent oracle (ran, passed).

## Owner questions

- OWN-164-01: keep the offset hour range 00-23 (representable) or narrow to real-world -12:00..+14:00?
- OWN-164-02 (proposal, not implemented): should an aware wall time that does not exist in its time zone (spring-forward
  gap, e.g. New York 2025-03-09 02:30) be refused instead of read with Python's instant? Current behaviour (v1.6.3 and
  v1.6.4 alike): accepted, fold 0 with the pre-transition and fold 1 with the post-transition offset. Disclosure from the
  review (R164-02): a refusal limited to object storage would be inconsistent, because the same value is accepted in
  native tz-aware storage, as `pd.Timestamp` objects and after save / reopen (stored as a shifted tz-aware time), and
  `01:30 + 1 h` wall arithmetic produces such values. A consistent rule would have to cover every storage type. Also:
  ratify the AUD163-002 exposure conclusion (API-only; P3 shipped exposure or P2 if the API counts).
