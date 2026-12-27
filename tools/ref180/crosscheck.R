# Engine side of the comparison: metafor on the same inputs. Never used to write a reference.
# Rscript --vanilla crosscheck.R <library folders, comma separated> <tests/fixtures/v180> <output csv>
arg <- commandArgs(TRUE); .libPaths(c(strsplit(arg[1], ",")[[1]], .libPaths())); suppressMessages(library(metafor))
ctl <- list(threshold=1e-10, maxiter=2000); keys <- character(); vals <- numeric(); notes <- character()
put <- function(k, v) { keys <<- c(keys, k); vals <<- c(vals, as.numeric(v)) }
rd <- function(f) read.csv(file.path(arg[2], "inputs", paste0(f, ".csv")), na.strings=c("", "NA"))
run <- function(key, expr) withCallingHandlers(tryCatch(expr, error=function(e) { notes <<- c(notes, paste0(key, " ERROR: ", conditionMessage(e))); NULL }),
  warning=function(w) { notes <<- c(notes, paste0(key, " warning: ", conditionMessage(w))); invokeRestart("muffleWarning") })
eff <- function(d, m, half) run(paste("escalc", m), eff0(d, m, half))
eff0 <- function(d, m, half) {
  if (m %in% c("GEN", "GENLOG")) { if (is.null(d$vi)) d$vi <- d$se^2; return(d) }
  if (m %in% c("MD", "SMD")) return(escalc(m, m1i=mean_T, sd1i=sd_T, n1i=n_T, m2i=mean_C, sd2i=sd_C, n2i=n_C, vtype="LS", data=d))
  a <- as.numeric(d$event_T); b <- d$total_T - a; c <- as.numeric(d$event_C); e <- d$total_C - c
  if (half) { x <- escalc(m, ai=a, bi=b, ci=c, di=e, add=0); bad <- (!is.finite(x$yi) | !is.finite(x$vi) | x$vi == 0) & !(a == 0 & c == 0) & !(b == 0 & e == 0)
    a <- a + bad/2; b <- b + bad/2; c <- c + bad/2; e <- e + bad/2 }
  x <- escalc(m, ai=a, bi=b, ci=c, di=e, add=0); d$yi <- as.numeric(x$yi); d$vi <- as.numeric(x$vi); d
}
fits <- function(key, yi, vi, meth, level) {
  for (t in if (meth == "CE") "z" else c("adhoc", "knha", "z")) {
    m <- run(key, rma.uni(yi, vi, method=if (meth == "CE") "EE" else meth, test=t, level=as.numeric(level), control=ctl)); if (is.null(m)) next
    n <- c(z="normal", adhoc="modified_kh", knha="plain_kh")[[t]]; p <- function(k, v) put(paste(key, n, k, sep="/"), v)
    p("se", m$se); p("ci_lower", m$ci.lb); p("ci_upper", m$ci.ub); p("p", m$pval)
    if (meth != "CE" && m$k >= 5) { h <- qt(1 - (1 - as.numeric(level)/100)/2, m$k - 2) * sqrt(m$tau2 + m$se^2); p("prediction_lower", m$beta - h); p("prediction_upper", m$beta + h) }
    if (t %in% c("z", "adhoc")) { put(paste0(key, "/estimate"), m$beta); put(paste0(key, "/tau2"), m$tau2); put(paste0(key, "/Q"), m$QE); put(paste0(key, "/p_Q"), m$QEp)
      w <- weights(m)/100; for (i in seq_len(min(length(w), 30))) put(paste0(key, "/weights/", i), w[i]) }
    if (t == "z") put(paste0(key, "/se_classic"), m$se)
    if (t == "z" && meth == "REML") put(paste0(key, "/loglik"), m$fit.stats["ll", "REML"])
  }
}
cases <- read.csv(file.path(arg[2], "reference", "cases.csv"), colClasses="character")
for (i in seq_len(nrow(cases))) { z <- cases[i, ]; if (z$file == "FX180-scale_1000" && z$method == "DL") next
  d <- rd(z$file); e <- eff(d, z$measure, z$policy == "half"); e <- e[match(strsplit(z$included, ";")[[1]], d$study), ]; fits(paste0("pools/", z$case), e$yi, e$vi, z$method, z$level) }
