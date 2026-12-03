# StatExplore 1.4.0-alpha.3 — Milestones A + B (internally qualified candidate)

**This is an internally qualified candidate, not the v1.4.0 release and not yet externally accepted.** An
independent cumulative audit, external verification and the owner's approval are still required. Primary target:
the **portable** application (`StatExplore-1.4.0-alpha.3-portable.zip`). Evidence:
[`docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md`](v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md) ·
stop report [`W1_STOP_REPORT.md`](v1.4.0-alpha.3/W1_STOP_REPORT.md) · development ledger
[`docs/w1/ALPHA3_LEDGER.md`](w1/ALPHA3_LEDGER.md).

## What is new for users

**New analyses**

- **Count and positive-outcome regression:** Poisson, negative binomial, quasi-Poisson and Gamma, with a log link.
  - Count models can take an optional exposure (rates).
  - Results include rate / mean ratios and model-appropriate tests.
  - Impossible fits are refused with a reason. Examples: an all-zero category, an exact fit, a negative binomial model
    that is really Poisson.
- **Linear regression with robust standard errors** (HC0–HC5, HC3 recommended), shown next to the classical ones.
- **Bootstrap confidence intervals** (percentile, basic, BCa) for a mean, a paired mean difference and a difference of
  two means. The seed is recorded, so a result can be reproduced exactly.
- **Proportions and counts:** one and two proportions, exact binomial, goodness of fit, McNemar and Cochran's Q.
- **Rank tests:** sign, Wilcoxon signed-rank, Mann–Whitney, Kruskal–Wallis, Friedman, Kolmogorov–Smirnov, Dunn and
  pairwise Wilcoxon.
- **Equivalence (TOST) and non-inferiority** with margins in the outcome's own units.
- **Kendall's tau-b** correlation.
- **Existing analyses report more:**
  - one-way ANOVA: eta² and omega²;
  - Welch ANOVA: pairwise Welch comparisons (Holm by default);
  - repeated-measures ANOVA: uncorrected, Greenhouse–Geisser and Huynh–Feldt results side by side;
  - factorial ANOVA: Type I / II options;
  - hierarchical regression: partial R²;
  - correlation: the p-value method used.
- **Effect sizes** come with confidence intervals where they can be computed correctly. Otherwise they say why not.

**New workspaces and tools**

- **Research Design** (no data needed): power, required sample size (with attrition and clusters), minimum detectable
  effect and a power curve, with a reproducible R script.
- **Assumption assessment** for each result.
- **Comparisons of modelling approaches**, for example a mixed model against GEE on the same data.
- **Teaching levels and key facts** in reports.
- **Integrated plots** whose drawn points and intervals are checked against the stored fit. An interval is not drawn
  when the design is too ill-conditioned for it to be accurate; centre or rescale a predictor such as calendar years.
- **Code views** with R syntax highlighting and "Save as .R".
- **"Sample:" line** on each result: how its rows arose (rows imported, filters, missing values).
- **Analysis Builder:**
  - a search box that also understands η², ω² and χ²;
  - favourites, recent analyses and drafts;
  - keyboard help (F1).

**Safer work**

- Each save is checked by reading it back before it replaces your file.
- The last 5 versions are kept in a `<name>.backups` folder.
- Unsaved work is copied to a recovery folder every 5 minutes; after a crash use File > Recover Unsaved Work. Both
  intervals can be set in Settings.
- CSV and clipboard exports guard against spreadsheet formulas.

**Corrected from 1.4.0-alpha.2:**

- one-column data with missing values lost rows in R (W0-D12);
- non-finite or non-numeric test options reached R (W0-D13);
- Cohen's d / Hedges' g intervals were inaccurate at very large effects (W0-D14);
- the corrections of 21 independent audit rounds.

## Qualification (build `8a31a62`, after the final independent audit ALPHA3-AUD22)

