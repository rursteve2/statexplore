# MA-035 Scale (decision T2). Limits are PROPOSALS until agreed

Inputs: `generic.csv`, first 10 rows (10 studies); `FX180-scale_1000.csv`, first 100 rows, all rows; the 10,000-row table is not stored: `tools/ref180/make_inputs.py` writes it with its third argument, SHA-256 `163f61fe4aa9d535734a1b527ff83f3085b82efa4b5be4d6a5cde315850a9cce`. The 1,001-row table is its first 1,001 rows. Its first 1,000 rows equal `FX180-scale_1000.csv`.

**Fixed by decision T2:** fits up to 1,000 studies; 1,001 or more: fit refused with the reason, also for DerSimonian-Laird, common effect, Mantel-Haenszel, moderators and Egger, unless the owner decides otherwise for a method that needs no large matrix. Import, check, table and plots to 10,000. Leave-one-out asks above 100 studies.

## Proposed limits

Basis: one measurement series of the specification on the development computer (REML fit of 1,000 studies 2 to 3.5 s, +131 MB; 200 studies 0.05 s, +28 MB; leave-one-out of 200 studies 13 s). The proposed limits are about three to four times the measured values, plus start-up and drawing. Values marked * have no measurement behind them.

| Step | Studies | Time, median of 5 | Extra memory, all processes, peak |
|---|---:|---:|---:|
| REML fit, from Run to shown result, R already started | 10, 100 | 3 s * | 100 MB |
| same | 1,000 | 15 s | 400 MB |
| Leave-one-out | 100 | 25 s | 150 MB |
| same, after confirmation | 200 | 50 s | 150 MB |
| Import and check | 10,000 | 10 s * | 300 MB * |
| Refusal of the fit | 1,001 and 10,000 | 1 s *, no R process started | – |
| Forest plot, one page | 10,000 | 3 s * | 300 MB * |
| Funnel plot | 10,000 | 5 s * | 300 MB * |
| Export of all forest pages | 10,000 | 120 s *, with progress and Stop | 500 MB * |
| Stop, until the job has ended | any | 3 s * | back to within 50 MB of the start after 30 s * |
| Longest time without reaction of the window | any | 0.5 s * | – |

Rules for the run: idle computer, frozen build, mains power; one unmeasured warm-up, then 5 repetitions; report median, maximum and all raw values. A single value above 1.5 × the limit counts as a failure even if the median passes. Limits are agreed before the first run and not changed afterwards.

## Expected states

| # | Case | Expected |
|---|---|---|
| 1 | 1,000 studies, REML and common effect | values as `pools.json`, `FX180-scale_1000\|GEN\|none\|*` |
| 2 | 1,001 studies | refused: 1,000 is the limit; suggests selecting studies by a stated criterion. Table, funnel and forest rows stay |
| 3 | 1,001 rows of which 1 is excluded | fit runs: the limit counts studies in the model |
| 4 | Leave-one-out, 100 / 101 | starts / asks first and gives an estimate of the time. "No" starts nothing |
| 5 | 10,000 rows | table scrolls without loading all rows as widgets; every study can be reached; pages are numbered |
| 6 | 10,000 rows, one with SE 0 in row 9,999 | found by the check and reachable from the list of problems |
