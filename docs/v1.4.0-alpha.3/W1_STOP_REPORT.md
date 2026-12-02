# W1 qualification and stop report — StatExplore 1.4.0-alpha.3 (W1.10)

**Candidate:** build commit `fc01c93` on `a3/qual` (from `dev/alpha3` `0672759`). Portable
`StatExplore-1.4.0-alpha.3-portable.zip` SHA-256 `20fa24ad…e666b`, `StatExplore.exe` `c123a9ca…1fcda`. Evidence:
[evidence_report_v1.4.0-alpha.3.md](evidence_report_v1.4.0-alpha.3.md).

**Stop condition (authorization §7):** W1 implementation is complete. No W2 (Milestones C + D) work was started.
Alpha.3 is offered for the final independent cumulative audit, external verification and owner acceptance. It has
not been released, tagged, pushed or merged into `main`.

## 1. Qualification outcome

| Gate | Result |
|---|---|
| Full suite at the build commit | 2189 nodes: 1948 passed, 241 declared skips, 0 failed |
| Frozen self-test | OK |
| ATA on the frozen build, real display (adapter 0.4.4, ATA-CONTRACT-1.4.3) | 24 / 24 (22 CONTRACT_PASS + 22 GUI_PASS, 2 REFUSAL_PASS), STRICT review CONSISTENT |
| ATA adapter suite | 268 / 268, 0 skipped (the 36 frozen-archive tests executed) |
| Acceptance kit SX-ACC-1.4.0a3-1 on the frozen portable | 185 / 185 PASS |
| Provenance | 7 / 7 PASS |
| Stress (SR04 kill, SR02 ×2, SR08) | 0 orphans; repeated runs give identical observations |
| A4 performance | no workflow regression; 4 sub-second analysis regressions (evidence report §6) |

Defects found and corrected by this qualification (test tool only, no application change; register QUAL-01..03):

- QUAL-01: the adapter's application-version rule;
- QUAL-02: the frozen controller kit lacked the 1.4.x reference files, so the owner kit could not run the new cases;
- QUAL-03: the adapter's frozen-archive tests used the W0 program pins.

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

- **Final independent cumulative audit not yet done.** 19 register rows are corrected but only integrator-verified:
  AUD8-01..04, AUD18-01/02, AUD20-01..03, AUD21-01/03/04/05, the AUD5-08 / AUD6-08 / AUD7-04 remainders, and
  QUAL-01..03. ATA rounds 3–4 (contracts 1.4.2 / 1.4.3) are integrator-verified.
- **Performance.** Sub-second analysis regressions against alpha.2 are not profiled:
  - one-way ANOVA at 100k rows: +0.95 s (+34 %);
  - Pearson correlation at 100k: +0.30 s;
  - regression at n = 500: +0.41 s;
  - Welch ANOVA: +0.47 s, from its new pairwise comparisons.

  Inherited linear regression on 100,000 rows takes ~59 s in both alpha.2 and alpha.3.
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
2. the final independent cumulative audit, including QUAL-01..03.
