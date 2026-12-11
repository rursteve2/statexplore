# StatExplore 1.4.0: release notes (stable, portable-only, Windows x64)

> Links are relative to `docs/v1.4.0/`.

**Qualification status.** These notes record the final qualification of the exact build below: Q1 (comprehensive) and
Q2 (complementary) on the exact bytes, the matched performance qualification, the frozen acceptance kit, the configured
ATA run and the owner's dispositions of 2026-12-11. The outcome, every deviation and every residual are in §10 and §12a.
Publication is decided by the owner's conditional authorization of 2026-12-11 (§10); the exact qualified portable is
published unchanged (no rebuild, no repack, no metadata change) and its public SHA-256 is verified against §1.1.

- **Input:** the owner's *v1.4.0 Final Release Correction Directive* (Priority 45C final, 2026-12-10), which keeps every
  requirement of the *Beta.2 Consolidated Correction Directive FINAL Rev1*, the 45A Rev3 record, Rev4 and the gates
  G0–G6 / ATA-G0–G6; the owner's dispositions and the *Final Qualification and Publication Authorization* (2026-12-11).
  Beta.3 (0eaad5b) is superseded; no further public beta is made.
- **Version metadata set before freeze.** The executable reports **`1.4.0`** (`__version__ = "1.4.0"`, window title
  `StatExplore 1.4.0`) and `_build.json` has `"candidate": null`.
- **Corrections** are listed with their red evidence (the identical new tests run against the exact beta.3 tree
  `E:\sx_b3_fin`, 0eaad5b, read-only) and their qualification evidence (§12a).

## 1. Candidate identity

| Item | Value |
|---|---|
| Build commit | `fa919a94bafc7aa37c3c7252acad6bf2034ccdd9` (branch `dev/final140`) |
| Ancestry | 0eaad5b (beta.3) → fe5f5a8 (first final build) → 5c08d39 (F140-OD-02) → 3c463cc (independent audit fixes) → fa919a9 (Q1 fixes F140-QUAL-02 / -03). Each earlier build is superseded; see §10 |
| Change fe5f5a8 → fa919a9 | application source: OD-02 correction notice and alias legend, FAUD-01..04 / -12 (`src/statexplore`: interpret.py, discovery/validate.py, gui/result_view.py, gui/widgets/validation_panel.py, gui/pages/studio.py, export/exporters.py, acceptance/cases_a7.py); packaging: `packaging/build.py` no longer copies the regenerated R lock into the checkout; `r/packages.lock.json` is the historical baseline the ATA controller pins (812edbf6…); tests, registers and documents. `src/statexplore/r/worker.R` unchanged (ATA pin `WORKER_R_PIN`) |
| Later commits | documentation only (registers, evidence imports, release documents): `git diff fa919a9..HEAD -- src` is empty; the source suite of record ran at a later documentation commit whose `src/statexplore` digest equals the build's (§12a) |
| `_build.json` | `"version": "1.4.0"`, `"candidate": null`, `"commit": "fa919a94…"`, `"clean": true`, `"dirty_paths": []`, `"src_digest": "b13932661f2f5f5bcf27ad5bb736d48171ea614583088ed3d0a52219a34ab34e"` (161 files), Python 3.11.1; member SHA-256 `63ed5e6067e25b68eef382d4a074e07c84d787169ca27ab416a67d7dc2a76ec0` |
| Runtime | R 4.6.2 (bundled; runtime inventory 8,844 files, 157 packages, pin `622b2490…` unchanged), PySide6 6.12.0, pandas 3.1.1, numpy 2.4.6, scipy 1.17.1, PyInstaller 6.22.3 (the full list is in `_build.json`) |
| Acceptance kit contract | `SX-ACC-1.4.0-1`: 345 mandatory checks and 12 measurements = `SX-ACC-1.4.0b3-1` unchanged (330) + new case F1 (15) |
| `StatExplore.exe` SHA-256 | `0c9fb66ae2f1d695377a13b74d6cc5ec3af0a94d89cb2703ae55ee29f26f8299` |
| Provenance | `tools/sx_provenance.py`: source archive digest = build digest (161 files), archive commit = build commit: OVERALL PASS |

### 1.1 Artifact hashes (copied from `final_evidence/SHA256SUMS.txt`)

> Verify every file against `SHA256SUMS.txt` itself; the table is a copy for reading.

