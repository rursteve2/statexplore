"""'Your analysis in R' for the v1.6.0 reliability routes (workstream B; registered through extensions/ws_reliability,
hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app). Each route reproduces the recorded
estimand with standard CRAN packages (psych, GPArotation, mvtnorm) or base R, on the exported prepared data, with the
SAME options: deterministic starts / the declared bootstrap index rule (L'Ecuyer-CMRG stream from the recorded seed),
so the developer tests compare its numbers with the stored result in a fresh R process (EXACT_EQUIVALENT).
"""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, need_opt, num
from .rsafe import r_str, rvec_str

EX = "EXACT_EQUIVALENT"

BOOT_FN = [
    "# Respondent bootstrap exactly as StatExplore declares it: one L'Ecuyer-CMRG stream from the recorded seed,",
    "# replicate b draws sample.int(n, n, replace = TRUE); BCa uses the jackknife on the same respondents.",
    "boot_ci <- function(X, stat, B, seed, conf, type = \"bca\") {",
    "  n <- nrow(X); est <- stat(X)",
    "  RNGkind(\"L'Ecuyer-CMRG\", \"Inversion\", \"Rejection\"); set.seed(seed)",
    "  reps <- vapply(seq_len(B), function(b) stat(X[sample.int(n, n, replace = TRUE), , drop = FALSE]), numeric(1))",
    "  RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")",
    "  ok <- is.finite(reps); a2 <- (1 - conf) / 2",
    "  if (sum(!ok) > 0.05 * B) return(c(NA, NA))   # more than 5 % invalid replicates: interval withheld",
    "  v <- reps[ok]",
    "  if (type == \"percentile\") return(quantile(v, c(a2, 1 - a2), type = 7, names = FALSE))",
    "  jack <- vapply(seq_len(n), function(i) stat(X[-i, , drop = FALSE]), numeric(1))",
    "  z0 <- qnorm(mean(v < est)); d <- mean(jack) - jack; acc <- sum(d^3) / (6 * sum(d^2)^1.5)",
    "  z <- qnorm(c(a2, 1 - a2)); quantile(v, pnorm(z0 + (z0 + z) / (1 - acc * (z0 + z))), type = 7, names = FALSE)",
    "}",
]


def _items_block(s, nm, rv: RecordView, items: list[str], what: str, *, ranks: bool = False) -> None:
    data_block(s, nm, rv, items, complete=items, n_check=rv.n_used, factors=[])
    for it in items:
        v = rv.var(it)
        if v.categorical:
            if ranks:
                s.add("Data", f"{nm.dollar('your_data', it)} <- match({nm.dollar('your_data', it)}, "
                              f"{rvec_str(v.labels)})   # ordered category -> position 1..k")
                continue
            try:
                codes = [float(c) for c in v.codes]
            except (TypeError, ValueError):
                raise RecordError(f"a categorical item has no numeric scores ({what})") from None
            s.add("Data", f"{nm.dollar('your_data', it)} <- c({', '.join(num(c) for c in codes)})[match("
                          f"{nm.dollar('your_data', it)}, {rvec_str(v.labels)})]   # category label -> numeric score")
    s.add("Data", f"X <- as.matrix(your_data[, {rvec_str([nm.r[i] for i in items])}])   # items in the declared "
                  "order; listwise complete cases")


def _ci(rv: RecordView) -> str:
    ci = rv.opt("ci", "none")
    if rv.names("cluster") and ci in ("bca", "percentile"):
        raise RecordError("cluster bootstrap: use the Full reproducibility code")
    return ci


def _boot(s, rv: RecordView, stat: str, label: str) -> None:
    ci = _ci(rv)
    if ci in ("bca", "percentile"):
        s.add("Interval", *BOOT_FN, f"{label} <- boot_ci(X, {stat}, B = {int(need_opt(rv, 'boot'))}, seed = "
              f"{int(need_opt(rv, 'seed'))}, conf = {num(need_opt(rv, 'conf'))}, type = {r_str(ci)})", label)
        s.explain("boot_ci(...)", f"{'BCa' if ci == 'bca' else 'Percentile'} bootstrap interval from the same resampled "
                  "respondents StatExplore used (same seed and drawing rule).")


