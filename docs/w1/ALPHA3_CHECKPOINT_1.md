# Alpha.3 (W1, Milestones A + B) — development checkpoint 1

**This is not the Alpha.3 delivery.** It is an interim status report of the authorized W1 work on branch `dev/alpha3`
(pushed to GitHub; nothing merged into `main`, no release, no version number claimed). Alpha.3 may be delivered for
external review only when all ten W1 groups are complete and internally qualified (owner authorization 2026-11-30,
§5–§6); several groups are not complete yet (section 3). Detailed evidence: [ALPHA3_LEDGER.md](ALPHA3_LEDGER.md).

## 1. Mandatory corrections W0-D12, W0-D13, W0-D14

| Defect | Root cause | Correction | Red on alpha.2 | Independent verification |
|---|---|---|---|---|
| W0-D12 one-column data, missing values | a one-column CSV cannot tell an empty field from an empty line | a one-column file with an empty field carries a row-number column; R drops it on reading; unaffected files byte-identical; R Console import fixed too (AUD-A3-04) | 7 tests red | ALPHA3-AUD1 GO-with-fixes → corrected; ALPHA3-AUD2 confirmed closed |
| W0-D13 non-finite / non-numeric options | `float()` coercion in validation | finite real numbers only (bool, text, NaN, ±inf, overflow refused before R) | 11 cases reached R | ALPHA3-AUD1 **GO** |
| W0-D14 extreme d / g intervals | effectsize inverts `qt(ncp)` with optim (approximate above ncp ≈ 37.6) | exact noncentral-t inversion (the W0-Q01 method) for one-sample, Student and Welch d / g, effectsize's conventions kept; edge cases (group of one, huge t, df ≤ 1) handled | 8 cases red | ALPHA3-AUD1 GO-with-fixes; oracle agreement ≤ 6.7e-12; ATA-001 still passes |

All three have permanent regression tests (`tests/test_alpha3_d12_d14.py`, `tests/test_alpha3_audit1.py`,
`tests/test_alpha3_audit2_3.py`).

## 2. Accepted adapter integrated