| Asset | SHA-256 |
|---|---|
| `StatExplore-1.4.0-portable.zip` (the qualified artifact; the only published download) | `1d997e3ead6de2cf15abac692f68740e858b806912b4c5da93de550e04e43766` |
| `statexplore-1.4.0-source.zip` (source of the build commit, `git archive` fa919a9) | `220f07021c057c9d421db5f212f0347b90c805eea1a042e6fd570ce070df7463` |
| `StatExplore-1.4.0-Acceptance-Kit.zip` (`SX-ACC-1.4.0-1`) | `6d118e1a2ea1f9fe914450b53cb30f8dea3669866e57108025b79e9e328bbaad` |
| `StatExplore-1.4.0-ATA-Pilot-Kit.zip` (adapter 0.9.0, controller digest `bba787b8…`) | `789ee55c5e39d8fae68a230276c32964433d0e993c92323f0aad32e92dce4741` |
| `StatExplore-1.4.0-Evidence.zip` (consolidated qualification evidence, sanitized) | in `SHA256SUMS.txt` of the release (the archive contains these notes, so its hash cannot appear in them) |
| `SHA256SUMS.txt` | the file itself |

The installer built alongside (`StatExplore-1.4.0-Setup.exe`) is kept privately and is not a 1.4.0 distribution (45A-07,
portable-only).

## 2. Summary of the findings

| Directive item | ID | Severity | Status | Change in one line | Evidence |
|---|---|---|---|---|---|
| §2 | **B3-MAN-01** | P2 (kept) | fixed pending verification | Every analysis / Teaching request runs in an isolated R environment; a stale Johnson–Neyman interval can no longer reach another model's report (§3). | `tests/test_f140_iso.py` (10), `tests/test_f140_iso_gui.py` (1); 9 red on beta.3; kit `F1.man01.*` (3) |
| §2 | **B3-MAN-02** | P2 (kept) | fixed pending verification | Interpretation reads the model's term structure, not a `:` in a label; spline / transformed basis coefficients are not called per-unit effects (§4). | `tests/test_f140_interp.py` (19); 9 + 7 + 1 red on beta.3; kit `F1.man02.spline_narrative` |
| §2 | **B3-MAN-03** | P2 (kept) | fixed pending verification | A refused prediction grid states its ID and reason at result level, also without any panel (§5). | `tests/test_f140_studio.py` (5; 5 red on beta.3); kit `F1.man03.*` (3) |
| §2 | **B3-MAN-04** | P2 (kept) | fixed pending verification | Canonical coefficient identity with separate display labels in records, exports and replay; historical exports version-aware (§6). | `tests/test_f140_val.py` (25; 23 red on beta.3, 2 are the preserved-red bundle tests); kit `F1.man04.*` (5), `B1.replay.*` |
| §3 | F140-OBS-01 … 07 | P3 / P4 | see §7 | Endpoint warning, RRR prose, C23 Results line, Cramér's V wording, fixture rows, alias labels, Copy graph. | §7 |
| Same class | F140-CLS-01 … 04 | P3 / P4 | fixed pending verification | Teaching interaction table with `:` levels, RM ANOVA / mixed term split, hidden Studio status line, R state leaks in replay scripts. | §8 |
| §6 audit | F140-AUD-* | no P0–P2 | 4 fixed, 3 open P4, 1 owner decision | Independent internal audit of 570d0fe (§9). | `tests/test_f140_audit.py` (4; 4 red on 570d0fe) |

Kit evidence: the frozen portable kit run of the build (`SX-ACC-1.4.0-1`) is **Overall PASS 345 / 345** (F1 15 / 15),
and case F1 run inside the exact beta.3 tree gives **12 FAIL / 3 PASS** (the 3 passes are by design: the fixture pin
check, the multinomial regression guard and an adverse tamper control that beta.3 also fails). Frozen selftest: OK.

## 3. B3-MAN-01: stale Johnson–Neyman interpretation across Teaching analyses

- **Root cause (reproduced).** `worker.R` evaluates every request in one persistent environment (`.sx_env`; only
  `sx_result` is removed). `teaching.build()` ended with `jn = if (exists("sx_jn")) sx_jn else NULL`, and `sx_jn` is
  created only for an eligible Gaussian continuous × continuous model. A later Teaching request without that block found
  the earlier `sx_jn`, and its sentence went into the interpretation and the raw `values.jn` payload (the JN *table* did
  not leak). Reproduced on the beta.3 code: b1_teach_a (JN −5.382 … 4.316), then b2_iso_a and b2_iso_c, both binary
  reports with the Gaussian interval. After one Gaussian request, `.sx_env` held 60 request objects.
