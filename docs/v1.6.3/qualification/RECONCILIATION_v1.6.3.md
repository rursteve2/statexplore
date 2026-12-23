# v1.6.3 reconciliation (owner decision 9 = OWN-163-09.1 … 09.7), developer side, pre-freeze

Basis: the v1.6.2 suite of record (SoR) of build dc386fb (`E:\sx162sor`, RECONCILED, 9869 PASS / 265 declared skips),
its trace `docs/v1.6.2/qualification/trace_v162/` and `docs/v1.6.2/qualification/RECONCILIATION_NOTES.md`. Every item
below is either implemented in this branch (and still to be re-run on the v1.6.3 suite of record at the freeze) or an
evidence plan whose items stay **OPEN / PENDING** until verified. Mapping a route to a test is not acceptance.

| # | Decision | State before the freeze | At the freeze |
|---|---|---|---|
| 1 | X02.backlog_p4 record-level regression | DONE (records) | run in the SoR (stage v163_records) |
| 2 | X04 skip explanations accepted | DONE (accepted; no change) | frozen runtime + G4 offline retained |
| 3 | 142 conditional routes, route-level | MAP GENERATED: 45 + 40 mapped, **57 OPEN** | regenerate on the v1.6.3 SoR |
| 4 | Unused skip declaration retained | DONE (kept unchanged) | report again if still unused |
| 5 | PF019 scope / PF118 / PF128 / PF129 / PF123 | EVIDENCE PLAN (items PENDING) | collect per item |
| 6 | PF130 successor record | PLAN (append-only) | bind from the v1.6.3 gate evidence |
| 7 | Two W2L refusal ids separately | DONE: tool 1.1, trace rechecked on the v1.6.2 SoR | re-run on the v1.6.3 SoR |

## 1. X02.backlog_p4

The route is `X02.backlog_p4` "P4 backlog dispositions" (v1.6.0 roster `docs/v1.6.0/binding/gen/roster_b.py`, family
X02 = replay of the v1.5.1 audit under PF129; the v1.6.0 / v1.6.1 / v1.6.2 binding mapped no node: NO_EVIDENCE_FOUND).
The record it refers to is the backlog the v1.5.1 closeout carried into v1.6 (`docs/v1.6.0/closeout/CARRY_FORWARD.md`
section B: the 27 disclosed, not corrected P4 rows of the final `docs/v1.5.1/defect_register_v1.5.1.csv`: 17 OPEN, 3
DISCLOSED_PENDING_OWNER_REVIEW, 7 ACCEPTED_DECISION; the 6 CLOSED P4 rows not carried).

`tests/test_v163_records_reconciliation.py` replays it at record level: both record files pinned by SHA-256; the 27
ids and their dispositions (literal copy of the record) equal the register's P4 rows by status; the CF table holds
CF-10 … CF-34 with matching status columns (CF-03 / CF-04 carry V150-PF17-01 / V150-MIGUI-02); the closed six are the
non-carried ones; no P4 row of any register v1.5.1 … v1.6.3 carries a PASS status (P4 never enters a pass numerator);
a red control (a flipped status, a dropped id, a PASS status) makes the replay fail. The v1.6.3 matrix maps the three
nodes to the route (`REMAP` in `docs/v1.6.3/make_registers.py`, v163_change `REMAP_V163`). This is record evidence for
the disposition records, not a re-verification of the 27 underlying observations.

## 2. X04 skips

The three `tests/test_v160_infra_x04.py` RUNTIME_CONDITION skips stay predeclared and unchanged; frozen-layout evidence
(kit `V16.runtime.glmmadaptive`, ATA runtime inventory) and the G4 offline round are retained (owner-run).

## 3. Conditional routes (142)

