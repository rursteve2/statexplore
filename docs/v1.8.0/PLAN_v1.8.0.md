# StatExplore v1.8.0: work plan and estimates. Draft

27 December 2026. **DRAFT FOR OWNER APPROVAL; implementation has not started and is not authorized (OWN-171-04).** Scope: [SPEC_v1.8.0.md](SPEC_v1.8.0.md).

## 1. Conditions before the start

1. The owner releases the hold after the v1.7.1 checks, or decides to start earlier.
2. The owner answers choices C1 to C12.
3. No new significant defect of v1.7.1 is open. If one appears, it goes to the owner first; the minor corrections below then no longer travel with v1.8.0 automatically.

## 2. Corrections carried into v1.8.0

Approved by the owner on 27 December 2026 for v1.8.0, provided that no additional significant defect emerges. The published v1.7.1 files stay unchanged.

| Id | Correction | Done when |
|---|---|---|
| AUD171-001 | The limit "refused from 2,000 SD" for a predictor mean depends on rounding exactly at the limit. **Confirmed on Windows** with the program code of the published v1.7.1 (section 3) | see section 3 |
| CR-1 | Chi-square up to 0.0005 too high when the group means of a predictor are far apart and regressions are equal. The cause is not known. The model log-likelihood is right, so the search starts at the saturated-model part of the statistic | cause documented; the measured cases of the completion review agree with the shifted model within 1e-6 relative; the notice for stored results is decided |
| PRE-R4-1 | A correct result is withheld with a predictor from about 1,300 SD and equal loadings and intercepts | fitted correctly up to the published limit, or the limit for this model family is lowered and stated |
| PRE-R4-2 | Nested comparison refused when units differ by a factor of about 100,000 to 1,000,000 | compared correctly, or the limit confirmed with the owner |
| PRE-R4-3 | A limit together with an equality between very different units is inaccurate (0.0003 SE at a ratio of 1,000,000) | within 1e-6, or refused by name |
| PRE-R3-5 | `l2 == 0.8` reported as not interpretable | same result as `0.8*a2`, or a message that says to write it this way |
| Tests | The diagram test expects exactly one crossed number; another version of the drawing library gives none. The short-folder test needs a Windows path | reference count kept for the pinned Windows renderer; elsewhere the actual count is reported, a maximum applies and all other checks still run; Windows-only test marked, with an equivalent unit test elsewhere |

NUM-3 and NUM-7 remain accepted open deviations; they are not passes and not part of this list. NUM-1 (robust indices withheld) stays as it is.

## 3. AUD171-001: result on Windows and proposed correction

Data: whole numbers with a sample SD of exactly 1 and a mean of exactly ±1,999, ±2,000 or ±2,001; seven sample sizes; one group, two groups, and full-information ML with missing rows (126 cases).
Run on Windows with the source at the records head and with the compiled code taken from the published `StatExplore.exe` (SHA-256 `87e5f199…`). Both give the same result:

| Mean | Published rule | n = 111, 571 | n = 183, 281, 409, 771, 1013 |
|---|---|---|---|
| ±1,999 | accepted | accepted | accepted |
| **±2,000** | **refused** | **accepted (wrong)** | refused |
| ±2,001 | refused | refused | refused |

The sign, the groups and missing rows make no difference. Windows and the reviewer's Linux run agree on every sample size they have in common.
**No wrong result was found.** For n = 111, 18 fits with the bundled R at a mean of 1,999, 2,000 and −2,000 (path models with 0 and 1 df; the three designs) agree with the same data centered at zero: estimates within
2e-7 standard errors, standard errors within 4e-8 relative, chi-square within 1e-11.

**The same cause at the other limits (new observation, same class, proposed P4).** Limits that are published as *included* sometimes refuse data exactly on them:
outcome mean 1,000,000 SD (refused for 5 of 7 sample sizes), SD 10,000,000 (1 of 7), SD 0.0001 (1 of 7). Values just inside are accepted and values just outside refused. The effect is an unneeded refusal, never a wrong fit.

**Proposed rule.** One comparison function for all limits, with a relative tolerance of 1e-9: a value within the tolerance of a limit counts as *on* the limit. Then the published wording decides:
a predictor mean on 2,000 is refused; an outcome mean on 1,000,000 and an SD on either end are accepted. The limits themselves stay unchanged, and the outcome limit stays separate.
The message for a refused predictor names the variable and the group, and says: subtract a constant, for example the overall mean, the same in every group.
**Tests:** the 126 cases and the 49 cases of the other limits; relative distances of ±1e-6 in data (must follow the published rule); ±1e-12 (counts as on the limit) on the comparison function directly, because data cannot be built that exactly; row order; both signs; a stored v1.7.1 project with a predictor on the limit still opens, with its result unchanged.
Reproduction: `tools/planning180/cutoff.py`, `siblings.py` and `fits.py`; `portable_run.py` runs them on the published program.

