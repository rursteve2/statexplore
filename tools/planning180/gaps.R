# Gap checks in metafor (engine side): Rscript --vanilla gaps.R <handoff folder>. Output: gaps_R.csv (key,value)
suppressMessages(library(metafor)); ctl <- list(threshold=1e-10, maxiter=2000)
out <- list(); put <- function(k, v) out[[length(out)+1]] <<- data.frame(key=k, value=sprintf("%.17g", as.numeric(v)))
rd <- function(n) read.csv(file.path(commandArgs(TRUE)[1], "fixtures", paste0(n, ".csv")))
for (n in c("restraints","Z01","Z02","Z03","Z24")) for (m in c("RR","OR")) for (dr in c(TRUE, FALSE)) {
  a <- rd(n); o <- rma.mh(measure=m, ai=event_T, bi=total_T-event_T, ci=event_C, di=total_C-event_C, data=a, add=c(0,0), to=c("none","none"), drop00=c(TRUE,dr))
  k <- paste("MH", n, m, if (dr) "drop" else "keep", sep="|")
  put(paste0(k, "|b"), o$beta); put(paste0(k, "|se"), o$se); put(paste0(k, "|lo"), o$ci.lb); put(paste0(k, "|hi"), o$ci.ub); put(paste0(k, "|k"), o$k); put(paste0(k,"|k.yi"), o$k.yi)
}
d <- rd("restraints"); e <- escalc("RR", ai=event_T, n1i=total_T, ci=event_C, n2i=total_C, data=d, add=0)
for (g in c("two","three")) {
  e$g <- if (g=="two") factor(e$setting) else factor(c("a","b","c")[(seq_len(nrow(e))-1) %% 3 + 1])
  m <- rma.uni(yi, vi, mods=~g, data=e, method="REML", test="adhoc", control=ctl)
  put(paste0("SUB|",g,"|tau2"), m$tau2); put(paste0("SUB|",g,"|F"), m$QM); put(paste0("SUB|",g,"|df1"), m$QMdf[1]); put(paste0("SUB|",g,"|df2"), m$QMdf[2]); put(paste0("SUB|",g,"|p"), m$QMp)
  for (i in seq_along(m$beta)) { put(paste0("SUB|",g,"|b",i), m$beta[i]); put(paste0("SUB|",g,"|se",i), m$se[i]) }
}
for (nm in c("same","null","two","cancel")) { y <- list(same=c(.3,.3,.3),null=c(0,0,0),two=c(.2,.6),cancel=c(-.2,.2))[[nm]]
  for (t in c("adhoc","knha")) { r <- tryCatch({ m <- rma.uni(y, rep(.01,length(y)), method="REML", test=t, control=ctl); c(m$beta, m$tau2, m$se, m$I2) }, error=function(x) { message(nm, t, conditionMessage(x)); rep(NA,4) }, warning=function(w) { message(nm," ",t," WARNING: ",conditionMessage(w)); rep(NA,4)})
    for (i in 1:4) put(paste("EDGE",nm,t,c("b","tau2","se","I2")[i],sep="|"), r[i]) } }
l <- leave1out(rma.uni(yi, vi, data=e, method="REML", test="adhoc", control=ctl)); for (i in 1:12) { put(paste0("LOO|",i,"|b"), l$estimate[i]); put(paste0("LOO|",i,"|tau2"), l$tau2[i]); put(paste0("LOO|",i,"|lo"), l$ci.lb[i]) }
m <- rma.uni(yi, vi, data=e, method="REML", test="adhoc", control=ctl); put("I2|REML|metafor", m$I2); put("I2|Q", 100*max(0,1-(m$k-1)/m$QE))
r0 <- function(...) tryCatch({ rma.uni(...); "ran without an error" }, error=function(x) paste("error:", conditionMessage(x)), warning=function(w) paste("warning:", conditionMessage(w)))
cat("zero variance:", r0(c(.1,.2,.3), c(0,.01,.01), test="adhoc"), "\n"); cat("missing yi:", r0(c(NA,.2,.3), c(.01,.01,.01)), "\n"); x1 <- rep(1,3)
cat("constant moderator:", r0(c(.1,.2,.3), rep(.01,3), mods=~x1), "\n"); cat("k=1 random:", r0(.1, .01), "\n")
write.csv(do.call(rbind, out), "gaps_R.csv", row.names=FALSE, quote=FALSE)
