# Superseded test assertions (v1.5.1)

Inherited tests whose assertion encodes v1.5.0 behaviour that a v1.5.1 correction intentionally changed. No inherited
assertion about program behaviour was edited; identity and inventory assertions were made successor-aware (listed
below, after the table). Each behaviour test superseded by a correction carries the marker `superseded_v151(<finding>, <replacement>)`
(`tests/v151_binding.py`), runs unchanged on the v1.5.0 build tree (computed src_digest binding, see
`HISTORICAL_TEST_BINDING.md`; evidence: passed on records tree 6cb4473) and is a declared skip naming the finding and
its replacement on every later tree. The replacement repeats every other check of the superseded test and asserts the
corrected behaviour.

| Superseded test (v1.5.0 assertion) | Finding | Decision | Replacement (v1.5.1) | Rationale |
|---|---|---|---|---|
| `tests/test_v150_rcode_routes.py::test_R04_MI_plan_code_fits_per_imputation_and_pools_by_rubin` (`for_plan()` without app binding is `EXACT_EQUIVALENT`) | V150-REV-06 | (a) correction required (owner default for v1.5.1) | `tests/test_v151_superseded.py::test_V150_REV_06_for_plan_unbound_not_exact_code_pools_by_rubin` (same data, plan and fresh-R Rubin oracle; status `EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` with `PLAN_ONLY_DIFFERENCES`) | One `mice(m, seed)` call cannot reproduce StatExplore's per-chain L'Ecuyer streams, so an unbound plan script can never be shown to agree with the app: the EXACT label was untrue. The stored-record route was already fixed by the teach workstream; the generator now gives the same label (one label for one situation). |
| `tests/test_v150_migui_pf15.py::test_R04_V15_PF15_MI_ADV_status_never_exact_and_unbound_record_keeps_rcode_contract` (unbound `for_plan()` is `EXACT_EQUIVALENT`) | V150-REV-06 | (a) | `tests/test_v151_superseded.py::test_V150_REV_06_bound_and_unbound_plan_code_never_exact` (bound record unchanged; unbound not EXACT, no app section; generator and record route agree; plan transcription checks unchanged) | as above |
| `tests/test_v151_teach_mi.py::test_V150_REV_06_direct_generator_contract_unchanged_positive_control` (v1.5.1 workstream test, never released) | V150-REV-06 | replaced in place (not an inherited test) by `test_V150_REV_06_direct_generator_unbound_is_not_exact_either` | — | The teach workstream kept the generator unchanged only because the two inherited tests above pinned it; the integrator applied the owner default instead. |

Inherited inventory tests adjusted the way v1.5.0 adjusted them for its successor contract (successor-aware, nothing
weakened: every inherited digest, count and id is still asserted on the inherited part):

- Acceptance-kit identity tests (`tests/test_v150_kit.py`, `test_f140_kit.py`, `test_b3_kit.py`, `test_b2_kit.py`,
  `test_pb_acceptance.py`, `test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py`, `test_v140a1.py`,
  `test_b3_docs.py`, `test_f140_docs.py`): `SX-ACC-1.5.1-1` accepted as the successor contract, the new case X151 left
  out of the inherited digests / counts (as the v1.5.0 cases were for the v1.4.0 contracts); the full-run count of
  `test_v150_kit` is 396 + the X151 checks. Inherited digests (SX-ACC-1.4.0-1 `4262763e…`, SX-ACC-1.5.0-1 `11da249f…`)
  unchanged.
- Version identity tests (`test_b2_kit.py`, `test_b3_kit.py`, `test_b3_docs.py`, `test_f140_kit.py`,
  `test_pb_acceptance.py`): 1.5.1 (no candidate label) accepted as a successor version, as 1.5.0 was.
- ATA adapter tests (`qa/ata_adapter/tests`, see `qa/ata_adapter/README.md`; adapter 0.10.1, contract unchanged):
  the version literals of `test_v090`, `test_x143`, `test_x144` and `test_x15` … `test_x19` were moved to the
  successor. In `qa/ata_adapter/tests/test_v0100.py` the assertions that pinned 0.10.0 as the CURRENT adapter (adapter
  version, candidate 1.5.0, the 1.5.0 kit and portable names, the README first line) were removed there and are
  asserted for 0.10.1 / 1.5.1 in the new `test_v0101.py`; the 0.10.0 legacy candidate rule and contract assertions are
  kept. This is a replacement, not a widening: `test_v0100` / `test_a6_ata` (`'0.10.0'` replaced by `'0.10.1'`) no
  longer pass on a v1.5.0 tree. In `tests/`: `test_a6_ata.py` (adapter version 0.10.1) and `test_b2_fix.py` (the
  configured runner's second-interpreter module list gains `test_v0101`).
- README version identity after publication (INT-151-12, 2026-12-14): `tests/test_v150_docs.py::test_Q08_docs_readme_names_the_version_and_tagged_downloads` accepts 1.5.1 as the current version and then requires
  the 1.5.1 tagged downloads (the v1.5.0 release link and "New in 1.5.0" are still required);
  `tests/test_f140_docs.py` and `docs/v1.4.0-beta.3/make_registers.py` (`SUCCESSOR_READMES`) accept
  "**Current version: 1.5.1**" as a successor README, as v1.5.0 did for itself (INT-150-13). Made after the build
  commit (records commit after publication); the qualified portable of `2d8f5fd` carries the earlier README.
- Inventory literals: `tests/test_v140a1.py` `345 + 51` became `345 + 51 + 12` (X151); `tests/test_v150_kit.py` `==`
  became membership plus a count of 396 recomputed without X151.
- `tests/test_v150_docs.py::test_Q08_docs_pass_needs_every_stage_and_every_cited_test`: set-up only (three
  `monkeypatch.setitem(g.QUAL, …, g.PENDING)` lines, because the v1.5.0 registers are now filled); no assertion
  changed. This edit belongs to the v1.5.0 records commit (cd8f920, before 6cb4473), not to v1.5.1; it appears in a
  diff against the v1.5.0 build commit 241076d only.

Kept (b): no other inherited test was found to encode behaviour changed by the v1.5.1 corrections in the workstream
runs and the full suite of record (design rounding, SIM11 keys, capability counts: the workstreams' changed modules'
existing tests passed unchanged; the only capability-count tests are the two historical-binding tests in
`HISTORICAL_TEST_BINDING.md`). The developer-side full suite on 4a095b2 (`full1`, 8 groups; before the G5 fixes, not
the suite of record) confirmed it: 6691 tests, 0 failed, 0 errors, 251
declared skips (the 247 inherited environment / no-op skips + the 2 historical-binding and 2 superseded tests above).
