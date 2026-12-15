# PF113 native reference (separate R session; written independently of the StatExplore R generators).
# Rscript reference.R <fixture dir> <out json>; libraries: the bundled r/library (lme4, lmerTest, pbkrtest).
args <- commandArgs(TRUE); dir <- args[1]; out <- args[2]
rd <- function(f) utils::read.csv(file.path(dir, paste0(f, ".csv")))
fits <- list(
  nested_reml = list("nested", y ~ x + w + (1 | site) + (1 | site:person), TRUE),
  nested_ml = list("nested", y ~ x + w + (1 | site) + (1 | site:person), FALSE),
  nested_as_crossed_reml = list("nested", y ~ x + w + (1 | site) + (1 | person), TRUE),
  crossed_reml = list("crossed", y ~ x + (1 | rater) + (1 | item), TRUE),
  crossed_ml = list("crossed", y ~ x + (1 | rater) + (1 | item), FALSE),
  slope_corr_reml = list("slopes", y ~ x1 + x2 + (1 + x1 | group), TRUE),
  slope_corr_ml = list("slopes", y ~ x1 + x2 + (1 + x1 | group), FALSE),
  slope_indep_reml = list("slopes", y ~ x1 + x2 + (1 + x1 || group), TRUE),
  multi_slopes_reml = list("slopes", y ~ x1 + x2 + (1 + x1 + x2 | group), TRUE),
  slopes_two_groups_reml = list("slopes", y ~ x1 + x2 + (1 + x1 | group) + (1 + x2 | clinic), TRUE),
  singular_reml = list("singular", y ~ x + (1 | g), TRUE)
)
res <- list()
for (nm in names(fits)) {
  f <- fits[[nm]]; d <- rd(f[[1]])
  for (v in intersect(c("site", "person", "rater", "item", "group", "clinic", "g"), names(d))) d[[v]] <- factor(d[[v]])
  m <- lmerTest::lmer(f[[2]], data = d, REML = f[[3]])
  s <- summary(m, ddf = "Satterthwaite")$coefficients
  r <- list(beta = as.list(lme4::fixef(m)), se = as.list(s[, "Std. Error"]), df_satt = as.list(s[, "df"]),
            logLik = as.numeric(stats::logLik(m)), sigma2 = stats::sigma(m)^2,
            vc = as.data.frame(lme4::VarCorr(m)), singular = lme4::isSingular(m))
  if (f[[3]]) { k <- summary(m, ddf = "Kenward-Roger")$coefficients
    r$df_kr <- as.list(k[, "df"]); r$se_kr <- as.list(k[, "Std. Error"]) }
  res[[nm]] <- r
}
res$versions <- list(R = R.version.string, lme4 = as.character(packageVersion("lme4")),
                     lmerTest = as.character(packageVersion("lmerTest")), pbkrtest = as.character(packageVersion("pbkrtest")))
writeLines(jsonlite::toJSON(res, auto_unbox = TRUE, digits = I(17), na = "null"), out)
