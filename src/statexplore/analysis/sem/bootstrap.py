"""Seeded nonparametric bootstrap of a validated continuous ML route (workstream path; tracker C07).

Default uncertainty is the delta method (engine / defined_effects). `SemOptions(bootstrap=B, seed=s)` adds percentile
intervals from B case resamples, ONLY for the route validated here: estimator ML, complete cases (listwise), one
group, no ordered indicators. Every other combination (MLR, WLSMV, FIML, multigroup, ordered) is refused before R
runs (`sem.bootstrap.unsupported_route`); nothing is substituted.

Pinned procedure (block ``bootstrap``, recorded in the script, so the replay is exact):
1. ``RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(seed)``; then ALL resample indices are drawn
   at once: an n x B matrix of ``sample.int(n, n * B, replace = TRUE)`` over the analysed rows (n = analysis N). A
   failing resample therefore never shifts the rows of a later one.
2. Resample b is refitted with exactly the lavaan arguments of the full-sample fit (default starting values,
   ``se = "none"``, ``test = "none"``). A resample is FAILED when lavaan raises an error (e.g. a predictor without
   variance in the resample) or does not converge; failed resamples are counted by reason, listed, never redrawn.
   Converged resamples are RETAINED (inadmissible solutions and resamples with warnings among them are counted).
3. For every free parameter and every defined parameter: bootstrap SE = sd of the retained draws; percentile interval
   = R ``quantile(type = 7)`` at (1 - conf) / 2 and 1 - (1 - conf) / 2 of the retained draws. BCa is not offered:
   lavaan's only bias-corrected type ("bca.simple") omits the acceleration constant, and a full BCa needs a jackknife
   that is not validated here.
4. Counts attempted / failed / retained, the seed, the RNG kinds and the failed resample numbers are in the payload.

`fit(session, ds, model, cancel=event)` runs engine.fit and stops the R work at once when `cancel` is set: the R
worker process tree is killed (the cancellation pattern of design.simulate / discovery), nothing is recorded, the
result has status CANCELLED, and the worker restarts (with a fresh data load) on next use.
"""
from __future__ import annotations

import threading
from typing import Any

from . import engine as E
from . import model as M
from . import numerics as N
from .model import SemModel
from .refusals import SemRefused, declare
from ...core.schema import AnalysisResult, EngineInfo, Status, Table

MIN_B, MAX_B = 20, 20000
RECOMMENDED_B = 1000
CI_TYPES = ("percentile",)
SECONDS_PER_RESAMPLE = 5.0          # R time limit: 300 s + 5 s per resample (cancellation is the user's control)

declare("sem.bootstrap.unsupported_route",
        "bootstrap intervals are validated only for continuous ML with complete cases (listwise) in one group; "
        "this combination is not offered and nothing else is substituted",
        "use the delta-method standard errors (the default) for this route, or bootstrap a single-group ML model "
        "with complete cases")
declare("sem.bootstrap.seed_required", "a bootstrap needs an explicit seed so that the resamples can be replayed "
        "exactly", "set an integer seed in the options")
declare("sem.bootstrap.bad_count", f"the number of bootstrap resamples must be a whole number from {MIN_B} to "
        f"{MAX_B}", f"choose a whole number of resamples ({RECOMMENDED_B} or more is recommended for intervals)")
declare("sem.bootstrap.bad_interval", "only percentile bootstrap intervals are offered",
        "use percentile intervals (lavaan's bias-corrected type omits the acceleration constant; BCa is not "
        "validated in this version)")


def _check(m: SemModel) -> None:
    o = m.options
    if o.boot_ci not in CI_TYPES:
        raise SemRefused("sem.bootstrap.bad_interval", repr(o.boot_ci))
    B = o.bootstrap
    if isinstance(B, bool) or not isinstance(B, int) or (B != 0 and not MIN_B <= B <= MAX_B):
        raise SemRefused("sem.bootstrap.bad_count", repr(B))
    if B == 0:
        return
    bad = [why for why, cond in (("estimator " + o.estimator, o.estimator != "ML"),
                                 ("missing = " + o.missing, o.missing != "listwise"),
                                 ("multigroup (group = %r)" % o.group, o.group is not None),
                                 ("ordered indicators", bool(o.ordered))) if cond]
    if bad:
        raise SemRefused("sem.bootstrap.unsupported_route", ", ".join(bad))
    if o.seed is None:
        raise SemRefused("sem.bootstrap.seed_required")


