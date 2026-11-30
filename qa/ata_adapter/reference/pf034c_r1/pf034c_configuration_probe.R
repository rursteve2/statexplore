# PF034C configuration (scale.fix = TRUE holding the initialised Pearson scale; epsilon 1e-9, maxit 100) versus the
# application configuration (geepack default: estimated scale, epsilon 1e-4, maxit 25) on the canonical SX004 data.
# FABLE-W0-03-01: for Gaussian identity + independence the initialised Pearson scale is sum(e^2)/N, so both fits coincide.
args <- commandArgs(TRUE); l <- read.csv(args[1]); l <- l[order(l$ParticipantID, l$Time), ]; l$wave <- l$Time + 1
fx <- geepack::geeglm(Outcome ~ Time + Stress, id = ParticipantID, waves = wave, data = l, family = gaussian(), corstr = "independence",
                      scale.fix = TRUE, control = geepack::geese.control(epsilon = 1e-9, maxit = 100))
de <- geepack::geeglm(Outcome ~ Time + Stress, id = ParticipantID, waves = wave, data = l, family = gaussian(), corstr = "independence")
r <- function(a, b) max(abs(a - b) / pmax(abs(b), 1e-300))
cat(sprintf("scale.fix TRUE: gamma = %.17g ; default: gamma = %.17g\n", fx$geese$gamma, de$geese$gamma))
cat(sprintf("max rel diff  coef %.2e  robust %.2e  naive %.2e  QIC-family %.2e\n", r(coef(fx), coef(de)),
            r(fx$geese$vbeta, de$geese$vbeta), r(fx$geese$vbeta.naiv, de$geese$vbeta.naiv), r(geepack::QIC(fx), geepack::QIC(de))))
cat(sprintf("Pearson scale of the initial lm fit = %.17g (sum(e^2)/N)\n", sum(resid(lm(Outcome ~ Time + Stress, l))^2) / nrow(l)))
