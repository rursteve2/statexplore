# StatExplore 1.5.1: release notes (corrective candidate, returned for owner review)

> Links are relative to `docs/v1.5.1/`. Every value comes from the evidence of the qualified corrective candidate
> `2d8f5fd`; nothing is reported as a pass without evidence.

**Status: corrective candidate, returned for owner review.** These notes describe one corrective package built from
the owner's *v1.5.0 post-release independent audit: consolidated corrective handoff* (24 tracked findings: 23 source /
API / report / export findings `SX150-AUD-001` … `SX150-AUD-023` and one public evidence-packaging finding
`SX150-EVD-001`). The candidate was returned to the owner for review as a GitHub draft (OWN-151-04) and was
**published by owner decision on 2026-12-14** (OWN-151-05); it supersedes v1.5.0 as the Latest release. Publication
does not by itself ratify the items below. Awaiting owner ratification: the integrator defaults INT-151-01 … INT-151-12, the
packaging deviation SX151-EVID-A02 and the known limitations (section 4). Matched performance and the offline
firewall-block run are **DEFERRED_OWNER_APPROVED** (OWN-151-01, OWN-151-02), **not passed**. The qualification is developer-side: an operator agent runs it and a separate
fresh-context AI reviewer reviews it. This is **not independent human certification**.

- **Baseline:** public v1.5.0 (build `241076d`, portable `3066a069…`), unchanged; its tag and its assets stay as
  published. The corrected public copy of the v1.5.0 evidence (public-2) ships only with the v1.5.1 evidence
  (INT-151-06); the v1.5.0 release and its `SHA256SUMS.txt` are not altered.
- **No new features and no new R packages.** The R worker (`worker.R`), `r/packages.lock.json` and the accepted ATA
  contracts are unchanged. The version metadata reads `1.5.1` with no candidate label.

## 1. Candidate identity

| Item | Value |
|---|---|
| Build commit | `2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15` (branch `dev/v151`; the release tag is on this commit). It supersedes the builds of `c26acd8` (G5 part A fixes) and `86f4f34` (source findings of the six independent reviews of 2026-12-14, fixed before the refreeze). Later commits on `dev/v151` change only `tools/`, `tests/`, `docs/`, `README.md` and `tasks/` (`66eb2c7`, `fb886bf`, `28193d1` and the final records commits); the assets are the qualified `2d8f5fd` bytes |
| `src_digest` (tools/sx_provenance.py rule) | `cb880f618bd19314ed3865b13a67145bf314d8658618703e484990c145e54542` (368 files); equal in `_build.json`, the runner binding and Q1 / Q2; recomputed from a `git archive` of `2d8f5fd` (G5 part B) and from the tree by `tests/test_v151_docs.py` |
| `_build.json` | `"version": "1.5.1"`, `"candidate": null`, `"clean": true`, commit `2d8f5fd`; build exit 0, frozen `--selftest --full` OK, provenance OVERALL PASS |
| `StatExplore.exe` SHA-256 | `2130fd88920ed4143e056e4a08df0e9a2d2bc1db6af2d9c77906251c06a6a860` |
| Runtime | R 4.6.2 (bundled), mice 3.20.0, Python 3.11.1 (frozen); runtime inventory `51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66` (8866 files, 158 packages, = the pin) |
| Acceptance kit contract | `SX-ACC-1.5.1-1`: 408 mandatory checks and 12 measurements = the 396 checks of `SX-ACC-1.5.0-1` unchanged + case X151 (12 corrective checks) |
| ATA adapter / contract | adapter 0.10.1 (candidate version 1.5.1; 0.10.0 archives replay with `--legacy`), `ATA-CONTRACT-1.9.0` unchanged |
| Permanent Fixtures | v0.17.0 unchanged; corrective fixtures append-only in `tests/fixtures/v151/` |
| Qualification runner | `1.0.0-F151.0` (versioned from `1.0.0-F150.2`), rebound to `2d8f5fd` and sealed; `BINDING_F151.json` `74a881d976541b54c3f72212c492122b629a90647aca57bfc85c11d66e1c0b6c` |
| Source roster | `contracts/b3_source_groups_f151.json` `6104e8997e459381d9c3ff6fe2eac87809c82f9a4995d79b1551fd4f2caef63f` (7515 nodes, 23 groups, 251 declared skips) |

### 1.1 Assets

