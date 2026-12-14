# Superseded test assertions (v1.5.1)

Inherited tests whose assertion encodes v1.5.0 behaviour that a v1.5.1 correction intentionally changed. No inherited
assertion was edited: each such test carries the marker `superseded_v151(<finding>, <replacement>)`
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
- ATA adapter tests (`qa/ata_adapter/tests`): see `qa/ata_adapter/README.md` (adapter 0.10.1, contract unchanged)); in `tests/`: `test_a6_ata.py` (adapter version 0.10.1) and `test_b2_fix.py` (the configured
  runner's second-interpreter module list gains `test_v0101`).

Kept (b): no other inherited test was found to encode behaviour changed by the v1.5.1 corrections in the workstream
runs and the full suite of record (design rounding, SIM11 keys, capability counts: the workstreams' changed modules'
existing tests passed unchanged; the only capability-count tests are the two historical ones above). The full suite of
record on the pinned clean tree of 4a095b2 (`full1`, 8 groups) confirmed it: 6691 tests, 0 failed, 0 errors, 251
declared skips (the 247 inherited environment / no-op skips + the 2 historical-binding and 2 superseded tests above).
