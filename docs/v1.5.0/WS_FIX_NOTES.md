# v1.5.0 workstream fix — notes (PF102 texts, PF v0.17.0 public derivative, A08 residual sites, test-order failure, A11 explorer)

Branch `v15/fix` from dev/v150 4da4a0a. Commits: 622c3d9 (item 4), d121e8f (item 3), 7cab1b2 (item 5), 299e3f1 (item 1),
1ecabbb (item 2), plus this notes commit.

| Item | Status |
|---|---|
| 1 PF102 design texts + PF v0.17.0 re-derivation | implemented+tested; **scope finding** for the owner (see 1.3) |
| 2 Public sanitized derivative of PF v0.17.0 | implemented+tested; **finding**: the carried identifier is an account name, not an e-mail address (see 2.1) |
| 3 A08 two tooltip-only refusal sites | implemented+tested, red on v1.4.0 |
| 4 Test-order failure test_a7_acceptance -> test_a7_studio | root cause fixed (AppState), reproduces on v1.4.0 too |
| 5 Dataset Explorer `0.0%` | already fixed by migui (fa5a46f) before this branch; remaining defect fixed (a value below 100 was shown as `100.0`), red on v1.4.0 and on 4da4a0a |

## 1. PF102 (V15-PF17) design texts; PF v0.17.0 re-derived

