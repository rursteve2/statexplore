# StatExplore v1.4.0 candidate beta.3 — closure pass on the re-audit corrections

- Tree: `E:\sx_b3_aud3`, commit fef4274 (read-only; `git status` shows only the untracked `r/library` junction).
- Change: `f5d1337..fef4274` (28 files). Re-audit: `E:\sx_b3_work\aud2\BETA3_REAUDIT_REPORT.md`.
- Developer claims checked: `WS_FXC_NOTES.md`, `WS_FXD_NOTES.md`.
- All scripts and raw outputs: `E:\sx_b3_work\aud3\` (`sep\`, `d03\`, `eng\`, `iso\`, `runs\`, `evid\`, `docs\`).
- The EVID tools slice (`aud3\evid\`) and the registers slice (`aud3\docs\`) were audited by two delegated auditors.
  I did not re-run their simulations. I read the generator lines behind RB-02 and RB-03 and re-ran RB-04 myself.

## Verdict: GO-with-fixes

No P0, P1 or P2. Every original re-audit reproduction was re-run and all of them now give the required result.
Four new P3 findings need a fix or an owner disposition before freeze:

- **RB-01** (product): the new retry logic reports one kind of separated fit as converged. f5d1337 flagged it.
- **RB-02, RB-03** (registers): the gate can be met with an incomplete suite or with failing evidence.
- **RB-04** (procedure): following the integrator procedure makes five tests of `tests/test_b3_fxd.py` error.

## Closure table

| Id | Sev | Result | Evidence |
|---|---|---|---|
| RA-01 | P3 | CLOSED for the original repro; see RB-01, RB-05 | `sep\e080.out`: E080 and E148 `convergence=0 separation=FALSE` (were flagged). `sep\oracle_small.out`: `agree 1660 disagree 0` (was 2 false flags). `sep\app_paths.out`: ordinary analysis `converged: True`, no separation message. |
| RA-02 | P4 | CLOSED for the original repro; see RB-01 | `sep\e080.out`: E036, E070, E078 converged. `sep\oracle_near.out`: `agree 899 disagree 0`; N272 converged, N508 named `separation`. |
| RA-03 | P3 | CLOSED | `docs\sim2_out.txt`: skipped / xfailed / failed C23 test gives PARTIAL, gate OPEN. `docs\sim3_out.txt`: all ATA nodes skipped gives 21 PARTIAL (was COVERED). |
| RA-04 | P3 | CLOSED | `docs\sim2_out.txt` g4: all 307 carried kit checks FAIL, 0 rows citing them stay COVERED (was 100). |
| RA-05 | P3 | CLOSED | `docs\sim1_out.txt` S1: honest import gives 21 of 21 ATA-only rows COVERED, 214 COVERED, gate met, `COMPLETE`. |
| RA-06 | P3 | CLOSED | `docs\sim4_part1_out.txt`: G25 at PENDING / PARTIAL / GAP / blank keeps G1 OPEN and names the row. |
| RA-07 | P4 | PARTIALLY CLOSED | `sep\app_paths.out`: ordinary, comparison and Discovery record `lpSolveAPI 5.5.2.0.17.15`; no `car`. Portable candidate export still declares only `nnet` (RB-06). |
| RA-08 | P4 | PARTIALLY CLOSED | `evid\d1_decl.out`: all 36 original cases give the true count or REFUSED. New wrong-id shapes at exit 0 (RB-09). |
| RA-09 | P4 | CLOSED | `evid\s3.out` v07 ACCOUNTED; `evid\b5_nodeid.out`. |
| RA-10 | P4 | PARTIALLY CLOSED | `evid\s5_sanitize.out`: original leaks replaced or refused. Traceback on malformed XML, new over-replacement, stale output files (RB-08). |
| RA-11 | P4 | CLOSED | `evid\s4_bat.out`: stale `nodes.csv` removed; missing declaration gives a named reason. |
| RA-12 | P4 | PARTIALLY CLOSED | `evid\s2_forge.out` 06, 07, 16 now rc 1. v11 still prints contradictory count lines (RB-09). |
| RA-13 | P4 | PARTIALLY CLOSED | Severity / status parsing, `test_b3_docs.py` and `readme_state()` closed (`docs\sim4_part1_out.txt`, `probes_out.txt`, `sim5_out.txt`). The suite and ATA node lists still carry no commit of their own (disclosed). |
| RA-14 | P4 | PARTIALLY CLOSED | Registry, R text, release notes and `make_registers.py` statements corrected (grep: no "exact linear-programming" left in `src`). Unchanged: `WS_FXB_NOTES.md:49` (erratum only in `WS_FXD_NOTES.md`), `packaging/acceptance_kit/README.md:90`. |
| RA-15 | P4 | CLOSED | `iso\mut_m7.out`, `mut_m4.out`: each mutant now fails exactly the new test (1 failed, 14 passed); unmutated 15 passed. |
| AUD-04 | P3 | CLOSED; see RB-02 | Generator reproduces the 8 committed CSVs byte for byte; 0 rows COVERED at PENDING (`docs\sim1_out.txt` S0). |
| AUD-05 | P3 | CLOSED; see RB-03 | Gate derived over every defect and crosswalk row, G25 / G27 included. |
| AUD-11 | P4 | PARTIALLY CLOSED | Module-path bullet closed (RA-09). Sanitizer residuals remain (RB-08). |
| AUD-13 | P4 | PARTIALLY CLOSED | As RA-14. BETA2-AUD-05 still reads `P3` in the defect CSV; 26 `{{PENDING…}}` placeholders remain for the integrator. |

## New findings

| Id | Sev | Status | Area | Finding |
|---|---|---|---|---|
| BETA3-RB-01 | P3 | CONFIRMED | D03 | A separated fit is reported converged when a later LP attempt returns the origin |
| BETA3-RB-02 | P3 | CONFIRMED | Registers | A suite with missing nodes gives COVERED rows and `COMPLETE` |
| BETA3-RB-03 | P3 | CONFIRMED | Registers | The gate is met while suite nodes and kit checks fail |
| BETA3-RB-04 | P3 | CONFIRMED | Procedure | After the integrator procedure, five tests of `test_b3_fxd.py` error |
| BETA3-RB-05 | P4 | CONFIRMED | D03 | Overlaps of 1e-9 SD or less are flagged "no finite MLE"; 1e-7 to 1e-8 SD are left not converged |
| BETA3-RB-06 | P4 | CONFIRMED | D03 | Portable candidate export does not declare `lpSolveAPI` |
| BETA3-RB-07 | P4 | CONFIRMED | Registers | Import and gate hardening; gaps in the procedure text |
| BETA3-RB-08 | P4 | CONFIRMED | EVID | Sanitizer: traceback, over-replacement, stale outputs, exotic leaks |
| BETA3-RB-09 | P4 | CONFIRMED | EVID | Deriver, reconciler and runner residuals |

### BETA3-RB-01 — separated fit reported converged (P3, CONFIRMED, regression)
- **Where:** `src/statexplore/analysis/multinom_rule.py:153-173` (retry loop: `if (m <= 1e-3) FALSE` on any attempt);
  basis rank cut `:101` (`sv$d > sv$d[1] * 1e-9`).
- **Repro:** `sep\j502.R` → `j502.out`, `sep\j502b.R` → `j502b.out`, `sep\app_j502.py` → `app_j502.out`. Data: n = 500,
  K = 5, quasi-complete separation on `x1` (ties at 0), `x4 = x1`-like with relative noise 1e-9, model
  `y ~ x1 + x2 + x4`.
  ```
  f5d1337: conv=1 id=multinom.fit.separation sep=TRUE  max|coef|=298
  fef4274: conv=0 id=                        sep=FALSE max|coef|=3.97e+14  flat=-8.51e-17 it=50
  attempt {}:                    status 0  max|c| = 1         rows below -tol: 365 of 2000
  attempt {scaling,simplextype}: status 0  max|c| = 1.26e-13
  x1 separates exactly: TRUE;  y ~ x1 alone: TRUE;  y ~ x1 + x2: TRUE
  ```
  App level: Model Comparison shows `large … 'converged': True` with no message. Discovery flags `y ~ x1` and
  `y ~ x1 + x2` as separated but shows `y ~ x1 + x4` and `y ~ x1 + x2 + x4` with no flag. Ordinary analysis refuses
  the fit ("information matrix is singular"), so only comparison and Discovery are affected.
- **Cause:** the basis drops the direction with relative singular value 5.7e-10, so the exact separating direction
  (`x1`) is only in the span to 1e-9. The first attempt returns a box vertex that fails the 1e-9 re-check by a
  factor of about 8. The second attempt (no scaling) returns the origin, and that is taken as "not separated".
- **Scale:** 1 of 700 sets in family J and 1 of 400 separated sets in family K (`sep\sweep3.out`, K444; both
  oracle-confirmed, `oracle_j.out`, `oracle_k.out`). Both are quasi-separated with the collinearity noise at 1e-9,
  the basis cut. One further K set went from `separation` to `not_at_mle`. No case without a nearly aliased pair.
- **Suggested fix:** do not accept the origin from a later attempt once an earlier attempt returned a point on the
  box; return inconclusive (then `not_at_mle` unless the information bound clears it). Alternatively re-check the
  certificate against the full scaled design, or align the basis cut with the certificate tolerance. Add J502 to
  `tests/test_b3_fxc.py`.

### BETA3-RB-02 — incomplete suite gives COVERED and `COMPLETE` (P3, CONFIRMED by the delegated auditor; code read by me)
- **Where:** `docs/v1.4.0-beta.3/make_registers.py:183-187`: completeness is "every test file has at least one node".
- **Repro:** `docs\sim2_out.txt` (1 of 27 wildcard matches present, or 1 of 9 parametrizations: 214 of 214 COVERED);
  `docs\sim5_out.txt` (every second node, 2,035 of 4,065: `COMPLETE`). `--deselect`, `-k` and `-x` leave no trace
  in JUnit (`docs\sim6_out.txt`).
- **Effect:** needs a deselected or interrupted group, not a default run.
- **Suggested fix:** import a `pytest --collect-only -q` list of the final tree and require the node set to equal it.

### BETA3-RB-03 — gate met while evidence fails (P3, CONFIRMED by the delegated auditor; code read by me)
- **Where:** `make_registers.py:872-892` (`gate_state` reads only defect statuses and crosswalk dispositions);
  `:188-205` (the count constants accept failures as long as they are stated).
- **Repro:** `docs\sim6_out.txt`: 57 failed nodes in `test_b3_fxd/fxc/fxa/fxb/iso.py` and 34 kit checks FAIL give
  `G1: CORRECTED_PENDING_VERIFICATION | COMPLETE` with `KIT_RESULT = 'Overall FAIL 296/330'`. `docs\sim3_out.txt` c9:
  all 2,810 nodes not cited by a crosswalk row failed, 214 COVERED, gate met.
- **Suggested fix:** the gate requires zero failed / error nodes, kit Overall PASS and all ATA nodes passed, or named
  exceptions. Otherwise an owner disposition that failures are registered as defects by hand.

### BETA3-RB-04 — the integrator procedure breaks `tests/test_b3_fxd.py` (P3, CONFIRMED, re-run by me)
- **Where:** `tests/test_b3_fxd.py:129-133`: the fixture substitutes `^NAME = "PENDING"` in the tree's generator and
  asserts one substitution.
- **Repro:** `runs\fxd_after_procedure.out`, on the delegated auditor's export at the state after steps 1–5
  (`docs\proctree`): `6 passed, 5 errors` (ra_03, ra_04, ra_05, ra_06, ra_13). On the pinned tree: 11 passed.
- **Effect:** the commit that holds the imported registers fails the suite it was meant to pass.
- **Suggested fix:** substitute whatever value is present, or inject overrides after the constants block.

### BETA3-RB-05 — resolution limit of the certificate (P4, CONFIRMED)
- **Where:** `multinom_rule.py:150` (`tol <- 1e-9 * rowSums(abs(Z))`), reason text `:236`.
- **Repro:** `sep\sweep2.R i I` → `i.csv`, `sweep2_i.out`. Family I: one crossing pair per boundary, overlap 10^-k SD.

  | Overlap (SD) | Sets | Converged | `separation` | `not_at_mle` |
  |---|---|---|---|---|
  | 1e-2 to 1e-6 | 150 | 105 | 45 (all oracle-separated: the `x1 + x2` models) | 0 |
  | 1e-7, 1e-8 | 60 | 13 | 20 | 27 |
  | 1e-9 to 1e-15 | 210 | 0 | 210 | 0 |

- **Effect:** for `y ~ x1` an MLE exists at every overlap above zero, so about 140 sets at 1e-9 or below carry a
  false "no finite maximum likelihood estimate exists (verified … certificate)". My oracle cannot resolve this
  scale either (3 disagreements, 18 failures). Such data are separated for practical purposes.
- **Suggested fix:** state the tolerance in the registry limitation and release notes; no code change needed.

### BETA3-RB-06 — portable export omits `lpSolveAPI` (P4, CONFIRMED)
- **Where:** `src/statexplore/export/exporters.py:454-458` (`"multinomial": ["nnet"]`), used at
  `gui/pages/discovery.py:2395` and `exporters.py:405-407`.
- **Repro:** `eng\eng_check.out`, last two lines: the rule-2 text calls `lpSolveAPI` and `nnet`; the bundle declares
  and checks only `nnet`.
- **Effect:** on a machine without the package the script runs, and a separated candidate is flagged `not_at_mle`
  instead of `separation`.
- **Suggested fix:** `"multinomial": ["nnet", "lpSolveAPI"]`.

### BETA3-RB-07 — register hardening and procedure gaps (P4, CONFIRMED by the delegated auditor)
- `make_registers.py:869, 976-979`: `("ACCEPTED_DECISION", "")` or `"TBD"` as approval text meets the gate.
- `:1057-1058`: `--import-kit` accepts a build marked `+ local changes`.
- `:1042-1043`: a privacy-refused suite import leaves the unsanitized file on disk.
- `:209`: only `recon.json` is re-hashed after an ATA import; deleting or replacing the other files keeps 214 COVERED.
- `:1029-1034`: `<failure>` then `<skipped>` is recorded as skipped; a missing or truncated XML gives a traceback; a
  test that fails in the call and errors in teardown cannot be imported ("duplicate node").
- Procedure text: step 2 does not say how groups are formed, that pytest must run from the repository root, or that
  `tools/sanitize_junit.py` comes first. B3-REQ-E2 stays OPEN until `docs/v1.4.0-beta.3/audit/` exists; not mentioned.
- X14 cites a test that skips unless `E:\sx_b2_work\ata\configured\run2` exists; elsewhere the row stays PARTIAL.

### BETA3-RB-08 — sanitizer (P4, CONFIRMED by the delegated auditor)
- `tools/sanitize_junit.py:269, 310-311`: malformed XML gives `KeyError: 'testcases'`; the docstring says "never a
  traceback" (`evid\b3_cli_traceback.out`).
- `:87-88`: the new 8.3 pattern rewrites unrelated text at rc 0 for long user names: `model y~1+x failed` becomes
  `model <user>+x failed` (`evid\b3_sanitize.out` O1, O2). Introduced by this correction.
- `:304-316`: a refused run leaves the earlier run's files in the output folder (S1).
- `:91-101, 187-190`: NFD, doubly escaped and doubly URL-encoded names leak at rc 0 (L1–L3).
- `:155`: a host name that is a common word is replaced inside other words (O4).

### BETA3-RB-09 — deriver, reconciler, runner (P4, CONFIRMED by the delegated auditor)
- `tools/ata_configured/subtest_declaration.py:135-137`: nested `subTest` ids are derived in the wrong order, so an
  honest run is refused (`evid\b2_e1.out` e9). `:176-178, 276-279`: reassigned loop variable, class-body alias,
  `__test__ = False`, duplicate function names still exit 0 with wrong ids. Every case ends REJECTED. The real
  adapter has none of these shapes.
- `tools/ata_junit_reconcile.py:529-533, 577-580, 611-618`: v11 still prints contradictory count lines.
- `tools/ata_configured/run_configured_suite.bat:29`: `ata_env.txt` and `run_mode.txt` survive a refused run.

## Verified

### Separation detector (`aud3\sep\`)
- **Original sweep, same designs** (`small.bin` is byte-identical to aud2) against the same independent oracle:

  | Run | Sets | Agree | Notes |
  |---|---|---|---|
  | small (A, B, C, E, G) | 1,660 | 1,660 | was 1,658 plus 2 false flags and 3 legitimate fits not converged |
  | near (N, M) | 899 | 899 | N518: oracle fails as before; app says `separation` |
  | large (F) | 18 | 18 by construction | worst time 35.8 s (was 37.9 s). The oracle was not run on F, as in aud2 |

- **New families, each set also fitted with the LP forced inconclusive** (`sweep2.R`):

  | Family | Sets | Oracle agree | Notes |
  |---|---|---|---|
  | H: K 5–8, random | 500 | 500 | 144 separated |
  | I: overlap 1e-2 to 1e-15 SD | 420 | see RB-05 | |
  | J: separated, offsets, scales, near-collinear | 700 | 699 | RB-01 (J502) |
  | K: separated plus nearly aliased pair | 600 | 596 | RB-01 (K444), 1 `separation` → `not_at_mle`, 2 oracle failures |
  | L: legitimate, offsets up to 1e6 SD | 400 | 400 | 6 legitimate fits `not_at_mle` (Newton stops at 50 steps; not compared with f5d1337) |
  | Q: factors with empty cells, K 3–6 | 400 | 400 | 331 separated |

- **Information bound** (`sx_mn_sep_excluded`): I re-derived it. For a separating direction v, v'g = Σ E_p[δ] ≥ 0,
  v'Iv = Σ Var_p(δ) ≤ max δ · v'g, Cauchy–Schwarz gives v'g ≤ λ√(v'Iv), and the uniform-probability variance gives
  v'I₀v ≥ max δ²/(2K). So flatness ≤ 2Kλ² holds exactly at any full-rank estimate, and the argument is sound. The
  decrement, rank and flatness are taken at the same final state (`:193-225`). I found no counterexample: of 1,739
  separation-flagged sets in H, I, J, L and Q, none is cleared when the LP is forced inconclusive. RB-01 does not
  come from the bound.
- **Certificate threshold:** `sep\lamk.out` confirms λ_K = 1, 0.382, 0.268, 0.209, 0.172 for K = 2..6 and
  √(λ_K/(K−1)) ≥ 1/K for K = 2..100, so the `0.5/K` test has a factor 2 margin.
- **Determinism:** 5 repeated fits identical (`nolp.out`); the retried sets repeat identically (`e080.out`).
- **LP missing:** separated fits stay not converged (`nolp.out`).
- **E080 with `x1 + x2`:** still flagged in comparison and Discovery. The oracle confirms those two models are
  separated (`oracle_e080b.out`: agree 4), so this is correct.
- `d03\t1.out` differs from aud2 only in the reason text; `d03\t2.out`: all 8 separated sets flagged.

### `FAMILY_PACKAGES` / `_engine_id` (`aud3\eng\eng_check.out`)
- All 13 historical searches in `tests/fixtures` (lmm, gaussian, multinomial): continuation and reuse decisions are
  identical under f5d1337 and fef4274.
- Synthetic records: for every non-multinomial family a record without `lpSolveAPI` equals the current identity,
  and the identity is still sensitive to each of the nine earlier packages. Multinomial records without the package
  are refused; only unreleased beta.3 builds wrote such rule-5 rows.
- Worker-to-worker comparison uses all ten packages. The reuse tuple is computed at run time and never stored.

### Registers and integrator procedure (delegated; `aud3\docs\`)
- **Without genuine evidence:** every attempt failed closed except RB-02 and RB-03 (and the RB-07 items).
- **With honest evidence:** the real collected node list (4,065 nodes), six declared X07 skips, 330 kit checks and
  395 ATA nodes give 214 COVERED, 3 NOT_IN_V1_4_SCOPE, G27 ACCEPTED_DECISION, gate met, `COMPLETE`.
- **Procedure:** steps 1–6 run as written through the command line; `tests\test_b3_docs.py` gives 8 passed at the
  imported state. Step 1 must come first (enforced); the rest is order-independent. Problems: RB-04, RB-07.
- Generator output is byte-identical over two runs; the CSV diffs in the change are explained by the generator.

### Pytest files on fef4274 (one at a time)
`test_b3_fxc` 7 passed, `test_b3_fxa` 7, `test_b3_d03` 22, `test_b3_iso` 15 (through the mutation harness, unmutated),
`test_b3_evid` 22, `test_b3_fxd` 11, `test_b3_docs` 8.

## Not verified
- The full suite (running elsewhere), the frozen executable and the portable kit; kit case B3 was not re-run.
- A real beta.3 suite, kit or qualification ATA run: all register imports used synthetic evidence in the tools' formats.
- A full configured adapter run of fef4274 through the real `.bat`.
- RB-01 at app level on f5d1337 (the old verdict was taken at R level with the f5d1337 helper text).
- Whether RB-01 can occur without a nearly aliased predictor pair; none found in about 4,700 sets.
- The six legitimate `not_at_mle` fits in family L against f5d1337.
- lpSolve behaviour on another machine or BLAS.
- `tests\test_b3_iso.py` on a real display.
- The delegated auditors' simulations (not re-run by me, except RB-04).
