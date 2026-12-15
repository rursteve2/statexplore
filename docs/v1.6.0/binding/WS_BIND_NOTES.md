# WS bind — pre-implementation binding notes (handoff 13 §1)

Workstream `bind`, branch `v16/bind` (from dev/v160 = v1.5.1 records head + plan), 2026-12-14. No production code was
written. No test fixtures or registers were changed, and nothing was installed into `r/library`.

## 1. Deliverables (`docs/v1.6.0/binding/`)

| File | Content |
|---|---|
| `ROUTE_ROSTER.csv` | 626 production route rows covering all 84 matrix families at binding (703 after the appended infra2 / integration rows, see the addenda). Refusals are rows of their own. 197 distinct refusal/flag ids at binding (281 now). |
| `INHERITED_CROSSWALK.csv` | The 299 inherited registry rows: final v1.5.1 status, the v1.6 disposition and the route ids that touch each row |
| `CONTRACTS.md` | Per-family contracts, predeclared tolerance tiers, decided conventions with citations, extension points |
| `PACKAGE_REGISTER.csv`, `PACKAGES.md` | 38 package rows; 1 production addition; library plan; ATA impact |
| `PF_ALLOCATION.md` | PF105–PF130 confirmed free; campaign map with generators and oracles |
| `PERF_OFFLINE_PROTOCOL.md` | Pre-registered G4 matched performance and offline protocol |
| `OWNER_DECISION_REQUEST.md` | 8 decisions, no blocker |
| `gen/` | Generator scripts for the CSVs (`python3 -I gen/make.py`, then `xwalk.py`, then `pkgs.py`). Use them to regenerate instead of hand-editing. |

## 2. Route counts

There are 626 routes:
- **295 IMPLEMENT**
- **151 IMPLEMENT_CONDITIONAL** (gated by the predeclared calibration/oracle; a failure becomes a typed refusal under
  owner decision D5)
- **180 REFUSE_WITH_REASON**

17 IMPLEMENT rows carry a warning/flag id.

| Scope | IMPLEMENT | CONDITIONAL | REFUSE | Total |
|---|---|---|---|---|
| CORE | 293 | 16 | 106 | 415 |
| VERIFY | 2 | 135 | 74 | 211 |

| Group | IMPLEMENT | CONDITIONAL | REFUSE | Total |
|---|---|---|---|---|
| D derived data | 31 | 1 | 15 | 47 |
| R reliability | 37 | 7 | 26 | 70 |
| A agreement | 39 | 18 | 25 | 82 |
| F PCA/EFA | 37 | 11 | 21 | 69 |
| L mixed/longitudinal | 63 | 42 | 46 | 151 |
| M mediation | 4 | 12 | 7 | 23 |
| P power | 19 | 14 | 6 | 39 |
| I MI | 11 | 26 | 19 | 56 |
| V AMD | 4 | 13 | 11 | 28 |
| T teaching/education | 30 | 7 | 4 | 41 |
| X closeout | 12 | 0 | 0 | 12 |
| G gates | 8 | 0 | 0 | 8 |

| Workstream (13) | Routes | IMPLEMENT / COND / REFUSE |
|---|---|---|
| A corrections/infrastructure (D, X01–X03) | 57 | 41 / 1 / 15 |
| B reliability/scoring (R) | 70 | 37 / 7 / 26 |
| C agreement (A) | 82 | 39 / 18 / 25 |
| D PCA/EFA (F) | 69 | 37 / 11 / 21 |
| E advanced mixed (L01–L05, L10–L12) | 111 | 52 / 25 / 34 |
| F longitudinal (L06–L09) | 40 | 11 / 17 / 12 |
| G mediation/moderation (M) | 23 | 4 / 12 / 7 |
| H research design/power (P) | 39 | 19 / 14 / 6 |
| I MI (I) | 56 | 11 / 26 / 19 |
| J integration (V, T) | 69 | 34 / 20 / 15 |
| K qualification (X04, G) | 10 | 10 / 0 / 0 |

**No named VERIFY method is refused entirely.** Every VERIFY family has at least one positive (conditional) route. The
refusals are configuration-level, as allowed by contracts 03–06. Three refusals are tied to owner decisions:
- confirmatory bifactor ω_h (D3);
- multilevel multi-category MI (D7);
- survey MI (D4, if B is chosen).

**Coverage gaps versus today's code**, verified by reading it:
- There is no omega, ICC estimate, kappa, Bland–Altman, PCA or EFA. Only the inherited `alpha` key (psych::alpha)
  exists.
- There is no reverse-scoring op, no person/group-mean centring and no long→wide reshape.
- Mixed models have no crossed random effects, no non-time random slopes, no Poisson/NB/Gamma GLMM, no mixed offsets and
  no VPC. GLMM population predictions are refused.
- There is no simulation power: PF054 was never implemented.
- MI has no 2l methods and no GUI for custom contrasts or joint tests (the API exists).

## 3. Inherited crosswalk

