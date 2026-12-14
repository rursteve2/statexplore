# v1.5.1 -> v1.6.0 carry-forward list (closeout actions 5 and 6)

Date 2026-12-14 | Source authority: the owner directive of 2026-12-14 (OWN-151-06,
[closure_audit/StatExplore_v1.5.1_Owner_Ratification_and_Closeout.md](../../v1.5.1/closure_audit/StatExplore_v1.5.1_Owner_Ratification_and_Closeout.md)),
the final v1.5.1 records on `dev/v151` (`docs/v1.5.1/defect_register_v1.5.1.csv`, `decision_register_v1.5.1.csv`,
`RELEASE_NOTES_v1.5.1.md` section 4) and the v1.6.0 handoff (`02` A11 / X01–X04, `09`, `11`).

Rules carried with every item: historical stored bytes and published assets stay immutable (version-aware readers and
read-time notices instead of rewrites); regression controls stay; no silent scope reduction and no tolerance change; a
"proposed disposition" below is a plan for the integrator, not a claim that anything is done. Priority follows the
directive: actual scientific / reporting and data-integrity impact first (H), then evidence / test quality (M), then
wording / process (L).

## A. Owner-named carry-forward items

| CF | Source | What is outstanding | Proposed v1.6 disposition | v1.6 req. | Priority |
|---|---|---|---|---|---|
| CF-01 | INT-151-07 (conditional) | Word / PDF export profile (V15-PREC01, 4-decimal p) kept for compatibility only; new reports must not show false zero p, a wrong inequality or rounding across the user's alpha | FIX: versioned report / export profile with exact p, stable tail / log p, `<` bound at the display floor, alpha-boundary digits; the historical profile only as an explicitly versioned, warned legacy rendering; golden historical bytes and new outputs tested separately | X01 | H |
| CF-02 | INT-151-08 (conditional) | Stored interpretation texts `p = {p:.3f}` can read as p = 0.000 | FIX: new interpretations never imply p = 0; read-time version-aware notice on misleading stored texts (incl. v1.5.0 one-sided and collapsed-level records); stored bytes unchanged | X01 | H |
| CF-03 | V150-PF17-01 / PMM guidance (known limitation, OWN-150-10) | PMM attenuation with tail-concentrated missingness and interactions (coverage 0.900 / 0.856 against 0.921–0.979) | IMPROVE: plan-time warnings for predictor-tail and interaction risk; side-by-side comparison with `norm` and compatible substantive terms; diagnostics in the report; no universal guarantee and no silent substitution; keep the limitation text until a calibration campaign (PF121 / PF122) shows otherwise | X02, I01 | H |
| CF-04 | V150-MIGUI-02 (open P4, known gap) | Custom linear contrasts / joint tests (`MIAnalysisSpec.contrasts` / `joint_tests`) exist in the API only | FIX: GUI editor with the same estimand contract, explicit reference / coding, multiplicity and stable term identities (PF124) | I07 | H |
| CF-05 | INT-151-02 (accepted with validation documentation) | Consolidated validation note for the correlation-scale symmetry tolerance 64 eps max(1, kappa), capped 1e-6 | DOC + regression: one validation note (derivation, the 688 route matrices, asymmetric and valid controls) and an explicit statement that the tolerance is not an inferential tolerance; keep the controls in G3 | X02 | M |
| CF-06 | INT-151-04 (accepted; "record changed planning numbers") | The changed recruitment / n2 / cluster numbers at exact whole-number boundaries are disclosed but not listed | DOC: a table of affected planning examples (v1.5.0 vs v1.5.1 numbers) produced from the specification by an independent rational-arithmetic oracle | X02 | M |
| CF-07 | INT-151-11 (not ratified as-is) | Third-party user-folder identifier in public fixtures / evidence | see `privacy/PRIVACY_DERIVATIVES.md`: new versioned derivatives are built and verified but not published; the tracked fixtures `tests/fixtures/v134/StatExplore_Test50_Reproducibility.sxp`, `StatExplore_Test52D_Persistence.sxp`, the identifier string in `tests/test_v134.py`, four tracked v1.4.0-alpha evidence ZIPs, every source ZIP since v1.3.4 and git history still carry it; v1.6 must not publish new copies (append-only sanitized replacement fixtures + kit fixture swap; owner decision on history / old source ZIPs) | X03 | H (privacy) |
| CF-08 | SX151-EVID-A02 (conditional) | Publish corrected tool identity; independently verify public derivatives; distinguish build source from post-build tooling | DOC + publication step: tool identity table (closeout record section 4) goes into the next release notes; every public derivative of v1.6 verified by an independent every-depth manifest + identifier scan (tools/v160_closeout) | X03 | M |
| CF-09 | OWN-151-01 / OWN-151-02 (deferred, not passed) | Matched performance v1.4.0 -> v1.5.0 -> v1.5.1 -> v1.6.0 and an actual offline run never happened | MANDATORY in v1.6 (section C); no carried deferral | G04, G05 | H |

