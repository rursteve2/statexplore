# Supplementary comparison with base R + survival only (pscl and pROC are not installed here). No downloads.
# Count models: own likelihoods in R (optim + analytic-free numDeriv-style check); DeLong: own code from the published formula.
library(survival); library(MASS)
target <- read.csv("reference/targets.csv"); v <- numeric(); how <- character()
put <- function(k, x, m) { v[k] <<- as.numeric(x); how[k] <<- m }
d <- read.csv("fixtures/admissions.csv"); steps <- read.csv("reference/steps.csv")
km <- survfit(Surv(day,status==1)~1,d); aj <- survfit(Surv(day,factor(status,levels=0:2))~1,d)
chk <- c(days=all(km$time==steps$day), risk=all(km$n.risk==steps$risk), km=max(abs(km$surv-steps$net_KM))<1e-10,
 cif1=max(abs(aj$pstate[,2]-steps$CIF_restraint))<1e-10, cif2=max(abs(aj$pstate[,3]-steps$CIF_discharge))<1e-10,
 free=max(abs(aj$pstate[,1]-steps$event_free))<1e-10, sum1=max(abs(rowSums(aj$pstate)-1))<1e-12)
print(chk); stopifnot(all(chk))
put("net_KM",tail(km$surv,1),"survival::survfit"); put("CIF",tail(aj$pstate[,2],1),"survival::survfit (Aalen-Johansen)")
put("logrank",survdiff(Surv(day,status==1)~group,d)$chisq,"survival::survdiff")
put("cox_logHR",coef(coxph(Surv(day,status==1)~group,d,ties="efron",control=coxph.control(eps=1e-12,iter.max=100)))[1],"survival::coxph efron")
n <- read.csv("fixtures/nurses.csv")
for (i in 0:1) put(paste0("rate",i), with(n[n$group==i,],100*sum(count)/sum(hours)),"arithmetic")
y <- n$count; off <- log(n$hours/100); X <- cbind(1,n$group)
# zero part and truncated part fitted separately for hurdle models (the likelihood factorises); joint for zero-inflated
grad <- function(f,p,h=1e-5) sapply(seq_along(p),function(i){e<-replace(0*p,i,h);(f(p-2*e)-8*f(p-e)+8*f(p+e)-f(p+2*e))/(12*h)})
mle <- function(f, starts) { fits <- lapply(starts,function(s){ o<-list(par=s)
   for(k in 1:6) o<-optim(o$par,f,gr=function(p)grad(f,p),method="BFGS",control=list(reltol=1e-16,maxit=2000)); o})
  vals <- sapply(fits,`[[`,"value"); stopifnot(diff(range(vals))<1e-7); b <- fits[[which.min(vals)]]; b$g <- max(abs(grad(f,b$par))); stopifnot(b$g<1e-3); b }
