# Route definitions part A: D, R, A, F.  Row: (route_id, scope, configuration, estimand, impl, oracle, disposition, refusal_id, gui, ws, pf)
I, C, X = "IMPLEMENT", "IMPLEMENT_CONDITIONAL", "REFUSE_WITH_REASON"
G_DER = "Dataset Explorer > Derive variable dialog (gui/derive_dialogs.py) + new Lineage panel"
G_SCALE = "new Scale Development workspace (gui/pages/scale.py): Score definition tab"
G_LONG = "Mixed page Reshape/Inspector dialogs (gui/pages/mixed.py ReshapeDialog -> LongitudinalInspector)"
G_REL = "new Reliability & Agreement workspace (gui/pages/reliability.py): Reliability tab"
G_AGR = "new Reliability & Agreement workspace (gui/pages/reliability.py): Agreement tab"
G_FA = "new Factor Analysis workspace (gui/pages/factor.py)"
ROWS = []
def add(*r): ROWS.append(r)
# ---------------- D01
for rid, sc, conf, est, imp, orc, disp, ref in [
 ("D01.derive.rowwise.existing_ops", "CORE", "mean_items/sum_items/recode/log/sqrt/zscore/center/square/binarize (inherited DERIVE_OPS)", "row-wise value of the declared op on the declared sources; source columns unchanged", "core/derive.py compute + rbridge/codegen.py _derived_r (pandas/R twins)", "independent numpy row-wise recomputation; source/output SHA-256 digests", I, ""),
 ("D01.derive.lineage.dag", "CORE", "versioned derived-variable DAG node: source ids, op, params, source digest, output digest, row map, timestamp, deps, user confirmation", "exact provenance record of each derived variable", "core/derive.py DerivedSpec + new core/lineage.py; core/project.py versioned payload", "independent re-derivation from stored spec and digest comparison; schema round-trip", I, ""),
 ("D01.derive.lineage.stale_detect", "CORE", "source changed after derivation", "derived value marked STALE; past fits keep their bound values", "core/lineage.py stale check on source digest", "perturb source, assert stale flag and unchanged stored fit inputs", I, ""),
 ("D01.derive.refuse.cycle", "CORE", "derivation would create a cycle", "-", "core/lineage.py topological check", "adverse fixture with A->B->A", X, "d01.derive.cycle"),
 ("D01.derive.refuse.stale_refresh", "CORE", "silent refresh of a stale derived variable or past fit", "-", "core/lineage.py", "adverse: no automatic recompute; explicit re-derive required", X, "d01.derive.stale_source"),
 ("D01.derive.refuse.reserved_name", "CORE", "name collides with .imp/.id/.sx_imp/.sx_id/row_id/existing variable (incl. numeric-looking, Unicode-normalized)", "-", "core/derive.py validate_derived", "adverse names list incl. NFC/NFD variants", X, "d01.derive.reserved_name"),
 ("D01.derive.refuse.overwrite_source", "CORE", "derived output targets an imported (source) variable", "-", "core/derive.py validate_derived", "adverse", X, "d01.derive.overwrite_source"),
 ("D01.derive.refuse.free_formula", "CORE", "arbitrary R/Python expression", "-", "core/derive.py (closed op list only)", "adverse injection strings", X, "d01.derive.free_formula"),
 ("D01.derive.cancel", "CORE", "cancel during derivation / project save", "no partial variable or lineage node persisted", "core/dataset.py add_derived transaction", "cancel probe + project reopen digest", I, ""),
]: add(rid, sc, conf, est, imp, orc, disp, ref, G_DER, "A", "PF105")
# ---------------- D02
for rid, conf, est, imp, orc, disp, ref in [
 ("D02.score.sum.complete", "sum of items, respondent scored only when all items answered", "S_i = sum_j w_j x_ij (w=1), n answered = k", "new core/scoring.py + R twin sx_score()", "hand-scored rows (numpy) incl. denominators", I, ""),
 ("D02.score.mean.complete", "mean of items, all answered", "S_i = mean_j x_ij", "core/scoring.py", "hand-scored rows", I, ""),
 ("D02.score.mean.min_answered", "mean over answered items when answered >= declared count or proportion", "S_i = sum_{j answered} x_ij / a_i, a_i >= a_min; else NA with reason", "core/scoring.py", "hand-scored rows with boundary a_i = a_min and a_min-1", I, ""),
 ("D02.score.sum.prorated", "prorated sum = k * answered mean when answered >= min", "S_i = k/a_i * sum_{answered} x_ij", "core/scoring.py", "hand-scored rows", I, ""),
 ("D02.score.weighted.explicit", "explicit user weights per item (no inferred weights)", "S_i = sum_j w_j x_ij with declared w", "core/scoring.py", "hand-scored rows", I, ""),
 ("D02.reverse.numeric", "declared min/max: x' = min + max - x", "reversed item value", "core/scoring.py (new DERIVE op 'reverse')", "hand mapping incl. out-of-range rows", I, ""),
 ("D02.reverse.ordinal_map", "explicit ordered category mapping by category ID", "mapped category ID", "core/scoring.py + core/variables.py category_order", "hand mapping by typed IDs (numeric-looking labels)", I, ""),
 ("D02.subscale.multi", "several subscales in one versioned scale definition", "per-subscale scores", "core/scoring.py ScaleDefinition", "hand-scored", I, ""),
 ("D02.scale.versioning", "multiple versions of a scale definition kept", "immutable versioned definition; scores bound to version", "core/scoring.py + core/project.py", "round-trip + digest", I, ""),
 ("D02.audit.rowlevel", "row-level audit: answered count, denominator, invalid, structural, all-missing", "per-respondent audit table", "core/scoring.py audit()", "independent counts", I, ""),
 ("D02.refuse.duplicate_item", "same item listed twice", "-", "core/scoring.py validate", "adverse", X, "d02.score.duplicate_item"),
 ("D02.flag.out_of_range", "value outside declared valid range", "respondent not scored for that item; flagged (never clipped)", "core/scoring.py", "adverse rows", I, "d02.score.out_of_range"),
 ("D02.flag.zero_answered", "respondent with zero answered items", "score NA with reason (no division by zero)", "core/scoring.py", "adverse rows", I, "d02.score.zero_answered"),
 ("D02.flag.structural_item", "structural (not-applicable) item counted as missing", "structural cells excluded from denominator per declared rule", "core/scoring.py + core/missing.py masks", "adverse", I, "d02.score.structural_item"),
 ("D02.refuse.inferred_direction", "reverse direction inferred from correlations", "-", "core/scoring.py (only declared direction)", "adverse", X, "d02.score.inferred_direction"),
 ("D02.refuse.implicit_weights", "weights not explicitly declared", "-", "core/scoring.py", "adverse", X, "d02.score.weights_implicit"),
 ("D02.refuse.auto_impute", "automatic imputation or item deletion while scoring", "-", "core/scoring.py (alternative: I02 MI route)", "adverse", X, "d02.score.auto_impute"),
 ("D02.flag.zero_variance_item", "item with zero variance in the scored sample", "flag (warning) in audit; score still computed", "core/scoring.py", "adverse", I, "d02.score.zero_variance_item"),
]: add(rid, "CORE", conf, est, imp, orc, disp, ref, G_SCALE, "A", "PF105")
# ---------------- D03
for rid, conf, est, imp, orc, disp, ref in [
 ("D03.reshape.wide_to_long", "declared stems and explicit time map (inherited wide_to_long extended)", "long rows keyed (person, time) with value identity", "core/structure.py wide_to_long + ReshapeSpec time map", "round-trip key/time/value identity (independent pandas melt)", I, ""),
 ("D03.reshape.long_to_wide", "declared person key, time key, value columns; default no aggregation", "one row per person, one column per time", "new core/structure.py long_to_wide", "independent pivot; round-trip", I, ""),
 ("D03.reshape.long_to_wide.aggregate_explicit", "explicit aggregation policy (mean/first/last) recorded", "declared aggregate per duplicate cell", "core/structure.py long_to_wide(policy=...)", "hand aggregation", C, ""),
 ("D03.reshape.roundtrip", "wide->long->wide and long->wide->long for declared keys", "identity of keys, times, values, missing vs structurally absent", "core/structure.py", "byte/value identity checks", I, ""),
 ("D03.inspect.keys", "person/group keys; globally unique vs nested (reused local) IDs; composite key", "key classification report", "analysis/longitudinal_preflight.py PreflightReport extension", "independent groupby counts", I, ""),
 ("D03.inspect.schedule", "within-person time: duplicates, ties, irregular gaps, empty levels, singletons, missing visits vs structurally absent", "schedule report", "analysis/longitudinal_preflight.py", "independent counts on PF106 generator", I, ""),
 ("D03.inspect.crossed", "crossed grouping connectivity (disconnected components)", "number of connected components of the bipartite grouping graph", "new analysis/structure_checks.py", "independent union-find", I, ""),
 ("D03.time.coding", "explicit numeric / datetime (units, origin) / ordered visit; categorical vs continuous", "time variable with recorded units and origin", "core/structure.py TimeCoding", "hand-coded times", I, ""),
 ("D03.refuse.duplicate_cell", "duplicate (person,time) cells without aggregation policy", "-", "core/structure.py", "adverse", X, "d03.reshape.duplicate_cell"),
 ("D03.refuse.row_order_schedule", "schedule inferred from row order", "-", "core/structure.py", "adverse", X, "d03.time.row_order_inferred"),
 ("D03.refuse.ambiguous_nesting", "local person IDs reused across groups without declared nesting", "-", "analysis/longitudinal_preflight.py", "adverse", X, "d03.keys.ambiguous_nesting"),
 ("D03.refuse.equidistant_substitution", "irregular times replaced by occasion index silently", "-", "core/structure.py", "adverse", X, "d03.time.equidistant_substitution"),
]: add(rid, "CORE", conf, est, imp, orc, disp, ref, G_LONG, "A", "PF106")
# ---------------- D04
for rid, conf, est, imp, orc, disp, ref in [
 ("D04.center.grand.obs_weighted", "grand mean over eligible observations", "x - mean over rows", "core/derive.py center (+ declared sample)", "numpy", I, ""),
 ("D04.center.grand.person_weighted", "grand mean of person means (each person weight 1)", "x - mean_i(xbar_i)", "core/derive.py new op center_grand(weight='person')", "numpy", I, ""),
 ("D04.center.group_mean", "cluster mean over explicitly recorded eligible rows/time window", "xbar_i", "core/derive.py new op group_mean(group, window) + R twin", "numpy groupby", I, ""),
 ("D04.center.within", "within = x_it - xbar_i", "x_w", "core/derive.py new op center_within", "numpy", I, ""),
 ("D04.center.between_grand", "between = xbar_i - grand (declared weighting)", "x_b", "core/derive.py", "numpy", I, ""),
 ("D04.center.singleton_flag", "singleton clusters (x_w = 0 by construction)", "flag in lineage + model warning", "core/derive.py", "adverse", I, "d04.center.singleton"),
 ("D04.refuse.stale_sample", "centering sample differs from analysed sample (filtered subset) without re-derive", "-", "core/lineage.py sample digest", "adverse", X, "d04.center.stale_sample"),
 ("D04.refuse.mixed_ids", "group key with missing or mixed-type IDs", "-", "core/derive.py", "adverse", X, "d04.center.mixed_ids"),
]: add(rid, "CORE", conf, est, imp, orc, disp, ref, G_DER, "A", "PF049;PF106")
# ---------------- R family
def R(rid, sc, conf, est, imp, orc, disp, ref, pf, gui=G_REL):
    add(rid, sc, conf, est, imp, orc, disp, ref, gui, "B", pf)
