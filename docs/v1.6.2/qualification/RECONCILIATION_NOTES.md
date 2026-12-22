# v1.6.2 qualification reconciliation notes (developer side)

Candidate: build `dc386fb082df73dd2606428cc3751da6a4de9b12` (v1.6.2, `_build.json` candidate null, clean). Suite of
record (SoR): clean extract of `statexplore-1.6.2-source.zip` (SHA-256 `23a94134…`), frozen roster F162 (10134 node ids,
51 stages), run from `E:\sx162sor`: **RECONCILED** — 9869 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips
(`reconciliation.json` SHA-256 `7cefc32e…`). Trace tool: `tools/trace161/reconcile_traceability.py` (unchanged since
v1.6.1) with `--matrix docs/v1.6.2/requirements_traceability_v1.6.2.csv --registers docs/v1.6.2`, annotations
`route_annotations_v161.csv`, supplement `candidate_supplement_v160.csv`; output `trace_v162/` (hashes in `run.json`).
Mapping a route to a test is not acceptance; every status below is pending the owner / reviewer.

## 1. The 708 baseline routes and changed mappings

- The v1.6.2 matrix carries the 708 v1.6.1 rows byte for byte (`test_REL162_traceability_carries_the_708_v161_rows`,
  green in the SoR) and adds 3 D03 rows. `REMAP` in `docs/v1.6.2/make_registers.py` is empty: **v1.6.2 changes no
  v1.6.1 mapping.**
- Route-by-route comparison of `trace_v161/routes.csv` (v1.6.1 SoR e23cff2) with `trace_v162/routes.csv` (v1.6.2 SoR
  dc386fb) over the 708 baseline rows: evidence_status, final_disposition, qualification_status, nodes_declared,
  nodes_pass, nodes_fail, nodes_not_in_sor and cases_total are **identical for all 708 rows** (0 differences). Every
  mapped node was executed in the v1.6.2 SoR (0 FAIL, 0 ERROR, 0 not in the SoR).
- Totals over 711 rows: 598 TEST_EVIDENCE_ALL_PASS (595 + the 3 new rows), 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY,
  3 TEST_EVIDENCE_PARTIAL, 1 NO_TEST_EVIDENCE.
- New rows: `D03.v162.aud161_001_temporal_time_refusal` (11 nodes, 14 cases, all PASS), `D03.v162.g5_04_decimal_spacing`
  (3 / 3), `D03.v162.w2l_declared_coding_binding` (4 nodes, 7 cases, all PASS). The last row is flagged
  `GAP_DISPOSITION_MISMATCH / MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID`: its planned text names two refusal ids in one
  parenthesis `(d03.reshape.invalid_spec; d03.time.equidistant_substitution)` and the tool compares the parenthesis as
  one id. Both ids are live capability ids and both are exercised by the mapped nodes; this is a records-format gap of
  the new row (not a code gap), left as generated for the reviewer (the generator input is outside the freeze scope).
- The audit's link check (`recon/summary.json`: 1181 pass, 71 UNRESOLVED, 3 skipped) treated the 47 fnmatch node
  patterns of the matrix (e.g. `tests/test_v160_ifix_round3.py::test_OWN_160_18_*`) as literal ids. The trace tool
  expands them (rule documented in the tool header): on the v1.6.2 SoR 46 patterns resolve to PASS only and 1 to PASS
  with declared skips (`tests/test_v160_infra2_privacy_gate.py::test_OWN_160_14_*`, 4 PASS + 4 ENV_PRIVATE skips).

## 2. X02.backlog_p4

NO_TEST_EVIDENCE, unchanged since v1.6.0 (`GAP_NO_TEST_EVIDENCE`): no test or record replays the P4 backlog
dispositions, and the matrix maps no node to the route (the v1.6.0 generator maps only `test_<FAMILY>_*` names). v1.6.2
adds nothing here (outside the corrective scope). **Owner decision:** add a test (a later release), waive, or re-scope
the route; the developer does not mark it covered.

## 3. The three skipped X04 links

`tests/test_v160_infra_x04.py::test_X04_extra_library_cannot_mask_baseline`, `::test_X04_glmmadaptive_loads_in_worker_source_run`,
`::test_X04_package_manager_counts_additions_as_core` are predeclared RUNTIME_CONDITION skips (unchanged declarations of
F160-SKIPS/1): they test the developer checkout's `r/library_v160` junction, which a clean source extract does not have.
The frozen layout (additions merged into `rlib/`) is covered by kit check `V16.runtime.glmmadaptive` (real display,
PASS in the v1.6.2 kit run) and by the ATA runtime inventory (8882 files / 159 packages = INVENTORY_PIN_160, configured
ATA 463 PASS). They make X04.packages_pinned / X04.offline_no_network TEST_EVIDENCE_PARTIAL. X04.offline_no_network is
G4 (owner-run firewall round, PENDING_OWNER); the logic tests are not offline evidence and are not claimed as such.

## 4. Conditional coverage

142 rows are IMPLEMENTED_CONDITIONAL (140) or IMPLEMENTED_CONDITIONAL_TARGET_LIMITED (2); all 142 are
TEST_EVIDENCE_ALL_PASS on the v1.6.2 SoR. Mapping granularity: 120 FAMILY_SHARED, 21 ROUTE_LIST, 1 FAMILY_SINGLE_ROUTE;
45 of the 142 have at least one passing node whose name carries the route / refusal leaf (heuristic). So for most
conditional rows the evidence shows the family's tests pass, not that each condition (the supported domain and the
refusal / flag outside it) has its own route-specific assertion. This is inherited (identical in v1.6.1) and v1.6.2
does not change it. **Reviewer / owner decision:** accept family-level mapping for conditional routes, or require
route-specific nodes in a later release.

