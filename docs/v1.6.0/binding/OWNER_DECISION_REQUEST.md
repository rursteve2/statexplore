# StatExplore v1.6.0 — owner decisions needed before implementation

Eight decisions. I have made every other method choice myself and recorded it in `CONTRACTS.md`. There is **no
blocker**: implementation can start under the recommended options while you decide, and each decision only affects the
routes named in it.

Route details are in `ROUTE_ROSTER.csv` and package details in `PACKAGES.md`.

---

**D1. Add one R package to the app: GLMMadaptive 0.9-9.**
- **What it is for:** the "integrated likelihood" (adaptive Gauss–Hermite) fits for count and Gamma mixed models: negative
  binomial (NB2), Gamma, and Poisson with more than one random effect. It is also used for population-averaged
  (marginalized) predictions.
- **Why a package:** the package already bundled (lme4) can do this only for a single random intercept with binary or
  Poisson outcomes.
- **Package facts:**
  - pure R, with no compiled code;
  - licence GPL-3 or later;
  - **no new dependencies** (it uses only packages we already ship);
  - verified to load cleanly with our R 4.6.2 library.
- **What else changes:** we would add a separate pinned library and a versioned extension of the ATA runtime rule. The
  historical lock and `worker.R` are untouched.
- **Options:**
  - (A) add it;
  - (B) don't add it. NB2, Gamma and vector-random-effect Poisson would then be offered with the Laplace approximation
    only, and the integrated-likelihood configurations would be refused. That is a scope reduction of a CORE row (L04).
- **Recommendation: A.**

**D2. Do NOT add glmmTMB.**
- **Why not:**
  - it is AGPL-3 licensed, unlike every other bundled package;
  - it adds a new compiled dependency (RTMB);
  - the current Windows binary was built for a newer version of TMB, one of our *baseline* packages (1.9.27 vs our
    1.9.25), and warns on every load.
- **What fixing it would take:** either upgrading a baseline package or compiling from source, each a runtime change with
  its own requalification.
- **What we would use instead:** lme4 plus GLMMadaptive (D1) cover the same routes. glmmTMB would be used only as an
  independent reference in testing, never shipped.
- **Options:** (A) don't add it; (B) add it with the TMB upgrade and full runtime requalification.
- **Recommendation: A.**

**D3. Omega hierarchical without a confirmatory model (no lavaan in the app).**
- **What is planned:**
  - Omega hierarchical from Schmid–Leiman (≥ 3 group factors) and from exploratory bifactor rotation, both clearly
    labelled.
  - A *confirmatory* bifactor model would need lavaan, which is CFA/SEM software (CFA/SEM is planned for v1.8). That
    configuration would be refused with an explanation.
  - Omega total, ordinal alpha/omega and the Green–Yang observed-score coefficient need no lavaan.
- **Options:**
  - (A) the plan above (lavaan used only as a test reference);
  - (B) add lavaan 0.7-4 (two small compiled dependencies) for confirmatory bifactor ω_h now.
- **Recommendation: A.**

**D4. Survey-design multiple imputation (I08): feasibility route or keep refused.**
- **What the handoff asks:** handoff 06 asks for your disposition.
- **What the feasibility route is:** survey-weighted regression on multiply-imputed data. The strata, PSU and weights are
  added as imputation predictors, and the results are pooled with design-based variances. This is common practice but
  not guaranteed valid for every design.
- **Options:**
  - (A) offer it as a labelled "feasibility" route, released only if a predeclared calibration on informative synthetic
    designs passes (bias and coverage); otherwise it stays refused;
  - (B) keep it refused in v1.6.0 (`mi.route.r14.refused`, unchanged).
- **Recommendation: A.**

**D5. Pre-approve refusal if a VERIFY route fails its predeclared calibration.**
- **Which routes:** several VERIFY routes are statistically defensible but have no closed-form oracle, so they are planned
  as "implement if the predeclared simulation calibration passes":
  - pooled reliability, ICC and variance components after MI (I05);
  - pooled factor-loading inference after MI (I06);
  - random-slope 1-1-1 mediation (M01);
  - omega hierarchical (R03);
  - nlme nonlinear growth, limited to asymptotic and logistic forms (L08);
  - unbalanced variance-component ICC (A06);
  - NB2, ordinal and GEE power (P02);
  - AMD validation of GLMM, CLMM and MMRM (V02);
  - MMRM and GEE pooling (I04).
- **What I ask:** permission to ship any route on this list whose calibration fails as a **typed refusal**, with the
  failed evidence attached. Each such refusal would be listed in the final record.
- **Why:** refusing a named method needs your decision. Without pre-approval, every failed calibration would stop work
  and wait for you.
- **Recommendation: approve.**

**D6. Educational "Your analysis in R" code: 4 routes stay NOT_AVAILABLE.**
- **What changes:** of the 11 code routes unavailable in v1.5.1, I plan to add 7: mblogit, mixed comparison, model
  comparison, approach comparison, count screening, EDA plot and teaching plot.
- **Which stay unavailable, and why:**
  - AMD validation: it reruns the whole search pipeline;
  - Statistical Screening: it fits many models by design;
  - the internal stability summary;
  - the R Console: the user's own code.
- These keep their visible reasons and point to the per-model code.
- **Recommendation: approve.**

**D7. Multilevel imputation of ordinal or nominal variables with more than 2 categories.**
- **The gap:** mice's built-in two-level methods cover continuous and binary variables only. Multi-category two-level
  imputation needs jomo (GPL-2, one compiled library, no new dependencies).
- **Options:**
  - (A) refuse this configuration in v1.6.0 (`i03.multilevel_categorical`). The alternative offered is single-level
    imputation with cluster indicators where valid, or binary recoding chosen by the user;
  - (B) add jomo and validate it in PF122.
- **Recommendation: A.** It is the smaller validation burden with only 2–3 parallel workstreams.

**D8. Performance session plan.**
- **Why it is long:** the mandatory matched run of four versions (v1.4.0, v1.5.0, v1.5.1, v1.6.0) with 2 warm-ups and 20
  repeats each takes about 5.6 hours of owner-attended idle time. The estimate comes from the v1.4.0 timing.
- **The proposal:**
  - run it in **3 attended blocks of about 2 hours**, plus 1–2 shorter blocks for the new v1.6 workloads;
  - every block contains whole randomized repetition sets;
  - thresholds are unchanged from the accepted v1.4.0 protocol: investigate more than 20 % slower or ≥ 1 s slower.
- **Options:**
  - (A) split into blocks;
  - (B) one continuous session;
  - (C) reduce to 10 repeats. Not recommended: it is below the protocol minimum of 20.
- **Recommendation: A.**