R("R01.alpha.raw", "CORE", "listwise complete cases on all items; sample covariance (n-1; ratio invariant)", "alpha = k/(k-1)[1 - sum s_j^2 / s_X^2]", "direct formula in generated R (stats::cov) in new analysis/reliability.py", "numpy/mpmath direct; separate native psych::alpha script", I, "", "PF045;PF107")
R("R01.alpha.std", "CORE", "same sample; mean inter-item Pearson r", "alpha_std = k rbar / (1 + (k-1) rbar)", "direct formula (stats::cor)", "numpy direct; psych::alpha std.alpha", I, "", "PF045;PF107")
R("R01.alpha.item_stats", "CORE", "inter-item matrix, item means/SD, floor/ceiling counts, response distributions, item-rest n", "descriptive item table with denominators", "analysis/reliability.py", "numpy counts", I, "", "PF107")
R("R01.alpha.negative_retained", "CORE", "negative alpha", "reported as computed with explanation; never clipped", "analysis/reliability.py", "adverse fixture with negative covariance", I, "", "PF107")
R("R01.alpha.inherited_psych", "CORE", "inherited spec 'alpha' (psych::alpha, check.keys=FALSE)", "unchanged inherited output shape (ATA-frozen)", "analysis/builders.py _alpha (unchanged)", "inherited tests + PF045", I, "", "PF045")
R("R01.refuse.too_few_items", "CORE", "k < 2", "-", "analysis/reliability.py check", "adverse", X, "r01.alpha.too_few_items", "PF107")
R("R01.refuse.zero_total_variance", "CORE", "s_X^2 = 0", "-", "check", "adverse", X, "r01.alpha.zero_total_variance", "PF107")
R("R01.refuse.std_constant_item", "CORE", "constant item: standardized alpha undefined (raw alpha reported with warning)", "-", "check", "adverse", X, "r01.alpha.std.constant_item", "PF107")
R("R01.refuse.pairwise", "CORE", "pairwise-deletion covariance", "-", "check (alternative: listwise or MI route I02/I05)", "adverse", X, "r01.alpha.pairwise", "PF107")
R("R02.omega_total.congeneric.ml", "CORE", "one-factor ML on the item covariance matrix (stats::factanal on cor, loadings rescaled by item SD; ML is scale-invariant); denominator = observed total-score variance 1'S1", "omega_t = (sum lambda_j)^2 / 1'S1 (raw unit-weighted sum score)", "stats::factanal (deterministic multistart over starts, objective-selected) in analysis/reliability.py", "numpy/scipy independent ML of the one-factor model + direct formula; psych::omega/fa native cross-check of loadings", I, "", "PF045;PF108")
R("R02.omega_total.congeneric.ml.model_implied", "CORE", "as above, denominator = (sum lambda)^2 + sum psi", "omega_t(model) = (sum lambda)^2/((sum lambda)^2 + sum psi)", "same fit", "same oracle", I, "", "PF108")
R("R02.omega_total.standardized", "CORE", "standardized items (correlation scale)", "omega on standardized sum score", "same fit", "same oracle", I, "", "PF108")
R("R02.omega_total.weighted", "CORE", "explicit item weights w", "omega_w = (w'lambda)^2 / w'Sw", "same fit", "direct formula", I, "", "PF108")
R("R02.refuse.heywood", "CORE", "psi_j <= 0 or communality >= 1", "-", "admissibility check (no clipping)", "adverse Heywood DGP", X, "r02.omega.heywood", "PF108")
R("R02.refuse.nonconvergence", "CORE", "factanal non-convergence across all starts", "-", "check", "adverse", X, "r02.omega.nonconvergence", "PF108")
R("R02.refuse.underidentified", "CORE", "k < 3 items for a one-factor model", "-", "check", "adverse", X, "r02.omega.underidentified", "PF108")
R("R02.refuse.correlated_errors", "CORE", "congeneric model with correlated errors (CFA scope v1.8)", "-", "check (alternative: report fit diagnostics; CFA in v1.8)", "adverse", X, "r02.omega.correlated_errors", "PF108")
R("R02.refuse.ordinal_as_observed", "CORE", "omega on ordinal items treated as interval without explicit treatment", "-", "check (alternative R06 routes)", "adverse", X, "r02.omega.ordinal_unconfirmed", "PF108")
R("R03.omega_h.schmid_leiman.ml", "VERIFY", ">= 3 group factors; oblique EFA (ML, oblimin) -> second-order -> Schmid-Leiman", "omega_h = (sum g_j)^2 / 1'S1; omega_hs per group factor; ECV", "psych::omega(fm='ml', nfactors>=3, rotate='oblimin')", "independent numpy Schmid-Leiman from the same first-order solution + direct formula; GPArotation-independent check of phi", C, "", "PF108")
R("R03.omega_h.exploratory_bifactor", "VERIFY", "exploratory bifactor rotation (GPArotation::bifactorQ/bifactorT) on ML extraction, >= 3 group factors", "omega_h from bifactor general loadings", "psych::fa(rotate='bifactor'|'biquartimin') + direct formula", "direct formula from returned loadings; rotation criterion recomputed in numpy", C, "", "PF108")
R("R03.refuse.two_group_factors", "VERIFY", "Schmid-Leiman with 2 group factors (unidentified without equality constraint)", "-", "check", "adverse", X, "r03.omega_h.two_group_factors", "PF108")
R("R03.refuse.confirmatory_bifactor", "VERIFY", "confirmatory bifactor CFA (needs lavaan; CFA workspace v1.8)", "-", "check (see OWNER_DECISION_REQUEST D3)", "adverse", X, "r03.omega_h.cfa_bifactor", "PF108")
R("R03.refuse.arbitrary_efa", "VERIFY", "omega_h requested from an arbitrary unrotated / single-level EFA", "-", "check", "adverse", X, "r03.omega_h.unidentified", "PF108")
R("R03.refuse.inadmissible", "VERIFY", "Heywood / negative SL loadings / nonconvergent higher-order fit", "-", "check", "adverse", X, "r03.omega_h.inadmissible", "PF108")
R("R04.item_rest.corrected", "CORE", "Pearson r between item and sum of remaining items, same listwise sample", "r(x_j, X - x_j)", "analysis/reliability.py direct", "numpy", I, "", "PF045;PF107")
R("R04.if_deleted.alpha.same_sample", "CORE", "alpha recomputed without item j on the identical sample", "alpha_(-j)", "direct", "numpy", I, "", "PF045;PF107")
R("R04.if_deleted.omega.same_sample", "CORE", "omega_t refit without item j on identical sample", "omega_(-j)", "factanal per deletion", "numpy ML", I, "", "PF107")
R("R04.if_deleted.changed_n_flag", "CORE", "deletion sample would differ (item-specific missingness)", "explicitly labelled changed-N coefficient, never mixed with same-sample table", "analysis/reliability.py", "adverse fixture", I, "r04.if_deleted.changed_sample", "PF107")
R("R04.refuse.zero_variance", "CORE", "item or rest score with zero variance", "-", "check", "adverse", X, "r04.item_rest.zero_variance", "PF107")
for s, conf in [("user_defined", "user-defined item split"), ("odd_even", "odd/even by declared item order"), ("first_last", "first half / last half"), ("random_seeded", "one seeded random split, seed recorded")]:
    R(f"R05.split.{s}.spearman_brown", "CORE", conf + "; equal-length halves", "r_SB = 2r/(1+r), r = Pearson(half1, half2)", "direct", "numpy + psych::splitHalf single-split native check", I, "", "PF045;PF107")