| Asset | SHA-256 |
|---|---|
| `StatExplore-1.5.1-portable.zip` | `589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f` |
| `statexplore-1.5.1-source.zip` (git archive of `2d8f5fd`) | `efcbcbd2e38052d2916f4d99feab83769403fa4739b1a3748d6f714b395538cf` |
| `StatExplore-1.5.1-Acceptance-Kit.zip` (`SX-ACC-1.5.1-1`) | `4e284caccc92f2c49210e48c59a0f1bf3426225f28d9bffc9b2257fd456c20e6` |
| `StatExplore-1.5.1-ATA-Pilot-Kit.zip` (adapter 0.10.1) | `b356a68476dd7bb5b804115d0bbf2b81aa48f6d65d8b0ae307769a6f0e3d8766` |
| `StatExplore-1.5.1-Evidence.zip` (consolidated correction / evidence package; sanitizer 1.0.1 derivative) | `758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f` |
| `StatExplore-1.5.1-Qualification-Runner.zip` (runner `1.0.0-F151.0`, sanitizer derivative) | `9a83d3fec89065abe0e2a4b400782e4b03126432a03707c2dc669353cf452a1a` |
| `StatExplore-1.5.0-Evidence.public-2.zip` (corrected public derivative of the v1.5.0 evidence, SX150-EVD-001) | `01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7` |
| `SHA256SUMS.txt` | lists the seven files above |

## 2. What changed (per finding)

Every finding was reproduced on the released v1.5.0 source first, fixed at its root cause, and has a test that fails
on v1.5.0 and passes on the candidate against an independent reference (native R, exact arithmetic or SciPy).
Positive controls that keep valid results unchanged are listed per finding in the defect register (column
positive_controls). Some red results on v1.5.0 are errors from an API that did not exist yet, not behavioural
failures (G5-N6, SX151-TEVID-OBS-01; marked in the Test register); each finding also has a red result for the defect
itself. Severity is the actual severity after reproduction (the audit's proposed severity is in
[defect_register_v1.5.1.csv](defect_register_v1.5.1.csv)).

Totals (defect register, one row per root cause): 37 unique new root causes: P2 9, P3 22, P4 6 (24 audit findings +
5 new root causes found by the workstreams + 8 found by the independent audits of 2026-12-14: SX151-POOL-F1,
SX151-POOL-F7, SX151-MI-D4, SX151-MI-D7, SX151-MI-C2, SX151-MI-C6, SX151-EDU-C8, SX151-POOL-R2-1). 64 further rows
are not counted here: 28 share one of these root causes, 22 are observations, 3 are known limitations and 11 are
carried from v1.5.0.

### 2.1 Missing data and multiple imputation

- **SX150-AUD-001 (P2): Little's MCAR test no longer depends on the origin or units of the data.** A large offset
  (for example a time stamp) gave an inaccurate statistic, a 100,000-iteration freeze or a false "singular" refusal.
  The EM now runs on standardized variables (as the native reference does); the statistic is unchanged for ordinary
  data. A review follow-up (G5-N3) also covers data scaled beyond about 1e±154.
- **SX150-AUD-002 (P3): constant or degenerate columns** give the typed refusal `mi.mcar.singular_covariance` (or
  another typed refusal) instead of an error dialog.
- **SX150-AUD-005 (P2): text categories such as "01" and "1" stay distinct** in observed-vs-missing comparisons, level
  lists, plan warnings and the missing-code / structural-rule fields. The R round trip was already correct.
- **SX150-AUD-003 (P3), SX150-AUD-010 (P3): pooling at the limits of the number range.** Tiny between-imputation
  variance and near-zero D2 ratios no longer crash; the limit (normal / chi-square reference) is used and stated.
  Adjacent overflow cases of the same causes were fixed too (SX151-POOL-A01 … A03, SX151-POOL-R01): **a complete-data
  df of about 0.7e154 … 1.7e308 used to give a status-ok record with df and p = NaN or df = infinity; it now gives the
  exact value.**
- **SX151-POOL-F1 (P3, found by the independent audit, inherited from v1.5.0): deep t / F tails.** Very large pooled
  t or F statistics raised an unhandled error, gave NaN, or (F ≥ 1e10) a finite but wrong log10 p; the tail is now
  computed exactly (agreement with native R `pt` / `pf` to 1.5e-15). p itself was already 0 in these cases.
- **SX151-POOL-F7 (P4): extreme or non-numeric statistics** (an infinite statistic, D2 near the double maximum, a
  missing or non-numeric D2 statistic) give typed results instead of NaN or an error.
