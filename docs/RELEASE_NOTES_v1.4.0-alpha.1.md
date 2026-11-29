# StatExplore 1.4.0-alpha.1 — Milestone 0 corrective baseline (internal checkpoint)

**This is an internal acceptance checkpoint, not the v1.4.0 feature release.** It contains only the corrective work of
Milestone 0 (AUD136-01 … AUD136-04 and the acceptance-runner improvements of the v1.3.7 corrective master prompt). No
new statistical method or feature was added. The published v1.3.6 artifacts are unchanged. Developer-reported success
is not independent acceptance: the last accepted baseline remains v1.3.4; v1.3.5 / v1.3.6 remain HOLD until the owner
decides.

Primary acceptance target: the **portable** application (`StatExplore-1.4.0-alpha.1-portable.zip`).

## What changed

### AUD136-01 — the analysed data view is identified by what was actually realized

- The realized part of a data-view identity (filter mask, holdout assignment, derived values, effective category
  coding) is computed from the dataset's own objects every time. The v1.3.6 memo keyed by content + nominal
  specification is gone: two datasets with the same nominal holdout but different realized masks (the audit's
  controlled 10.2 / 10.8 probe) now have different identities in both orders. Identity schema 4.
- The imported values are immutable **by enforcement**: their numpy buffers are read-only once in a Dataset (an
  in-place edit raises), and the cached value digest is guarded by the identity of every storage object, so storage that
  pandas replaces (Arrow text) is re-hashed. No blanket cache disable: the value digest is still computed once per
  revision.
- The R worker's prepared data are reused only when the worker generation, the CSV signature AND the realized-view
  prepare signature all match; both signatures are cleared before a reload and set only after it succeeded (a failed
  read or prepare no longer leaves a signature that claims the data). The R Console's load signature follows the same
  rule.
- Analysis provenance is taken from the state captured when the worker was synchronized; recording provenance for any
  other view is refused.
- **Reachability:** no supported GUI workflow was found that produces the controlled failure (user-missing codes are not
  editable after import, so derived values and grouped holdouts cannot go stale; reopen, undo, rebuild and treatment
  views recompute deterministically). The invariant is enforced regardless.
- **Older records:** identity-schema-3 (v1.3.6) searches, snapshots, results and validations were identified through
  the removed memo, so they are treated like every older record: viewable unchanged, never reused, resumed, rebuilt or
  exported as a runnable reproduction; *New search from this one* starts a schema-4 search. Messages name schema 3 and
  v1.3.6 explicitly.

### AUD136-02 — reproduction scripts verify the exact recorded identifiers

- Every validation reproduction script embeds the fit-time unit map (each analysed row's exact participant and cluster
  key, taken from the verified view the manifests were built from, not from the files under test). The split and
  bootstrap draw manifests are compared with it field by field as exact text, in addition to the grouping checks
  against R and a check that the map itself matches the analysed data's grouping.
- The audit's negative control — 12,000 split and 18,000 draw labels consistently prefixed with "0" — and the audit's
  archived relabel / merge manifests, transplanted verbatim into a fresh export, now exit 1 naming
  "split manifest: participant and cluster keys are the exact recorded identities (fit-time unit map)" and the draw
  equivalent. Clean fresh exports pass every check.
- v1.3.6 validation records keep their stored (grouping-only) script and are therefore exported results-only.

### AUD136-03 — acceptance coverage is fail-closed

- A versioned, predeclared inventory (`SX-ACC-1.4.0a1-1`): 170 mandatory checks with stable ids in 9 cases
  (D, I, 55–61) and 6 measurements. Exit 0 only when every requested case completed and every mandatory id was
  recorded exactly once and passed; silent cases, missing / duplicate / unexpected checks, unknown or empty requests,
  crashes, FAIL and BLOCKED fail. Quick and targeted runs are labelled as not a full release acceptance.
