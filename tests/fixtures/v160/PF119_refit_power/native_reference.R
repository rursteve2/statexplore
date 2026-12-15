# PF119 native reference (v1.6.0, workstream H). Written independently of StatExplore's simulation code: it
# implements the pinned draw order (docs/v1.6.0/WS_POWER_NOTES.md section 1.1) from its text, fits every replicate with
# direct package calls (lmerTest / lme4 / ordinal / geepack) and classifies the fits by the pinned rules (section 1.3).
# No StatExplore import, no StatExplore output is read.
#
# Usage: Rscript native_reference.R <designs.json> <out_dir> <scenario> [from] [to]
# Output: <out_dir>/native_<scenario>.csv (appended per replicate: resumable), first 3 replicate datasets as CSV.
args <- commandArgs(trailingOnly = TRUE)
des <- jsonlite::fromJSON(args[1], simplifyVector = FALSE)
out <- args[2]; scen <- args[3]
S <- des$scenarios[[scen]]; stopifnot(!is.null(S))
R <- S$R; from <- if (length(args) >= 4) as.integer(args[4]) else 1L; to <- if (length(args) >= 5) as.integer(args[5]) else R
alpha <- des$alpha
dir.create(out, showWarnings = FALSE, recursive = TRUE)
num <- function(x) as.numeric(unlist(x))

stream_of <- function(seed, i) {
  RNGkind("L'Ecuyer-CMRG"); set.seed(seed); s <- .Random.seed
  for (k in seq_len(i)) s <- parallel::nextRNGStream(s)
  s
}

# ---------------- generator (pinned order) ----------------
gen <- function(D) {
  b <- D$beta; fam <- D$family; G <- do.call(rbind, lapply(D$G, num)); q <- ncol(G)
  times <- num(D$times); has_t <- length(times) > 0
  if (D$structure == "two_level") {
    J <- sum(num(D$arms)); arm <- rep(c(0, 1), num(D$arms))
    m <- if (has_t) rep(length(times), J) else rep(num(D$sizes), length.out = J)
    unit <- rep(seq_len(J), m); occ <- unlist(lapply(m, seq_len))
    d <- data.frame(cluster = unit, trt = arm[unit], occ = occ)
    l3 <- NULL
  } else if (D$structure == "three_level") {
    K <- D$sites; C <- D$clusters_per_site; J <- K * C
    site_of <- rep(seq_len(K), each = C)
    m <- rep(num(D$sizes), length.out = J)
    unit <- rep(seq_len(J), m); occ <- unlist(lapply(m, seq_len))
    # arms count units at the assignment level (sites when assign_level = 3, clusters when 2), by position
    trt <- if (D$assign_level == 3) rep(c(0, 1), num(D$arms))[site_of[unit]] else rep(c(0, 1), num(D$arms))[unit]
    d <- data.frame(site = site_of[unit], cluster = unit, trt = trt, occ = occ)
  } else {  # crossed
    Sn <- sum(num(D$arms)); B <- D$items; Rr <- D$reps; J <- Sn
    g <- expand.grid(r = seq_len(Rr), item = seq_len(B), subject = seq_len(Sn))
    d <- data.frame(subject = g$subject, item = g$item, trt = rep(c(0, 1), num(D$arms))[g$subject], occ = 1L)
    unit <- d$subject
  }
  N <- nrow(d)
  d$time <- if (has_t) times[d$occ] else 0
  # 2. level-3 effects
  v3 <- if (D$structure == "three_level") rnorm(K) * D$sd3 else NULL
  # 3. level-2 effects
  Zu <- matrix(rnorm(J * q), J, q); U <- Zu %*% chol(G)
  # 4. crossed item effects
  w <- if (D$structure == "crossed") rnorm(D$items) * D$sd_item else NULL
  # 5. covariate
  if (isTRUE(D$covariate)) d$x <- rnorm(N)
  # 6. exposure
  if (!is.null(D$exposure)) d$exposure <- runif(N, num(D$exposure)[1], num(D$exposure)[2])
  eta <- b$intercept + b$trt * d$trt + b$time * d$time + b$trt_time * d$trt * d$time +
    (if (isTRUE(D$covariate)) b$x * d$x else 0) + U[unit, 1] + (if (q == 2) U[unit, 2] * d$time else 0)
  if (!is.null(v3)) eta <- eta + v3[d$site]
  if (!is.null(w)) eta <- eta + w[d$item]
  off <- if (!is.null(D$exposure)) log(d$exposure) else 0
  # 7. outcome
  if (fam == "gaussian") {
    z <- rnorm(N); rho <- if (is.null(D$rho)) 0 else D$rho; sg <- D$sigma; e <- numeric(N)
    for (r in seq_len(N)) e[r] <- if (d$occ[r] == 1 || rho == 0) sg * z[r] else rho * e[r - 1] + sg * sqrt(1 - rho^2) * z[r]
    d$y <- eta + e
  } else if (fam == "binomial") d$y <- rbinom(N, 1, plogis(eta))
  else if (fam == "poisson") d$y <- rpois(N, exp(eta + off))
  else if (fam == "nb2") d$y <- rnbinom(N, size = D$theta, mu = exp(eta + off))
  else if (fam == "ordinal") { ys <- eta + qlogis(runif(N)); tau <- num(D$thresholds)
    d$y <- 1L + vapply(ys, function(v) sum(v > tau), 0L) }
  # 8. attrition (both uniforms always drawn)
  ud <- runif(N); ui <- runif(N); A <- D$attrition
  h <- if (is.null(A$dropout)) 0 else A$dropout; ma <- A$mar_a; mb <- A$mar_b; pint <- if (is.null(A$intermittent)) 0 else A$intermittent
  miss <- rep(FALSE, N); dropped <- FALSE
  for (r in seq_len(N)) {
    if (d$occ[r] == 1) { dropped <- FALSE; next }
    if (!dropped) {
      hr <- if (!is.null(ma)) plogis(ma + mb * d$y[r - 1]) else h
      if (ud[r] < hr) dropped <- TRUE
    }
    if (dropped || ui[r] < pint) miss[r] <- TRUE
  }
  d$y[miss] <- NA
  d
}

