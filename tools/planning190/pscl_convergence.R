suppressMessages(library(pscl)); options(digits = 12)
d <- read.csv("fixtures/nurses.csv"); t <- read.csv("reference/targets.csv"); e <- setNames(t$expected, t$key)
want <- e[c("zinb_count0","zinb_count1","zinb_zero0","zinb_zero1","zinb_logtheta")]
f <- count ~ group + offset(log(hours/100)) | group
show <- function(n, m) { v <- c(coef(m), log(m$theta)); cat(sprintf("%-34s max|diff| %.2e  ll %.10f conv %s\n", n, max(abs(v - want)), logLik(m), m$converged)) }
for (r in c(1e-8, 1e-13, 1e-16)) show(paste("BFGS reltol", r), zeroinfl(f, data = d, dist = "negbin", control = zeroinfl.control(reltol = r, maxit = 5000)))
m <- zeroinfl(f, data = d, dist = "negbin", control = zeroinfl.control(reltol = 1e-13, maxit = 3000))
for (i in 1:3) { m <- zeroinfl(f, data = d, dist = "negbin", control = zeroinfl.control(reltol = 1e-16, maxit = 5000, start = list(count = coef(m, "count"), zero = coef(m, "zero"), theta = m$theta))); show(paste("restart", i), m) }
# Newton steps on the full likelihood from the pscl solution
X <- cbind(1, d$group); o <- log(d$hours/100); y <- d$count
nll <- function(p) { mu <- exp(o + X %*% p[1:2]); th <- exp(p[5]); z <- X %*% p[3:4]
  -sum(ifelse(y == 0, log(plogis(z) + plogis(-z) * dnbinom(0, size = th, mu = mu)), plogis(z, lower.tail = FALSE, log.p = TRUE) + dnbinom(y, size = th, mu = mu, log = TRUE))) }
p <- c(coef(m), log(m$theta)); g <- function(p, h = 1e-4) sapply(1:5, function(i) { a <- replace(numeric(5), i, h); (nll(p-2*a) - 8*nll(p-a) + 8*nll(p+a) - nll(p+2*a)) / (12*h) })
for (i in 1:3) { H <- optimHess(p, nll, g); p <- p - solve(H, g(p)); cat(sprintf("Newton %d max|diff| %.2e |grad| %.1e\n", i, max(abs(p - want)), max(abs(g(p))))) }