R("R05.split.any.flanagan_rulon", "CORE", "any declared split incl. unequal halves", "Guttman/Flanagan-Rulon = 2[1 - (s1^2+s2^2)/s_X^2]", "direct", "numpy", I, "", "PF107")
R("R05.refuse.sb_unequal", "CORE", "Spearman-Brown on unequal-length halves", "-", "check (alternative Flanagan-Rulon)", "adverse", X, "r05.sb.unequal_halves", "PF107")
R("R05.refuse.max_split_search", "CORE", "choosing the highest split after search", "-", "check", "adverse", X, "r05.split.search_max", "PF107")
R("R05.refuse.undefined", "CORE", "r = -1 or zero-variance half", "-", "check", "adverse", X, "r05.sb.undefined", "PF107")
R("R06.ordinal_alpha.polychoric", "VERIFY", "ordinal items; two-step polychoric matrix (psych::polychoric correct=0); latent-response estimand", "alpha computed on the polychoric matrix (Zumbo et al. 2007); NOT observed-score reliability", "psych::polychoric(correct=0) + direct formula", "independent R script: thresholds qnorm(cum. proportions) + bivariate-normal ML per pair via mvtnorm::pmvnorm/optimize; polycor::polychor (oracle library)", C, "", "PF108;PF111")
R("R06.ordinal_alpha.tetrachoric", "VERIFY", "binary items; tetrachoric matrix", "alpha on tetrachoric matrix (latent)", "psych::tetrachoric(correct=0)", "same as above", C, "", "PF108;PF111")
R("R06.ordinal_omega.latent", "VERIFY", "one-factor MINRES/ULS on polychoric matrix", "omega_latent = (sum lambda)^2/((sum lambda)^2+sum psi) on latent-response scale", "psych::fa(fm='minres') on polychoric", "numpy ULS of the same matrix + direct formula", C, "", "PF108")
R("R06.categorical_omega.green_yang", "VERIFY", "observed sum-score reliability from the latent one-factor model and thresholds", "Green & Yang (2009) categorical omega via bivariate normal cell probabilities", "direct formula with mvtnorm::pmvnorm", "independent numpy/scipy bivariate normal + known-DGP check (large-n simulation of observed scores)", C, "", "PF108")
R("R06.refuse.sparse_cells", "VERIFY", "empty bivariate cells or unobserved category (no hidden continuity correction)", "-", "check", "adverse", X, "r06.polychoric.sparse_cell", "PF108;PF111")
R("R06.refuse.non_pd", "VERIFY", "polychoric matrix not positive definite (no smoothing)", "-", "check", "adverse", X, "r06.polychoric.non_pd", "PF108;PF111")
R("R06.refuse.latent_as_observed", "VERIFY", "latent coefficient labelled / used as observed-score reliability", "-", "check", "adverse", X, "r06.latent_as_observed", "PF108")
R("R07.kr20", "CORE", "explicit 0/1 scoring; sample variances (n-1) for items and total (KR-20 == raw alpha)", "KR20 = k/(k-1)[1 - sum s_j^2/s_X^2]", "direct", "numpy", I, "", "PF107")
R("R07.kr21", "CORE", "0/1 scoring; population moments as originally defined; labelled restrictive (equal difficulty)", "KR21 = k/(k-1)[1 - M(k-M)/(k sigma_X^2)]", "direct", "numpy", I, "", "PF107")
R("R07.unequal_difficulty_warning", "CORE", "item p-values differ", "warning attached to KR-21", "direct", "adverse", I, "r07.kr21.unequal_difficulty", "PF107")
R("R07.refuse.non_binary", "CORE", "items not explicitly scored 0/1", "-", "check", "adverse", X, "r07.kr.non_binary", "PF107")
R("R08.ci.alpha.feldt", "CORE", "analytic Feldt (1965) F interval; assumptions labelled", "CI: 1-(1-alpha)F_{1-a/2},  1-(1-alpha)F_{a/2} with df (n-1),(n-1)(k-1)", "direct (stats::qf)", "mpmath/scipy direct", I, "", "PF107")
R("R08.ci.alpha.bootstrap_bca", "CORE", "respondent bootstrap, B=2000 default, seeded fixed index matrix, BCa (jackknife acceleration)", "BCa interval for alpha", "direct resampling in generated R (index matrix stored)", "numpy recomputation on the same index matrix", I, "", "PF107")
R("R08.ci.omega.bootstrap_bca", "CORE", "respondent bootstrap of the full omega fit; invalid replicate rule predeclared", "BCa interval for omega_t", "factanal per replicate", "numpy on same index matrix; MC coverage calibration on known DGP", I, "", "PF108")
R("R08.ci.splithalf.bootstrap_bca", "CORE", "respondent bootstrap of declared split coefficient", "BCa interval", "direct", "numpy same indices", I, "", "PF107")
R("R08.ci.cluster_bootstrap", "CORE", "declared cluster variable: resample clusters", "cluster bootstrap BCa", "direct", "numpy same indices; MC calibration", C, "", "PF107")
R("R08.compare.same_sample.paired_bootstrap", "CORE", "two scale versions on identical respondents", "difference of coefficients with paired bootstrap CI", "direct", "numpy same indices", I, "", "PF107")
R("R08.refuse.changed_sample_comparison", "CORE", "comparison across different samples presented as paired", "-", "check (labelled descriptive only)", "adverse", X, "r08.compare.different_samples", "PF107")
R("R08.refuse.unstable_bootstrap", "CORE", "> 5 % invalid replicates (nonconvergent/Heywood/degenerate)", "-", "check; counts always reported", "adverse", X, "r08.ci.unstable_bootstrap", "PF107;PF108")
R("R08.refuse.generic_wald", "CORE", "unverified Wald interval for a coefficient", "-", "check", "adverse", X, "r08.ci.unverified_method", "PF107")
for s, conf in [("counts", "response counts per category with denominators"), ("floor_ceiling", "floor/ceiling counts and % with denominators"), ("sparse_category", "categories below configurable count"), ("distribution", "item distributions"), ("inter_item", "inter-item correlation matrix"), ("declared_reverse", "declared reverse items shown (never inferred)"), ("structural_missing", "structural vs ordinary missing per item")]:
    R(f"R09.screen.{s}", "CORE", conf, "descriptive item-screening statistic", "new analysis/item_screening.py", "numpy counts", I, "", "PF105;PF107", G_SCALE)
