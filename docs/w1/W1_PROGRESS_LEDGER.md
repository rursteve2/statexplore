# W1 (Alpha.3, Milestones A+B) — provisional progress ledger

**Track:** SX-REV4-W0W1-02 rev 1.1 §6 (track 2), branch `dev/w1-ab-provisional`, worktree `E:\sx_w1_dev`, evidence
`E:\sx_w1_work`. **Every entry here is PROVISIONAL_W0_DEPENDENCY**: built on the unaccepted W0 baseline, not qualified,
not merged into W0/main, not released. No formal W1 gate (R0–R11 rounds, independent audit closure, external review,
owner acceptance) is claimed. No C+D (W2) work.

## Standing development policies (directive SX-REV4-W0W1-02 §1.1, owner-approved 2026-11-30)

| Policy | Binding decision | How this track applies it |
|---|---|---|
| DP-01 | Model-agnostic development | The developer chooses models/tooling. Implementation and independent internal audit stay separate roles; where Rev4 documents name a specific model (e.g. "Opus implements", "Fable audits", `testing/Fable_Audit_Protocol.md`, IMPLEMENTATION_TASKS owner columns, repository agent instructions) read "implementation agent" and "independent internal auditor". The audit protocol's content (passes, findings format, closure) is unchanged. |
| DP-02 | Continue unaffected A+B work | A narrow W0 controller defect does not pause this branch. Work whose validity depends on a shared material blocker is paused, recorded below and escalated. |
| DP-03 | Consolidated W0 delivery | Not a W1 obligation; W1 does not publish candidates. Recorded for completeness. |
| DP-04 | Checkpoint-based progress reporting | This ledger and the audit log are maintained continuously; owner-facing W1 snapshots only at W0 delivery and later designated checkpoints. Material blockers / scope decisions are escalated when they arise. |

**Precedence.** DP-01..DP-04 take precedence over any model-specific assignment in Rev4, earlier addenda and repository or
agent instructions (directive §1). They do not weaken: separation of implementation and review, independent reference
calculations, adversarial auditing, correction re-verification, the 40 decisions, 28 PDS, seven gates, zero unresolved
P0–P2, or the W1 gate (no formal qualification before W0 external verification, owner acceptance and continuation
authorization). Self-review recorded here is NOT an independent audit.

## Group status

| Group | Scope | Status | Commits | Independent audit |
|---|---|---|---|---|
| W1.01 | Registry, architecture, result contracts, identities | PROVISIONAL_PASS (implementation + self-review; awaiting independent audit) | 98f4ab9 (slice 1), see W1.01 entry | AWAITING |
| W1.02 | Existing ordinary tests and enhancements | IN_PROGRESS (see entry) | see W1.02 entry | AWAITING |
| W1.03 | Categorical, rank, equivalence / noninferiority | NOT_STARTED | — | — |
| W1.04 | Robust SE and bootstrap | NOT_STARTED | — | — |
| W1.05 | Poisson, NB2, quasi-Poisson, Gamma | NOT_STARTED | — | — |
| W1.06 | Standardized effect-size library | NOT_STARTED | — | — |
| W1.07 | Research Design and assumption assessment | NOT_STARTED | — | — |
| W1.08 | Comparisons, missingness, teaching, code, plots | NOT_STARTED | — | — |
| W1.09 | Persistence, recovery, interface | NOT_STARTED | — | — |
| W1.10 | Combined A+B qualification | NOT_STARTED (only after W0 acceptance + integration) | — | — |

## W1.01 — registry, typed records, identities

**Scope.** Capability registry (ARCH-01), typed result contract (Architecture §4), test identity, parity of the
registry with every existing surface (ordinary builder, AMD full analysis / comparison-set transfer, recorded-code
export, plots), forward-compatible result reading, typed records persisted with results, negative controls for stale
exports and worksheet collisions. Dependencies: `core/schema.py`, `core/project.py`, `core/identity.py` (unchanged),
`analysis/framework.validate`, `discovery/detail.full_analysis`, `analysis/models.from_candidate`, `export/exporters`.

**Slice 1 (98f4ab9):** registry + C01–C04 typed adapter, SciPy oracle; see `W1_PROVISIONAL_INTAKE.md`.

**Remainder (this entry):**

