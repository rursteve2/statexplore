"""Run an `ImputationPlan` with the pinned mice 3.20.0 through the app's R worker (v1.5.0, M04 / M05 / M07, M11 engine).

Engine contract (pinned by the native references, tests/fixtures/v150/mi_tools/README.md):

* a DEDICATED R worker per run (never the analysis session: no state reuse across runs or with ordinary analyses);
* the data of the plan variables are written once (`data.csv`: numeric cells as exact C99 hex text, categorical cells
  as 1-based level indices, every non-observed cell empty; `where.csv`: the eligible missing cells of the imputed
  variables); every chain is ONE self-contained isolated request (B3-MAN-01): a setup script builds `dat` (columns in
  plan order, categorical = unordered factor with levels L1..Lk in the declared order), `method`, `pred`, `where`,
  `visit` (integer column indices) and `blots`, then the chain runs;
* imputation k is one mice chain on L'Ecuyer-CMRG stream k of `set.seed(seed)` (m = 1, maxit iterations, seed = NA),
  run one iteration at a time (`mice` then `mice.mids`, identical to one call) so that every iteration's imputed values
  are summarised for the trace diagnostics; streams are independent and never reused within a set lineage;
* nothing falls back to another imputer: the method and predictor matrix mice actually used are compared with the
  plan (a change fails the chain: `mi.engine.method_changed`); logged events are recorded and make the set
  `needs_review`; every chain is verified (positions, finiteness, PMM donor membership, level membership, bounds,
  passive relation) before it is accepted (`mi.engine.invariant_failed`);
* cancellation kills the worker at once; the completed chains are kept in an explicitly INCOMPLETE set that is not
  eligible for pooling; an optional journal (an incomplete set rewritten atomically after every chain) survives a
  crash and is recovered as incomplete.
"""
from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np

from ..rbridge.codegen import r_str
from ..core.numfmt import fmt_num
from . import defaults as D
from . import store
from .capabilities import MIRefusal, reason
from .missingness import CellState, FrozenView, level_key
from .plan import ImputationPlan, estimate, require_runnable

ENGINE_SCHEMA = "sx-mi-engine/1"
DATA_DIR_PLACEHOLDER = "<folder with data.csv and where.csv>"


# ---- data files ---------------------------------------------------------------------------------------------------------

def _level_index(view: FrozenView, name: str) -> dict[Any, int]:
    v = view.var(name)
    out = {}
    for k, c in enumerate(v.levels or ()):
        out[level_key(c)] = k + 1
    return out


def data_files(plan: ImputationPlan, view: FrozenView) -> tuple[bytes, bytes]:
    """(data.csv, where.csv) bytes for the plan (deterministic)."""
    names = list(plan.variables)
    aliases = [view.var(n).alias for n in names]
    cols = []
    for n in names:
        v = view.var(n)
        obs = view.state(n) == CellState.OBSERVED
        vals = view.values[n].to_numpy()
        if v.is_categorical:
            idx = _level_index(view, n)
            col = []
            for o, x in zip(obs, vals):
                if not o:
                    col.append("")
                else:
                    key = level_key(x)
                    if key not in idx:
                        raise MIRefusal("mi.plan.schema", f"{n}: observed code {x!r} is not a declared level")
                    col.append(str(idx[key]))
        else:
            col = [float(x).hex() if o else "" for o, x in zip(obs, vals)]
        cols.append(col)
    lines = [",".join(aliases)] + [",".join(c[i] for c in cols) for i in range(view.n_rows)]
    data = ("\n".join(lines) + "\n").encode("ascii")
    imp = plan.visit_sequence()
    wa = [view.var(n).alias for n in imp]
    wcols = [["1" if x else "0" for x in view.missing_mask(n)] for n in imp]
    wl = [",".join(wa)] + [",".join(c[i] for c in wcols) for i in range(view.n_rows)]
    return data, ("\n".join(wl) + "\n").encode("ascii")


# ---- R code -------------------------------------------------------------------------------------------------------------