- Stable ids carry no dynamic analysis identifiers; result ids are evidence, verified against the actual result
  (Test 59 bundles).
- Strengthened assertions: 55 checks the actual family assignment and denominators and compares every adjusted log p
  with an independent log-domain BH / Holm; D/SUM and every tamper count as rejected only with a nonzero exit AND the
  named failing check (a deliberate syntax error is a crash, never credited); 59 checks both app results and both
  bundles against `t.test` and the documented split's exact training rows; 61 checks the planted pair against an
  independent `lm` oracle, the order of the adjusted log-tail field, the adjusted values against an independent BH,
  and family-specific raw vs adjusted order; timings and memory are measurements, never PASS.
- New case I runs the AUD136-01 controls and real-R one-sample t-tests on each realized view.
- The launcher (`Run_Acceptance.cmd` / `.ps1`) runs exactly the executable given (no fallback to an installed copy),
  refuses an executable whose SHA-256 is not the kit's build, and refuses a missing bundled R; the application checks
  the build id, executable SHA-256 and bundled R / library again. The evidence ZIP's SHA256SUMS lists exactly its files.

### AUD136-04 — fixtures are verified before anything runs

- The fixture SHA-256 values are compiled into the application (release pin). Before R starts, each required fixture is
  hashed while it is copied into a new private folder and its copy re-hashed; changed (also same-size), missing,
  non-regular, duplicated or path-like entries, or a kit manifest that differs from the pin, stop the run with zero fits
  and named evidence. Cases only open verified copies, re-hashed at each use.

### Found by the independent second-opinion review (also fixed here)

A second-opinion code review (Fable model) of the first corrective commit found, and this build fixes:

- **Row ids from 100,000 (pre-existing since v1.3.3, P2).** R wrote the number 100000 as `1e+05`: on data with at
  least 100,000 rows a validation bootstrap draw silently dropped every copy of row 100,000 (and 200,000, …), and a
  holdout / CV split left that row unassigned (always in training, never evaluated). Row ids are now emitted as
  integers / exact text and compared through one helper everywhere.
- **Identifiers in validation exports (P2).** With data consent every identifier field is the recorded key and the
  data file is no longer rank-replaced (numeric non-consecutive ids such as 101, 108, … made clean replays fail:
  pre-existing). Without data consent no original participant or cluster label is exported: manifests, draws,
  predictions and the script's unit map carry stable pseudonyms `P<n>` / `C<n>`, and the script verifies them
  exactly against the data you supply.
- **Acceptance runner (P3).** The syntax-error control now judges the actual check table; a missing kit manifest
  fails; `--expect-build` needs the exact commit (a build with local changes is refused); documentation of the
  immutability and identity cost corrected.

## Verification (developer evidence — see `evidence_report_v1.4.0-alpha.1.md`)

- Build from commit `0eafea7` (clean); portable `StatExplore.exe` SHA-256 `49d305bf…ef39`; portable self-test OK.
- Full regression suite on that commit: 880 passed, 1 skipped (screenshot evidence test, by design), 0 failed.
- Acceptance kit, full mode, on the extracted portable build: 170 / 170 mandatory checks PASS (exit 0).
- New tests: 60, all passing; on v1.3.6 the AUD136 tests fail (50 fail / 6 regression locks pass).
- Fresh real-R replays: clean 198 / 198; the audit's own archived relabel / merge manifests now rejected by name.
- Register: 150 rows, 147 PASS, 3 NOT RUN (owner-approved deferrals). Benchmarks: no workload regressed > 20 %.

Details: `docs/v1.4.0-alpha.1/evidence_report_v1.4.0-alpha.1.md`.

## Open items (not PASS)

- Clean-machine offline installation — owner-approved deferral.
- Installer upgrade provenance — owner-approved deferral.
- Physical display scaling — previously deferred.
- GUI-only display / responsiveness checks — `manual_acceptance_v1.4.0-alpha.1.md`.