def alpha(rv: RecordView):
    items = rv.names("items")
    s, nm = begin(rv, "edu.rel_alpha", EX, "Cronbach's alpha with item analysis")
    _items_block(s, nm, rv, items, "alpha")
    s.need("psych")
    s.add("Fit", "rel <- psych::alpha(as.data.frame(X), check.keys = FALSE, warnings = FALSE)",
          "rel$total[, c(\"raw_alpha\", \"std.alpha\")]   # raw and standardized alpha",
          "rel$item.stats$r.drop    # corrected item-total (item-rest) correlations",
          "rel$alpha.drop$raw_alpha # alpha if the item is deleted (same respondents)")
    if _ci(rv) == "feldt":
        conf = num(need_opt(rv, "conf"))
        s.add("Interval", "a <- rel$total$raw_alpha; n <- nrow(X); k <- ncol(X); a2 <- (1 - " + conf + ") / 2",
              "feldt <- 1 - (1 - a) * qf(c(1 - a2, a2), n - 1, (n - 1) * (k - 1))   # Feldt (1965) F interval",
              "feldt")
        s.explain("qf(...)", "Feldt interval: assumes essentially tau-equivalent items and normal errors.")
    s.add("Interval", "alpha_raw <- function(X) { S <- cov(X); k <- ncol(X); k / (k - 1) * (1 - sum(diag(S)) / sum(S)) }")
    _boot(s, rv, "alpha_raw", "ci_raw")
    s.explain("check.keys = FALSE", "Items are used as scored: no automatic reversal (declare reverse items in the "
              "scale's scoring).")
    s.explain("alpha", "Alpha is not evidence of unidimensionality or validity; there is no universal cutoff.")
    return s


def omega(rv: RecordView):
    items = rv.names("items")
    if (rv.opt("weights") or "").strip():
        raise RecordError("weighted omega: use the Full reproducibility code")
    s, nm = begin(rv, "edu.rel_omega", EX, "McDonald's omega total (one-factor ML)")
    _items_block(s, nm, rv, items, "omega")
    s.add("Fit",
          "R <- cor(X); S <- cov(X); sdv <- sqrt(diag(S)); n <- nrow(X)",
          "# 10 deterministic starts (1 - SMC, then 9 seeded perturbations), best objective among converged fits",
          "s1 <- pmin(pmax(1 / diag(solve(R)), 0.01), 0.99); starts <- list(s1)",
          "RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\"); set.seed(1606)",
          "for (i in 1:9) starts[[i + 1]] <- pmin(pmax(s1 * exp(rnorm(length(s1), 0, 0.3)), 0.01), 0.99)",
          "fits <- lapply(starts, function(st) tryCatch(factanal(covmat = R, factors = 1, n.obs = n, rotation = \"none\",",
          "  start = matrix(st, ncol = 1)), error = function(e) NULL))",
          "obj <- sapply(fits, function(f) if (is.null(f) || !f$converged) Inf else f$criteria[[\"objective\"]])",
          "fit <- fits[[which.min(obj)]]",
          "lambda <- fit$loadings[, 1]; if (sum(lambda) < 0) lambda <- -lambda; psi <- fit$uniquenesses",
          "stopifnot(all(psi > 0.005 + 1e-4))   # Heywood case: StatExplore refuses omega",
          "lam_raw <- lambda * sdv; psi_raw <- psi * sdv^2",
          "omega_obs <- sum(lam_raw)^2 / sum(S)                              # observed total-score variance",
          "omega_model <- sum(lam_raw)^2 / (sum(lam_raw)^2 + sum(psi_raw))   # model-implied variance",
          "c(omega_obs = omega_obs, omega_model = omega_model)")
    s.explain("sum(S)", "1'S1 = the observed variance of the unit-weighted total score (primary); the model-implied "
              "version is shown too; they agree when one factor fits exactly.")
    s.explain("factanal", "Omega assumes one common factor; it does not prove it. Check the fit diagnostics.")
    if _ci(rv) in ("bca", "percentile"):
        s.add("Interval",
              "omega_of <- function(Xb) { Rb <- cor(Xb); Sb <- cov(Xb); sb <- sqrt(diag(Sb))",
              "  st <- list(pmin(pmax(1 / diag(solve(Rb)), 0.01), 0.99), psi)",
              "  fs <- lapply(st, function(u) tryCatch(factanal(covmat = Rb, factors = 1, n.obs = nrow(Xb),",
              "    rotation = \"none\", start = matrix(u, ncol = 1)), error = function(e) NULL))",
              "  ob <- sapply(fs, function(f) if (is.null(f) || !f$converged) Inf else f$criteria[[\"objective\"]])",
              "  if (all(!is.finite(ob))) return(NA_real_); f <- fs[[which.min(ob)]]",
              "  if (any(f$uniquenesses < 0.005 + 1e-4)) return(NA_real_)",
              "  l <- f$loadings[, 1] * sb; sum(l)^2 / sum(Sb) }")
        _boot(s, rv, "omega_of", "ci_omega")
    return s