## B. Every disclosed, not corrected P4 of the final v1.5.1 defect register (27 rows)

Open (17): SX151-POOL-OBS-01, -02, -03, SX151-EDU-OBS-01, SX151-TEVID-OBS-01 … -05, SX151-KIT-OBS-01,
SX151-README-OBS-01, SX151-QUAL-OBS-01, -03, -05, -06, V150-TEACH-OBS-01, V150-MIGUI-02 (= CF-04).
Disclosed pending owner review (3): SX151-PRIV-OBS-01, SX151-KL-01, SX151-KL-02.
Owner-accepted P4 / known limitations (7): V150-PF17-01 (= CF-03), F140-QUAL-01, F140-AUD-P4-3, F140-AUD-P4-4,
F140-AUD-P4-6, BETA3-RB-05, M-01.
(The six CLOSED P4 observations, G5-N6, SX151-EVID-A02, SX151-QUAL-OBS-02, -04, -07, -08, are not carried; A02's owner
conditions are CF-08.)

| CF | Id | Status in v1.5.1 | Observation (short) | Proposed v1.6 disposition | Priority |
|---|---|---|---|---|---|
| CF-10 | SX151-POOL-OBS-01 | OPEN | D2 riv ill-conditioned for huge nearly equal statistics (1e300; as native mice) | VERIFY: log-scale / difference-of-squares form against an mpmath oracle; keep native agreement visible; refuse if the conditioning bound is exceeded | M (numerical, extreme inputs) |
| CF-11 | SX151-POOL-OBS-02 | OPEN | `VectorPool.to_dict()` can carry float inf in B / T at 1e308 scale | FIX with a new stored-record schema version (non-finite encoded explicitly, typed refusal); old records read unchanged | M (data integrity, unreachable from real fits) |
| CF-12 | SX151-POOL-OBS-03 | OPEN | Barnard-Rubin df with subnormal ubar off by up to 50%; F log p rel. error ~3e-10 for df1 1e6–1e9 | VERIFY: rescaled computation against mpmath; typed refusal outside the verified range | M |
| CF-13 | SX151-EDU-OBS-01 | OPEN | Full reproducibility design code lacks the exactness guard for non-decimal inputs (API only) | FIX: same exactness guard / status downgrade as the educational design script (PF128) | M (reporting) |
| CF-14 | SX151-TEVID-OBS-01 | OPEN | Some red evidence is only a missing new name (AttributeError / ImportError) | TEST QUALITY: behavioural red checks for the PF129 replay of the 24 findings | M |
| CF-15 | SX151-TEVID-OBS-02 | OPEN | Some expected values pass through app formatters (numfmt) or app-generated replay scripts | TEST QUALITY: fully literal expected strings / independent replays in PF129 | M |
| CF-16 | SX151-TEVID-OBS-03 | OPEN | AUD-019 bound-text test asserts only for `<` / `>` texts | TEST QUALITY: add an unconditional assertion as a new test (old test kept) | L |
| CF-17 | SX151-TEVID-OBS-04 | OPEN | Positive controls of AUD-007 / -016 / -020 / -022 assert v1.5.1-only keys | TEST QUALITY: version-neutral positive controls in PF129 | L |
| CF-18 | SX151-TEVID-OBS-05 | OPEN | Test hygiene (unlabelled controls, `==` on an EM statistic, oracle R library not in the repository, a fixture without README) | TEST QUALITY: label controls, tolerance-documented comparison as new test, record the reference library location / versions, fixture README (append-only) | L |
| CF-19 | SX151-KIT-OBS-01 | OPEN | Kit README names `manual_acceptance_v1.5.0.md` | FIX in the v1.6 kit (new kit version) | L |
| CF-20 | SX151-README-OBS-01 | OPEN | README of the build commit lacks the compatibility disclosure; its `docs/v1.5.1/` holds pre-qualification records | PROCESS: v1.6 final records and README disclosure inside the build (or an explicit pointer); integrator-owned | L |
| CF-21 | SX151-QUAL-OBS-01 | OPEN | Sealed runner binding prose names 4a095b2 (counts correct) | PROCESS: v1.6 binding generated from the exact suite-of-record identity | L |
| CF-22 | SX151-QUAL-OBS-03 | OPEN | Network monitor ignores python.exe-hosted stages | FIX in the v1.6 runner (all child processes) — never a substitute for the offline run (G05) | M |
| CF-23 | SX151-QUAL-OBS-05 | OPEN | path_long stops at its by-design refusal; save / reopen / R console not exercised under a long TEMP path | VERIFY: an additional long-but-supported path case in Q2 | M |
| CF-24 | SX151-QUAL-OBS-06 | OPEN | Owner deferral source for OWN-151-01 / -02 was the working session only | CLOSED BY SUPERSESSION for v1.6: no deferral carries (OWN-151-06, 11 §G4); any v1.6 waiver needs an explicit primary owner decision | L |
| CF-25 | V150-TEACH-OBS-01 | OPEN | Code comments: viz/predict.py docstring, unreachable `bar` branch in eda.py, screening.py comment | FIX (comments only, no behaviour) | L |
| CF-26 | SX151-PRIV-OBS-01 | DISCLOSED_PENDING_OWNER_REVIEW | Owner-derived example in the v1.5.1 build's sanitizer docstring (already neutral on dev/v151 since 809c160) | OWNER: not named in the 2026-12-14 directive; propose "accept as disclosed; fixed after the build" (no old bytes change) | L (privacy, owner) |
| CF-27 | SX151-KL-01 | DISCLOSED_PENDING_OWNER_REVIEW | v1.5.0 frozen view with a collapsed text level set keeps its descriptor | NOTICE: version-aware read-time notice (X01 historical notices); history immutable | M (reporting) |
| CF-28 | SX151-KL-02 | DISCLOSED_PENDING_OWNER_REVIEW | Project table status column outside the MI trust root | VERIFY / FIX: bring the column under the trust root with a new schema version, or keep displaying only the verified manifest status (owner) | M (data integrity) |
| CF-29 | F140-QUAL-01 | ACCEPTED (monitoring) | Rare A7 redraw timeout (about 1 in 75) | KEEP MONITORING in every frozen kit run; investigate any recurrence with the redraw log | M |
| CF-30 | F140-AUD-P4-3 | ACCEPTED | Call-like display name read as a transformed term in interpretation wording | FIX if touched by the new term-identity work (stable term ids, I07); else keep | L |
| CF-31 | F140-AUD-P4-4 | ACCEPTED | Tracked f140 fixtures carry local `E:\` work paths (no user / computer name) | KEEP (pinned fixtures); include in the X03 identifier / path scan of new public derivatives | L (privacy) |
| CF-32 | F140-AUD-P4-6 | ACCEPTED | Studio refusal switches to the Preview tab | KEEP or FIX in Visualization Studio work (UI only) | L |
| CF-33 | BETA3-RB-05 | ACCEPTED | Separation certificate resolution limit (~1e-9 SD) | KEEP (documented numerical resolution limit) | L |
| CF-34 | M-01 | ACCEPTED | `fillna` on all-missing float columns warns under pandas 3.1.1 (future error) | FIX if the pandas pin changes (X04); else keep | L (dependency) |

## C. Performance and offline are mandatory for v1.6.0 (closeout action 6)
- OWN-151-01 (matched performance) and OWN-151-02 (offline firewall-block run) were owner-approved deferrals **for
  v1.5.1 only** and are recorded as DEFERRED_OWNER_APPROVED, never PASS. The owner directive of 2026-12-14 states that
  neither prior deferral is a PASS or a blanket waiver for future releases; the v1.6.0 handoff (`00_READ_FIRST.md`,
  `11` G4) makes both mandatory, and `OWNER_DECISIONS_CHAT.md` fixes how: OWN-160-02 (temporary Windows Firewall
  outbound-block rules for the portable StatExplore.exe and every bundled R / child executable, positive network
  control, effective-firewall-state record, rules removed afterwards) and OWN-160-03 (matched performance only in an
  owner-arranged idle window, never unattended).
- **No deferral is carried into v1.6.0.** Any new waiver needs an explicit new owner decision. A network monitor on a
  connected machine is never an offline PASS. v1.8 platform qualification deferrals (installer, upgrade / rollback /
  uninstall, physical display scaling, accessibility, clean machine; INH-150-01) are unchanged.
- Baselines for the matched comparison are the verified official portables extracted under
  `E:\sx_v160_work\baseline\<tag>\portable\` (see [BASELINE_VERIFICATION.md](BASELINE_VERIFICATION.md) section 3:
  v1.4.0 `1d997e3e…`, v1.5.0 `3066a069…`, v1.5.1 `589c0f8c…`). New-workload calibration (scoring, factor, crossed /
  GLMM, MI, refitted power, AMD) is v1.6-specific and must be pre-registered before measuring (11 §Performance).

## D. Counts
- Owner-named carry-forward items: 9 (CF-01 … CF-09).
- Disclosed, not corrected P4 rows of the final v1.5.1 defect register: 27 (17 open, 3 disclosed pending owner
  review, 7 owner-accepted), listed as CF-10 … CF-34 plus CF-03 (V150-PF17-01) and CF-04 (V150-MIGUI-02).
- Total carry-forward rows: 34 (CF-01 … CF-34). Items that need an owner decision: CF-07 (repository history / old
  source ZIPs / publication of the new derivatives), CF-26 (SX151-PRIV-OBS-01), CF-28 option choice, and INT-151-12
  (not named in the directive; still PROPOSED_PENDING_OWNER_RATIFICATION).
