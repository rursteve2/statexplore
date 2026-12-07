# Workstream E (GUI) — alpha.6 notes

Scope: EXT-A5-05 (responsive UI), REQ-06 (favourites / recents / keyboard / project isolation / persistence), and the
isolated-profile option (directive section 6, safe install / upgrade / rollback). No statistical code was changed.

## EXT-A5-05 — responsive UI (P2)

**Status: fixed pending verification** (offscreen geometry at simulated scale factors; the owner's real display at
100 / 125 / 150 % is still to be checked).

What changed
- `gui/widgets/layout.py`: `PanelSplit` (responsive list / options / result splitter), `FlowLayout` (button rows that
  wrap), `main_splitter()`, `wrap_words_only()`.
  - The result pane is never collapsible and never narrower than 360 px or what its own controls need (kept in step
    with its content, so no control is clipped); list / options panes are collapsible and scroll (a pane that did not
    scroll is put in a section scroll area), with a 300 px minimum for scroll panes (horizontal scrolling below).
  - Automatic layout: on every resize the list / options panes get their designed width but never more than leaves the
    result pane 50 % of the page (Guided Assistant 40 %, Analysis Builder 45 %). After a user drag the user's sizes are
    kept; View > Reset panel layout returns to the automatic layout.
  - Read-only rich-text views wrap at word boundaries only (Qt's default also breaks inside words): narrow tables
    scroll horizontally instead of wrapping character by character.
- `gui/main_window.py`: one table (`PANEL_PAGES`) registers the 12 pages with a list / options / result layout (no
  per-page code); View menu + always-visible menu-bar buttons: Navigation (Ctrl+B), Options (Ctrl+Shift+O), Expand
  results (Ctrl+Shift+M: sidebar and options hidden, follows page changes, toggles back), Reset panel layout; Go menu
  with every page (reachable with the sidebar hidden); compact sidebar (220 px, smaller padding) below 1400 px window
  width; long page titles (dataset path) wrap instead of widening the window; `show_fitted()` starts maximized when the
  default size does not fit the screen (used by `__main__`).
- `gui/widgets/result_actions.py`: the Analysis Builder action row wraps (was the main cause: 6 buttons forced the
  options pane to 551 px).
- Small layout-only edits: `pages/discovery.py` (candidate action row -> FlowLayout, 2 lines), `pages/r_console.py`
  (two tool rows -> FlowLayout), `pages/reports.py` (format check boxes -> FlowLayout).

V134-017 (Discovery minimum width 1289 px) reconciled: the window minimum is now 1070 px (wide sidebar) / 1020 px
(compact sidebar) and 572 px high; the V134-017 test (`min_w <= 1366` at 1 / 1.25 / 1.5 / 2) passes unchanged.

Geometry (offscreen, fonts from C:\Windows\Fonts; logical px; result pane = main splitter's result width; base =
alpha.6 start commit = alpha.5 layout):

| size (scale) | code | window min WxH | window fits | clipped pages | result pane px: Asst / EDA / Studio / AB / Screen / RD / AMD / Comp / Valid / Mixed / Survey / Teach |
|---|---|---|---|---|---|
| 2560x1440 (1) | base | 1289x744 | yes | - | 253 / 1533 / 1814 / 1105 / 1463 / 1873 / 1485 / 1452 / 1485 / 1485 / 1485 / 1485 |
| 2560x1440 (1) | new | 1070x572 | yes | - | 1484 / 1884 / 1814 / 1580 / 1764 / 1864 / 1784 / 1764 / 1784 / 1784 / 1784 / 1784 |
| 1920x1080 (1) | base | 1289x744 | yes | - | 181 / 1096 / 1174 / 756 / 1046 / 1233 / 1061 / 1038 / 1061 / 1061 / 1061 / 1061 |
| 1920x1080 (1) | new | 1070x572 | yes | - | 844 / 1244 / 1174 / 940 / 1124 / 1224 / 1144 / 1124 / 1144 / 1144 / 1144 / 1144 |
| 1536x864 (1.25) | base | 1289x744 | yes | Analysis Builder | 138 / 833 / 790 / 372 / 760 / 849 / 790 / 789 / 780 / 780 / 780 / 780 |
| 1536x864 (1.25) | new | 1070x572 | yes | - | 488 / 860 / 790 / 556 / 740 / 840 / 760 / 740 / 760 / 760 / 760 / 760 |
| 1280x720 (1.5) | base | 1289x744 | NO (1289x744) | Analysis Builder | 110 / 602 / 543 / 220 / 608 / 697 / 638 / 691 / 628 / 628 / 628 / 628 |
| 1280x720 (1.5) | new | 1020x572 | yes | - | 405 / 654 / 584 / 455 / 534 / 634 / 554 / 534 / 554 / 554 / 554 / 554 |
| 1366x768 (1) | base | 1289x744 | yes | Analysis Builder | 118 / 679 / 620 / 220 / 608 / 697 / 638 / 691 / 628 / 628 / 628 / 628 |
| 1366x768 (1) | new | 1020x572 | yes | - | 440 / 740 / 670 / 494 / 620 / 720 / 640 / 620 / 640 / 640 / 640 / 640 |
| 1093x614 (1.25) | base | 1289x744 | NO (1289x744) | Analysis Builder | 110 / 602 / 543 / 220 / 608 / 697 / 638 / 691 / 628 / 628 / 628 / 628 |
| 1093x614 (1.25) | new | 1020x572 | yes | - | 360 / 467 / 454 / 371 / 413 / 447 / 448 / 413 / 413 / 413 / 413 / 413 |
| 1280x720 (1) | base | 1289x744 | NO (1289x744) | Analysis Builder | 110 / 602 / 543 / 220 / 608 / 697 / 638 / 691 / 628 / 628 / 628 / 628 |
| 1280x720 (1) | new | 1020x572 | yes | - | 405 / 654 / 584 / 455 / 534 / 634 / 554 / 534 / 554 / 554 / 554 / 554 |

Tests (`tests/test_a6_gui.py`): `test_ext_a5_05_every_page_fits_and_results_keep_their_width` (6 sizes / scales,
subprocesses with QT_SCALE_FACTOR; red on the alpha.5 code at all 6: Analysis Builder clipped at 1536x864, window
1289x744 at 1280x720, Guided Assistant result 138-253 px), `..._toggle_buttons_shortcuts_and_expanded_results`,
`..._keyboard_shortcuts_reach_the_actions`, `..._every_page_reachable_without_the_sidebar`,
`..._user_layout_is_kept_and_reset_restores_the_automatic_layout`, `..._results_scroll_instead_of_breaking_words`,
`..._action_rows_wrap_instead_of_widening_the_panel`, `..._accessible_names_and_focus`.
Export consistency: layout code does not touch results, tables, exports or reports.

Remaining for the owner (real display): physical DPI at 100 / 125 / 150 % (offscreen QT_SCALE_FACTOR is a simulation),
window maximize / snap behaviour, real mouse dragging of splitter handles, screen-reader announcement of the new menu
bar buttons, and the font actually used on Windows (offscreen screenshots use a fallback font).

## REQ-06 — favourites, recents, keyboard / accessibility, project isolation, save / reopen (Studio part)

**Status: fixed pending verification.**
- Studio recent plots changed the project without marking it changed: a drawing added to the history (and removing a
  recent plot) was lost unless something else was saved. Both now mark the project changed, so the history is saved
  with the project (`pages/studio.py`, `_remember_recent` / `remove_saved`).
- The chosen list (Saved / Favourites / Recent) is a user preference kept across sessions (profile settings).
- The Favourite button disabled for recent plots now states why (tooltip), with its shortcut.
- Saved / favourite / recent plots live in the project (`project.settings["viz"]`): verified to survive save / reopen
  and not to appear in another project. Analysis Builder favourites / recents are per-user (profile) preferences, by
  design (W1.09 B-09), verified separate per profile.
- Tests: `test_req_06_studio_saved_favourites_and_recents_survive_save_and_reopen_per_project`,
  `test_req_06_drawing_a_plot_records_it_as_recent_and_marks_the_project_changed`,
  `test_req_06_studio_list_choice_and_keyboard` (Ctrl+D, Delete, accessible names),
  `test_req_06_builder_favourites_and_recents_persist_per_profile_not_per_project`.
- Owner decision (minor): drawing a plot now marks the project as changed (closing asks to save). This is what makes
  the recent-plot history persist; the alternative is a history that is only kept when the project is saved anyway.

## Isolated profile (directive section 6: install / upgrade / rollback with isolated profiles)

**Status: fixed pending verification.**
- `core/profile.py`: `STATEXPLORE_PROFILE_DIR` or `--profile <dir>` / `--profile=<dir>` (parsed in `__main__` before
  everything else; a missing directory is refused with exit code 2, also without stderr in the windowed build).
- `gui/settings.py: app_settings()`: the only place that creates the application's QSettings. With a profile:
  `<dir>\settings.ini` (INI); without: `QSettings("StatExplore", "StatExplore")` exactly as before (same registry keys).
  Replaced in `gui/state.py`, `pages/discovery.py` (2), `pages/mixed.py`, `widgets/variable_selector.py`.
- With a profile: recovery `<dir>\recovery`, console-import snapshots `<dir>\snapshots`, R user library root `<dir>`,
  log `<dir>\statexplore.log`. STATEXPLORE_RECOVERY_DIR / STATEXPLORE_USER_LIB_ROOT keep precedence. Without a profile
  every path is unchanged.
- Tests: `test_profile_settings_recovery_snapshots_and_user_library_stay_in_the_profile` (a window session writes
  nothing to a patched %LOCALAPPDATA%), `test_profile_precedence_and_default_unchanged`,
  `test_profile_command_line_argument`, `test_profile_missing_directory_is_refused_without_stderr`,
  `test_profile_every_settings_object_comes_from_the_factory` (no other module constructs a QSettings).
- `tests/conftest.py`: a session-wide isolated profile for every test and every process a test starts, so the test
  suite no longer reads or writes the user's registry settings (lessons: QSettings in tests).
- Usage for the owner's upgrade test: `StatExplore.exe --profile D:\SX_test_profile` with copied projects; the normal
  installation's settings and recovery folder are untouched.

## Files touched outside gui/main_window.py and gui/widgets (merge-conflict risk)

- `pages/studio.py` (B): 4 small hunks in the saved / recent plots code and the list-choice combo.
- `pages/discovery.py` (C): `_settings` / `_qsettings` (factory, 2 x 2 lines) and the action row (FlowLayout, 3 lines).
- `pages/mixed.py` (D): settings factory (2 lines).
- `pages/r_console.py`, `pages/reports.py`: FlowLayout rows.
- `core/persistence.py`, `core/console_import.py`, `rbridge/package_manager.py`, `__main__.py`: profile paths.
- `tests/conftest.py`: one autouse fixture appended.
