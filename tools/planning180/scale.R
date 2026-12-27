suppressMessages(library(metafor)); set.seed(2); a <- commandArgs(TRUE)
mk <- function(k) { v <- runif(k,.005,.2); list(y=rnorm(k,.2,sqrt(v+.04)), v=v) }; ctl <- list(threshold=1e-10,maxiter=2000)
if (a[1]=="loo") for (k in c(50,100,200)) { d <- mk(k); m <- rma.uni(d$y,d$v,method="REML",test="adhoc",control=ctl); cat("leave-one-out k", k, system.time(leave1out(m))[[3]], "s\n") }
if (a[1]=="fit") for (k in c(200,500,1000)) for (me in c("EE","DL","REML")) { d <- mk(k); invisible(gc(reset=TRUE)); b <- sum(gc()[,2]); t <- system.time(rma.uni(d$y,d$v,method=me,control=ctl))[[3]]; cat("fit", me, "k", k, t, "s, peak +", round(sum(gc()[,6])-b), "MB\n") }
if (a[1]=="modes") { n <- 0; n2 <- 0; mx <- 0; worst <- 0; g <- c(0, exp(seq(log(1e-6), log(20), length.out=400)))   # is the REML likelihood always single-peaked, and does the engine find the highest peak?
  for (i in 1:1500) { k <- sample(3:8,1); v <- exp(runif(k,log(.001),log(1))); y <- rnorm(k,0,sqrt(v+sample(c(0,.05,.5),1)))
    l <- function(t) { w <- 1/(v+t); m <- sum(w*y)/sum(w); -.5*(sum(log(v+t))+log(sum(w))+sum(w*(y-m)^2)) }; L <- vapply(g,l,0); s <- sign(diff(L)); pk <- sum(diff(s) < 0) + (s[1] < 0); if (pk>1) n2 <- n2+1
    m <- tryCatch(rma.uni(y,v,method="REML",control=ctl), error=function(e) NULL, warning=function(w) NULL); if (is.null(m)) { n <- n+1; next }; gap <- max(L)-l(m$tau2); if (gap>1e-3) mx <- mx+1; worst <- max(worst,gap) }
  cat("1500 random sets, k 3-8: more than one peak", n2, "; engine error or warning", n, "; engine not on the highest peak", mx, "; largest log-likelihood gap", signif(worst,3), "\n") }
