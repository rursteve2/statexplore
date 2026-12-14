"""PF110 MC campaigns MC-A07-* and MC-A05-* (PROTOCOL.md): writes the production helper library (AGREE_R, verbatim) and
an R driver, runs them in a fresh Rscript and writes mc_closed_results.csv (one row per check) next to the outputs.
Usage: python mc_closed.py <output dir> [Rscript path]"""
import csv, math, subprocess, sys
from pathlib import Path

from statexplore.analysis.agreement_r import AGREE_R

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rs = sys.argv[2] if len(sys.argv) > 2 else r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"
(out / "agree_lib.R").write_text(AGREE_R, encoding="utf-8")
drv = r'''
source("%s")
R <- 2000L; z <- qnorm(0.975); res <- list()
for (n in c(20L, 50L)) {
  set.seed(if (n == 20L) 160701 else 160702, kind = "L'Ecuyer-CMRG")
  hit <- matrix(FALSE, R, 4)
  for (r in seq_len(R)) { d <- rnorm(n, 0.5, 1)
    e <- sx_ag_ba(d, 0.95, 0.95, "exact"); a <- sx_ag_ba(d, 0.95, 0.95, "approximate")
    hit[r, ] <- c(e$lower_ci[1] <= 0.5 - z && 0.5 - z <= e$lower_ci[2], e$upper_ci[1] <= 0.5 + z && 0.5 + z <= e$upper_ci[2],
                  a$lower_ci[1] <= 0.5 - z && 0.5 - z <= a$lower_ci[2], a$upper_ci[1] <= 0.5 + z && 0.5 + z <= a$upper_ci[2]) }
  res[[length(res) + 1]] <- data.frame(id = paste0(c("MC-A07-EX", "MC-A07-EX", "MC-A07-AP", "MC-A07-AP"), n),
    check = c("lower", "upper", "lower", "upper"), R = R, covered = colSums(hit)) }
set.seed(160501, kind = "L'Ecuyer-CMRG"); hit <- matrix(FALSE, R, 2)
for (r in seq_len(R)) { s <- rnorm(30, 0, 2); rr <- rnorm(4, 0, 0.5); y <- 10 + outer(s, rr, "+") + matrix(rnorm(120), 30, 4)
  ms <- sx_ag_ms(y); a <- sx_ag_icc_form(ms, "twoway", "agreement", "single", 0.95); c <- sx_ag_icc_form(ms, "twoway", "consistency", "single", 0.95)
  hit[r, ] <- c(a$lo <= 4 / 5.25 && 4 / 5.25 <= a$hi, c$lo <= 0.8 && 0.8 <= c$hi) }
res[[length(res) + 1]] <- data.frame(id = c("MC-A05-A1", "MC-A05-C1"), check = "coverage", R = R, covered = colSums(hit))
write.csv(do.call(rbind, res), "%s", row.names = FALSE)
''' % ((out / "agree_lib.R").as_posix(), (out / "raw.csv").as_posix())
(out / "driver.R").write_text(drv, encoding="utf-8")
subprocess.run([rs, str(out / "driver.R")], check=True)
rows = list(csv.DictReader(open(out / "raw.csv")))
with open(out / "mc_closed_results.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "check", "R", "coverage", "mcse", "z_dev", "gate", "verdict"])
    for r in rows:
        R = int(r["R"]); c = int(r["covered"]) / R; se = math.sqrt(.95 * .05 / R); zd = (c - .95) / se
        gate = not r["id"].startswith("MC-A07-AP")
        verdict = "PASS" if abs(zd) <= 3 else "REVIEW_REQUIRED" if abs(zd) <= 4 else "FAIL"
        w.writerow([r["id"], r["check"], R, f"{c:.4f}", f"{se:.4f}", f"{zd:.2f}", "gate" if gate else "info", verdict if gate else f"info:{verdict}"])
print(open(out / "mc_closed_results.csv").read())
