# V15-PF09 — design-aware MI (longitudinal / mixed / survey): evaluated and refused (provisional id)

Status: PROPOSED (refusal fixture). Routes MI-R12, R13, R14, R20 are refused in v1.5.0 (statexplore.mi.routes.ROUTES).

Evaluation: valid pooled inference for mixed / longitudinal / survey analyses needs (a) a design-aware imputation
model (cluster / repeated-time structure, strata / PSU / weights preserved, new vs existing clusters, no imputation of
IDs, time keys or weights), (b) design-based complete-data variances and (c) a single complete-data df per estimand.
The v1.5.0 imputation engine (mi workstream) is single-level FCS (pmm / logreg / polr / polyreg), i.e. uncongenial to
clustered or survey analyses; the production mixed models use per-coefficient Satterthwaite / Kenward-Roger / nlme
containment df (no single nu_com); variance components have no Rubin rule; GEE (population-averaged) and GLMM / CLMM
(conditional) targets differ and are never relabelled. No verified contract exists, so pooling is refused rather than
offered with independent-FCS imputations. mice's 2l.* methods (2l.pan needs pan, not in the pinned library; 2l.lmer /
2l.bin exist) were not adopted: adopting them is an imputation-engine decision of the mi workstream plus a dedicated
verification contract (future).

Expected application behaviour (tests): production keys of the mixed / survey pages and anova_rm / anova_mixed are not
MI-poolable (`routes.mi_pool_allowed` false, refusal with `mi.route.r22.refused` for builder keys; route records R12–R14,
R20 carry `refused` status, capability ids `mi.route.r12.refused` …, reason and alternatives); the metric id
`mi.design.weights_clusters` gives the user-facing reason.