def _delta_text(d: float) -> str:
    """A delta as positional decimal text (mice's ums parser splits on '-' and cannot read an exponent)."""
    t = np.format_float_positional(float(d), unique=True, trim="-")
    if float(t) != float(d):
        raise MIRefusal("mi.mnar.delta_invalid", f"{d!r} has no exact positional text")
    return t


def mice_method(plan: ImputationPlan, view: FrozenView, name: str) -> str:
    """The method string mice receives for `name`. A target or passive without eligible missing cells has nothing to
    impute: mice itself sets its method to "" (so do we; the plan keeps the chosen method)."""
    if name in plan.visit_sequence() and not view.missing_mask(name).any():
        return ""
    for p in plan.passives:
        if p.name == name:
            alias = {n: view.var(n).alias for n in plan.variables}
            return "~I(" + p.expr.to_r(alias) + ")"
    for t in plan.targets:
        if t.name == name:
            return t.method
    return ""


def setup_script(plan: ImputationPlan, view: FrozenView, data_dir: str) -> str:
    """The setup part of the exact R code (data, method, predictor matrix, where, visit sequence, blots)."""
    names = list(plan.variables)
    alias = {n: view.var(n).alias for n in names}
    lines = [f"# ---- StatExplore {ENGINE_SCHEMA}: multiple imputation setup, plan {plan.plan_id} ----",
             f"# mice {plan.mice_version}; one chain per imputation on its own L'Ecuyer-CMRG stream (see sx_chain)",
             f"sx_mi_dir <- {r_str(data_dir)}",
             "sx_raw <- utils::read.csv(file.path(sx_mi_dir, \"data.csv\"), colClasses = \"character\", "
             "na.strings = \"\", check.names = FALSE)",
             "sx_wraw <- utils::read.csv(file.path(sx_mi_dir, \"where.csv\"), colClasses = \"character\", "
             "check.names = FALSE)",
             "dat <- data.frame("]
    cols = []
    for n in names:
        v = view.var(n)
        a = alias[n]
        if v.is_categorical:
            k = len(v.levels or ())
            cols.append(f"  {a} = factor(as.integer(sx_raw[[\"{a}\"]]), levels = seq_len({k}L), "
                        f"labels = paste0(\"L\", seq_len({k}L)))")
        else:
            cols.append(f"  {a} = as.numeric(sx_raw[[\"{a}\"]])")
    lines.append(",\n".join(cols) + ",")
    lines.append("  check.names = FALSE)")
    # v1.6.0 I03: the cluster variable of two-level targets enters mice as an integer cluster code (identity kept)
    for c in dict.fromkeys(t.cluster for t in plan.targets if t.cluster is not None):
        lines.append(f"dat${alias[c]} <- as.integer(factor(dat${alias[c]}))   # cluster codes for the 2l methods")
    lines.append("where <- matrix(FALSE, nrow(dat), ncol(dat), dimnames = list(NULL, names(dat)))")
    for n in plan.visit_sequence():
        a = alias[n]
        lines.append(f"where[, \"{a}\"] <- sx_wraw[[\"{a}\"]] == \"1\"")
    meth = ", ".join(f"{alias[n]} = {r_str(mice_method(plan, view, n))}" for n in names)
    lines.append(f"method <- c({meth})")
    lines.append("pred <- matrix(0L, ncol(dat), ncol(dat), dimnames = list(names(dat), names(dat)))")
    for t in plan.targets:
        if t.predictors:
            ps = ", ".join(f"\"{alias[p]}\"" for p in t.predictors)
            lines.append(f"pred[\"{alias[t.name]}\", c({ps})] <- 1L")
        if t.cluster is not None:                      # v1.6.0 I03: cluster -2, random slopes 2
            lines.append(f"pred[\"{alias[t.name]}\", \"{alias[t.cluster]}\"] <- -2L")
            if t.random:
                rs = ", ".join(f"\"{alias[p]}\"" for p in t.random)
                lines.append(f"pred[\"{alias[t.name]}\", c({rs})] <- 2L")
    visit = [names.index(n) + 1 for n in plan.visit_sequence()]
    lines.append(f"visit <- c({', '.join(f'{i}L' for i in visit)})")
    blots = []
    delta = dict(plan.mnar)
    for t in plan.targets:
        items = []
        if t.method == "pmm":
            items.append(f"donors = {int(t.donors)}L")
        if t.name in delta:
            items.append(f"ums = \"{_delta_text(delta[t.name])}\"")
        if items:
            blots.append(f"{alias[t.name]} = list({', '.join(items)})")
    lines.append(f"blots <- list({', '.join(blots)})")
    lines.append("sx_result <- list(n = nrow(dat), p = ncol(dat), mice = as.character(utils::packageVersion(\"mice\")))")
    return "\n".join(lines) + "\n"