- **SX151-POOL-R2-1 (P3, found by the second independent review, inherited from v1.5.0): F tail between about 1e-250
  and 1e-280.** The double-precision F tail function was trusted down to 1e-280 but is wrong there (log p off by up to
  0.7, i.e. p up to 2x, for numerator df ~ 40-100); the exact log-scale integral is now used from 1e-230 down. Values
  above 1e-230 are unchanged bit for bit. Same review (SX151-POOL-R2-2 … R2-6, P3/P4, none reachable from real fits):
  the corrected deep tails are complete for a df near 0; an F statistic below the mode at an extreme denominator df,
  an extreme numerator df, a Barnard-Rubin df below the double range and a few non-numeric inputs give an exact value
  or a typed `not_representable` / `invalid` result instead of an error or a meaningless number.
- **SX150-AUD-004 (P3): covariance symmetry check** is judged on the correlation scale, so it no longer depends on
  units. This also stops false "asymmetric" refusals of valid robust-SE and multinomial covariances (102 of 688
  native R matrices in v1.5.0; SX151-COV-A01). The tolerance is in INT-151-02.
- **SX150-AUD-006 (P3) with G5-N1: D1 small-sample df.** The Reiter df is now used only inside its derivation domain
  (c2 > 0). Outside it the joint / term test is withheld (status `nonestimable`, reason `reiter_domain`) and the
  reason is shown (OWN-151-03).
- **SX150-AUD-007 (P2): one-sided pooled tests.** The selected alternative (less / greater) now sets the p value and
  the one-sided bound of pooled t-tests, prop_one and the complete-case comparator; labels say "one-sided". Two-sided
  results are unchanged.
- **SX150-AUD-008 (P2): imputed t-test groups are refused** (`mi.option.group_imputed`), as the route contract
  requires; this also applies to the Welch design of equivalence / noninferiority (INT-151-09).
- **SX150-AUD-009 (P3): non-estimable imputations** (R NA / null estimates, variances or df) give a typed
  `nonestimable` result naming the affected imputations instead of a TypeError.
- **SX150-AUD-011 (P3): sensitivity comparisons** require an identical analysis specification, and a locked delta grid
  is bound to its base result, set and term.
- **SX150-AUD-012 (P4): back-transformed values** use the true double-precision limit; an overflow is labelled.
- **SX150-AUD-013 (P2) with G5-N2: equivalence / noninferiority results on the standard tables.** The pooled TOST / NI
  test (margins, component p values, interval, decision) and pooled contrasts, marginal means and predictions are on
  the result view, stored tables and exports. Delta grids on TOST / NI routes show each scenario's **margin decision**
  and whether it differs from the reference delta (INT-151-03).
- **SX150-AUD-014 (P2): MI ANOVA post-hoc adjustment.** Holm, Bonferroni and none are applied as selected; Tukey is
  refused (`mi.option.posthoc_tukey`) and no longer offered; any other value is an invalid option (G5-N4).
- **Review follow-ups of the MI display (independent audits of 2026-12-14):**
  - SX151-MI-D4 (P3): confidence levels are stated exactly: a noninferiority bound at alpha 0.025 is headed
    "97.5% one-sided lower bound" (was "98%"), alpha 0.005 "99.5%" (was "100%"); whole-percent levels are unchanged.
    SX151-MI-D2 and SX151-FMT-D6 (P4, same root cause) cover the margin-test p, which is now shown on the correct
    side of the user's alpha, and user parameters in notes, which are quoted as entered (0.3, not 0.30000000000000004).
  - SX151-MI-C3 (P4, same root cause): an unbounded interval end is open: "(−∞, 0.9496]", "[0.12, ∞)".
  - SX151-MI-D7 (P3): a v1.5.0 pooled record with a selected one-sided alternative (pooled two-sided, SX150-AUD-007)
    now shows a read-time notice wherever the stored result is shown: the Missing data page, the result view and PDF
    report, the Excel summary sheet, the Word report and the teaching report text. Its stored values are unchanged.
    The notice appears only when a p value or interval is shown, for the five analyses that offer a one-sided
    alternative. New pooled records carry the routes version `v1.5.1-pool-2`, named in the provenance line.
  - SX151-MI-C2 (P4, API only): an omitted margin option uses the production default instead of raising an error.
    The pooled margin test refuses exactly what the analysis itself refuses (unstated noninferiority direction, a
    noninferiority margin of 0, equivalence bounds not in order, alpha outside 0.001-0.25), as a typed `invalid`
    result; the whole pooled result is then `invalid` with that reason, never `ok`.
  - SX151-MI-C6 (P4): the Missing data page warns, after Freeze, about a declared missing code that cannot match
    because of its storage type (a text code on a numeric variable, a number on a text or text-category variable,
    any code on a date/time variable or on a categorical variable whose categories are numbers); matching is
    unchanged. At most five warnings are listed, followed by "and N more".