Adapter 0.3.3 / ATA-CONTRACT-1.3 is on the branch unchanged. Candidate-source pilot on the Alpha.3 source (A1
statistical + A3 Qt pages, real R): all 8 cases CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS. One regression the
pilot caught (a new table broke ATA-003's frozen inventory) was corrected before it was counted. Re-run on `aec482a` (after all audit corrections): 8 / 8 CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS.

## 3. W1 group status

| Group | Status |
|---|---|
| W1.01 registry / typed records | implemented; audit-1 findings corrected; typed adapters exist for C01–C04 only |
| W1.02 existing methods | C01–C04 typed; C05, C06, C09, C10, C12, C15–C17 enhanced and tested; C07 (Type I / II), C08, C11, C40–C42 checks and typed records open |
| W1.03 categorical / rank / margins | C18–C22, C25–C26, C28–C39 implemented and verified against PF002 / PF005 / PF011 / PF012 / PF022 / PF023 / PF027 / PF037; audited (AUD3) and corrected |
| W1.04 robust / bootstrap | C13 (PF010, audited GO) and C14 (PF017, audited, corrected) implemented |
| W1.05 GLMs | C43–C46 implemented (PF009 every key); audit NO-GO on the IRLS control → corrected |
| W1.06 effect library | partial (d / g / d_z, one-way eta² / omega², rank effects); typed library not built |
| W1.07 Research Design | B-02 workspace implemented (PF007, PF015, R cross-checks); B-01 assumption assessment not started |
| W1.08 compare / missing / teaching / code / plots | B-04 sample flow, B-06 highlighting / .R export done; B-03, B-05, B-06 views, B-07 not started |
| W1.09 persistence / interface | B-08 validated saves, backups, autosave recovery; B-09 search done; favorites / recents / drafts open |
| W1.10 combined qualification | not started (no adapter expansion, kit, performance or stress qualification yet) |

## 4. Independent audits (implementation and audit kept separate; fresh-context auditors on pinned checkouts)

| Audit | Scope | Outcome |
|---|---|---|
| ALPHA3-AUD1 | D12–D14 + audit-1 corrections | D13 GO; others GO-with-fixes (4 P2, 6 P3) → corrected |
| ALPHA3-AUD2 | corrective re-audit, C13 / C14, C43–C46 | corrections GO-with-fixes; C13 GO; GLMs NO-GO (P1 control) → corrected (1 P1, 4 P2, 7 P3) |
| ALPHA3-AUD3 | W1.03 | GO / GO-with-fixes (2 P2, 6 P3) → corrected |
| ALPHA3-AUD4A | corrective re-audit of AUD2 / AUD3 | GO-with-fixes: 16 / 20 closed; new 3 P2 (zero-cell false refusal, NB2 boundary at large means, ordinal grouping variable) + 7 P3 → corrected |
| ALPHA3-AUD4B | first audit of W1.07, W1.09, W1.02 enhancements, B-04 / B-06 / B-09 | design / W1.02 / B items GO-with-fixes; **persistence NO-GO** (4 P2: unencoded paths, migration backup after recovery, cross-session recovery keys, pruning on failed saves) → corrected with 8 further P2 / P3 items |
| ALPHA3-AUD5 | corrective re-audit of AUD4A / AUD4B | GO-with-fixes (persistence NO-GO → GO-with-fixes; 26 / 33 closed); 2 P2 (infinite estimates beyond zero sums, partial backup copies) + 6 P3 → corrected |
| ALPHA3-AUD6 | corrective re-audit of AUD5 | GO-with-fixes; 13 / 14 closed; exact LP check confirmed on 960 random designs; 1 P2 (non-atomic migration backup, pre-existing) + 7 P3 → corrected |
| ALPHA3-AUD7 | corrective re-audit of AUD6 | NO-GO on one P1 introduced by the AUD6-02 correction (stale LP verdict cache) → cache removed; 3 P3 corrected |
| ALPHA3-AUD8 | corrective re-audit of AUD7 | GO-with-fixes: AUD7-01 P1 closed (15 / 15 edit sequences, real R); 4 P3 → corrected (ledger 4q) |

## 5. Build

A development portable + Setup built from a pinned clean checkout (`aec482a`) passes `StatExplore.exe --selftest
--full`, including the new analyses and the Research Design engine. It is not a candidate and was not published.

## 6. Owner decisions / notes

- No owner decision is needed to continue W1. The P3 items still open are recorded in the ledger; none is proposed as
  a waiver.
- New dependency note: the Research Design engine uses SciPy (already a declared dependency; now in the frozen build,
  48 MB).

## 7. Cumulative regression and remaining verification

Full suite on the pinned clean checkout `aec482a` (59 test files, 7 groups; logs `E:\sx_a3_work\logs\full_aec482a_*`):
**1 430 passed, 241 skipped, 1 failed**. g0 `test_alpha3_audit2_3` 43 passed (omitted from the generated run list and
run separately on the same checkout — lesson recorded), g1 398 passed / 6 skipped, g2 108, g3 166, g4 547 passed / 234
skipped / 1 failed, g5 163, g6 46 passed / 1 skipped. The 241 skips are the documented historical set (pandas-2-only,
declared no-op controls, screenshot capture) plus 6 design skips of the W1 tests. The one failure is a **timeout**, not
an assertion: `test_v140a1::test_review_bootstrap_on_100k_rows_keeps_row_100000` (a 100 000-row bootstrap replayed in a
fresh Rscript) exceeded its 1 800 s limit while an audit, a frozen build and the adapter pilot ran on the same machine;
re-run alone on the same pinned checkout it **passed in 1 608 s** (`E:\sx_a3_work\logs\rerun_v140a1_100k_aec482a.txt`). The work it times (a pure-R replay script) is not touched by Alpha.3, but the margin to its 1 800 s limit is thin on this machine — a performance observation for the A4 qualification. The AUD6 corrections after `aec482a` (`767b77e`) were verified by
their own red / green tests and the affected suites (98 + 224 + 165 passed), not by another full run.

Not done in this checkpoint (required before Alpha.3 can be offered for external review): the remaining W1 groups listed
in section 3, the Application Testing Adapter expansion to the new methods (contract revision + independent audit), the
self-contained Windows testing launcher / kit, performance (A4), stress and recovery qualification, physical display
scaling, and a final cumulative audit of the whole change.
