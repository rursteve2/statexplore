# W1 qualification and stop report — StatExplore 1.4.0-alpha.3 (W1.10)

**Candidate (revision 2, after ALPHA3-AUD22):** build commit `8a31a62` on `a3/qual` (from `dev/alpha3` `0672759`).
Portable `StatExplore-1.4.0-alpha.3-portable.zip` SHA-256 `5f40180b…18e35`, `StatExplore.exe` `f16a48c8…4e9d6`.
The first candidate `fc01c93` is superseded. Evidence:
[evidence_report_v1.4.0-alpha.3.md](evidence_report_v1.4.0-alpha.3.md).

**Stop condition (authorization §7):** W1 implementation is complete. No W2 (Milestones C + D) work was started.
Alpha.3 is offered for the final independent cumulative audit, external verification and owner acceptance. It has
not been released, tagged, pushed or merged into `main`.

## 1. Qualification outcome

| Gate | Result |
|---|---|
| Full suite at the build commit | 2222 nodes: 1981 passed, 241 declared skips, 0 failed |
| Frozen self-test | OK |
| ATA on the frozen build, real display (adapter 0.4.5, ATA-CONTRACT-1.4.3) | 24 / 24 (22 CONTRACT_PASS + 22 GUI_PASS, 2 REFUSAL_PASS), STRICT review CONSISTENT |
| ATA adapter suite | 273 / 273, 0 skipped |
| Acceptance kit SX-ACC-1.4.0a3-1 on the frozen portable | 185 / 185 PASS |
| Provenance | 7 / 7 PASS |
| Build privacy check | PASS (10124 files) |
| Stress (SR04 kill, SR02 ×2, SR08) | 0 orphans; repeated runs give identical observations |
| A4 performance | no workflow regression; after AUD22-02 only one-way ANOVA +0.27 s and Welch ANOVA +0.12 s at 100k rows (documented) |
| Final cumulative independent audit ALPHA3-AUD22 | GO-with-fixes, no P0–P2; AUD22-01..06 corrected (red / green, 13 / 13 mutants killed) |

Defects found and corrected by this qualification (test tool only, no application change; register QUAL-01..03):

- QUAL-01: the adapter's application-version rule;
- QUAL-02: the frozen controller kit lacked the 1.4.x reference files, so the owner kit could not run the new cases;
- QUAL-03: the adapter's frozen-archive tests used the W0 program pins;
- QUAL-04 (after AUD22-06): adapter 0.4.5 lets a QA build omit the R uninstall log.

## 2. Open owner decisions (not decided by the developer)

| ID | Decision needed | Current state |
|---|---|---|
| **AUD10-06** (P2) | eta² confidence interval display for one-way ANOVA (C05): adding it needs an ATA frozen-table revision (ATA-003 inventory) | interval not displayed; 13 effect intervals typed "unavailable" with reasons. **The only unresolved P0–P2 item** |
| **AUD10-07** | prediction-interval (C11) assumptions are labelled only, not checked | labelled |
| CSV / clipboard apostrophe prefix | the spreadsheet-formula guard (cells starting `= + - @` get `'`) is on by default; opt-in is the alternative | on by default (xlsx cells are typed text regardless) |
| Text time levels | text time levels are ordered alphabetically (pre / mid / post drawn mid → post → pre) | unchanged |
| **AUD19-04** | centred or orthogonal polynomial time for raw calendar-year quadratic fits (~1.5 % off in the quadratic coefficient) | intervals withheld above the measured conditioning threshold; the user is told to centre / rescale |
| **F-04** | GLM precision: accept the declared IRLS control (epsilon 1e-11, maxit 200) | integrator decision: accepted (≤ 10 % of every derived bound used). The alternative is one extra IRLS polishing iteration |
| **AUD21-02** | neutral refusal note shown in both states | integrator decision, reported |

## 3. Remaining limitations

- **Corrections awaiting re-audit.** ALPHA3-AUD22 closed 15 pending rows and QUAL-01..03. Eight rows are corrected but
  not yet re-audited: AUD21-04 (completed by AUD22-03), AUD22-01..06 and QUAL-04 (the adapter 0.4.5 runtime rule; it
  needs the integrator's or owner's confirmation).
- **F-04:** the derivation was reproduced independently by AUD22. Owner ratification is recommended before acceptance.
- **Privacy:** two pinned or published binaries in the source ZIP hold the user name in a path; neither holds the
  computer name. They are `tests/fixtures/v1_0_project.sxp` and `docs/v1.3.6/acceptance/*.zip`, and were left
  unchanged (owner decision).
- **Performance.** After AUD22-02 the remaining W1 costs against alpha.2 at 100,000 rows are:
  - one-way ANOVA: +0.27 s (plot data, assessment refit and η² / ω² refit in R; documented);
  - Welch ANOVA: +0.12 s (new pairwise comparisons).

  Inherited linear regression on 100,000 rows takes ~55–59 s in both versions.
- **Status "warning"** on the synthetic 100k Welch t (both versions) and the 100k Mann–Whitney: these are application
  messages, not failures; their text was not reviewed in this qualification.
- **GUI manual checks:** P, B8, RD and W1 in [manual_acceptance_v1.4.0-alpha.3.md](manual_acceptance_v1.4.0-alpha.3.md)
  are for the owner. The automated real-display coverage is the ATA A3 leg (22 cases).
- **Clean-machine installation: NOT CLAIMED** (owner-approved deferral). Installer upgrade provenance: not run
  (deferral). Physical display scaling: not run (simulated scaling tested).
- **pandas 2.x.** The full suite ran on the bundled runtime only (pandas 3.1.1). The pandas 2.2 / 2.3 runs of the
  alpha.2 checkpoint were not repeated for Alpha.3.
- **ATA coverage** is the 24 declared cases. Analyses outside them are verified by the suite's oracle tests and the kit,
  not by the adapter.

## 4. Blockers

None for the internal candidate. **For acceptance:**

1. the owner's decision on AUD10-06 (the zero-unresolved-P0–P2 rule);
2. a re-audit of the AUD22 corrections and QUAL-04 (or the integrator's acceptance of them), and the owner's
   ratification of F-04.
