# StatExplore 1.7.1: release notes (DRAFT, private candidate, qualification pending)

> Links are relative to `docs/v1.7.1/`. Nothing here is a result: values marked `@@BUILD` and the gate table are filled after the
> freeze. No pass of v1.7.0 (build `3d2316f9`) is transferred.

**Status: private candidate for independent review.** v1.7.1 corrects v1.7.0. It adds no feature. The published version stays
v1.7.0. A release of v1.7.1 needs a separate owner authorization (OWN-171-03).

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.7.1 / none |
| Build commit | `@@BUILD` |
| Portable / exe SHA-256 | `@@BUILD` |
| Acceptance kit | `SX-ACC-1.7.1-1` = `SX-ACC-1.7.0-1` unchanged (532 checks / 12 measurements) + case X171 (19 checks) = 551 / 12 |
| Testing adapter | 0.12.1; `ATA-CONTRACT-1.11.0` and the runtime rule CANDIDATE_INVENTORY_1.7.0 unchanged |
| Qualification runner | F171 `1.0.0-F171.0` (Q1 97 stages, Q2 48 stages) |
| R packages | unchanged since v1.7.0 (163 packages; `worker.R` and every lock file identical) |

## 2. Corrections

The status of every item is in [defect_register_v1.7.1.csv](defect_register_v1.7.1.csv). An item is described here as corrected only
when its row says CORRECTED.

| Item | What was wrong in 1.7.0 | What 1.7.1 is required to do |
|---|---|---|
| AUD170-001 (P2, provisional) | With full-information ML in several groups, an item without any answer in one group gave a clean data check. No wrong fitted result was established. | Report the item and the group. Refuse a model whose free parameters are not supported by the data. Keep every valid row. |
| AUD170-002 (P3, provisional) | Finite numbers of extreme size stopped the data check with an error, or were called singular. | No error and no false singularity. A real singularity is still reported. The data stay unchanged. |
| R170E-P3-5 (P3) | Stop had no effect while no R request was running. | Stop works during preparation, fitting and delivery. A cancelled run never becomes the current result. |
| R170G-7-LABELS (P3) | Labels of a six-factor, six-item model could not be read at the fitted view. | Readable navigation and complete exports. |
| R164-05 (P3) | 12 of 14 red runner tests were red only because a module was missing. | Classify each test and ask the old code the same question ([R164_05.md](R164_05.md)). |

## 3. Numerical coverage

Scope: independent references for full-information invariance across groups, robust fit indices, the scaled MLR test with full-information ML,
ordinal threshold comparisons and strict ordinal invariance with theta (tracker rows V171-06 to V171-10). Conventions, inputs,
expected values and tolerances are committed before the comparison. An exact replay in the same engine is reported separately and is
not an independent check. A route that cannot be verified is listed with a restriction proposed to the owner.

**Open deviations and proposed restrictions (not approved, owner decision pending):**

- OWN-171-10 (NUM-1): robust CFI, TLI, NNFI and RNI of WLSMV models with several groups are withheld.
- OWN-171-11 (NUM-3): some RMSEA confidence limits of ML and MLR fits differ from the reference by up to 3.4e-6 relative; the
  predeclared tolerance is 1e-6. The affected tests are listed in the category OPEN_DEVIATION. They are not a pass and not a skip.
- OWN-171-12: the deviations DEV-171-N1 to DEV-171-N4 of the references.
- OWN-171-13: the page size of very large diagrams.

## 4. Traceability

[Q_LEDGER_v1.7.0.md](Q_LEDGER_v1.7.0.md) maps the sealed Q1 and Q2 archives of v1.7.0 to their public copies: every changed member differs
only by the removal of the user name and the computer name. The AUD163-001 and AUD163-002 regressions are rerun on this version.

## 5. Compatibility

No R package, project format or stored result changed. A model that 1.7.0 accepted without a warning can now get a warning or a refusal
when an item has no answers in one group.

## 6. Qualification

| Gate | Status |
|---|---|
| Identity, runtime inventory, source tree | PENDING |
| Full regression (suite of record) | PENDING |
| Acceptance kit on the real display | PENDING |
| ATA pilots and configured suite | PENDING |
| Native R; stress; memory; cancellation; recovery; persistence; export | PENDING |
| Developer-side offline privacy (network monitor during Q1 and Q2; not the owner's G4) | PENDING |
| Q1 / Q2 | PENDING |
| Independent review (groups, corrections, completion) | PENDING |
| Owner: offline G4 | OWNER_DEFERRED (OWN-170-10); not a pass |
| Owner: real Excel section 2.23 | PENDING_OWNER |
| Owner: matched timing PERF171-REV-1 | PENDING_OWNER; target and optional block to be confirmed by the owner |

## 7. Known limitations

The limitations of v1.7.0 continue ([release notes of 1.7.0](../v1.7.0/RELEASE_NOTES_v1.7.0.md)) unless an item above removes one: no
BCa bootstrap; no bootstrap for multigroup or ordered models; standardized indirect and total effects without standard errors; diagram
positions are kept for the session only; latent interactions are refused.