### 2.2 Imputation sets (storage and export)

- **SX150-AUD-020 (P2): a variable named `row_id`** no longer breaks building a set: new sets use archive schema
  `sx-mi-set/2` (INT-151-01).
- **SX150-AUD-021 (P2): exports never overwrite user columns `.imp` / `.id`**; the metadata columns get collision-free
  names (`.sx_imp` / `.sx_id`), named in the export record. The educational MI script uses the same names
  (SX151-STORE-ADJ-01). Default exports are byte-identical to v1.5.0.
- **SX150-AUD-022 (P3): a damaged set is never shown as replayable**; replay availability is verified first, and
  Inspect / Export are refused with the reason (SX151-STORE-ADJ-02).
- **SX150-AUD-023 (P3): damaged archives** (CRC, truncation, unsupported compression, encryption) give the typed
  refusal `mi.store.integrity`; nothing partial is kept (G5-N7).

### 2.3 Teaching, research design and educational R code

- **SX150-AUD-015 (P2): educational research-design code** prints the app's full per-arm plan (analysable,
  recruited, clusters, participants) for every arm; when R's arithmetic cannot be exact the status says so.
- **SX151-TEACH-A01 (P3): exact rounding at whole-number boundaries.** Recruitment, n2 and cluster counts are
  computed from the entered decimals exactly (21 / (1 − 0.3) = 30, not 31). See §3.
- **SX150-AUD-016 (P3): SIM11** states the interval level that matches the chosen alpha (1 − 2α); alpha 0.5 is
  refused; the title names its scope (TOST).
- **SX150-AUD-017 (P3): SIM10** bias notes depend on the mechanism and the setting (no bias claim where none is
  expected); the lesson on missing-data mechanisms was corrected the same way (SX151-TEACH-C04).
- **SX150-AUD-018 (P3) with G5-N5: p text** is never written as "p = < …"; APA style uses the APA convention for
  adjusted p too; lesson X14 states what R returns (SX151-TEACH-C01).
- **SX150-AUD-019 (P4, API only): a custom p floor** is stated exactly, never rounded into a false bound.
- **SX151-TEACH-A02 (P3): APA p** is never rounded onto or across a conventional level (`p = .0499996`, not `.050`).
- **Lesson and exercise corrections:** SX151-TEACH-C02 (exercise premise), SX151-TEACH-C03 (impossible interval
  pair), SX151-TEACH-C05 (bound side for both directions), SX151-TEACH-C06 (PMM interaction guidance, V150-PF17-01).
- **SX151-EDU-C8 (P4): one-arm plan tables** in the generated educational R code name the arm "participants"
  ("pairs" for paired t) instead of "total total".
- **Carried P4 items fixed:** V150-REV-05 (p near a user alpha is not displayed as alpha in result tables and margin
  report text), V150-REV-06 (plan-only MI educational code is never labelled exact), V150-REV-09 (pooled MI reports
  restate m, methods and pooling).

### 2.4 Evidence

