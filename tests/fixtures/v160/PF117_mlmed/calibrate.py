"""PF117 calibration driver (method under test = the app's own R helpers, analysis/mlmed_r.MLMED_R, and the app's
equation specification, analysis/mlmed.equations; the DGP is written here, in R, from calibration_plan.json).

  python calibrate.py run <S|J|B> <condition> <J> <outdir>     one Rscript per (run, condition, J); JSON line per replicate
  python calibrate.py summarize <outdir>                        -> calibration_results.json next to this file

Replicate r of condition k uses the L'Ecuyer-CMRG stream nextRNGStream^r(seed 117100 + k) for its data; Monte Carlo /
bootstrap seeds are 500000 + r (the app's helpers reset the RNG kind / seed themselves and are given that seed).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
PLAN = json.loads((HERE / "calibration_plan.json").read_text())
RSCRIPT = r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"
COND_INDEX = {k: i for i, k in enumerate(PLAN["conditions"])}

DGP_R = r"""
sx_sizes <- function(J) sample(5:15, J, replace = TRUE)
dgp <- function(k, J, t) {
  n <- sx_sizes(J); g <- rep(seq_len(J), n); N <- length(g)
  if (k %in% c("K1_111_null", "K2_111_opp", "K5_111_rs", "K6_modmed_first", "K7_modmed_second")) {
    x <- rnorm(J)[g] + rnorm(N); xm <- ave(x, g); xw <- x - xm; xb <- xm - mean(tapply(x, g, mean))
    aj <- t$a_w; bj <- t$b_w; W <- 0
    if (k == "K5_111_rs") {
      z1 <- rnorm(J); z2 <- rnorm(J)
      aj <- (t$a_w + t$sd_a * z1)[g]
      bj <- (t$b_w + t$sd_b * (t$cor_ab * z1 + sqrt(1 - t$cor_ab^2) * z2))[g]
    }
    if (k %in% c("K6_modmed_first", "K7_modmed_second")) W <- rnorm(J)[g]
    if (k == "K6_modmed_first") aj <- t$a_w + t$a3 * W
    gWm <- if (k == "K6_modmed_first") t$gW else 0
    m <- aj * xw + t$a_b * xb + gWm * W + rnorm(J, 0, 0.5)[g] + rnorm(N)
    mm <- ave(m, g); mw <- m - mm; mb <- mm - mean(tapply(m, g, mean))
    if (k == "K7_modmed_second") bj <- t$b_w + t$b3 * W
    gWy <- if (k == "K7_modmed_second") t$gW else 0
    y <- bj * mw + t$b_b * mb + t$c_w * xw + t$c_b * xb + gWy * W + rnorm(J, 0, 0.5)[g] + rnorm(N)
    d <- data.frame(y = y, x = x, m = m, g = as.character(g), stringsAsFactors = FALSE)
    if (k %in% c("K6_modmed_first", "K7_modmed_second")) d$w <- W
    return(d)
  }
  if (k == "K3_211") {
    X <- rnorm(J)[g]; m <- t$a * X + rnorm(J, 0, 0.5)[g] + rnorm(N)
    mm <- ave(m, g); mw <- m - mm; mb <- mm - mean(tapply(m, g, mean))
    y <- t$b_w * mw + t$b_b * mb + t$c * X + rnorm(J, 0, 0.5)[g] + rnorm(N)
    return(data.frame(y = y, x = X, m = m, g = as.character(g), stringsAsFactors = FALSE))
  }
  Xc <- rnorm(J); Mc <- t$a * Xc + rnorm(J)
  y <- t$b * Mc[g] + t$c * Xc[g] + rnorm(J, 0, 0.5)[g] + rnorm(N)
  data.frame(y = y, x = Xc[g], m = Mc[g], g = as.character(g), stringsAsFactors = FALSE)
}
paths_of <- function(k, cm, cy) {
  d <- S$design
  out <- if (d == "111") c(a_w = cm[["xw"]], a_b = cm[["xb"]], b_w = cy[["mw"]], b_b = cy[["mb"]], c_w = cy[["xw"]],
                           c_b = cy[["xb"]])
    else if (d == "211") c(a = cm[["x"]], b_w = cy[["mw"]], b_b = cy[["mb"]], c = cy[["x"]])
    else c(a = cm[["x"]], b = cy[["m"]], c = cy[["x"]])
  if (k == "K6_modmed_first") out <- c(out, a3 = cm[["int"]], gW = cm[["w"]])
  if (k == "K7_modmed_second") out <- c(out, b3 = cy[["int"]], gW = cy[["w"]])
  out
}
"""


def build(run: str, cond: str, J: int, out_csv: str, R_override: int | None = None) -> str:
    sys.path.insert(0, str(HERE.parents[3] / "src"))
    from statexplore.analysis.mlmed import MedPlan, equations
    from statexplore.analysis.mlmed_r import MLMED_R

    c = PLAN["conditions"][cond]
    stage = c.get("stage", "none")
    eq = equations(c["design"], stage, "within", "L2" if stage != "none" else None)
    P = MedPlan(design=c["design"], paths=eq["paths"], mterms=eq["mterms"], yterms=eq["yterms"],
                m_cluster=c["design"] == "221", weight="cluster", stage=stage, target_i=eq["target_i"],
                wlevel="L2" if stage != "none" else None, wuse=eq["wuse"], int_of=eq["int_of"],
                wvals=[float(v) for v in c.get("wvals", [])], random=bool(c.get("random")),
                interval={"S": "mc_independent", "J": "mc_joint", "B": "bootstrap"}[run],
                estimation="stacked" if run == "J" else "separate", B=399, R=5000, seed=0, conf=0.95, order="x_m_y",
                identification="none", levels={}, n_obs=0, n_clusters=J)
    spec = next(r for r in PLAN["runs"] if r["id"] == run)
    R = R_override or spec["R"]
    k = COND_INDEX[cond]
    t = ", ".join(f"{kk} = {float(vv)!r}" for kk, vv in c["truth"].items() if "." not in kk)
    lines = [MLMED_R, DGP_R, f"S <- {P.s_list_r()}", f"tr <- list({t})", f"K <- {json.dumps(cond)}",
             f"J <- {J}L; R <- {R}L; RNGkind(\"L'Ecuyer-CMRG\"); set.seed({117100 + k}L); st <- .Random.seed",
             f"out <- {json.dumps(out_csv.replace(chr(92), '/'))}",
             "done <- if (file.exists(out)) length(readLines(out)) else 0L",
             "for (r in seq_len(R)) {",
             "  st <- parallel::nextRNGStream(st)",
             "  if (r <= done) next",
             "  assign(\".Random.seed\", st, envir = .GlobalEnv)",
             "  d0 <- dgp(K, J, tr)",
             "  row <- list(rep = r, status = \"ok\", msg = \"\")",
             "  res <- tryCatch(withCallingHandlers({",
             "    d <- sx_mm_prep(d0, S)",
             ]
    if run == "J":
        lines += [
            "    f <- sx_mm_fit_stack(d, S); b <- nlme::fixef(f); sp <- sx_mm_split_stack(b); Gm <- sx_mm_G(f)",
            "    sab <- if (isTRUE(S$random)) Gm[\"M_xw\", \"Y_mw\"] else 0",
            "    q <- sx_mm_quant(sp$m, sp$y, S, sab)",
            "    Q <- sx_mm_mc_joint(f, S, 5000L, 500000L + r, names(q))",
            "    ci <- if (is.null(Q)) matrix(NA_real_, length(q), 2) else sx_mm_pct(Q, 0.95)",
            "    pa <- paths_of(K, sp$m, sp$y)",
            "    if (isTRUE(S$random)) pa <- c(pa, sd_a = sqrt(Gm[\"M_xw\", \"M_xw\"]), sd_b = sqrt(Gm[\"Y_mw\", \"Y_mw\"]), sigma_ab = sab,"
            " mc_null = as.numeric(is.null(Q)))",
            "    list(q = q, ci = ci, pa = pa)",
        ]
    elif run == "S":
        lines += [
            "    f <- sx_mm_fit_sep(d, S, lme4::lmer)",
            "    q <- sx_mm_quant(sx_mm_coef(f$m), sx_mm_coef(f$y), S)",
            "    Q <- sx_mm_mc_indep(f, S, 5000L, 500000L + r, names(q))",
            "    list(q = q, ci = sx_mm_pct(Q, 0.95), pa = paths_of(K, sx_mm_coef(f$m), sx_mm_coef(f$y)))",
        ]
    else:
        lines += [
            "    f <- sx_mm_fit_sep(d, S, lme4::lmer)",
            "    q <- sx_mm_quant(sx_mm_coef(f$m), sx_mm_coef(f$y), S)",
            "    bt <- sx_mm_boot(d0, S, 399L, 500000L + r, names(q))",
            "    bad <- bt$status %in% c(\"error\", \"convergence\")",
            "    ci <- if (mean(bad) > 0.05) matrix(NA_real_, length(q), 2) else sx_mm_pct(bt$Q[!bad, , drop = FALSE], 0.95)",
            "    list(q = q, ci = ci, pa = c(paths_of(K, sx_mm_coef(f$m), sx_mm_coef(f$y)), invalid = sum(bad),"
            " singular = sum(bt$status == \"singular\")))",
        ]
    lines += [
        "  }, warning = function(w) { row$msg <<- paste(row$msg, conditionMessage(w)); invokeRestart(\"muffleWarning\") }),",
        "  error = function(e) list(err = conditionMessage(e)))",
        "  if (!is.null(res$err)) { row$status <- \"error\"; row$msg <- res$err } else {",
        "    for (nm in names(res$q)) { i <- match(nm, names(res$q)); row[[paste0(\"est.\", nm)]] <- res$q[[nm]];",
        "      row[[paste0(\"lo.\", nm)]] <- res$ci[i, 1]; row[[paste0(\"hi.\", nm)]] <- res$ci[i, 2] }",
        "    for (nm in names(res$pa)) row[[paste0(\"path.\", nm)]] <- res$pa[[nm]]",
        "    if (nzchar(row$msg)) row$status <- \"warning\"",
        "  }",
        "  cat(jsonlite::toJSON(row, auto_unbox = TRUE, digits = I(17), na = \"null\"), \"\\n\", file = out, append = TRUE, sep = \"\")",
        "}",
    ]
    return "\n".join(lines) + "\n"
def run(run_id: str, cond: str, J: int, outdir: str, R_override: int | None = None) -> None:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    csv = out / f"{run_id}_{cond}_J{J}.jsonl"
    script = out / f"{run_id}_{cond}_J{J}.R"
    win_csv = str(csv)
    script.write_text(build(run_id, cond, J, win_csv, R_override), encoding="utf-8")
    lib = HERE.parents[3] / "r" / "library"
    if not lib.exists():          # a pinned snapshot (git archive) has no library junction: use the worktree's
        lib = Path("E:/sx_v16_med/r/library")
    env_lib = f".libPaths(c('{lib.as_posix()}'))\n"
    script.write_text(env_lib + script.read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([RSCRIPT, "-e", f"source('{script.as_posix()}')"], check=True)


def summarize(outdir: str) -> dict:
    out = {"plan": PLAN["id"], "runs": {}}
    for f in sorted(Path(outdir).glob("*.jsonl")):
        run_id, rest = f.stem.split("_", 1)
        cond, Jt = rest.rsplit("_J", 1)
        rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
        keys = set().union(*(r.keys() for r in rows))
        truth = PLAN["conditions"][cond]["truth"]
        R = len(rows)
        ok = [r for r in rows if r["status"] in ("ok", "warning")]
        res = {"R": R, "valid": len(ok), "errors": sum(r["status"] == "error" for r in rows),
               "warnings": sum(r["status"] == "warning" for r in rows), "bias": {}, "coverage": {}}
        for key, th in truth.items():
            col = f"est.{key}" if f"est.{key}" in keys else f"path.{key}" if f"path.{key}" in keys else None
            if col is None:
                continue
            v = [float(r[col]) for r in ok if isinstance(r.get(col), (int, float))]
            if len(v) < 2:
                continue
            m = sum(v) / len(v)
            sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
            mcse = sd / math.sqrt(len(v))
            b = m - th
            res["bias"][key] = {"truth": th, "mean": m, "bias": b, "mcse": mcse, "z": b / mcse if mcse > 0 else 0.0,
                                "n": len(v),
                                "verdict": ("PASS" if abs(b) <= 3 * mcse and abs(b) <= PLAN["delta"] else
                                            "REVIEW_REQUIRED" if abs(b) <= 4 * mcse and abs(b) <= PLAN["delta"] else
                                            "FAIL")}
            if f"lo.{key}" in keys:
                hits = 0
                for r in rows:          # every attempted replicate counts: failures / withheld = not covered
                    lo, hi = r.get(f"lo.{key}"), r.get(f"hi.{key}")
                    if r["status"] in ("ok", "warning") and isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
                        hits += float(lo) <= th <= float(hi)
                c = hits / R
                se = math.sqrt(0.95 * 0.05 / R)
                res["coverage"][key] = {"coverage": c, "R": R, "band": 3 * se, "z": (c - 0.95) / se,
                                        "verdict": ("PASS" if abs(c - 0.95) <= 3 * se else
                                                    "REVIEW_REQUIRED" if abs(c - 0.95) <= 4 * se else "FAIL")}
        for extra in ("invalid", "singular", "mc_null"):
            col = f"path.{extra}"
            if col in keys:
                res[extra] = sum(float(r[col]) for r in ok if isinstance(r.get(col), (int, float)))
        out["runs"][f"{run_id}:{cond}:J{Jt}"] = res
    (HERE / "calibration_results.json").write_bytes((json.dumps(out, indent=1) + "\n").encode())
    return out


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], int(sys.argv[6]) if len(sys.argv) > 6 else None)
    else:
        summarize(sys.argv[2])