### 1.1 Which text is authoritative
- Handoff 09 (V15-PF17 row: "Repeated-data MI calibration/coverage for selected justified DGPs, known MAR truth, CC
  comparator; adverse: bias from misspecified/missing interaction or leakage; report Monte Carlo uncertainty and
  failures"; §"predeclare repetitions, random seed and tolerance for coverage intervals based on MC SE") and the MI
  contract 03 (§3 last sentence; §5 "separately designed repeated-data experiment with Monte Carlo uncertainty ... compare
  biased alternatives") set **no replicate count and no m** for the experiment. The "m ≥ 20" of 03 §2 is the
  application's adaptive-m recommendation heuristic, not a design requirement for PF17.
- `design.json` (mi workstream, commit 7cea45e, 2026-12-11 22:47) was pinned first, is machine-readable, says
  "Predeclared before any run", and is what the runner `mi_tools/pf17_run.py` reads; the 10-replicate smoke and
  WS_MI_NOTES follow it. The README (pool workstream, dd623ea, 2026-12-12 03:22) was written later on another branch,
  was never read by any code and describes a design no one implemented.
- Decision: **design.json is authoritative** (R = 500, m = 10, maxit 10, pmm donors 5, three DGPs). The README now
  summarizes design.json and keeps the earlier draft only as a "Design history" paragraph. The design was **not**
  changed.

### 1.2 Changes
- `tests/fixtures/v150/V15-PF17/README.md` rewritten from design.json; `SHA256SUMS` updated.
- `tools/pf017/cases.json` PF102: inputs name design.json as authoritative; `routes_08` MI-R03..R05 -> MI-R01, MI-R03
  (the design estimates means and OLS coefficients with its own formulas; no logistic / Poisson DGP); adverse and notes
  state the open scope question. `tools/make_permanent_fixtures.py` ACCEPTANCE "Open items" text updated.
- Integrator addition (pin predated the migui merge; `test_PF017_sources_match_pin...` failed on 4da4a0a with 3
  dependent errors, raw `E:\sx_v150_work\fix\kit_before.txt`):
  - `V15-PF15/mi_cases.json` is a pinned reference contract of V15-PF15 (MI educational code vs pooled record,
    MI-R01..R05) -> mapped to **PF100** by the existing layout; its data generator `tests/v150_migui_data.py` is added
    as a supplement (`PF086_104/supplement/tests/`); PF100 metadata (inputs, generator, routes MI-R01..R05) updated.
  - `migui/red_mi_d79018e_store.txt`, `migui/red_v140_explorer.txt` are raw red-run outputs (test evidence), not
    reference fixtures -> new `cases.json` key `excluded_sources` (`{"migui": <reason>}`), honoured by
    `load_sources` (builder and `--pin-sources`).
  - `scan_tests` skips the builder's own `test_v150_kit_pf017.py` (its synthetic `V15-PF01` would otherwise be listed
    as consuming PF086); rescan added the real consumers: PF100 +3 (`test_v150_migui_pf15.py`), PF091 +1
    (`test_v150_kit_cases.py::test_KIT150_red_pooling_defect_fails_pf06_only`).
- Re-pinned (`source_inputs.sha256`: 158 inputs = 156 fixture files + 2 supplements) and rebuilt. Kept id v0.17.0
  (never published).

### 1.3 Scope finding (owner decision)
design.json has **no leakage DGP** (handoff 09 lists "leakage" among PF17's adverse controls; the draft README had D5
"imputation model omitting the outcome") and no logistic / Poisson DGP (routes MI-R04 / MI-R05 are not calibrated by
PF17). Leakage is evidenced elsewhere (PF097 / V15-PF12: mice `ignore=` training-only leakage experiment, AMD route).
Options: (a) accept design.json as is (PF12 covers leakage; R04/R05 calibration not claimed); (b) add a predeclared
D4 leakage variant (y-omitting imputation model, expected bias) and/or logistic / Poisson DGPs before the long run —
a design change in a new design version, never an edit of the pinned design.json. Not decided here. Impact: the
500-replicate long run should not start before this is decided if (b) is wanted.

### 1.4 Archive (`E:\sx_v150_work\fix\pf017\`)
- Private (original) `StatExplore_Permanent_Fixtures_v0.17.0.zip` SHA-256
  **`6ab3de15ab1f1b08c9006e417d935937520074a0a7ac69efac8a622ba0fdc23a`** (13,241,926 bytes; 993 files = 755 carried
  + 238 new). Pin `tools/pf017/expected_zip.sha256` (was 6e6a771f...).
- Reproduced byte-identically: WSL Python 3.14 and Windows venv Python 3.11.1 (`pf017_repro_win`): identical ZIP and
  `diff -r`-identical trees. `verify_manifest_v0170.py` PASS 992/992, `verify_manifest_v0160.py` PASS 754/754, runner
  inspect "Archive integrity PASS 992/992".
- Difference from the kit's first build (`diff -rq`): PF102 README / README_PF102 / SHA256SUMS, README_PF100 + new
  `mi_cases.json`, README_PF091 (consumer list), supplement README + new `v150_migui_data.py`, mapping CSV,
  `runner/cases_v0170.json`, family / top manifests, CHANGELOG (file count), ACCEPTANCE (open-items text). The recorded
  runner evidence stays valid: no oracle step input changed (PF100 / PF102 have no steps).

### 1.5 Tests
`tests/test_v150_fix_pf102.py::test_PF102_readme_states_the_predeclared_design_json`,
`::test_PF102_case_metadata_matches_the_design_and_names_the_scope_question`; the rebuild and pin:
`tests/test_v150_kit_pf017.py` (all 10, now green; `test_PF017_zip_matches_tree_sidecar_and_pinned_sha` asserts the new pin).

## 2. Public sanitized derivative (owner decision 2026-12-12)

### 2.1 Finding
The two carried files (`PF055_085/planning/StatExplore_Development_Continuity_rev2.2.md` and its copy inside
`PF055_085/evidence/StatExplore_PF055_085_Candidate.zip`) do **not** contain an e-mail address: a generic e-mail
pattern finds none, nor does the address itself. What they contain (2 occurrences each) is the owner's **account name**,
which equals the local part of the owner's e-mail, in the repository URLs ("Repository:" and "Last audited release:").
The kit's privacy scan matched that local part and reported it as "the e-mail". The same account name is already
public in the repository (README download links, installer metadata). I implemented the owner's decision for this
identifier (address and its local part as account name), so the public archive no longer names the owner; if the owner
prefers to publish the repository URL unchanged, the private archive can be published instead (no other identifier was
found). **Owner confirmation suggested.**

### 2.2 Design (`tools/make_public_fixtures.py`, stdlib, same method as v1.4 `tools/sanitize_public_fixtures.py`)
- Identifiers: every e-mail found by a generic pattern in text members (code `.py` / `.R`: only inside `#` comments,
  since `G@fit.params` is a matrix product; binary members excluded; `.invalid` = reserved TLD, a placeholder) plus the
  addresses given privately (`--private-ids <file outside the repo>` or env `SX_PRIVATE_IDS`, comma-separated), and
  each address's local part (>= 4 chars) as an account-name token. Values are never printed or written; output names
  members, counts and hashes. For the real archive the address came from the git config of the run into the
  environment variable; no file holds it.
- Equal-length neutral placeholders: address -> `user0…@example.invalid` (or `@x.invalid`), account name -> `user0…`
  (the URL now reads `https://github.com/user00000/statexplore`).
- Member-preserving: same names, order, timestamps, attributes, compression method; nested ZIPs rebuilt the same way;
  every `SHA256SUMS*.txt` (also inside the nested ZIP) gets the derivative digests of changed members, to a fixpoint.
- `PUBLIC_DERIVATIVE_NOTE.md` added at the root and listed in `SHA256SUMS_v0170.txt` (so `verify_manifest_v0170.py`
  stays complete); it lists each changed member (nested ones as `zip!member`) with original and derivative SHA-256 and
  names the private archive SHA-256.
- Verification (`verify()`, run automatically and via `--verify`): same entries + note; every member not declared
  byte-identical; declared content members equal length and changed only inside identifier spans (re-derived when ids
  are given); nested ZIP entries identical apart from declared members; manifests changed only in digests of changed
  members; every manifest consistent; note hashes correct; no e-mail-shaped string or identifier left (recursive).

### 2.3 Result
- Public `StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip` SHA-256
  **`6889fd9714066d6acdd410b10568f94ed8305f70dfe5e259615d0343f2f5108f`** (13,242,448 bytes; pin
  `tools/pf017/expected_public_zip.sha256`); private kept: `6ab3de15…fdc23a`.
- Changed (5 of 993 top-level members; 988 byte-identical): the planning document (2 replacements), the candidate ZIP
  (rebuilt; inside: the planning copy, 2 replacements, and its `SHA256SUMS.txt`), `PF055_085/SHA256SUMS.txt`,
  `SHA256SUMS_v0160.txt`, `SHA256SUMS_v0170.txt` (+ the note).
- Reproduced byte-identically with Windows Python 3.11.1. Extracted public tree: `verify_manifest_v0170.py` PASS
  993/993, v0160 754/754, v080 / v0100 / v0110 PASS; runner inspect "Archive integrity PASS 993/993"; independent
  scan: 0 occurrences of the account name (top level and nested), 0 e-mail-shaped strings outside code.

### 2.4 Tests (`tests/test_v150_fix_public.py`, synthetic fake addresses only)
`test_PF017_public_replaces_identifiers_equal_length_and_keeps_every_other_member`,
`test_PF017_public_detects_tampering_and_leftovers` (adverse: unrelated member changed, change outside an identifier
span, identifier left, note missing, a same-length address swapped in), `test_PF017_public_placeholders_and_detection_rules`
(code / binary / reserved-TLD rules, nothing-to-do case), `test_PF017_private_ids_are_read_from_file_or_environment_never_shown`
(CLI output never shows the ids), `test_PF017_real_public_archive_matches_pins_and_differs_only_where_declared` (real
archives in `E:\sx_v150_work\fix\pf017` or `SX_PF017_OUT`; skips with reason when absent; uses no identifier value).

Proposed kit / ATA check (integrator): publish only the public ZIP; check its SHA against
`expected_public_zip.sha256` and run `python tools/make_public_fixtures.py --verify <private> <public>`.

## 3. A08 (F140-AUD-T01): the two tooltip-only sites

| Site | Before | After | Id |
|---|---|---|---|
| Studio `fav_btn` (`_fill_saved`, filter "Recent plots") | disabled, reason in tooltip only | `fav_note` (RefusalNote) under the Open / Favourite / Remove row: "Unavailable: recent plots cannot be favourites; save the plot first (Ctrl+Shift+S) [UI-STUDIO-FAVOURITE]"; cleared (`allow`) for Saved / Favourites | UI-STUDIO-FAVOURITE |
| Teaching backend combo, flexplot item (`_backend_changed`) | item disabled + item tooltip after a one-time message box | `backend_note` row right under "Plotting backend": "Unavailable: flexplot is not installed. It is distributed on GitHub only; see README. [UI-TEACH-BACKEND]"; stays while the item stays disabled (installation property, not project) | UI-TEACH-BACKEND |

Ids appended to `core/registry.py` `UI_REFUSALS`. Tooltips and the message box unchanged (test_a6_gui reads the
favourite tooltip). Files: `gui/pages/studio.py` (`__init__` saved-plots box, `_fill_saved`), `gui/pages/teaching.py`
(`__init__` plot form, `_backend_changed.checked`), `core/registry.py` (UI_REFUSALS). Merge risk: teaching.py
(teach workstream), studio.py (carry A09).

Tests `tests/test_v150_fix_a08.py` (shown top-level, real key presses on the saved-list filter and backend combo, deferred
real `run_r` completion of the page's own flexplot check, carry's `_assert_refusal`: visible, reason, id, accessible
name / description, Tab stop reached by a real Tab): `test_A08_fix_studio_favourite_refusal_for_recent_plots_is_visible_and_cleared`,
`test_A08_fix_teaching_missing_flexplot_backend_is_refused_visibly`, `test_A08_fix_teaching_installed_flexplot_shows_no_refusal`
(positive control), `test_A08_fix_new_ids_are_declared_in_the_registry`. The carry registry scan test still passes
(every UI id used, none undeclared).

Red on v1.4.0 (both sites existed in v1.4.0): `E:\sx_v150_work\fix\red.bat` (PYTHONPATH=E:\sx_v15_base\src;E:\sx_v15_fix,
cwd `E:\sx_v150_work\fix\red`, header "RED RUN statexplore from E:\sx_v15_base\src\statexplore\__init__.py 1.4.0"):
the studio and teaching tests fail "no visible text states [UI-STUDIO-FAVOURITE]" / "[UI-TEACH-BACKEND]", the
registry test fails (no `ui_refusal`), the positive control passes. Raw: `E:\sx_v150_work\fix\red\fix_gui_v140.txt`
(combined run of items 3-5 before the files were split: 7 failed, 3 passed).

## 4. Test-order failure `tests/test_a7_acceptance.py` -> `tests/test_a7_studio.py`

- Reproduced: `t_fix.bat i4c tests\test_a7_acceptance.py tests\test_a7_studio.py -x` -> 1 failed
  (`test_a7_studio.py::test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save`, "Exceptions caught
  in Qt event loop": `RuntimeError: Internal C++ object ... already deleted` in `busy_changed` lambdas of
  analysis_builder / comparison / teaching / mixed / survey, main_window status bar, and `main_window._warm_up_r.ok`).
  Raw `E:\sx_v150_work\fix\i4c.txt`. Each file alone passes.
- **Also on v1.4.0**: same pair with the v1.4.0 source -> 1 failed, 34 passed, identical tracebacks
  (`E:\sx_v150_work\fix\red\i4_v140_pair.txt`).
- Root cause: `test_ext_a6_01_ctrl_shift_s_on_the_studio_page...` (test_a7_acceptance) opens a MainWindow, whose
  300 ms `_warm_up_r` submits an R task. On close, `closeEvent` waits up to 5 s (`wait_idle`) and calls
  `AppState.cleanup()`; pytest-qt then deletes the window. The task's completion is a queued signal (or arrives later
  when R starts slowly), so it is delivered in the next event loop — the first Qt test of the next file — where
  `finish()` emits `busy_changed` into lambdas of deleted pages and `ok()` touches the deleted status label.
  Probe `E:\sx_v150_work\fix\i4\probe.py`: both "finished but undelivered" and "still running" completions reach a
  deleted owner after cleanup. A related hazard: a warm-up still starting R when `cleanup()` runs assigned the new
  worker afterwards, leaving an unowned R process.