# ---------------- independent fit + pinned classification ----------------
singular_G <- function(mats, tol = 1e-4) any(vapply(mats, function(g) { g <- as.matrix(g); sd <- sqrt(pmax(diag(g), 0))
  ev <- eigen(g, symmetric = TRUE, only.values = TRUE)$values; any(sd < tol) || (length(ev) > 1 && min(ev) / max(ev) < tol^2) }, FALSE))
lme4_status <- function(m) {
  oi <- m@optinfo; msg <- as.character(unlist(oi$conv$lme4$messages))
  ok <- isTRUE(oi$conv$opt == 0) && !any(!grepl("singular", msg))
  vc <- lme4::VarCorr(m); mats <- lapply(vc, function(x) { x <- as.matrix(x); attr(x, "stddev") <- NULL; attr(x, "correlation") <- NULL; x })
  list(ok = ok, singular = singular_G(mats))
}
fit_one <- function(d, A, fam) {
  d <- d[!is.na(d$y), , drop = FALSE]
  tr <- A$target_r
  res <- tryCatch({
    if (A$engine == "gee") {
      d$cluster <- factor(d$cluster); d <- d[order(d$cluster), ]
      m <- geepack::geeglm(y ~ trt, id = cluster, data = d, family = stats::binomial(), corstr = A$corstr)
      co <- summary(m)$coefficients
      list(status = "valid", singular = FALSE, est = co[tr, "Estimate"], p = stats::pchisq(co[tr, "Wald"], 1, lower.tail = FALSE))
    } else {
      fx <- paste(vapply(A$fixed, function(t) paste(unlist(t), collapse = ":"), ""), collapse = " + ")
      # grouping factors as the pinned structured-model convention builds them (WS_MIXED_NOTES: one prepared factor
      # per block from the ID labels as text; a nested block's factor is the path joined by " / "); the level order
      # matters numerically for clmm / glmer (amendment A1, README)
      rr <- character()
      for (blk in A$random) {
        g <- unlist(blk$group); sl <- unlist(blk$slopes)
        inner <- paste(c("1", sl), collapse = " + ")
        paths <- if (isTRUE(blk$nested)) lapply(seq_along(g), function(k) g[seq_len(k)]) else list(g)
        for (pth in paths) {
          nm <- paste0("g_", paste(pth, collapse = "_"))
          d[[nm]] <- factor(do.call(paste, c(lapply(pth, function(v) as.character(d[[v]])), sep = " / ")))
          rr <- c(rr, sprintf("(%s | %s)", inner, nm))
        }
      }
      off <- if (isTRUE(A$offset)) " + offset(log(exposure))" else ""
      f <- stats::as.formula(paste("y ~", fx, off, "+", paste(rr, collapse = " + ")))
      if (fam == "gaussian") {
        m <- lmerTest::lmer(f, data = d, REML = identical(A$method, "REML"))
        st <- lme4_status(m)
        ddf <- if (identical(A$inference, "kenward_roger")) "Kenward-Roger" else "Satterthwaite"
        co <- summary(m, ddf = ddf)$coefficients
        tt <- co[tr, "Estimate"] / co[tr, "Std. Error"]
        list(status = if (st$ok) "valid" else "failed:nonconvergence", singular = st$singular, est = co[tr, "Estimate"],
             p = 2 * stats::pt(abs(tt), co[tr, "df"], lower.tail = FALSE))
      } else if (fam == "ordinal") {
        d$y <- factor(d$y, levels = sort(unique(d$y)), ordered = TRUE)
        m <- ordinal::clmm(f, data = d, link = "logit", nAGQ = 1L)
        ok <- isTRUE(m$optRes$convergence == 0)
        se <- sqrt(diag(as.matrix(stats::vcov(m))))[tr]
        vc <- ordinal::VarCorr(m); mats <- lapply(vc, function(x) { x <- as.matrix(x); attr(x, "stddev") <- NULL; x })
        list(status = if (ok) "valid" else "failed:nonconvergence", singular = singular_G(mats), est = m$beta[[tr]],
             p = 2 * stats::pnorm(abs(m$beta[[tr]] / se), lower.tail = FALSE))
      } else {
        if (fam == "binomial") {
          sep <- stats::glm(y ~ trt, family = stats::binomial(), data = d, method = detectseparation::detect_separation)
          if (isTRUE(sep$outcome)) return(list(status = "failed:refused:l05.binary.separation", singular = NA, est = NA, p = NA))
        }
        tolfit <- function(f2) tryCatch(f2(lme4::glmerControl(tolPwrss = 1e-12)), error = function(e) {
          if (!grepl("PIRLS|pwrss", conditionMessage(e))) stop(e); f2(lme4::glmerControl()) })
        m <- if (fam == "nb2") tolfit(function(ctl) lme4::glmer.nb(f, data = d, control = ctl)) else
          tolfit(function(ctl) lme4::glmer(f, data = d, family = if (fam == "binomial") stats::binomial() else stats::poisson(),
                                            nAGQ = 1L, control = ctl))
        st <- lme4_status(m)
        if (fam == "nb2" && lme4::getME(m, "glmer.nb.theta") > 1e4)
          return(list(status = "failed:refused:l04.nb2.poisson_boundary", singular = st$singular, est = NA, p = NA))
        b <- lme4::fixef(m)[[tr]]; se <- sqrt(diag(as.matrix(stats::vcov(m))))[[tr]]
        list(status = if (st$ok) "valid" else "failed:nonconvergence", singular = st$singular, est = b,
             p = 2 * stats::pnorm(abs(b / se), lower.tail = FALSE))
      }
    }
  }, error = function(e) list(status = "failed:error", singular = NA, est = NA, p = NA, msg = conditionMessage(e)))
  if (res$status == "valid" && !is.finite(res$p)) res$status <- "failed:nonestimable"
  res
}

