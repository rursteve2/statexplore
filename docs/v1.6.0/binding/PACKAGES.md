# R packages for v1.6.0 (binding)

Register: `PACKAGE_REGISTER.csv` (38 rows). Runtime: R 4.6.2 (unchanged).

Baseline:
- `r/packages.lock.json`: 144 entries. The 128 folders in `r/library` plus the R base/recommended packages.
- Approved 1.5.0 additions: 14 packages, mice 3.20.0 plus the flexplot dependencies. They are in `r/library` but not in
  the historical lock (`qa/ata_adapter/reference/runtime/Approved_R_Package_Additions_1.5.0.csv`).

I checked candidates on 2026-12-14 against CRAN `bin/windows/contrib/4.6`. I installed them **only** into the scratch
library `E:\sx_v160_work\bind\rlib_candidate`; `r/library` was not touched. Each was load-tested against the bundled
library under `--vanilla`. Binary ZIPs and their SHA-256 are in `E:\sx_v160_work\bind\dl\`.

## 1. Route families → packages (all bundled unless marked)

| Family | Production implementation | Packages |
|---|---|---|
| D01–D04 | Python twins + generated base R | base R |
| R01, R04, R05, R07, R08 | direct formulas; bootstrap via stored index matrices | stats (psych only for the inherited `alpha` key) |
| R02 | `stats::factanal` one-factor ML + direct ω | stats |
| R03 | `psych::omega` (SL) / `psych::fa` bifactor rotations | psych, GPArotation |
| R06 | `psych::polychoric/tetrachoric(correct=0)`, `psych::fa(minres)`, Green–Yang via `mvtnorm` | psych, mvtnorm |
| A01–A05, A07, A09 | direct formulas (no irr in production) | stats |
| A06, A08 | `lme4::lmer` REML + `bootMer` | lme4 |
| F01–F09 | `eigen`, `psych::fa`, `GPArotation`, `stats::promax`, direct PA/MAP/scores/Procrustes | psych, GPArotation, stats |
| L01–L03, L06, L07, L09, L11 | lme4, lmerTest (Satterthwaite), pbkrtest (KR, PBmodcomp), splines | lme4, lmerTest, pbkrtest, splines |
| L04 Laplace; L05 binary/Gamma Laplace | `lme4::glmer`, `glmer.nb` | lme4 |
| L04/L05 AGHQ (NB2, Gamma, vector-RE Poisson); L10 `marginal_coefs` | `GLMMadaptive::mixed_model` | **GLMMadaptive 0.9-9 (proposed addition, D1)** |
| L05 CLMM | `ordinal::clmm` | ordinal |
| L08 | `nlme` gls/lme (corCompSymm, corAR1, corCAR1, varIdent, nlme SSasymp/SSlogis), `mmrm` (cs/ar1/ar1h/csh/toep/us) | nlme, mmrm |
| L10, L12 | direct GH quadrature, `simulate()`, refits | lme4 |
| M01–M05 | lme4 / `nlme::lme` stacked + direct bootstrap/MC | lme4, nlme, MASS |
| P01–P06 | generated simulation scripts; `parallel` L'Ecuyer streams | lme4, lmerTest, ordinal, geepack, parallel (GLMMadaptive optional for NB2 AGHQ) |
| I01–I07 | mice incl. built-in `2l.norm`, `2l.lmer`, `2l.bin`, `2lonly.norm/pmm`; pooling in `mi/pooling.py` | mice, lme4 |
| I08 | survey + mitools (feasibility, D4) | survey, mitools |
| V01–V04 | existing discovery engine | as above |

## 2. Necessary production addition: GLMMadaptive 0.9-9 (D1)

| Property | Value |
|---|---|
| Purpose | L04/L05 AGHQ integrated-ML routes (NB2, Gamma, Poisson with vector random effects, offsets); `marginal_coefs` for L10 |
| Why not a direct formula | AGHQ for vector random effects with NB2/Gamma would be a new numerical engine written inside the generated R, with no native counterpart. lme4 offers AGHQ only for a scalar random intercept with binomial/Poisson. GLMMadaptive is the established CRAN implementation, and the independent oracle is our own numpy quadrature. |
| Licence | GPL (≥ 3), SPDX `GPL-3.0-or-later` |
| Redistribution | Bundled unmodified in `rlib/` and listed in THIRD-PARTY-NOTICES with the CRAN source link. It runs in the separate R process, so there is no linking with the MIT app code. |
| New transitive dependencies | **none**. It imports MASS, nlme and parallel (with R) and matrixStats 1.5.0 (already shipped as a 1.5.0 addition). |
| Compiled code | **none** (pure R) |
| Binary ZIP SHA-256 | `66438956e8c20496e9ea0cfd726e61979b8cf1a176cf9459fdadd20f2a4d38fe` |
| Load test | Loads with the bundled library under R 4.6.2 without warnings. NB2 with RI+offset (nAGQ = 15), Gamma.fam and NB2 RI+RS fit (verified 2026-12-14). |

## 3. Rejected or not proposed for production

**glmmTMB 1.1.15.2: not added (D2).** Reasons:
- Licence AGPL-3, unlike every other bundled package.
- New compiled dependency RTMB 3.0.
- The CRAN binary is built against TMB 1.9.27, but the bundled TMB is 1.9.25. On load it gives "package version
  mismatch … re-install glmmTMB from source or restore original 'TMB'" (verified). That warning would downgrade every
  result to WARNING.
- The fix requires either changing a **baseline** package version (TMB), which the ATA rule forbids as "an addition", or a
  source build with Rtools. Both are runtime changes with their own qualification.

lme4 plus GLMMadaptive cover the routes. glmmTMB stays **oracle-only**, with its own TMB 1.9.27 inside the oracle library.

**lavaan 0.7-4 (+ pbivnorm, quadprog DLLs): oracle-only (D3).** It is only needed for confirmatory bifactor ω_h. CFA/SEM
is v1.8 scope.

**jomo 2.7-6 (DLL), pan 2.0 (DLL), mitml 0.4-5 (+ haven DLL, hms): not proposed (D7 for jomo).** mice's built-in 2l methods
cover continuous and binary two-level imputation. Pooling stays in the verified `mi/pooling.py`.

**irr, irrCAC, polycor, statmod: oracle-only.** Production uses direct formulas. These packages provide the separate
native reference.

**simr, DescTools, DHARMa, miceadds, EFAtools: not needed.** Several bring 20–40 transitive dependencies, including
network packages (httr/curl/openssl, shiny).

## 4. Library plan (no change to `r/library`, `r/packages.lock.json` or `worker.R`)

**Development: separate pinned library.**
- The integrator creates `E:\sx_v160_work\rlib_v160`, outside every worktree, and installs only GLMMadaptive 0.9-9 from
  the archived binary ZIP (SHA-256 above), then load-tests it against the baseline library.
- The lock extension is a new file `r/packages_v160_additions.lock.json`:
  `{ "R": "R version 4.6.2 (2026-10-29 ucrt)", "packages": {"GLMMadaptive": "0.9-9"}, "sha256": {…} }`.
- `r/packages.lock.json` stays byte-identical. It is the ATA-pinned historical lock, `BASELINE_LOCK_PIN = 812edbf6…`.

**Runtime wiring, without touching `worker.R`.**
- `rbridge/locate.py` gains `r_library_extra()`, from `STATEXPLORE_R_LIB_EXTRA`. Default: `<repo>/r/library_v160` in
  source runs and `rlib` in frozen builds.
- `rbridge/worker.py:start` (L146) sets `R_LIBS=<extra>`.
- R puts `R_LIBS` on `.libPaths()` at startup even under `--vanilla`. `worker.R` then **prepends** `STATEXPLORE_R_LIB`.
  The result is the order `[baseline, extra, R]`: a baseline package can never be masked by the extra library.
- I verified this order with `Rscript --vanilla` on this machine (2026-12-14).
- The same env is passed to `package_manager.py` and console workers.
- Exported reproduction scripts that need GLMMadaptive declare it in their header (lessons V133-EXP-04: declare what the
  analysis loaded).

**Portable build.**
- `packaging/build.py` copies the extra library into `rlib/` next to the baseline packages. The frozen layout is then one
  library, as today.
- The regenerated bundle lock (`rlib/packages.lock.json`, build output only) lists 159 packages: 144 historical + 14
  approved 1.5.0 + 1.

**Oracle library.** `E:\sx_v160_work\rlib_oracle` has its own lock `oracle_lock.json`. It is never on the app's
`.libPaths()` and never bundled. Reference scripts put it first.

## 5. ATA impact (versioned extension; integrator/K)

Read from `qa/ata_adapter/controller/runtime.py`:
- The candidate rule verifies the runtime as **historical lock (`BASELINE_LOCK_PIN`) + approved additions list (pinned
  CSV) = pinned inventory**.
- The current rule is `RULE_CURRENT = CANDIDATE_INVENTORY_1.5.0`, with additions `ADDITIONS_PIN_150` (14 rows) and
  inventory `INVENTORY_PIN_150`, bound to the real 1.5.0 build.
- `expected_packages()` refuses an addition that names a baseline package. `inventory()` requires the on-disk package set
  to equal lock + additions exactly.

Adding GLMMadaptive therefore requires all of the following.
1. New `reference/runtime/Approved_R_Package_Additions_1.6.0.csv`: the 14 rows from 1.5.0 plus
   `GLMMadaptive,0.9-9,v1.6.0 S07/X04 (owner D1): AGHQ GLMM routes L04/L05/L10`.
2. A new `ADDITIONS_PIN_160` constant.
3. `CANDIDATE_160 = '1.6.0'`, `INVENTORY_160` built by `reference/runtime/build_inventory.py` from the **real** frozen
   build, `INVENTORY_PIN_160`, `INVENTORY_BOUND_160`, and `RULE_CANDIDATE_160` added to `RULES`/`CANDIDATE_RULES`.
   `rule_files()` gets a branch for it.
4. `RULE_CURRENT = RULE_CANDIDATE_160`.

**Consequences:**
- `BASELINE_LOCK_PIN` and every historical pin, inventory and rule stay unchanged, so old archives replay under their
  rules.
- The controller digest changes, so the adapter version is bumped, e.g. 0.11.0.
- Rerun `qa/ata_adapter/tests/test_v090.py`, `test_x16.py`, `test_x18.py`, `test_x144.py`, `test_v0100.py` and the
  1.5.x tests, plus a new test for the 1.6.0 rule:
  - the additions CSV equals its pin;
  - the inventory equals lock + additions;
  - adding a baseline package refuses;
  - an extra or missing file refuses.
- The `worker.R` SHA pin is unaffected, because worker.R does not change.
- If the owner rejects D1, no ATA runtime change is needed. The AGHQ routes for NB2, Gamma and vector-RE Poisson then
  become refusals, which is a scope reduction of L04 (CORE).
