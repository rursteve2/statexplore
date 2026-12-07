# Alpha.6 workstream A (integrity): notes

Branch `a6/integrity`. Tests: `tests/test_a6_int.py` (one section per ID), plus the updated existing tests named below.

## EXT-A4-07 (P1, reopened) — fixed pending verification

**Contract** (module text of `src/statexplore/core/binding.py`): `verify_result` returns `verified` only when every
required identity is PRESENT and exact; absence is never agreement.
- Missing script SHA-256 in the analysis provenance (key absent, `None` or `""`) is `unverifiable` (alpha.5: `verified`).
  A different one is `mismatch`.
- Sample: the analysed-row fingerprint AND an analysed n (`n_used`, else the fit identity's n) must be recorded.
- Stored plot data with status `ok`: binding result id, rows (required) and plot `n` == `n_used` (required; differ ->
  `mismatch`, missing -> `unverifiable`; 3 == 3.0).
- `origin_identity`: an expected part (rows / response / design / groups / n) that the fit does not record is
  `unverifiable` (alpha.5: either ignored (n) or `mismatch`); a different one stays `mismatch`.
- `binding`: must be complete with non-empty rows, data identity, identity schema, script fingerprint and a non-None
  `n_used`.
- New keyword `sample=` with `sample_metadata(result)` (schema 1: n, rows, fit identity, content / view identity,
  identity schema, partition identity = `values["partition_identity"]` when recorded). Every field compared exactly;
  missing n / rows / data identity in the expected record -> `unverifiable`. This is the core check for the direct
  table helper (survey / validation table payloads).
- Signature backward compatible (keyword added only); `checked` count per call shape unchanged (3 with no optional
  argument when plot data exist; 5 with `binding` + `dataset`, as ATA-205 freezes; 7 with all four).

**Callers I own**
- Export (`export/exporters.py`): a `mismatch` still refuses the whole export before anything is written; non-verified
  results are labelled in `bundle_inventory.json` notes. The runnable reproduction stays gated by
  `export/historical.resolve`, which now refuses a MISSING script fingerprint with its own reason ("no script
  fingerprint ... recorded") instead of a misleading "script differs". Results that record no analysed rows (plots,
  descriptives) are `unverifiable` for the Studio but keep their exact reproduction (script + data SHA proven by
  `resolve`).
- AMD Visualize Model (`gui/pages/discovery.py::stored_full_analysis`): only a VERIFIED stored analysis is used
  (alpha.5: anything not `mismatch`); an unverifiable one is skipped and the user is offered the explicit new fit.
- Comparison: `analysis/comparison.py` / `gui/pages/comparison.py` refit from model specifications (descriptor
  identity check); they never transfer a stored result, so no binding call applies. Stored-result overlays
  (`viz/multi.py`, EXT-A5-01) are workstream B / C.
- Survey / validation table identity: core provides `sample_metadata` + `verify_result(sample=...)`; adoption in
  `viz/tables.py` is workstream B. No result kind records `partition_identity` yet (EXT-A4-21, workstream C).

**For workstream B (Studio) / F (ATA)**: `viz/binding.verify_binding` calls the shared verifier, so stored results
without a script fingerprint, without plot n or with incomplete expected identity are no longer drawn (intended).
`acceptance/cases_a5.py` and `ata_pilot.py` / `pilot_worker.py` verdicts are unchanged for their cases (genuine lm:
verified with 5 checks; tampered plot rows / binding n: mismatch with the same problem prefixes; identity schema 3:
unverifiable; changed data: mismatch) — checked with genuine fits (`test_ext_a4_07_genuine_current_fits_*`).

**Tests**: `test_ext_a4_07_missing_script_hash_is_unverifiable_never_verified` (red on alpha.5),
`_changed_script_fingerprint_is_a_mismatch`, `_valid_control_is_verified_with_stable_check_counts`,
`_sample_n_and_plot_binding_must_be_complete`, `_expected_fit_identity_must_be_present_and_equal`,
`_changed_data_is_a_mismatch_and_data_without_identity_unverifiable`, `_changed_sample_metadata_is_a_mismatch` (x7:
n, rows, fit identity, content, view, identity schema, partition), `_incomplete_sample_metadata_is_unverifiable`,
`_incomplete_consumer_binding_is_unverifiable`, `_export_writes_no_reproduction_for_an_unverifiable_result`,
`_visualize_model_skips_an_unverifiable_stored_analysis`, `_historical_project_loads_displays_and_is_unverifiable`
(v1.0 project: 4 results load and render), `_genuine_current_fits_are_verified_and_lose_it_without_script_hash` (x6,
real R: lm, logistic, Poisson, t, one-sample t, one-way ANOVA), `_genuine_mixed_model_fit_is_verified`. Updated:
`test_a5_integrity._bound_result` (plot data carries its n, as every genuine one does), `test_a4_viz::
test_visualize_model_uses_the_stored_full_analysis` (bound results; an unbound newer one is skipped).

## EXT-A5-03 (P2) — fixed pending verification

- `core/typed_result.py`: schema **0.10** (`sx-typed-result/0.10-provisional`); `SCHEMA_09` stays readable.
  0.10 layout: every lm prediction interval carries `status` and `review` (None for a result computed before the
  per-point screens; never an invented status), so the layout no longer depends on the vintage of the result.
- Explicit 0.9 reader `_as_schema_09`: the keys are present iff the result recorded the screens — the exact rule
  covering both genuine 0.9 layouts (3fe9a94 .. alpha.4 without screens; alpha.5 with them). A 0.9 record that omits
  screens its result recorded is refused; a record labelled 0.4 - 0.8 for a result with screens is refused (that
  version had no reader for them). Older projections drop the keys.
- Genuine fixtures generated by running fits: `tests/fixtures/a3/rfde7ec8/fde7ec8_records.json` (0.10, 48 results,
  every typed kind + `lm_pi_extrapolated` with `review_recommended`; SHA-256 `48d48234…5e29`; generator run under a
  `git archive fde7ec8` export) and `tests/fixtures/a3/r8d0a0c6/8d0a0c6_records.json` (genuine alpha.5 0.9 records
  with status / review; `git archive 8d0a0c6`; SHA-256 `472c096c…b830`). Per-kind layout fingerprints recorded for 0.10
  (only `lm` differs from 0.9; `lm_pi_extrapolated` new); AUD16 union fingerprint for 0.10 added.
- Tests: `test_ext_a5_03_new_schema_version_with_pinned_layout_fingerprint`, `_genuine_current_fit_records_carry_
  status_and_review`, `_edited_status_or_review_is_refused` (x4), `_alpha5_09_records_remain_immutable_and_readable`,
  `_result_without_screens_types_none_never_an_invented_status`, `_live_fit_status_review_round_trip_through_project`
  (real R; project save / reopen); `test_alpha3_audit18` / `_audit16` updated for 0.10 (fixture map, HISTORIC).

## EXT-A5-06 (P2 provisional, suspected) — fixed pending verification (product-limited, confirmed)

**Reproduction** (Windows Python 3.11.1 of the build venv, `LongPathsEnabled` = 0 on this machine; parents with spaces
and 5-8 nested folders, E: drive; full export xlsx / docx / pdf / R / py of one result):

| destination folder length | alpha.5 code | alpha.6 code |
|---:|---|---|
| 100 / 130 / 143 | ok (longest file 195 / 225 / 238) | ok (same) |
| 144 | (not run) | refused: longest file 260 > 259, "at most 143" |
| 150 | ok (longest 245: refusal route) | refused (the runnable route would need 266) |
| 170 | `FileNotFoundError [Errno 2]` on a 270-character stage file | refused before writing |
| 180 / 210 | `[WinError 206] filename too long` | refused before writing |
| 190 / 220 / 240 | `[WinError 3] path not found` | refused before writing (folder limit 247) |

No leftovers in either version (the stage cleanup worked); alpha.5's failure was an uncontrolled raw OS error. The
self-test failure at a ~284-character path is the same product limit, triggered by the harness's long TEMP
(`mkdtemp()` + `export\statexplore_export_<stamp>\<title>_<id>\<title>_<id>_manifest.json`).

**Change** (`export/bundle.py`): `path_limit()` asks Windows whether THIS process may use long paths
(`RtlAreLongPathsEnabled`, BOOLEAN restype declared; machine policy only read, never changed): None = no limit, else
259 for files / 247 for folders. The transaction refuses with `PathTooLongError` (an `ExportError`) before anything is
created: at construction for the folders and every planned path (`export_transaction(..., planned=...)`,
`exporters.planned_paths`), and per file in `tx.path()` as a backstop (the stage is then removed and verified). The
message gives the needed length, the limit and the longest usable destination length. `StagedFolder` (Studio exports)
checks its folders before creating them. The self-test prints the measured destination length, the path limit and the
longest exported path.

Tests: `test_ext_a5_06_too_long_destination_is_refused_before_anything_is_written` (red on alpha.5: raw
FileNotFoundError), `_boundary_measured_both_sides` (usable length exports with all paths <= 259; +1 refused),
`_unplanned_long_file_is_refused_and_the_stage_removed`, `_staged_folder_and_parent_preflight`,
`_path_limit_reads_the_process_capability_only`. Not done: a native frozen-exe self-test (integrator builds).

## AUD23-04 (owner decision 2) — fixed pending verification

- `tools/sanitize_public_fixtures.py` (names found in the originals, never printed or written): equal-length
  placeholders for every user-folder name in `Users<sep><name>` paths; refuses if a name occurs in any other form.
- `tests/fixtures/v1_0_project.sxp`: derivative in place (19 replacements; SQLite integrity ok; identical to alpha.5's
  public-source derivative): `208f6d19…8d51` -> `b8d8fbc0…6399`.
- `docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip` removed from the tree (history
  keeps it); new `…033106.public-1.zip` (`7f65ed90…98c8` -> `bb0a2f3c…5b82`): 24 replacements in 24 members (23 owner
  temp paths + one data-source path of a SECOND user folder inside the nested case-57 project, found while checking),
  member names / order / timestamps / compression kept, internal SHA256SUMS updated, `PUBLIC_DERIVATIVE_NOTE.md`
  member with per-member original / derivative hashes. Public note: `docs/v1.3.6/acceptance/PUBLIC_DERIVATIVE_NOTE.md`.
- Originals: `E:\sx_a6_work\private_originals\` with `MAPPING.txt` (hashes and version only).
- Build privacy check on both derivatives: clean; positive control (original) hits.
- Tests: `test_aud23_04_public_derivatives_are_pinned_and_documented`, `_no_user_folder_name_remains_in_any_form`,
  `_archive_derivative_keeps_structure_and_its_checksums_verify`, `_sanitizer_is_equal_length_and_refuses_other_forms`,
  `_project_fixture_integrity_and_identical_content_apart_from_the_paths`; compatibility: `test_backward_compat`,
  `test_w1_09_persistence`, `test_alpha3_audit2_3`, `test_a5_integrity` (AUD22-06 / AUD23-01 / 02) pass.
- Not changed: `docs/a5/PRIVACY_AND_EVIDENCE_HYGIENE.md` and older registers still describe the pre-decision state
  (frozen alpha.5 docs; the integrator's register should point to this note).

## Cross-platform typed records (directive §5) — known open for records of 0.9 and older; fixed for 0.10

- Reproduced exactly on Linux (WSL, glibc 2.43, Python 3.14, same numpy / pandas / scipy versions): **48 / 135**
  genuine historical records refused, all 135 accepted on Windows. Cause: `verify_stored` compares the stored record
  with a fresh derivation EXACTLY; the derivation computes a few values in Python with the C library — `log10(p)`
  (hypotheses 31 fields, assessment 24) and the Fisher-z `atanh` interval scale (9) — whose last bit differs between
  Windows UCRT and glibc (e.g. -0.167803006676421 vs -0.16780300667642103).
- Fix that keeps exact identity: from 0.10 those values (and `log`, squared GVIF) come from `core/typed_math.py`
  (libmpdec decimal at 40+ digits, one final rounding): identical bits on every platform (pinned in
  `test_xplat_derived_values_are_platform_independent_from_010`; the same hex values were produced on Linux). All 48
  genuine 0.10 records verify on Linux (0 refused). No tolerance was added; schemas unchanged.
- Records of 0.9 and older are re-derived with the C library they were made with (`typed_math.libm()`), so they still
  verify exactly on Windows x64 (the supported runtime) and remain refused on other platforms when the last bit differs
  (now 52 / 140 old records incl. the 5 alpha.5 records). Rationale: their stored bits ARE the Windows C library's
  output; accepting other bits would need a tolerance. Supported reproducible scope for historical records: Windows x64
  with the bundled CPython 3.11 / UCRT.

## Files touched outside my obvious area (merge-conflict risk)

`gui/pages/discovery.py` (only `stored_full_analysis`), `core/typed_adapters.py` (`_lm_predictions`, `_log10`),
`core/effects.py` (Fisher-z / log transformed scale), `core/assessment.py` (log10 p, GVIF square), `__main__.py`
(self-test export lines), `tests/test_a4_viz.py` (one test), `tests/test_a5_integrity.py` (`_bound_result`),
`tests/test_alpha3_audit16.py` / `_audit18.py`, `tests/fixtures/a3/layout_fingerprints.json`.

## Owner decisions / open items

- Historical typed records (schema <= 0.9) verify only on Windows x64: accept as the documented supported-runtime scope
  (no tolerance), or approve a different policy.
- AUD23-04: a second user-folder name was found inside the nested case-57 project of the v1.3.6 zip and sanitized with
  the same rule; please confirm that is wanted.
- `partition_identity` is defined in the core contract but no result records it yet (EXT-A4-21 / REQ-11 owners).
