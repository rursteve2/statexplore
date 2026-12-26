"""SEM engine: generated lavaan R code run through the R bridge (analysis.session.RSession), parsed into the typed
SEM result contract (SEM_RESULT_SCHEMA) on an ordinary AnalysisResult.

The recorded script (result.script) is the data-load script plus the body generated here: run in a fresh R session
it reproduces the fit exactly (no worker state, no StatExplore code besides the helpers written into the script).

Extension points (docs/v1.7.0/SEM_API.md): OUTPUT_BLOCKS (R lines + parser per output block), the estimator registry
(estimators.py), model / dataset checks (model.STRUCTURE_CHECKS, binding.DATASET_CHECKS), TABLE_BUILDERS (result
tables from the contract).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from ...core.schema import AnalysisResult, EngineInfo, Status, Table
from ...rbridge.codegen import r_num, r_str, r_vec
from . import numerics as N
from . import preflight as PF
from .binding import Binding, bind
from .model import SemModel
from .refusals import SemRefused
from .syntax import emit, rename_expr

KIND = "sem"
SEM_RESULT_SCHEMA = "sx-sem-result/1"
PACKAGES = ["lavaan"]


@dataclass(frozen=True)
class OutputBlock:
    """One block of R output. `r_lines(ctx)` returns R code that assigns `sx_blocks[[name]]` (it runs only after a
    successful fit, inside a tryCatch: a failing block is reported in the contract, never hidden); `parse(raw, ctx)`
    turns the R value into the contract payload. `applies(model)` selects the block."""
    name: str
    r_lines: Callable[["Ctx"], list[str]]
    parse: Callable[[Any, "Ctx"], Any]
    applies: Callable[[SemModel], bool] = lambda m: True
    packages: tuple[str, ...] = ()        # extra R packages the block needs (e.g. ("semTools",)), loaded only if applied


@dataclass
class Ctx:
    binding: Binding
    preflight: PF.Preflight

    @property
    def model(self) -> SemModel:
        return self.binding.model


OUTPUT_BLOCKS: dict[str, OutputBlock] = {}
# v170/path: R time limit rules, callable(model) -> seconds; the largest applies (default 300 s, e.g. bootstrap: more)
RUN_TIMEOUTS: list[Callable[[SemModel], float]] = []


def register_block(b: OutputBlock) -> None:
    if b.name in OUTPUT_BLOCKS and OUTPUT_BLOCKS[b.name] is not b:
        raise ValueError(f"output block {b.name!r} is already registered")
    OUTPUT_BLOCKS[b.name] = b


def _l(x: Any) -> list[Any]:
    return [] if x is None else (x if isinstance(x, list) else [x])


def _cols(raw: Any) -> list[dict[str, Any]]:
    """A data frame sent by jsonlite (column lists) as row dicts."""
    if not isinstance(raw, dict) or not raw:
        return []
    cols = {k: _l(v) for k, v in raw.items()}
    n = max(len(v) for v in cols.values())
    return [{k: (v[i] if i < len(v) else None) for k, v in cols.items()} for i in range(n)]


# ---- core blocks ------------------------------------------------------------------------------------------------------

def _params_r(ctx: Ctx) -> list[str]:
    conf = r_num(ctx.model.options.conf)
    return [
        f"sx_pe <- lavaan::parameterEstimates(sx_fit, ci = TRUE, level = {conf}, standardized = TRUE,",
        "  remove.system.eq = TRUE, remove.eq = FALSE, remove.ineq = FALSE, remove.def = FALSE,",
        "  remove.nonfree = FALSE, output = \"data.frame\")",
        "if (is.null(sx_pe$group)) sx_pe$group <- ifelse(sx_pe$op %in% c(\":=\", \"==\", \"<\", \">\"), 0L, 1L)",
        "sx_pt <- lavaan::parTable(sx_fit)",
        "sx_key <- function(d) paste(d$lhs, d$op, d$rhs, d$group, sep = \"\\r\")",
        "sx_m <- match(sx_key(sx_pe), sx_key(sx_pt))",
        "sx_pcols <- c(\"est\", \"se\", \"z\", \"pvalue\", \"ci.lower\", \"ci.upper\", \"std.lv\", \"std.all\")",
        "for (sx_c in setdiff(sx_pcols, names(sx_pe))) sx_pe[[sx_c]] <- NA_real_",
        "sx_blocks[[\"parameters\"]] <- list(lhs = I(sx_pe$lhs), op = I(sx_pe$op), rhs = I(sx_pe$rhs),",
        "  group = I(as.integer(sx_pe$group)), label = I(as.character(sx_pt$label[sx_m])),",
        "  free = I(as.integer(sx_pt$free[sx_m])), user = I(as.integer(sx_pt$user[sx_m])),",
        "  exo = I(as.integer(sx_pt$exo[sx_m])), est = I(sx_pe$est), se = I(sx_pe$se), z = I(sx_pe$z),",
        "  pvalue = I(sx_pe$pvalue), ci_lower = I(sx_pe$ci.lower), ci_upper = I(sx_pe$ci.upper),",
        "  std_lv = I(sx_pe$std.lv), std_all = I(sx_pe$std.all))",
    ]


def _params_parse(raw: Any, ctx: Ctx) -> list[dict[str, Any]]:
    t = ctx.binding.names
    back = t.from_r
    glab = ctx.binding.group_labels
    out = []
    for r in _cols(raw):
        op = r["op"]
        lhs = back.get(r["lhs"], r["lhs"])
        if op in (":=", "==", "<", ">"):
            rhs = rename_expr(r["rhs"], lambda s: back.get(s, s)) if r["rhs"] else ""
        else:
            rhs = back.get(r["rhs"], r["rhs"]) if r["rhs"] else ""
        g = int(r["group"] or 0)
        lab = r.get("label") or ""
        out.append({"lhs": lhs, "op": op, "rhs": rhs, "group": g,
                    "group_label": glab[g - 1] if glab and 0 < g <= len(glab) else "",
                    "label": back.get(lab, lab), "free": int(r["free"] or 0) if r.get("free") is not None else None,
                    "user": r.get("user"), "exo": r.get("exo"),
                    **{k: r.get(k) for k in ("est", "se", "z", "pvalue", "ci_lower", "ci_upper", "std_lv", "std_all")}})
    return out


FIT_BASIC = ("npar", "chisq", "df", "pvalue", "chisq.scaled", "df.scaled", "pvalue.scaled", "baseline.chisq",
             "baseline.df", "cfi", "tli", "rmsea", "rmsea.ci.lower", "rmsea.ci.upper", "srmr", "logl", "aic", "bic")


def _fit_r(ctx: Ctx) -> list[str]:
    if ctx.preflight.saturated_unavailable:          # v171/pre: only what the fitted likelihood itself defines
        return ["sx_blocks[[\"fit_basic\"]] <- list(npar = sx_fit@loglik$npar,",
                "  logl = sx_fit@loglik$loglik, aic = sx_fit@loglik$AIC, bic = sx_fit@loglik$BIC)"]
    return ["sx_fm <- lavaan::fitMeasures(sx_fit)",
            f"sx_fm <- sx_fm[intersect({r_vec(list(FIT_BASIC))}, names(sx_fm))]",
            "sx_blocks[[\"fit_basic\"]] <- as.list(stats::setNames(as.numeric(sx_fm), names(sx_fm)))"]


def _fit_parse(raw: Any, ctx: Ctx) -> dict[str, Any]:
    return {k: raw.get(k) for k in FIT_BASIC if isinstance(raw, dict) and k in raw}


register_block(OutputBlock("parameters", _params_r, _params_parse))
register_block(OutputBlock("fit_basic", _fit_r, _fit_parse))


# ---- R generation -----------------------------------------------------------------------------------------------------

def analysis_view(ds: Any, model: SemModel) -> Any:
    """The dataset as the model sees it: ordinal / binary variables listed in treat_continuous are analysed with their
    numeric codes (an explicit, recorded analysis-specific treatment; the project dataset is unchanged)."""
    from ..measurement import TreatmentError, VariableTreatment, apply_treatments

    # listing a variable in treat_continuous IS the user's explicit acknowledgement (and, for a numeric nominal
    # variable, the confirmation that its codes are quantities); it is recorded in the model and the script
    ts = [VariableTreatment(n, "continuous", acknowledged=True, numeric_confirmed=True)
          for n in model.options.treat_continuous if ds.var(n).is_categorical]
    try:
        return apply_treatments(ds, ts) if ts else ds
    except TreatmentError as e:
        raise SemRefused("sem.model.nominal_indicator", str(e)) from None


def lavaan_args(b: Binding) -> list[tuple[str, str]]:
    from .estimators import ESTIMATORS

    m, o, t = b.model, b.model.options, b.names
    args = [("model", "sx_model"), ("data", "sx_d")]
    args += list(ESTIMATORS[o.estimator].lavaan_args(m).items())
    args.append(("std.lv", "TRUE" if o.std_lv else "FALSE"))
    if o.ordered:
        args.append(("ordered", r_vec([t.r(n) for n in o.ordered])))
    if o.group:
        args += [("group", r_str(t.r(o.group))), ("group.label", r_vec(b.group_labels))]
        if o.group_equal:
            args.append(("group.equal", r_vec(list(o.group_equal))))
        if o.group_partial:
            from .model import partial_param

            rel = []
            for txt in o.group_partial:
                p = partial_param(txt, m)
                rel.append(f"{t.r(p.lhs)}~1" if p.op == "~1" else f"{t.r(p.lhs)}{p.op}{t.r(p.rhs)}")
            args.append(("group.partial", r_vec(rel)))
    return args


# v171/pre (AUD170-001): the pinned lavaan stops with "subscript out of bounds" while estimating the SATURATED model
# when an item or a pair has no observed values, whether or not the user's model is identified. A model the preflight
# found identified is estimated without it: same likelihood, estimator and information, no test, no baseline (starting
# values: numerics.py, sx_num_start). SATURATED_BLOCKS need that model.
NO_SATURATED_ARGS = (("h1", "FALSE"), ("baseline", "FALSE"), ("test", '"none"'))
SATURATED_BLOCKS = ("residuals", "modindices")
FIT_UNAVAILABLE = ("No chi-square test and no fit index exist for this result: an item or a pair of items has no "
                   "observed values (in a group), so the saturated model they compare with does not exist. The estimates, "
                   "standard errors and the log-likelihood use the observed values only")


def build_body(ctx: Ctx, blocks: tuple[str, ...] | None = None) -> str:
    """`blocks`: only these output blocks (None = every applicable block; () = none, e.g. for nested tests)."""
    b, m, o, t = ctx.binding, ctx.model, ctx.model.options, ctx.binding.names
    obs = [t.r(n) for n in m.observed()]
    grp = t.r(o.group) if o.group else None
    L = ["# ---- StatExplore: structural equation model (lavaan) ----",
         f"# Model identity (SHA-256 of the canonical model JSON): {m.model_hash()}",
         "# Names: R identifiers in this script -> model names"]
    for name, rid in t.to_r.items():
        L.append(f"#   {rid} = {json.dumps(name, ensure_ascii=False)} ({t.kind[name]})")
    if any(i["observed"] < i["rows"] for i in ctx.preflight.item_coverage):       # v171/pre (AUD170-001)
        L += [f"# {json.dumps(x, ensure_ascii=False)[1:-1]}" for x in PF.coverage_lines(vars(ctx.preflight))]
    L += [f"sx_vars <- {r_vec(obs)}"]
    if grp:
        L += [f"sx_d <- dat[, c(sx_vars, {r_str(grp)}), drop = FALSE]",
              f"sx_d[[{r_str(grp)}]] <- as.character(sx_d[[{r_str(grp)}]])",
              f"sx_d <- sx_d[!is.na(sx_d[[{r_str(grp)}]]) & sx_d[[{r_str(grp)}]] %in% {r_vec(b.group_labels)}, ,"
              " drop = FALSE]  # rows without a modelled group are excluded (reported in the preflight)"]
    else:
        L.append("sx_d <- dat[, sx_vars, drop = FALSE]")
    for n in m.observed():
        a = t.r(n)
        if b.kinds[n] == "ordered":
            if b.categorical[n]:
                L.append(f"sx_d${a} <- ordered(as.character(sx_d${a}), levels = {r_vec(b.level_labels[n])})")
            else:
                L.append(f"sx_d${a} <- ordered(sx_d${a}, levels = c({', '.join(r_num(x) for x in b.levels[n])}))")
        else:
            L.append(f"sx_d${a} <- as.numeric(sx_d${a})")
    if o.missing == "listwise":
        L.append("sx_d <- sx_d[stats::complete.cases(sx_d[, sx_vars, drop = FALSE]), , drop = FALSE]  # listwise")
    L.append(N.helpers_r().rstrip("\n"))             # v171/pre: before sx_model (invariance reuses everything above it)
    L.append("sx_model <- " + r_str(emit(m, name=t.r, label=t.r)))
    pairs = lavaan_args(b)
    if ctx.preflight.saturated_unavailable:                  # v171/pre: see NO_SATURATED_ARGS
        L.append("# An item or item pair has no observed values: the saturated model does not exist, so neither it nor "
                 "a test is computed")
        pairs = [(k, v) for k, v in pairs if k not in dict(NO_SATURATED_ARGS)] + list(NO_SATURATED_ARGS)
    args = ",\n  ".join(f"{k} = {v}" for k, v in pairs)
    L += [N.OPEN,
          f"sx_fit <- tryCatch(lavaan::sem(\n  {args}), error = function(e) e)",
          "sx_blocks <- list()",
          "sx_block_errors <- list()",
          "if (inherits(sx_fit, \"error\")) {",
          "  sx_result <- list(engine_error = conditionMessage(sx_fit))",
          "} else {"]
    for name, blk in OUTPUT_BLOCKS.items():
        if not blk.applies(m) or (blocks is not None and name not in blocks):
            continue
        if ctx.preflight.saturated_unavailable and name in SATURATED_BLOCKS:
            continue
        body = "\n".join("    " + x for x in blk.r_lines(ctx))
        L += [f"  # output block: {name}",
              "  tryCatch({", body,
              f"  }}, error = function(e) sx_block_errors[[{r_str(name)}]] <<- conditionMessage(e))"]
    L += [
        "  sx_idx <- lavaan::lavInspect(sx_fit, \"case.idx\")",
        "  if (!is.list(sx_idx)) sx_idx <- list(sx_idx)",
        "  sx_rows <- unname(lapply(sx_idx, function(i) as.integer(rownames(sx_d))[i]))",
        "  sx_result <- list(",
        "    converged = isTRUE(lavaan::lavInspect(sx_fit, \"converged\")),",
        "    iterations = as.integer(lavaan::lavInspect(sx_fit, \"iterations\")),",
        "    post_check = isTRUE(suppressWarnings(lavaan::lavInspect(sx_fit, \"post.check\"))),",
        "    nobs = I(as.integer(lavaan::lavInspect(sx_fit, \"nobs\"))),",
        "    rows = lapply(sx_rows, I),",
        "    n_data_rows = nrow(sx_d),",
        "    options = lavaan::lavInspect(sx_fit, \"options\")[c(\"estimator\", \"se\", \"test\", \"missing\", "
        "\"std.lv\", \"meanstructure\", \"fixed.x\", \"parameterization\", \"information\", \"optim.method\", "
        "\"information.bread\", \"h1.information\", \"observed.information\")],",
        "    lavaan_version = as.character(utils::packageVersion(\"lavaan\")),",
        "    r_version = R.version.string,",
        "    blocks = sx_blocks, block_errors = sx_block_errors)",
        "}",
        N.CLOSE,
    ]
    return "\n".join(L) + "\n"


# ---- v170/integ: data snapshot and recorded input check ------------------------------------------------------------

def snapshot(ds: Any) -> Any:
    """A private copy of the dataset for a background fit, taken on the GUI thread BEFORE dispatch (v170/integ: the R
    thread must never read the live dataset, which the user may edit while the fit runs). The raw frame is immutable
    (frozen buffers, AUD136-01) and shared; variable metadata, derived variables, filters, holdout and every cache are
    copied, so the snapshot has the data identity of the moment it was taken."""
    import copy

    if ds is None:
        return None
    return copy.deepcopy(ds, {id(ds.raw): ds.raw})


INPUT_CHECK_HEAD = "# ---- StatExplore: input check (the data file must be the data this result analysed) ----"
INPUT_CHECK_END = "# ---- end of input check ----"


def input_check_r(sha: str) -> str:
    """R lines that stop unless `sx_data_file` (located by the data-load script) has the SHA-256 `sha`."""
    return (f"{INPUT_CHECK_HEAD}\n"
            f'sx_input_sha256 <- "{sha}"  # SHA-256 of the data file read above, recorded with the result\n'
            "if (!identical(unname(tools::sha256sum(sx_data_file)), sx_input_sha256))\n"
            "  stop(\"The data file \", sx_data_file, \" is not the data this SEM result analysed (SHA-256 differs): \",\n"
            "       \"this run would not be a replay of the result.\", call. = FALSE)\n"
            f"{INPUT_CHECK_END}\n")


def input_check(session: Any, view: Any) -> str:
    """The input check for the data the worker reads for `view` (synchronizes the worker first; '' for sessions
    without a data state, e.g. test stand-ins). Prepended to the body, so the recorded script = what the worker
    evaluated: a replay on the same data is unchanged, on other data it stops."""
    ensure = getattr(session, "ensure_data", None)
    if ensure is None:
        return ""
    ensure(view)
    sha = (getattr(session, "bound", None) or {}).get("input_sha256") or ""
    return input_check_r(sha) if sha else ""


# ---- run --------------------------------------------------------------------------------------------------------------

def _not_run(model: SemModel, title: str, ref: SemRefused, pre: PF.Preflight | None = None,
             binding: Binding | None = None) -> AnalysisResult:
    res = AnalysisResult(kind=KIND, title=title, engine=EngineInfo("R", "not run"), script="",
                         inputs={"analysis": KIND, "model": model.to_dict()}, status=Status.INVALID,
                         messages=[ref.text()])
    res.values["refusal"] = ref.as_dict()
    res.values["sem"] = {"schema": SEM_RESULT_SCHEMA, "state": "refused", "model": model.to_dict(),
                         "model_hash": model.model_hash(),
                         "data_identity": binding.data_identity if binding else None,
                         "preflight": pre.to_dict(with_rows=False) if pre else None, "refusal": ref.as_dict()}
    return res


def prepare(ds: Any, model: SemModel) -> tuple[Binding, Any, PF.Preflight]:
    """Bind + preflight without fitting (the builder's preview). Raises SemRefused for model / dataset refusals."""
    b = bind(model, ds)
    view = analysis_view(ds, b.model)
    return b, view, PF.run(b, view)


def fit(session: Any, ds: Any, model: SemModel, *, title: str | None = None) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Fit `model` to `ds`. Refusals (model, options, dataset, preflight blockers) return an INVALID result without
    running R; an R / lavaan error returns FAILED; otherwise OK / WARNING with the full contract in values['sem']."""
    title = title or ("Multigroup " if model.options.group else "") + f"SEM ({model.options.estimator})"
    try:
        b, view, pre = prepare(ds, model)
    except SemRefused as e:
        return _not_run(model, title, e), {}
    if pre.blocked:
        first = pre.blockers()[0]
        ref = SemRefused(first.rid, "; ".join(i.detail for i in pre.blockers() if i.rid == first.rid))
        return _not_run(b.model, title, ref, pre, b), {}
    ctx = Ctx(b, pre)
    body = build_body(ctx)
    inputs = {"analysis": KIND, "model": b.model.to_dict(), "model_hash": b.model.model_hash(),
              "names": b.names.to_dict()}
    pk = list(PACKAGES)
    for blk in OUTPUT_BLOCKS.values():
        if blk.applies(b.model):
            pk += [x for x in blk.packages if x not in pk]
    timeout = max([300.0] + [float(rule(b.model)) for rule in RUN_TIMEOUTS])
    body = input_check(session, view) + body           # v170/integ: the recorded script checks its input
    result, raw = session.run(view, kind=KIND, title=title, body=body, packages=pk, inputs=inputs, timeout=timeout)
    result.seed = b.model.options.seed
    result.missing_data = pre.rule
    contract: dict[str, Any] = {
        "schema": SEM_RESULT_SCHEMA, "state": "fitted", "model": b.model.to_dict(), "model_hash": b.model.model_hash(),
        "data_identity": b.data_identity, "binding": b.to_dict(), "options": b.model.options.to_dict(),
        "seed": b.model.options.seed, "preflight": pre.to_dict(with_rows=False),
        "sample": {"analysis_n": pre.analysis_n, "per_group": pre.per_group, "case_id_kind": "row number (1-based "
                   "position in the imported data; no identifier values)", "case_rows": pre.case_rows,
                   "case_rows_sha256": pre.case_rows_sha256()},
        "engine": {"R": result.engine.version, "packages": dict(result.engine.packages)},
        "warnings": [m[len("R warning: "):] if m.startswith("R warning: ") else m for m in result.messages],
        "lavaan_syntax_r": emit(b.model, name=b.names.r, label=b.names.r), "syntax": emit(b.model),
    }
    result.values["sem"] = contract
    if b.model.options.estimator != "WLSMV":
        N.drop_unit_warnings(result)                  # v171/pre: contract["warnings"] above keeps them
    if PF.fiml_disclosure(pre):                       # v170/fix2 (review F-3): never a silent sample rule
        result.messages.append(PF.fiml_disclosure(pre))
    result.messages += PF.coverage_notes(pre)         # v171/pre
    if pre.saturated_unavailable:
        contract["fit_unavailable"] = FIT_UNAVAILABLE
        result.messages.append(FIT_UNAVAILABLE + ".")
        if result.status is Status.OK:
            result.status = Status.WARNING
    from .binding import cluster_notice

    if cluster_notice(ds):                            # v170/fix2 (review F-4)
        contract["design_notice"] = cluster_notice(ds)
        result.messages.append(contract["design_notice"])
    if raw is None:
        contract["state"] = "failed"
        return result, {}
    if raw.get("engine_error"):
        ref = SemRefused("sem.engine.failed", _rename_msg(str(raw["engine_error"]), b))
        result.status = Status.FAILED
        result.messages.insert(0, ref.text())
        result.values["refusal"] = ref.as_dict()
        contract.update(state="failed", refusal=ref.as_dict())
        return result, {}
    contract["convergence"] = {"converged": bool(raw.get("converged")), "iterations": raw.get("iterations"),
                               "post_check": bool(raw.get("post_check"))}
    contract["lavaan_options"] = raw.get("options")
    contract["numerical_method"] = N.METHOD_TEXT
    contract["engine"].update(lavaan=raw.get("lavaan_version"), r_version=raw.get("r_version"))
    blocks, errors = raw.get("blocks") or {}, raw.get("block_errors") or {}
    contract["blocks"] = {}
    for name, blk in OUTPUT_BLOCKS.items():
        if not blk.applies(b.model):
            continue
        if name in errors:
            contract["blocks"][name] = {"error": _rename_msg(str(errors[name]), b)}
            result.messages.append(f"Output block {name} failed: {contract['blocks'][name]['error']}")
            continue
        if pre.saturated_unavailable and name in SATURATED_BLOCKS:
            contract["blocks"][name] = {"error": FIT_UNAVAILABLE}
            continue
        contract["blocks"][name] = blk.parse(blocks.get(name), ctx)
    contract["parameters"] = contract["blocks"].get("parameters") or []
    contract["fit"] = contract["blocks"].get("fit_basic") or {}
    contract["warnings"] = [_rename_msg(w, b) for w in contract["warnings"]]
    result.messages = [_rename_msg(x, b) for x in result.messages]
    # the analysed sample must be the previewed one (no silent dropping)
    lav_rows = sorted(int(r) for g in _l(raw.get("rows")) for r in _l(g))
    contract["sample"]["engine_rows_sha256"] = PF.rows_sha256(lav_rows)
    contract["sample"]["nobs"] = _l(raw.get("nobs"))
    result.n_used = len(lav_rows)
    if lav_rows != sorted(pre.case_rows):
        ref = SemRefused("sem.engine.failed", f"lavaan analysed {len(lav_rows)} rows, the preflight sample has "
                                              f"{len(pre.case_rows)}; the result is withheld (no silent dropping)")
        result.status = Status.FAILED
        result.messages.insert(0, ref.text())
        result.values["refusal"] = ref.as_dict()
        contract.update(state="failed", refusal=ref.as_dict())
        return result, {}
    if not contract["convergence"]["converged"]:
        result.status = Status.WARNING
        result.messages.insert(0, "The estimation did not converge: the estimates are not interpretable.")
    elif not contract["convergence"]["post_check"]:
        result.status = Status.WARNING
        result.messages.append("Check: the solution is not admissible (lavaan post-check failed, e.g. a negative "
                               "variance or a non-positive-definite latent covariance matrix).")
    for hook in POST_FIT:          # v170/cfa extension point: contract enrichment, admissibility, status
        hook(result, contract, ctx)
    result.tables = mark_tables([tb for build in TABLE_BUILDERS for tb in build(contract)], contract)
    return result, {}


NI_NOTE = "NOT INTERPRETABLE (see Admissibility): shown for diagnosis only, do not interpret or report. "


def mark_tables(tables: list[Table], c: dict[str, Any]) -> list[Table]:
    """v170/fix2 (review F-5 / F-10): every results table of a solution that is not interpretable carries the verdict
    in its notes (the Admissibility table states it itself). Titles stay unchanged (they are lookup keys)."""
    if (c.get("admissibility") or {}).get("interpretable") is not False:
        return tables
    for t in tables:
        if t.name != "Admissibility" and not (t.notes or "").startswith(NI_NOTE):
            t.notes = NI_NOTE + (t.notes or "")
    return tables


def _rename_msg(text: str, b: Binding) -> str:
    """lavaan messages mention R identifiers; show the model names."""
    import re

    back = b.names.from_r
    return re.sub(r"\b(v\d{3,4}|sx_[fld]\d+)\b", lambda mm: back.get(mm.group(1), mm.group(1)), text)


# ---- result tables (extension point: append a callable(contract) -> list[Table]) ------------------------------------

def _param_table(c: dict[str, Any]) -> list[Table]:
    cols = ["group", "lhs", "op", "rhs", "label", "free", "est", "se", "z", "pvalue", "ci_lower", "ci_upper",
            "std_all"]
    rows = [[p["group_label"], p["lhs"], p["op"], p["rhs"], p["label"], p["free"], p["est"], p["se"], p["z"],
             p["pvalue"], p["ci_lower"], p["ci_upper"], p["std_all"]] for p in c.get("parameters", [])]
    title = "Parameter estimates"
    if (c.get("admissibility") or {}).get("interpretable") is False:      # v170/cfa
        title += " - NOT INTERPRETABLE (see Admissibility)"
    return [Table(title, cols, rows, notes="free = 0: fixed (or defined / constraint); std_all: "
                                                          "completely standardized")]


def _fit_table(c: dict[str, Any]) -> list[Table]:
    f = c.get("fit") or {}
    return [Table("Model fit", ["measure", "value"], [[k, v] for k, v in f.items()])] if f else []


def _sample_table(c: dict[str, Any]) -> list[Table]:
    pre = c["preflight"]
    rows = [[g["group"] or "all", g["rows"], g["analysis_n"]] for g in pre["per_group"]]
    out = [Table("Analysis sample", ["group", "rows", "analysis_n"], rows, notes="; ".join(pre["reasons"]))]
    if pre.get("item_coverage"):                      # v171/pre (AUD170-001)
        out.append(Table("Item coverage", ["group", "item", "observed values", "rows", "percent observed"], [
            [i["group"] or "all", i["display"], i["observed"], i["rows"],
             round(100.0 * i["observed"] / i["rows"], 1) if i["rows"] else None] for i in pre["item_coverage"]],
            notes="Observed values of each item, not complete rows. " + " ".join(PF.coverage_lines(pre))))
    return out


TABLE_BUILDERS: list[Callable[[dict[str, Any]], list[Table]]] = [_param_table, _fit_table, _sample_table]

# Post-fit hooks (v170/cfa): callable(result, contract, ctx) run after a successful, sample-checked fit and before the
# tables are built; they add contract fields and may lower the status (never raise it).
POST_FIT: list[Callable[[AnalysisResult, dict[str, Any], Ctx], None]] = []

# ---- v170/cfa (group B) registrations: blocks, hooks, table builders ----
from . import cfa as _cfa  # noqa: E402,F401

# ---- workstream meas (group D): measurement-quality block and multigroup tables register here ------------------------
from . import quality as _meas_quality  # noqa: E402,F401
from . import multigroup as _meas_multigroup  # noqa: E402,F401