def omega_h(rv: RecordView):
    items = rv.names("items")
    g = int(need_opt(rv, "groups"))
    method = need_opt(rv, "method")
    s, nm = begin(rv, "edu.rel_omega_h", EX, "omega hierarchical (exploratory)")
    _items_block(s, nm, rv, items, "omega_h")
    s.need("psych", "GPArotation")
    if method == "schmid_leiman":
        s.add("Fit", "R <- cor(X)",
              f"om <- psych::omega(R, nfactors = {g}, fm = \"ml\", n.obs = nrow(X), rotate = \"oblimin\", flip = FALSE,",
              "  plot = FALSE, option = \"equal\")",
              "g <- om$schmid$sl[, \"g\"]; if (sum(g) < 0) g <- -g",
              "omega_h <- sum(g)^2 / sum(R)          # general-factor saturation (exploratory Schmid-Leiman)",
              "omega_h; om$omega.tot")
    else:
        s.add("Fit", "R <- cor(X)",
              f"f0 <- psych::fa(R, nfactors = {g + 1}, fm = \"ml\", rotate = \"none\", n.obs = nrow(X))",
              "L0 <- unclass(f0$loadings); m <- ncol(L0); starts <- list(diag(m))",
              "RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")",
              "for (s in 1:9) { set.seed(1606 + s); starts[[s + 1]] <- GPArotation::Random.Start(m) }",
              "rots <- lapply(starts, function(T0) GPArotation::bifactorT(L0, Tmat = T0))",
              "crit <- sapply(rots, function(r) if (r$convergence) tail(r$Table[, \"f\"], 1) else Inf)",
              "L <- unclass(rots[[which.min(crit)]]$loadings); L <- sweep(L, 2, ifelse(colSums(L) < 0, -1, 1), `*`)",
              "omega_h <- sum(L[, 1])^2 / sum(R)     # general factor = column 1 of the bifactor rotation",
              "omega_h")
    s.explain("omega_h", "Conditional on this exploratory solution; StatExplore does not fit a confirmatory bifactor "
              "model (owner decision OWN-160-07). In lavaan the coefficient would come from a different (CFA) model.")
    return s