CHAIN_FUNCTION = r'''
sx_stats <- function(imp) {
  lapply(stats::setNames(nm = names(method)[method != ""]), function(v) {
    x <- imp$imp[[v]][[1]]
    if (is.null(x) || length(x) == 0L) return(list(n = 0L))
    if (is.factor(x)) list(n = length(x), counts = I(tabulate(as.integer(x), nlevels(x))))
    else list(n = length(x), mean = mean(x), sd = if (length(x) > 1L) stats::sd(x) else NULL)
  })
}
sx_chain <- function(sx_k, sx_seed, sx_maxit) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection")
  set.seed(sx_seed)
  sx_s <- .Random.seed
  for (sx_i in seq_len(sx_k)) sx_s <- parallel::nextRNGStream(sx_s)
  assign(".Random.seed", sx_s, envir = globalenv())
  imp <- mice::mice(dat, m = 1, maxit = 1, method = method, predictorMatrix = pred, where = where,
                    visitSequence = visit, blots = blots, seed = NA, printFlag = FALSE)
  sx_trace <- list(sx_stats(imp))
  for (sx_it in seq_len(sx_maxit - 1L)) {
    imp <- mice::mice.mids(imp, maxit = 1, printFlag = FALSE)
    sx_trace[[sx_it + 1L]] <- sx_stats(imp)
  }
  vars <- names(method)[method != ""]
  le <- imp$loggedEvents
  list(stream = sx_k, stream_seed = I(sx_s), iterations = imp$iteration,
       values = lapply(stats::setNames(nm = vars), function(v) {
         x <- imp$imp[[v]][[1]]
         if (is.factor(x)) I(as.integer(x)) else I(sprintf("%a", x))
       }),
       rows = lapply(stats::setNames(nm = vars), function(v) I(as.integer(rownames(imp$imp[[v]])))),
       method = as.list(imp$method), pred = I(as.vector(t(imp$predictorMatrix))),
       pred_names = I(rownames(imp$predictorMatrix)),
       logged = if (is.null(le)) list() else lapply(seq_len(nrow(le)), function(i) lapply(le[i, , drop = FALSE], as.character)),
       trace = sx_trace, mice = as.character(utils::packageVersion("mice")), rng = I(RNGkind()))
}
'''


def chain_call(plan: ImputationPlan, k: int) -> str:
    return (f"sx_result <- tryCatch(sx_chain({int(k)}L, {int(plan.seed)}L, {int(plan.maxit)}L), "
            "finally = RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\"))\n")


def reproduction_script(plan: ImputationPlan, view: FrozenView, data_dir: str, streams: Iterable[int]) -> str:
    """Full exact R code of a set: setup, the chain function and one call per stream (ordinary R / RStudio, with the
    data files written by the export of the set's inputs). Row-level data are never embedded in the code."""
    ks = list(streams)
    return (setup_script(plan, view, data_dir) + CHAIN_FUNCTION
            + f"sx_chains <- lapply(c({', '.join(f'{k}L' for k in ks)}), function(k) "
            f"tryCatch(sx_chain(k, {int(plan.seed)}L, {int(plan.maxit)}L), finally = RNGkind(\"Mersenne-Twister\", "
            "\"Inversion\", \"Rejection\")))\n")


