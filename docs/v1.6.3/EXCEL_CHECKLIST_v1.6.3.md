# StatExplore 1.6.3 — real Excel checklist (owner-run, part C of the owner bundle)

Generated from `docs/v1.6.3/manual_acceptance_v1.6.3.md` by `docs/v1.6.3/make_registers.py`; do not edit this copy.

Synthetic data only. Use **Microsoft Excel (desktop)** on the owner computer and the **final v1.6.3 portable** (window
title `StatExplore 1.6.3`). Save every workbook, screenshot and note in the bundle folder `evidence\excel\` (create it
if needed). No redaction is needed: the workbooks hold only the values below. Any result other than the expected one
is a FAIL of that case on the frozen portable; record it exactly as shown, do not retry until it passes.

**Common steps for every case**

1. In Excel create a new workbook; type `pid`, `t`, `y` in A1:C1 and the case's rows from row 2. Save it as
   `<case>.xlsx` (for example `C1_blank_date.xlsx`) in `evidence\excel\`. Note the cell format Excel shows for column
   `t` (Home > Number format box: `Date` / `Custom` for a genuine date, `General` / `Text` for text).
2. Start StatExplore, **File > Import Dataset…** (Ctrl+I), choose the workbook in the native file dialog.
3. Open **Mixed & Longitudinal Models**, press **Inspect / long → wide…**. In the dialog set **Person key** `pid`,
   **Group** `(none)`, **Time variable** `t`, the **Time coding**, **Units** and **Origin** given for the case, leave
   **Duplicates** at `None: refuse duplicate (person, time) cells`, and tick `y` under **Value variables**.
4. Press **Inspect** and read the report pane. Press **Inspect** a **second time** (after a few seconds) and confirm the
   report text is **identical** both times. Take one screenshot of the dialog with the report.

The report lines quoted below are exact (they were produced by the same calls on the source tree of the candidate).
For a refusal, the pane starts with `Refused:` and ends with
`[d03.reshape.invalid_spec]. Supported alternative: declare the person key, the time key / mapping and the value columns`.

**C1 — AUD161-001, the original blank Excel date (regression)**

Rows: `1 | 2020-01-01 | 5` and `1 | (leave B3 empty) | 6`. Type B2 as a **genuine date** (Excel right-aligns it and shows
a date format, not text).

- C1a, **Time coding** `Numeric time (declare units)`, **Units** `days`, **Origin** empty. Expected: `Refused:` …
  `t: the time values are calendar dates / times (datetime64[us]); numeric coding would use their internal storage
  ticks as times. Choose the Date / time coding with explicit units (e.g. days) and an origin date (e.g. 2020-01-01)
  [d03.reshape.invalid_spec]`. Not expected (the v1.6.1 defect): `1` eligible person or a gap near 9.22 × 10^18.
- C1b, **Time coding** `Date / time (units and origin)`, **Units** `days`, **Origin** `2020-01-01`. Expected lines:
  `Rows with a missing time value (excluded from the visit checks below): 1`,
  `Duplicate (person, time) cells: 0 (ties with different values: 0)`,
  `Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible`; no gap is
  reported.

**C2 — AUD162-001, the text "now" twice**

Rows: `1 | now | 5` and `1 | now | 6` (type the three letters `now`; Excel keeps them as text, left-aligned).
**Time coding** `Date / time (units and origin)`, **Units** `seconds`, **Origin** `2020-01-01`. Expected, identical on
both presses: `Refused:` … `t: a time value is text that is not a fixed, complete date ('now'); write each date as a
fixed, complete ISO date such as 2020-01-31, optionally with a time (2020-01-31 14:30 or 2020-01-31T14:30:00+01:00) (2
row(s)); the Date / time coding reads only fixed, complete dates [d03.reshape.invalid_spec]`. Not expected (the v1.6.2
defect): two visits, `y 1` eligible, or a gap that changes between the two presses.

**C3 — the same fixed date twice (duplicate control)**

Rows: `1 | 2020-01-01 | 5` and `1 | 2020-01-01 | 6`, both typed as genuine dates. **Time coding** `Date / time (units
and origin)`, **Units** `seconds`, **Origin** `2020-01-01`. Expected lines, identical on both presses:
`Duplicate (person, time) cells: 1 (ties with different values: 1)`,
`Duplicate cells with conflicting observed values (each still counts as one visit; not resolved): y 1 cell(s) in 1 person(s)`,
`Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible`.
Optional variant: type both cells as text (`'2020-01-01` with a leading apostrophe): the same lines are expected.

**C4 — two distinct dates (positive control)**

Rows: `1 | 2020-01-01 | 5` and `1 | 2020-01-03 | 6`, both genuine dates. **Time coding** `Date / time (units and
origin)`, **Units** `days`, **Origin** `2020-01-01`. Expected lines, identical on both presses:
`Duplicate (person, time) cells: 0 (ties with different values: 0)`,
`Singletons (one row): 0; persons with irregular gaps: 0 (gaps between distinct times 2 to 2)`,
`Persons with >= 2 distinct observed visits (repeated-measures eligible): y 1`.

**C5 — clock-dependent origins "now" and "today"**

Use the C4 workbook. **Time coding** `Date / time (units and origin)`, **Units** `days`.
- C5a, **Origin** `now`. Expected: `Refused:` … `datetime origin 'now' is not a fixed, complete ISO date / time; write
  each date as a fixed, complete ISO date such as 2020-01-31, optionally with a time (2020-01-31 14:30 or
  2020-01-31T14:30:00+01:00) [d03.reshape.invalid_spec]`.
- C5b, **Origin** `today`. Expected: the same text with `'today'`.
- Then set **Origin** back to `2020-01-01` and press **Inspect**: the C4 report must appear unchanged (a refusal leaves
  nothing behind).

**Record for each case** (in `evidence\excel\EXCEL_RESULTS.txt`): case id, PASS / FAIL, the window title, the cell
format of column `t`, whether both presses gave identical text, and the screenshot file name. No crash and no error
dialog may appear in any case.
