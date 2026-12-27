# StatExplore v1.8.0: work plan, estimates and test schedule

27 December 2026. **Implementation authorized by the owner on the same day (OWN-180-11).** Design: approved handoff, decisions D1 to D8. Translation into this code base:
[SPEC_v1.8.0.md](SPEC_v1.8.0.md). All 69 checks with planned cases, reference and tolerance: [validation_plan_v1.8.0.csv](validation_plan_v1.8.0.csv).

## 1. Conditions before the start

1. Decided otherwise by the owner (OWN-180-11): the real Excel and timing checks of v1.7.1 stay open and run separately; the start does not wait for them.
2. Done: authorization to implement (OWN-180-11).
3. Done: the owner decided T1 to T5 on 27 December 2026 (OWN-180-06 to OWN-180-10).
4. No new significant defect of v1.7.1 is open. If one appears, it goes to the owner first.

## 2. Corrections carried into v1.8.0

Work package F. Approved by the owner on 27 December 2026 for v1.8.0, provided that no additional significant defect emerges. The published v1.7.1 files stay unchanged.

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

## 4. Work packages and estimates

Hours are elapsed working time of the development agents, not of people. They are judgment, based on two earlier rounds: v1.7.0 took about 33 hours from plan to qualified build with up to eight agents
in parallel; the final v1.7.1 qualification ran for 14.8 hours, one repeated round included. Every estimate includes the package's own tests, not the review.

| Package | Content | Depends on | Hours | Owner's computer |
|---|---|---|---:|---|
| References | missing reference values and inspection rules, by an agent that does not write the code | authorization; before the package they test | 4–6 in parallel | no |
| A | study table, ids, provenance, duplicate and dependency checks | authorization | 3–5 | no |
| B | effects, sparse-data decision, generic input, interval conversion | A | 2–4 | no |
| C | locked packages, common and random effects, Mantel-Haenszel, failure rules | A, B | 4–6 | no |
| D | subgroups, meta-regression, leave-one-out, Egger | C | 3–5 | no |
| E | page, plots, teaching, exports, projects, five R views | layout alongside A–D; joining after D | 8–12, of which 5–8 after D | short window tests |
| F | AUD171-001 (1–2), CR-1 (4–8, cause unknown), PRE items (6–12), test corrections (1) | authorization; independent of A–E | 6–12 in parallel | no |
| G | 44C display scaling (4–8), 44D accessibility (6–10), 44E installer and upgrade (4–7), 44F rollback and uninstall (2–3) | 44C and 44D on old pages at once, on the new page after E; 44E and 44F need a built program | 16–28, of which 6–12 after E | **yes**, section 5 |
| H | kits, runner, owner bundle (3); build and full qualification (13–15); install, upgrade, rollback and uninstall repeated on the frozen build (2–3); completion review and records (3–6) | A–G | 21–27 | **yes, idle** |
| Reviews | independent review and corrections after each package | each package | 4–7 in total on the longest path | no |

**Longest path: A, B, C, D, E, G, H with reviews: about 48 to 74 hours.** F and the references run beside it. A failed qualification that needs a new build adds about 15 hours. CR-1 has a limit of 8 hours; if the cause is still unknown, it goes back to the
owner as a documented limit instead of delaying the release without a decision.

## 5. Windows tests and the owner's computer

The development and the timing for v1.7.1 use the **same computer**. **No agent work, build or test runs during the timing blocks B1 to B5**, and none of the items below falls into them.

| Order | Item | Attended | Length | Remark |
|---|---|---|---|---|
| 1 | v1.7.1: real Excel, then B0 to B5 | yes | 0.3–0.6 h, then about 10–11 h in five windows | first; frozen program, separate evidence |
| 2 | Scripted scaling runs of the old pages | no | 1–2 h | after the last timing block |
| 3 | Real Windows scaling 100, 125, 150 %. The screen is 1920 × 1080, so 125 % gives exactly 1536 × 864 | yes | about 1 h | changes a Windows setting and restores it; sign-out may be needed |
| 4 | Keyboard and Narrator, new page and results | yes | about 1 h | Narrator is present |
| 5 | Install, upgrade, rollback, uninstall: once on a trial build, once on the frozen build | yes, for Windows prompts | about 1 h each | **in a separate Windows account with copies of projects.** The owner's own installation is touched only after a reviewed recovery plan and an explicit permission |
| 6 | Full qualification of the frozen build | start only | 13–15 h | idle computer, overnight |
| 7 | v1.8.0: real Excel and timing | yes | to be planned | with a new owner bundle, if authorized |

**Test environment today:** Windows 10 Education 22H2 (build 19045), one display. There is no Windows 11 computer and no clean computer in the inventory. **Clean-computer coverage stays unresolved scope**: a separate account does not replace it, and it is never reported as a pass.

## 6. Independent validation

- **Order:** references are written before the code, by an agent that does not write the code. Of the 69 checks, 46 have a usable reference or need none; **23 need one or need agreed inspection rules first**, marked "to be written before the code".
- **Two sources for every number:** the program is compared with the handoff values and separate Python calculations. Generated R code tests replay only, because it uses the same engine.
- **Fixed now:** 1e-10 absolute for direct algebra; 1e-6 × max(1, |reference|) for fitted values; exact for memberships, k, N, df, labels and refusals; small tails compared on the log scale. Engine: threshold 1e-10, 2,000 iterations. τ² is zero when the
  restricted likelihood is highest at zero. Non-convergence or an engine error withholds the result. Any engine warning withholds the result, except a fixed list of `rma.mh` messages about single studies without a finite estimate; those appear as study notes. No tolerance is widened later.
- **Performance** at 10, 100, 1,000 and 10,000 studies: limits for time and memory are agreed before the run (fits up to 1,000; at 10,000 import, check, table, plots and the refusal of the fit, OWN-180-07). The existing tests with a million rows stay.
- **Fable reviews**, by a reviewer who did not write the work, after each package, after corrections and on the frozen build. End state: no open P0 to P2, no unapproved P3, every failed attempt kept, no pass taken over from another build. Publication needs its own authorization.

## 7. Review of these documents

An independent agent that had not written them compared the documents with the approved handoff, the raw logs and its own calculation of the Mantel-Haenszel case on 27 December 2026. First verdict: HOLD, with 2 findings P2, 10 P3 and 5 P4, and no P1.
The most important: the first rule for engine warnings would have blocked ordinary Mantel-Haenszel analyses. All 17 findings were applied. The corrected text did not go through a second review. The reviewer did not run R and did not judge the hour estimates.
