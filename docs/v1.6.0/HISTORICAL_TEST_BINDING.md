# Historical test binding (v1.6.0)

Precedent: `docs/v1.5.1/HISTORICAL_TEST_BINDING.md` (the v1.5.0 records in v1.5.1). Three tests of
`tests/test_v151_docs.py` compare the PUBLISHED v1.5.1 records with the LIVE code: they rebuild the v1.5.1 registers
with `docs/v1.5.1/make_registers.py`, require the capability register to list every live id, and require this tree's
`src_digest` to equal the recorded v1.5.1 build digest. Every v1.6.0 source change (new registry keys, routes and ids)
makes them fail by design. The v1.5.1 registers are published records and are **not** regenerated for v1.6.0 code; the
v1.6.0 registers are a separate later deliverable (integrator). The same holds for the v1.5.1 fail-closed counterpart
`tests/test_v150_docs.py::test_V151_docs_v150_registers_are_history_not_regenerated`, which asserts that the live ids
missing from the v1.5.0 register are EXACTLY the two v1.5.1 additions: true on the v1.5.1 tree only.

The tests are preserved unchanged (only a decorator is added) and run only where they are true: on the v1.5.1 build
tree. The condition is computed (`tests/v160_binding.py`): the `src_digest` of this tree's `src/statexplore` (the build
rule of `tools/sx_provenance.tree_digest`, via `tests/v151_binding.src_digest`) must equal the v1.5.1 build's
`cb880f618bd1…4542` (368 files; build 2d8f5fd; identical source on the records trees up to e475285, the last dev/v160
commit before the first v1.6.0 source change a137b87). Not a blanket skip: on the v1.5.1 tree they run unchanged.

| Test | v1.6.0 tree | v1.5.1 records tree e475285 |
|---|---|---|
| test_v151_docs::test_V151_docs_registers_are_reproducible | declared skip (`V160_BINDING`) | passed |
| test_v151_docs::test_V151_docs_src_digest_is_the_candidate_build | declared skip | passed |
| test_v151_docs::test_V151_docs_capability_register_has_every_live_id_and_carries_v150 | declared skip | passed |
| test_v150_docs::test_V151_docs_v150_registers_are_history_not_regenerated | declared skip (`V151_BUILD_ONLY_V160`) | passed |
| test_v160_ifix_docs::* (4 new counterparts) | run | skip ("this tree is the v1.5.1 build") |

Fail-closed counterparts (`tests/test_v160_ifix_docs.py`), on every non-v1.5.1 tree:
- the recorded v1.5.1 identity is unchanged (candidate 2d8f5fd, src_digest cb880f61…) and this tree's digest differs;
- the published `capability_register_v1.5.1.csv` bytes are pinned (SHA-256 `480e3903…2abe`, identical at e475285);
- rebuilding with the v1.5.1 generator changes ONLY that register and ONLY by added rows; the added ids are exactly the
  live ids missing from the published register (no row removed or altered); positive control: the agreement keys;
- rebuilding with the v1.5.0 generator changes only its capability register, by exactly the two v1.5.1 ids plus the
  same post-v1.5.1 ids;
- adverse control: a copy of the source with one changed byte has a different digest (the predicate is computed).

Evidence run (2026-12-15): a tree extracted from e475285 (`git archive`, LF as stored; r\library junctions as for every
worktree) with the v1.6.0 versions of `tests/v160_binding.py`, `tests/test_v151_docs.py`, `tests/test_v150_docs.py`
and `tests/test_v160_ifix_docs.py` copied in: `pytest tests/test_v151_docs.py tests/test_v150_docs.py
tests/test_v160_ifix_docs.py` -> **38 passed, 6 skipped** (the four counterparts and the two v1.5.0-bound tests); the
binding predicate is true there, so all four bound tests ran and passed. Raw output and JUnit:
`E:\sx_v160_work\ifix\redgreen\rec151_binding.txt` / `.xml`. On the v1.6.0 integration branch the same selection:
38 passed, 6 declared skips (the four bound tests and the two v1.5.0-bound tests)
(`E:\sx_v160_work\ifix\redgreen\docs_green.txt`); before the binding: 4 failed (`docs_red.txt`).

## v1.6.0 capability register (integration round 3, 2026-12-15)

The v1.6.0 successor of the bound capability-register check:
`tests/test_v160_ifix_round3.py::test_V160_capability_register_is_generated_and_has_every_live_id`. The register
`docs/v1.6.0/capability_register_v1.6.0.csv` is written ONLY by `docs/v1.6.0/make_capability_register.py` (run with the
application's Python; `--check` compares) and the test requires the committed bytes to equal the generator's output.
Content: every row of the published v1.5.1 register carried (its v1.5.1 text and status kept as history columns), every
live id of the v1.5.1 families added since, and the v1.6.0 families (extension capabilities incl. the two Structured
Model Discovery workspace kinds as `cap:<key>`, every extension refusal / flag id, every extension education-code
route) with the binding route roster's planned disposition per id (refusal / flag ids) or per capability family. The
test recomputes the live id set and the roster dispositions independently, carries the v1.5.1 rows field by field,
and has an adverse control (a dropped id is detected). Qualification statuses (G0-G6) are not part of this register.
The v1.5.1-bound test above stays bound and unchanged.
