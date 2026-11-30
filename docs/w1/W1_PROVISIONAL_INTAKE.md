# W1 (Alpha.3, Milestones A+B) — provisional track: intake and first slice

**Directive:** SX-REV4-W0W1-01 (2026-11-30), track 2. **Status: PROVISIONAL_W0_DEPENDENCY.** Nothing here is
qualified, merged into W0, released, or able to satisfy a formal W1 gate. W0 is not accepted; formal W1 work
(re-freeze of contracts, R0–R11 rounds, Fable and external review) starts only after external W0 GO, explicit owner
acceptance and recorded owner authorization to continue W1. No W2 (C+D) work.

## Isolation

| Item | Value |
|---|---|
| Branch | `dev/w1-ab-provisional` (separate worktree `E:\sx_w1_dev`) |
| Base | `ae3db1163f6c1048d99f90f07c9515c76f8267b0` (QA-ATA.3 docs commit; source = `5f77a74`, app src = `cd0fbfe`) |
| W0 closure branch | `qa/w0-closure` (never merged here; reconcile with the final accepted W0 commit later) |
| Evidence namespace | `E:\sx_w1_work` (separate from W0 `E:\sx_w0c_work`) |

## Intake (W1.01)

Current t-test path (inventory 2026-11-30): GUI `gui/pages/analysis_builder.py` → `analysis/framework.validate /
run_analysis` → `analysis/builders.py` (`_one_sample`, `_independent(welch)`, `_paired`; SPECS keys `t_one_sample`,
`t_independent`, `t_welch`, `t_paired`) → `analysis/session.RSession.run` (provenance schema 1, identity schema 4)
→ `rbridge/worker` / `r/worker.R` → `framework._parse_table` → `core/schema.AnalysisResult` (schema 1, tables only)
→ `gui/result_view` → `export/exporters` (+ `export/historical.resolve`) → `core/project` (SQLite).

Gaps found (to plan, not fixed in this slice):

* No capability registry: `builders.SPECS` is the de facto catalogue; no feature status, estimand or operations.
* Ordinary results have no test/fit ID (only a random result ID); typed estimand / effect / CI fields absent.
* `export.fit_expectations` reads only "Model fit" tables: an exported t-test script carries no numeric self-check.
* `AnalysisResult.from_dict` raises `TypeError` on an unknown top-level key (forward-compatibility hazard for the typed
  result migration).
* `interpret.brief` returns nothing for t-tests.
* Welch d / g interval: `effectsize::cohens_d(pooled_sd = FALSE)`; Milestone A C03 forbids reusing the pooled
  noncentral-t interval and its method is not yet established → typed `proposed`, not advertised as verified.

## First bounded slice (implemented, provisional)

* `src/statexplore/core/registry.py`: immutable registry, one record per production key (parity with `SPECS`
  enforced), C01–C04 explicit configurations (`implemented_unverified`), every other key `retained_legacy` with no
  advertised operation beyond the existing ordinary analysis; unknown key / configuration / operation fail closed.
* `src/statexplore/core/typed_result.py`: versioned adapter deriving the Architecture §4 record (capability, config,
  execution status, source identity, sample, estimand, hypothesis with log10 p, effects with CI method/status, test
  ID) from an existing t-test result without changing it; strings, malformed tables, undeclared effects, missing
  provenance refused; one-sided intervals typed with an explicit unbounded side (R `Inf` arrives as JSON null).
* `tests/test_w1_registry.py` (10 tests): registry parity / immutability / fail-closed; real R runs of all four
  t-tests checked against SciPy (independent oracle: t, df, p, log10 p, CI, mean difference orientation, pooled /
  unpooled d, d_z, noncentral-t d_z interval by SciPy `nct` inversion); test identity (same request same ID, same n
  with different rows another ID, other options / estimator another ID); failed results typed without numbers.

Results (`E:\sx_w1_work\logs`): `w1_c.txt` — 71 passed (test_analyses, test_backward_compat, test_w0, test_w1_registry).

## Next provisional groups (dependency order kept)

1. W1.01 remainder: registry parity across AMD, code, plot and transfer; typed records persisted alongside results with
   versioned migration (old projects and exports unchanged); fix the `from_dict` forward-compatibility hazard;
   stale-export and worksheet-collision negative controls; Fable audit of the architecture and identity boundary.
2. W1.02 (ordinary tests and enhancements) only after the W1.01 contracts are frozen and audited.

All of it is re-validated against the accepted W0 adapter before formal qualification.
