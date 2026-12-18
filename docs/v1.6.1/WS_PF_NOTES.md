# Workstream pf - Permanent Fixtures v0.19.0 (StatExplore v1.6.1, OWN-161-01 "practical fill")

Branch `v161/pf` (from `dev/v161` 4ed30ec), worktree `E:\sx_v161_pf`. Work / output folder `E:\sx_v161_work\pf019\`
(logs `logs\`, sandboxes `sandbox\`, build `build\`). No application source changed. Nothing pushed or merged.

## 1. What was done

| Item | Result | Where |
|---|---|---|
| Shared verifier | `tools/pf019/verify_campaign.py` 1.0.0: per campaign folder manifest check (own manifest + pinned v0.18.0 source digests), re-execution of every reference / oracle / generator step in its own sandbox (Rscript --vanilla, ONLY the pinned libraries: oracle `E:/sx_v160_work/rlib_oracle` first for reference steps, then `r/library`, `r/library_v160`; R_* variables stripped; a script's own `.libPaths()` call neutralised and logged; declared literal substitutions of old absolute dev paths applied to the as-run copy only; Python with the app venv `python -I`), declared outputs deleted before each run, value-by-value comparison (JSON leaves, CSV cells, else bytes) under the campaign's OWN cited tolerance (tightest rule) or NO_TOLERANCE_DECLARED (exact); writes native_results/, raw_warnings_failures.txt, comparison_values.csv, acceptance_addendum.md (REFERENCE PASS only), summary.json | `tools/pf019/` |
| Campaign specs | `campaign_specs_v0190.json` (source `make_specs.py`): 38 folders, invocations from each script's header, tolerance source lines, deferred / not-reference scripts with reasons | `tools/pf019/` |
| Reruns | every PF105-PF130 folder (35 v1.6.0 + 3 new); results section 2 | `tests/fixtures/v161/RERUN_v0190/<folder>/` |
| PF121 (new) | I01 / I03 / I02: generators copied verbatim from the v1.6.0 source tests, native replay inputs (byte-identical to the app engine's `data_files`), hand-written native mice replay (`replay_pf121.R`, fixed seeds) -> `expected_native.json`, numpy oracle -> `expected_oracle.json`; README states what is derived from where | `tests/fixtures/v161/PF121_mi_plans/` |
| PF128 (new) | fresh native run of the shipped educational code: 344 tests passed (1 declared skip), 297 test Rscript runs archived (+1 version query), 113 / 113 shipped routes with a fresh native run, R 4.6.2 + package versions | `tests/fixtures/v161/PF128_r_education/` |
| PF130 (new) | skeleton + README + contract + `bind_pf130.py` (integrator binds gate evidence at freeze into a new `bound_<label>/`); STATUS PENDING_CANDIDATE; no gate result fabricated | `tests/fixtures/v161/PF130_candidate/` |
| Builder | `tools/pf019/build_pf019.py` 1.0.0 (append-only over the pinned private v0.18.0; deterministic ZIP epoch 2026-12-17; inventory `CAMPAIGN_INVENTORY_v0190.csv` = v0.18.0 component columns + rerun status + comparison counts; public-1 by `make_public_fixtures` + identifier gate as v0.18.0) | `tools/pf019/` |
| Gaps | itemised for the owner | `docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md` |
| Tests | `tests/test_v161_pf019.py` | section 4 |

## 2. Rerun results (final records, verifier 1.0.0, 2026-12-17)

38 campaign folders verified (35 v1.6.0 + PF121 / PF128 / PF130). Every manifest PASS.

| Status | Folders |
|---|---|
| REFERENCE_PASS | 31 (PF105-PF117, PF119-PF122 x2, PF123_mi_bounded, PF123_mi_efa, PF124-PF126, PF127 x8 teaching, PF121) |
| REFERENCE_PASS_WITH_DEFERRALS | 1 (PF123_mi_calibration: 11 steps EXACT; C2 cell D, C3 cells I1 / I2 RERUN_DEFERRED_COST, 91 / 51 / 51 min) |
| NO_REFERENCE_SCRIPT | 6 (PF118 oracle module, PF127_registry, X01_EXPORT, OWN160_14_sanitized, PF128 = itself a fresh run, PF130 PENDING_CANDIDATE) |
| REFERENCE_FAIL / MANIFEST_FAIL / DIFFERS | 0 |

Totals: 103 steps executed, 296 output files compared (287 byte-identical; the other 9 are the PF123 calibration
replicate files compared keyed by (cell, method, r, estimand) without the wall-clock column `secs` - every value EXACT),
1,164,891 values: EXACT 1,164,891, WITHIN_TOLERANCE 0, DIFF 0. Generator replays included (the Python generators and
the native mice generators of PF122-PF124 reproduce their data / FROZEN completions byte for byte). Tolerances: 28
folders cite their own declared tiers (tightest rule applied; none was needed); PF107, PF108, PF127_rel_teaching,
PF123_mi_calibration declare none -> NO_TOLERANCE_DECLARED, compared exactly.

Not re-executed (listed in each addendum, owner items in the request): application MC calibrations (PF107
`mc_calibration.R`, PF110 `mc/`, PF112 `mc/`, PF117 `calibrate.py`, PF125 `v160_amd_calibrate.py`: they run the
application's code - NOT_REFERENCE) and the three deferred PF123 cells.

Runtime: verifier steps 3.15 h of R / Python time in total (PF123_mi_calibration 2.6 h, PF119 15 min, PF117 6 min,
PF114 5 min, all others < 2 min each); PF128 campaign run 8.9 min; build 30 s; test file 52 s. Heavy R jobs ran one at
a time (logs `E:\sx_v161_work\pf019\logs\final*.log`, `pf128c.log`).

Development history (not hidden): first trial runs found verifier / spec defects that were fixed before the final
records - prelude `.libPaths` syntax, a visible `.libPaths()` print polluting stdout-captured outputs (PF127 agree /
amd), the OWN160_14 partial own manifest, PF123 diagnostics reading the archived raws, a junction path not sanitized
(`C:\Users\...` in session records), the PF128 runner archiving its own version query, and the format of keyed
comparisons following the label instead of the produced file (an aborted calibration run reported DIFFERS for c1_TAIL
because of it; log kept as `final123_aborted_compare_bug.log`; the corrected rerun is EXACT). All final records were
produced by the final verifier.

## 3. PF v0.19.0 build

    E:\sx_v161_work\py_pf.bat -I tools\pf019\build_pf019.py --parent E:\sx_v160_work\pf018\StatExplore_Permanent_Fixtures_v0.18.0.zip
        --out E:\sx_v161_work\pf019\build --identity-file <private identity file>

| Asset | SHA-256 |
|---|---|
| `StatExplore_Permanent_Fixtures_v0.19.0.zip` (private) | `269f2d378453a22df3feb30a43788de757cc57bc2b1f35ea55ad436e30569128` |
| `StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` | `f706523e5717144e6ca08f3d5c2bb4e67ae6550d5b762e6fb3c2a60f4c6f6d7a` |

4890 members = 1486 v0.18.0 members byte-identical + 3404 added (PF121 / PF128 / PF130 folders, 38 rerun records with a
generated SHA256SUMS.txt each, tools_v0190, inventory, root files, complete manifest `SHA256SUMS_v0190.txt`).
Public-1: 8 changed members (the inherited PF055_085 identifier members + v0160 / v0170 / v0180 manifests, as in
v0.18.0), `make_public_fixtures.verify` PASS, identifier gate PASS. Outputs in `E:\sx_v161_work\pf019\build\`
(`SHA256SUMS_v0190.txt`, `BUILD_PF019.json`, `PF_v0.19.0_public-1_LEDGER.csv`, `IDENTIFIER_GATE_REPORT.json`).
Pins: `tools/pf019/expected_zip.sha256`, `expected_public_zip.sha256`. Rebuild is byte-identical (tested).
**If anything under `tests/fixtures/v161/` or the four `tools/pf019` files packed in the library changes, rebuild and
re-pin.** `tests/fixtures/v160/` is unchanged (test_v160_prefreeze_pf018: 5 passed).

Commands to reproduce the records:

    E:\sx_v161_work\py_pf.bat -I tools\pf019\verify_campaign.py --all --out-root E:\sx_v161_pf\tests\fixtures\v161\RERUN_v0190
        --sandbox E:\sx_v161_work\pf019\sandbox          (or --campaign <folder>, one heavy R job at a time)
    E:\sx_v161_work\py_pf.bat tests\fixtures\v161\PF128_r_education\run_pf128.py --out <empty folder>
    python -I tools/pf019/make_specs.py ; python -I tools/pf019/write_sums.py <v161 campaign folder>

### 3.1 Withdrawn pre-release cut (privacy defect FREEZE161-02)

The first cut of PF v0.19.0 (private `3b521b3604660ec4fe3038366613c15aeed470d635298c374ed02e220df49791`, public-1
`38c11d3481862eed5456929556d806e1d3d5dda59110bcfe2a1ba2919f3d71f3`) was never published and is WITHDRAWN: the PF128
fixture `native_results/junit.xml` carried the developer machine's host name in the pytest `hostname` attribute (and the
local UTC offset in its timestamp), and the PF identifier gate of that cut checked only the withheld-folder token.
The pf history was rewritten (branch `v161/pf2`; the old local branches are kept local-only and are never pushed): in every
commit the attribute value is the neutral `REDACTED-HOST`, the timestamp offset is removed, and every manifest line that
hashes the file is updated. PF v0.19.0 was re-cut under the same label with new bytes (table above): the 1486 v0.18.0
members are byte-identical, exactly 4 members differ from the withdrawn cut (the junit, the PF128 SHA256SUMS.txt, the
campaign inventory and the complete manifest), two rebuilds are byte-identical, and the build now runs the extended
privacy gate (`tools/v161_privacy/host_gate.py`: host name and user path from the runtime environment, `hostname=`
attributes, identity e-mails; nested archives) on the public derivative: PASS. Withdrawn bytes are kept privately in
`E:\sx_v161_work\pf019\withdrawn_cut1_privacy\`.

## 4. Tests

`tests/test_v161_pf019.py`: 15 passed (52 s, with SX_PRIVACY_IDENTITY_FILE; without the private parent / identity
file 2 declared skips): specs cover every folder and defer only runs > 45 min; rerun records complete, consistent and
privacy-clean (no failure hidden); verifier positive control, NEGATIVE CONTROLS (tampered expected value -> DIFFERS,
failing script -> RERUN_FAILED, script that writes nothing -> RERUN_FAILED (stale copy never counts), manifest
mismatch -> MANIFEST_FAIL, R step: pinned libraries / `.libPaths` neutralised / `stop()` -> RERUN_FAILED), declared
tolerance applied (tightest rule) vs NO_TOLERANCE_DECLARED exact, keyed / external comparison; inventory complete and
never fills gaps; private build append-only, reproducible and pinned; parent refusal; public-1 pinned + gate PASS; PF121
application engine reproduces the frozen native replay bit-identically (input bytes and draws, I01 / I03 / I02); PF130
binder (wrong hash, user path, existing label refused; ABSENT gates).

## 5. What the integrator must pin / bind (v1.6.1 equivalents of the F160 PF018 binding)

- Rules file (F160 `tools/fq160/f160_rules.py` `PF018_SHA256` / `PF018_PUBLIC_SHA256`): add `PF019_SHA256 =
  '269f2d37...0569128'` and `PF019_PUBLIC_SHA256 = 'f706523e...c6f6d7a'` (full values above) to the v1.6.1 rules, and
  `ARCHIVES['pf019'] = 'StatExplore_Permanent_Fixtures_v0.19.0.zip'`.
- Binder (`bind_f160.py hashes --pf018`): a `--pf019` input accepting only those bytes (inputs.pf019).
- Runner stage `pf018` -> `pf019` (Q1 + Q2): verify the archive identity against the pin, its complete manifest
  `SHA256SUMS_v0190.txt`, the parent members of v0.18.0 byte-identical, and read `PF105_130/CAMPAIGN_INVENTORY_v0190.csv`:
  every row's `reference_rerun_status` in {REFERENCE_PASS, REFERENCE_PASS_WITH_DEFERRALS, NO_REFERENCE_SCRIPT} and
  PF130 PENDING_CANDIDATE until bound; outcome REVIEW (reference PASS is not application PASS), never PASS on the
  inventory alone. Optional deeper check: re-execute with `PF105_130/tools_v0190/verify_campaign.py`.
- PF130 at freeze: `bind_pf130.py` (README) after the gates ran on the frozen candidate, then a PF v0.19.1 append build
  (new hash, re-pin; no candidate rebuild).
- Release notes / defect register: SX160-KL-PF018-GAPS (OWN-160-25) -> PF121 / PF128 filled, PF130 PENDING_CANDIDATE,
  remaining gaps per `PF019_ALTERNATIVE_EVIDENCE_REQUEST.md` pending owner decisions.
- The test `tests/test_v161_pf019.py` reads the private parent from `SX_PF018_PRIVATE` (default
  `E:\sx_v160_work\pf018\...v0.18.0.zip`) and the identity file from `SX_PRIVACY_IDENTITY_FILE`.

## 6. Open items / owner questions

`docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md` B1-B16; decisions needed: B1 (PF130 pending -> v0.19.1 at
freeze), B2 (accept the three deferred PF123 cells, or schedule ~3.2 h idle), B3 (application MC calibrations as
NOT_REFERENCE), B4 (PF118 no committed expected values), B8 / B9 (README / contract gaps accepted as README-stated tiers
or added as new members in a later version).