`qualification/make_conditional_map.py` -> `qualification/CONDITIONAL_ROUTE_MAP_v1.6.3.csv` (one row per
IMPLEMENTED_CONDITIONAL* route of the v1.6.2 trace; method in the generator header): route tokens = the shortest suffix
of the route id that no family sibling shares; the configuration (the route's condition) from the v1.6.0 roster.

| Class | Routes | Meaning |
|---|---:|---|
| ROUTE_NAMED_NODE | 45 | a passing SoR node whose test name carries the route token(s): exact node ids listed |
| SHARED_INVARIANT_WITH_ROUTE_CONDITION | 40 | the token(s) appear in the source (body / parametrization) of shared passing nodes, and refusal coverage exists (typed family ids asserted in mapped nodes, or a REFUSAL_VERIFIED refusal route of the family) |
| OPEN | 57 | family-level mapping only: no passing mapped node names the route condition (L08 8, L05 7, P02 6, L11 5, L10 3, P05 3, V02 3, 2 each R03 / A06 / F08 / L09 / I02 / I03 / I04 / V01, 1 each D03 / F03 / L07 / M04 / I06 / V03) |

The search locates nodes; it does not read their assertions. The listed nodes are exact ids for the reviewer to confirm;
the 57 OPEN routes stay OPEN (no assertion invented). Closing them needs new route-specific tests (a later release or an
owner decision), not a re-labelling. Test: `test_conditional_route_map_covers_the_142_routes_with_existing_nodes`.

## 4. Unused skip declaration

`tests/test_v161_records_privacy_derivative.py::test_REL161_privacy_derivative_on_the_f161_runner` (ENV_PRIVATE) stays
declared unchanged in the F163 roster; if it runs again in the v1.6.3 SoR the unused declaration is reported again, not
removed.

## 5. PF019 alternative evidence (scope limited to the reviewed inventory)

| Item | Requirement (OWN-163-09.5) | Evidence plan | Status |
|---|---|---|---|
| PF019 scope | alternatives only for the 6 NO_REFERENCE_SCRIPT rows + PF123 of the reviewed 38-row inventory | no other PF019 row is re-scoped; PF v0.19.0 / v0.19.1 stay immutable | KEPT |
| PF127 | manifest accepted as inventory | none further | ACCEPTED_AS_INVENTORY (not a runtime pass) |
| PF130 | binding accepted as inventory | item 6 | ACCEPTED_AS_INVENTORY (not a runtime pass) |
| PF118 | prediction comparisons | name the SoR nodes of the prediction / VPC suites that compare predictions with the `pred_oracle.py` oracle, with their v1.6.3 SoR outcome and the compared quantities | PENDING |
| PF128 | native run links | link each archived native Rscript run in PF128 (member path + SHA-256) to its route and to the v1.6.3 SoR node that replays it | PENDING |
| PF129 | private sanitizer check | run the OWN160_14 sanitizer check on its private inputs (developer machine, private evidence only) and record the result | PENDING |
| PF129 | independent export checks | compare the X01_EXPORT goldens with an export written by the frozen v1.6.3 portable, by a check independent of the writer | PENDING |
| PF123 | deferrals visible | c2_twolevel.R / c3_alpha_icc.R cell deferrals listed in the qualification register and release notes as deferrals, never PASS | KEPT_VISIBLE |

## 6. PF130 successor record (plan)

Append-only: the v1.6.2 binding `tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb/` and the v1.6.1 binding stay
byte-identical. At the freeze the unchanged binder (`tests/fixtures/v161/PF130_candidate/bind_pf130.py --dest
tests/fixtures/v163/PF130_candidate`) writes a new folder `bound_v1.6.3-<build>/` from the v1.6.3 gate evidence (ATA,
SoR reconciliation, real-display kit, FQ163 binding + Q1 / Q2; timing / offline ABSENT until the owner's runs), outside
the folders that are inputs of pinned PF builds (the FREEZE162-02 lesson). Each build is bound separately; no v1.6.2
pass is transferred. The cumulative PF v0.19.2 is built and verified only after v1.6.3 is finalized (OWN-163-07).
Status: PENDING (run register PF130_SUCCESSOR).

## 7. W2L refusal ids

The v1.6.2 row `D03.v162.w2l_declared_coding_binding` names two ids in one parenthesis; trace161/1.0 compared the
parenthesis as one id (GAP_DISPOSITION_MISMATCH). trace161/1.1 (`tools/trace161/reconcile_traceability.py`, documented in
the header) compares every id of the parenthesis separately; a single id is checked exactly as before. Verification:
the unchanged tool 1.0 first reproduced `trace_v162/` byte for byte from `E:\sx162sor`; tool 1.1 on the same inputs
(`qualification/trace_v162_recheck/`) changes only that row (`disposition_flag` MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID ->
CONSISTENT, `qualification_status` -> EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE; nodes.csv identical); the other
remaining mismatch (`I04.refuse.reiter_domain`, free-text id) is unchanged. Tests
`test_W2L_refusal_ids_checked_separately_by_the_trace_tool` (each id asserted by a mapped node; red controls) and
`test_W2L_trace_recheck_on_the_v162_suite_of_record_changes_only_the_w2l_row`. The v1.6.2 trace is preserved unchanged.
