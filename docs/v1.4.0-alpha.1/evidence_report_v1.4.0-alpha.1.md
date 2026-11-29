# StatExplore v1.4.0-alpha.1 — Milestone 0 corrective checkpoint: evidence report

**Developer proposal: ready for independent verification.** This is developer evidence, not acceptance. The last
accepted baseline remains v1.3.4; v1.3.5 / v1.3.6 remain HOLD. No new statistical feature was implemented; Milestone
A–D work waits for the owner's acceptance of this checkpoint, the Application Testing Adapter pilot and explicit
authorization.

## 1. Handoff, baseline and provenance

**Handoff.** `StatExplore_v1.4.0_Master_Developer_Handoff.zip` extracted to separate folders; `SHA256SUMS.txt` 12 / 12
OK; the nested v1.3.7 corrective handoff 90 / 90 OK. All nested archives extracted and inspected (corrective prompt,
evidence, replay inputs, advisory code, independent audit rev1.1, adapter design, planning package, permanent fixtures
v0.16.0, runner v0.2.0, v1.3.6 handoff).

**Baseline (G0).**

- Tag `v1.3.6` = `9dc11b3c47e9f7d8b2daf27a0094b0c17e5e2070`. `statexplore-1.3.6-source.zip` (SHA-256 `3dc3d119…f965`)
  is byte-identical to the tag tree: 409 / 409 files.
- The published portable ZIP `0fad7971…770c` is the locally kept release file.
- The v1.3.6 executable was built from `090d120`; `git diff 090d120 9dc11b3` touches docs, the kit's launcher /
  README text and `tools/sx_bench136.py` only — `src/` is identical.
- Baseline full suite on a clean v1.3.6 worktree: **820 passed, 1 skipped** (`evidence/G0_baseline_v136_full_junit.xml`).

**Candidate.**

| Commit | Content |
|---|---|
| `5f3193c` | AUD136-01..04 corrections, tests, kit, version 1.4.0-alpha.1 |
| `7ce53f4` | fixes from the independent second-opinion review (§7) |
| `0eafea7` | acceptance: peak-memory measurement; a measurement without a value fails (found in the first kit run, §5) |
| later | documentation and evidence only (no `src`, `tests` or packaging change) |

**The release build is from `0eafea7`** (embedded `_build.txt` = `commit 0eafea79cb68`, clean tree — built with every
uncommitted file stashed). Portable `StatExplore.exe` SHA-256 `49d305bf59b639ab7bd3ba0838b8c13586b7188a9a06bd0626278d4ec23fef39`.
The tag `v1.4.0-alpha.1` points to the documentation commit on top of `0eafea7`; `git diff 0eafea7 v1.4.0-alpha.1`
contains docs / README / tasks only. Artifact SHA-256 values: `SHA256SUMS-1.4.0-alpha.1.txt` on the release page.

**Environment.** Windows 10, 4 cores, Python 3.11.1, numpy 2.4.6, pandas 3.1.1, R 4.6.2 (bundled), about 3–8 GB RAM
free.

## 2. Findings and corrections