for s, conf, disp, ref in [("assistant.workflow", "item screening -> factor analysis -> reliability -> score definition, each step confirmed", I, ""), ("retention.user_confirmed", "item retention changes only on explicit confirmation; new scale version", I, ""), ("compare.same_sample", "versions compared on same respondents; different samples flagged", I, ""), ("cancel_history", "cancel keeps history and prior versions", I, ""), ("refuse.auto_removal", "automatic item removal", X, "r10.auto_removal"), ("refuse.unconfirmed_step", "advancing without confirmation", X, "r10.unconfirmed_step")]:
    R(f"R10.{s}", "CORE", conf, "-" if disp == X else "user-confirmed, versioned scale definition", "new gui/pages/scale.py + core/scoring.py", "GUI/kit check + digest", disp, ref, "PF105;PF112", G_SCALE)
# ---------------- A family
def A(rid, sc, conf, est, imp, orc, disp, ref, pf):
    add(rid, sc, conf, est, imp, orc, disp, ref, G_AGR, "C", pf)
A("A01.percent_agreement", "CORE", "2 raters, complete pairs", "p_o with denominator", "new analysis/agreement.py direct", "numpy contingency", I, "", "PF046;PF109")
A("A01.confusion_matrix", "CORE", "union of declared category IDs in explicit order", "cross-table with margins", "direct", "numpy", I, "", "PF109")
A("A01.cohen.unweighted", "CORE", "2 raters, nominal", "kappa = (p_o - p_e)/(1 - p_e); SE Fleiss-Cohen-Everitt (1969) non-null; Wald CI; z test with null SE", "direct", "numpy + irr::kappa2 / psych::cohen.kappa native (oracle lib)", I, "", "PF046;PF109")
for w in ["linear", "quadratic"]:
    A(f"A01.cohen.weighted.{w}", "CORE", f"ordinal with explicit order; {w} agreement weights", "weighted kappa_w = 1 - sum w_d p_o / sum w_d p_e (disagreement form); FCE variance", "direct", "numpy + irr::kappa2(weight='equal'/'squared')", I, "", "PF109")
