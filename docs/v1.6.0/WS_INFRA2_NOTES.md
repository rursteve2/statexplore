# WS infra2 — v1.6.0 infrastructure follow-up notes

Branch `v16/infra2` from `dev/v160` 31e74e7. Items: INT-160-01 (X01 export default), INT-160-02 (GUI inventory + D02
workspace), SX151-KL-01 notice wiring, roster ids, OWN-151-07 registers, OWN-160-14 repository privacy.
Scratch / red-green: `E:\sx_v160_work\infra2\` (`redgreen\`).

## Status summary

| Item | Status |
|---|---|
| 1 INT-160-01 export default = X01 report profile; v1.4 = warned legacy option | DONE |
| 2 INT-160-02 versioned GUI inventory; D02 promoted to the "Scale Development" workspace | DONE |
| 3 SX151-KL-01 collapsed-level notice in the Missing Data workspace | DONE |
| 4 Six infra refusal / flag ids appended to ROUTE_ROSTER.csv via its generator | DONE |
| 5 OWN-151-07 recorded in docs/v1.5.1 registers (generator + regenerated CSVs) | DONE |
| 6 OWN-160-14 repository privacy (a)–(d) | DONE for (b), (c), (d); (a) PARTIAL by design: sanitized fixtures added and every non-kit test switched; the two original fixtures stay for the acceptance-kit pins until the kit workstream switches the kit (then they can be removed) |
| 7 Other small infra items of WS_INFRA_NOTES | Nothing else small and infra-only open (see section 7) |

## Test runs (helper `E:\sx_v160_work\t_infra2.bat`; privacy tests with the private identity file via
`E:\sx_v160_work\infra2\t_priv.bat`, which only adds `SX_PRIVACY_IDENTITY_FILE`)

New tests (all pass): `tests/test_v160_infra2_x01_export.py` 13; `tests/test_v160_infra2_gui_inventory.py` 2;
`tests/test_v160_infra2_kl01.py` 2; `tests/test_v160_infra2_privacy_gate.py` 7 (with the identity file; without it the
real-identifier tree scan is a declared skip).
Existing tests of every touched module (pass unless stated):
- X01 / numfmt / exporters / report view / preferences: `test_v150_prec_v14_profile`, `test_v150_prec_policy`,
  `test_v160_infra_x01`, `test_v150_prec_gui` (125 with the new file: 138 passed); `test_a6_tch_report`,
  `test_f140_od02`, `test_v151_fix2`, `test_export`, `test_w1_08_reporting`, `test_backward_compat` (111; one
  superseded pin in `test_export` fixed, then 4/4); `test_a5_teach`, `test_a7_teach`, `test_f140_iso`,
  `test_research_tools` (497); `test_alpha3_audit2_3 -k aud2_07` (1).
- GUI: `test_gui`, `test_v160_infra_gui`, `test_v160_infra_hooks`, `test_a6_gui`, `test_a4_assistant` (123 + 1 failure
  that my precision widget caused — `test_a6_gui` 1093 x 614 geometry — fixed, then `test_a6_gui` + `test_v150_prec_gui`
  + X01 file 43 passed); `test_acceptance_workflow` 1; `test_v150_teach_gui` + `test_b3_iso` 45.
  Observation: one combined run of `test_acceptance_workflow` + `test_v150_teach_gui` + `test_b3_iso` hit a pytest
  timeout inside a discovery-candidate combo refresh (`gui/widgets/layout.py` tooltip sync); both halves passed when
  rerun separately (269 s / 55 s). Not reproduced; reported as a load-related flake candidate.
- Roster / hooks: `test_v160_infra_hooks` (in the 33-test run below).
- Registers: `test_v151_docs` + `test_v160_infra_hooks` + `test_v160_close_privacy`: 32 passed, 1 failed =
  `test_v151_docs.py::test_V151_docs_src_digest_is_the_candidate_build` — PRE-EXISTING on dev/v160: the src tree
  digest of 31e74e7 is `b5eb6a22…` (computed with tools/sx_provenance.py) ≠ the v1.5.1 build digest `cb880f61…`,
  because infra changed src; not caused by the register change. Integrator: this test needs a successor-aware binding
  (HISTORICAL_TEST_BINDING pattern) for any v1.6 tree.
- Privacy fixture switch: `test_v134`, `test_v134_gui`, `test_b3_val`, `test_v135`, `test_v150_migui_persist` +
  privacy gate file: 290 passed, 1 declared skip (real-identifier scan without the env var); with the env var the
  privacy file is 7 passed (current tree: hits only in the two declared kit originals).
- Red / green KL-01 + INT-160-02: `E:\sx_v160_work\infra2\redgreen\KL01_INT_160_02_red_base_31e74e7.txt` (baseline: 3
  failed / 1 passed — no notice shown, no Scale Development workspace; the genuine-fixture KL test is a missing-name red)
  / `KL01_INT_160_02_green.txt` (4 passed).

## 1. INT-160-01 — exports default to the X01 report profile

**Contract pinned.**
- Export profiles (`core/numfmt.py`): `export_profile()` now yields, in priority order: the v1.4 text
  (`LEGACY_PROFILE`, only after `set_export_legacy(True, acknowledged=True)`; yields `LEGACY_WARNING`, which the
  export writes into its output) > the user's display policy (`Policy.apply_to_exports`, the inherited v1.5 opt-in,
  `DISPLAY_EXPORT_PROFILE`) > **default: the X01 report profile** (`REPORT_PROFILE`, new context `report_profile()`:
  the default `Policy()`, never the user's display preference, never the exact view, never v1.4 text). `export_profile_id()`
  names the profile in force.
- The legacy choice is kept OUTSIDE `Policy` because ATA-219 pins the default policy dict exactly
  (`ATA_Contract_v1_9_0.csv` row ATA-219.policy). Persisted as `display/export_legacy` (`sx-export-legacy/1`, stored only
  with `acknowledged: true`; damaged / unacknowledged → report profile).
- Surfaces: Word (`write_docx`), PDF (`write_pdf`, the HTML of `build_html`), report-text export
  (`ReportDialog.export_text`). The Word table cells now use the SAME cell rules as the result view / PDF
  (`result_view.table_cells`: column kinds, estimate + interval groups, recorded alpha, merged-values note) from the
  stored rows, so a missing cell stays "—" (the inherited opt-in path showed `n/e` for missing cells because it used the
  NaN-filled frame). The legacy path is the inherited code, byte for byte.
- Excel / CSV / typed / R exports are exact (unchanged). The Teaching Studio lesson Markdown export renders library
  text, not result numbers (unchanged). There is no separate HTML file export in the app; "HTML" = the PDF's HTML.
- GUI: Settings > precision: new checkbox "Legacy v1.4 numbers in exports (not recommended)"; turning it on shows
  `LEGACY_WARNING` and needs Yes; while on, the display-policy opt-in is disabled (legacy wins). Export choices moved to
  their own row (the extra checkbox made the Settings page 2166 px wide and the window no longer fit 1093 x 614 at
  125 %, caught by `tests/test_a6_gui.py`).
- Historical stored bytes: unchanged (stored interpretation texts are exported as stored; read-time notices as before).

**Golden + independent oracle.** `tests/fixtures/v160/X01_EXPORT/`: `oracle_x01.py` (no app import, exact `decimal`
arithmetic on the binary values) recomputes every p cell's expected text exactly (4 decimals / 2-decimal mantissa, digits
added until the shown value is on the same side of 0, 1, .1, .05, .01, .001 as p, else the honest bound, p < 1e-300 →
`< 1e-300`), checks every other number within half a unit of its last digit, no probability shown at a bound it does not
equal, no `p = 0` / `p = .000` / `= <` text, and that every report `p = x` is the oracle text of a stored p.
`make_report_profile_golden.py` writes `report_profile_golden.json` (docx paragraphs + cells, PDF HTML, all 24 report
texts) only after the oracle accepts it; it runs with a non-default display policy and the exact view on. Adverse
control: the v1.4 default output fails the oracle on 4 cells (p 0.049996 `0.0500`, p 1e-310 below the floor shown as a
number, R2 0.99996 / adj_R2 0.9999 `1.000`).

**Superseded inherited assertions (INT-160-01).** Each old assertion is kept as the check of the explicit legacy
rendering:

| Test node | Old assertion | Now | Replacement (new default) |
|---|---|---|---|
| `tests/test_v150_prec_v14_profile.py::test_A11_word_export_text_unchanged_by_display_policy[pol0..2]` | default Word export == V15-PREC01 v1.4 golden | same golden under `set_export_legacy(True, acknowledged=True)`; the only added paragraph is `LEGACY_WARNING` (after the intro) | `tests/test_v160_infra2_x01_export.py::test_X01_INT_160_01_word_default_is_report_profile_golden[pol0..2]` |
| `tests/test_v150_prec_v14_profile.py::test_A11_pdf_export_uses_v14_html` | PDF renders v1.4 HTML by default | v1.4 HTML under the explicit legacy choice | `::test_X01_INT_160_01_pdf_html_and_report_text_default[pol0..2]` |
| `tests/test_v150_prec_policy.py::test_A11_v14_profile_and_export_profile_flags` | `export_profile()` → v14 by default | v14 under the legacy choice; default → not v14; opt-in assertion unchanged | `::test_X01_INT_160_01_report_profile_context_is_isolated` |
| `tests/test_export.py::test_docx_and_pdf` | coefficient cell == `f"{est:.3f}"` (v1.4 text) in the default export | default: the cell states the stored estimate within half a unit of its last digit (exact decimal); `f"{est:.3f}"` asserted in a second, legacy export (with the warning paragraph) | — |
| `tests/test_v160_infra_x01.py::test_X01_inherited_export_profile_unchanged` (workstream test, not inherited) | v1.4 bytes by default | v1.4 bytes under the legacy choice + warning; default gives the corrected text | — |

`_restore` fixture of `test_v150_prec_v14_profile.py` also resets the legacy choice (set-up only).

**Tests** `tests/test_v160_infra2_x01_export.py` (13): oracle positive / adverse controls; default Word == golden under 3
policies + exact view; PDF HTML == golden and rendered under `Policy()` (spy); report-text export == golden, legacy =
warning + v1.4 text; opt-in still honoured (and missing cells "—"); legacy refused without acknowledgment, warned in Word
and PDF; GUI checkbox confirm / decline / persistence / damaged settings; Policy dict unchanged (ATA-219); context
isolation.
**Red / green:** `E:\sx_v160_work\infra2\redgreen\X01_INT_160_01_export_red.txt` (baseline 31e74e7: oracle finds 4
problems in the default Word cells) / `..._export_green.txt` (0); script `x01_export_redgreen.py`;
`X01_INT_160_01_red_base_31e74e7.txt` / `X01_INT_160_01_green.txt` (new test file on baseline / candidate).

## 2. INT-160-02 — GUI inventory; Scale Development workspace

- `tests/test_v160_infra2_gui_inventory.py::test_INT_160_02_inventory_is_inherited_19_plus_registered_workspaces`:
  the inherited 19 sections (written out from the v1.5.1 build) unchanged and in order, every other section exactly a
  GUI_PAGES title at its anchor (`SECTIONS == extensions.sections(INHERITED_19)`), sidebar / stack / page identity and
  the Go menu. Future registered pages need no test edit.
- Superseded `== 19` pins, kept as historical checks of the inherited subset (19 non-registered sections) plus
  `count == 19 + len(registered)`: `tests/test_gui.py::test_sidebar_sections`,
  `tests/test_acceptance_workflow.py` (the STEP 1 assertion of its workflow test). No other `== 19` section pin exists
  (grep of tests / src / qa; kit and ATA GUI code look sections up by name).
- D02: registered workspace **"Scale Development"** (`extensions/ws_infra.py` GUI_PAGES, anchor "Exploratory Data
  Analysis" — not after "Dataset Explorer", because `tests/test_a4_assistant.py` pins "Guided Assistant" directly after
  it) = `gui/pages/scale.py:ScaleWorkspace` with tab "Score definition" (the infra `ScalePage`, unchanged), as the roster
  `gui_surface` names it. **My call:** the Dataset Explorer keeps its "Scale scoring" tab, now a shortcut
  (`ScaleShortcut`: explanation + "Open Scale Development" via `state.open_preconfigured`) — one editor / preview per
  project, and infra's `test_D01_gui_explorer_has_lineage_and_scale_tab` (last tab "Scale scoring") still holds.
- `docs/v1.6.0/EXTENDING.md` Workspaces section: inventory rule, anchor caveat, window-width check.
- Test `::test_INT_160_02_D02_scale_development_workspace_and_explorer_shortcut`.

## 3. SX151-KL-01 — collapsed-level notice in the Missing Data workspace

`gui/pages/missing_data.py`: the selected imputation set's details (`set_info`) append
`read_time_notices.collapsed_level_notices(s.manifest, s.original)` as bold notices (`_set_notices`); nothing stored
changes. Tests `tests/test_v160_infra2_kl01.py` (2): the genuine v1.5.0 format-3 fixture
(`tests/fixtures/v151/store_v150_format3`) re-sealed as a NEW set whose `.id` level set no longer lists one observed
category (level count kept so the stored level indices stay valid) (the
v1.5.0 KL-01 shape) → notice names the category; the genuine set → no notice (adverse control); trust roots and
manifests unchanged; no false notice on the genuine fixture. Oracle: observed categories recomputed with pandas from
the set's original frame.

## 4. Roster ids

`docs/v1.6.0/binding/gen/roster_b.py`: six rows appended LAST (every earlier row keeps its position; the regenerated
CSV equals the committed one plus 6 lines — prefix byte-identical, checked with `cmp`): `D01.derive.refuse.unknown_source`,
`D01.derive.refuse.cancelled`, `D02.refuse.invalid_definition`, `D02.flag.inconsistent_scoring`,
`D02.flag.all_missing_item`, `D03.refuse.invalid_spec` (ids as declared in `extensions/ws_infra.py`). `gen/make.py`
wrote to the bind worktree's absolute path; it now writes next to `gen/` (any worktree regenerates its own copy).
Before the change the generator reproduced the committed CSV byte for byte. 632 rows (was 626).
`tests/test_v160_infra_hooks.py` (infra's workstream test) now expects 26 A-owned D ids (20 + 6).
**Integrator:** `binding/CONTRACTS.md` line 8 and `WS_BIND_NOTES.md` still say 626 rows (bind docs, not edited).

## 5. OWN-151-07 (v1.5.1 registers)

`docs/v1.5.1/make_registers.py` (regenerated; before the change the generator reproduced all seven CSVs byte for byte):
- decision register: new OWNER_DECISION row OWN-151-07; INT-151-12 `owner_disposition` ACCEPTED, date 2026-12-14,
  evidence "ratification: OWN-151-07" (`RATIFIED_BY`); new OWNER_RATIFICATION rows SX151-PRIV-OBS-01, SX151-KL-01,
  SX151-KL-02 (ACCEPTED, "ratified as recorded"; KL-01 outstanding: v1.6 notice, KL-02: CF-28 option carried). The
  `status` column of INT-151-12 keeps PROPOSED_PENDING_OWNER_RATIFICATION (publication-time value pinned by
  `test_V151_docs_decision_register`, as the close workstream did for OWN-151-06).
- defect register: the three disclosures keep their publication-time status DISCLOSED_PENDING_OWNER_REVIEW, gain
  `decision_ids` OWN-151-07 and `qualification_pending` "none (owner-ratified as recorded, OWN-151-07, 2026-12-14)".
- Not changed (hand-written records): `Final_Acceptance_Record_v1.5.1.md` / `Final_Release_Acceptance_Checklist_v1.5.1.md`
  still say "INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 / -02 still pending" — integrator-owned records; propose a
  one-line addendum.
- `tests/test_v151_docs.py`: see test results.

## 6. OWN-160-14 — repository privacy going forward

The identifier is read only from the private identity file (`allowed_folders`), never written to any committed file,
message or these notes. Scans run with `tools/v160_closeout/scan_identifier.py` 1.0.0.

Tree before (31e74e7, every tracked file, 2223): hits in exactly the 7 known files (2 v1.3.4 fixtures, `tests/test_v134.py`,
4 v1.4.0-alpha kit result ZIPs, member `artifacts/57/projects/p57.sxp`).

(a) **Sanitized replacement fixtures** `tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test50S_Reproducibility.sxp`
and `StatExplore_Test52S_Persistence.sxp` (new ids 50S / 52S; generator `make_sanitized.py`, `SANITIZATION_LEDGER.csv`,
`SHA256SUMS.txt`): only the user-folder prefix of the stored import path (meta `source`) is replaced
(`C:\Users\<withheld>\OneDrive\Documents\` → `C:\StatExplore\fixtures\`, file names kept), then VACUUM; every other
table row and meta key is identical (checked by the generator and independently by the tests); scanner: parent ≥ 1 hit
(positive control), child 0. Tests switched to them (not kit pins): `tests/test_v134.py` (4 uses),
`tests/test_v134_gui.py` (3), `tests/test_v135.py` (2), `tests/test_b3_val.py` (2 parametrize ids — node ids change:
`...[v134/StatExplore_Test50_Reproducibility.sxp]` → `...[v160/OWN160_14_sanitized/StatExplore_Test50S_Reproducibility.sxp]`,
same for 52D → 52S), `tests/test_v150_migui_persist.py` (FIX).
Kept on the originals (acceptance-kit pins, kit workstream): `packaging/acceptance_kit/fixtures_SHA256SUMS.txt`,
`src/statexplore/acceptance/contract.py` / `cases.py` / `cases_a6.py`, `tests/test_v136.py` (kit run against the pinned
SUMS), `tests/test_a6_ata.py` (A6), `tests/test_a7_acceptance.py` (contract names), and one block of
`tests/test_v134.py::test_audit_record_roundtrip_and_refusals` (the inherited privacy check on the original bytes).
**Kit workstream (K):** ship 50S / 52S in the v1.6 kit under new fixture ids (new kit contract version; A6 / 57 / 59 /
D cases and `fixtures_SHA256SUMS.txt`), then switch the remaining tests above and `git rm` the two originals (the gate's
declared residual list then becomes empty).

(b) `tests/test_v134.py`: the identifier literal is gone. `test_audit_record_roundtrip_and_refusals` now runs on the
sanitized 52S fixture and checks that no folder of the stored import path reaches the audit (raw and JSON-escaped); the
inherited check is kept unchanged on the original fixture: the user folder is read from the fixture's stored path
(`PureWindowsPath(...).parts[2]`) and asserted absent from the audit text — the same assertion as before, without the
literal.

(c) **4 v1.4.0-alpha kit result ZIPs: removed from the tree** (least disruptive: no new 64 MB of derivative bytes, no
test or record depends on them, git history keeps them; a derivative would have to withhold the binary p57.sxp member
anyway). Ledger `docs/v1.6.0/closeout/privacy/REMOVED_FROM_TREE.csv` (path, SHA-256, size, member count, member
SHA-256 of p57.sxp, retrieval `git show 31e74e7:<path>`), and a note `ARCHIVE_REMOVED_OWN-160-14.txt` in each of the
four folders. The Acceptance_Summary / logs beside them still name the archives (historical text, unchanged).

(d) **Gate** `tools/v160_closeout/identifier_gate.py` 1.0.0 (reuses `scan_identifier.Scanner`: nested ZIPs, names,
comments, UTF-8 / Latin-1 / UTF-16, zlib / gzip / bz2 / xz streams, SQLite raw pages incl. free pages): `--list`,
`--tracked <repo>`, explicit assets; exit 1 on any hit, 0 only when every asset was read and clean, 2 on an empty list /
unreadable asset (fail closed); `--expect-residual` for the declared kit originals (a clean declared residual also
fails); masked report (`--report`). `--self-test`: synthetic identifier in a SQLite project inside a nested ZIP, UTF-16
text, plain text, a deleted row left in a free page, a ZIP member name; clean ZIP / SQLite controls; gate rules.
Tests `tests/test_v160_infra2_privacy_gate.py`. **Kit / release check (K, PF129):** run
`identifier_gate.py --identity-file <private> --list <every v1.6 public asset>` (portable, kit, evidence, runner,
source ZIP, ATA kit, PF library, derivatives) with no `--expect-residual` before publication; for the source ZIP of
v1.6.0 the residual list must be empty (see (a)), otherwise the source ZIP still carries the two kit fixtures.

Not done (owner decision OWN-160-14 says so): git history and old source ZIPs unchanged.

## 7. Other open items of WS_INFRA_NOTES

Open items 1, 2, 4 are closed above (CF-01 by INT-160-01; workspaces; collapsed-level notice). Item 3 (typed schema
0.12 only for new kinds) is a recorded design decision; item 5 (full suite) is the integrator's. The X04 ATA runtime
extension and the kit cases are the kit workstream's. Nothing else small and infra-only is open.

## Files touched outside my new files (merge risk)

`core/numfmt.py` (export profile section, `_active()` in the 7 formatter entry points), `export/exporters.py`
(`write_docx` / `_write_docx` / `write_pdf`), `gui/widgets/report_view.py` (`export_text`), `gui/preferences.py`
(appended legacy-export keys, `apply_display_policy`), `gui/widgets/precision.py` (layout + legacy checkbox),
`gui/pages/missing_data.py` (`_set_selected` + `_set_notices`), `gui/pages/scale.py` (appended classes),
`gui/pages/dataset_explorer.py` (tab content), `extensions/ws_infra.py` (GUI_PAGES), `docs/v1.6.0/EXTENDING.md`,
`docs/v1.6.0/binding/gen/{make,roster_b}.py` + `ROUTE_ROSTER.csv`, `docs/v1.5.1/make_registers.py` + 2 CSVs; inherited
tests edited as listed (supersession / fixture switch). Workstreams that add GUI pages: nothing to edit any more.