## 5. The unused skip declaration

`tests/test_v161_records_privacy_derivative.py::test_REL161_privacy_derivative_on_the_f161_runner` (ENV_PRIVATE) is
declared but the test ran and passed in both the v1.6.1 and the v1.6.2 SoR: its private inputs (the private F161 runner
derivative and the identity file) are at their default paths on the SoR machine. The declaration is kept unchanged
(declared skips are predeclared before the run and never edited to fit a result; an unused declaration is reported, not
hidden). The v1.6.2 roster carries the v1.6.1 declarations unchanged (266 rows, SHA-256 `87b3c499…`); the new private-input
tests of `tests/test_v162_kit_fq162.py` were NOT given declarations because a pre-run probe in the SoR environment showed
their inputs present (they ran and passed; adding declarations would only have added unused rows).

## 6. PF019 alternative-evidence requests

The Q1 `pf019` stage verifies the immutable PF v0.19.0 archive (269f2d37…, 4889 members) and reports its 38 inventory
rows: 31 REFERENCE_PASS, 1 REFERENCE_PASS_WITH_DEFERRALS (PF123: cells of c2_twolevel.R / c3_alpha_icc.R deferred for
cost, 319447 values exact) and 6 NO_REFERENCE_SCRIPT (PF118 pred_oracle.py = oracle module without committed output;
PF127 registry; PF128 the campaign run itself; PF129 OWN160_14_sanitized = sanitizer with private inputs; PF129 X01_EXPORT
= golden written by the application; PF130 = binder). A reference re-run is not an application PASS. Alternative
evidence that exists for each (developer view, for the reviewer's decision): PF118 — the prediction / VPC suites in the
SoR; PF127 — the teaching-library manifest tests; PF128 — the archived native Rscript runs inside PF128; PF129 — the
privacy gate tests (`test_v160_infra2_privacy_gate.py`, partly ENV_PRIVATE) and the X01 export tests; PF130 — now bound
to this candidate's gate evidence (section 7). **Owner / reviewer decision:** accept these as alternative evidence or
request new reference scripts (a later PF version). Nothing was changed in PF v0.19.0 / v0.19.1 (immutable).

## 7. PF130 binding

PF130 is bound to the v1.6.2 candidate's gate evidence by the unchanged binder
(`tests/fixtures/v161/PF130_candidate/bind_pf130.py --dest tests/fixtures/v162/PF130_candidate`), as a new append-only
folder `tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb/` (ATA pilots + configured suite, SoR reconciliation,
real-display kit summaries, FQ162 binding + Q1 / Q2 sessions; timing and offline ABSENT, owner-run). It is written
outside `tests/fixtures/v161/PF130_candidate/` on purpose: that folder is the input of the PF v0.19.1 build, whose pin
(`tools/pf019/expected_zip_v0191.sha256`) a further `bound_*` folder would break (the FREEZE162-02 lesson). The cumulative
history is kept: PF v0.19.0 (PF130 PENDING_CANDIDATE) and PF v0.19.1 (PF130 bound to v1.6.1 e23cff2) are unchanged and
staged as before. The runner's `inputs.pf130_v162` stays the predeclared BLOCKED placeholder: no PF archive containing
the v1.6.2 binding exists yet. **Owner decision:** cut a PF v0.19.2 append build carrying `bound_v1.6.2-dc386fb` (then
`f162_rules.PF130_V162_*` + `bind_f162.py hashes --pf130-v162`, a runner-only re-bind), or keep the fixture-folder binding.

## 8. RUNNER_SHA256SUMS_F161.txt (v1.6.1) and the final v1.6.2 manifest

Explanation (investigation in `docs/v1.6.2/WS_FQ_NOTES.md` §3, read-only, v1.6.1 artifacts and hashes unchanged):
`RUNNER_SHA256SUMS_F161.txt` (331 rows) was written by `mk_runner_f161.py` as the last step of the ASSEMBLY, before
binding. Binding then rewrote two listed files: `contracts/offline_f161.json` (`bind offline`, 20:08:51; listed bbe7f3fc…,
shipped 87971ad4… = `offline.contract_sha256` and `contract_files` in the binding) and `BINDING_F161.json` (`bind evidence`
after the Q1 review, 04:24:38; listed the unbound skeleton 6c2ed13b…, shipped 7c2c7d92… = the evidence copy
`tests/fixtures/v161/PF130_candidate/bound_v1.6.1-e23cff2/runner/BINDING_F161.json`). 329 rows match; the 5 contract
files created by bind are pinned by the binding (not listed). So the manifest is stale by timing, not by content; the
binding (which pins the offline contract and every sealed contract file) is the authority.

v1.6.2: `mk_runner_f162.py` writes only the assembly manifest `RUNNER_SHA256SUMS_F162_ASSEMBLY.txt` (history, never
rewritten); `bind_f162.py manifest` writes the FINAL `RUNNER_SHA256SUMS_F162.txt` after bind / seal and again after the
Q1 evidence pin; `bind_f162.py preflight` printed **PREFLIGHT CLEAN** after seal, after the evidence pin (before Q2) and
after Q2 (360 files each time; values in the run register). Chronology and the hashes of both manifests are in
`docs/v1.6.2/WS_FREEZE_NOTES.md`.