A("A01.cohen.weighted.custom", "CORE", "validated custom agreement weights: symmetric, diag=1, in [0,1]", "weighted kappa", "direct", "numpy", I, "", "PF109")
A("A01.ci.subject_bootstrap", "CORE", "subject (pair) bootstrap, B=2000, percentile", "bootstrap CI for kappa", "direct", "numpy same indices", I, "", "PF109")
A("A01.refuse.degenerate_chance", "CORE", "p_e = 1", "-", "check", "adverse", X, "a01.kappa.degenerate_chance", "PF109")
A("A01.refuse.unordered_weights", "CORE", "weights on nominal categories", "-", "check", "adverse", X, "a01.kappa.weights_nominal", "PF109")
A("A01.refuse.custom_weights_invalid", "CORE", "custom weights violate constraints", "-", "check", "adverse", X, "a01.kappa.custom_weights_invalid", "PF109")
A("A01.missing_pairs_excluded", "CORE", "incomplete pairs (excluded and counted, never imputed)", "complete pairs only; excluded count shown", "check", "adverse", I, "a01.kappa.missing_pairs", "PF109")
A("A02.fleiss.fixed_count", "CORE", "every subject rated by the same number m>=2 of (possibly different) raters", "Fleiss kappa; SE Fleiss-Nee-Landis (1979) under H0 for test; CI by subject bootstrap", "direct", "numpy + irr::kappam.fleiss", I, "", "PF109")
A("A02.fleiss.category", "CORE", "category-specific Fleiss kappas", "kappa_c", "direct", "numpy", I, "", "PF109")
A("A02.light.mean_pairwise", "CORE", "fully crossed raters; mean of pairwise Cohen kappas; per-pair n shown", "Light kappa", "direct", "numpy + irr::kappam.light", I, "", "PF109")
A("A02.refuse.varying_raters", "CORE", "varying number of ratings per subject (alternative A03 Krippendorff/Gwet)", "-", "check", "adverse", X, "a02.fleiss.varying_raters", "PF109")
A("A02.refuse.light_not_crossed", "CORE", "raters not fully crossed", "-", "check", "adverse", X, "a02.light.not_crossed", "PF109")
A("A02.refuse.weighted_fleiss", "CORE", "weighted Fleiss kappa (alternative AC2 / Krippendorff ordinal)", "-", "check", "adverse", X, "a02.fleiss.weighted", "PF109")
for lev in ["nominal", "ordinal", "interval", "ratio"]:
    A(f"A03.kripp.{lev}", "VERIFY", f"{lev} distance; missing ratings via coincidence matrix (pairable values)", "Krippendorff alpha = 1 - D_o/D_e; CI subject bootstrap B=2000 percentile", "direct coincidence-matrix implementation", "numpy coincidence + irr::kripp.alpha (oracle lib) + Krippendorff (2011) worked examples", C, "", "PF109")
A("A03.gwet.ac1", "VERIFY", "nominal, multiple raters, missing allowed", "AC1; variance Gwet (2008) conditional on raters, t(n-1) CI", "direct", "numpy + irrCAC::gwet.ac1.raw (oracle lib)", C, "", "PF109")
for w in ["linear", "quadratic", "ordinal"]:
    A(f"A03.gwet.ac2.{w}", "VERIFY", f"ordered categories, {w} weights", "AC2 with Gwet chance convention", "direct", "numpy + irrCAC", C, "", "PF109")
A("A03.refuse.distance_unverified", "VERIFY", "circular/bipolar/custom distances", "-", "check", "adverse", X, "a03.kripp.distance_unverified", "PF109")
A("A03.refuse.single_value", "VERIFY", "all pairable values in one category (D_e = 0)", "-", "check", "adverse", X, "a03.undefined_expected", "PF109")
A("A03.refuse.ac2_nominal_weights", "VERIFY", "AC2 weights on nominal data", "-", "check", "adverse", X, "a03.gwet.weights_nominal", "PF109")
A("A04.kendall_w.no_ties", "CORE", "m raters rank n subjects, complete", "W = 12S/(m^2(n^3-n)); chi2 = m(n-1)W, df n-1", "direct", "numpy + irr::kendall", I, "", "PF109")
A("A04.kendall_w.tie_corrected", "CORE", "ties present", "W with tie correction sum(t^3-t)", "direct", "numpy + irr::kendall(correct=TRUE)", I, "", "PF109")
A("A04.agreement_matrix.pairwise", "CORE", "pairwise % agreement and kappa per rater pair with n", "matrix", "direct", "numpy", I, "", "PF109")
A("A04.refuse.incomplete_ranks", "CORE", "missing ranks", "-", "check", "adverse", X, "a04.kendall.incomplete", "PF109")
A("A04.refuse.all_tied", "CORE", "every rater ties all subjects", "-", "check", "adverse", X, "a04.kendall.all_tied", "PF109")
icc_formula = {("oneway_random", "agreement", "single"): "ICC(1)=(MSR-MSW)/(MSR+(k-1)MSW)", ("oneway_random", "agreement", "average"): "ICC(k)=(MSR-MSW)/MSR",
               ("twoway_random", "agreement", "single"): "ICC(A,1)=(MSR-MSE)/(MSR+(k-1)MSE+k(MSC-MSE)/n)", ("twoway_random", "agreement", "average"): "ICC(A,k)=(MSR-MSE)/(MSR+(MSC-MSE)/n)",
               ("twoway_random", "consistency", "single"): "ICC(C,1)=(MSR-MSE)/(MSR+(k-1)MSE)", ("twoway_random", "consistency", "average"): "ICC(C,k)=(MSR-MSE)/MSR"}
for (model, typ, unit), f in list(icc_formula.items()) + [(("twoway_mixed", t, u), icc_formula[("twoway_random", t, u)]) for t in ("agreement", "consistency") for u in ("single", "average")]:
    univ = "raters random (generalize to rater population)" if "random" in model else "raters fixed (these raters only)"
    A(f"A05.icc.{model}.{typ}.{unit}", "CORE", f"balanced complete subjects x raters; {univ}", f + "; McGraw & Wong (1996) exact F CI (one-way/consistency) or approximate (agreement) CI; F test", "direct ANOVA mean squares in new analysis/agreement.py", "numpy ANOVA + psych::ICC / irr::icc native (oracle lib)", I, "", "PF046;PF110")