- **Correction (reset at request start; 71d73aa).** `rbridge/worker.py` / `analysis/session.py`: loading data sends
  `RESET_ALL_R + read + MARK_READ_R` and `RESET_TO_READ_R + prepare + MARK_PREPARED_R` (records the baseline
  `.sx_keep`); `RWorker.run(..., isolate=True)` first sends a separate, non-recorded `RESET_R` (removes every object not
  in `.sx_keep`, closes graphics devices) and then the body exactly as beta.3 sent it, both under the worker lock (now
  an `RLock`). A request therefore never inherits an earlier request's objects, while its own state stays readable
  after it (the pinned ATA adapter's capture probe reads `sx_d` / `sx_fit`). The Teaching script initialises
  `sx_jn <- NULL`; `jn_ownership_problem()` fails a JN payload that does not belong to the model
  (`[teaching.jn.not_applicable]` / `[teaching.jn.inconsistent]`); `stale_jn_disclosure()` discloses, at read time, a
  stored record contaminated by beta.3 or earlier (screen, PDF, docx, xlsx). Stored records are never rewritten.
  `worker.R` is unchanged; the recorded / exported scripts and their SHA-256 are unchanged (housekeeping lines are only
  in what is sent).
- **Design history.** The first correction (f3630c0) evaluated each request inside `local({...})` and discarded its
  objects at the end. The configured ATA qualification run on that build was REJECTED: 21 cases failed with
  "object 'sx_d' not found" because the pinned adapter probe reads request state after the request. The redesign keeps
  the invariant that matters (the next request starts from the baseline) and restores post-request readability; the
  candidate was rebuilt at fe5f5a8. Lesson recorded in `tasks/lessons.md`.
- **Affected surfaces audited.** Optional values, warnings, inference, plots, tables, typed records, generated code and
  export payloads; persistent-session state for Teaching, analysis, Discovery, validation and visualization
  (leak-class inventory in `WS_ISO_NOTES.md`; codetools audit of persistent helpers).
- **Red / green.** Red on beta.3: `E:\sx_v140f_work\iso2\red\red_beta3_raw.txt`, 9 failed / 3 passed (the passes are the
  positive controls: cancel, self-isolated viz structure, probe-readable-after-request). Green: `tests/test_f140_iso.py` 11 passed,
  `tests/test_f140_iso_gui.py` 1 passed (real main window, two A→B→C cycles). Kit `F1.man01.jn_owner`, `.env_clean`,
  `.fresh_equal`: PASS frozen; FAIL on beta.3.
- **Independent numerical check.** Eligible JN bounds against a NumPy OLS + SciPy t-quantile oracle (rel 1e-9); the
  exported script run in a fresh `Rscript` equals the session payload (JN only for the eligible model).
- **Controls.** A→B project switch, same-project sequences, reverse order, repeated cycles, changed values and coding;
  injected R error and real cancel mid-request; save / open / export; historical beta.3 projects
  (`tests/fixtures/f140_iso/`) disclosed, never rewritten; a valid historical JN with its own table is never flagged.

## 4. B3-MAN-02: additive spline reported as an interaction

- **Root cause.** `analysis/interpret.py` (`brief`, `linear_summary`) said "The model contains interactions" when any
  coefficient label contained `:` — true for the namespace operator (`splines::ns(x, df = 2)1`), for factor levels such
  as `10:00` and for display names with `:`; `linear_summary` also called every coefficient a per-unit effect, including
  spline / polynomial basis columns.
- **Correction.** New `analysis/model_terms.py`: the term structure comes from R's own `terms()` of the stored fit (or the
  fitted term labels; last resort an R-aware splitter that ignores `::`, calls, quotes and backquotes). An interaction is
  a term with at least two variables. Basis / transformed columns are named as exceptions to the per-unit reading and
  their rows say "a basis / transformed-column coefficient, not an effect per unit of the predictor". The statistics are
  untouched.