- **SX150-EVD-001 (P3): public v1.5.0 evidence.** The released Evidence ZIP contains no identity of the builder (the
  user-folder name inside the public Test50 fixture project is unchanged, INT-151-11) but is not
  machine-verifiable (52 malformed XML files and 64 manifest-line mismatches over the whole asset; the audit probe
  counted 27 / 39 in Q1 + Q2, SX151-EVID-A01). A format-aware sanitizer and strict verifier
  (`tools/sanitize_evidence_v151.py`) built the corrected derivative `StatExplore-1.5.0-Evidence.public-2.zip`
  (0 malformed, 0 undeclared mismatches, ledger to the private originals). The published v1.5.0 bytes are unchanged;
  read-time corrections of the v1.5.0 records are in [READ_TIME_NOTES_v1.5.0_records.md](READ_TIME_NOTES_v1.5.0_records.md).
  Review follow-ups of the tool itself (2026-12-14): SX151-EVID-R04 (8.3 short paths, home folders, non-ASCII
  folders, SIDs, OneDrive organisations), SX151-EVID-F1 (ZIP comments and directory names), SX151-EVID-F5 (manifests
  with Windows separators); the public fixture's folder name is allowed only through the private identity file.
  Deviation SX151-EVID-A02: packaging tool corrected after the build commit; the tool version used is recorded in
  every SANITIZATION.json and the corrected tool is `tools/sanitize_evidence_v151.py` on `dev/v151` after the build
  commit (commits `66eb2c7`, `fb886bf`); nine evidence members that carry synthetic privacy samples by design (among
  them two independent review reports, `work/fable_diff/REPORT.md` and `work/fable_records/REPORT.md`, whose findings
  are carried in the defect register) are kept in a private-only supplement and listed with SHA-256 in
  `EXCLUDED_SYNTHETIC_SAMPLES.txt` (tool 1.0.1: a manifest entry
  missing in the original stays declared after the manifest is re-issued; Python matrix multiplication (the
  `@` operator before a numpy call) is no longer reported as an e-mail address; the build commit's source zip carries tool 1.0.0).
  An independent privacy gate over the seven release assets finds no identity of the builder in the evidence, runner,
  kits and public-2; the owner's name appears only where it is inherited and intended (LICENSE, installer publisher,
  the 1.0.0 release audit) and in one new sanitizer docstring example (SX151-PRIV-OBS-01, owner review).
  The recovered v1.5.0 source inventory is 6159 tests, 247 skipped, 5912 passed, 0 failures or errors (a recount of
  recorded results, not a fresh run).

## 3. Disclosures: compatibility and changed numbers

- **MI sets saved by 1.5.1 cannot be replayed by 1.5.0.** v1.5.0 refuses a schema-2 set with the typed refusal
  `mi.store.schema` and keeps its bytes when it saves the project, so nothing is lost; in v1.5.0's Inspect and Export
  actions the refusal appears as an unhandled-error dialog (v1.5.0 does not catch it there), not as a message; 1.5.1 reads and re-saves
  v1.5.0 (schema 1) sets byte-identically (INT-151-01).
- **Research-design sample sizes change at exact whole-number boundaries** (one fewer recruited participant, cluster
  or n2 where the old floating-point rounding added one). Values off the boundaries are unchanged; design reports are
  recomputed from their specification, so nothing stored changes (INT-151-04).
- **D1 joint / term tests with a finite complete-data df are withheld outside the Reiter domain** (`nonestimable` /
  `reiter_domain`, OWN-151-03). This includes **r = 0 with a complete-data df ≤ 5**, which v1.5.0 (and mitml) answered. The pooled
  estimates of the route are unaffected; the withheld test states its reason.
- **NaN df fix:** a huge complete-data df (about 0.7e154 – 1.7e308, for example 1e300) no longer gives df / p = NaN or df = infinity
  on a status-ok record.
- **Deep-tail log10 p of pooled t / F** changes where v1.5.0 was wrong (F ≥ 1e10, or statistics that raised an error
  or gave NaN, and F tails between about 1e-230 and 1e-280); p itself is unchanged (0 or below 1e-230) and values above
  1e-230 are unchanged bit for bit (SX151-POOL-F1, SX151-POOL-R2-1). Inputs that are not representable to the
  documented accuracy (unreachable from real fits) are refused as `not_representable` (SX151-POOL-R2-4/-5).
- **Little's MCAR test on extreme scales:** data scaled beyond about 1e±154, refused as singular by v1.5.0, are now
  computed (G5-N3). Estimated means / covariances that cannot be represented in double precision are withheld; the
  statistic, df and p are reported. Values near the double limit (about 1e308) can still be refused.
- **TOST / NI delta grids** have two additive columns, "margin decision" and "margin decision differs from reference
  delta"; records without margin decisions display exactly as in v1.5.0. Tipping itself keeps the labelled ordinary
  rule (INT-151-03).
- **One-sided pooled results** carry `alternative` and one-sided labels; two-sided records are unchanged.
- **New pooled records carry the routes version `v1.5.1-pool-2`** (v1.5.0: `v1.5.0-pool-1`); the pooling version
  `sx-mi-pooling/1.0` is unchanged (frozen by the accepted ATA contract). Readers accept both (SX151-MI-D7).
- **Changed labels:** level headers that are not a whole percent (97.5% instead of 98%), open brackets at an infinite
  interval end, and "participants" in one-arm plan code (SX151-MI-D4, -C3, SX151-EDU-C8). An unstated noninferiority
  direction is now refused as `invalid` / `direction` (API only; SX151-MI-C2).
