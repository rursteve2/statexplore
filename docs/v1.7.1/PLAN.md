# StatExplore v1.7.1 corrective milestone: plan

Input: the owner's consolidated v1.7.1 corrective handoff (25 December 2026; every SHA-256 in its manifest verified).
Base: v1.7.0 build 3d2316f9c3df75801374d7aa395372003e86a318; branch `dev/v171` from the records head 410c1a3d (application,
packaging and R trees identical to the build). v1.7.0 and its tag, assets and records stay unchanged.

Delivery: a PRIVATE, fully qualified candidate with evidence for independent review. No tag, GitHub release (draft
included), change of Latest or merge into main without a separate owner authorization. v1.8.0 (meta-analysis) is on hold.

## Before any change (Windows, project environment, source path checked by the traceback paths)

`v170/test_preflight_171.py`: 4 passed, 3 failed (`missing_B`, `large`, `small`), the same cases as the enclosed Linux
baseline. Raw log kept in the private work folder (`ev/before/`).

R packages: unchanged from v1.7.0 (lavaan 0.7-4, semTools 0.5-10 and the pinned base libraries). No new dependency.

## Work groups

| Group | Tracker rows | Scope |
|---|---|---|
| A `pre` | V171-01, V171-02 | per-group item and pair coverage; finite-magnitude diagnostics; fit gate, narrative, exports, replay |
| B `stop` | V171-03, V171-04 | Stop life cycle (preparation, active fit, delivery); large-diagram navigation and unclipped exports |
| C `num` | V171-06 to V171-10 | independent numerical references, predeclared conventions and tolerances |
| D `rec` | V171-05, V171-11, V171-12, V171-14 | version, runner / kit successors, registers, owner folder, private digest ledger, AUD163 regressions |

Then: merge, corrections, freeze, full qualification (V171-13), candidate identity (V171-14).

## Rules

- Each group is implemented by one developer agent and reviewed by a separate fresh-context Fable reviewer; again after
  corrections and once at completion. Exit: zero open P0-P2 and no unapproved P3.
- No tolerance is relaxed. A route that cannot be verified gets a written restriction proposal for the owner, never a
  silent removal. Same-engine replay is recorded separately from independent comparison.
- No pass is transferred from another build. Adverse attempts are kept.
- Independent references state inputs, conventions, expected values and tolerances in a commit made BEFORE the comparison.

## Open for the owner (not run by the developer)

Offline G4 stays deferred (OWN-170-10). Real Excel section 2.23 and matched timing stay PENDING until the final candidate
is identified; the timing target and the optional block are confirmed with the owner before any timing run.
