"""'Your analysis in R' for the v1.6.0 PCA / EFA routes (workstream D; registered through extensions/ws_efa, hook
EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app). Each route reproduces the recorded result with
standard CRAN packages (psych, GPArotation) or base R on the exported prepared data, with the SAME options: the same
correlation matrix, the same psych::fa call, the same seeded rotation starts and selection rule (minimum criterion), the
same sign / order convention and the same seeded null draws. The developer tests run it in a fresh Rscript and compare
its numbers with the stored result (EXACT_EQUIVALENT). Configurations it does not cover (bootstrap stability, mixed or
pairwise matrices, consented smoothing, matrix input, polychoric parallel analysis) point to the Full reproducibility
code (NOT_AVAILABLE with that reason).
"""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, need_opt, num
from .rsafe import r_str, rvec_str

EX = "EXACT_EQUIVALENT"
LATENT = ("polychoric", "tetrachoric")

SIGNS = ["# Sign convention (StatExplore): each column's largest |value| is made positive",
         "flip <- function(M) M %*% diag(apply(M, 2, function(v) sign(v[which.max(abs(v))])), ncol(M))"]


def _items(s, nm, rv: RecordView) -> list[str]:
    items = rv.names("items")
    if rv.opt("input", "raw") == "matrix":
        raise RecordError("correlation-matrix input: use the Full reproducibility code")
    if rv.opt("smooth", "none") != "none":
        raise RecordError("consented smoothing: use the Full reproducibility code")
    mtype = rv.opt("matrix", "pearson")
    if mtype in ("mixed", "pearson_pairwise"):
        raise RecordError(f"{mtype} matrix: use the Full reproducibility code")
    data_block(s, nm, rv, items, complete=items, n_check=rv.n_used, factors=[])
    for it in items:
        v = rv.var(it)
        if not v.categorical:
            continue
        if mtype in LATENT:
            s.add("Data", f"{nm.dollar('your_data', it)} <- match({nm.dollar('your_data', it)}, {rvec_str(v.labels)})"
                          "   # ordered category -> position 1..k")
        else:
            try:
                codes = [float(c) for c in v.codes]
            except (TypeError, ValueError):
                raise RecordError("a categorical item has no numeric scores") from None
            s.add("Data", f"{nm.dollar('your_data', it)} <- c({', '.join(num(c) for c in codes)})[match("
                          f"{nm.dollar('your_data', it)}, {rvec_str(v.labels)})]   # category label -> numeric score")
    s.add("Data", f"X <- as.matrix(your_data[, {rvec_str([nm.r[i] for i in items])}])   # items in the declared "
                  "order; listwise complete cases")
    if mtype == "polychoric":
        s.need("psych")
        s.add("Matrix", "R <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE)$rho   # two-step, "
                        "no continuity correction")
        s.explain("correct = 0, smooth = FALSE", "No hidden continuity correction or smoothing (StatExplore refuses "
                  "empty bivariate cells instead).")
    elif mtype == "tetrachoric":
        s.need("psych")
        s.add("Matrix", "R <- psych::tetrachoric(X, correct = 0, smooth = FALSE)$rho")
    else:
        s.add("Matrix", "R <- cor(X)   # Pearson, listwise complete cases")
    s.add("Matrix", "n <- nrow(X); p <- ncol(X)")
    return items


def matrix_route(rv: RecordView):
    s, nm = begin(rv, "edu.fa_matrix", EX, "correlation matrix, KMO and Bartlett's test")
    _items(s, nm, rv)
    s.need("psych")
    s.add("Results", "eigen(R, symmetric = TRUE)$values     # positive definite when all are > 0",
          "kmo <- psych::KMO(R); kmo$MSA; kmo$MSAi          # overall and per-item sampling adequacy")
    if rv.opt("matrix", "pearson") == "pearson":
        s.add("Results", "bart <- psych::cortest.bartlett(R, n = n); bart   # chi2 = -(n - 1 - (2p + 5)/6) ln|R|")
        s.explain("cortest.bartlett", "Valid only for a Pearson matrix of complete multivariate-normal data; it tests "
                  "only whether R is the identity matrix.")
    s.explain("KMO", "Descriptive sampling adequacy from the partial (anti-image) correlations; no universal cutoff.")
    return s