- **SIM11 result keys** changed from `ci90_*` to `ci_*` with `ci_level` (simulations are not stored in projects).
- **Covariance symmetry tolerance** changed to the correlation-scale rule (INT-151-02).
- **Word / PDF exports** keep the byte-frozen v1.4 p profile (INT-151-07); inherited stored interpretation texts keep
  `p = x.xxx` (INT-151-08).
- **Deferred, not passed:** matched performance (OWN-151-01) and the offline firewall-block run (OWN-151-02) are
  DEFERRED_OWNER_APPROVED again. **v1.8 deferrals unchanged** (installer, upgrade / rollback / uninstall, physical
  display scaling, accessibility, clean-machine qualification; INH-150-01), never reported as a pass.

## 4. Known limitations and carried items (not new defects)

| Id | Disposition |
|---|---|
| V150-PF17-01 | PMM calibration limitation (tails, interactions) kept as a known limitation (OWN-150-10); guidance now shown with every pmm recommendation and in lesson MI03; default unchanged |
| V150-MIGUI-02 | open P4, unchanged: custom contrasts / joint tests are not editable in the GUI (the API exists) |
| V150-TEACH-OBS-01 | open P4, unchanged: code-comment observations only |
| F140-QUAL-01 | P4 monitoring (OWN-150-05): every frozen A7 run of the kit / Q1 / Q2 is monitored |
| SX151-KL-01 | a v1.5.0 frozen view with a collapsed text level set keeps its stored descriptor (history is immutable); re-freezing gives the correct levels |
| SX151-KL-02 | the project table's status column is outside the trust root; availability comes from the verified manifest |
| SX151-POOL-OBS-01 | D2's ratio from huge, nearly equal statistics is ill-conditioned exactly as in native mice (open P4 observation) |
| SX151-POOL-OBS-02 | open P4: `VectorPool.to_dict()` can carry a float infinity inside the B / T matrices for 1e308-scale inputs (unreachable from real fits; changing it would alter the stored record shape) |
| SX151-POOL-OBS-03 | open P4: Barnard-Rubin df with a subnormal within-imputation variance is off by up to 50% (as in v1.5.0); F log p for a numerator df of 1e6 – 1e9 keeps a relative error up to ~3e-10 (refused from ~1e10); unreachable from real fits |
| SX151-EDU-OBS-01 | open P4: the full reproducibility design code has no exactness guard for non-decimal inputs (API only) |
| SX151-TEVID-OBS-01 … -05 | open P4 observations of the independent test-evidence review: some sub-claims red on v1.5.0 only through a missing new name; some expected strings formatted through the app's own formatter (numbers independent); one weak AUD-019 test; positive controls that assert new keys; test hygiene (defect register) |
| SX151-KIT-OBS-01 | open P4: the kit README names `manual_acceptance_v1.5.0.md`; the 1.5.1 kit ships `manual_acceptance_v1.5.1.md` (unchanged in the build commit `2d8f5fd`; fixed at the next refreeze) |
| SX151-README-OBS-01 | open P4: the README of the build commit has no compatibility disclosure, and its `docs/v1.5.1/` holds the pre-qualification records (see section 7) |
| SX151-QUAL-OBS-01 … -08 | P4 observations of the G5 part B review of the qualification and of the qualification chain: the sealed runner binding's note still names the developer-side suite on 4a095b2 (prose only; counts correct; seal not modified); the operator's Q1 review was written within a minute (dispositions independently confirmed); the network monitor watches the application, R and the ATA controller only; the declared-skip list is generated from the run (closed against the v1.5.0 list); path_long stops at its by-design refusal; the owner deferrals OWN-151-01 / -02 come from the working session; Q2-POWER-ENV environment identity (as v1.4.0 / v1.5.0); a launcher exit line missing once on the superseded `86f4f34` |
| F140-AUD-P4-3, F140-AUD-P4-4, F140-AUD-P4-6, BETA3-RB-05, M-01 | carried P4, owner-accepted, unchanged |

## 5. Decisions