- **Red / green.** Red on beta.3 (`E:\sx_v140f_work\interp\red\`): pure tests 9 failed / 2 passed (the immutability
  control and the fixture-row guard), R / GUI tests 7 failed / 0 passed, mixed term split 1 failed. Green:
  `tests/test_f140_interp.py` 19 passed. Kit `F1.man02.spline_narrative`: PASS frozen, FAIL on beta.3.
- **Numbers unchanged (independent check).** For 8 analyses (b1_d10 spline and poly lm, ill-scaled multinomial, C23
  chi-square, additive and two-way lm with clock-time levels, lme4 mixed, Teaching) every table, the stored prediction
  basis and the plot data are exactly equal under beta.3 and this candidate; only the interpretation differs. The spline
  coefficients equal a fresh native `lm(y ~ g + splines::ns(x, df = 2))` (rel 1e-12).
- **Families.** Every family that uses the shared interpretation (lm, robust, GLMs, ordinal, multinomial, mixed, GEE);
  genuine numeric / categorical and transformed interactions keep the interaction narrative.
- **Owner dispositions (§10).** The typed record's generic `coef.ols` estimand text on basis rows stays in v1.4.0 as an
  owner-approved residual P3 (F140-OD-01, corrected in v1.5). Stored historical interpretations such as `66ab5d97fbba`
  keep their wording, and a display-time correction notice is shown next to them (F140-OD-02, §4a).

## 4a. F140-OD-02: correction notice for historical interpretations and an alias legend

Owner decision of 2026-12-11: implement a display-time correction notice for historical incorrect interpretations and
an alias legend where applicable, and preserve the original stored records.

- **Interpretations.** `analysis/interpret.py::historical_interpretation_notice()` checks a stored interpretation
  against the result's own term structure (the fitted term labels of a mixed model, else R's `terms()` stored with
  the result, else the displayed coefficient labels). It flags the two wordings that B3-MAN-02 corrected:
  - "The model contains interactions" when the model has no interaction term;
  - "per unit of the predictor" without the basis exception when spline / polynomial / transformed coefficients are
    present.
  `stored_interpretation_notes()` returns this notice together with the B3-MAN-01 Johnson–Neyman disclosure. The
  notice is shown next to the interpretation on screen and in PDF, Excel and Word. A `:` in a level label read from
  labels counts as an interaction, so such a record is never flagged (no guess). Basis rows are recognised exactly as
  the corrected writer recognises them (only when the model's own term structure has a transformed term), so text
  written by the corrected code is never contradicted; a predictor whose display name looks like a call
  (`height(cm)`) is an ordinary column (audit finding FAUD-01, corrected; `tests/test_f140_faud.py`). A damaged
  record gets no notice, never an error (FAUD-03).
- **Validation labels.** `discovery/validate.py::historical_label_notes()` applies to a validation record of schema < 4
  (v1.3.6 to beta.3) whose tables show internal aliases (`v002`, `x:v0033`). It adds a notice and a legend built from
  the alias map recorded in that validation's own reproduction script (`sx_alias`), for example
  `v003 = g; v0033 = g, level 3`. A token that no recorded alias matches, or that several match, is listed as not
  resolvable. A record without a map says so. The notice is shown in the Validation panel and in the export
  `README.txt`. The legend names variables only: a shown name that continues after an alias (`v0033`) is that variable
  followed by one of its levels, and the level is not restated, because a level may contain `:` or spaces. When a
  recorded variable name itself has the alias form (DHS-style `v012`), the labels are ambiguous: the recorded map is
  listed and nothing is resolved (FAUD-02, corrected). A damaged record gets no note, never an error (FAUD-04).
- **Records are never modified.** Tables, numbers, graphs, the stored text and the saved project are unchanged.
- **Tests.** `tests/test_f140_od02.py` has 6 tests, all green. They use genuine beta.3 projects built by the exact
  beta.3 code (`tests/fixtures/f140_od02/`, `PROVENANCE.txt`) and the beta.3 validation project of B3-MAN-04:
  - An additive spline lm, an additive lm, an additive logistic model and an lme4 model with `:` level labels are
    flagged. A two-way lm and a plain additive lm are not.
  - The same analyses run by this version on the embedded data need no notice, and their coefficient tables equal the
    stored beta.3 tables.
  - The Validation panel and the export README show the legend.
  All 6 tests fail on the previous candidate fe5f5a8 (`E:\sx_v140f_work\od02\red\red_fe5f5a8_test_f140_od02.txt`).

## 5. B3-MAN-03: the PRED-NO-ROWS reason is visible

- **Root cause.** `StudioPage._fill_panels` wrote the refusal only into `grid_note` inside the grid box, which is shown
  only when the GRID panel is selected — and GRID is offered only when the prediction is eligible. The reason was written
  exactly when it could not be seen. It was also not cleared when no result was selected, and a refused basis-only result
  claimed its grid "is computed from the prediction basis".
- **Correction (`gui/pages/studio.py`).** A result-level label `pred_note` ("Prediction grid availability", selectable)
  says `Editable prediction grid not available for this result: <reason> [<ID>]` whenever `assess()` refuses, also when
  the result has no panel; it is cleared on every selection and project change. Request-time refusals bring the Preview
  tab forward (`_refusal`). Stored plots of refused results stay available. Limits unchanged: 20,000 stored analysed
  rows, 200,000 row predictions; no truncation, no refit, no new route.
- **Red / green.** Red on beta.3 `E:\sx_v140f_work\studio\red\red_raw.txt` (5 / 5 failed); green
  `E:\sx_v140f_work\studio\green_raw.txt` (5 passed); screenshots `E:\sx_v140f_work\studio\shots\green\`. Kit
  `F1.man03.no_rows_visible`, `.boundary_20000`: PASS frozen, FAIL on beta.3.
- **Controls.** Exact 20,001-row refusal visible with ID and reason; first 20,000 rows eligible, a 3-value grid (180,000
  predictions) computed from the stored basis, 4 values (240,000) refused `PRED-BUDGET` before R; `PRED-NO-BASIS`,
  `PRED-LINK`, `PRED-TERM-UNSUPPORTED`, `PRED-NO-COVARIANCE`, `PRED-ANOVA-EMM` and a basis-only ordinal fit without any
  panel each visible; stale reasons cleared after a switch. Worker ledger: 0 requests and 0 prediction builds for every
  selection / switch (no refit).

## 6. B3-MAN-04: validation replay coefficient identity

- **Root cause (confirmed).** `gui/widgets/validation_panel.py::_done` (since v1.3.6) rewrote the stored record's
  bootstrap and stability `coefficient` with a display string (`v002` → `x1`, `v002:v0033` → `x:v0033`). The stored
  reproduction script replays the canonical design name, so `bootstrap draws: coefficient` failed; the detailed tables
  were not rewritten and passed. The kit and the tests called the validation runner directly and never ran `_done`.
  Affected: every Validation-tab bootstrap validation since v1.3.6 whose coefficient starts with an alias (Gaussian,
  binary, count, Gamma, longitudinal fixed effects); multinomial has no coefficient and was not affected.
- **Correction (`discovery/validate.py`, `validation_panel._done`).** The R side returns the canonical `coefficient`
  and a separate `coefficient_label` built from an exact parse of the design against the recorded alias map (zero or
  several parses, duplicated columns or a missing name stop the draw with a named reason; nothing is guessed). Record
  schema 4 / evidence schema 3 (versioned). `coefficient_identity_problems` (one label per canonical name, no duplicated
  record, `n_coef` = records, the draw's identity = its last record; draws without a fit accepted) makes an inconsistent
  run `failed` and refuses its export. The replay script compares canonical identities and labels and starts by
  initialising its state (safe under `source()` into a dirty session). `_done` stores the record as returned. Historical
  (evidence schema 1 / 2) records are exported version-aware: the canonical identity is restored from the record itself
  only where the stored text is exactly the beta.3 relabelling under the alias map recorded in its own script; anything
  else refuses the export. Originals are never rewritten. Tolerances, keys and the multinomial UNAVAILABLE contract are
  unchanged.
- **Replay failure bundle and its fixed counterpart.** The owner's original export
  `tests/fixtures/f140_val/validation_72ef9617a657_20261210-145616.zip` is kept byte for byte and still fails its own
  script (133 PASS / 5 NOT APPLICABLE / 1 FAIL `bootstrap draws: coefficient`, direct and `source()`), asserted by
  `tests/test_f140_val.py::test_b3_man_04_exact_beta3_bundle_fails_its_own_script`. The fixed counterpart: the same 16k
  Gaussian `main|x1` exported through the real Validation panel replays with 143 checks and 0 FAIL at B = 1 (3.1 s
  direct / 3.1 s `source()`) and B = 5 (5.9 s / 6.0 s), identical check files, both `fit budget:` checks PASS
  (`test_b3_man_04_gui_16k_gaussian_replay_direct_and_source[1]` / `[5]`; kit `F1.man04.panel_replay_16k`).
- **Red / green.** Red on beta.3 `E:\sx_v140f_work\val\red_beta3_test_f140_val.txt` (23 failed / 2 passed = the
  preserved-red bundle tests); regenerated beta.3 export `E:\sx_v140f_work\val\red_b3_regenerated_export.txt` (exit 1
  both ways); kit B1 on beta.3 with the strengthened case: `B1.replay.*` FAIL. Green `tests/test_f140_val.py` 25 passed;
  kit B1 21 / 21 and F1 15 / 15 frozen. The 100k-row bootstrap test passed (`E:\sx_v140f_work\logs\pin1_100k.txt`,
  570d0fe).
- **Controls.** Independent least-squares refit on the drawn rows (rel 1e-8); B > 1, factor / `:` levels, interactions,
  adverse names (a variable literally named `v002`, spaces, non-ASCII), selected-model variation; binomial, Poisson and
  Gamma replays; budget-capped PARTIAL; nine named tamper / absence checks; altered schema-4 record refused before
  writing; include-data Yes / No / Cancel with exact consent and inventory, never a `.incomplete` folder; multinomial
  negative control (UNAVAILABLE reported NOT APPLICABLE, never PASS or zero; predictive and selection metrics kept).

## 7. Section 3 observations: decisions

| ID | Observation | Decision | Evidence |
|---|---|---|---|
| F140-OBS-01 (P3) | Spline / ordinal standardized prediction warned extrapolation on the default grid (−3.0948 … 2.7104) | **Corrected.** Two causes reproduced: `a + (b − a)` ends at 2.710400000000001, and grid ends read back from 6-decimal spin boxes. The default request now uses the exact observed ends; an edited end is used exactly as typed (never clamped); thresholds unchanged. | `tests/test_f140_studio.py::test_b3_s3_*` (red on beta.3); kit `F1.man03.default_grid_ends` |
| F140-OBS-02 (P4) | Multinomial RRR ~3.57e45 as a 46-digit number in prose | **Corrected** with the existing table formatter (`fmt_number`: "3.570e+45"); no new precision feature; stored values unchanged. | `test_f140_s3_*`; kit `F1.man02.ill_scaled_rrr` |
| F140-OBS-03 (P4) | Chi-square Results line naming the largest adjusted residual missing | The report's Results section had it; the result's interpretation text did not. **Corrected**: the interpretation adds the same line. | `test_f140_c23_results_text_names_the_largest_residual_through_the_real_page`; kit `F1.man02.c23_results_line` |
| F140-OBS-04 (P3) | Cramér's V called "small association" | Governing contract: Milestone A rev1 / A-06 (no universal size labels). **Corrected** wording; not a statistical change. | kit `F1.man02.c23_results_line` |
| F140-OBS-05 (P4, docs) | Manual said the C23 fixture has 120 rows | The data total 95; the final manual states 95 / 95 / 200 / 40 / 15 (12 complete). Dataset unchanged; beta.3 manual kept as history. | `test_f140_c23_fixture_row_counts_for_the_manual`, `tests/test_f140_kit.py::test_c23_fixture_rows_stated_in_the_guide_are_the_generators` |
| F140-OBS-06 (P3) | Validation labels showed internal `v0031` / `v0041` | Same root as B3-MAN-04 (greedy alias match, `:` split, panel rewrite). **Corrected** for new records; historical records shown as recorded (F140-OD-02). | `test_b3_man_04_canonical_identity_and_separate_labels_factor_levels_and_colons`; kit `F1.man04.labels_alias_free` |
| F140-OBS-07 | Teaching graph has no right-click Copy graph | **No change**: usability observation only, Save graph exists, no new feature. | — |

## 8. Same-class corrections found while fixing the four findings

- **F140-CLS-01 (P3).** The Teaching "Interaction coefficient(s)" table was empty when a factor level contains `:`;
  coefficients are now selected by `attr(model.matrix, "assign")`; values equal native `lm` (rel 1e-10).
- **F140-CLS-02 (P4).** RM ANOVA effect labels and mixed `effective_terms` split on `:` (a within-factor name with `:`
  lost; `splines::ns` split at `::`); identical results for names without `:`.
- **F140-CLS-03 (P3).** Studio request-time refusals went to the Preview tab's status line while another tab was
  selected; now the Preview tab is brought forward.
- **F140-CLS-04 (P4).** The exported validation replay relied on `exists()` (a dirty session reached by `source()` could
  leak state); graphics devices stayed open after a failed request. Both corrected.

## 9. Internal audit summary (directive §6)

An independent fresh-context developer audit of 570d0fe (the four merged corrections) found **no P0–P2**. Its findings
and the dispositions (defect register `F140-AUD-*`):

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| F140-AUD-P3-1 | P3 | A result with a stored basis but no Studio route was refused without its capability ID | fixed (merge f3630c0); red on 570d0fe |
| F140-AUD-P4-1 | P4 | `sx_fit_rows` not initialised in the validation request | fixed; red on 570d0fe |
| F140-AUD-P4-2 | P4 | Mixed run passed an empty fitted-term list to the interpretation | fixed; red on 570d0fe |
| F140-AUD-P4-5 | P4 | A damaged historical validation record crashed the export | fixed (controlled refusal); red on 570d0fe |
| F140-AUD-P4-3 | P4 | A display name that looks like a call (a column named `log(x)`) can be read as a basis row in the wording | **open** (owner acknowledgement) |
| F140-AUD-P4-4 | P4 | Committed test fixture `.sxp` files contain local `E:\` work paths (no user identity) | **open** (owner acknowledgement) |
| F140-AUD-P4-6 | P4 | A Studio refusal switches the user's tab to Preview | **open** (owner acknowledgement) |
| F140-AUD-T01 | P3 candidate | Refusal reasons only in disabled-control tooltips on other pages (eda, mixed, survey, validation, screening, validation panel, discovery) | **owner decision** (approve as residual P3 or correct privately) |

Red evidence of the fixed audit findings: `E:\sx_v140f_work\logs\aud_red_570d0fe.txt` (`tests/test_f140_audit.py`,
4 failed on 570d0fe); green 4 passed. The earlier time-boxed read-only audit's other leads were checked and need no
change (F140-AUD-TB-01). The audit report itself is kept privately by the integrator.

## 10. Owner decisions and dispositions (2026-12-11)

After the independent reviewer's targeted source review of dev/final140 (GO for private qualification, HOLD for
publication), the owner decided:

1. **F140-OD-01: accepted as a residual P3.** The typed record's generic `coef.ols` text ("per unit / vs the reference
   level") on spline / polynomial basis rows stays in v1.4.0. The wording is corrected in v1.5.
2. **F140-OD-02: implemented** (§4a). A display-time correction notice for historical incorrect interpretations and an
   alias legend for historical validation labels. Original stored records are preserved.
3. **F140-AUD-T01: accepted as a residual P3.** Tooltip-only refusal explanations on other pages are improved in v1.5.
4. **Manual testing.** The mapped automated substitutes for the repetitive physical tests of
   `manual_acceptance_v1.4.0.md` §7 are accepted, subject to independent verification.
5. **P4 residuals: all five accepted.** F140-AUD-P4-3, P4-4, P4-6, BETA3-RB-05 and M-01.
6. **AUD23-05 stays open** until the matched performance qualification of the final candidate.

The owner also asked to correct one statement of the earlier release documents: the test tree did **not** stay
unchanged after fe5f5a8. The evidence commit 71c122c changed `tests/test_f140_docs.py`: its expectations now require
the build commit and the portable hash instead of placeholders. The application source did not change between fe5f5a8
and 71c122c. It did change afterwards: the F140-OD-02 correction (5c08d39) and the corrections of the independent audit
of 5c08d39 changed `src`, the tests and the fixtures, and the candidate was rebuilt (§1).

## 11. Supported capabilities, known limitations and deferred scope

**Supported (unchanged scope of v1.4.0; machine-readable list `capability_register_v1.4.0.csv`).** The beta.3
capabilities are preserved: tests and models C01–C56 within their contracts (incl. Gaussian, longitudinal, binary,
count, Gamma, ordinal and multinomial families), power P01–P12 (analytic), assumption assessment, Compare Statistical
Approaches, effects and intervals, missingness, Teaching, five R views, capability registry, Statistical Screening, AMD
expansion and validation (C-08), guided assistant, standard plots, Visualization Studio with D-10 prediction / contrasts /
slopes, flexplot, historical safety. New in this candidate (corrective, no new features): R request isolation, term
structure in the interpretation, visible prediction-grid availability, canonical validation coefficient identity
(record schema 4 / evidence schema 3) and the version-aware historical export, kit `SX-ACC-1.4.0-1`.

**Known limitations.**

- Prediction grids are refused above 20,000 stored analysed rows (`PRED-NO-ROWS`) and above 200,000 row predictions
  (`PRED-BUDGET`), now with a visible reason (45A-02); results fitted before 1.4.0-alpha.7 have no stored basis.
- Survey coefficient-only design variance is conditional on the observed covariates, not full population predictive
  margins (45A-01). AMD validation of GLMM, CLMM, mmrm and survey designs stays deferred (42A-02 / 45A-03).
- Multinomial AMD validation: category-specific bootstrap coefficient summaries are UNAVAILABLE
  (`amd.validation.estimand.multinomial_coefficients`, OD-B2-01); predictive and selection metrics are reported.
- Historical records are shown as recorded and never rewritten. Contaminated Teaching JN sentences (B3-MAN-01) and
  contradicted interpretation wording (B3-MAN-02) carry a read-time notice; historical validation labels get an alias
  legend (F140-OD-02). Historical validation exports are restored version-aware or refused.
- Typed records describe basis coefficients with the generic per-unit estimand text (F140-OD-01, owner-approved residual
  P3; corrected in v1.5).
- Some refusals on pages other than the Studio are shown only as tooltips of disabled controls (F140-AUD-T01,
  owner-approved residual P3; improved in v1.5).
- The interpretation's last-resort label reading (no stored term structure, e.g. hierarchical lm, which has no
  interactions) still splits a level label containing `:`; a column whose name looks like a call can be worded as a
  transformed column (F140-AUD-P4-3). Numbers are unaffected.
- Separation-certificate resolution (BETA3-RB-05), the AMD validation failure asymmetry and the other limitations listed
  in the beta.3 release notes §10 remain in force; power is analytic only (no full model-refitting power, G21).
- Developer GUI evidence is offscreen Qt with real widgets; physical-display evidence comes from the manual plan and
  the independent rounds. Offline use is the owner's attestation (no independent network monitor).

**Deferred (owner approved; never reported as PASS).** 44C display scaling, 44D accessibility / screen reader, 44E
offline installer / upgrade, 44F rollback / uninstall and clean-machine / VM qualification: DEFERRED — OWNER APPROVED
(to v1.8). Adaptive display precision is v1.5 scope. **Portable-only:** the stable v1.4 distribution is Windows x64
portable-only (45A-07); the installer is kept privately, unqualified and unpublished. Installed operation is not claimed.

## 12. Reproducibility and support

**Direct replay of an exported validation bundle** (in the bundle folder; `<portable>` is the extracted portable
folder; the same applies to any exported reproduction bundle):

```
"<portable>\StatExplore\R\bin\x64\Rscript.exe" validation_reproduce.R
copy validation_check_results.csv direct_check_results.csv
"<portable>\StatExplore\R\bin\x64\Rscript.exe" -e "source('validation_reproduce.R')"
fc /b direct_check_results.csv validation_check_results.csv
findstr /c:"\"FAIL\"" validation_check_results.csv
```

Expected for a new export: exit 0 both ways, identical check files, no `"FAIL"`, `bootstrap draws: coefficient` and both
`fit budget:` checks PASS. The original beta.3 bundle in `tests/fixtures/f140_val/` is expected to keep failing its own
script (preserved evidence). Manual steps with timing and expected values: `manual_acceptance_v1.4.0.md` §4.7.

**Rebuilding the registers.** `python docs/v1.4.0/make_registers.py` from the repository root regenerates
`defect_register_v1.4.0.csv`, `capability_register_v1.4.0.csv`, `requirements_traceability_v1.4.0.csv` and `rev4/*.csv`
byte for byte (`tests/test_f140_docs.py`). The evidence is bound to the build commit and to the build's source digest
(the generator refuses completeness when this repository's `src/statexplore` differs from `src_digest`).

**Imported final evidence (fe5f5a8).**

- Kit: `evidence_inputs/kit_results_fe5f5a8.csv`, 345 PASS (frozen run 20261210_204248_605).
- Suite: `evidence_inputs/suite_nodes_fe5f5a8.csv`, 4171 unique nodes: 3930 passed, 241 declared skips, 0 xfailed,
  0 failed (collect-only list of fe5f5a8, eight groups).
  - Groups g5 and g7 were rerun at 09892b7, whose `src` and `tests` are identical to fe5f5a8 (docs only).
  - In g5 the first run had 1 environmental failure: the pinned tree's `r/library` was a link Windows R could not
    follow, so geepack was missing for one direct `Rscript` replay test. The rerun used a real junction.
  - In g7 the first run had 2 expected stale-register failures (`tests/test_f140_docs.py`, registers still bound to
    f3630c0). These were fixed by regenerating the registers.
- ATA: `final_evidence/ata/`, configured qualification run on the rebuilt candidate: 395/395 passed, 15 subtests
  RECONCILED, ACCOUNTED; frozen controller, CPython 3.11.1 + 3.13.9.
  - Pilots match beta.3 line for line: source and frozen 39 cases pass or refusal-pass; killed = genuine controller
    kills.
- Provenance: `tools/sx_provenance.py` OVERALL PASS (source ZIP commit and src digest = build).
- To re-import: `make_registers.py --import-kit`, `--import-junit`, `--import-ata` (exact usage in the generator's
  docstring), then re-run the generator and `tests/test_f140_docs.py`.

Each import is refused with a named reason when it is incomplete, malformed, privacy-unsafe or for another commit.
Rows that cite failed or missing evidence become PARTIAL; nothing is COVERED before the complete evidence passes.

## 13. Evidence locations

| What | Where (`docs/v1.4.0/`) |
|---|---|
| Workstream notes (root cause, files, tests, red / green raw-output names) | `WS_ISO_NOTES.md`, `WS_INTERP_NOTES.md`, `WS_STUDIO_NOTES.md`, `WS_VAL_NOTES.md`, `WS_KIT_NOTES.md`; `STOPPING_POINT_2026-12-10.md` (history of the time box) |
| Registers (generator `make_registers.py`) | `defect_register_v1.4.0.csv`, `capability_register_v1.4.0.csv`, `requirements_traceability_v1.4.0.csv` |
| Rev4 crosswalks | `rev4/*.csv` (82 C / P / X, 40 groups, 40 decisions, 27 gaps, 29 NC / ATA-W) |
| Final-commit evidence | `evidence_inputs/` (kit, suite), `final_evidence/` (ATA) |
| Final manual acceptance plan | `manual_acceptance_v1.4.0.md` (fixtures, physical checklist, automated substitutes, §4 mapping) |
| Predecessor evidence (unchanged) | `docs/v1.4.0-beta.3/`, `docs/v1.4.0-beta.2/`, `docs/v1.4.0-beta.1/` |

## 14. Recommendation

**Internal: ready for independent qualification (Q1 / Q2) of the private candidate. Stable publication: HOLD.**

- Developer evidence at the build commit: the four findings and the §3 observations corrected with red on the exact
  beta.3 tree and green on the candidate; frozen kit 345 / 345 PASS; frozen selftest OK; internal audit with no P0–P2.
- Final evidence imported and passing: suite 4171 nodes, 0 failed; configured ATA 395/395 RECONCILED; kit 345/345.
- The gate row `F140-REQ-G1` (derived from the registers) is honestly **OPEN**: three P3 items need an owner decision (F140-OD-01, F140-AUD-T01,
  AUD23-05), the physical session and the manual §7 decision are outstanding, and Q1 / Q2 and the owner's authorization
  do not exist yet.

Required before stable publication, in any case: the owner decisions of §10; the imported final evidence passing; the
physical session on these bytes; two complementary independent rounds (Q1, Q2) on the exact bytes with an independent
GO; and the owner's separate explicit publication authorization. Then publish exactly the qualified portable artifact
and verify the public SHA-256 against the private one.