# ---- verification of one chain ------------------------------------------------------------------------------------------

def _verify(plan: ImputationPlan, view: FrozenView, res: dict[str, Any]) -> tuple[dict[str, Any], str, str]:
    """(chain record, capability id or '', problem) for the raw R result of one chain."""
    names = list(plan.variables)
    alias = {n: view.var(n).alias for n in names}
    back = {a: n for n, a in alias.items()}
    rec: dict[str, Any] = {"stream": int(res["stream"]), "stream_seed": [int(x) for x in res["stream_seed"]],
                           "iterations": int(res["iterations"]), "mice": res["mice"], "rng": list(res["rng"])}
    if res["mice"] != plan.mice_version:
        return rec, "mi.engine.method_changed", f"mice {res['mice']} is not the pinned {plan.mice_version}"
    used = {back[a]: m for a, m in res["method"].items()}
    for n in names:
        want = mice_method(plan, view, n)
        if used.get(n, "") != want:
            return rec, "mi.engine.method_changed", f"{n}: planned {want!r}, mice used {used.get(n)!r}"
    rec["methods_used"] = {n: used[n] for n in names}
    order = [back[a] for a in res["pred_names"]]
    pm = np.asarray(res["pred"], dtype=int).reshape(len(order), len(order))
    for t in plan.targets:
        if not view.missing_mask(t.name).any():
            continue                                   # nothing imputed: mice does not use the row
        i = order.index(t.name)
        got = {order[j] for j in range(len(order)) if pm[i, j]}
        want = set(t.predictors) | ({t.cluster} if t.cluster is not None else set())
        if t.cluster is not None:                      # v1.6.0 I03: the two-level codes must be exactly as planned
            codes = {order[j]: int(pm[i, j]) for j in range(len(order)) if pm[i, j]}
            plan_codes = {p: (2 if p in t.random else 1) for p in t.predictors} | {t.cluster: -2}
            if codes != plan_codes:
                return rec, "mi.engine.method_changed", (f"{t.name}: predictor codes {codes} != planned {plan_codes}")
        if got != want:
            removed = want - got
            if got - want or not res.get("logged"):
                return rec, "mi.engine.method_changed", (f"{t.name}: predictors {sorted(got)} != planned "
                                                         f"{sorted(want)}")
            # mice removed planned predictors and logged it: recorded, and the set needs explicit review
            rec.setdefault("predictors_removed", {})[t.name] = sorted(removed)
    rec["logged_events"] = [dict(e) for e in res.get("logged") or []]
    imputed: dict[str, np.ndarray] = {}
    for n in plan.visit_sequence():
        a = alias[n]
        pos = np.flatnonzero(view.missing_mask(n))
        rows = np.asarray(res["rows"].get(a, []), dtype=int) - 1
        if not np.array_equal(rows, pos):
            return rec, "mi.engine.invariant_failed", f"{n}: imputed rows differ from the planned cells"
        raw = res["values"].get(a, [])
        v = view.var(n)
        if v.is_categorical:
            idx = np.asarray(raw, dtype="int64")
            if len(idx) != len(pos) or (len(idx) and (idx.min() < 1 or idx.max() > len(v.levels or ()))):
                return rec, "mi.engine.invariant_failed", f"{n}: imputed category outside the declared levels"
            imputed[n] = (idx - 1).astype("int32")
        else:
            try:
                vals = np.array([float.fromhex(x) for x in raw], dtype="float64")
            except (TypeError, ValueError):
                return rec, "mi.engine.invariant_failed", f"{n}: unreadable imputed value"
            if len(vals) != len(pos) or not np.isfinite(vals).all():
                return rec, "mi.engine.invariant_failed", f"{n}: missing or nonfinite imputed value"
            imputed[n] = vals
    obs = {n: view.values[n].to_numpy()[view.state(n) == CellState.OBSERVED] for n in names}
    for t in plan.targets:
        if t.method == "pmm":
            donors = set(np.asarray(obs[t.name], dtype="float64").tolist())
            if not all(x in donors for x in imputed[t.name].tolist()):
                return rec, "mi.engine.invariant_failed", f"{t.name}: a PMM value is not an observed donor value"
        if t.lower is not None and (imputed[t.name] < t.lower).any() or \
                t.upper is not None and (imputed[t.name] > t.upper).any():
            return rec, "mi.engine.invariant_failed", f"{t.name}: imputed value outside the declared bounds"
    if plan.passives:
        comp = {}
        for n in names:
            if view.var(n).is_categorical:
                continue
            col = view.values[n].to_numpy(dtype="float64").copy()
            if n in imputed:
                col[np.flatnonzero(view.missing_mask(n))] = imputed[n]
            comp[n] = col
        for p in plan.passives:
            src = p.expr.sources()
            calc = p.expr.evaluate({s: comp[s] for s in src})
            got = comp[p.name]
            ok = np.isnan(got) | (np.abs(calc - got) <= D.PASSIVE_TOL_ABS + D.PASSIVE_TOL_REL * np.abs(got))
            known = np.all([~np.isnan(comp[s]) for s in src], axis=0)
            if not (ok | ~known).all() or (np.isnan(got) & known & ~(view.state(p.name) == CellState.STRUCTURAL)).any():
                return rec, "mi.engine.invariant_failed", f"{p.name}: passive relation does not hold after imputation"
    if any(t.cluster is not None for t in plan.targets):
        from .multilevel import verify_level2

        bad = verify_level2(plan, view, imputed)
        if bad:
            return rec, "mi.engine.invariant_failed", bad
    rec["imputed"] = imputed
    rec["trace"] = _trace(plan, view, res["trace"])
    return rec, "", ""