| Id | Date | Decision | Status |
|---|---|---|---|
| OWN-151-01 | 2026-12-13 | Matched performance deferred again (DEFERRED_OWNER_APPROVED, not PASS) | APPROVED (owner answers given in the working session of 2026-12-13/14, recorded in `tasks/todo.md`) |
| OWN-151-02 | 2026-12-13 | Offline firewall-block run deferred again (DEFERRED_OWNER_APPROVED, not PASS) | APPROVED (same source) |
| OWN-151-03 | 2026-12-14 | D1 Reiter df refused whenever c2 ≤ 0 (incl. r = 0, complete-data df ≤ 5) | APPROVED (same source) |
| OWN-151-04 | 2026-12-13 | GitHub DRAFT release only; v1.5.0 stays Latest; the owner decides publication | APPROVED |
| OWN-151-05 | 2026-12-14 | Publish the reviewed draft v1.5.1 as the Latest release (publication does not by itself ratify the items below) | APPROVED |

**Awaiting owner ratification** (PROPOSED_PENDING_OWNER_RATIFICATION) — the integrator defaults INT-151-01 …
INT-151-12, the packaging deviation SX151-EVID-A02 (section 2.4) and the known limitations of section 4: INT-151-01 archive schema 2
always; INT-151-02 correlation-scale symmetry tolerance; INT-151-03 labelled tipping + margin decision columns;
INT-151-04 exact boundary rounding (numbers change); INT-151-05 severity downgrades (SX150-AUD-002, -009, -012, -016,
-019); INT-151-06 public-2 shipped with v1.5.1 only; INT-151-07 Word / PDF profile left as is; INT-151-08 inherited
interpretation texts unchanged; INT-151-09 imputed-group restriction on MI-R11; INT-151-10 superseded V150-REV-06
tests; INT-151-11 the user-folder name inside the public Test50 fixture stays in the evidence derivatives; INT-151-12 README names 1.5.1 as current (three inherited README version-identity checks made successor-aware). Carried v1.5.0 decisions in force are listed in [decision_register_v1.5.1.csv](decision_register_v1.5.1.csv).

## 6. Test summary

| Item | Result |
|---|---|
| Red on v1.5.0 / green on the corrected tree (developer-side, per workstream) | mcar 90 F → 289 passed; routes 38 F → 39; teach 116 F → 140; store 38 F / E → 40; evid probe 27 / 39 (strict 52 / 64) → 0 / 0, sanitizer 11; G5 fixes 194 F on 241076d / 191 F on c26acd8 → 312 passed; kit case X151 12 / 12 FAIL on 241076d → 12 / 12 PASS. Raw outputs in the evidence package (Run register). |
| Full source suite (developer-side, before the G5 fixes, tree 4a095b2) | 6691 tests, 0 failed, 251 declared skips (247 inherited + 2 historical-binding + 2 superseded) |
| Full suite of record on the build tree `2d8f5fd` (clean pin, ATA candidate environment) | 7515 tests: 7264 passed, 251 declared skips (247 identical to v1.5.0 + 4 predeclared), 0 failed, 0 errors; every test cited by the registers passed, except one sanitizer test added after the build (SX151-EVID-A02, run on tool 1.0.1) |
| Frozen kit `SX-ACC-1.5.1-1` on the real display (408 checks, 0 widget dialogs) | 408 / 408 PASS (396 + X151 12), 16 native dialog interactions, 0 Qt widget dialogs; N1 native dialogs 9 / 9 |
| ATA configured run and frozen pilot (adapter 0.10.1) | configured 429 / 429 + 15 subtests, ACCOUNTED / RECONCILED; frozen pilot 41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, 55 / 55 anchors; killed-worker pilot adverse by design |
| Q1 / Q2 | Q1 `0a369053…`: 42 stages, 31 PASS_WITHIN_SCOPE, 11 REVIEW_REQUIRED, 0 FAIL / BLOCKED; Q2 `69eafbd7…`: 28 stages, 22 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED, 0 FAIL / BLOCKED; every REVIEW_REQUIRED stage dispositioned (HRS private data withheld, Q2-POWER-ENV environment identity, declared skips, pf017 oracle-script warnings, path_long typed refusal); network monitored (0 connections), not disconnected |
| Matched performance | DEFERRED_OWNER_APPROVED (OWN-151-01), not a pass |
| Offline (firewall block) | DEFERRED_OWNER_APPROVED (OWN-151-02), not a pass |
| Fresh-context AI review (G5) | part A on `c26acd8`: GO-with-fixes (N1 / N2 P3 and N3–N7 P4 fixed in `86f4f34`); six independent reviews of 2026-12-14 (findings closure, diff, records, test evidence, pooling fix, display fix: no P1 / P2; their source findings fixed in `2d8f5fd`); part B on the qualification of `2d8f5fd`: GO-with-conditions (records named the superseded build — corrected; tag and assets on `2d8f5fd`; owner ratifications; deferrals stay deferred). Developer-side reviewers, not independent human certification. |

