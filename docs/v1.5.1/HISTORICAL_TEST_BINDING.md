# Historical test binding (v1.5.1)

Precedent: `docs/v1.5.0/HISTORICAL_TEST_BINDING.md` (the v1.4.0 records in v1.5.0). Two inherited tests of
`tests/test_v150_docs.py` rebuild the published v1.5.0 registers with `docs/v1.5.0/make_registers.py` and compare them
with the LIVE registries. v1.5.1 adds two refusal ids to the live registry (`mi.option.group_imputed`, SX150-AUD-008;
`mi.option.posthoc_tukey`, SX150-AUD-014; `src/statexplore/mi/route_capabilities.py`), so on the v1.5.1 tree the
v1.5.0 generator emits two extra capability rows and both tests fail by design. The v1.5.0 registers are published
records and are **not** edited; the v1.5.1 registers are a separate later deliverable.

The tests are preserved unchanged and run only where they are true: on the v1.5.0 build tree. The condition is computed
(`tests/v151_binding.py`): the `src_digest` of this tree's `src/statexplore` (the build rule of
`tools/sx_provenance.tree_digest`) must equal the v1.5.0 build's `ac6b466d08d6…5711` (367 files; 241076d, identical
source at the records commit 6cb4473). Not a blanket skip: on the v1.5.0 tree they run unchanged.

| Test | v1.5.1 tree | v1.5.0 records tree 6cb4473 |
|---|---|---|
| test_v150_docs::test_Q02_docs_registers_are_reproducible | declared skip (`V150_BUILD_ONLY`) | passed |
| test_v150_docs::test_A03_docs_capability_register_has_every_live_registry_id | declared skip (`V150_BUILD_ONLY`) | passed |
| test_v150_docs::test_V151_docs_v150_registers_are_history_not_regenerated (new) | runs: fail-closed counterpart | skips ("this tree is the v1.5.0 build") |

Fail-closed counterpart: on any non-build tree the published `capability_register_v1.5.0.csv` bytes are pinned
(SHA-256 `65922be5…01fe`, as published at 6cb4473); the live ids missing from it are exactly the two v1.5.1 additions;
rebuilding with the v1.5.0 generator changes only that register and only by those two added rows (no row removed, no
other register different). Any other drift fails.

Evidence run (2026-12-13): pinned worktree of records commit 6cb4473 (`<records worktree 6cb4473>`, created by Windows git with
autocrlf off), with the v1.5.1 versions of `tests/test_v150_docs.py`, `tests/test_v150_migui_pf15.py`,
`tests/test_v150_rcode_routes.py` and `tests/v151_binding.py` copied in (afterwards restored),
`pytest tests/test_v150_docs.py tests/test_v150_migui_pf15.py tests/test_v150_rcode_routes.py -k "docs or R04_MI_plan
or unbound"` -> **20 passed, 1 skipped** (the counterpart). The binding predicate evaluates true there, so both
historical tests and both V150-REV-06 superseded tests (`SUPERSEDED_TESTS.md`) ran and passed on the v1.5.0 tree. Raw
output and JUnit in the integration scratch folder (`integ/redgreen/v150rec_binding.txt`, `.xml`), copied into the
v1.5.1 evidence package. On the v1.5.1 integration tree the same selection: 22 passed, 4 declared skips (the two
historical and the two superseded tests).
