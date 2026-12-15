# Workstream prefreeze — v1.6.0 pre-freeze integration (notes for the integrator)

Branch `v16/prefreeze` from `dev/v160` f05abc1 (everything merged). Worktree `E:\sx_v16_prefreeze`. Acting as
integrator-delegate for this task only (version, README, registers, release notes). Scratch: `E:\sx_v160_work\prefreeze\`;
PF v0.18.0 outputs: `E:\sx_v160_work\pf018\`.

## Status

| Task | Status | Commit |
|---|---|---|
| 1 OWN-160-10: 7 education-code routes | DONE (all 7 EXACT_EQUIVALENT, verified in fresh Rscript; 4 stay NOT_AVAILABLE) | 8e76a13 |
| 2 FQ160 stage rule `integ2` (+ `prefreeze`) | DONE | 6c9a70d |
| 3 Perf protocol revision PERF-REV-1 (OWN-160-20) | DONE (committed before any candidate measurement) | b8045f3 |
| 4 PF v0.18.0 | DONE with honest gaps (PF121 / PF128 / PF130 absent; per-campaign verifiers / addenda GAP) | 2e2fcfb |
| 5 Version 1.6.0, README, release notes draft, registers | DONE (qualification fields PENDING) | 0eb17c6 |
| 6 Broad run | DONE: 3658 passed, 17 declared skips, 1 failed -> fixed (see below) | this commit |

## 1. OWN-160-10 — "Your analysis in R" for 7 previously NOT_AVAILABLE routes

**Contract pinned (before comparing):** each route is generated from the stored record only (inputs, recorded data
view), uses the same data coding, sample rule, model calls and options as the production analysis, and is compared in
a FRESH ordinary Rscript (pinned library, not the app worker) with the exported consented data (`edu_data.export`, the
GUI function). Tolerances predeclared in the test module docstring: relative 1e-9 for closed-form / IRLS outputs,
1e-6 for iterative mixed-model / PQL fits (the V15-PF15 convention); counts exact. Anything a short script does not
reproduce is listed in `meta["omitted"]` ("Not shown in this short code").

| Route | Status | Production | Concise code | Verified values |
|---|---|---|---|---|
| `edu.mixed.mblogit` | EXACT_EQUIVALENT | `analysis/mixed.py` mblogit (PQL) | `mclogit::mblogit(y ~ fixed, random = ~ 1 \| id, method = "PQL")`, baseline category as recorded | B, SE, deviance (1e-6) |
| `edu.other.mixed_comparison` | EXACT_EQUIVALENT | `mixed.compare_specs` (time / random / residual) | each variant written by the mixed-model route (`lme_like`), then logLik / AIC / BIC and LR statistics | logLik, AIC, BIC per variant, 3 comparison kinds (1e-6) |
| `edu.other.model_comparison` | EXACT_EQUIVALENT (linear, logistic, ordinal) | `analysis/comparison.py` | `lm` / `glm` / `ordinal::clm` per model, common or own samples, F / LR nested tests | logLik, AIC, BIC, n, F (1e-9); multinomial stays NOT_AVAILABLE (verified-optimum rule) |
| `edu.other.approach_comparison` | weakest status of the fits (EXACT for the tested group) | `compare_approaches` | every fit of the roster written by its own route on one prepared data file; needs the project (GUI code window passes it) | t (Student, Welch), U (Mann-Whitney) (1e-9); without a project: NOT_AVAILABLE with the reason |
| `edu.other.count` | EXACT_EQUIVALENT | Statistical Screening with a declared count outcome, independent rows | `count_test()` per predictor (Poisson / NB2 / quasi-Poisson, same IRLS control), `p.adjust(method, n = m)` | statistic, p, p_adj, n; per-test and common samples, BH and Holm (1e-9) |
| `edu.eda.eda_plot` | EXACT_EQUIVALENT (plotted data) | `analysis/eda.plot` | ggplot2 code of the same plot (pairs / mosaic: NOT_AVAILABLE with reason) | n, plotted counts / percents vs the app table; r matrix and % missing vs an independent pandas oracle |
| `edu.other.teaching_plot` | EXACT_EQUIVALENT | `analysis/teaching.run` | lm / glm, interaction test, prediction grid with CIs, base-R plot | interaction statistic, predicted, ci_low, ci_high (1e-9) |

Kept NOT_AVAILABLE with their reasons (owner): `edu.other.amd_validation`, `edu.other.screening` (non-count),
`edu.other.stable`, `edu.other.r_console`.

**Implementation:** `export/edu_code_routes/more_v160.py` (new: model / approach comparison, count screening, eda plot,
teaching plot); `export/edu_code_routes/mixed.py` (mblogit branch of `lme_like`, `mixed_comparison`; also fixes
`correlation = nlme::NULL` for an independent-residual nlme variant); `export/edu_code_routes/eda.py` (route table);
`export/edu_code_routes/__init__.py` (`route_key`: screening with a declared count outcome on independent rows ->
`other.count`); `export/edu_code.py` (`for_result(..., project=)`, `NEEDS_PROJECT`); `export/edu_data.py` (export reads
the data view of `meta["data_record"]` for a Compare approaches script); `export/edu_code_routes/writer.py` (TESTED
ggplot2 4.0.4 from the lock file); GUI `gui/edu_code_panel.py` + `gui/pages/eda.py` (`CodeDialog` keeps its project for
the educational tab).

**Tests:** `tests/test_v160_prefreeze_educode.py` (24): `test_T05_mblogit_route_agrees_in_fresh_R`,
`test_T05_mixed_comparison_route_agrees_in_fresh_R[random|time|residual]`,
`test_T05_model_comparison_route_agrees_in_fresh_R[gaussian_common|gaussian_own|binomial_event|ordinal]`,
`test_T05_model_comparison_multinomial_stays_not_available`, `test_T05_teaching_plot_route_agrees_in_fresh_R[2]`,
`test_T05_eda_plot_route_agrees_in_fresh_R[8 kinds]`, `test_T05_count_screening_route_agrees_in_fresh_R[2]`,
`test_T05_count_route_only_for_declared_count_independent`, `test_T05_approach_comparison_route_agrees_in_fresh_R`
(incl. the GUI code window), `test_T05_owner_kept_routes_stay_not_available_with_reasons`.
Capability register regenerated (`make_capability_register.py`): the 7 rows now say EXACT_EQUIVALENT.

**Existing tests changed (documented):** `tests/test_v160_ifix_docs.py::test_V160_docs_v151_registers_are_history_not_regenerated`
and `::test_V160_docs_v150_registers_differ_by_v151_and_post_v151_ids_only` assumed every v1.5.x NOT_AVAILABLE route is
still NOT_AVAILABLE; they now allow exactly the 7 OWN-160-10 rows (`OWN16010_ROUTES`) to be re-stated / dropped by a
v1.5.x register built from the live code. The published v1.5.x registers are untouched.

**Residual:** the approach-comparison test covers the two-independent-groups group (t, Welch, Mann-Whitney; the
bootstrap member runs but its interval is not probed); mixed-vs-GEE approach comparisons use the same mechanism (each
fit's mixed-model route) but are not separately run here. Proposed kit / ATA check: V16-style case "View Code on a
Compare approaches / count screening / Teaching plot result: educational tab EXACT, export runs".

## 2. FQ160 stage rule

`tools/fq160/f160_rules.WS160` += `integ2`, `prefreeze` (both are real v1.6.0 test-file prefixes; without them the files
fall into `v160_other`). Synthetic tree of `test_F160_roster_freeze_and_suite_of_record` gained the two files (17
nodes). `tests/test_v160_kit_fq160.py`: 14 passed.

## 3. Perf protocol revision PERF-REV-1 (OWN-160-20), committed b8045f3 before any candidate measurement

- `docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md`: dated section "Revision 1 — 2026-12-15" (original text kept): matched
  four-version session 2 + 20 in 3 blocks (7 / 7 / 6, `--reps-per-block 7`); new-only workloads timed 2 + 5 (was
  2 + 10) with the justification (per-sample budget / ceiling criterion, no paired comparison; protocol 11's 20 applies
  to compared workloads); ME-W01 added to A7; PW-W01 half-width 0.015 recorded as a pre-measurement driver parameter.
- `tools/perf_protocol_v160_rev1.json` (machine-readable revision); `tools/perf_newwl_v160.py` PROTOCOL timing 2 + 5,
  session manifest records `protocol_revision` + its SHA-256; `tools/perf_newwl_v160_config.json` ME-W01 ENABLED with
  the revision id; `tools/sx_bench_frozen.py init --protocol-revision FILE` refuses a session whose artifacts / repeats /
  warm-ups / blocks / seed / attempts differ and records the revision in `session.json`.
- **Qualification-day command change:** add `--protocol-revision tools\perf_protocol_v160_rev1.json` to the `init` of
  WS_KIT_NOTES §4.6 step 2 (kept `--reps-per-block 7`).
- Tests: `tests/test_v160_prefreeze_perf.py` (4) + `tests/test_v160_kit_perf.py` (31; three pinned pre-revision
  assertions updated: timing 2 + 10 -> 2 + 5, session-cap example re-sized, ME-W01 now enabled).

## 4. PF v0.18.0

- Parent: the accepted PRIVATE v0.17.0 (`E:\sx_v151_work\fq\inputs\StatExplore_Permanent_Fixtures_v0.17.0.zip`,
  SHA-256 6ab3de15… = tools/pf017/expected_zip.sha256); its complete manifest verifies; no PF105–PF130 id in it
  (names and content). The public-1 v0.17.0 was not needed as parent.
- `tools/pf018/build_pf018.py` 1.0.0 (fixed timestamp 2026-12-15, sorted members, deflate 9; byte-identical rebuild
  tested), `tools/pf018/verify_pf018.py`, pins `expected_zip.sha256` (606117b2…ad6ba4d2), `expected_public_zip.sha256`
  (0b954b22…0238c21e), `source_inputs.sha256` (454 files of `tests/fixtures/v160`).
- Library: 993 parent members byte-identical + `PF105_130/PF1xx/<folder>/` (35 campaign folders) + generated
  per-campaign `SHA256SUMS.txt` where a folder had no manifest, `CAMPAIGN_INVENTORY_v0180.csv`, `README_v0180.md`,
  `CHANGELOG_v0180.md`, `ACCEPTANCE_v0180.md` (assembly record only), `verify_manifest_v0180.py`, `SHA256SUMS_v0180.txt`.
- Public-1: `make_public_fixtures.make_public` (7 changed members, same PF055_085 identifier members as v0.17.0
  public-1 + the v0160/v0170 manifests), `make_public_fixtures.verify` PASS, identifier gate PASS (0 hits, 2307 leaf
  members). Outputs `E:\sx_v160_work\pf018\` with `SHA256SUMS_v0180.txt`, `BUILD_PF018.json`, ledger and gate report.
- **Gaps (not fabricated):** PF121, PF128, PF130 ABSENT (no folder in the tree; PF130 needs the frozen candidate);
  every present campaign lacks a per-campaign verifier script and an acceptance addendum; several lack contract /
  README / native results (see the inventory). Reference re-execution was NOT done at assembly. The inherited
  `verify_manifest_v0170.py` reports the v0.18.0 additions as unlisted (it verifies the v0.17.0 tree).
- Binding: `f160_rules.PF018_SHA256` / `PF018_PUBLIC_SHA256`; `bind_f160.py hashes --pf018` accepts only those bytes.
  **If any file under `tests/fixtures/v160` changes before the freeze, rebuild and re-pin** (the test
  `test_PF018_source_inputs_pinned_and_unchanged` fails until then).
- Tests: `tests/test_v160_prefreeze_pf018.py` (5; the public rebuild needs `SX_PRIVACY_IDENTITY_FILE`, declared skip
  otherwise; ran with it here: pass).

## 5. Version, README, release notes, registers

- `__version__ = "1.6.0"`, `__candidate__ = None` (stable-label rule: the exe reports 1.6.0; no candidate label in
  `_build.json`), `pyproject.toml`, `packaging/statexplore.iss`.
- Successor rule (as v1.5.0 / v1.5.1): the inherited identity / README tests accept the successor version; edited
  `tests/test_b2_kit.py`, `test_b3_kit.py`, `test_b3_docs.py`, `test_f140_kit.py`, `test_f140_docs.py`,
  `test_pb_acceptance.py`, `test_v150_docs.py` (each adds 1.6.0 to its accepted list, nothing else);
  `docs/v1.4.0-beta.3/make_registers.py` `SUCCESSOR_READMES` += "Current version: 1.6.0" (as v1.5.1 did).
- Pre-existing on dev/v160 (not in the coordinator's broad list, found here): `tests/test_f140_docs.py` (`V15`) and
  `tests/test_b3_docs.py` (`SUCCESSOR_CASES`) did not exclude the SX-ACC-1.6.0-1 kit cases V16 / G16 / I16 / A16 / W16
  (420 != 345 checks); fixed by adding them, as `test_b2_kit` / `test_b3_kit` / `test_f140_kit` already do.
- `tests/test_v150_docs.py::test_T02_docs_method_coverage_has_every_matrix_row_and_the_live_code_status`: the v1.5.0
  method-coverage record says C48 / C49 / X02 / X05 / X08 / X11 had NOT_AVAILABLE parts; the methods of the 7 OWN-160-10
  routes are now allowed to have no NOT_AVAILABLE live route, and the test asserts those 7 routes are EXACT.
- README: "New in 1.6.0" (features, known limitations with refusal ids and decisions, testing), current version 1.6.0,
  1.6.0 downloads, section 10 limits; history (1.5.1, 1.5.0, 1.4.0) kept; state-neutral.
- `docs/v1.6.0/RELEASE_NOTES_v1.6.0.md`: DRAFT, candidate, qualification pending; identity fields PENDING.
- `docs/v1.6.0/make_registers.py` -> decision / defect / Gate / Run / requirements_traceability registers v1.6.0
  (qualification fields PENDING; `--check`).
- Tests: `tests/test_v160_prefreeze_release.py` (4).
- **Missing for the kit build:** `docs/v1.6.0/manual_acceptance_v1.6.0.md` does not exist; `tools/make_acceptance_kit.py`
  refuses to build a 1.6.0 kit without it (kit-owned document).

## Broad run

`E:\sx_v160_work\runprefreeze.bat`, file list regenerated from this tree (all 96 `tests/test_v160_*.py` + the 20
inherited files + the rcode / version-pinned files touched here: `test_v150_rcode_static/_routes/_adverse/_gui`,
`test_b2_kit`, `test_b3_kit`, `test_b3_docs`, `test_f140_kit`, `test_f140_docs`, `test_pb_acceptance`; list in
`E:\sx_v160_work\prefreeze\runprefreeze_files.txt`) on 0eb17c6: **3658 passed, 17 skipped, 1 failed** in 36:57
(`E:\sx_v160_work\logs\prefreeze.txt`, JUnit `prefreeze.xml`). The failure was
`tests/test_v150_docs.py::test_T02_docs_method_coverage_has_every_matrix_row_and_the_live_code_status` (historical
v1.5.0 coverage claim vs the OWN-160-10 routes, fixed above; the file then passes alone: 16 passed, 3 skipped). The P06
stray-R test and the I06 test passed in this run. Skips: all declared (5 privacy / identity-file skips incl. the PF018
public rebuild without `SX_PRIVACY_IDENTITY_FILE`, 1 superseded v1.5.0 rcode test, 11 historical-record bindings).
Targeted runs during the work: `test_v160_prefreeze_educode.py` 24 passed; `test_v160_prefreeze_pf018.py` +
`test_v160_kit_fq160.py` 19 passed (with the identity file); `test_v160_prefreeze_perf.py` + `test_v160_kit_perf.py`
35 passed; rcode / mixed_educode / ifix docs / round3 261 passed.

## Open items for the freeze

- `docs/v1.6.0/manual_acceptance_v1.6.0.md` is missing (the kit builder refuses a 1.6.0 kit without it) - kit owner.
- PF v0.18.0: PF121 / PF128 / PF130 absent and the per-campaign verifier / acceptance-addendum gaps; reference
  re-execution is for the runner's `pf018` stage. Rebuild + re-pin PF v0.18.0 if any `tests/fixtures/v160` file changes.
- WS_KIT_NOTES §4.6: add `--protocol-revision tools\perf_protocol_v160_rev1.json` to the matched-session `init`.
- Registers: qualification fields PENDING by design; the DEV_PREFREEZE_BROAD row points to this section.
