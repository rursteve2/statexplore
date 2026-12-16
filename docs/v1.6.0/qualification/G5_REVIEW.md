# G5 fresh-context review — StatExplore v1.6.0 candidate 3b4309b

Reviewer: fresh-context AI agent (no part in the build), 2026-12-16. Scope: protocol 11 G5. Read-only on all
materials; scratch in `E:\sx_v160_work\g5\` (scripts\, res\ = extracted Q1/Q2 ZIPs, app_values.json, oracle_values.json,
privscan_out.txt).

## Verdict: **GO** for G5 (no P0–P2 substantiated). Before G6 / publication: 3 P3 to close (2 fixes to the record or bundle wording, 1 owner decision); 5 P4 to disposition.

## 1. Independent oracle recalculation (app route run in-process on the frozen source vs own code)

The frozen `src_extract` was checked byte-identical to the published source ZIP (2989/2989 files), and its `src/` is
identical to the integ worktree. The app's routes were run through `py_integ.bat` (`scripts\app_routes.py`). The
independent values came from `scripts\oracle.R`, written from textbook formulas with stats/nlme/GPArotation and not the
app's lme4 path.

| Family | Fixture | Quantity | Result |
|---|---|---|---|
| Reliability | PF107 tau300 | raw / std alpha, Feldt 95 % CI (n = 294, complete cases) | match ≤ 4e-16 |
| Agreement | PF109 kripp2011 | Krippendorff alpha, D_o, D_e, interval + ratio (own coincidence-pair code) | match ≤ 1e-15; 0.8491 / 0.7974 = published Krippendorff (2011) |
| PCA / EFA | PF111 cont12 | PCA eigenvalues 1–4; ML 2-factor uniquenesses (stats::factanal), chi-square 289.355 df 43; oblimin Φ | eigen ≤ 2e-15; uniqueness ≤ 3.4e-6 (optimizer tol); χ² equal; Φ 0.33349 = Kaiser-normalized oblimin (own GPArotation run 0.3334928) |
| Mixed | PF113 nested, y ~ x + w + (1\|site/person) REML | fixed effects, SE, variance components, REML logLik vs nlme::lme | β ≤ 4e-8, SE ≤ 7e-7, logLik equal to 1e-11 |
| Mediation | PF117 med111_opp | within/between centring done here, a_w, a_b, b_w, b_b, level-specific products (nlme) | ≤ 1e-9; ind.within 0.168886, ind.between −0.369343 |
| Power / planning | P04 ICC(1) power (own F-ratio derivation) | (0.2→0.5, n 30, k 3) and (0→0.3, n 40, k 4) | ≤ 3e-16 (0.827303, 0.982317) |
| MI | PF124 K1 (8 frozen completions) | Rubin qbar/ubar/B/T/SE, Barnard–Rubin df, t for C1 (High−Low) and C4 (x1); D1 (Reiter df2) J1; D2 J2 | all ≤ 4e-15 |

The D1 Reiter-df expression was transcribed from the published formula and cross-read against the fixture's oracle.R.
That one term is therefore not fully independent. Every other value came from my own code.

## 2. Q1 / Q2 raw results and dispositions

| Archive (Results\) | SHA-256 | Raw | Disposition check |
|---|---|---|---|
| Q1 014647 | 6489b4ce… | 0 stages; `Runner file changed` → REVIEW_REQUIRED | runner defect 9, OWN-160-22; kept |
| Q1_blocked_2_longpath (session folder) | — | frozen_acceptance BLOCKED (PathTooLongError, deep runner root) | host path; runner moved unchanged; kept |
| Q1 053010 | 2629bf62… | 45 PASS_WITHIN_SCOPE / 15 REVIEW / **2 BLOCKED** (v160_other, pf018) | runner stage defects (c15635e), retried with `--retry-blocked` in the same session; original folders kept |
| **Q1 of record 053307** | 20ebb6c6… | 46 PWS / 16 REVIEW / 0 BLOCKED; item level 17289 PASS, **1 FAIL**, 281 NOT_RUN | see below |
| **Q2 071603** | 803bf2cb… | 32 PWS / 8 REVIEW; 7060 PASS, **1 FAIL**, 262 NOT_RUN; pins Q1 20ebb6c6 | see below |

- **FAIL (both rounds):** `matched_power` Q2-POWER-ENV ("same Python / NumPy / SciPy / platform as the Q1 anchor"). The
  12 matched exact pins pass. The anchor is the historical owner host. This is the same disposition as v1.4.0 / v1.5.0 / v1.5.1.
  Accepted.
- **NOT_RUN:** every source-suite stage reconciles exactly with the developer-declared count, except `suite_g4`
  (declared 1, actual 12). The 11 extra are `test_eda_categorical` / `test_measurement` tests skipped with "HRS test
  dataset not found". They are private real data and absent from the runner by design. They PASS in the suite of record
  (`freeze/sor/run/junit/suite_g4.xml`). The disposition is acceptable, but the triage mislabels them as declared skips
  (P4-2). Skip roster: `freeze/skips/declared_f160.json` has 264 entries (244 RUNTIME_CONDITION, 11 HISTORICAL_BINDING,
  6 ENV_PRIVATE, 2 SUPERSEDED, 1 REAL_DISPLAY). The dominant runtime reasons (164 "pandas >= 3: copy-on-write", no-op
  controls) are legitimate.
- **pf017:** 6 predeclared NOT_RUN campaigns are reconciled, plus 2 REVIEW. This is inherited.
- **pf018:** identity only. There is no comparator re-execution, and PF121/128/130 are absent (P3-1).
- **path_long** (Q2): the app gives its typed refusal of a 333-character export path under a 152-character TEMP. This
  is by design and matches the v1.5.1 precedent.
- **Network monitor:** netmon_Q1 / Q2 show 0 non-loopback connections from the monitored processes. This is not an
  offline PASS. G4 offline and performance are DEFERRED (owner) by OWN-160-23 and are stated as DEFERRED, not PASS, in
  RELEASE_BODY, the release notes §4.5 / §6, the run register and the acceptance record. The disclosure is truthful and
  visible.

## 3. Manifests and hashes

- `publish/assets/SHA256SUMS.txt`: all 15 assets verify. The portable (92c336a7…), source (b6f3f2be…), kit
  (9aa72e7a…) and ATA kit (e15a8ca3…) equal `freeze/candidate_SHA256SUMS.txt`. The exe inside the portable is
  5066ef98… = G0. `_build.json` reads 1.6.0, candidate null, commit 3b4309b, clean.
- `RELEASE_MANIFEST.json` matches SHA256SUMS. The identifier gate verdict is PASS.
- Evidence.zip: the inner `SHA256SUMS_EVIDENCE.txt` verifies (0 bad). Q1, Q2 and the blocked attempts are included
  as sanitized derivatives.
- Runner: `publish_work/runner_bound_raw.zip` = the bound runner on disk at `E:\sx160fq` (314/314 files identical). The
  published runner is its privacy derivative (P3-2).

## 4. Targeted code review (sampled)

- **Offline:** there is no network-capable code in `src/statexplore` (no urllib requests, socket, download.file or
  install.packages from a URL). `install.packages` appears only in exported user-run code and in the offline local-file
  package manager. `r/install_packages.R` is a developer tool and is not used at runtime.
- **Silent fallbacks:** I found only two. Both are explicit and recorded. The GLMM PIRLS tolerance retry goes through
  `sx_tol_note` → `checks` (mixed_struct.py:348-354, 422). The nlme PNLS tolerance retry goes into `sx_checks`
  (long_struct.py:1016-1023). Neither changes the model.
- **Defaults:** EFA rotations use Kaiser normalization. This is labelled in the output, documented in WS_EFA_NOTES, and
  reproduced in the education code (`edu_code_routes/factor.py:88`, `normalize = TRUE`). Results differ from the
  `psych::fa` default (Φ 0.333 vs 0.262 on cont12), so this is a P4 note. The refusal gates hold:
  `RANDOM_PATHS_VERIFIED = False` (mlmed.py:47). A08 MOVER is the default; the bootstrap interval is flagged as
  uncalibrated.
- **Schema compatibility:** typed records add `sx-typed-result/0.12` for new kinds only, and inherited kinds keep 0.11.
  Project format 4 is written only when v1.6 lineage, scales or provenance exist, with `.v<old>-backup` on overwrite.
  An unknown v160 payload refuses the whole file instead of stripping it. MI records 1.1 are read alongside 1.0. The Q1
  `typed_history` stage passed 247/247.

## 5. Privacy

I scanned every v1.6.0 asset (portable, source, kit, ATA kit, Evidence, Runner, PF public-1), including nested ZIPs, for
the Windows user name, the computer name, `\Users\<name>`, the owner email and "My stuff". Results:

- 0 hits for the computer name and 0 un-redacted user paths. "My stuff" occurs only inside
  `C:\Users\REDACTED-USER\...` or `<user>` paths.
- The remaining hits are third-party R/Python package text plus the pre-existing public author identity (P4-4).

## 6. Findings

**P0–P2: none.**

**P3**
- **P3-1 PF v0.18.0 gaps without an owner decision.** PF121, PF128 and PF130 have no fixture folder, and there is no
  per-campaign comparator re-execution (`pf018` = archive identity only). This is disclosed in release notes §4.4 /
  §6 G1 "REVIEW". `defect_register_v1.6.0.csv` row SX160-KL-PF018-GAPS has `decision_ids` "-". G6 requires that no
  residual P3 is unapproved, so the owner must accept it or have it closed. The science is mitigated: the v160 source
  stages test the app against the committed PF105–PF127 fixtures, and my recalculations agree.
- **P3-2 Runner asset mislabelled and derivative mapping not published.** RELEASE_MANIFEST.json and the RELEASE_BODY
  asset table call `StatExplore-1.6.0-Qualification-Runner.zip` (2e8dbd7f…) "copied-qualified / byte-for-byte copy;
  SHA-256 = qualified manifest". It is a privacy derivative (6 redactions) of runner_bound_raw.zip (8955941…). This
  works only because `publish_work/QUALIFIED_SHA256SUMS.txt` was seeded with the derivative hash. The release body prose
  says it is a privacy derivative "with a member ledger", but no ledger is published or committed:
  - Evidence.zip contains no ledger.
  - `evidence_public.LEDGER.csv` and `runner_pub/Runner.LEDGER.csv` exist only in publish_work.
  - The qualified hashes cited in the records do not appear in any public file: Q1 20ebb6c6 (derivative eedfce1c),
    Q2 803bf2cb (derivative 392f086c) and runner 8955941 (derivative 2e8dbd7f).

  Fix: label the runner "privacy derivative" and publish or commit the derivative ledgers.
- **P3-3 Release-notes claim not met.** RELEASE_NOTES §4.1 says the raw replicate evidence for the OWN-160-09 refusals
  "is packaged with the release evidence (PENDING)". Evidence.zip (71 members) contains none of it. In-repo summaries
  do exist (PF123 RESULTS.md / summary.json, PF125 CALIBRATION.md, PF117 calibration_results.json). Fix: package the raw
  replicates, or reword the note before publication.

**P4**
- **P4-1** RELEASE_BODY "Q1 / Q2: no failed or blocked stage", the run register and the acceptance record ("0 FAIL /
  BLOCKED") speak at stage level of the record-of-Q1. They omit the raw check-level FAIL Q2-POWER-ENV in both rounds
  and the 2 BLOCKED stages of Q1 053010 that were retried after a runner patch. Both are preserved in the evidence and
  in WS_FREEZE_NOTES §4.4. Suggest one clause in the body.
- **P4-2** WS_FREEZE_NOTES §4.4 counts suite_g4's 12 NOT_RUN as declared skips. 11 are HRS-data-absent skips (the
  runner reports declared 1 / actual 12). The substance is correct, but the label is wrong.
- **P4-3** The EFA oblimin/geomin default uses Kaiser normalization (labelled and documented), which differs from the
  `psych::fa` default. Consider stating this in the release notes for users comparing with psych.
- **P4-4** The public author identity is in published assets: the author name in LICENSE and `packaging/statexplore.iss`
  AppPublisher, and the owner email in `docs/release-audit-v1.0.0.md` (source ZIP). Both are pre-existing and were
  published in earlier releases. Owner awareness only. There is no computer name or user path.
- **P4-5** The release notes §4.1 mention the local path `E:\sx_v160_work\<ws>\…`. It is not personal but is
  host-specific and could be removed.