if _check not in M.STRUCTURE_CHECKS:
    M.STRUCTURE_CHECKS.append(_check)
E.RUN_TIMEOUTS.append(lambda m: 300.0 + SECONDS_PER_RESAMPLE * m.options.bootstrap)


def _applies(m: SemModel) -> bool:
    return m.options.bootstrap > 0


def _boot_r(ctx: E.Ctx) -> list[str]:
    from ...rbridge.codegen import r_num

    o = ctx.model.options
    args = ",\n      ".join(f"{k} = {v}" for k, v in E.lavaan_args(ctx.binding) if k not in ("model", "data"))
    lo = (1 - o.conf) / 2
    return [
        'if (!isTRUE(lavaan::lavInspect(sx_fit, "converged"))) stop("the full-sample fit did not converge; no '
        'bootstrap was run")',
        f"sx_bs_B <- {int(o.bootstrap)}L",
        f"sx_bs_seed <- {int(o.seed)}L",
        "# the session's RNG kind and state are restored afterwards (no state leaks into later requests)",
        "sx_bs_old_kind <- RNGkind()",
        'sx_bs_old_seed <- if (exists(".Random.seed", envir = globalenv())) get(".Random.seed", envir = globalenv())',
        "tryCatch({",
        'RNGkind("Mersenne-Twister", "Inversion", "Rejection")',
        "set.seed(sx_bs_seed)",
        "sx_bs_n <- nrow(sx_d)",
        "sx_bs_idx <- matrix(sample.int(sx_bs_n, sx_bs_n * sx_bs_B, replace = TRUE), nrow = sx_bs_n)",
        "sx_bs_pt <- lavaan::parTable(sx_fit)",
        'sx_bs_sel <- which(sx_bs_pt$free > 0 | sx_bs_pt$op == ":=")',
        "sx_bs_draw <- matrix(NA_real_, nrow = sx_bs_B, ncol = length(sx_bs_sel))",
        'sx_bs_status <- rep("retained", sx_bs_B)',
        'sx_bs_msg <- rep("", sx_bs_B)',
        "sx_bs_adm <- rep(NA, sx_bs_B)",
        "sx_bs_warn <- rep(FALSE, sx_bs_B)",
        "# v171/pre: a draw counts only at the maximum of its likelihood (distance in standard errors, with the Hessian",
        "# of the full-sample fit)",
        "sx_bs_H <- sx_num_hessian(sx_fit@Model, sx_fit@SampleStats, sx_fit@Data, sx_fit@Options, sx_fit@Cache,",
        "  group_weight = sx_num_group_weight(sx_fit@SampleStats))",
        "for (sx_b in seq_len(sx_bs_B)) {",
        "  sx_bs_db <- sx_d[sx_bs_idx[, sx_b], , drop = FALSE]",
        "  sx_bs_fb <- tryCatch(withCallingHandlers({",
        "    sx_bs_out <- utils::capture.output(sx_bs_r <- lavaan::sem(model = sx_model, data = sx_bs_db,",
        f"      {args},",
        '      se = "none", test = "none"))',
        "    sx_bs_r",
        "  }, warning = function(w) { sx_bs_warn[sx_b] <<- TRUE; invokeRestart(\"muffleWarning\") }),",
        "  error = function(e) e)",
        '  if (inherits(sx_bs_fb, "error")) {',
        '    sx_bs_status[sx_b] <- "error"',
        "    sx_bs_msg[sx_b] <- substr(gsub(\"[\\r\\n]+\", \" \", conditionMessage(sx_bs_fb)), 1, 200)",
        '  } else if (!isTRUE(lavaan::lavInspect(sx_bs_fb, "converged"))) {',
        '    sx_bs_status[sx_b] <- "not_converged"',
        f'  }} else if (!isTRUE(sx_solution(sx_bs_fb, sx_bs_H)$distance <= {N.MAX_DISTANCE:g})) {{',
        '    sx_bs_status[sx_b] <- "not_converged"',
        '    sx_bs_msg[sx_b] <- "the optimizer stopped away from the maximum of the likelihood"',
        "  } else {",
        "    sx_bs_ptb <- lavaan::parTable(sx_bs_fb)",
        "    if (!identical(sx_bs_ptb$lhs, sx_bs_pt$lhs) || !identical(sx_bs_ptb$op, sx_bs_pt$op) ||",
        "        !identical(sx_bs_ptb$rhs, sx_bs_pt$rhs)) stop(\"a resample has a different parameter table\")",
        "    sx_bs_draw[sx_b, ] <- sx_bs_ptb$est[sx_bs_sel]",
        '    sx_bs_adm[sx_b] <- isTRUE(suppressWarnings(lavaan::lavInspect(sx_bs_fb, "post.check")))',
        "  }",
        "}",
        'sx_bs_keep <- sx_bs_status == "retained"',
        "sx_bs_kd <- sx_bs_draw[sx_bs_keep, , drop = FALSE]",
        "sx_bs_q <- function(p) if (nrow(sx_bs_kd) >= 2) apply(sx_bs_kd, 2, stats::quantile, probs = p, type = 7, "
        "names = FALSE) else rep(NA_real_, ncol(sx_bs_kd))",
        'sx_blocks[["bootstrap"]] <- list(',
        "  attempted = sx_bs_B, retained = sum(sx_bs_keep), failed_error = sum(sx_bs_status == \"error\"),",
        "  failed_not_converged = sum(sx_bs_status == \"not_converged\"),",
        "  inadmissible_retained = sum(sx_bs_keep & !sx_bs_adm, na.rm = TRUE),",
        "  warnings_retained = sum(sx_bs_keep & sx_bs_warn), seed = sx_bs_seed, rng_kind = I(RNGkind()),",
        "  failed_index = I(which(!sx_bs_keep)), failed_reason = I(sx_bs_status[!sx_bs_keep]),",
        "  failed_message = I(sx_bs_msg[!sx_bs_keep]),",
        "  lhs = I(sx_bs_pt$lhs[sx_bs_sel]), op = I(sx_bs_pt$op[sx_bs_sel]), rhs = I(sx_bs_pt$rhs[sx_bs_sel]),",
        "  est = I(sx_bs_pt$est[sx_bs_sel]),",
        "  boot_se = I(if (nrow(sx_bs_kd) >= 2) apply(sx_bs_kd, 2, stats::sd) else rep(NA_real_, ncol(sx_bs_kd))),",
        f"  ci_lower = I(sx_bs_q({r_num(lo)})), ci_upper = I(sx_bs_q({r_num(1 - lo)})),",
        "  draws = lapply(seq_len(ncol(sx_bs_kd)), function(j) I(sx_bs_kd[, j])))",
        "}, finally = {",
        "  RNGkind(sx_bs_old_kind[1], sx_bs_old_kind[2], sx_bs_old_kind[3])",
        '  if (is.null(sx_bs_old_seed)) suppressWarnings(rm(".Random.seed", envir = globalenv())) else',
        '    assign(".Random.seed", sx_bs_old_seed, envir = globalenv())',
        "})",
    ]


