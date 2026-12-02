# ALPHA3-AUD13: corrective re-audit of AUD12-01..06, and first audit of round 3 (B-01 mixed / GEE / survey, remaining W1.03 typed records)

**Target:** `a3/stats` @ `577908e` (`577908eb6bbf7fb62b814d1e0dcc9fedcdf7a40f`), pinned read-only at `E:\sx_a3_aud13b`.
**Predecessor:** `41491ee`, exported with `git archive` to `E:\sx_tmp\aud13\prev41` for red/green and regression comparisons.
`v1.4.0-alpha.2` export: `E:\sx_tmp\aud10\a2`. `a82cda5` export: `E:\sx_tmp\aud12\prev` (byte-identical to `git show a82cda5:` for every file under `src`).
**Scope:** `41491ee..577908e`: `b993721`, `3cd5f71`, `239c43c`, `5f40cf4` (round 3, report §8) and `577908e` (AUD12 corrections, report §9); 15 files, +6035 / -54.

**Requirements:** W1_A+B.md (W1.02, W1.03, W1.06, W1.07, W1.09); Milestone A draft rev1 (C09, C19, C21, C25, C26, C28/C29, C35-C39); Milestone B draft rev1 (B-01); Statistical_Edge_Case_Register_rev2; QA_Policy_rev4 severity scale; Fable_Audit_Protocol.md.

