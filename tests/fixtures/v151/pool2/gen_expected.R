# Generator of expected.json for tests/test_v151_pool2.py (SX151-POOL-F1): native R 4.6.2 log upper tails
# pt(z, df, lower.tail = FALSE, log.p = TRUE) and pf(x, d1, d2, lower.tail = FALSE, log.p = TRUE).
# No randomness, no application code. Run: Rscript gen_expected.R <out.json>
zs  <- c(3, 10, 40, 100, 1e3, 1e5, 1e7, 1e10, 1e20, 1e50, 1e100, 1e150, 1e200, 1e300, 1.7e308)
dfs <- c(0.95, 1, 1.5, 2, 3, 5, 10, 30, 50, 98, 100, 500, 1e3, 1e4, 1e6)
xs  <- c(10, 100, 1e3, 1e5, 1e10, 1e50, 1e100, 1e200, 1e300)
dd  <- list(c(1, 2), c(1, 10), c(2, 5), c(3, 50), c(5, 100), c(10, 1e3), c(1, 1e4), c(20, 3), c(4, 98))
t <- list(); for (z in zs) for (d in dfs) t[[length(t) + 1]] <- list(z = z, df = d,
  log_sf = pt(z, d, lower.tail = FALSE, log.p = TRUE))
f <- list(); for (x in xs) for (p in dd) f[[length(f) + 1]] <- list(x = x, d1 = p[1], d2 = p[2],
  log_sf = pf(x, p[1], p[2], lower.tail = FALSE, log.p = TRUE))
out <- list(generator = "gen_expected.R", r_version = R.version.string, t = t, f = f)
writeLines(jsonlite::toJSON(out, digits = NA, auto_unbox = TRUE, pretty = TRUE), commandArgs(TRUE)[1])