def _boot_parse(raw: Any, ctx: E.Ctx) -> dict[str, Any]:
    back = ctx.binding.names.from_r
    L = lambda k: E._l(raw.get(k))  # noqa: E731
    o = ctx.model.options
    from .syntax import rename_expr

    keys = []
    for lhs, op, rhs in zip(L("lhs"), L("op"), L("rhs")):
        r = rename_expr(rhs, lambda s: back.get(s, s)) if op == ":=" else back.get(rhs, rhs)
        keys.append({"lhs": back.get(lhs, lhs), "op": op, "rhs": r})
    draws = [[float(v) for v in E._l(col)] for col in E._l(raw.get("draws"))] if raw.get("draws") is not None else []
    att, ret = int(raw["attempted"]), int(raw["retained"])
    fe, fn = int(raw["failed_error"]), int(raw["failed_not_converged"])
    notes = []
    if fe + fn:
        notes.append(f"{fe + fn} of {att} resamples failed ({fe} errors, {fn} not converged) and were not "
                     f"redrawn; the intervals use the {ret} retained resamples.")
    if att < RECOMMENDED_B:
        notes.append(f"{att} resamples: percentile limits are imprecise ({RECOMMENDED_B} or more recommended).")
    if ret < 2:
        notes.append("Fewer than 2 retained resamples: no bootstrap intervals.")
    return {"method": "nonparametric case resampling; percentile intervals (R quantile type 7)",
            "ci_type": o.boot_ci, "conf": o.conf, "attempted": att, "retained": ret,
            "failed": {"total": fe + fn, "error": fe, "not_converged": fn},
            "inadmissible_retained": int(raw.get("inadmissible_retained") or 0),
            "warnings_retained": int(raw.get("warnings_retained") or 0),
            "seed": int(raw["seed"]), "rng_kind": [str(x) for x in L("rng_kind")],
            "failed_resamples": [{"resample": int(i), "reason": r, "message": E._rename_msg(str(msg), ctx.binding)}
                                 for i, r, msg in zip(L("failed_index"), L("failed_reason"), L("failed_message"))],
            "parameters": [dict(k, est=_f(e), boot_se=_f(s), ci_lower=_f(a), ci_upper=_f(b))
                           for k, e, s, a, b in zip(keys, L("est"), L("boot_se"), L("ci_lower"), L("ci_upper"))],
            "draws": draws, "notes": notes}