def split_half(rv: RecordView):
    items = rv.names("items")
    s, nm = begin(rv, "edu.rel_split_half", EX, "split-half reliability (declared split)")
    _items_block(s, nm, rv, items, "split-half")
    rule, k = need_opt(rv, "split"), len(items)
    if rule == "random":
        s.add("Split", "RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")",
              f"set.seed({int(need_opt(rv, 'split_seed'))}); first <- sort(sample.int({k}, {k // 2}))")
    else:
        from ...analysis.reliability import parse_positions, split_halves

        pos = parse_positions(rv.opt("half_a", ""), k, "First half") if rule == "user" else None
        a, _ = split_halves(k, rule, pos)
        s.add("Split", f"first <- c({', '.join(str(i) for i in a)})   # declared first half (item positions)")
    s.add("Fit", "h1 <- rowSums(X[, first, drop = FALSE]); h2 <- rowSums(X[, -first, drop = FALSE])",
          "r <- cor(h1, h2)",
          "spearman_brown <- 2 * r / (1 + r)                                  # equal-length halves only",
          "flanagan_rulon <- 2 * (1 - (var(h1) + var(h2)) / var(h1 + h2))     # any split",
          "c(r = r, spearman_brown = spearman_brown, flanagan_rulon = flanagan_rulon)")
    s.add("Interval", "sb <- function(X) { a <- rowSums(X[, first, drop = FALSE]); b <- rowSums(X[, -first, drop = FALSE])",
          "  r <- cor(a, b); 2 * r / (1 + r) }")
    _boot(s, rv, "sb", "ci_sb")
    s.explain("first", "One declared split; choosing the best of many splits would overstate reliability.")
    return s


def kr(rv: RecordView):
    items = rv.names("items")
    s, nm = begin(rv, "edu.rel_kr", EX, "KR-20 and KR-21")
    _items_block(s, nm, rv, items, "KR")
    s.add("Fit", "stopifnot(all(X %in% c(0, 1)))   # explicit 0/1 scoring",
          "k <- ncol(X); tot <- rowSums(X); p <- colMeans(X)",
          "kr20 <- k / (k - 1) * (1 - sum(apply(X, 2, var)) / var(tot))            # = raw alpha",
          "M <- mean(tot); s2 <- mean((tot - M)^2)                                     # population moments",
          "kr21 <- k / (k - 1) * (1 - M * (k - M) / (k * s2))                         # assumes equal difficulty",
          "c(kr20 = kr20, kr21 = kr21); range(p)")
    if rv.opt("ci") == "feldt":
        s.add("Interval", f"a2 <- (1 - {num(need_opt(rv, 'conf'))}) / 2; n <- nrow(X)",
              "1 - (1 - kr20) * qf(c(1 - a2, a2), n - 1, (n - 1) * (k - 1))   # Feldt interval")
    s.explain("kr21", "KR-21 is a restrictive approximation (equal item difficulty); it is not a relabelled alpha.")
    return s