| ID | Proposed priority | Red on v1.3.6 | Correction | Green |
|---|---|---|---|---|
| AUD136-01 | P1 if reachable | auditor's probe on Windows: same view id + prepare signature for different realized masks; worker not reloaded (2 → 2), CSV kept (`G0_red_probe_v136.txt`). Real R: the fit of view *b* used view *a*'s rows (training ids of *a*) | identity schema 4: realized view computed from the dataset's own objects (no nominal-spec memo); frozen raw buffers + storage-identity guard; reuse = generation AND CSV AND prepare signature, cleared before reload, set after success; provenance bound to the synchronized state; R Console likewise; schema-3 records unverified | auditor's own probe green (`G1_green_probe_auditor.txt`); 13 test nodes incl. real-R t on a, b, a = `t.test` on the exact worker CSV (rel 1e-12), training ids = each view's mask |
| AUD136-02 | P2 | real R (auditor): 12,000 + 18,000 labels prefixed "0" accepted, 189 / 189, exit 0; on v1.3.6 every new identity test fails | fit-time unit map embedded in the script; split / draw manifests compared field by field as exact text + grouping + map-vs-R-grouping checks; v1.3.6 validation records exported results-only | fresh 55L export (manifests byte-identical to the audit's clean inputs): clean exit 0; relabel / merge / one-field / numeric-text / filled cluster / missing / duplicate / extra rows and the **audit's archived relabel and merge manifests transplanted verbatim** all exit 1 naming the exact-identity checks |
| AUD136-03 | P2 | controlled: D PASS + silent 55 → exit 0 (`G0_red_probe_v136.txt`) | versioned inventory `SX-ACC-1.4.0a1-1` (170 checks, 6 measurements), coverage verification, named-failure rule, independent log-domain BH / Holm, 59 membership + app fits, 61 lm-oracle / adjusted-field / family order, measurements, runtime identity, launcher without fallback, ZIP manifest = content | 15 controlled runner probes (`G2_acc_probe.txt`) + 19 test nodes; full kit run on the final portable build 170 / 170 |
| AUD136-04 | P2 | controlled: fixture with a wrong pinned hash copied | release pin compiled in; preflight before R (hash-while-copy, re-hash, per-case required set, kit manifest = pin, missing manifest fails); `Ctx.fx` serves verified copies only and re-hashes them | 11 test nodes (changed byte, same size, missing, directory, substituted / duplicate / path-like / missing manifest, changed after preflight, unpinned name, existing staging folder, bad pins) |

**Red → green on the new test module** (`tests/test_v140a1.py`, run unchanged on the v1.3.6 worktree):
**50 failed, 6 passed** (`evidence/G0_red_v140a1_tests_on_v136.txt` / `_junit.xml`). The 6 that pass on v1.3.6 are
regression locks (equivalent reimport, save / reopen, identity cost, and the missing / duplicate / extra manifest rows
that v1.3.6 already rejected). The later review tests (§7) have their own red evidence.

## 3. AUD136-01 reachability

The controlled failure needs two datasets in one process with the same content and nominal specifications but a
different realized mask. Examined: project reopen, undo / redo of holdout / filters / derived variables, snapshot
rebuild, treatment views (`copy.copy` sharing the masks), console import, reimport of the same file, grouped holdouts.
Every one recomputes the mask / derived values deterministically from content + metadata, and user-missing codes (the
only metadata that could make a stored mask or derived column stale) are not editable after import. **No supported
GUI workflow reproducing the failure was found.** Two latent paths exist outside the GUI: a different numpy
`Generator.permutation` between builds (cross-process, where v1.3.6 recomputed the digest and refused), and in-place
edits of `ds.raw` (now refused / re-identified). The invariant is enforced regardless (schema 4).

**Older records.** v1.3.6 (schema 3) identities came through the removed memo, so they cannot be proven to describe the
realized view: they are viewable unchanged, never reused, resumed, rebuilt or exported as runnable; *New search from
this one* / rerun. Earlier records were already unverified.

## 4. Regression evidence on the final code

- **Full suite on `0eafea7` (the build commit): 880 passed, 1 skipped (screenshot evidence test, by design), 0 failed**
  in 81 min (`evidence/G3_final_full_0eafea7_junit.xml`, `_summary.txt`). The new module alone: 60 test nodes
  (AUD136-01 13, -02 14, -03 19, -04 11, review 3), all pass.
  Earlier full runs: `5f3193c` 875 passed / 1 failed (a test editing `ds.raw` in place — converted, §7);
  `7ce53f4` **880 passed, 1 skipped** (`evidence/G3_final_full_7ce53f4_junit.xml`).
- **Defect register / traceability** (`defect_register_v1.4.0-alpha.1.csv`, `traceability_v1.4.0-alpha.1.csv`, built by
  `make_register.py` from the final JUnit): 150 rows — 4 AUD136 + 7 discovered + 7 AUD135 + 6 V136-D + 11 AUD134 +
  3 V135-D + 17 V134 groups + 92 Appendix A — all PASS, plus 3 environment items NOT RUN (owner-approved deferrals).
- **Changed existing tests** (equivalent or stronger verification kept): 4 tests used `ds.raw.loc[...] =` to make
  "changed data" — now they install a modified copy (in-place edits are refused by design); 3 literal `identity_schema
  3` → `IDENTITY_SCHEMA`; 2 hand-built "current" validation records gained `identity_schema`; 2 acceptance tests moved
  to the stable-id `check()` signature, `(zip, verdict)` return and the kit manifest. Every assertion is kept.
- **Historical tests retained**: the 9.7 / 10.3 seed-change t-test (`test_v136`) and the new 10.2 / 10.8 masks.

## 5. Portable build and acceptance kit (final build `0eafea7`)

- `StatExplore.exe --selftest --full` on the **extracted portable ZIP**: OK, exit 0 (`evidence/G3_frozen_selftest.txt`).
- Kit `StatExplore-1.4.0-alpha.1-Acceptance-Kit.zip` (expected build `0eafea79cb68`, exe SHA-256 `49d305bf…ef39`),
  launched through `Run_Acceptance.ps1` with the portable exe, **full mode: 170 / 170 PASS, 0 FAIL, 0 BLOCKED, exit 0**
  (`evidence/acceptance/`). Per case: D 39, I 20, 55 33, 56 31, 57 10, 58 8, 59 13, 60 9, 61 7.
- Measurements: cancel latency 0.57 s; 54B import 1.43 s; value digest cold 0.006 s; identity warm 0.82 ms; 54B search
  45.6 s; peak working set of the application process 268.5 MB (R workers excluded).
- The first kit run (build `7ce53f4`) also passed 170 / 170 but recorded peak memory as no value: the Windows call
  failed silently and the contract accepted an empty measurement. Both were fixed in `0eafea7` and the kit rerun.
- Case 55 takes ~950 s (v1.3.6: 361 s) because it now runs 12 more fresh-R replays (identity negative controls).
- Current-machine offline: the portable build bundles R 4.6.2 and its library; the runner verifies that the R and
  library used are the bundled ones (runtime identity) and nothing is downloaded. The owner's offline confirmation is
  step P of `manual_acceptance_v1.4.0-alpha.1.md`.

## 6. Performance

`benchmark_v1.4.0-alpha.1.md`: matched v1.3.6 vs v1.4.0-alpha.1, same machine and session. **No workload regressed
by more than 20 %** (searches, validation, 100k fit −5 % … +1 %). The identity fingerprint is +11 % warm (0.15 ms per
call pair) and +2 ms cold: the realized view is computed directly instead of from the removed memo.

## 7. Independent second-opinion review

A code review by a separate model (Fable) of `9dc11b3..5f3193c` produced 7 findings; each was verified before acting.

| Finding | Verdict | Disposition |
|---|---|---|
| R formats a double 100000 as `1e+05`: exact lookups fail on ≥ 100k rows; the app's own bootstrap drops row 100,000 | **confirmed, pre-existing (v1.3.3)** — also found: fold names lost row 100,000 (trained on, never evaluated) | V140-D4 fixed (integer / text literals, `sx_rid()` everywhere); 100k real-R bootstrap test |
| unit map leaks original labels into code-only bundles | confirmed (manifests had them since v1.3.4) | V140-D6 identifier namespaces; while verifying, found V140-D5 (numeric non-consecutive ids failed clean replays — pre-existing, red `G0_red_numeric_ids_v136.txt`) |
| syntax-error control vacuous | confirmed | fixed (judges the actual table) |
| missing kit manifest passes | confirmed | fixed (fails, as the spec states) |
| `--expect-build` substring | confirmed | fixed (exact commit token, dirty builds refused) |
| immutability overstated under pandas copy-on-write | confirmed (invariant holds: the identity follows) | docs and case-I check reworded |
| identity cost text wrong | confirmed | docstring corrected; kit measures 0.82 ms warm on 54B |

## 8. Fresh real-R AUD136-02 replays on the final code

`evidence/aud136_02_e2e_summary.json`, `evidence/aud136_02_replays/` (a fresh export of the audit's 55L configuration
by the final code; its manifests are byte-identical to the audit's archived clean inputs):

| Variant | Exit | Checks | Named failures include |
|---|---:|---:|---|
| clean | 0 | 198 | none |
| merged ids | 1 | 198 | exact identity (split), partition, cross-file |
| relabel "0" prefix, split + draws | 1 | 198 | exact identity (split and draws), `participant`, `original_participant` |
| one draw label | 1 | 198 | exact identity (draws), `original_participant` |
| **auditor's archived relabel files, verbatim** | 1 | 198 | exact identity (split and draws) |
| **auditor's archived merge files, verbatim** | 1 | 198 | exact identity, partition |

The v1.3.6 count of 189 checks grew to 198 (exact-identity and unit-map checks); every original check is kept.

## 9. Open items and limitations

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT RUN — owner-approved deferral |
| Installer upgrade provenance | NOT RUN — owner-approved deferral (installer built, not the acceptance target) |
| Physical display scaling 150 % | NOT RUN — previously deferred |
| GUI display / responsiveness | owner checks, `manual_acceptance_v1.4.0-alpha.1.md` |
| Pseudonymized exports with consent | NOT SUPPORTED (with consent the recorded keys are exported, as the data are) |
| Cryptographic authenticity | out of scope: a coordinated replacement of a script and its manifests is not detected |
| Application Testing Adapter | not started (after acceptance of this checkpoint, per instructions) |
| PDS-24–28 exact wording, seven feature gates | not recovered here; needed before feature work |