for (s in c("restraints|RR|REML", "restraints|RR|CE", "restraints|RR|DL", "restraints|OR|REML", "FX180-k5|GEN|REML", "FX180-k5|GEN|CE", "FX180-k3|GEN|REML", "continuous|MD|REML", "FX180-peaks_right_higher|GEN|REML")) {
  u <- strsplit(s, "|", fixed=TRUE)[[1]]; e <- eff(rd(u[1]), u[2], FALSE)
  for (i in seq_len(nrow(e))) fits(paste0("leave_one_out/", s, "/", e$study[i]), e$yi[-i], e$vi[-i], u[3], "95") }
fmh <- c("restraints", "Z01", "Z02", "Z03", "Z24", paste0("FX180-", c("all_event_arm", "all_vs_none", "zero_comparator", "sparse_mixed", "large_counts", "mh_no_comparator_events", "mh_no_treated_events", "mh_or_only_refused", "all_double_zero")))
for (f in fmh) for (m in c("RR", "OR")) for (rule in c("primary", "with_all_event_studies")) {
  d <- rd(f); al <- d$event_T == d$total_T & d$event_C == d$total_C; ze <- d$event_T == 0 & d$event_C == 0
  if (rule != "primary" && (m == "OR" || !any(al))) next
  d <- d[!ze & !(al & rule == "primary"), ]; key <- paste0("mantel_haenszel/", f, "|", m, "|", rule); if (!nrow(d)) next
  d[] <- lapply(d, function(x) if (is.numeric(x)) as.numeric(x) else x)
  o <- run(key, rma.mh(measure=m, ai=event_T, bi=total_T-event_T, ci=event_C, di=total_C-event_C, data=d, add=c(0,0), to=c("none","none"), drop00=c(FALSE,FALSE), correct=FALSE))
  if (!is.null(o)) { put(paste0(key, "/estimate"), o$beta); put(paste0(key, "/se"), o$se); put(paste0(key, "/ci_lower"), o$ci.lb); put(paste0(key, "/ci_upper"), o$ci.ub); put(paste0(key, "/p"), o$pval) } }
reg <- function(key, yi, vi, X) { m <- run(key, rma.uni(yi, vi, mods=X, method="REML", test="adhoc", control=ctl)); if (is.null(m)) return()
  put(paste0(key, "/tau2"), m$tau2); put(paste0(key, "/QE"), m$QE); put(paste0(key, "/omnibus/F"), m$QM); put(paste0(key, "/omnibus/df1"), m$QMdf[1]); put(paste0(key, "/omnibus/df2"), m$QMdf[2]); put(paste0(key, "/omnibus/p"), m$QMp)
  for (i in seq_along(m$beta)) for (q in c("estimate", "se", "ci_lower", "ci_upper", "p")) put(paste0(key, "/coef", i, "/", q), switch(q, estimate=m$beta[i], se=m$se[i], ci_lower=m$ci.lb[i], ci_upper=m$ci.ub[i], p=m$pval[i])) }
