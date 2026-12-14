# Kit case X151 (SX-ACC-1.5.1-1): native reference values and red / green evidence

The acceptance case X151 (`src/statexplore/acceptance/cases_v151.py`) pins a few native R values (constants
`NATIVE_T1`, `NATIVE_TOST`, `NATIVE_SIM11_CI80`). They were produced OUTSIDE the application, from the inputs below, by
plain R 4.6.2 with the pinned library (mice 3.20.0); `tests/test_v151_kit.py::test_KIT151_X151_native_pins_equal_the_oracle_record`
checks that the constants equal the JSON output recorded here digit for digit. All other X151 expectations are computed
in the case from independent closed forms (exact fractions, hand-written counts) or come from the embedded V15-PF02
reference (native `norm::em.norm` + Little d2, v1.5.0 fixture, SHA-256 verified at use).

## 1. Inputs (`inputs.json`)

Written by this Python snippet (the documented SIM11 random stream: PCG64(seed 7), first chunk, first row; the
one-sample t completions y = 1..9 plus the missing value completed as 4 and 6, U = var(y) / n):

```python
import json, numpy as np
g = np.random.Generator(np.random.PCG64(7))
xs, ys = g.normal(0, 1.0, (100, 12)), g.normal(0.2, 1.0, (100, 12))
y = [float(v) for v in range(1, 10)]
q = [ (sum(y)+4)/10, (sum(y)+6)/10 ]
u = [float(np.var(y+[4.], ddof=1)/10), float(np.var(y+[6.], ddof=1)/10)]
json.dump({"x": [repr(float(v)) for v in xs[0]], "y": [repr(float(v)) for v in ys[0]], "q": [repr(v) for v in q], "u": [repr(v) for v in u]}, open("inputs.json", "w"))
print("ok")
```

```json
{"x": ["0.0012301533574825742", "0.2987455375084699", "-0.2741378553622176", "-0.8905918387572742", "-0.45467078517172255", "-0.9916465549964624", "0.060143602597438485", "1.3402152455545335", "-0.49220651855132963", "-0.6204748998199404", "0.4898420501851982", "0.35688700816006075"], "y": ["-1.166524315128033", "0.4094290472683409", "-0.3305589921699142", "-0.1687890508614081", "-1.5415144478985787", "-0.6905443058032077", "0.17950607054288492", "1.0884531740936088", "1.1900265894080504", "0.11967352500408857", "0.01071164277103026", "-0.6306791870163397"], "q": ["4.9", "5.1"], "u": ["0.6766666666666667", "0.6766666666666666"]}
```

## 2. R script (`Rscript --vanilla oracle.R`)

```r
.libPaths("<repository>/r/library")   # the pinned R 4.6.2 library (mice 3.20.0)
inp <- jsonlite::fromJSON("inputs.json")
x <- as.numeric(inp$x); y <- as.numeric(inp$y); q <- as.numeric(inp$q); u <- as.numeric(inp$u)
out <- list()
ci <- t.test(y, x, var.equal = TRUE, conf.level = 0.8)$conf.int
out$sim11_ci80 <- as.numeric(ci)
ps <- mice::pool.scalar(q, u, n = 10, k = 1)
se <- sqrt(ps$t); st <- (ps$qbar - 3.3) / se
out$t1_qbar <- ps$qbar; out$t1_se <- se; out$t1_df <- ps$df
out$t1_p_greater <- pt(st, ps$df, lower.tail = FALSE)
out$t1_p_less <- pt(st, ps$df)
out$t1_p_two <- 2 * pt(abs(st), ps$df, lower.tail = FALSE)
out$t1_lower_greater <- ps$qbar - qt(0.95, ps$df) * se
out$t1_upper_less <- ps$qbar + qt(0.95, ps$df) * se
pm <- mice::pool.scalar(c(0.05, 0.07), c(0.01, 0.01), n = 7, k = 1)
sm <- sqrt(pm$t)
for (b in c(1, 0.1)) {
  pl <- pt((pm$qbar + b) / sm, pm$df, lower.tail = FALSE); pu <- pt((pm$qbar - b) / sm, pm$df)
  out[[paste0("tost_", b)]] <- c(pl, pu)
}
out$tost_df <- pm$df; out$tost_qbar <- pm$qbar; out$tost_se <- sm
cat(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE))
```

## 3. Output (verbatim)

```json
{"sim11_ci80":[-0.43111924384064082,0.37209501142502177],"t1_qbar":5,"t1_se":0.84063468086123272,"t1_df":7.089840019383618,"t1_p_greater":0.04116841347301356,"t1_p_less":0.95883158652698641,"t1_p_two":0.08233682694602712,"t1_lower_greater":3.4103825726850059,"t1_upper_less":6.5896174273149946,"tost_1":[0.00012431000130630327,0.00020945307236541996],"tost_0.1":[0.090972824599854896,0.35570395947732031],"tost_df":4.51339666784268,"tost_qbar":0.060000000000000005,"tost_se":0.10148891565092219}
```

- `sim11_ci80`: `t.test(y, x, var.equal = TRUE, conf.level = 0.8)$conf.int` of the first simulated SIM11 sample
  (n 12, delta 0.2, alpha 0.1 -> 1 - 2 alpha = 0.8).
- `t1_*`: `mice::pool.scalar(Q, U, n = 10, k = 1)` (complete-data df 9) and `pt` / `qt` for H0: mu = 3.3.
- `tost_1`, `tost_0.1`: one-sided p values (lower, upper) of the pooled TOST for margins +-1 and +-0.1 on
  `pool.scalar(c(0.05, 0.07), c(0.01, 0.01), n = 7, k = 1)` (complete-data df 6).

## 4. Red on v1.5.0 / green on the candidate

The case was run in-process (the `--acceptance` seam: `acceptance.Ctx` + `cases_v151.case_x151`) once on the released
v1.5.0 source (241076d; the case module copied next to it, nothing else changed) and once on the v1.5.1 integration
tree: **12 / 12 FAIL on 241076d, 12 / 12 PASS on the candidate** (raw logs in the integration scratch folder,
`integ/red_x151_on_241076d.txt` and `integ/green_x151.txt`, copied into the v1.5.1 evidence package). The red
reasons are the v1.5.0 defects themselves (e.g. MCAR refused / inaccurate after the shift, a set with a `row_id`
column cannot be built, a damaged archive advertised as replayable, recruitment 31 instead of 30 at 21 / 0.7, p text
`p = < 1e-300`). `tests/test_v151_kit_cases.py` adds red controls that put single defects back and fail exactly their
own check.
