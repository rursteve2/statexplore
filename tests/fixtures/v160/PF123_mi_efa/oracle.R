.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF123 EFA oracle (independent of StatExplore): factanal varimax per completed dataset; reference = factanal of the
# mean correlation matrix; alignment by enumerating the 2 column orders x 4 sign patterns (summed Tucker congruence);
# bootstrap (B = 20) with the documented seed rule set.seed(seed + 1000 i + b), seed = 77; Rubin with df = Inf.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
m <- 4; B <- 20; seed <- 77; out <- list()
for (set in c("efa", "efa2")) {
l <- utils::read.csv(file.path(here, paste0(set, "_completions.csv")))
Xs <- lapply(1:m, function(i) as.matrix(l[l$.imp == i, paste0("q", 1:6)])); n <- nrow(Xs[[1]])
ref <- unclass(factanal(covmat = Reduce(`+`, lapply(Xs, cor)) / m, n.obs = n, factors = 2, rotation = "varimax")$loadings)
cands <- list()
for (p in list(c(1, 2), c(2, 1))) for (s1 in c(1, -1)) for (s2 in c(1, -1)) cands[[length(cands) + 1]] <- list(p = p, s = c(s1, s2))
tc <- function(a, b) sum(a * b) / sqrt(sum(a^2) * sum(b^2))
al <- function(L) { sc <- vapply(cands, function(c) { A <- L[, c$p] %*% diag(c$s); tc(A[, 1], ref[, 1]) + tc(A[, 2], ref[, 2]) }, 0)
  c <- cands[[which.max(sc)]]; A <- L[, c$p] %*% diag(c$s); list(A = A, cong = c(tc(A[, 1], ref[, 1]), tc(A[, 2], ref[, 2]))) }
fa <- function(X) { f <- factanal(X, factors = 2, rotation = "varimax"); list(L = unclass(f$loadings), u = f$uniquenesses) }
Q <- list(); U <- list()
for (i in 1:m) {
  a <- al(fa(Xs[[i]])$L); Q[[i]] <- a$A
  out[[paste0(set, ".cong.min.", i)]] <- min(a$cong)
  bs <- NULL; bad <- 0
  for (b in 1:B) { set.seed(seed + 1000L * i + b); idx <- sample.int(n, n, replace = TRUE)
    r <- tryCatch(fa(Xs[[i]][idx, ]), error = function(e) NULL)
    if (is.null(r) || any(r$u <= 0.005)) { bad <- bad + 1; next }
    ab <- al(r$L); if (min(ab$cong) < 0.9) { bad <- bad + 1; next }
    bs <- rbind(bs, as.numeric(ab$A)) }
  out[[paste0(set, ".boot_invalid.", i)]] <- bad
  U[[i]] <- matrix(apply(bs, 2, var), 6, 2)
}
for (a in 1:6) for (f in 1:2) {
  q <- vapply(Q, function(x) x[a, f], 0); u <- vapply(U, function(x) x[a, f], 0)
  qb <- mean(q); ub <- mean(u); bb <- var(q); t <- ub + (1 + 1 / m) * bb; df <- (m - 1) / ((1 + 1 / m) * bb / t)^2
  key <- paste0(set, ".q", a, ":F", f)
  out[[paste0(key, ".mean")]] <- qb; out[[paste0(key, ".ubar")]] <- ub; out[[paste0(key, ".t")]] <- t
  out[[paste0(key, ".df")]] <- df; out[[paste0(key, ".ref")]] <- ref[a, f]
}
}
vals <- vapply(out, function(x) formatC(x, digits = 17, format = "g"), "")
utils::write.csv(data.frame(key = names(out), expected = vals), file.path(here, "expected.csv"), row.names = FALSE)
cat(length(out), "values\n")
