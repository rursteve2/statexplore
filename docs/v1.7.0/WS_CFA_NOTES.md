# Workstream cfa (v170/cfa, group B) — notes

Branch `v170/cfa` from dev/v170 9d976a9d; worktree E:\sx7_cfa.

## 0. Predeclarations (written and committed BEFORE the first app-vs-oracle comparison)

### 0.1 WLSMV NACOV: reading of the lavaan 0.7-4 source
Source read: the installed lavaan 0.7-4 namespace (r/library_v170, the archived binary of OWN-170-05), functions
deparsed with `deparse(get(f, asNamespace("lavaan")))` — `lav_samp_from_data`, `muthen1984`, `lav_m84_a11`,
`lav_m84_a21`, `lav_m84_a22` (no output of any fit was looked at for this reading).
- `lav_samp_from_data` sets `m84_numeric_bread <- "observed"` (or `"identity"` under `mimic = "Mplus"`) and calls
  `muthen1984(..., numeric_bread = m84_numeric_bread)` per group.
- In `muthen1984`, `inner = crossprod(SC)` (SC = casewise scores of thresholds [, slopes, variances], correlations),
  `a11 = lav_m84_a11(inner2, ...)`, `a21 = lav_m84_a21(...)$a21`, `a22 = lav_m84_a22(...)`,
  `WLS.W = B_inv %*% inner %*% t(B_inv)` with `B_inv` the inverse of the block-triangular A.
- The `"observed"` numeric bread is used ONLY for variables of type "numeric": `lav_m84_a11` takes
  `lav_m84_a11_numeric(fit[[i]])` only when `ov_types[i] == "numeric"`, otherwise the `inner2` block (outer products);
  `lav_m84_a21` uses `lav_m84_pair_obs_deriv` only when one of the pair is numeric (`num_i || num_j`), otherwise
  `crossprod(sc_cor, dx_th)` (outer products); `lav_m84_a22` uses `sum(sc_cor^2)` unless an observed diagonal was set
  (numeric pairs only).
- `NACOV = WLS.W * nobs`; DWLS weights `WLS.V = diag(1 / diag(NACOV))`.
**Conclusion:** for all-ordinal indicators (B04) lavaan builds the A matrix from information-identity outer products
of the casewise scores = oracle variant **`outer`** (`b04_ordinal.json` `wlsmv_variants.outer`). The app is compared
with `outer` only; `hessian` is not used. A mismatch would be a deviation recorded in PLAN.md.

### 0.2 lavaan options passed explicitly (PLAN.md "Predeclared reference variants")
- ML: `estimator="ML"`, `likelihood="normal"`, `information="observed"`, `h1.information="structured"`,
  `observed.information="hessian"`, `se="standard"`, `test="standard"`, `meanstructure=TRUE`.
- MLR: as ML with `se="robust.huber.white"`, `test="yuan.bentler.mplus"` (oracle variant
  `h1_structured_A1_observed`; robust SE vs `se_robust_huber_white_observed_bread`).
- WLSMV: `estimator="WLSMV"` (lavaan: DWLS, `se="robust.sem"`, `test="scaled.shifted"`), `parameterization` explicit
  (`"delta"` default; `"theta"` on request), `meanstructure=TRUE`; compared with the `outer` variant.
- `meanstructure=TRUE` for every route (decided before comparing): the specification asks for means / intercepts to
  be reported, and the oracle's reference models carry saturated intercepts (npar 19 single group). lavaan 0.7-4's own
  defaults (checked with `lavInspect(fit, "options")`, no estimates looked at) are meanstructure FALSE for
  single-group complete-data ML and MLR, information expected (ML) / observed (MLR), test
  "standard" + "browne.residual.nt.model" (ML) — hence every option is pinned.
- Comparison targets: ML SE = oracle `se_observed`; CI = `ci95_observed`; MLR SE = `se_robust_huber_white_observed_bread`;
  MLR scaled chisq / CFI / TLI / RMSEA = `mlr.scaling_variants.h1_structured_A1_observed`; AIC/BIC = `*_all_params`.