g <- rd("generic"); g$vi <- g$se^2
reg("moderators/generic", g$yi, g$vi, g$moderator); reg("moderators/generic, moderator + 10", g$yi, g$vi, g$moderator + 10); reg("moderators/generic, moderator x (-1)", g$yi, g$vi, -g$moderator); reg("moderators/generic, moderator x 1000", g$yi, g$vi, 1000*g$moderator)
h <- rd("FX180-moderator_missing_1"); h <- h[!is.na(h$moderator), ]; reg("moderators/one moderator value missing", h$yi, h$se^2, h$moderator)
grp <- function(key, e, f, first=NULL) { f <- as.character(f); ok <- !is.na(f); lv <- sort(unique(f[ok])); if (!is.null(first)) lv <- c(first, setdiff(lv, first)); reg(paste0("moderators/", key), e$yi[ok], e$vi[ok], sapply(lv[-1], function(l) as.numeric(f[ok] == l))) }
r <- rd("restraints"); rr <- eff(r, "RR", FALSE); or <- eff(r, "OR", FALSE); t3 <- eff(rd("FX180-three_groups"), "GEN", FALSE); t2 <- eff(rd("FX180-two_groups_missing"), "GEN", FALSE); t1 <- eff(rd("FX180-group_of_one"), "GEN", FALSE)
grp("restraints RR by setting", rr, r$setting); grp("restraints RR by setting, reference General", rr, r$setting, "General"); grp("restraints OR by setting", or, r$setting)
grp("restraints RR, rows a b c a b c ... (arithmetic only: 12 studies, 20 needed)", rr, rep(c("a", "b", "c"), 4)); grp("three groups", t3, t3$group); grp("three groups, reference Hospital", t3, t3$group, "Hospital")
grp("two groups, two labels missing", t2, t2$group); grp("one group with one study (test refused)", t1, t1$group)
eg <- function(key, yi, vi) { m <- run(key, regtest(yi, vi, model="lm", predictor="sei")); s <- summary(lm(I(yi/sqrt(vi)) ~ I(1/sqrt(vi))))$coef; key <- paste0("egger/", key)
  put(paste0(key, "/intercept"), s[1,1]); put(paste0(key, "/slope"), s[2,1]); put(paste0(key, "/intercept_se"), s[1,2]); put(paste0(key, "/slope_se"), s[2,2]); put(paste0(key, "/p"), s[1,4]); put(paste0(key, "/statistic"), m$zval) }
eg("generic", g$yi, g$vi); eg("generic, first 10 studies", g$yi[1:10], g$vi[1:10]); md <- eff(rd("FX180-md12"), "MD", FALSE); eg("raw mean differences, 12 studies", md$yi, md$vi)
for (z in c("1.959963984540054", "10", "38", "40", "100", "1000")) put(paste0("tails/normal, two-sided|", z, "/ln_p"), log(2) + pnorm(-as.numeric(z), log.p=TRUE))
for (s in c("800|1", "1500|3", "3000|11", "50000|999")) { u <- as.numeric(strsplit(s, "|", fixed=TRUE)[[1]]); put(paste0("tails/chi-square upper|", s, "/ln_p"), pchisq(u[1], u[2], lower.tail=FALSE, log.p=TRUE)) }
for (s in c("50|10", "1000000|10", "100|200", "1e80|5", "12.706204736174698|1")) { u <- as.numeric(strsplit(s, "|", fixed=TRUE)[[1]]); put(paste0("tails/t, two-sided|", s, "/ln_p"), log(2) + pt(-u[1], u[2], log.p=TRUE)) }
for (s in c("5000|2|21", "1e40|2|21", "400|3|996")) { u <- as.numeric(strsplit(s, "|", fixed=TRUE)[[1]]); put(paste0("tails/F upper|", s, "/ln_p"), pf(u[1], u[2], u[3], lower.tail=FALSE, log.p=TRUE)) }
for (n in c("restraints|RR", "restraints|OR", "restraints|RD", "continuous|MD", "continuous|SMD", "FX180-md12|MD", "FX180-md12|SMD", "FX180-smd_df|MD", "FX180-smd_df|SMD", "FX180-large_counts|OR", "FX180-large_counts|RR")) {
  u <- strsplit(n, "|", fixed=TRUE)[[1]]; e <- eff(rd(u[1]), u[2], FALSE); for (i in seq_len(nrow(e))) { put(paste0("effects/", n, "|none/", e$study[i], "/yi"), e$yi[i]); put(paste0("effects/", n, "|none/", e$study[i], "/vi"), e$vi[i]) } }
write.table(data.frame(key=keys, value=sprintf("%.17g", vals)), arg[3], sep="\t", row.names=FALSE, quote=FALSE)
cat(R.version.string, "metafor", as.character(packageVersion("metafor")), "\n"); cat(length(keys), "values\n"); cat(unique(notes), sep="\n")
