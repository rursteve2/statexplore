# Historical test binding (v1.5.0)

Five inherited tests rebuild the published v1.4.0 records (`docs/v1.4.0/make_registers.py`,
`docs/v1.4.0-beta.3/make_registers.py`) and compare them byte-for-byte with the committed registers. The v1.4.0 records
are bound to the v1.4.0 build's source (`BUILD_SRC_DIGEST` b13932661f2f…). On any later source tree the generator
correctly refuses to certify the records ("src/statexplore digest … differs from the build's src_digest"), so these
tests cannot pass on v1.5.0 by design. They are therefore preserved, but run only on the v1.4.0 build/records tree:

| Test | v1.5.0 tree | Evidence |
|---|---|---|
| test_f140_docs::test_f140_docs_registers_are_reproducible | declared skip (V140_BUILD_ONLY) | passed on ceca7f1 |
| test_f140_docs::test_f140_docs_no_row_is_covered_before_its_final_evidence | declared skip | passed on ceca7f1 |
| test_f140_docs::test_f140_docs_gate_row_is_derived_from_the_registers | declared skip | passed on ceca7f1 |
| test_f140_docs::test_f140_docs_kit_import_is_bound_to_the_build | declared skip | passed on ceca7f1 |
| test_b3_docs::test_b3_docs_registers_are_reproducible | declared skip | passed on ceca7f1 |
| test_f140_docs::test_f140_docs_generator_refuses_a_non_build_tree (new) | runs: asserts the fail-closed refusal | — |

Evidence run (2026-12-12): pinned worktree of records commit ceca7f1 (v1.4.0 build fa919a9 + records),
`pytest tests/test_f140_docs.py tests/test_b3_docs.py` -> 20 passed (raw output and JUnit kept in the developer work
folder `integ/v140rec_docs.*`, copied into the v1.5.0 evidence archive). The skip condition is computed (the generator's
own src digest), not a blanket skip: on the v1.4.0 tree the tests run unchanged.