| Check | Result |
|---|---|
| Full automated suite (89 files, real R) | 1981 passed, 241 declared skips, 0 failed |
| Frozen program self-test | OK |
| Application Testing Adapter 0.4.5 on the portable program, real display | 24 / 24 cases pass, independent review consistent |
| Adapter's own test suite | 273 / 273, nothing skipped |
| Acceptance kit (185 checks, new case A3: GLM / robust SE / Research Design against R, saving under faults, backups, recovery, cancellation) | 185 / 185 PASS |
| Source-to-build provenance | PASS |
| Stress (forced termination, repeated runs) | no orphaned processes, identical results |
| Build privacy check | no file of the portable / installer carries the builder's user or computer name |

The final cumulative audit ALPHA3-AUD22 found no P0–P2 problem. Its six minor findings are corrected:

- a tampered plot threshold now fails verification;
- the sample-flow bookkeeping is faster, which removes the correlation slowdown;
- stricter bootstrap record checks;
- the Welch ANOVA η² interval is labelled one-sided;
- the kit is rebuilt from the final source;
- the R uninstall log, which named the building computer, is no longer bundled.

Downloads (SHA-256 in `SHA256SUMS-1.4.0-alpha.3.txt`):

- the portable ZIP;
- the installer;
- the source ZIP;
- the acceptance kit (`Run_Acceptance.cmd`);
- the ATA pilot kit (`Run_ATA_Pilot.cmd`, needs the accepted alpha.2 source / portable and fixture archives as trust
  anchors).

Manual checks: [`manual_acceptance_v1.4.0-alpha.3.md`](v1.4.0-alpha.3/manual_acceptance_v1.4.0-alpha.3.md).

## Open owner decisions

These are listed with their current behaviour in the stop report:

- AUD10-06: eta² interval display;
- AUD10-07: prediction-interval assumptions labelled only;
- the CSV / clipboard apostrophe prefix is on by default;
- alphabetical order of text time levels;
- AUD19-04: centred or orthogonal polynomial time;
- F-04: accepted GLM precision;
- AUD21-02: neutral refusal note.

Clean-machine installation is **not claimed** (owner-approved deferral).

## Technical notes

- **Version:** 1.4.0-alpha.3 (`__version__`, `pyproject.toml` 1.4.0a3, installer). Results carry typed records of schema `sx-typed-result` 0.9, with explicit readers for older
  schemas. Results from before W0-D14 keep their interval labelled as legacy, never relabelled as exact.
- **GLMs:** native R `glm()` with the declared control (epsilon 1e-11, maxit 200). Infinite estimates are detected
  exactly before R, with a linear program. NB2 refuses its Poisson boundary.
- **Robust SE:** written in base R following the sandwich conventions; sandwich is not bundled. Bootstrap uses
  Mersenne-Twister / Inversion / Rejection with `sample.int`, and the draws are recorded.
- **Research Design engine:** pure Python and SciPy. SciPy is now in the frozen build (48 MB).
- **Acceptance contract SX-ACC-1.4.0a3-1:** 185 checks and 10 measurements. The alpha.2 inventory is unchanged; case
  A3 is new.
- **ATA adapter 0.4.5:** the contract is unchanged (ATA-CONTRACT-1.4.3). A QA build may omit the R installer's
  uninstall log (`R/unins000.*`); every other runtime file is still checked byte for byte. The application version a run must report
  follows the run mode. The frozen controller now bundles the 1.4.x references. The frozen-archive tests use the pins
  of the program that wrote the archive. Archives of adapter 0.4.3 replay with `--legacy`.
- **New tool:** `tools/sx_bench140a3.py` benchmarks the inherited and new analyses (A4).
- **Performance against alpha.2, same machine and session, after AUD22-02:**
  - workflows −6 % … +5 %;
  - Pearson correlation unchanged;
  - one-way ANOVA +0.27 s at 100k rows (R-side W1 work: plot data and the assessment refit);
  - Welch ANOVA +0.12 s, for the new pairwise comparisons.
