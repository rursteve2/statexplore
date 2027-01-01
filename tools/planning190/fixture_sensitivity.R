library(survival); options(digits=15)
d <- read.csv("fixtures/admissions.csv"); S <- function(d,t) coxph(Surv(day,status==1)~group,d,ties=t)
for (t in c("efron","breslow","exact")) { f<-S(d,t); cat("admissions",t,coef(f),"loglik",f$loglik[2],"se",sqrt(vcov(f)),"\n") }
cat("day 4 risk set by group:",table(d$group[d$day>=4]),"events by group:",table(d$group[d$day==4&d$status==1]),"\n")
d2 <- d; d2$group[d2$id==6] <- 1   # both tied events in group 1
for (t in c("efron","breslow")) { f<-S(d2,t); cat("id 6 moved to group 1:",t,coef(f),"loglik",f$loglik[2],"\n") }
# tie-breaking proof for a second fixture: direct score root, no survival package
sc <- function(b,d,efron) { v<-0; for(u in unique(d$day[d$status==1])) { m<-d$day==u&d$status==1; r<-d$day>=u; w<-exp(b*d$group); D<-sum(m)
  v<-v+sum(d$group[m]); for(q in 0:(D-1)) { f<-if(efron) q/D else 0; v<-v-(sum(w[r]*d$group[r])-f*sum(w[m]*d$group[m]))/(sum(w[r])-f*sum(w[m])) } }; v }
for (e in c(TRUE,FALSE)) cat("own score root, id 6 moved:",if(e)"efron" else "breslow",uniroot(sc,c(-10,10),d=d2,efron=e,tol=1e-13)$root,"\n")
n1 <- survdiff(Surv(day,status==1)~group,d); cat("log-rank",n1$chisq,"O",n1$obs,"E",n1$exp,"p",1-pchisq(n1$chisq,1),"\n")
s <- read.csv("fixtures/screen.csv")
for (k in c("scoreA","scoreB")) { x<-s[[k]]; cu<-sort(unique(x)); J<-sapply(cu,function(c) mean(x[s$reference==1]>=c)-mean(x[s$reference==0]>=c)); cat(k,"max J",max(J),"at",cu[abs(J-max(J))<1e-12],"\n") }
n <- read.csv("fixtures/nurses.csv"); cat("nurses zeros",sum(n$count==0),"of",nrow(n),"max",max(n$count),"rate ratio",with(n,(sum(count[group==1])/sum(hours[group==1]))/(sum(count[group==0])/sum(hours[group==0]))),"\n")