A("A05.refuse.oneway_consistency", "CORE", "one-way model with consistency type (undefined)", "-", "check", "adverse", X, "a05.icc.oneway_consistency", "PF110")
A("A05.refuse.unbalanced", "CORE", "missing ratings / unbalanced (alternative A06 variance-component routes)", "-", "check", "adverse", X, "a05.icc.unbalanced", "PF110")
A("A05.refuse.zero_variance", "CORE", "invalid denominators (all mean squares zero)", "-", "check", "adverse", X, "a05.icc.zero_variance", "PF110")
A("A05.refuse.ambiguous_universe", "CORE", "rater universe (random/fixed) not declared", "-", "check", "adverse", X, "a05.icc.ambiguous_universe", "PF110")
A("A05.negative_retained", "CORE", "negative ICC", "reported as computed with explanation", "direct", "adverse fixture", I, "", "PF110")
A("A06.icc.vc.oneway.unbalanced", "VERIFY", "unbalanced one-way, REML lme4 (1|subject)", "ICC_vc(1) = s2_subj/(s2_subj+s2_e); CI parametric bootstrap (lme4::bootMer) B=1000 percentile", "lme4::lmer REML", "numpy direct REML likelihood optimization; ANOVA match on balanced subset", C, "", "PF110;PF113")
A("A06.icc.vc.twoway_crossed.agreement", "VERIFY", "incomplete crossed subjects x raters, raters random", "s2_s/(s2_s+s2_r+s2_e); CI parametric bootstrap", "lme4::lmer (1|subject)+(1|rater) REML", "numpy REML; balanced subset equals A05 A,1", C, "", "PF110;PF113")
A("A06.icc.vc.twoway_crossed.consistency", "VERIFY", "incomplete crossed, rater variance excluded", "s2_s/(s2_s+s2_e)", "lme4::lmer", "numpy REML", C, "", "PF110;PF113")
A("A06.icc.vc.fixed_raters", "VERIFY", "raters fixed effects, subject random", "s2_s/(s2_s+s2_e) (consistency, these raters)", "lme4::lmer y ~ rater + (1|subject)", "numpy REML", C, "", "PF110")
A("A06.test_retest.agreement", "VERIFY", "fixed time occasions as raters; same sample; time labels", "ICC(A,1) over occasions; practice/order mean shift reported", "direct ANOVA (balanced) or VC (unbalanced)", "numpy", C, "", "PF110")
A("A06.test_retest.consistency", "VERIFY", "occasions, consistency", "ICC(C,1) over occasions", "direct", "numpy", C, "", "PF110")
A("A06.refuse.average_unbalanced", "VERIFY", "average-measure ICC with varying k", "-", "check", "adverse", X, "a06.icc.vc.average_unbalanced", "PF110")
A("A06.refuse.disconnected", "VERIFY", "disconnected crossed design", "-", "check", "adverse", X, "a06.icc.vc.disconnected", "PF110")
A("A06.singular_reported", "VERIFY", "boundary variance estimate 0", "point estimate on boundary reported with singular flag; bootstrap CI disclosed", "lme4", "adverse", I, "a06.icc.vc.singular", "PF110")
A("A07.ba.bias_loa", "CORE", "declared difference direction (B - A); pair mean on x-axis", "bias = mean(d); LoA = bias +/- z*SD(d) (z from declared level, 1.96 for 95 %)", "direct in new analysis/agreement.py", "numpy", I, "", "PF046;PF110")
A("A07.ba.ci_bias", "CORE", "t interval", "bias +/- t_{n-1} SD/sqrt(n)", "direct", "numpy", I, "", "PF110")
A("A07.ba.ci_loa.exact", "CORE", "exact interval for limits (Carkeet 2015; noncentral t)", "CI of each limit", "direct (stats::qt with ncp)", "mpmath noncentral t + MC coverage", I, "", "PF110")
A("A07.ba.ci_loa.approx", "CORE", "Bland & Altman (1999) approximate SE sqrt(s^2(1/n + z^2/(2(n-1))))", "CI of each limit", "direct", "numpy", I, "", "PF110")
A("A07.ba.proportional_bias", "CORE", "regression of d on pair mean (diagnostic only)", "slope + CI; no automatic correction", "stats::lm", "numpy OLS", I, "", "PF110")
A("A07.ba.heteroscedasticity", "CORE", "regression of |d| on mean (diagnostic)", "slope + CI", "stats::lm", "numpy", I, "", "PF110")
A("A07.ba.normality", "CORE", "Shapiro-Wilk on d + QQ (descriptive)", "W, p", "stats::shapiro.test", "scipy", I, "", "PF110")
A("A07.ba.regression_loa", "CORE", "explicit user choice: regression-based limits (Bland & Altman 1999 s.3.2)", "bias(m) and LoA(m) as functions of mean", "stats::lm x2", "numpy", C, "", "PF110")
A("A07.ba.log_ratio", "CORE", "positive values; log differences; back-transformed ratio limits", "geometric mean ratio and ratio LoA", "direct", "numpy", I, "", "PF110")
A("A07.refuse.log_nonpositive", "CORE", "zero/negative values on log scale", "-", "check", "adverse", X, "a07.ba.log_nonpositive", "PF110")
A("A07.refuse.repeated_rows", "CORE", "several rows per subject (alternative A08)", "-", "check", "adverse", X, "a07.ba.repeated_rows", "PF110")
A("A08.ba.repeated.true_constant", "VERIFY", "replicates per subject, true value constant (Bland & Altman 2007 s.3)", "bias; SD_d from within-subject variance; LoA; CI subject bootstrap", "direct one-way ANOVA", "numpy + MC coverage", C, "", "PF110;PF113")
A("A08.ba.repeated.true_varies", "VERIFY", "paired replicates, true value varies (Bland & Altman 2007 s.5)", "SD_d^2 = s2_between_subject_d + s2_within_d (unequal m_i correction)", "direct", "numpy + MC", C, "", "PF110;PF113")
A("A08.ba.repeated.lmm", "VERIFY", "differences ~ 1 + (1|subject), REML", "bias = intercept; SD_total = sqrt(s2_u + s2_e); LoA; CI cluster bootstrap", "lme4::lmer", "numpy REML + MC", C, "", "PF110;PF113")
A("A08.refuse.unpaired_replicates", "VERIFY", "replicates not paired in time", "-", "check", "adverse", X, "a08.ba.unpaired_replicates", "PF110")
A("A08.refuse.target_undeclared", "VERIFY", "intended future comparison (single vs mean of replicates) not declared", "-", "check", "adverse", X, "a08.ba.target_undeclared", "PF110")
A("A09.ccc.lin", "CORE", "Lin (1989) with n denominators", "CCC = 2 s_xy/(s_x^2+s_y^2+(mx-my)^2); CI Fisher z with Lin asymptotic variance", "direct", "numpy + DescTools-free direct mpmath", I, "", "PF110")
A("A09.pearson.association", "CORE", "Pearson r shown separately, labelled association", "r", "stats::cor", "numpy", I, "", "PF110")
A("A09.sem.from_reliability", "CORE", "declared reliability coefficient and its source", "SEM = SD sqrt(1 - rel), units", "direct", "numpy", I, "", "PF110")
A("A09.sem.from_residual", "CORE", "test-retest two-way model residual", "SEM = sqrt(MSE)", "direct ANOVA", "numpy", I, "", "PF110")
A("A09.mdc", "CORE", "declared confidence; independent errors", "MDC = z sqrt(2) SEM", "direct", "numpy", I, "", "PF110")
A("A09.refuse.degenerate_variance", "CORE", "both measurements constant", "-", "check", "adverse", X, "a09.ccc.degenerate", "PF110")
A("A09.refuse.invalid_reliability", "CORE", "reliability outside [0,1] (e.g. negative ICC)", "-", "check", "adverse", X, "a09.sem.invalid_reliability", "PF110")
A("A09.refuse.mdc_as_mcid", "CORE", "MDC labelled clinically important difference", "-", "report text guard", "adverse", X, "a09.mdc.as_mcid", "PF110")
A("A09.refuse.ccc_repeated", "CORE", "CCC with repeated measurements (variance-component CCC not verified)", "-", "check", "adverse", X, "a09.ccc.repeated", "PF110")
# ---------------- F family
def F(rid, sc, conf, est, imp, orc, disp, ref, pf):
    add(rid, sc, conf, est, imp, orc, disp, ref, G_FA, "D", pf)
