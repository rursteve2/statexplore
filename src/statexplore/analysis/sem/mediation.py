"""Mediation: observed and latent, parallel and serial paths, named indirect / direct / total effects as defined
parameters (workstream path; tracker C05, C06; spec 02 section C).

* `MediationSpec` + `build(spec)`: an auditable model definition. Every indirect path from x to y through the
  mediators gets its own named defined parameter (``ind_1``, ``ind_2``, ``ind_1_2`` = x -> M1 -> M2 -> y, ...), plus
  ``ind_total`` (sum), ``direct`` (x -> y) and ``total`` (direct + ind_total). Labels and defined names are fixed
  (``med_a1``, ``med_b1``, ``med_d1_2``, ``med_c``; names refused if they clash with a model name). Parallel
  mediators have no path between them (their residual covariance is optional, `mediator_covariances`); serial
  mediators form a chain in the listed order with every forward path (M_i -> M_j, i < j). Covariates predict every
  mediator and the outcome (unlabelled). Latent constructs are given by `measurement` (factor -> indicators).
* Output block ``defined_effects`` (any model with ``:=``): each defined parameter with its kind (indirect = product
  of path labels, direct = one path label, total / sum = sum of terms), the delta-method SE / CI from lavaan (the
  default uncertainty), std_all, the outcome scale, and an independent product / sum check: the expression is
  re-evaluated in Python from the fitted component parameters and must equal lavaan's value to 1e-10 (relative for
  |value| > 1). For a model built from a MediationSpec the total effect is also checked against the reduced-form
  total effect [(I - B)^-1]_{y,x} of the fitted structural coefficients (sum over ALL directed paths) to 1e-10.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

import numpy as np

from . import engine as E
from . import paths as P
from .model import Defined, Param, SemModel, SemOptions, _EXPR_TOKEN
from .refusals import SemRefused, declare
from ...core.schema import Table

ALGEBRA_TOL = 1e-10

declare("sem.mediation.bad_spec",
        "the mediation specification is not valid (a role is empty, repeated, or a mediator is also the predictor "
        "or the outcome)", "name one predictor, one outcome and at least one distinct mediator; covariates must be "
        "other variables")


@dataclass(frozen=True)
class MediationSpec:
    x: str
    mediators: tuple[str, ...]
    y: str
    serial: bool = False                          # chain in the listed order (every forward path M_i -> M_j)
    covariates: tuple[str, ...] = ()              # observed predictors of every mediator and of the outcome
    mediator_covariances: bool = False            # parallel only: residual covariances among the mediators
    measurement: dict[str, tuple[str, ...]] = field(default_factory=dict)   # factor -> indicators (latent roles)

    def to_dict(self) -> dict[str, Any]:
        return {"x": self.x, "mediators": list(self.mediators), "y": self.y, "serial": self.serial,
                "covariates": list(self.covariates), "mediator_covariances": self.mediator_covariances,
                "measurement": {k: list(v) for k, v in self.measurement.items()}}


def _check_spec(s: MediationSpec) -> None:
    roles = [s.x, s.y, *s.mediators, *s.covariates]
    if not s.mediators or not s.x or not s.y or len(set(roles)) != len(roles):
        raise SemRefused("sem.mediation.bad_spec", f"x={s.x!r}, mediators={list(s.mediators)}, y={s.y!r}, "
                                                   f"covariates={list(s.covariates)}")
    if s.serial and s.mediator_covariances:
        raise SemRefused("sem.mediation.bad_spec", "serial mediators are linked by paths; their residual covariance "
                                                   "would lie on a directed path")
    for f, ind in s.measurement.items():
        if not ind:
            raise SemRefused("sem.mediation.bad_spec", f"factor {f!r} has no indicators")


def indirect_paths(s: MediationSpec) -> list[tuple[int, ...]]:
    """Mediator index sequences (1-based) of every indirect path x -> ... -> y."""
    k = len(s.mediators)
    if not s.serial:
        return [(i,) for i in range(1, k + 1)]
    return [c for r in range(1, k + 1) for c in combinations(range(1, k + 1), r)]


def build(spec: MediationSpec, options: SemOptions | None = None, *, title: str | None = None) -> SemModel:
    _check_spec(spec)
    params: list[Param] = []
    for f, ind in spec.measurement.items():
        params += [Param("=~", f, i) for i in ind]
    lab = lambda t: (t,)  # noqa: E731
    med = spec.mediators
    for j, mj in enumerate(med, 1):
        params.append(Param("~", mj, spec.x, label=lab(f"med_a{j}")))
        if spec.serial:
            params += [Param("~", mj, med[i - 1], label=lab(f"med_d{i}_{j}")) for i in range(1, j)]
        params += [Param("~", mj, c) for c in spec.covariates]
    params += [Param("~", spec.y, mj, label=lab(f"med_b{j}")) for j, mj in enumerate(med, 1)]
    params.append(Param("~", spec.y, spec.x, label=lab("med_c")))
    params += [Param("~", spec.y, c) for c in spec.covariates]
    if spec.mediator_covariances:
        params += [Param("~~", a, b) for a, b in combinations(med, 2)]
    defined = []
    for seq in indirect_paths(spec):
        terms = [f"med_a{seq[0]}"] + [f"med_d{a}_{b}" for a, b in zip(seq, seq[1:])] + [f"med_b{seq[-1]}"]
        defined.append(Defined("ind_" + "_".join(map(str, seq)), "*".join(terms)))
    defined += [Defined("ind_total", " + ".join(d.name for d in defined)), Defined("direct", "med_c"),
                Defined("total", "direct + ind_total")]
    meta = {"title": title or ("Serial" if spec.serial else "Parallel") + " mediation", "mediation": spec.to_dict()}
    return SemModel(tuple(params), tuple(defined), (), options or SemOptions(), meta).validate()


# ---- expression evaluation (the allowlist of model.parse_expr: numbers, names, + - * / ^ and parentheses) -----------

def _tokens(text: str) -> list[tuple[str, str]]:
    out, pos = [], 0
    text = text.strip()
    while pos < len(text):
        mm = _EXPR_TOKEN.match(text, pos)
        if not mm or mm.end() == pos:
            raise SemRefused("sem.model.undefined_label", f"cannot read {text!r}")
        kind = mm.lastgroup
        out.append((kind, mm.group(kind)))
        pos = mm.end()
        while pos < len(text) and text[pos].isspace():
            pos += 1
    return out


def evaluate(expr: str, values: dict[str, float]) -> float:
    """R arithmetic on the expression allowlist (^ binds tighter than unary minus, right-associative)."""
    toks = _tokens(expr)
    i = 0

    def peek() -> str | None:
        return toks[i][1] if i < len(toks) else None

    def take() -> tuple[str, str]:
        nonlocal i
        i += 1
        return toks[i - 1]

    def add() -> float:
        v = mul()
        while peek() in ("+", "-"):
            v = v + mul() if take()[1] == "+" else v - mul()
        return v

    def mul() -> float:
        v = unary()
        while peek() in ("*", "/"):
            v = v * unary() if take()[1] == "*" else v / unary()
        return v

    def unary() -> float:
        if peek() in ("-", "+"):
            return -unary() if take()[1] == "-" else unary()
        return power()

    def power() -> float:
        v = atom()
        if peek() == "^":
            take()
            return v ** unary()
        return v

    def atom() -> float:
        kind, t = take()
        if kind == "num":
            return float(t)
        if kind == "name":
            return float(values[t])
        if t == "(":
            v = add()
            take()
            return v
        raise SemRefused("sem.model.undefined_label", f"cannot read {expr!r}")

    v = add()
    if i != len(toks):
        raise SemRefused("sem.model.undefined_label", f"cannot read {expr!r}")
    return v


def classify(expr: str, path_labels: set[str], kinds: dict[str, str] | None = None) -> str:
    """indirect (a product of >= 2 path labels), direct (one path label), indirect_total (a sum of indirect
    effects), total (another sum of terms), other. `kinds`: the kinds of the defined parameters before this one."""
    kinds = kinds or {}
    toks = _tokens(expr)
    names = [t for k, t in toks if k == "name"]
    ops = {t for k, t in toks if k == "op"}
    nums = [t for k, t in toks if k == "num"]
    if len(names) == 1 and not ops and not nums and (names[0] in path_labels or kinds.get(names[0]) == "direct"):
        return "direct"
    if ops == {"*"} and not nums and len(names) >= 2 and all(n in path_labels for n in names):
        return "indirect"
    if ops == {"+"} and not nums and names and all(kinds.get(n) == "indirect" for n in names):
        return "indirect_total"
    if "+" in ops and not ops & {"-", "/", "^"}:
        return "total"
    return "other"


# ---- output block --------------------------------------------------------------------------------------------------

def _applies(m: SemModel) -> bool:
    return bool(m.defined)


def _effects_r(ctx: E.Ctx) -> list[str]:
    from ...rbridge.codegen import r_num

    return [
        f"sx_ef <- lavaan::parameterEstimates(sx_fit, ci = TRUE, level = {r_num(ctx.model.options.conf)}, "
        "standardized = TRUE, remove.def = FALSE)",
        'sx_ef <- sx_ef[sx_ef$op == ":=", , drop = FALSE]',
        "sx_ept <- lavaan::parTable(sx_fit)",
        'sx_esel <- sx_ept$label != "" & sx_ept$op != ":="',
        'sx_ereg <- sx_ept$op == "~"',
        'sx_blocks[["defined_effects"]] <- list(name = I(sx_ef$lhs), expr = I(sx_ef$rhs), est = I(sx_ef$est),',
        "  se = I(sx_ef$se), z = I(sx_ef$z), pvalue = I(sx_ef$pvalue), ci_lower = I(sx_ef$ci.lower),",
        "  ci_upper = I(sx_ef$ci.upper), std_all = I(sx_ef$std.all),",
        "  label = I(sx_ept$label[sx_esel]), label_op = I(sx_ept$op[sx_esel]), label_est = I(sx_ept$est[sx_esel]),",
        "  reg_lhs = I(sx_ept$lhs[sx_ereg]), reg_rhs = I(sx_ept$rhs[sx_ereg]), reg_est = I(sx_ept$est[sx_ereg]),",
        "  reg_group = I(as.integer(sx_ept$group[sx_ereg])))",
    ]


def _num(x: Any) -> float | None:
    return None if x is None else float(x)


def reduced_form_total(reg: list[tuple[str, str, float]], x: str, y: str) -> float:
    """[(I - B)^-1]_{y,x} for the structural coefficients (outcome, predictor, est) of one group."""
    names = sorted({n for o, p, _ in reg for n in (o, p)})
    ix = {n: i for i, n in enumerate(names)}
    B = np.zeros((len(names), len(names)))
    for o, p, e in reg:
        B[ix[o], ix[p]] = e
    return float(np.linalg.inv(np.eye(len(names)) - B)[ix[y], ix[x]])


def _effects_parse(raw: Any, ctx: E.Ctx) -> dict[str, Any]:
    back = ctx.binding.names.from_r
    m = ctx.model
    L = lambda k: E._l(raw.get(k))  # noqa: E731
    values: dict[str, float] = {}
    path_labels: set[str] = set()
    for lab, op, est in zip(L("label"), L("label_op"), L("label_est")):
        u = back.get(lab, lab)
        values.setdefault(u, float(est))
        if op == "~":
            path_labels.add(u)
    by_name = {back.get(n, n): i for i, n in enumerate(L("name"))}
    rows = []
    kinds: dict[str, str] = {}
    for d in m.defined:
        i = by_name.get(d.name)
        if i is None:
            rows.append({"name": d.name, "expr": d.expr, "error": "not returned by lavaan", "verified": False})
            values[d.name] = math.nan          # v170/integ (review C P4-4): a later definition using it gets NaN
            continue
        est = _num(L("est")[i])
        try:
            check = evaluate(d.expr, values)
        except KeyError as e:                  # a component lavaan did not return: unverified, never a crash
            check = math.nan
            rows.append({"name": d.name, "expr": d.expr, "error": f"component {e} not returned by lavaan",
                         "est": est, "verified": False})
            values[d.name] = est if est is not None else math.nan
            continue
        values[d.name] = est if est is not None else math.nan
        diff = abs(check - est) if est is not None else math.inf
        kinds[d.name] = classify(d.expr, path_labels, kinds)
        rows.append({"name": d.name, "expr": d.expr, "kind": kinds[d.name],
                     "est": est, "se": _num(L("se")[i]), "z": _num(L("z")[i]), "pvalue": _num(L("pvalue")[i]),
                     "ci_lower": _num(L("ci_lower")[i]), "ci_upper": _num(L("ci_upper")[i]),
                     "std_all": _num(L("std_all")[i]), "recomputed": check, "abs_diff": diff,
                     "verified": diff <= ALGEBRA_TOL * max(1.0, abs(check))})
    out: dict[str, Any] = {"uncertainty": "delta method (lavaan, from the information matrix of the fit)",
                           "scale": P.scale_statement(m), "tolerance": ALGEBRA_TOL, "effects": rows,
                           "verified": all(r.get("verified") for r in rows), "notes": [P.CAUSAL_CAVEAT]}
    spec = m.meta.get("mediation")
    if isinstance(spec, dict) and not m.options.group:
        reg = [(back.get(o, o), back.get(p, p), float(e)) for o, p, e in zip(L("reg_lhs"), L("reg_rhs"),
                                                                            L("reg_est"))]
        rf = reduced_form_total(reg, spec["x"], spec["y"])
        tot = next((r for r in rows if r["name"] == "total"), None)
        ok = tot is not None and tot.get("est") is not None and abs(rf - tot["est"]) <= ALGEBRA_TOL * max(1, abs(rf))
        out["reduced_form_total"] = {"x": spec["x"], "y": spec["y"], "value": rf, "verified": bool(ok)}
        out["verified"] = out["verified"] and bool(ok)
    return out


E.register_block(E.OutputBlock("defined_effects", _effects_r, _effects_parse, _applies))


def _effects_table(c: dict[str, Any]) -> list[Table]:
    b = (c.get("blocks") or {}).get("defined_effects")
    if not isinstance(b, dict) or "effects" not in b:
        return []
    cols = ["name", "definition", "kind", "est", "se", "ci_lower", "ci_upper", "pvalue", "std_all", "check"]
    rows = [[r["name"], r["expr"], r.get("kind"), r.get("est"), r.get("se"), r.get("ci_lower"), r.get("ci_upper"),
             r.get("pvalue"), r.get("std_all"), "ok" if r.get("verified") else "FAILED"] for r in b["effects"]]
    return [Table("Defined effects", cols, rows,
                  notes=f"Uncertainty: {b['uncertainty']}. {b['scale']} check: the definition re-evaluated from the "
                        f"fitted paths (tolerance {ALGEBRA_TOL:g}). {' '.join(b['notes'])}")]


E.TABLE_BUILDERS.append(_effects_table)
