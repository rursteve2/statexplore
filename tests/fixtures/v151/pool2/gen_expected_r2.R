# Generator of expected_r2_R.json for tests/test_v151_pool2.py (pooling review follow-ups SX151-POOL-R2-3/-4/-6):
# native R 4.6.2 base functions, no application code, no randomness. Run: Rscript gen_expected_r2.R <out.json>
#  - chisq: F(d1, 1e300) at x below / near the mode equals chi-square(d1) / d1 to double precision:
#           pchisq(d1 x, d1, lower.tail = FALSE, log.p = TRUE)
#  - lbeta: log B(p, q) with one huge argument (base lbeta)
#  - normal: t with df = 1e308 is the standard normal to double precision: pnorm(z, lower.tail = FALSE, log.p = TRUE)
chisq_in <- list(c(5.623413251903491e-24, 3), c(5.623413251903491e-24, 4), c(5.623413251903491e-24, 7.5),
                 c(5.623413251903491e-24, 10), c(5.623413251903491e-24, 50), c(1, 3), c(1, 1e10))
chisq <- lapply(chisq_in, function(p) list(x = p[1], d1 = p[2], d2 = 1e300,
  log_sf = pchisq(p[2] * p[1], p[2], lower.tail = FALSE, log.p = TRUE)))
lb_in <- list(c(5e99, 5), c(5, 5e99), c(0.5, 5e49), c(1e6, 3))
lb <- lapply(lb_in, function(p) list(p = p[1], q = p[2], lbeta = lbeta(p[1], p[2])))
normal <- lapply(c(40, 100, 1e3), function(z) list(z = z, df = 1e308,
  log_sf = pnorm(z, lower.tail = FALSE, log.p = TRUE)))
out <- list(generator = "gen_expected_r2.R", r_version = R.version.string, chisq = chisq, lbeta = lb, normal = normal)
writeLines(jsonlite::toJSON(out, digits = NA, auto_unbox = TRUE, pretty = TRUE), commandArgs(TRUE)[1])
