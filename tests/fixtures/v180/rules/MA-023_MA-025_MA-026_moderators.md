# MA-023 (T4), MA-025, MA-026: moderators, eligibility, missing moderator values

References: `moderators.json`, `egger.json`. Ten independent studies per coefficient after the intercept; 2 groups need 10, 3 groups 20, 4 groups 30. The count is made on the rows that enter the model.

| # | Input | Action | Expected |
|---|---|---|---|
| 1 | `FX180-moderator_missing_1` | regression on the moderator | the table names X05 as left out: moderator missing. k = 11, 9 df, case "one moderator value missing" |
| 2 | same | pooled model without the moderator | k = 12, X05 included; equal to `generic\|GEN\|none\|REML`. Both k are visible |
| 3 | `FX180-moderator_missing_3` | regression | 9 studies remain: **withheld**, "9 of 10 needed" after leaving out X02, X05, X10. Table and plot stay |
| 4 | `FX180-moderator_constant_after` | regression | after leaving out X01 the moderator is constant: withheld, constant moderator |
| 5 | `FX180-moderator_missing_1`, value for X05 entered later | regression | former result out of date; new fit k = 12 |
| 6 | `FX180-two_groups_missing` | subgroup test | C04 and C13 left out, k = 14, 7 and 7. Case "two groups, two labels missing". A blank label is not a third group |
| 7 | `FX180-group_of_one` | subgroup test | withheld: Clinic has one study. Home: pooled estimate; Clinic: the single study |
| 8 | `FX180-group_of_one_after` | subgroup test | 13 rows; one Clinic label is missing, so one study is left there: withheld as in 7 |
| 9 | `FX180-three_groups` | subgroup test | F on 2 and 21 df, case "three groups"; another reference level changes the coefficients, not F, p, τ² |
| 10 | `FX180-three_groups_19` | subgroup test | withheld: 19 of 20 needed. The three subgroup estimates stay as description |
| 11 | restraints by setting | common effect chosen | subgroup estimates (`separate_fits`, CE), **no test**, reason: the test needs random effects (T4) |
| 12 | restraints by setting | random effects | case "restraints RR by setting"; F = t² |
| 13 | generic | two moderators requested | not offered |
| 14 | `Z17` (9 studies) | Egger, regression | both withheld; funnel plot stays |
| 15 | `FX180-smd_df`, `FX180-md12` as SMD, restraints as RR, OR, RD | Egger | withheld for the measure, also with 12 studies; funnel plot stays |
| 16 | `FX180-md12` as MD; generic declared as mean difference; its first 10 studies | Egger | given, `egger.json` |
| 17 | generic declared as log ratio or standardized difference | Egger | withheld |
| 18 | `Z18` | Egger | withheld: constant precision |
| 19 | any Egger result | wording | speaks of small-study effects; does not state publication bias; no corrected estimate |