def _rot_lines(L: str, rot: str, seed: int, nst: int) -> str:
    """R lines for StatExplore's multistart GPArotation rule; defines `best$P` and `best$Phi`."""
    spec = {"varimax": ('"varimax"', "NULL", False), "quartimax": ('"quartimax"', "NULL", False),
            "equamax": ('"cf"', "list(kappa = ncol(L0) / (2 * nrow(L0)))", False),
            "oblimin": ('"oblimin"', "list(gam = 0)", True), "geomin_oblique": ('"geomin"', "list(delta = 0.01)", True),
            "geomin_orthogonal": ('"geomin"', "list(delta = 0.01)", False)}[rot]
    fn = "GPArotation::GPFRSoblq" if spec[2] else "GPArotation::GPFRSorth"
    return "\n".join([
        f"L0 <- {L}; m <- ncol(L0)",
        f"set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\")   # identity + {nst} random starts",
        f"starts <- c(list(diag(m)), lapply(1:{nst}, function(i) qr.Q(qr(matrix(rnorm(m * m), m)))))",
        f"fits <- lapply(starts, function(T0) tryCatch({fn}(L0, Tmat = T0, normalize = TRUE, method = {spec[0]},",
        f"  methodArgs = {spec[1]}), error = function(e) NULL))",
        "crit <- sapply(fits, function(f) if (is.null(f) || !isTRUE(f$convergence)) Inf else f$Table[nrow(f$Table), 2])",
        "fit <- fits[[which(crit <= min(crit) + 1e-12)[1]]]          # minimum criterion (first on ties)",
        f"P <- matrix(unclass(fit$loadings), ncol = m); Phi <- {'fit$Phi' if spec[2] else 'diag(m)'}",
        "s <- apply(P, 2, function(v) sign(v[which.max(abs(v))])); P <- P %*% diag(s, m); Phi <- diag(s, m) %*% Phi %*% diag(s, m)",
        "o <- order(-colSums(P^2)); best <- list(P = P[, o, drop = FALSE], Phi = Phi[o, o, drop = FALSE])"])


def pca_route(rv: RecordView):
    s, nm = begin(rv, "edu.fa_pca", EX, "principal component analysis")
    _items(s, nm, rv)
    cov = need_opt(rv, "basis") == "covariance"
    k = int(rv.opt("n_comp", 0) or 0)
    s.add("Fit", *SIGNS,
          f"A <- {'cov(X)' if cov else 'R'}   # PCA of the {'covariance' if cov else 'correlation'} matrix",
          "e <- eigen(A, symmetric = TRUE); V <- flip(e$vectors); lambda <- e$values",
          f"k <- {k if k else 'ncol(X)'}",
          "explained <- 100 * lambda / sum(diag(A))                          # % of the total variance",
          "eigvec_loadings <- V[, 1:k, drop = FALSE]                         # unit-length eigenvectors",
          f"cor_loadings <- V[, 1:k, drop = FALSE] %*% diag(sqrt(pmax(lambda[1:k], 0)), k)"
          f"{' / sqrt(diag(A))' if cov else ''}   # item-component correlations")
    if rv.opt("rotate", "none") == "varimax" and k != 1:
        s.need("GPArotation")
        s.add("Fit", _rot_lines("cor_loadings", "varimax", int(rv.opt("rot_seed", 1606)), 50),
              "rotated <- best$P   # varimax-rotated components (not common factors)")
    sc = rv.opt("scores", "none")
    if sc != "none":
        s.add("Scores", f"Z <- {'sweep(X, 2, colMeans(X))' if cov else 'scale(X)'}   # training means / SDs",
              "scores <- Z %*% V[, 1:k, drop = FALSE]" + (" %*% diag(1 / sqrt(lambda[1:k]), k)   # standardized"
                                                          if sc == "standardized" else ""))
    s.explain("flip", "Component signs are arbitrary; this rule only makes the output comparable.")
    s.explain("cor_loadings", "PCA summarises total variance; components are not common factors.")
    return s


def efa_route(rv: RecordView):
    if rv.opt("bootstrap"):
        raise RecordError("bootstrap stability: use the Full reproducibility code")
    m = int(need_opt(rv, "n_factors"))
    fm = need_opt(rv, "method")
    rot = need_opt(rv, "rotation")
    s, nm = begin(rv, "edu.fa_efa", EX, "exploratory factor analysis")
    _items(s, nm, rv)
    s.need("psych", "GPArotation")
    extra = ", min.err = 1e-6, max.iter = 1000" if fm == "pa" else ""
    s.add("Fit", f"fa_fit <- psych::fa(R, nfactors = {m}, n.obs = n, fm = {r_str(fm)}, rotate = \"none\"{extra})",
          f"L0 <- matrix(unclass(fa_fit$loadings), ncol = {m})   # unrotated loadings")
    if m == 1 or rot == "none":
        s.add("Rotate", "s <- apply(L0, 2, function(v) sign(v[which.max(abs(v))])); P <- L0 %*% diag(s, ncol(L0))",
              "P <- P[, order(-colSums(P^2)), drop = FALSE]; Phi <- diag(ncol(P))")
    elif rot == "promax":
        s.add("Rotate", "pm <- promax(L0, m = 4); P <- matrix(unclass(pm$loadings), ncol = ncol(L0))",
              "Phi <- solve(t(pm$rotmat) %*% pm$rotmat)",
              "s <- apply(P, 2, function(v) sign(v[which.max(abs(v))])); P <- P %*% diag(s, ncol(P))",
              "Phi <- diag(s, ncol(P)) %*% Phi %*% diag(s, ncol(P)); o <- order(-colSums(P^2))",
              "P <- P[, o]; Phi <- Phi[o, o]")
    else:
        nst = 100 if rot.startswith("geomin") else 50
        s.add("Rotate", _rot_lines("L0", rot, int(rv.opt("rot_seed", 1606)), nst), "P <- best$P; Phi <- best$Phi")
    s.add("Results", "structure <- P %*% Phi                           # structure = pattern x Phi",
          "communality <- rowSums(structure * P); uniqueness <- 1 - communality",
          "residual <- R - P %*% Phi %*% t(P)                 # off-diagonal residual correlations")
    sc = rv.opt("scores", "none")
    if sc != "none":
        w = {"regression": ["W <- solve(R, structure)                          # regression (Thurstone)"],
             "bartlett": ["W <- (P / uniqueness) %*% solve(t(P) %*% (P / uniqueness))   # Bartlett"],
             "tenberge": ["msq <- function(A, p = 0.5) { e <- eigen(A, symmetric = TRUE)",
                          "  e$vectors %*% diag(e$values^p, length(e$values)) %*% t(e$vectors) }",
                          "Lt <- P %*% msq(Phi); Ri <- msq(R, -0.5)   # ten Berge (correlation-preserving)",
                          "W <- Ri %*% (Ri %*% Lt %*% msq(t(Lt) %*% solve(R, Lt), -0.5)) %*% msq(Phi)"]}[sc]
        s.add("Scores", *w, "scores <- scale(X) %*% W                         # complete respondents only")
        s.explain("scores", "Factor scores are estimates (factor indeterminacy); methods differ.")
    s.explain("psych::fa(..., rotate = \"none\")", "Extraction first; the rotation follows StatExplore's rule "
              "(identity + seeded random starts, minimum criterion).")
    s.explain("P / structure", "Oblique rotations: PATTERN (regression weights) and STRUCTURE (correlations) differ; "
              "rotations are not unique and factor signs / order are arbitrary.")
    return s


