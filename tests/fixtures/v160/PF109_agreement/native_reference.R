# PF109 native R reference (independent of StatExplore's generated scripts). Oracle library first on the path:
#   Rscript native_reference.R <fixture dir> <oracle lib> <bundled lib>
# irr 0.85 (kappa2, kappam.fleiss, kappam.light, kripp.alpha, kendall), irrCAC 1.4 (gwet.ac1.raw, krippen.alpha.raw),
# psych (cohen.kappa: non-null variance). Writes expected_native.csv (case, metric, value, source).
args <- commandArgs(TRUE); dir <- args[1]; .libPaths(c(args[2], args[3]))
suppressPackageStartupMessages({ library(irr); library(irrCAC); library(psych) })
out <- list(); add <- function(case, metric, value, src) out[[length(out) + 1]] <<- data.frame(case = case, metric = metric,
  value = sprintf("%.17g", as.numeric(value)), source = src)
rd <- function(f) read.csv(file.path(dir, f), colClasses = "numeric")
# A01: irr::kappa2 (value; z uses the null variance), psych::cohen.kappa (non-null var.kappa / var.weighted)
for (cs in c("k2_nominal", "k2_ordinal", "k2_skew", "k2_one_constant")) {
  d <- rd(paste0(cs, ".csv"))[, c("r1", "r2")]
  k <- irr::kappa2(d, "unweighted"); add(cs, "kappa.none.kappa", k$value, "irr::kappa2"); add(cs, "kappa.none.z", k$statistic, "irr::kappa2")
  dd <- na.omit(d)
  levs <- sort(unique(c(dd$r1, dd$r2)))
  pk <- suppressWarnings(psych::cohen.kappa(data.frame(factor(dd$r1, levs), factor(dd$r2, levs))))
  add(cs, "kappa.none.se", sqrt(pk$var.kappa), "psych::cohen.kappa")
  if (cs == "k2_ordinal") {
    k <- irr::kappa2(d, "equal"); add(cs, "kappa.linear.kappa", k$value, "irr::kappa2(equal)"); add(cs, "kappa.linear.z", k$statistic, "irr::kappa2(equal)")
    k <- irr::kappa2(d, "squared"); add(cs, "kappa.quadratic.kappa", k$value, "irr::kappa2(squared)"); add(cs, "kappa.quadratic.z", k$statistic, "irr::kappa2(squared)")
    # psych: 5 declared categories (1..5); disagreement weights (i - j)^2 / max -> quadratic
    pk5 <- psych::cohen.kappa(data.frame(factor(d$r1, 1:5), factor(d$r2, 1:5)))
    add(cs, "kappa.quadratic.kappa_psych", pk5$weighted.kappa, "psych::cohen.kappa(5 levels)")
    add(cs, "kappa.quadratic.se", sqrt(pk5$var.weighted), "psych::cohen.kappa(5 levels)")
    add(cs, "kappa.none.se_psych5", sqrt(pk5$var.kappa), "psych::cohen.kappa(5 levels)")
  }
}
# A02
m <- rd("m_nominal.csv")[, -1]
f <- irr::kappam.fleiss(m, detail = TRUE); add("m_nominal", "fleiss.kappa", f$value, "irr::kappam.fleiss")
add("m_nominal", "fleiss.z", f$statistic, "irr::kappam.fleiss")
for (j in 1:3) add("m_nominal", paste0("fleiss.category", j), f$detail[j, "Kappa"], "irr::kappam.fleiss(detail)")
add("m_nominal", "light.kappa", irr::kappam.light(m)$value, "irr::kappam.light")
g <- irrCAC::gwet.ac1.raw(m, categ.labels = 1:3)$est
add("m_nominal", "gwet.none.ac", g$coeff.val, "irrCAC (rounded 5 dp)"); add("m_nominal", "gwet.none.pa", g$pa, "irrCAC"); add("m_nominal", "gwet.none.pe", g$pe, "irrCAC")
# A03
mm <- as.matrix(rd("m_missing.csv")[, -1])
for (meth in c("nominal", "ordinal", "interval")) add("m_missing", paste0("kripp.", meth, ".alpha"), irr::kripp.alpha(t(mm), meth)$value, "irr::kripp.alpha")
for (w in c("unweighted", "linear", "quadratic", "ordinal")) {
  key <- if (w == "unweighted") "none" else w
  g <- irrCAC::gwet.ac1.raw(mm[rowSums(!is.na(mm)) > 0, ], weights = w, categ.labels = 1:4)$est
  add("m_missing", paste0("gwet.", key, ".pa"), g$pa, "irrCAC::gwet.ac1.raw"); add("m_missing", paste0("gwet.", key, ".pe"), g$pe, "irrCAC::gwet.ac1.raw")
  add("m_missing", paste0("gwet.", key, ".ac"), (g$pa - g$pe) / (1 - g$pe), "irrCAC pa/pe (unrounded)")
  add("m_missing", paste0("gwet.", key, ".se_5dp"), g$coeff.se, "irrCAC (rounded 5 dp)")
}
k11 <- as.matrix(rd("kripp2011.csv")[, -1])
for (meth in c("nominal", "ordinal", "interval", "ratio")) add("kripp2011", paste0("kripp.", meth, ".alpha"), irr::kripp.alpha(t(k11), meth)$value, "irr::kripp.alpha")
ka <- irrCAC::krippen.alpha.raw(k11)$est; add("kripp2011", "kripp.nominal.alpha_irrCAC", ka$coeff.val, "irrCAC::krippen.alpha.raw (rounded 5 dp)")
# A04
for (cs in c("kendall_noties", "kendall_ties")) {
  d <- rd(paste0(cs, ".csv"))[, -1]
  k <- irr::kendall(d, correct = TRUE); add(cs, "kendall.W", k$value, "irr::kendall(correct)"); add(cs, "kendall.chi_square", k$statistic, "irr::kendall(correct)")
  add(cs, "kendall.p", k$p.value, "irr::kendall(correct)")
  k0 <- irr::kendall(d, correct = FALSE); add(cs, "kendall.W_uncorrected", k0$value, "irr::kendall")
}
res <- do.call(rbind, out)
write.csv(res, file.path(dir, "expected_native.csv"), row.names = FALSE, quote = FALSE)
cat(nrow(res), "native values\n")
