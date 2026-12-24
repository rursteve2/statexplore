# StatExplore v1.7.0 (with the internal v1.6.4 corrections) — decisions

Source of the owner instructions: the approved owner handoff of 2026-12-23 (`00_Owner_decisions.md`, private copy outside
the repository; recorded as OWN-170-01 … OWN-170-08 in `docs/v1.7.0/PLAN.md`) and two owner chat instructions of
2026-12-24 relayed by the integrator (OWN-170-09, OWN-170-10). The owner's wording is not stored in the repository except
where a short instruction is quoted as relayed (OWN-170-09 / -10; whether the quotes may stay is owner question OQ170-01); the lines below are the relayed content, not a transcript. Approval of a
decision authorizes the work it names only: implementation, verification and acceptance stay separate.
Integrator dispositions (INT-170-*) are recorded as PROPOSED until the owner ratifies them; open owner questions are
listed separately and are not decisions. `docs/v1.7.0/make_registers.py` reads the tables of this file (one row per id)
into `decision_register_v1.7.0.csv`; every v1.6.3 decision (and, through it, every earlier decision) is carried from
`docs/v1.6.3/decision_register_v1.6.3.csv` unchanged (column `v170_note` appended; v1.7.0 re-confirms nothing by itself).
There is no public v1.6.4: its corrections ship inside v1.7.0.

## Owner decisions (handoff 2026-12-23; owner chat 2026-12-24)

| OWN-170-01 | **Scope A–E:** CFA/SEM groups A–E including multigroup models, continuous and ordinal invariance, validity diagnostics and latent mediation. Latent moderation is DEFERRED: it is refused with an explanation, never fitted as a reduced model. |
| OWN-170-02 | **Interface:** guided builder + editable diagram + synchronized, validated syntax (one model definition). |
| OWN-170-03 | **Numbering:** v1.7.0 CFA/SEM, v1.8.0 meta-analysis, v1.9.0 survival / counts / diagnostic accuracy, v1.10.0 causal. Historical records untouched. |
| OWN-170-04 | **Deferrals:** items 44C–F stay deferred to the public v1.8 deadline; portable Windows qualification is mandatory now. |
| OWN-170-05 | **R packages:** bundle lavaan 0.7-4 (+ pbivnorm, quadprog; archived sources) and semTools (one pinned download) in the offline R library. |
| OWN-170-06 | **Reviews:** Fable reviews at the milestones (the v1.6.4 corrections and the final integrated candidate, repeated until zero open P0–P2); fresh-context independent agents review each group A–E. |
| OWN-170-07 | **Parallelism:** maximum (6–8 agents) until the owner asks to slow down (superseded in part by OWN-170-10: one test job at a time, at most two agents). |
| OWN-170-08 | **Matched timing:** target = the final v1.7.0 portable; optional block = v1.6.3 (replaces v1.6.1); required baselines v1.4.0, v1.5.0, v1.5.1. The owner runs it. |
| OWN-170-09 | **Release authorization (owner chat 2026-12-24):** "keep going, ping me when the RC is ready. However you should be independent in releasing - if you or fable thinks it's good to release, please do so". Explicit release authorization, CONDITIONAL on (a) the qualified frozen candidate (Q1 / Q2 and the gates on the same frozen bytes, nothing transferred) and (b) the Fable final review of that candidate with zero open P0–P2 and no unapproved P3. It replaces the PLAN.md "no tag / no release / no Latest change without separate explicit owner authorization" rule only when both conditions hold; owner checks that are not run stay PENDING or OWNER_DEFERRED in the records and are disclosed in the release notes, never reported as PASS. |
| OWN-170-10 | **Offline checks deferred; RAM (owner chat 2026-12-24):** "lets skip the offline checks for now, but continue with other tests - just look into using less of my ram if possible". The owner-run offline G4 checks (A1 rehearsal + A2 candidate round) are OWNER_DEFERRED (register F008; never a pass, never PENDING-as-run); every other test continues. Resource rule: at most one pytest / R job at a time on the machine, targeted runs, at most two agents. |

## Integrator dispositions (pending owner ratification)