ld <- function(y,mu,th) if (is.null(th)) dpois(y,mu,log=TRUE) else dnbinom(y,size=th,mu=mu,log=TRUE)
for (nb in c(FALSE,TRUE)) {
  zi <- function(p){ mu<-exp(off+X%*%p[1:2]); th<-if(nb) exp(p[5]) else NULL; pz<-plogis(X%*%p[3:4])
    -sum(ifelse(y==0,log(pz+(1-pz)*exp(ld(0*y,mu,th))),log1p(-pz)+ld(y,mu,th))) }
  s <- lapply(c(-1,.7),function(j) c(.5,-.2,j,0,if(nb) .5)); o <- mle(zi,s); k <- if(nb)"zinb" else "zip"; m <- "own likelihood, optim BFGS"
  for(j in 1:4) put(paste0(k,c("_count0","_count1","_zero0","_zero1"))[j],o$par[j],m); if(nb) put("zinb_logtheta",o$par[5],m); put(paste0(k,"_ll"),-o$value,m)
  pos <- y>0; tr <- function(p){ mu<-exp(off+X%*%p[1:2])[pos]; th<-if(nb) exp(p[3]) else NULL
    -sum(ld(y[pos],mu,th)-log(-expm1(ld(0*mu,mu,th)))) }
  o <- mle(tr,lapply(c(.5,.9),function(a) c(a,-.4,if(nb) .5))); g <- glm(pos~n$group,family=binomial,control=glm.control(epsilon=1e-14)); k <- if(nb)"hnb" else "hp"
  put(paste0(k,"_count0"),o$par[1],"own truncated likelihood, optim"); put(paste0(k,"_count1"),o$par[2],"own truncated likelihood, optim")
  put(paste0(k,"_positive0"),coef(g)[1],"stats::glm binomial"); put(paste0(k,"_positive1"),coef(g)[2],"stats::glm binomial")
  if(nb) put("hnb_logtheta",o$par[3],"own truncated likelihood, optim"); put(paste0(k,"_ll"),as.numeric(logLik(g))-o$value,"glm + own truncated likelihood")
}
s <- read.csv("fixtures/screen.csv"); r <- s$reference
psi <- function(x) outer(x[r==1],x[r==0],function(a,b)(a>b)+.5*(a==b)); A<-psi(s$scoreA); B<-psi(s$scoreB); D<-A-B
put("aucA",wilcox.test(s$scoreA[r==1],s$scoreA[r==0],exact=FALSE)$statistic/64,"stats::wilcox.test W/(n1 n0)")
put("aucB",wilcox.test(s$scoreB[r==1],s$scoreB[r==0],exact=FALSE)$statistic/64,"stats::wilcox.test W/(n1 n0)")
put("paired_z",mean(D)/sqrt(var(rowMeans(D))/8+var(colMeans(D))/8),"own DeLong code")
m <- table(r,s$scoreA>=6); for(z in list(c("TP",2,2),c("FN",2,1),c("FP",1,2),c("TN",1,1))) put(z[1],m[as.integer(z[2]),as.integer(z[3])],"stats table")
se<-m[2,2]/sum(m[2,]); sp<-m[1,1]/sum(m[1,]); ar<-"arithmetic"
put("sens",se,ar);put("spec",sp,ar);put("LRpos",se/(1-sp),ar);put("LRneg",(1-se)/sp,ar)
put("PPV10",.1*se/(.1*se+.9*(1-sp)),ar);put("NPV10",.9*sp/(.9*sp+.1*(1-se)),ar)
stopifnot(setequal(names(v),target$key),length(v)==41)
target$actual <- unname(v[target$key]); target$difference <- target$actual-target$expected
target$pass <- abs(target$difference)<=target$absolute_tolerance; target$route <- unname(how[target$key])
target$independent_of_supplied_engine <- TRUE
write.csv(format(target,digits=17),"R_comparison_base.csv",row.names=FALSE,quote=TRUE)
print(target[,c("key","expected","actual","difference","absolute_tolerance","pass","route")],digits=12)
cat("pass",sum(target$pass),"of",nrow(target),"\n")
# extra reference values for planned checks (not in targets.csv)
x <- list()
km2 <- survfit(Surv(day,status==1)~1,d,conf.type="log-log"); x$km_loglog_day10 <- c(tail(km2$lower,1),tail(km2$upper,1)); x$median <- quantile(km2,.5)
b <- coxph(Surv(day,status==1)~group,d,ties="breslow"); x$cox_breslow_logHR <- coef(b)
e <- coxph(Surv(day,status==1)~group,d); x$cox_efron_se <- sqrt(vcov(e)); x$zph <- cox.zph(e)$table
fg <- finegray(Surv(day,factor(status,levels=0:2))~.,d,etype=1); f <- coxph(Surv(fgstart,fgstop,fgstatus)~group,fg,weights=fgwt); x$finegray_logSHR <- coef(f)
x$cause_specific_discharge_logHR <- coef(coxph(Surv(day,status==2)~group,d))
for(dist in c("exponential","weibull","lognormal")){w<-survreg(Surv(day,status==1)~group,d,dist=dist); x[[paste0("aft_",dist)]]<-c(coef(w),scale=w$scale,ll=w$loglik[2])}
options(digits=12); print(x)
print(sessionInfo())
