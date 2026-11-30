l <- read.csv("E:/sx_w0_work/ref/data/SX004_Clustered_Longitudinal.csv"); l <- l[order(l$ParticipantID, l$Time), ]
s <- nlme::lme(Outcome ~ Time + Stress, random = ~1|ParticipantID, data = l, method = "ML",
  control = nlme::lmeControl(msMaxIter = 1000, tolerance = 1e-10, msTol = 1e-12, niterEM = 100))
d <- nlme::lme(Outcome ~ Time + Stress, random = ~1|ParticipantID, data = l, method = "ML")   # application: default control
f <- function(nm, x, y) cat(sprintf("%-12s maxabs %.3e maxrel %.3e\n", nm, max(abs(x-y)), max(abs(x-y)/abs(y))))
f("fixef", nlme::fixef(d), nlme::fixef(s)); f("vcov", vcov(d), vcov(s))
ts <- summary(s)$tTable; td <- summary(d)$tTable; f("se", td[,2], ts[,2]); f("t", td[,4], ts[,4])
f("sigma2", d$sigma^2, s$sigma^2); f("tau2", as.numeric(nlme::getVarCov(d)), as.numeric(nlme::getVarCov(s)))
f("logLik", as.numeric(logLik(d)), as.numeric(logLik(s)))
X <- cbind(1, seq(0,4,length.out=50), mean(l$Stress)); pd <- X %*% nlme::fixef(d); ps <- X %*% nlme::fixef(s)
f("pred", pd, ps); f("pred.se", sqrt(rowSums((X%*%vcov(d))*X)), sqrt(rowSums((X%*%vcov(s))*X)))
fv <- function(m) { v <- var(as.numeric(predict(m, level=0))); t2 <- as.numeric(nlme::getVarCov(m)); c(v/(v+t2+m$sigma^2), (v+t2)/(v+t2+m$sigma^2)) }
f("R2", fv(d), fv(s))
