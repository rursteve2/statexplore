# v1.6.3 route exposure: AUD162-001 and AUD162-002

Source: `dev/v163` 9486eefb + TIME branch fix 08dc7caf (fix 86f493f1 for both findings included). Line numbers are for
08dc7caf. Tests are in `tests/test_v163_time_audit.py` (TA) and `tests/test_v163_aud162.py` (A162). Logs:
`E:\sx_v163_work\ev\time\after_branch.log` (28/28 pass) and `before_dc386fb.log` (16/28 fail on the published build).

## AUD162-001: relative / clock-dependent dates and origins under the Date / time coding

| Route | Reachability (file:line) | Test / probe | Result |
|---|---|---|---|
| API | `TimeCoding.validate` origin check `core/structure.py:381`; value check `_fixed_timestamp` `core/structure.py:317`, called per value in `_encode_datetime` `core/structure.py:418-478`; used by `inspect` `analysis/structure_checks.py:124-136`, `long_to_wide` `core/structure.py:549`, `wide_to_long` `core/structure.py:123` | TA `test_TIME_05_now_today_time_only_partial_refused_across_clocks_and_timezones` (fresh interpreters, three TZ settings, > 1 s apart), `test_TIME_05_malformed_all_missing_and_fixed_origin_repeats`, `test_TIME_01_*`, `test_TIME_02_csv_ambiguous_*`; A162 origin / value cases | Typed refusal `d03.reshape.invalid_spec`, identical across runs and clocks. Baseline accepts "now" (fails). |
| GUI | Mixed & Longitudinal page button -> `MixedPage._inspector` `gui/pages/mixed.py:1048-1056` -> `LongitudinalInspectorDialog`: free-text origin `gui/longitudinal_dialogs.py:43`, coding built and validated `:89-105`, inspect `:120`, long -> wide `:133` | TA `test_TIME_14_inspector_dialog_repeated_refusal_then_valid_and_no_cancellation` (offscreen): XLSX text "now" twice and origins now / today -> "Refused:"; then a valid workbook gives the same report before and after refusals | REACHABLE from the GUI; now refused. This was the review's reproduction route. |
| Restored project | Reopen restores data and the provenance list as stored (`core/project.py:401-418`); no code rebuilds a `TimeCoding` from saved provenance or re-encodes on open (grep: `TimeCoding(` outside `core/structure.py` only in the inspector dialog and acceptance kits) | TA `test_TIME_13_save_reopen_autosave_reexport_identical` (save, reopen, autosave recovery, restore_long after reopen) | A reopened dataset with "now" text reaches the encoder only via the inspector again, where it is refused. No replay path. |
| Generated code | No R code generator emits a time coding; datetime columns are exported as ISO text (`analysis/session.py:227-229`) and read as character (`rbridge/codegen.py:117`); no `Sys.time` / `Sys.Date` / `as.POSIX*` / `as.Date` / `strptime` in `src/statexplore` | TA `test_TIME_12_exported_datetime_text_keeps_offsets_and_no_clock_in_generated_r`; `test_TIME_11_TIME_12_fit_sample_and_fresh_rscript_bundle_and_oracle` (fresh Rscript) | Not exposed: R never resolves a date against the clock. |

## AUD162-002: declared Date / time coding accepted numeric schedules in wide_to_long

| Route | Reachability (file:line) | Test / probe | Result |
|---|---|---|---|
| API | `wide_to_long` with `ReshapeSpec.time_coding` `core/structure.py:114-123` (declared values validated), mixed-type sort `:145-150` (typed refusal), stored-column read-back `:177-189` | TA `test_TIME_09_numeric_or_mixed_schedule_under_date_coding_refused_before_write`, `test_TIME_09_valid_iso_and_numeric_schedules_replay_identically_uncoded_labels_kept`; A162 `test_AUD162_002_*` | Refused before any dataset is returned; ISO schedules replay identically. |
| GUI | The only GUI wide -> long is `ReshapeDialog._ok` `gui/pages/mixed.py:102-110` (opened at `:1035`): it builds `ReshapeSpec(id_var, measures, time_values, time_name)` and never passes `time_coding`; the time values are floats or plain text. The mixed-model specification has no time-coding field (`MixedSpec`, `analysis/mixed.py:151`), and the mixed-page time selector skips datetime columns (`gui/pages/mixed.py:413`). | TA `test_TIME_11_gui_scope_mixed_page_and_reshape_dialog_supply_no_date_coding` (offscreen: "0, 7" -> numeric, "2020-01-01, 2020-01-08" -> text labels, recorded `time_coding` None; `time_coding` not a `MixedSpec` field; date column absent from the time selector) | NOT REACHABLE from the GUI. |
| Restored project | Provenance (with `time_coding`) is stored and restored as data only (`core/project.py:390-418`); nothing replays `wide_to_long` from it | TA `test_TIME_13_save_reopen_autosave_reexport_identical`, `test_TIME_13_reshaped_schedule_of_date_or_numpy_values_saves_and_reopens` | Not exposed. (A related save crash for date / numpy schedules, TIME-D2, was found and fixed.) |
| Generated code | Reshape is never exported to R; the fit uses the stored long column (numeric time required for continuous time, `analysis/mixed.py:345-346`) | TA `test_TIME_11_TIME_12_fit_sample_and_fresh_rscript_bundle_and_oracle` | Not exposed. |

**AUD162-002 supported-route exposure conclusion.** Confirmed: AUD162-002 is reachable only through the source API
(`wide_to_long` called with an explicit `time_coding`). The supported GUI routes (wide -> long dialog, mixed-model page)
never supply an explicit time coding, a restored project never replays it, and generated R never contains it. No
fitted-model impact is reachable from the GUI. The review's statement "the mixed-model GUI does not supply that explicit
coding" is confirmed by code trace and by an offscreen test. Severity proposal: P3 for the shipped exposure (API-only),
the proposed P2 retained only if the owner counts the public API as a supported route; fixed by 86f493f1 either way.

**AUD162-001 conclusion.** GUI-reachable (longitudinal inspector, the review's reproduction); proposed P2 stands;
fixed by 86f493f1 and verified on all four routes.