def retention_route(rv: RecordView):
    s, nm = begin(rv, "edu.fa_retention", EX, "scree, parallel analysis and MAP")
    _items(s, nm, rv)
    s.add("Criteria", "ev_pca <- eigen(R, symmetric = TRUE)$values                          # PCA criterion",
          "Rr <- R; diag(Rr) <- 1 - 1 / diag(solve(R)); ev_fa <- eigen(Rr, symmetric = TRUE)$values   # SMC-reduced")
    if rv.opt("map", True):
        s.add("MAP", "ee <- eigen(R, symmetric = TRUE); map <- sapply(0:(p - 1), function(m) {",
              "  C <- if (m == 0) R else R - ee$vectors[, 1:m, drop = FALSE] %*% diag(ee$values[1:m], m) %*% "
              "t(ee$vectors[, 1:m, drop = FALSE])",
              "  Rs <- C / sqrt(outer(diag(C), diag(C))); off <- Rs[row(Rs) != col(Rs)]",
              "  c(squared = mean(off^2), fourth = mean(off^4)) })",
              "map   # Velicer MAP by m = 0..p-1 (columns)")
    if rv.opt("pa", True):
        if rv.opt("matrix", "pearson") in LATENT:
            raise RecordError("polychoric parallel analysis: use the Full reproducibility code")
        B = int(need_opt(rv, "pa_B"))
        null = need_opt(rv, "pa_null")
        q = float(rv.opt("pa_quantile", 0.95))
        stat = rv.opt("pa_stat", "quantile")
        draw = ("Y <- X; for (j in 1:p) Y[, j] <- X[sample.int(n), j]   # permute each column"
                if null == "permutation" else "Y <- matrix(rnorm(n * p), n, p)   # multivariate normal null")
        s.add("Parallel analysis",
              f"set.seed({int(need_opt(rv, 'pa_seed'))}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", "
              "sample.kind = \"Rejection\")",
              f"null <- t(sapply(1:{B}, function(b) {{ {draw}",
              "  Rb <- cor(Y); Rr <- Rb; diag(Rr) <- 1 - 1 / diag(solve(Rb))",
              "  c(eigen(Rb, symmetric = TRUE)$values, eigen(Rr, symmetric = TRUE)$values) }))",
              f"thr <- apply(null, 2, function(x) {'mean(x)' if stat == 'mean' else f'quantile(x, {num(q)}, type = 7)'})",
              "null_pca <- thr[1:p]; null_fa <- thr[(p + 1):(2 * p)]",
              "lead <- function(o, z) { k <- 0; for (i in seq_along(o)) if (o[i] > z[i]) k <- k + 1 else break; k }",
              "c(pca = lead(ev_pca, null_pca), common_factor = lead(ev_fa, null_fa))   # leading ranks above the null")
        s.explain("parallel analysis", "Suggestions only; the PCA and common-factor criteria answer different "
                  "questions. psych::fa.parallel uses a different (normal) null and gives "
                  "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD results.")
    return s


def routes(Route) -> list:
    return [Route("fa_matrix", ("F03", "F04"), EX, matrix_route, ""),
            Route("fa_pca", ("F01",), EX, pca_route, ""),
            Route("fa_retention", ("F05", "F06"), EX, retention_route, ""),
            Route("fa_efa", ("F02", "F07", "F08"), EX, efa_route, "")]