Every finding's test files and test-name prefixes, oracle and red / green evidence:
[Test_Register_v1.5.1.csv](Test_Register_v1.5.1.csv). Supplementary red evidence added after the independent
test-evidence review: SX150-AUD-015 (the v1.5.0 educational script run in a fresh Rscript prints 60 recruited / 7
clusters where the exact plan is 180 / 27) and SX150-AUD-006 (the final tests on 241076d), in the evidence package
under `evidence/work/evid_extra/`.

## 7. Verification

1. Check every downloaded asset against `SHA256SUMS.txt` (`sha256sum -c SHA256SUMS.txt`).
2. The release tag is on the build commit `2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15`; `python
   tools/sx_provenance.py` compares the source ZIP's digest with `_build.json` `src_digest`
   (`cb880f618bd19314ed3865b13a67145bf314d8658618703e484990c145e54542`).
3. Start `StatExplore\StatExplore.exe`: window title `StatExplore 1.5.1`, status bar `R ready: R version 4.6.2`,
   `_build.json` `"candidate": null`.
4. Optional: `Run_Acceptance.cmd "<path>\StatExplore.exe" -RealDisplay`, expected 408 / 408 PASS and "0 Qt widget
   dialog interaction(s)"; see [manual_acceptance_v1.5.1.md](manual_acceptance_v1.5.1.md) (the kit README still
   names `manual_acceptance_v1.5.0.md`; the file in the kit is `manual_acceptance_v1.5.1.md`, SX151-KIT-OBS-01).
5. The final release notes and registers are in the records commits after the build commit (branch `dev/v151`); the
   source ZIP of the build commit holds them in their pre-qualification state (identity and stages PENDING).
   In evidence paths of the records, `evidence/` stands for the root folder `StatExplore-1.5.1-Evidence/` of
   `StatExplore-1.5.1-Evidence.zip` (for example `evidence/work/mcar/redgreen/`);
   members listed in its `EXCLUDED_SYNTHETIC_SAMPLES.txt` are kept private (SX151-EVID-A02).

## 8. Records

| Record | Where |
|---|---|
| Registers | [defect_register_v1.5.1.csv](defect_register_v1.5.1.csv), [decision_register_v1.5.1.csv](decision_register_v1.5.1.csv), [capability_register_v1.5.1.csv](capability_register_v1.5.1.csv), [requirements_traceability_v1.5.1.csv](requirements_traceability_v1.5.1.csv), [Test_Register_v1.5.1.csv](Test_Register_v1.5.1.csv), [Gate_Register_v1.5.1.csv](Gate_Register_v1.5.1.csv), [Run_Register_v1.5.1.csv](Run_Register_v1.5.1.csv) |
| Generator | [make_registers.py](make_registers.py) (`python docs/v1.5.1/make_registers.py` with the application's Python; `--junit` imports the suite of record); integrity test `tests/test_v151_docs.py` |
| Acceptance | [Final_Acceptance_Record_v1.5.1.md](Final_Acceptance_Record_v1.5.1.md), [Final_Release_Acceptance_Checklist_v1.5.1.md](Final_Release_Acceptance_Checklist_v1.5.1.md), [manual_acceptance_v1.5.1.md](manual_acceptance_v1.5.1.md) |
| Workstream notes | [WS_MCAR_NOTES.md](WS_MCAR_NOTES.md), [WS_ROUTES_NOTES.md](WS_ROUTES_NOTES.md), [WS_STORE_NOTES.md](WS_STORE_NOTES.md), [WS_TEACH_NOTES.md](WS_TEACH_NOTES.md), [WS_EVID_NOTES.md](WS_EVID_NOTES.md), [WS_FIX_NOTES.md](WS_FIX_NOTES.md), [KIT_X151_ORACLE.md](KIT_X151_ORACLE.md) |
| History | [HISTORICAL_TEST_BINDING.md](HISTORICAL_TEST_BINDING.md), [SUPERSEDED_TESTS.md](SUPERSEDED_TESTS.md), [READ_TIME_NOTES_v1.5.0_records.md](READ_TIME_NOTES_v1.5.0_records.md); the v1.5.0 records in `docs/v1.5.0/` are unchanged |

Report problems through GitHub Issues with the window title, the `_build.json` version and the steps; never attach
personal or patient data.