fn <- file.path(out, paste0("native_", scen, ".csv"))
if (!file.exists(fn)) cat("rep,h1,h2,n_obs,status,singular,estimate,p,reject,message\n", file = fn)
for (i in from:to) {
  .Random.seed <- stream_of(S$seed, i)
  d <- gen(S$dgp)
  if (i <= 3) utils::write.csv(d, file.path(out, sprintf("data_%s_rep%d.csv", scen, i)), row.names = FALSE)
  y <- d$y; h1 <- sum(y, na.rm = TRUE); h2 <- sum(y * seq_along(y), na.rm = TRUE); nobs <- sum(!is.na(y))
  r <- suppressWarnings(suppressMessages(fit_one(d, S$analysis, S$dgp$family)))
  rej <- if (r$status == "valid") as.integer(r$p < alpha) else 0L
  msg <- if (is.null(r$msg)) "" else gsub("[,\r\n\"]", " ", substr(r$msg, 1, 200))
  cat(sprintf("%d,%s,%s,%d,%s,%s,%s,%s,%d,%s\n", i, sprintf("%.17g", h1), sprintf("%.17g", h2), nobs, r$status,
              if (is.na(r$singular)) "NA" else as.integer(r$singular), sprintf("%.17g", r$est), sprintf("%.17g", r$p), rej, msg),
      file = fn, append = TRUE)
}
cat(scen, from, to, "done\n")