def _trace(plan: ImputationPlan, view: FrozenView, tr: list[dict[str, Any]]) -> dict[str, Any]:
    alias = {view.var(n).alias: n for n in plan.variables}
    out: dict[str, Any] = {}
    for it in tr:
        for a, s in it.items():
            n = alias[a]
            d = out.setdefault(n, {"n": [], "mean": [], "sd": [], "counts": []})
            d["n"].append(int(s.get("n", 0)))
            if "counts" in s:
                d["counts"].append([int(c) for c in s["counts"]])
            else:
                d["mean"].append(s.get("mean"))
                d["sd"].append(s.get("sd"))
    return out


# ---- run ----------------------------------------------------------------------------------------------------------------

@dataclass
class RunOptions:
    rscript: str | None = None
    limits: D.ResourceLimits = D.ResourceLimits()
    chain_timeout: float = 600.0


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run(plan: ImputationPlan, view: FrozenView, workdir: str | Path, *, ds: Any = None,
        options: RunOptions | None = None, progress: Callable[[dict[str, Any]], None] | None = None,
        cancel: threading.Event | None = None, is_current: Callable[[], bool] | None = None,
        journal: str | Path | None = None, streams: Iterable[int] | None = None,
        base: store.ImputationSet | None = None, lineage: dict[str, Any] | None = None,
        worker_factory: Callable[[], Any] | None = None) -> store.ImputationSet:
    """Execute `plan` on `view` and return an ImputationSet (complete, or explicitly incomplete when cancelled /
    failed). `ds`: when given, the view must still describe it (before and after the run). `is_current`: the
    caller's context check (AppState.is_current); a run whose context changed is discarded."""
    options = options or RunOptions()
    flags = require_runnable(plan, view, options.limits)
    if ds is not None:
        view.verify_current(ds)
    cancel = cancel or threading.Event()
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    data, where = data_files(plan, view)
    (workdir / "data.csv").write_bytes(data)
    (workdir / "where.csv").write_bytes(where)
    setup = setup_script(plan, view, workdir.as_posix())
    # the RECORDED script names the data folder neutrally (never a local / profile path in a stored manifest); it is
    # the executed script with only that one string literal replaced
    recorded = setup_script(plan, view, DATA_DIR_PLACEHOLDER)
    inputs = {"data.csv": _sha(data), "where.csv": _sha(where), "setup_script_sha256": _sha(recorded.encode()),
              "chain_function_sha256": _sha(CHAIN_FUNCTION.encode()), "setup_script": recorded,
              "data_dir": DATA_DIR_PLACEHOLDER, "chain_function": CHAIN_FUNCTION}
    est = estimate(plan, view)
    ks = list(streams) if streams is not None else list(range(1, plan.m + 1))
    if base is not None and set(ks) & set(base.manifest["streams"]):
        raise MIRefusal("mi.store.integrity", "an extension may not reuse a stream of its parent set")
    if len(set(ks)) != len(ks) or any(not isinstance(k, int) or k < 1 for k in ks):
        raise MIRefusal("mi.store.integrity", "streams must be distinct positive integers")
    t0 = time.monotonic()
    chains: list[dict[str, Any]] = []
    engine_info: dict[str, Any] = {"schema": ENGINE_SCHEMA, "mice": plan.mice_version, "rng_kind": list(plan.rng_kind),
                                   "flags_at_run": [f.to_dict() for f in flags]}
    status, why = "complete", ""
    from ..rbridge.worker import REngineError, RScriptError, RWorker

    try:
        worker = worker_factory() if worker_factory else RWorker(options.rscript)
    except REngineError as e:
        raise MIRefusal("mi.engine.r_unavailable", str(e)) from None
    done = threading.Event()

    def watch() -> None:
        while not done.is_set():
            if cancel.wait(0.05):
                worker.kill()
                return

    watcher = threading.Thread(target=watch, daemon=True)
    try:
        if not cancel.is_set():
            worker.start()
            vers = worker.request("versions", {"packages": ["mice"]}).result or {}
            mv = (vers.get("packages") or {}).get("mice")
            engine_info.update({"r_version": vers.get("r_version"), "mice_installed": mv})
            if mv != plan.mice_version:
                raise MIRefusal("mi.engine.r_unavailable", f"mice {mv!r} found, {plan.mice_version} pinned")
            watcher.start()
        for k in ks:
            if cancel.is_set():
                status, why = "incomplete", reason("mi.engine.cancelled")
                break
            if time.monotonic() - t0 > options.limits.max_seconds:
                status, why = "incomplete", f"time budget {fmt_num(options.limits.max_seconds)} s reached (not lowered silently)"
                break
            t1 = time.monotonic()
            try:
                # B3-MAN-01: every chain is one self-contained, isolated request (setup + chain function + call on a
                # session reset to empty): no chain can inherit an object of another chain or run
                resp = worker.run(setup + CHAIN_FUNCTION + chain_call(plan, k), packages=["mice"],
                                  timeout=options.chain_timeout, isolate=True)
            except RScriptError as e:
                chains.append({"stream": k, "status": "failed", "capability_id": "mi.engine.chain_failed",
                               "error": str(e)[:2000]})
                _progress(progress, k, ks, chains)
                continue
            except REngineError as e:
                if cancel.is_set():
                    status, why = "incomplete", reason("mi.engine.cancelled")
                    break
                chains.append({"stream": k, "status": "failed", "capability_id": "mi.engine.chain_failed",
                               "error": str(e)[:2000]})
                status, why = "failed", f"R worker failure: {e}"
                break
            rec, cid, problem = _verify(plan, view, resp.result)
            rec["warnings"] = list(resp.warnings)
            rec["elapsed_s"] = time.monotonic() - t1
            if cid:
                rec.update({"status": "failed", "capability_id": cid, "error": problem})
                rec.pop("imputed", None)
            else:
                rec["status"] = "ok"
            chains.append(rec)
            _progress(progress, k, ks, chains)
            if journal is not None:
                _write_journal(journal, plan, view, chains, engine_info, inputs, est, t0, base, lineage)
    except MIRefusal:
        raise
    except REngineError as e:
        if not cancel.is_set():
            raise MIRefusal("mi.engine.r_unavailable", str(e)) from None
        status, why = "incomplete", reason("mi.engine.cancelled")
    finally:
        done.set()
        try:
            worker.stop()
        except Exception:  # noqa: BLE001 - a killed worker may already be gone
            pass
    if cancel.is_set() and status == "complete":
        status, why = "incomplete", reason("mi.engine.cancelled")
    failed = [c for c in chains if c.get("status") != "ok"]
    if status == "complete" and failed:
        status, why = "incomplete", f"{len(failed)} chain(s) failed: " + "; ".join(
            f"stream {c['stream']}: {c.get('capability_id')} {c.get('error', '')}"[:300] for c in failed)
    if is_current is not None and not is_current():
        raise MIRefusal("mi.engine.stale_context")
    if ds is not None:
        view.verify_current(ds)
    engine_info["cancelled"] = cancel.is_set()
    s = store.build(plan=plan, view=view, chains=chains, status=status, status_reason=why, engine_info=engine_info,
                    inputs=inputs, estimate=est, elapsed_s=time.monotonic() - t0, lineage=lineage, base=base)
    if journal is not None:
        Path(journal).unlink(missing_ok=True)
    return s