for m in ["correlation", "covariance"]:
    F(f"F01.pca.{m}", "CORE", f"eigendecomposition of the {m} matrix (listwise)", "eigenvalues, % variance, eigenvector loadings", "base::eigen / stats::prcomp in new analysis/factor.py", "numpy.linalg.eigh; sign/permutation aligned", I, "", "PF048;PF111")
F("F01.pca.loadings.correlation", "CORE", "variable-component correlations", "eigvec * sqrt(eigval) / sd", "direct", "numpy", I, "", "PF111")
F("F01.pca.scores", "CORE", "row-aligned component scores (frozen centering/scaling)", "Z V (standardized option)", "direct", "numpy", I, "", "PF111")
F("F01.pca.biplot.form", "CORE", "alpha=1 (row principal / form)", "biplot coordinates", "direct", "numpy", I, "", "PF111")
F("F01.pca.biplot.covariance", "CORE", "alpha=0 (column principal / covariance)", "biplot coordinates", "direct", "numpy", I, "", "PF111")
F("F01.pca.rotated_components", "CORE", "varimax-rotated components, labelled components not factors", "rotated loadings", "GPArotation::Varimax", "numpy varimax objective", C, "", "PF111")
F("F01.refuse.constant_column", "CORE", "constant column", "-", "check", "adverse", X, "f01.pca.constant_column", "PF111")
F("F01.refuse.matrix_only_scores", "CORE", "scores requested from matrix-only input", "-", "check", "adverse", X, "f01.pca.matrix_only_scores", "PF111")
F("F01.rank_deficient_reported", "CORE", "rank-deficient matrix", "zero eigenvalues reported; no ridge", "direct", "adverse", I, "f01.pca.rank_deficient", "PF111")
for m, f in [("ml", "ML (fa fm='ml'; factanal objective)"), ("paf", "iterated principal axis (SMC start, tol 1e-6, max iter 1000)"), ("minres", "MINRES/ULS")]:
    F(f"F02.efa.{m}", "CORE", f + "; Pearson or declared matrix; explicit iteration controls", "loadings, communalities, uniquenesses, reproduced R, residuals, objective", f"psych::fa(fm='{ {'ml':'ml','paf':'pa','minres':'minres'}[m]}')", "independent numpy objective minimization (scipy) from same matrix; stats::factanal for ML", I, "", "PF047;PF111")
F("F02.efa.ml.fit_tests", "CORE", "ML on Pearson from raw continuous data only", "Bartlett-corrected chi-square, df, RMSEA (with CI), TLI, BIC", "psych::fa ML", "direct formulas from objective", I, "", "PF111")
F("F02.efa.matrix_input", "CORE", "correlation matrix + known n", "as above without scores", "psych::fa(r=, n.obs=)", "numpy", I, "", "PF111")
F("F02.refuse.heywood", "CORE", "communality >= 1 / psi <= 0 (reported improper, no hidden fix)", "-", "check", "adverse", X, "f02.efa.heywood", "PF111")
F("F02.refuse.nonconvergence", "CORE", "iteration limit reached", "-", "check", "adverse", X, "f02.efa.nonconvergence", "PF111")
F("F02.refuse.non_pd", "CORE", "non-PD / singular input matrix", "-", "check", "adverse", X, "f02.efa.non_pd", "PF111")
F("F02.refuse.negative_df", "CORE", "too many factors for ML (df < 0)", "-", "check", "adverse", X, "f02.efa.too_many_factors", "PF111")
F("F02.refuse.fit_tests_nonnormal", "CORE", "ML chi-square on polychoric/pairwise matrices", "-", "check", "adverse", X, "f02.efa.fit_tests_invalid_matrix", "PF111")
F("F03.matrix.pearson.listwise", "CORE", "listwise", "Pearson R", "stats::cor", "numpy", I, "", "PF111")
F("F03.matrix.pearson.pairwise", "CORE", "pairwise with per-pair n and PD check", "pairwise R", "stats::cor(use='pairwise')", "numpy", I, "", "PF111")
F("F03.matrix.polychoric", "CORE", "two-step (thresholds from marginals, pairwise ML), correct=0", "polychoric R + thresholds", "psych::polychoric(correct=0)", "independent mvtnorm ML script + polycor::polychor (oracle lib)", I, "", "PF111")
F("F03.matrix.tetrachoric", "CORE", "binary, correct=0", "tetrachoric R", "psych::tetrachoric(correct=0)", "same", I, "", "PF111")
F("F03.matrix.mixed", "CORE", "continuous + ordinal (polyserial/polychoric)", "mixed latent correlation matrix", "psych::mixedCor(correct=0)", "polycor::hetcor ML (oracle lib)", C, "", "PF111")
F("F03.matrix.smooth.explicit", "CORE", "explicit consented smoothing (psych::cor.smooth); original retained; sensitivity shown", "smoothed R", "psych::cor.smooth", "numpy eigen-clipping recomputation", C, "", "PF111")
F("F03.refuse.sparse", "CORE", "empty bivariate cells / unobserved category", "-", "check", "adverse", X, "f03.polychoric.sparse_cells", "PF111")
F("F03.refuse.hidden_smoothing", "CORE", "smoothing/ridge/continuity correction without consent", "-", "check", "adverse", X, "f03.matrix.hidden_smoothing", "PF111")
F("F04.kmo.overall", "CORE", "from inverse correlation (partial correlations)", "KMO", "direct (psych::KMO cross-check)", "numpy", I, "", "PF111")
F("F04.kmo.item", "CORE", "per item", "MSA_j", "direct", "numpy", I, "", "PF111")
F("F04.bartlett.pearson", "CORE", "Pearson complete-data matrix, known n", "chi2 = -(n-1-(2p+5)/6) ln|R|, df p(p-1)/2", "direct", "numpy/mpmath", I, "", "PF111")
F("F04.refuse.bartlett_other_matrix", "CORE", "Bartlett on polychoric/pairwise as exact test", "-", "check", "adverse", X, "f04.bartlett.invalid_matrix", "PF111")
F("F04.refuse.singular", "CORE", "singular matrix", "-", "check", "adverse", X, "f04.kmo.singular", "PF111")
F("F04.refuse.n_unknown", "CORE", "matrix input without n", "-", "check", "adverse", X, "f04.bartlett.n_unknown", "PF111")
for crit in ["pca", "fa"]:
    for null in ["permutation", "normal"]:
        F(f"F05.pa.{crit}.{null}", "CORE", f"{'PCA eigenvalues of R' if crit=='pca' else 'eigenvalues of SMC-reduced R'}; null: {'column permutation' if null=='permutation' else 'multivariate normal'}; B=1000 default, 95th percentile (mean option); seeded", "rank-specific observed vs null eigenvalue; count of leading exceedances", "direct in generated R (seeded index/draw matrices stored)", "numpy recomputation on same null draws", I, "", "PF048;PF112")