def _f(x: Any) -> float | None:
    return None if x is None else float(x)


E.register_block(E.OutputBlock("bootstrap", _boot_r, _boot_parse, _applies))


def _boot_table(c: dict[str, Any]) -> list[Table]:
    b = (c.get("blocks") or {}).get("bootstrap")
    if not isinstance(b, dict) or "parameters" not in b:
        return []
    rows = [[p["lhs"], p["op"], p["rhs"], p["est"], p["boot_se"], p["ci_lower"], p["ci_upper"]]
            for p in b["parameters"]]
    head = (f"Seed {b['seed']}; resamples attempted {b['attempted']}, failed {b['failed']['total']} (errors "
            f"{b['failed']['error']}, not converged {b['failed']['not_converged']}), retained {b['retained']}; "
            f"{b['method']}, {int(round(b['conf'] * 100))}% level.")
    return [Table("Bootstrap intervals", ["lhs", "op", "rhs", "est", "boot_se", "ci_lower", "ci_upper"], rows,
                  notes=" ".join([head] + b["notes"]))]


E.TABLE_BUILDERS.append(_boot_table)


# ---- cancellable fit ---------------------------------------------------------------------------------------------

def _cancelled(model: SemModel, title: str) -> AnalysisResult:
    res = AnalysisResult(kind=E.KIND, title=title, engine=EngineInfo("R", "not run"), script="",
                         inputs={"analysis": E.KIND, "model": model.to_dict()}, status=Status.CANCELLED,
                         messages=["Cancelled by the user: the R work was stopped (the R worker was ended and restarts "
                                   "on next use); no estimates were recorded."])
    res.values["sem"] = {"schema": E.SEM_RESULT_SCHEMA, "state": "cancelled", "model": model.to_dict(),
                         "model_hash": model.model_hash()}
    return res


def fit(session: Any, ds: Any, model: SemModel, *, cancel: threading.Event | None = None,
        title: str | None = None) -> tuple[AnalysisResult, dict[str, bytes]]:
    """engine.fit with cancellation: when `cancel` is set while R runs, the worker process tree is killed at once."""
    from ...rbridge.worker import REngineError

    title = title or f"SEM ({model.options.estimator})"
    cancel = cancel or threading.Event()
    if cancel.is_set():
        return _cancelled(model, title), {}
    done = threading.Event()

    def watch() -> None:
        while not done.wait(0.05):
            if cancel.is_set():      # repeated: a worker restarted by a later request of this fit is ended too
                session.worker.kill()

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    try:
        return E.fit(session, ds, model, title=title)
    except REngineError:
        if cancel.is_set():
            return _cancelled(model, title), {}
        raise
    finally:
        done.set()
        t.join(timeout=10)