| INT-170-01 | **DEV-170-01 optimizer pin:** every ML and MLR fit is pinned to `optim.method = "BFGS"`, `control = list(reltol = 1e-14)` because lavaan's default nlminb stops early on the C06 serial model (up to 3.2e-6 from the oracle; tightening nlminb gives non-convergence). Tolerance unchanged (1e-6). Disclosed: the probe that motivated the choice also printed the oracle differences (not blind). Review C confirmed every route converges under the pin with no new warnings; review C P2-1 (MLR not pinned) corrected at merge 20b42727. |
| INT-170-02 | **DEV-170-02 percentile bootstrap only:** bootstrap intervals are percentile only; no BCa (lavaan's bias-corrected type lacks the acceleration constant). `bca` / `bca.simple` are refused. |
| INT-170-03 | **DEV-170-03 oracle correction (resolves DEV-170-D01, review D P2-2):** the predeclared MLR variant was not lavaan's `yuan.bentler.mplus` statistic (lavaan 0.7-4 forces the unstructured h1 information for A1 / B1 and uses the observed h0 information); a new oracle variant `lavaan_yb_mplus` was derived from first principles with the information choices read from the source; old variants kept and labelled; regeneration append-only; the app's MLR options were not changed. App vs the corrected variant <= 1.6e-7 rel (1e-6). The comparison with the old predeclared variant stays a strict xfail as history. |
| INT-170-04 | **DEV-170-B02 WLSMV convention (review B P2-2):** the SE / test differences were genuine lavaan 0.7-4 conventions (DWLS objective 0.5 (N-1)/N F, observed-Hessian bread, N - G divisor); `information.bread = "observed"` is now pinned in the call and recorded in `lavaan_options`; new oracle variant `lavaan_wlsmv_observed_bread` (append-only). App vs the variant: SE / CI / indices <= 6.4e-6 abs (1e-5), chi-squares <= 2.4e-7 rel (1e-6). WLSMV robust SE / test statistics are not compared in kit S170 / ATA ("R-replay verified only" there). |
| INT-170-05 | **DEV-170-D01 / DEV-170-D02 closed:** D01 resolved by INT-170-03 (oracle corrected, not the app); D02 (3 of 154 nlminb estimates 1.06e-6 … 1.23e-6 from the oracle) resolved by the INT-170-01 pin (estimates within 1e-6; the strict xfail removed). Neither tolerance was widened. |
| INT-170-06 | **Ordinal default parameterization:** WLSMV ordered indicators default to the delta parameterization (theta available and tested for equivalence, B04); recorded per fit. |
| INT-170-07 | **Latent-means gate:** latent mean comparisons require at least scalar (ordered: intercept) invariance or partial scalar invariance with at least two anchor items per factor, converged and admissible; otherwise refused with the reason. Latent means are reported only for exogenous factors (review D P1-1). |
| INT-170-08 | **Ordinal / binary items default "not declared":** in the builder ordinal, binary and nominal items start as "not declared" and the foundation refuses them until the user chooses ordered or explicit continuous treatment (no silent recoding, spec A). |
| INT-170-09 | **FREEZE163-02 / FREEZE163-03 re-record:** both stay OPEN in the defect register (the v1.6.3 integrator disposition "accepted P3" stays as history, it was not an owner authorization) until the frozen v1.7.0 build's Q1 runs v163_kit / v164_runner / v170_kit from a root of at most 6 characters and a real stage interruption is cleaned, resumed and sealed on the bound runner (register F003 / F004); then they are re-recorded as CORRECTED with that evidence. |
| INT-170-10 | **No SEM timing workload:** PERF170-REV-1 = PERF163-REV-1 with the v1.7.0 target; no CFA/SEM workload is added to the matched timing (SEM performance is covered by the E03 stress tests: one million rows, repeated fits, cancellation). |
| INT-170-11 | **S170 E03 at 200,000 rows:** the acceptance-kit check S170.E03 runs 200,000 rows (portable time budget); the million-row run stays in `tests/test_v170_res_stress.py` (suite of record). |
| INT-170-12 | **KIT163 red-control successor edit (workstream rec7):** `tests/test_v163_kit_cases.py::test_KIT163_red_relative_and_partial_text_parsed` put AUD162-001 back with `re.compile(".*")`; since the v1.6.4 AUD163-001 fix reads the named group `offset` of the match, every X163 date / reshape step crashed (IndexError, 6 failing checks instead of the 2 expected). The put-back pattern is now `.*(?P<offset>)` (same fault, empty offset group); the expected failing set is unchanged ({relative_text_refused, origin_fixed}) and the test still passes on 45b4b87. No tolerance or expected set changed. |

## Open owner questions (not decisions)

| OWN-164-01 | **UTC offset hour range (AUD163-001):** keep the representable range 00–23 for offset hours, or narrow to real-world offsets -12:00 … +14:00? |
| OWN-164-02 | **Spring-gap wall times and AUD163-002 exposure:** refuse an aware wall time that does not exist in its zone (e.g. New York 2025-03-09 02:30) instead of reading Python's instant? Current behaviour (v1.6.3 and v1.7.0 alike) accepts it; a refusal limited to object storage would be inconsistent (native tz-aware storage, `pd.Timestamp` objects and save / reopen accept it), so a rule would have to cover every storage type. Also ratify the AUD163-002 exposure conclusion (API-only; P3 shipped exposure, or P2 if the API counts). |
| OQ170-01 | **R164-11 and the quoted chat instructions:** may the owner's chat sentence authorizing the v1.6.3 publication stay quoted in `docs/v1.7.0/v1.6.4/V163_LINEAGE.md` section 4, and the two 2026-12-24 chat instructions in OWN-170-09 / OWN-170-10 here (no identifier in any of them)? If not, they are replaced by paraphrases (append-only note). |
| OQ170-02 | **Synthetic worked example wording:** confirm the "invented statements" / "not a validated clinical measure" notices are wanted verbatim in exported narratives, diagrams and tables. |
| PERF170-C1 | **Timing target:** confirm the final v1.7.0 portable (hash filled at execution) as the target of the four-version matched comparison (OWN-170-08). |
| PERF170-C2 | **Optional block:** run the optional historical v1.6.3 block (separate, never G4) or not. |

Carried open from v1.6.3 (rows in the carried part of the register, not repeated here): OWN-TIME-01 (CSV missing tokens),
OWN-TIME-02 (naive wall times), OWN-TIME-03 (SPSS DATE variables). Their `v170_note` says they remain open.