F("F05.pa.polychoric.permutation", "CORE", "ordinal: permutation null with polychoric recomputation", "as above on polychoric", "psych::polychoric per replicate", "numpy on same permutations; runtime cap", C, "", "PF112")
F("F05.scree", "CORE", "scree plot data (descriptive)", "eigenvalues", "direct", "numpy", I, "", "PF112")
F("F05.refuse.ordinal_normal_null", "CORE", "normal null for polychoric matrices", "-", "check", "adverse", X, "f05.pa.ordinal_normal_null", "PF112")
F("F05.refuse.auto_select", "CORE", "automatic final selection of factor count", "-", "UI guard (descriptive suggestion only)", "kit", X, "f05.retention.auto_select", "PF112")
F("F06.map.squared", "CORE", "Velicer (1976) squared partial correlations, m = 0..p-1", "MAP(m); minimum incl. zero", "direct", "numpy", I, "", "PF112")
F("F06.map.fourth", "CORE", "O'Connor (2000) fourth-power variant, labelled", "MAP4(m)", "direct", "numpy", I, "", "PF112")
F("F06.refuse.singular", "CORE", "near-singular partial covariance", "-", "check", "adverse", X, "f06.map.singular", "PF112")
for r, conf in [("varimax", "orthogonal, Kaiser normalization (default on)"), ("quartimax", "orthogonal"), ("equamax", "orthogonal Crawford-Ferguson kappa = m/(2p)"), ("oblimin", "oblique, gamma = 0 (quartimin) default"), ("promax", "oblique, power 4 (stats::promax m=4) from varimax"), ("none", "unrotated")]:
    F(f"F07.rot.{r}", "CORE", conf + "; GPArotation, 50 seeded random starts, min criterion selected, all attempts retained", "pattern, structure = Lambda Phi, Phi, criterion value, reproduced R and residuals", "GPArotation / stats::promax", "numpy criterion recomputation; sign/permutation aligned comparison to native", I, "", "PF047;PF112")
F("F07.refuse.nonconvergence", "CORE", "rotation not converged in any start", "-", "check", "adverse", X, "f07.rot.nonconvergence", "PF112")
F("F08.rot.geomin.oblique", "VERIFY", "geominQ, delta = 0.01, 100 random starts", "pattern/structure/Phi", "GPArotation::geominQ", "numpy criterion at returned solution + multistart minimum check", C, "", "PF112")
F("F08.rot.geomin.orthogonal", "VERIFY", "geominT, delta = 0.01", "loadings", "GPArotation::geominT", "same", C, "", "PF112")
F("F08.scores.regression", "VERIFY", "Thurstone regression weights W = R^-1 Lambda Phi(oblique: structure); frozen training centering", "row-aligned factor scores", "direct", "numpy", C, "", "PF112")
F("F08.scores.bartlett", "VERIFY", "Bartlett weights (Lambda' Psi^-1 Lambda)^-1 Lambda' Psi^-1", "row-aligned scores", "direct", "numpy", C, "", "PF112")
F("F08.scores.tenberge", "VERIFY", "ten Berge correlation-preserving (oblique)", "scores", "direct", "numpy", C, "", "PF112")
F("F08.bootstrap.stability", "VERIFY", "row bootstrap B=500, extract+rotate, orthogonal Procrustes to full-sample, sign/permutation; Tucker congruence", "aligned loading intervals, congruence distribution, failure/unmatched counts", "direct + GPArotation per replicate", "numpy on same indices + alignment recomputation", C, "", "PF112")
F("F08.bootstrap.cluster", "VERIFY", "cluster resampling", "as above", "direct", "numpy", C, "", "PF112")
F("F08.refuse.matrix_only_scores", "VERIFY", "scores from matrix-only input", "-", "check", "adverse", X, "f08.scores.matrix_only", "PF112")
F("F08.refuse.missing_items", "VERIFY", "score for row with missing items", "-", "check", "adverse", X, "f08.scores.missing_items", "PF112")
F("F08.refuse.unidentified", "VERIFY", "scores from Heywood/unconverged solution", "-", "check", "adverse", X, "f08.scores.unidentified", "PF112")
F("F08.refuse.unaligned_average", "VERIFY", "averaging unaligned bootstrap loadings", "-", "check", "adverse", X, "f08.bootstrap.unaligned", "PF112")
for s, conf, disp, ref in [("compare.side_by_side", "same-sample comparison of extraction/count/rotation specs; different samples flagged", I, ""), ("select.explicit", "explicit user selection of count, extraction, rotation, items", I, ""), ("diagnostics.cross_loading", "configurable descriptive thresholds (no universal cutoff)", I, ""), ("diagnostics.communality", "communality / uniqueness table", I, ""), ("publication_table", "pattern/structure, Phi, communalities, matrix type, N, retention evidence", I, ""), ("refuse.auto_delete", "automatic item deletion", X, "f09.auto_delete")]:
    F(f"F09.{s}", "CORE", conf, "-" if disp == X else "descriptive comparison/selection record", "gui/pages/factor.py + analysis/factor.py", "kit + numpy", disp, ref, "PF112")