## 4. Platform obligations

The public text says these are "deferred to v1.8". They are budgeted separately because they do not depend on meta-analysis.

| Item | Work | Agent time | Owner time |
|---|---|---|---|
| Display scaling 100, 125, 150 % and 1536 × 864, all pages | scripted window checks per scale, corrections, screenshots | 4–8 h | about 1 h to look through the screenshots and use the program at one scale |
| Accessibility: keyboard only, focus order, names for a screen reader, contrast, text size | audit of every page, corrections | 6–10 h | about 1 h with Windows Narrator, if wanted |
| Installer: build and install, per user and for all users | the script exists and an installer was built with v1.7.1, but it was not published or tested | 2–4 h | 0.5 h (Windows permission prompts) |
| Upgrade and rollback: from 1.5.1, 1.6.3, 1.7.1; projects of a newer format | isolated profiles; project files compared before and after | 3–5 h | – |
| Uninstall: program files gone, user projects and settings kept | inventory before and after | 1–2 h | – |
| Clean computer | the owner deferred this earlier; it stays deferred and is not counted as a pass | – | – |

**Recommendation (C12):** display scaling and accessibility in v1.8.0, because the new page must meet them in any case; installer, upgrade, rollback and uninstall as a separate v1.8.1. The portable stays the only
download until then. The public wording "deferred to v1.8" would then be changed to name both releases; that needs the owner's approval.

## 5. Steps, dependencies and estimates

The hours are elapsed time of the development agents. Basis: v1.7.0 took about 33 hours from its plan to the qualified build with up to eight agents in parallel, for about
15,000 lines of program code; the present feature is expected to need about half of that. The final v1.7.1 qualification ran from 16:15 to 07:01 (14.8 hours), including one repeated round. The ranges are judgment, not measurement.

| Step | Content | Depends on | Elapsed |
|---|---|---|---|
| 1 | Pin and archive the packages, license notices; study table, validation, storage, engine contract | approval, C1–C11 | 3–5 h |
| 1 | Independent reference values, written before the application code | approval | 2–4 h |
| 1 | Carried corrections. AUD171-001 1–2 h; tests 1 h; PRE items 6–12 h; CR-1 4–8 h, open-ended because the cause is unknown | approval | 6–12 h, in parallel |
| 2 | A: effect sizes, row checks, independence. B: pooling, heterogeneity, sensitivity. C: page, plots, teaching, exports, R views | step 1 | 5–8 h |
| 3 | Independent review of each group, corrections | step 2 | 2–4 h |
| 4 | Integration, reports, project files, older projects | step 3 | 3 h |
| 5 | Display scaling and accessibility on all pages | step 4 for the new page | 4–10 h, partly in parallel |
| 6 | Acceptance kit, testing adapter, qualification runner, owner bundle | step 4 | 3 h |
| 7 | Build and full qualification; the computer must be idle | steps 5 and 6 | 13–15 h |
| 8 | Completion review, corrections, records | step 7 | 3–6 h |

**Longest path: about 35 to 50 hours**, with 4 to 6 agents. This leaves out the installer, upgrade, rollback and uninstall work; add 6 to 11 hours if C12 puts it into v1.8.0. A failed qualification that needs a new build adds about 15 hours. If CR-1 is not solved within its budget, it is reported to the owner and stays a documented limit; it does not delay the rest without a decision.
**Owner time:** choices C1–C12 about 30 minutes; screenshots and accessibility 1–2 hours; real Excel and timing for v1.8.0 to be planned later, after the results of v1.7.1.

## 6. Quality rules, unchanged

Independent reference values before the code; tolerances fixed before the first comparison and never widened; review by someone other than the author after each group, after corrections and at completion;
no open P0 to P2 and no unapproved P3 at the end; every failed attempt kept; no pass taken over from another build; publication only with a separate authorization.

## 7. Review of this draft

An independent agent that had not written the drafts reviewed the specification, this plan and the decision record on 27 December 2026. First verdict: HOLD, for text corrections only: 3 findings P2, 6 P3, 8 P4, no P1.
It recalculated R1 to R9 with its own script; all agreed except the last digits of two REML values in R5, which came from an imprecise minimizer. All 17 findings were applied. The corrected text was not sent
through a second review. The reviewer did not run metafor and did not judge the hour estimates.