**Auditor:** independent. No code under review was written or changed by the auditor. Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit13\` (AUD12 probes repointed at the pin in `audit13\rerun12\`). Scratch: `E:\sx_tmp\aud13\`.

**Runs:** Windows venv, real R 4.6.2 (car 3.1.5, afex 1.5.1, emmeans 2.0.4). Runners: `py.bat` / `pt.bat` (pin), `pyprev.bat` (41491ee), `pya2.bat` (alpha.2), `py82.bat` (a82cda5), `rs.bat` (Rscript). The developer's report was used only to locate claims.

**Oracles (none from application output):** `rmo.py`, my own RM / mixed ANOVA: orthonormal Helmert within-contrasts (Kronecker for several within factors), multivariate between-subject regression with sum coding (Type III), univariate F from traces, GG, car's Lecoutre HF, Mauchly W with the Anderson p (as `stats::mauchly.test`), partial and Bakeman generalized eta², equal-weight EMMs with pooled-covariance SE. Validated against PF021 `rm.1`-`rm.13` to rel <= 1.3e-13 (`p00_shape.py`). For W1.03: SciPy `binomtest` / `mannwhitneyu` / `wilcoxon` / `kstwobign`, statsmodels `multipletests`, and my own Wilson, Dunn (tie-corrected), McNemar, Cochran Q, TOST and NI formulas.

## 1. Closure table (AUD12)

| Item | Verdict | Evidence |
|---|---|---|
| AUD12-01 (P1) RM / mixed guard falsely refuses genuine data | **CLOSED for the stated cases; the correction introduced AUD13-01 (P1) and leaves AUD13-02 (P2) and AUD13-06 (P3)** | Every AUD12 case now runs (`rerun12/p01_rm_guard.out`, `p01b_oracle.out`): offsets 1e3 / 1e6 / 1e9, between-participant SD 1e6 (F 846.2837342994703 = exact rational oracle), unbalanced mixed at 1e6 / 1e9. `p01_rm_oracle.out`: 17 genuine designs (1 or 2 within factors, between groups 5/9 and 4/6/9, two-level within, offsets up to 1e9, between SD 1e6) agree with `rmo.py` for F, GG-corrected df, p, MSE, partial / generalized eta², Mauchly W and p, GG, HF, p_GG, p_HF, EMM mean / SE / CI; the worst relative error is 1.9e-9 (p, between SD 1e6), all others <= 1e-10. `p12_rm_more.out`: offset 1e12 with SD 1 exact; a between group of size 1; two between factors (ges checked by hand). `p03_rm_edges.out`: numeric IDs, a missing value, a missing row, equal and unequal replicates per cell all exact. Exact zeros stay not estimable at offsets 0, 1e6, 1e9 and 1e12 (fractional effects), in mixed designs, in the between stratum only and in one within stratum only. No fake values. **But** the new blanket muffle of car's "error SSP matrix" warning hides the only signal that GG / HF / Mauchly were dropped (AUD13-01); within-subject pairwise comparisons are still computed from the grand-centred fit (AUD13-02); the relative tolerance still refuses very-high-SNR data with a false message (AUD13-06). |
| AUD12-02 (P2) genuine 0.5 records refused | **CLOSED for 0.5; the same defect recurs for 0.6 records (AUD13-03, P2)** | My own a82cda5 project (made for AUD12, `E:\sx_tmp\aud12\old_prev.*`) now reads "stored" for all 9 stored records (`p04_read_a82.out`; AUD12 had 3 refused). The developer's fixture is genuine: my regeneration with the byte-verified a82cda5 export gives 0 differences in every non-volatile field for all 6 cases (`p10_a82_regen_cmp.out`); fixture SHA-256 `1a5305d0…330922` equals the pinned value. Mutants R01-R05 (section 3). However, every 0.6 record saved by 41491ee is now refused as "edited or stale" (AUD13-03). |
| AUD12-03 (P3) only p-rule statuses re-checked | **CLOSED** | `p06_tamper_status.out`: 11 kinds (lm, lm with unit leverage, one-way, factorial, ANCOVA, logistic, Poisson, NB2, quasi-Poisson, Gamma, t). (A) every builder assessment row × every other status (incl. an invalid one) plus an undeclared rule in the stored result: **144 / 144 refused**. (B) every item of a stored typed record × every other status and n / value / p / kind / package / fit edits, dropped and duplicated items: all refused; only `check`-text edits are accepted, which are declared metadata, and the returned record carries the fresh text. Reason edits never reach the returned record. AUD12 probe `p05_nb_tamper.out`: all four tampers refused. |
| AUD12-04 (P3) split unit-leverage message, plot warnings | **CLOSED** | `rerun12/p02_assess.out`: one "Check:" line, one native_warning item, no ggplot warnings; coefficients still equal statsmodels. |
| AUD12-05 (P3) B-01 completeness | **CLOSED, with a residual** | n is recorded on assessed items; packages from `pkg::` algorithms (car, stats with R version, lmtest, …); not-assessable rows have real reasons; residual normality / slope homogeneity are assumptions everywhere; alpha.2 ANCOVA reads its stored slopes table; one-way / factorial list residual normality as unavailable; a logistic result without separation / converged / EPP columns gives three `unavailable` items, not default statuses (`p07_aud1205.out`, `rerun12/p08_a2fix.out`). Residual (P3, trivial): the Mauchly items' algorithm is "Mauchly's test (car, via afex)" without `car::`, so `package` is None for sphericity (`assessment.py:233`). |
| AUD12-06 (P3) 6 surviving mutants | **CLOSED** | A07, A09, A13, A14, A15 and T02 re-run on the pin: all **KILLED** (`mutants13.out`). |
| AUD10-06 (P2, design question) effect-interval display / disposition | **OPEN (owner)** | Unchanged. |
| AUD10-07 (P3, design question) PI always offered | **PARTIAL (owner)** | Unchanged. |

**AUD12 regression re-runs** (AUD12 / AUD10 probes repointed, `audit13\rerun12\`): Type I / II / III vs car (`a10_p04_types.out`), PI / CI and C41 / C42 probabilities vs statsmodels (`a10_p05_probs.out`), eta² / omega² / ncF, separation, contrast signs, B-01 oracles (BP Koenker, Shapiro, Cook, VIF / GVIF, Levene, slopes F, Mauchly, Poisson / NB2 dispersion and zeros): unchanged and matching. PF021 rm.8 / rm.13 still match (rel 5.6e-16 / 9.8e-14, `a10_p02_hf_guards.out`).

**ATA-001..005 frozen inventories: UNCHANGED.** `rerun12/inv_pin13.json` vs AUD12's `inv_pin12.json`: 0 differences (status, messages, table names, columns, notes, every cell). ATA-006..008 (nlme, survey, GEE): `mixed.py`, `survey.py` and `ata_pilot.py` are not in the diff, and the new assessment code only reads results; `_emm_tables` now wraps every marginal-means table in `sx_shift(…)`, which adds 0 for non-RM kinds (ATA inventories identical).

**Counts (8 items):** CLOSED 3 (AUD12-03, -04, -06); CLOSED with a residual 1 (AUD12-05); CLOSED for the stated case with the correction introducing or leaving new findings 2 (AUD12-01 → AUD13-01/-02/-06; AUD12-02 → AUD13-03); OPEN (owner) 1 (AUD10-06); PARTIAL (owner) 1 (AUD10-07).

## 2. New findings

### AUD13-01 (P1, CONFIRMED): the GG / HF / Mauchly output is silently dropped for data in small units; the ANOVA table still says "Greenhouse-Geisser", and the regression removes the only warning
**Requirement:** A annex C09 ("display uncorrected, GG (primary default) and HF where defined, epsilon/df, Mauchly"; "two levels no sphericity correction needed"), W1.02 ("GG for relevant repeated effects"), B-01 (no false assumption statement; native warnings shown).

**Where:**
- `src/statexplore/analysis/builders.py:546-547`, `sx_quiet_ssp`: muffles **every** warning matching "error SSP matrix", for the within fit (`:550`) and for `summary(sx_fitW)` (`:574`).
- car's `linearHypothesis.mlm` marks a term singular when an eigenvalue of its error SSP is below the **absolute** `sqrt(.Machine$double.eps)` = 1.49e-8; `summary.Anova.mlm` then sets GG, HF and Mauchly to NA and warns "one or more error SSP matrix: corresponding non-sphericity tests and corrections not available"; afex keeps the uncorrected df and p (`car_src*.R`).
- `typed_adapters.py:191` and `assessment.py:237-243`: a within term without a sphericity row is typed "none (between-subject term, or a within factor with two levels: sphericity holds trivially)" and "Sphericity: not_applicable — a within factor with two levels has a single contrast".

The developer disclosed this as "error SD around 1e-5 at unit scale". The threshold is absolute, so it is reached by **ordinary data recorded in small units**: for n = 12 and one 3-level factor, any within error SD below about 3.7e-5 in the data's own units (mol/L, proportions of a small quantity, values stored in thousands, …), whatever the signal-to-noise ratio.

**Observed** (`p02_small_units.py` / `.out`). One dataset (n = 12, 3 levels, non-spherical), scaled by 1, 1e-3, 1e-4 and 1e-5. F, p and epsilon do not depend on the scale; the oracle gives F 3.894187301, p_unc 0.0357, GG 0.574, **p_GG 0.0665**, HF 0.598, p_HF 0.0643, Mauchly p 0.0012.

| Build | Scale 1, 1e-3, 1e-4 | Scale 1e-5 |
|---|---|---|
| pin 577908e | OK; df 1.149 / 12.63, p 0.0665 (GG); Sphericity and Within-subject tests tables present | **Status OK, no message**; df 2 / 22, **p 0.0357**, note "within-subject effects use the Greenhouse-Geisser correction"; no Sphericity / Within-subject tables; typed `correction: none (… two levels: sphericity holds trivially)`, `corrections: None`; B-01 "Sphericity: t" `not_applicable` |
| 41491ee | same as pin | Status **WARNING** "R warning: one or more error SSP matrix: corresponding non-sphericity tests and corrections not available" (+ a review_recommended native item); same uncorrected numbers |
| alpha.2 | same | Status **WARNING** with the same car message |

`p01_rm_oracle.out` shows the same for whole data × 1e-5 (p 0.0696 shown vs p_GG 0.0952) and × 1e-6, for a mixed design × 1e-5 (both A and g:A uncorrected), and for unit-scale data with error SD 3e-5 and 1e-5.

**Impact:** a p-value that is not GG-corrected is presented, under a note that says it is, as the primary result of a supported analysis. The decision changes at α = .05 in the example (0.036 vs 0.067). The typed record and B-01 then state a false mathematical fact (a 3-level factor "has two levels; sphericity holds trivially"). In 41491ee and alpha.2 the user was at least warned; the AUD12-01 correction removed that warning. QA policy P1: statistical failure (wrong p and correction claim) on a supported configuration, plus a regression.

**Suggested fix:**
1. Make car's absolute tolerance irrelevant. Fit on a rescaled outcome, `(y - ave(y, id)) / s` and `(y - mean(y)) / s` with s = sd of the participant-centred outcome (or of y). F, df, p, epsilon, Mauchly and eta² are invariant; multiply MSE by s² and EMM / SE / CI by s, then add the mean back. Alternatively, compute GG / HF / Mauchly from the SSPE yourself.
2. Never muffle the warning wholesale. Muffle it only for the `(Intercept)` stratum of the centred fit (check `sx_fitW$Anova$singular`). If a within term is still singular, refuse or warn, and never type it as "two levels / holds trivially".
3. Red tests: the same data at scale 1 and 1e-5 must give identical df_GG, p_GG, HF and Mauchly; and a within term with a singular SSPE must not be typed as `not_applicable`.

### AUD13-02 (P2, CONFIRMED): within-subject pairwise comparisons (and their adjusted p) are still computed from the grand-centred fit and are wrong under a huge between-participant spread
**Requirement:** W1.02 / C09-C10 (correct post-hoc on the actual model; no fake values); the AUD12-01 correction's own claim that "a huge between-participant spread cannot swamp a small within-subject error".

**Where:** `builders.py:591`, `_emm_tables("sx_fit", within + between, …)`. Within-level contrasts are estimated by emmeans from the multivariate model of the **grand-centred** outcome, so their SE is a difference of covariance entries of size (between SD)², which cancels catastrophically. Only the ANOVA table rows use the participant-centred fit.

**Observed** (`p11_rm_pairs.py` / `.out`; oracle: paired differences d per participant, SE = sd(d)/sqrt(n), df n − 1, Holm):

| Between SD / error SD | c0−c2 SE (app vs oracle) | c0−c2 p_adj (app vs oracle) |
|---|---|---|
| 5 / 0.1 (control) | 0.0371153 / 0.0371153 (6e-13) | 0.00306 / 0.00306 |
| 1e6 / 0.1 (the AUD12-01 test case) | 0.0370579 / 0.0371153 (rel 1.5e-3) | 0.00303 / 0.00306 |
| 1e7 / 0.1 | **0.0988 / 0.0371** | **0.289 / 0.00306** |

All of these are Status OK with no message. At 1e7 the ANOVA table (participant-centred, exact) reports a strong within effect, while the pairwise table silently shows no significant pair. The estimates are still right; the SE, t and p are not.

**Impact:** silent wrong inferential values (t, p, CI) on a supported configuration. The ratio needed is large (about 1e7 for a material error; 1e6 gives 0.15 %), which is why this is rated P2 rather than P1. The pattern was pre-existing on raw y, but the two-fit correction left this part of the output inconsistent with the corrected table.

**Fix:** compute the within-factor (and within × between) contrasts from `sx_fitW` (participant-centred, rescaled as in AUD13-01), and keep `sx_fit` only for the means. Test pairwise SE / p at a between SD of 1e7 against the paired-difference oracle.

### AUD13-03 (P2, CONFIRMED): every schema-0.6 typed record saved by 41491ee is refused as "edited or stale" by the pin
**Requirement:** W1.09 / B-08 backward compatibility. Same defect class as AUD12-02.

**Where:**
- `typed_result.py:22` (`TYPED_SCHEMA` still `0.6-provisional`) and `:390-392` (exact fact comparison).
- The assessment items' `n`, `package` and `kind` (AUD12-05) and the new hypothesis field `p_reported` (`typed_adapters.py:84`) are facts that 41491ee records do not have.

**Observed** (`p05_gen41.py` run with the 41491ee export → `E:\sx_tmp\aud13\old41.{sxp,json}`; read by the pin in `p05_read41.out`): **18 of 18** stored records (lm × 4, cor_pair × 2, anova_oneway, t_independent, logistic, glm_poisson, cor_matrix, ancova, factorial, NB2, quasi-Poisson, Mann-Whitney, Welch, paired t) give "stored typed record refused: stored typed record differs from its result (edited or stale record)". The differences are only `assessment[*].package` (missing), `assessment[*].n` None → 60, `kind` diagnostic → assumption, and `hypotheses[0].p_reported`. Because `Project.assessment` goes through the same resolve, these results also lose their B-01 assessment.

**Impact:** a false integrity accusation and the loss of the typed / assessment view for every typed result saved by the previous development build (6101600 … 41491ee). The impact is limited to Alpha.3 development projects, but it is exactly what the versioned reader exists for, and AUD12-02 was rated P2.

**Fix:** bump the schema (0.7) and give the earlier 0.6 layout a versioned projection (drop `package`, null the added `n`, map the kinds, drop `p_reported`). Add a genuine 41491ee fixture generated from a `git archive`, as was done for a82cda5.

### AUD13-04 (P2, CONFIRMED): McNemar with b = 0 and c > 0 has no typed record at all
**Requirement:** W1.03 / C25 ("matched OR = b/c where valid"; zero cells explicitly), W1.06 (zero cells, sign).

**Where:** the builder types the matched OR as status "ok" with estimate 0 when b = 0 (`categorical.py:333`). The adapter passes it on (`typed_adapters.py:898`), and `effects.typed_effect` raises "a ratio estimate must be > 0" (`effects.py:407-408`). `Project.add_result` swallows the `TypedResultError` (`project.py:84-87`), so the result is stored untyped.

**Observed** (`p08_w103.out`): b = 0, c = 5, n = 25 (both orders of the same data, i.e. also "first ↔ second" swapped from b = 5, c = 0) gives `TypedResultError('mcnemar: Matched odds ratio: a ratio estimate must be > 0 (got 0.0)')` on a Status OK result. The mirror case c = 0 is handled ("unavailable: c = 0 (infinite)"). The developer's test covers only c = 0.

**Impact:** a valid McNemar result (exact p 0.0625, RD −0.2) loses its typed record, effects and assessment purely because of the orientation of the two columns. Small paired samples hit this routinely.

**Fix:** decide the b = 0 convention (OR 0 typed as a boundary estimate, or not estimable with a reason), make the builder and adapter consistent, and add the b = 0 test.

### AUD13-05 (P2, CONFIRMED): the noninferiority record types its one-sided test as `alternative: "two.sided"`; the registry-derived side is discarded
**Requirement:** A annex §4.2 / C39 (direction stated; H0 d <= M or d >= M; one-sided bound); W1.03 typed configuration; report §8.2 ("the registry derives the C39 side from the stated beneficial direction").

**Where:** `registry.py:779-781` derives `alt` but uses it only to validate. `_w103_rest` takes `alt = opts.get("alternative", "two.sided")` (`typed_adapters.py:862`), and noninferiority has no `alternative` option, so `estimand.alternative` is "two.sided" (`:992`). Both directions also share the config ID `C39:noninferiority:cfg1`.

**Observed** (`p08_w103.out`). p and decision bound are correct against my own t formulas:
- higher_better, M = −0.4: p 0.0050004, lower bound −0.21593.
- lower_better, M = 0.4: p 0.038125, upper bound 0.37573.

However, both typed records say `estimand.alternative = 'two.sided'`. The side survives only as `hypotheses[ni].decision.side` = lower / upper.

**Impact:** the authoritative typed record (consumed by teaching, reporting and replay) misstates the hypothesis of a one-sided test. A report built from it would describe the NI test as two-sided. The developer's test checks only the config ID.

**Fix:** pass the configured side (`greater` / `less`) into the estimand, and decide whether the direction belongs in the config identity. Test both directions.

### AUD13-06 (P3, CONFIRMED): very-high-SNR genuine data are refused with the false statement "an error stratum has zero residual variance"
**Where:** `builders.py:559`, `sx_tol = 1e-10 * var(sx_yw) + floor`. `var(sx_yw)` contains the within-**effect** variance, so the guard fires whenever the error SD is below about 1e-5 × the within-effect spread, however far above the rounding floor the error is.

**Observed** (`p01_rm_oracle.out`): unit-scale effects (0, 1, 2.5), n = 12, error SD 3e-6, 1e-6 and 1e-7 → FAILED "Not estimable: … zero residual variance (every participant shows the same condition differences …)". The data are not exactly additive; the oracle F is about 1e11-1e14. The ulp floor (`:558`) already separates exact zeros at every tested magnitude, including 1e12.

**Fix:** base the relative term on the error-only scale (or drop it and rely on the floor, possibly with a larger constant), and add a test with error SD 1e-6 × the effect.

### AUD13-07 (P3, CONFIRMED): RM / mixed native warnings are duplicated and show centred values that are not the user's data
**Where:** both afex fits (`builders.py:549-550`) emit afex's data warnings. afex prints the excluded participants' rows from the fitted (centred) outcome.

**Observed** (`p03_rm_edges.out` vs `p03_rm_edges_prev.out`):
- One missing value. Pin: two messages, "… # 2  2 -1.861964 NA -4.02647" and "… 1.082253 NA -1.082253". 41491ee: one message with the raw values "28.61234 NA 26.44783".
- The "aggregating data using fun_aggregate = mean" warning is also shown twice.

Each duplicate also becomes a native_warning assessment item.

**Fix:** muffle afex's data warnings on the second fit and re-emit them once with the original values (or build the message yourself).

### AUD13-08 (P3, CONFIRMED): the round-3 W1.03 typed records type the builders' "Not estimable (code):" guards as `failed`, and their reason is lost
**Where:** `typed_result.py:147` matches only the literal "Not estimable:". The W1.03 builders write "Not estimable (code): …": sign all-zero (`rank.py:108`), KS / rank all values identical (`rank.py:179`, `:209`), Friedman all tied (`:277`), TOST / NI insufficient n or zero SE (`margin.py:100, 120, 132`), and two-proportion with no outcome variation (`categorical.py:149`).

**Observed** (`p08d_signzero.out`): sign one-sample and paired with every difference 0 give the result "Not estimable (no_nonzero_differences) …" but the typed `status 'failed'` with `unavailable_reason` "execution status failed". An RM exact zero is typed `nonestimable` with its reason.

**Fix:** match the `Not estimable (` form too, and add one typed status test per guard.

### AUD13-09 (P3, CONFIRMED): typed family size and members include untested pairs that the adjustment excluded
**Where:** `typed_adapters.py:856`, `_family(rows, …)` with `size = len(rows)`.

**Observed** (`p08c_family.out`):
- Cochran Q with pairwise exact McNemar, where e1 and e2 are identical. The table note says "Holm over the 2 tested pairs", and p_adj 0.03842 = Holm over 2. The typed family says `size 3`, with members including "e1 - e2", whose own reason says "(not in the family)". Holm over 3 would give 0.0576.
- Paired pairwise Wilcoxon with an all-zero pair: the same pattern.

**Impact:** a report or teaching text built from the record would state the wrong family size; recomputing from it gives a different decision. The values themselves are correct.

**Fix:** build the family from the tested rows; test both kinds.

### AUD13-10 (P3, CONFIRMED): B-01 for mixed models flags non-boundary variances, including the residual, as "random-effect variance at the boundary" when the singularity comes from a ±1 correlation
**Where:** `assessment.py:406-415`, the rule "… or the smallest variance of a singular fit". It is also applied to the `Residual` row. In addition, at `:363` a singular fit (diagnostics status "singular") makes Convergence `review_recommended` although the fit converged.

**Observed** (`p09_mixed_b01.out`): lme4 random intercept + slope with correlation −1 (singular).
- Case 1: the slope variance 0.232 (intercept 0.886, residual 0.856) is "serious_concern: at the boundary".
- Case 2: residual variance 0.00268 is reported as "Random-effect variance at the boundary: Residual: (residual)" serious.

The correlation item (−1, serious) and "Singular fit" are correct. GEE (50 clusters, AR1), the few-groups rule and nlme all behave as declared.

**Fix:** apply the "smallest variance" clause only to random-effect variances and only when no correlation is at ±1 (or use lme4's own relative theta check). Exclude the residual row. Separate "singular" from convergence.

### AUD13-11 (P2, COVERAGE GAP): test strength: 27 of 52 non-equivalent new mutants survive
QA_Policy_rev4: "a missing required test is a coverage blocker even when no confirmed defect exists".

Section 3 lists the survivors:
- the typed W1.03 semantics: one-sided sides, TOST / NI decisions, margin, NI side, family method, McNemar effect status, Dunn estimate orientation, KS ties, zero counts;
- the rule thresholds A21-A24;
- the B-01 mixed rules B02-B04, B08 and B09;
- the RM muffle (M09), floor (M05), between tolerance (M11) and ges recomputation (M03).

Where I checked the behaviour independently (section 4) it is correct, except where findings AUD13-01 to -10 apply. The tests would still not catch a regression there.

**Fix:** add oracle-based assertions for each survivor, e.g.:
- a one-sided sign CI against SciPy;
- the TOST / NI decision and bound at α .10;
- the NI side for both directions;
- each rule exactly at and on either side of its threshold;
- a GEE working correlation outside [−1, 1];
- a status / message assertion for a clean RM.

## 3. Mutants (`mutants13.py`, `mutants13.out`; 18 test files, `-x`)

**54 mutants: 25 KILLED, 29 SURVIVED.** Of the survivors, 2 are equivalent or near-equivalent:
- **W09** (registry direction swapped): the derived side is never used, which is AUD13-05 itself.
- **M06** (within relative tolerance set to 0): the floor alone separates exact zeros, which is the AUD13-06 fix direction.

That leaves **27 real survivors** (AUD13-11).

| Area | Killed | Surviving (no killing test) |
|---|---|---|
| AUD12-06 re-runs | A07, A09, A13, A14, A15, T02 (6 / 6) | none |
| Two-fit RM / mixed | M01 (no participant centring), M02 (within rows not replaced), M04 (subject stratum dropped from ges), M07 (mean not added back), M08 (sphericity from the grand fit), M10 (guard off) | M03 (ges not recomputed; afex's value agrees on the test data), M05 (ulp floor removed), M09 (**SSP warning not muffled**, so every RM would become WARNING; no test asserts the status or messages of a clean RM), M11 (between tolerance uses within variance) |
| 0.5 reader | R01-R05 (5 / 5) | none |
| Rule re-check / AUD12-05 | A25 (undeclared rule), A26 (missing rows), A27 (n), A28 (package) | A21 (Bonferroni rule trusts the stored status), A22 (leverage threshold 0.5), A23 (Cook limit 4), A24 (zeros z 2.576): no test sits at a rule boundary |
| B-01 mixed / GEE / survey | B01 (GEE 20), B05 (survey ddf 5), B06 (singular inverted), B07 (smallest rule off) | B02 (few groups 3), B03 (correlation boundary never), B04 (working-correlation rule off), B08 (failed fit assessed), B09 (non-converged fit only "review") |
| Round-3 typed W1.03 | W04 (RD / OR swapped), W05 (pairwise effect definition), W10 (unstated direction accepted) | W01 / W02 (sign CI and effect sides forced two-sided), W03 (McNemar effect status ignored), W06 (Dunn estimate sign reversed), W07 (TOST decision forced "equivalent"), W08 (NI side forced "lower"), W11 (KS ties flag dropped), W12 (Cochran family method), W13 (TOST CI level 0.95), W14 (NI margin dropped), W15 (sign zero count dropped); W09 equivalent (see above) |

The developer's round-3 tests check p-values and estimates against good oracles, but almost none of the typed **semantics**: sides, decisions, margins, family method, status of degenerate effects, the ties flag and the sign of the Dunn estimate. Their AUD12-03 tests flip statuses but never sit at a rule's threshold.

## 4. Independent statistics: round 3

**Typed W1.03 records** (`p08_w103.out`, `p08b_pw.out`, `p08c_family.out`, `p08d_signzero.out`):
- **Sign tests** (one-sample at mu = 2 with 5 zeros; paired a − x and x − a with 11 zeros; two-sided / greater at conf .90 / less at .99; all positive): p equals SciPy `binomtest` (<= 1e-15). Positive-sign probability k / nonzero is correct. Clopper-Pearson with one-sided limits (e.g. [0.3395, 1] at .90 greater; [0, 0.6622] at .99 less) equals SciPy exact `proportion_ci` to 1e-9. Zero counts, orientation and `estimand.alternative` are correct. One nonzero difference gives estimate 1 with CI [0.025, 1]. All zero → AUD13-08.
- **Exact binomial / one proportion** (two-sided, less, greater, p0 .5 / .2): p and CI (Clopper-Pearson; Wilson with one-sided limits) equal my own formulas to <= 1e-12; "defines no effect" is stated.
- **McNemar** (b/c = 9/3, 3/9, 5/0, 0/0, 7/2 with 5 incomplete pairs, both column orders): exact p = `binomtest(b, b+c)`; RD = (b − c)/n over complete pairs with the sign flipping on swap; OR = b/c (inverting on swap); c = 0 → OR nonestimable with reason; b = c = 0 → hypothesis nonestimable `no_informative_pairs`, RD 0, OR nonestimable; RD / OR intervals unavailable with the C25 reason. b = 0 → AUD13-04.
- **Cochran Q:** Q equals the direct formula; pairwise exact McNemar p and Holm over the tested pairs are correct; the untested pair is nonestimable. Family size → AUD13-09.
- **KS with ties:** auto / asymptotic give D 0.2 and p 0.9250856810, equal to the Kolmogorov limit `kstwobign.sf(sqrt(n1n2/N)·D)`, with a ties warning and `ties: True`; exact is refused with ties (C35).
- **Dunn with ties:** z equals my tie-corrected formula to 1e-16; estimate = mean-rank difference (group_1 − group_2).
- **Pairwise Wilcoxon:**
  - Independent: rank-biserial = 2U/(n1n2) − 1 for group_1; p equals SciPy for the declared convention (exact when untied, otherwise normal with tie-corrected variance and no continuity correction, labelled in `method` / `distribution`).
  - Paired: matched rank-biserial (W+ − W−)/(W+ + W−) over nonzero differences (later − earlier); p equals SciPy `wilcoxon` (exact / approx without correction as labelled). An all-zero pair is untested, nonestimable, with a reason.
- **TOST** (α .05 / .10): p_lower, p_upper and max equal my own t tails; the CI at 1 − 2α equals mean ± t_{1−α}·SE with level 0.9 / 0.8; the decision is correct.
- **NI:** values correct; side → AUD13-05.

**B-01 mixed / GEE / survey** (`p09_mixed_b01.out`): convergence, singular flag (lme4), nlme "no singularity flag", the number of groups (4 → review), GEE clusters (30 → review, 50 → no concern), AR1 alpha 0.681 within [−1, 1], cluster size descriptive, independence as design knowledge, and survey design df (developer test) behave as declared. A survey with one PSU per stratum is refused by the builder (no hidden adjustment). Boundary rule → AUD13-10.

## 5. Test runs
**Pin suite:**
- test_backward_compat, all test_alpha3_*, all test_w1_*, test_gui, test_mixed, test_survey (29 files): **653 passed, 6 skipped, 0 failed** (`suite13.out`).
- The 6 skips are the declared W1 contract skips.

**Mutants:** 54 run (`mutants13.out`): 25 KILLED and 29 SURVIVED. Two survivors are equivalent or near-equivalent (W09, M06), leaving 27 real survivors (AUD13-11).

## 6. Verdict
- AUD12-01 is closed for every case it named: genuine offsets and spreads run and match an independent multivariate oracle to <= 1e-9 for F, df, p, eta², Mauchly, GG, HF and EMMs, and exact zeros stay not estimable.
- AUD12-02 (0.5 reader), -03 (144 / 144 rule tampers refused), -04 and -06 are closed; AUD12-05 is closed apart from a trivial residual.
- ATA-001..005 are byte-identical, and ATA-006..008 are untouched.
- The round-3 typed W1.03 values (sign probability with one-sided Clopper-Pearson, McNemar paired RD / matched OR including c = 0, rank-biserials, Dunn, KS, TOST, NI) match independent formulas.

However:
- **AUD13-01 (P1):** the GG correction (and HF / Mauchly) is silently dropped for ordinary data in small units. The ANOVA note still claims GG, and the typed / B-01 records say "two levels: sphericity holds trivially". The AUD12-01 correction's blanket muffle removed the warning that 41491ee and alpha.2 gave. The developer's disclosed limitation is therefore **a silent drop of a required correction**, not a benign limitation.
- **P2:**
  - AUD13-02: within pairwise comparisons wrong under a huge between spread.
  - AUD13-03: every 41491ee 0.6 record refused as edited.
  - AUD13-04: McNemar b = 0 untyped.
  - AUD13-05: NI typed as two-sided.
- **P2 (coverage):** AUD13-11, 27 surviving mutants.
- **P3:** AUD13-06 … -10. AUD10-06 (P2, owner) and AUD10-07 (owner) remain open.

**Overall: NO-GO for `577908e`.** It is expected to become GO-with-owner-items once:
- AUD13-01 is fixed (scale-invariant fit or own epsilon, targeted muffle, no "trivially" claim for a singular SSPE);
- AUD13-02 to -05 and AUD13-11 are corrected with red / green tests;
- the P3 items are fixed;
- AUD10-06 is dispositioned.

**Limitations:**
- No frozen build, installer, GUI-interactive inspection or ATA candidate-source pilot was run; the GUI was exercised only through the existing offscreen tests.
- ATA-006..008 were not re-executed (no source change).
- The mutants ran against 18 named test files with `-x`, not the full suite.
- The developer's red logs were not re-executed; the red/green intent was checked through mutants and through the 41491ee / alpha.2 comparisons.
- There is no guarantee of zero remaining errors.
