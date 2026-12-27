# States and wording used in these rules

Written before the code, from the approved handoff, the specification and decisions T1 to T5. Names are descriptions, not program identifiers: a test maps each to the identifier the program uses and checks that identifier exactly.

| State | Meaning |
|---|---|
| **refused** | No calculation starts and no engine process is started. The reason names the rule and the affected rows or values. |
| **paused** | As refused, but the user can resolve it: the message lists every allowed choice. No choice is preselected or applied silently. |
| **withheld** | One result (for example a test or an interval) is not given; the reason stands in its place. Everything else that is permitted is still given. |
| **excluded** | The study stays visible in the exclusion table with its reason; it is not counted in the final number of studies (k). |
| **note** | The result is given together with the stated text. |

These hold for every row of every rule file:

1. The imported cells are unchanged afterwards. Compare a digest of the source table before and after.
2. In a refused, paused or withheld state no earlier result is shown as current. An earlier result may stay visible only if it is marked as out of date.
3. A reason is a sentence for the user plus a stable identifier. Two different causes have two different identifiers.
4. Missing is never read as zero.
5. Counts are shown separately: reports, independent studies, excluded rows by reason, final k.

Numbers: `../reference/*.json`. Case names contain a vertical bar; inside tables it is written `\|`. Tolerances: validation plan. Inputs: `../inputs/`.