- Fix (`gui/state.py`): `cleanup()` marks the state closed; task `done` / `failed` handlers drop completions of a closed
  state (no callback, no busy signal); `r_session()` refuses to start R when closed and stops a worker whose start
  finished after the close. No test was reordered, skipped or changed.
- Tests `tests/test_v150_fix_state.py`: `test_FIX04_completion_queued_before_cleanup_is_not_delivered_to_the_deleted_owner`,
  `test_FIX04_task_still_running_at_cleanup_is_dropped_when_it_completes`,
  `test_FIX04_open_state_still_delivers_completions_and_busy_signals` (positive control),
  `test_FIX04_closed_state_never_starts_r_again` (fake RWorker, also the close-during-start race). Red on v1.4.0 except
  the positive control. After the fix the pair passes: 35 passed (`E:\sx_v150_work\fix\i4\pair_after_fix.txt`).
- Merge risk: `AppState.__init__`, `r_session`, `cleanup`, `_submit` (shared by every page).

## 5. A11 Dataset Explorer percentages

- Already done before this branch: migui fa5a46f ("never shows a nonzero missing percentage as 0.0%") routes the
  summary line and the missing-data tables through `numfmt` (fixed, 1 decimal), and the overview table already used the
  numfmt column kind "percent". WS_PREC_NOTES §5 still lists it as open (stale; prec's file left unchanged).
- Remaining defect found: fa5a46f used kind "estimate", so a percentage below 100 rounded to `100.0`
  (e.g. 19,990 of 20,000 missing cells = 99.95 % -> "100.0%"), against PRECISION_POLICY §1.2 / §4.2 (percent bounds
  0 and 100). Fix: `_pct1` uses `kind="percent", unit=""` (the caller adds `%`): 99.95 -> `99.95`, 99.999999 ->
  `< 100`; whole values and ordinary values keep the v1.4 one-decimal text (1.0, 1.2, 12.3).
- ATA / kit: grepped `qa/ata_adapter/reference/contracts/` and `src/statexplore/acceptance/` for "missing cells",
  "% missing", "stats_label": no hits; table / column names unchanged.
- Tests `tests/test_v150_fix_explorer.py`: `test_A11_fix_explorer_percentage_below_100_is_never_shown_as_100`
  (summary line, missing-data tab, overview column), `test_A11_fix_explorer_whole_and_ordinary_percentages_keep_their_text`.
  Red on v1.4.0 (`'100.0' != '100.0'`) and on 4da4a0a (`E:\sx_v150_work\fix\red\fix_explorer_on_4da4a0a.txt`);
  the second test passes on both (positive control).
- File: `gui/pages/dataset_explorer.py` (`_pct1` only).

## 6. Files touched outside this workstream's own files
`src/statexplore/gui/state.py`, `gui/pages/studio.py`, `gui/pages/teaching.py`, `gui/pages/dataset_explorer.py`,
`core/registry.py` (UI_REFUSALS append), `tools/make_permanent_fixtures.py`, `tools/pf017/*` (cases.json,
source_inputs.sha256, test_nodes.json, expected_zip.sha256, new expected_public_zip.sha256),
`tests/fixtures/v150/V15-PF17/README.md` + `SHA256SUMS`, `docs/v1.5.0/KIT_PF017_NOTES.md` and `WS_KIT_NOTES.md`
(update notices only). New: `tools/make_public_fixtures.py`, `tests/test_v150_fix_{pf102,public,a08,state,explorer}.py`.

## 7. Open / owner decisions
1. PF102 scope (1.3): leakage / logistic / Poisson DGPs absent from the authoritative design.
2. Public archive (2.1): confirm sanitizing the account name in repository URLs (the e-mail address itself never
   occurs).
3. WS_PREC_NOTES §5 still says the explorer `0.0%` is open (prec / integrator to update).