**Count reconciliation:**
- The build snapshot (`in/References/v151_Build_Snapshot/capability_register_v1.5.1.csv`) and the repo final record
  (`docs/v1.5.1/capability_register_v1.5.1.csv`) both have **299 rows with identical, unique ids in the same order**.
  There is **no count discrepancy**.
- They differ only in three columns: `v151_status`, `qualification_pending` and `source_suite_outcome`.
  - Snapshot: NOT_RUN / PENDING for all rows.
  - Final: **PASS 274, REVIEW_REQUIRED 25**, qualification_pending `none`.
- The crosswalk uses the final status.

**Dispositions:**
- **252 UNCHANGED**, including re-affirmed refusals: MI-R15 mediation, MI-R18 selection, 4 education NOT_AVAILABLE
  routes, survey AMD validation.
- **33 EXTENDED_BY_ROUTE**: the inherited row stays valid and new routes add to it.
- **14 SUPERSEDED_CONDITIONAL**: an inherited refusal or NOT_AVAILABLE row is replaced by a positive route **only if**
  that conditional route is accepted. Otherwise the inherited refusal id stays in force. The rows are:
  - MI-R12, R13, R14, R16, R19 and R20 refusals;
  - `mi_pool:alpha`;
  - 7 education routes.

## 4. Package additions

**Production: GLMMadaptive 0.9-9 only** (D1). It is pure R, GPL-3.0-or-later, adds no new transitive dependencies and has
no DLL.

**Rejected for production:**
- glmmTMB (D2): AGPL-3; RTMB DLL dependency; a TMB 1.9.27 vs 1.9.25 ABI mismatch, verified.
- lavaan (D3).
- jomo (D7).

**Oracle-only library** (`E:\sx_v160_work\rlib_oracle`): irr, irrCAC, polycor, lavaan, statmod, glmmTMB+RTMB+TMB 1.9.27.

Library wiring needs no `worker.R` change: `R_LIBS` is set in `rbridge/worker.py`, and I verified the `.libPaths()` order
under `--vanilla`. The ATA needs a versioned runtime rule `CANDIDATE_INVENTORY_1.6.0` with a new additions list and pins.
`BASELINE_LOCK_PIN` is unchanged.

## 5. Decided conventions (CONTRACTS.md)

These are **not** sent to the owner.

**Reliability:**
- ω_t uses the observed total-variance denominator; the model-implied value is shown as well.
- ω CI: BCa bootstrap with B = 2000.
- α CI: BCa by default, Feldt as an option.
- KR-20 uses sample variances; KR-21 uses population moments.
- Polychoric correlations use the two-step estimator with `correct=0`.

**Agreement:**
- ICC CIs follow McGraw & Wong (exact or approximate).
- Bland–Altman limits use the Carkeet exact CI by default.
- κ variance follows Fleiss–Cohen–Everitt; Gwet's analytic variance is used for AC1/AC2.
- Krippendorff and Fleiss CIs use a subject bootstrap.

**Factor analysis:**
- Parallel analysis: permutation null, B = 1000, 95th percentile, SMC-reduced matrix for the FA criterion.
- Rotation: 50 starts, selected by objective.

**Mixed models:**
- df: Satterthwaite by default; KR for REML with few clusters.
- Boundary tests: χ̄² 50:50 mixture for one variance component, parametric bootstrap otherwise.
- GLMM marginalization: GH quadrature with Q = 30.

**MI and power:**
- MI pooling of mixed-model fixed effects uses ν_com = ∞.
- Adaptive power: batches of 200, min 400, max 5000, Wilson half-width ≤ 0.02, calibrated coverage.

**Tolerances:** tiers EXACT / CF / SF / REPLAY / OBJ / PAR / ROT / QUAD / BOOTFIX / MC, with a predeclared MC
multiplicity rule.

## 6. Implementation order (2–3 workstreams concurrently, OWN-160-04)

**Shared hotspots.** Many workstreams touch these files. Workstream A should first add **registration hooks**, so the
others append in their own modules instead of editing shared lists:
- `builders.SPECS`
- `core/registry.py` `NEW_KEYS`
- `core/typed_adapters.ADAPTERS`
- `analysis/mixed.py` `MixedSpec`
- `viz/payload._ADAPT`
- `teaching_library/schema.SIM_IDS`
- `export/edu_code_routes/__init__._routes`