| Item | Change | Found / fixed |
|---|---|---|
| Option-domain parity | `registry.configured` reads the builder's own Option domains (conf in [0.5, 0.999], declared alternatives, finite mu) | Slice 1 accepted conf in (0, 1): registry and builder disagreed. |
| Non-finite options | `framework.validate` refuses NaN / ±inf for every float option | **Defect (pre-existing, inherited):** `conf = NaN` and `mu = ±inf / NaN` passed validation and reached R (red: 6 cases "a refused configuration reached the R session"). |
| AMD parity | `registry.AMD_DESTINATIONS` is the only family → production-key mapping; `discovery.detail.full_analysis` uses `amd_destination()` (fails closed), `analysis.models.from_candidate` uses the same mapping | Mapping was duplicated inline in two places. Parity test vs `discovery.space.FAMILIES` and `comparison.FAMILY_LABELS`. |
| Operations = surfaces | Every key's `operations` states the surfaces it actually has: ordinary, code, plot iff `n_plots > 0`, amd iff an AMD destination. Feature status still says nothing is verified; legacy keys stay `retained_legacy` | Slice 1 advertised only `ordinary` for legacy keys although AMD, code and plot surfaces exist (contract §3: surfaces must agree). The slice-1 test assertion "legacy: ordinary only" was replaced by the stricter equality with the measured surfaces (documented; not a weakened check). |
| Code-export gate | `exporters.code_refusal`: recorded-code export consults the registry for registered keys (refusal text + REPRODUCTION_UNAVAILABLE); unregistered kinds keep their behaviour | Parity by construction; test withdraws `code` for one key and observes the refusal. |
| Config identity | `config_id` = `C03:t_welch:cfg1` (per-capability configuration version), no longer embeds `REGISTRY_VERSION` | Slice 1: any registry metadata edit would have changed every test ID (identity hazard). |
| Identity schema guard | typed records give a test ID only for identity schema 4 provenance; schema ≤ 3 = unverified (core/identity contract) | Slice 1 accepted any provenance with ids. |
| `from_dict` forward compatibility | unknown top-level keys kept aside (`unknown_fields`) and written back unchanged; newer `schema_version`, invalid version or malformed record → `ResultSchemaError`; `Project.open` → `ProjectError` without touching the file | Slice-1 gap: TypeError made a whole project unreadable; a newer-schema result was silently half-read. |
| Typed persistence | additive SQLite table `typed_results(result_id, schema, record)`; records created at fit (`Project.add_result`, origin `at_fit`), stored verbatim (unknown/newer schemas preserved, never re-derived over), verified on use (`typed_result.verify_stored`: schema, owner result, origin, test ID under the record's own config, full re-derivation equality); older files (no table) → records derived on demand, labelled `migrated`, nothing written | Results table JSON unchanged; format version left at 2 (open decision below). |
| Export | `typed_results.json` (kind results) with only the selected results' STORED records that verify now; failed verification → left out + named in the bundle notes; older projects export no typed file | — |

**Tests.** `tests/test_w1_01_contracts.py` (69 collected; 6 parametrised `mu` cases skip by design for tests without
`mu`) + `tests/test_w1_registry.py` (10).

| Run | Code | Result | Log |
|---|---|---|---|
| Green, new + slice-1 tests | worktree | 63 passed, 6 skipped (design skips) | `E:\sx_w1_work\logs\w1_d1.txt` |
| Red, new tests on slice-1 code 98f4ab9 (import shim for the new exception only) | `E:\sx_w1_work\base` | 34 failed (all items above), controls passed: xlsx sheet collisions, unchanged longitudinal transfer refusal, defaults accepted, wrong-spelling alternative / conf 1.0 already refused | `E:\sx_w1_work\logs\w1_red_d1_on_98f4ab9.txt` |
| Affected historical: project, export, backward compat, codegen, import | worktree | all passed (44) | `E:\sx_w1_work\logs\w1_d2_persist_export.txt` |
| Affected historical, broad (analyses, W0, discovery, v1.2–v1.4 suites, validation, teaching, acceptance) | worktree | see audit log | `E:\sx_w1_work\logs\w1_d3_*.txt` |

**Negative controls covered.** Stale export: second export into the same parent is a new folder, the first is
byte-identical afterwards; selection never leaks other results' records; edited number, record filed under another
result, stale test ID (another request), unpersisted `derived` origin — each refused, and the edited one is named in
the export notes. Worksheet collision: three sheets of one workbook (same names and n; one value changed; identical
values on another sheet) → three content IDs and three test IDs, SciPy-checked statistics, one sheet's record refused
against another's result. Workbook sheet names: 27 tables with names colliding after truncation and by case → unique
≤31-char sheets, every table present exactly once (control, passed before and after).

**Open items (W1.01).**
1. Project format version stays 2 (additive table; older versions open the file unchanged and drop the table on their
   own save, after which records are `migrated`). Version bump + backup policy belongs to W1.09 persistence — decision
   to record there.
2. Nested unknown fields (inside tables / engine) are refused (`ResultSchemaError`) rather than preserved; acceptable
   fail-closed behaviour, revisit with the W1.09 migration work.
3. A stored record is verified by full re-derivation under the identical schema only; when a capability's
   `config_version` changes, older stored records will be refused until a versioned reader exists (needed before any
   C01–C04 configuration change).
4. Registry covers `builders.SPECS` keys only; mixed / survey / comparison / EDA result kinds and longitudinal AMD
   families (lmm/glmm/clmm/gee → Mixed workspace) are outside it and keep legacy behaviour. Extending the registry to
   them is part of W1.02+ per family.
5. Independent audit of the architecture and identity boundary (Rev4 "Fable audits ... before subsequent slices",
   DP-01: any independent internal auditor) — AWAITING; W1.02 work below proceeds provisionally under DP-02 and must be
   re-checked against any W1.01 finding.

## W1.02 — existing ordinary tests and enhancements

See entry below (added as work proceeds).

## Internal audit log (self-review — NOT an independent audit)

| Date | Group | Reviewer role | Scope | Outcome |
|---|---|---|---|---|
| 2026-11-30 | W1.01 | implementation agent (self) | Diff of the remainder; red run on 98f4ab9; affected historical suites | No open self-found defect after fixes above; independent audit requested |