def _progress(cb, k: int, ks: list[int], chains: list[dict[str, Any]]) -> None:
    if cb is not None:
        cb({"stream": k, "done": len(chains), "total": len(ks), "ok": sum(1 for c in chains if c.get("status") == "ok"),
            "failed": sum(1 for c in chains if c.get("status") != "ok")})


def _write_journal(path, plan, view, chains, engine_info, inputs, est, t0, base, lineage) -> None:
    s = store.build(plan=plan, view=view, chains=chains, status="incomplete",
                    status_reason="journal of a run in progress", engine_info=engine_info, inputs=inputs,
                    estimate=est, elapsed_s=time.monotonic() - t0, lineage=lineage, base=base)
    s.save(path)


def recover_journal(path: str | Path) -> store.ImputationSet:
    """A run's journal after a crash: always an INCOMPLETE set (never eligible for pooling)."""
    s = store.from_bytes(Path(path).read_bytes())
    if s.status == "complete":
        raise MIRefusal("mi.store.integrity", "a journal can never be complete")
    return s


# ---- extension (independent new streams) --------------------------------------------------------------------------------

def plan_from_manifest(manifest: dict[str, Any]) -> ImputationPlan:
    import json

    d = dict(manifest["plan"])
    d["rationale"] = manifest.get("plan_rationale", [])
    return ImputationPlan.from_json(json.dumps(d))