| Wave | Concurrent workstreams | Why this order |
|---|---|---|
| 0 (integrator, short) | Integrator: `rlib_v160` + `R_LIBS` wiring (after D1), oracle library, PF v0.18.0 skeleton and contract template; K starts runner F160 and harness 1.1.0 | Everything else depends on the environment and fixture skeleton |
| 1 | **A** (lineage DAG, typed schema 0.12, scoring, reshape/inspector, centring, structure_checks, registration hooks, X01 profile) ∥ **B** (R01, R02, R04, R05, R07, R08 direct formulas) ∥ **C** (A01–A05, A07, A09) | B and C need only typed-result hooks and no lineage; R09/R10 wait for A's scoring |
| 2 | **D** (F01–F09; owns `analysis/factor.py` matrices and polychoric shared with R03/R06) ∥ **E** (L01 builder, L02–L05, L10–L12; uses A's D04/structure checks) ∥ B/C finish (R03, R06, R10, A06, A08 after D and E foundations) | R03/R06 reuse D's polychoric and fa layer; A06/A08 reuse E's lme4 builders |
| 3 | **F** (L06–L09; needs E's builder) ∥ **H** (P01–P06; needs E's fits) ∥ **G** (M01–M05; needs E/F) — run at most 3 | Mediation and power both depend on stable mixed-model specs |
| 4 | **I** (I01–I08; needs E fits for pooling, D for I06, A for I02) ∥ **J** (V01–V04 on E/F; T01–T05 for every shipped route; concise code) | Integration and teaching need the final route set |
| 5 | **K** (kit/ATA extension 1.6.0, PF campaigns run, Q1/Q2, PERF blocks, OFFLINE) | Frozen candidate |

**Oracle-first rule.** For each campaign, the PF reference generator, `expected.csv` and tolerances are committed **before**
the matching production code is run against them. Prefer that the oracle is written by a different workstream session
than the one writing the production route.

## 7. Merge risks and checks for the integrator

**Files touched outside this workstream's area:** none. Only the new `docs/v1.6.0/binding/` was added.

**Needed later:**
- An ATA versioned runtime extension (PACKAGES §5).
- New kit cases for the new GUI workspaces.
- Runner F160 offline/perf contracts as in PERF_OFFLINE_PROTOCOL.

**Before freezing PF v0.18.0:** check PF105–PF130 against the **private** v0.17.0 original. Only the public-1 derivative
was available here.

## 8. Limitations

- The tolerances and conventions are bound here, but none has been run against the app yet; no app code exists.
- Package checks used CRAN binaries downloaded on 2026-12-14 into a scratch library. The integrator must archive those
  exact ZIPs (SHA-256 in the register) for offline installation.
- Route GUI surfaces for new workspaces (`gui/pages/reliability.py`, `factor.py`, `scale.py`, `mlmed.py`) are proposed
  file names, not existing pages.

## Addendum (integration workstream ifix, 2026-12-15): roster rows appended after binding
`gen/roster_b.py` appends rows LAST (every binding row keeps its position and bytes; the regenerated CSV's prefix is
byte-identical to the previous file): infra2 +6 (workstream A, WS_INFRA2_NOTES section 4) and the integration +22
(workstream column `INT`: refusal / flag ids that workstreams C, D, E and the integration declared outside the roster,
including the OWN-160-16 A08 interval flags and the D01 factor-score ids). Current totals (`python3 -I gen/make.py`):
**654 rows**, 232 distinct refusal / flag ids; IMPLEMENT 309, IMPLEMENT_CONDITIONAL 151, REFUSE_WITH_REASON 194;
CORE 433 (299 / 16 / 118), VERIFY 221 (10 / 135 / 76). The tables in section 2 are the binding-time counts.
Every id declared in an `extensions/ws_*.py` REFUSALS hook is now a roster row
(`tests/test_v160_ifix_registry.py::test_INT_every_declared_refusal_id_is_a_roster_row`).
Note (round 2): `gen/xwalk.py` and `gen/pkgs.py` now read and write relative to `gen/` (they used the bind worktree's
absolute paths); regenerated in the integration worktree both reproduce the committed CSVs byte for byte.


## Addendum 2 (integration round 2, 2026-12-15)
+16 rows (workstream `INT`) for the ids that workstreams F (long) and H (power) declared outside the roster
(`l06.*`, `l07.time.undeclared`, `l08.*`, `p01.known_cov_family`, `p03.capacity_exceeded`, `p06.*`); prefix of the CSV
byte-identical. Totals: **670 rows**, 248 distinct refusal / flag ids; IMPLEMENT 313, IMPLEMENT_CONDITIONAL 151,
REFUSE_WITH_REASON 206; CORE 442, VERIFY 228.

## Addendum 3 (integration round 3, 2026-12-15)
+33 rows (workstream `INT`) for the ids that workstreams G (med, 14), V (amd, 5) and I (mi, 14) declared outside the
roster (`m01.*`, `m03.*`, `m04.*`, `m05.*`, `v02.forecast.unsupported_engine`, `v02.validation.*.uncalibrated`,
`v03.preprocess.full_data_learned`, `i02.score.definition`, `i03.*`, `i04.pool.unsupported_model` (OWN-160-17: MMRM /
GEE pooling after MI), `i04.pool.imputation_design`, `i05.pool.calibration_failed`, `i07.*`); prefix of the CSV
byte-identical. Totals: **703 rows**, 281 distinct refusal / flag ids; IMPLEMENT 318, IMPLEMENT_CONDITIONAL 151,
REFUSE_WITH_REASON 234; CORE 451, VERIFY 252.
