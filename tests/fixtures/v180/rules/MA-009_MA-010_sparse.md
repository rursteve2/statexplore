# MA-009, MA-010 (T1), MA-048 (T3): sparse data

References: `effects.json`, `pools.json` (policy `none`, `half`), `mantel_haenszel.json`.

## Which choice exists for which study

T, C = events in the treatment and comparator arm.

| Study | RR, inverse variance | OR, inverse variance | RD, inverse variance | Mantel-Haenszel RR | Mantel-Haenszel OR |
|---|---|---|---|---|---|
| T = 0, C between 1 and nC − 1 | paused; 0.5 possible | paused; 0.5 possible | used as it is | used | used |
| C = 0, T between 1 and nT − 1 | paused; 0.5 possible | paused; 0.5 possible | used as it is | used | used |
| T = nT, C between 1 and nC − 1 | **used as it is, no correction** | paused; 0.5 possible | used as it is | used | used |
| T = 0, C = nC, or T = nT, C = 0 | paused; 0.5 possible | paused; 0.5 possible | paused (variance 0); excluded after confirmation, or 0.5 as sensitivity | used | used |
| T = 0, C = 0 | no contribution; no 0.5 | no contribution; no 0.5 | paused (variance 0); excluded after confirmation; no 0.5 | no contribution | no contribution |
| T = nT, C = nC | paused (variance 0); excluded after confirmation; no 0.5 | no contribution; no 0.5 | paused (variance 0); excluded after confirmation; no 0.5 | **left out and named (T1)**; result with it as labelled comparison | no contribution |

"No contribution" for RR and OR: the row stays in the table with its reason, and the user confirms the reduced k before an inverse-variance fit.

## Checks

| # | Input, action | Expected |
|---|---|---|
| 1 | `Z01`, RR or OR, inverse variance, no choice | paused; Ward-01 named; three choices: Mantel-Haenszel, 0.5 as sensitivity, exclude with a reason |
| 2 | choose 0.5 | only Ward-01 changes: 0.5/91 and 21.5/96. Values: `Z01\|RR\|half\|*`, `Z01\|OR\|half\|*`. Label contains "sensitivity"; next to it the result without the correction (`Z01\|RR\|none\|*`, k = 11) |
| 3 | after 2 | the raw cells still show 0, 90, 21, 95; the corrected cells stand only in the derived table; the export contains both |
| 4 | choose exclusion | `Z01\|RR\|none\|*`, k = 11 |
| 5 | choose Mantel-Haenszel | `Z01\|RR\|primary`, k = 12, original counts, no 0.5 anywhere |
| 6 | `Z01`, RD | not paused, k = 12, `Z01\|RD\|none\|*` |
| 7 | `Z02` and `Z03`, 0.5 requested for RR or OR | the choice is not offered for Ward-01; k = 11 |
| 8 | `Z02`, `Z03`, RD; `Z03`, RR inverse variance | paused; after confirmation k = 11 (`…\|none\|*`) with a note. For RD: leaving out studies with a difference of 0 can move the pooled difference away from 0 |
| 9 | `FX180-all_vs_none`, RD | paused; exclusion gives `…\|RD\|none\|*` (k = 11), 0.5 gives `…\|RD\|half\|*` (k = 12), labelled sensitivity |
| 10 | `FX180-all_event_arm` | RR runs with k = 12 without a question; OR pauses |
| 11 | `FX180-sparse_mixed` | the pause names exactly these rows: RR Unit-01, -02, -03, -04, -05; OR Unit-01 to -06; RD Unit-03, -04, -05. After 0.5: RR k = 8, OR k = 8, RD k = 8 |
| 12 | `Z03`, Mantel-Haenszel RR | primary RR 0.7298 with k = 11, Ward-01 left out: every patient of both arms had the event. Labelled comparison with it: 0.8046, k = 12. The comparison is never the headline result |
| 13 | `Z03`, Mantel-Haenszel OR | k = 11, no comparison (the study adds nothing) |
| 14 | `FX180-mh_no_comparator_events`, `-mh_no_treated_events` | RR and OR **withheld**: not estimable, reason names the arm without events. No 0, no infinity, no interval |
| 15 | `FX180-mh_or_only_refused` | RR given, OR withheld |
| 16 | `FX180-all_double_zero` | refused, k = 0 |
| 17 | `FX180-large_counts` | products of counts exceed 2^31: values must agree, no integer overflow |
| 18 | Inverse-variance weights or τ² next to a Mantel-Haenszel result | not shown |
| 19 | Order of the choices | changing the choice marks the former result out of date |

`SPEC` section 2 allows a fixed list of engine messages for Mantel-Haenszel. With the pinned engine exactly these two texts appeared, for single studies without a finite estimate, and only for cases listed above:
"Some 'yi' and/or 'vi' values equal to +-Inf. Recoded to NAs." and "Some yi/vi values are NA."