def extend(base: store.ImputationSet, view: FrozenView, add: int, workdir: str | Path, **kw: Any) -> store.ImputationSet:
    """A NEW set = the complete `base` set's imputations unchanged + `add` imputations on the next unused streams.
    Lineage records the parent set id, its manifest SHA-256 and streams (no stream is ever reused)."""
    if not base.is_complete:
        raise MIRefusal("mi.store.incomplete", "only a complete set can be extended")
    if not isinstance(add, int) or isinstance(add, bool) or add < 1:
        raise MIRefusal("mi.plan.m_invalid", f"add = {add!r}")
    parent = plan_from_manifest(base.manifest)
    if parent.view_hash != view.view_hash:
        raise MIRefusal("mi.plan.view_mismatch")
    plan = parent.with_changes(m=base.m + add, user_overrides=parent.user_overrides + (("m_extension", base.m, base.m + add),))
    first = max(base.manifest["streams"]) + 1
    lineage = {"created_by": "extend", "parent_set_id": base.set_id, "parent_manifest_sha256": base.manifest_sha256,
               "parent_streams": list(base.manifest["streams"]), "parent_plan_id": parent.plan_id,
               "new_streams": list(range(first, first + add))}
    return run(plan, view, workdir, streams=range(first, first + add), base=base, lineage=lineage, **kw)