def ordinal(rv: RecordView):
    items = rv.names("items")
    if rv.opt("ci", "none") != "none":
        raise RecordError("bootstrap of the polychoric matrix: use the Full reproducibility code")
    s, nm = begin(rv, "edu.rel_ordinal", EX, "ordinal (latent-response) reliability and Green-Yang omega")
    _items_block(s, nm, rv, items, "ordinal", ranks=True)
    s.need("psych", "mvtnorm")
    scores = []
    for it in items:
        v = rv.var(it)
        try:
            scores.append([float(c) for c in v.codes])
        except (TypeError, ValueError):
            scores.append([float(i) for i in range(len(v.labels))])
    tetra = all(len(rv.var(it).labels) == 2 for it in items)
    if tetra:
        s.add("Fit", "pc <- psych::tetrachoric(X - 1, correct = 0, smooth = FALSE); rho <- pc$rho",
              "tau <- lapply(seq_len(ncol(X)), function(j) unname(pc$tau[j]))")
    else:
        s.add("Fit", "pc <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE, progress = FALSE)",
              "rho <- pc$rho", f"ncat <- c({', '.join(str(len(x)) for x in scores)})",
              "tau <- lapply(seq_len(ncol(X)), function(j) { t <- pc$tau[j, ]; unname(t[is.finite(t)][seq_len(ncat[j] - 1)]) })")
    s.add("Fit", "k <- ncol(X); ordinal_alpha <- k / (k - 1) * (1 - k / sum(rho))     # LATENT-response scale",
          "f <- psych::fa(rho, nfactors = 1, fm = \"minres\", n.obs = nrow(X), rotate = \"none\")",
          "lam <- f$loadings[, 1]; if (sum(lam) < 0) lam <- -lam",
          "omega_latent <- sum(lam)^2 / (sum(lam)^2 + sum(1 - lam^2))                 # LATENT-response scale",
          "# Green & Yang (2009): reliability of the OBSERVED sum of the item scores",
          "scores <- list(" + ", ".join("c(" + ", ".join(num(x) for x in sc) + ")" for sc in scores) + ")",
          "phi2 <- function(a, b, r) if (r >= 1) pnorm(min(a, b)) else as.numeric(mvtnorm::pmvnorm(upper = c(a, b),",
          "  corr = matrix(c(1, r, r, 1), 2), algorithm = mvtnorm::TVPACK(abseps = 1e-14)))",
          "covx <- function(i, j, r) { s <- 0; di <- diff(scores[[i]]); dj <- diff(scores[[j]])",
          "  for (a in seq_along(tau[[i]])) for (b in seq_along(tau[[j]]))",
          "    s <- s + di[a] * dj[b] * (phi2(tau[[i]][a], tau[[j]][b], r) - pnorm(tau[[i]][a]) * pnorm(tau[[j]][b])); s }",
          "num <- 0; den <- 0",
          "for (i in 1:k) for (j in 1:k) { num <- num + covx(i, j, lam[i] * lam[j])",
          "  den <- den + covx(i, j, if (i == j) 1 else rho[i, j]) }",
          "green_yang <- num / den",
          "c(ordinal_alpha = ordinal_alpha, omega_latent = omega_latent, green_yang = green_yang)")
    s.explain("ordinal_alpha / omega_latent", "Reliability of the latent continuous responses, NOT of the observed sum "
              "score; Green-Yang maps the same model to the observed score. lavaan (WLSMV) would give a different "
              "(EQUIVALENT_ESTIMAND_DIFFERENT_METHOD) estimate.")
    return s


def compare(rv: RecordView):
    items = rv.names("items")
    from ...analysis.reliability import parse_positions

    k = len(items)
    a = parse_positions(rv.opt("version_a", ""), k, "Version A") or list(range(1, k + 1))
    b = parse_positions(rv.opt("version_b", ""), k, "Version B") or list(range(1, k + 1))
    if need_opt(rv, "coefficient") != "alpha":
        raise RecordError("omega comparison: use the Full reproducibility code")
    s, nm = begin(rv, "edu.rel_compare", EX, "comparison of two scale versions (same respondents)")
    _items_block(s, nm, rv, items, "compare")
    s.add("Fit", "alpha_raw <- function(X) { S <- cov(X); k <- ncol(X); k / (k - 1) * (1 - sum(diag(S)) / sum(S)) }",
          f"va <- c({', '.join(map(str, a))}); vb <- c({', '.join(map(str, b))})",
          "diff_ab <- function(X) alpha_raw(X[, va, drop = FALSE]) - alpha_raw(X[, vb, drop = FALSE])",
          "c(version_a = alpha_raw(X[, va]), version_b = alpha_raw(X[, vb]), difference = diff_ab(X))")
    _boot(s, rv, "diff_ab", "ci_diff")
    s.explain("diff_ab", "Both versions on the SAME respondents; each bootstrap replicate resamples respondents once "
              "for both versions (paired).")
    return s


ROUTES = [  # (key, method ids, builder)
    ("rel_alpha", ("R01", "R04", "R08"), alpha), ("rel_omega", ("R02", "R08"), omega),
    ("rel_omega_h", ("R03",), omega_h), ("rel_split_half", ("R05", "R08"), split_half), ("rel_kr", ("R07",), kr),
    ("rel_ordinal", ("R06",), ordinal), ("rel_compare", ("R08",), compare),
]


def routes(Route) -> list:
    return [Route(k, ids, EX, fn, "C52") for k, ids, fn in ROUTES]
