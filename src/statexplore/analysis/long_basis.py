"""v1.6.0 L07 / L08 growth bases (workstream F): explicit time codings carried by model tokens.

A growth token is an ordinary `model_builder.Tok(var, tf)` whose transform code carries every constant of the basis,
so the structure is self-describing (stored with the model, never recomputed from the data at prediction time):

  gl@<o>                     (t - o)                                  linear time with origin o
  gq@<o>                     (t - o)^2                                quadratic term (centred at o)
  gp@<k>                     max(t - k, 0)                            piecewise-linear hinge at knot k
  gn<j>@<k1,k2,..>;<b1,b2>   column j of splines::ns(t, knots, Boundary.knots)          natural cubic spline
  gb<j>@<d>;<k1,..>;<b1,b2>  column j of splines::bs(t, degree = d, knots, Boundary.knots)  B-spline

Numbers are written with Python repr (17 significant digits round trip). In R every token becomes a call of a
script-defined function `sx_B_<hash>(t)` whose body holds the constants at full precision (r_num), so the fixed design
column names are short and deterministic and `model.matrix` rebuilds identical columns for new data.

The Python values (used for the design / rank check and for derivative and prediction contrasts) are computed here
independently of R: B-splines by scipy's de Boor evaluation, natural splines by R's construction (second-derivative
constraints at the boundary knots removed by the Householder QR complement, as `splines::ns`).
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

import numpy as np

_RE = re.compile(r"^g([lqpnb])(\d*)@(.*)$")


def is_growth(tf: str) -> bool:
    return bool(tf) and _RE.match(tf) is not None


def _num(x: float) -> str:
    return repr(float(x))


def _nums(xs) -> str:
    return ",".join(_num(v) for v in xs)


def tf_linear(origin: float) -> str:
    return f"gl@{_num(origin)}"


def tf_quadratic(origin: float) -> str:
    return f"gq@{_num(origin)}"


def tf_hinge(knot: float) -> str:
    return f"gp@{_num(knot)}"


def tf_ns(j: int, knots, boundary) -> str:
    return f"gn{int(j)}@{_nums(knots)};{_nums(boundary)}"


def tf_bs(j: int, degree: int, knots, boundary) -> str:
    return f"gb{int(j)}@{int(degree)};{_nums(knots)};{_nums(boundary)}"


def ns_columns(knots) -> int:
    return len(knots) + 1


def bs_columns(knots, degree: int) -> int:
    return len(knots) + int(degree)


def parse(tf: str) -> dict[str, Any]:
    m = _RE.match(tf)
    if not m:
        raise ValueError(f"not a growth token: {tf!r}")
    kind, j, rest = m.group(1), m.group(2), m.group(3)
    fl = lambda s: [float(v) for v in s.split(",") if v != ""]  # noqa: E731
    if kind == "l":
        return {"kind": "linear", "origin": float(rest)}
    if kind == "q":
        return {"kind": "quadratic", "origin": float(rest)}
    if kind == "p":
        return {"kind": "hinge", "knot": float(rest)}
    if kind == "n":
        k, b = rest.split(";")
        return {"kind": "ns", "j": int(j), "knots": fl(k), "boundary": fl(b)}
    d, k, b = rest.split(";")
    return {"kind": "bs", "j": int(j), "degree": int(d), "knots": fl(k), "boundary": fl(b)}


def fname(tf: str) -> str:
    return "sx_B_" + hashlib.sha256(tf.encode("utf-8")).hexdigest()[:10]


def r_def(tf: str) -> str:
    """The R function that evaluates the token (constants at full precision)."""
    from ..rbridge.codegen import r_num

    p = parse(tf)
    vec = lambda xs: "numeric(0)" if not xs else "c(" + ", ".join(r_num(v) for v in xs) + ")"  # noqa: E731
    if p["kind"] == "linear":
        body = f"t - ({r_num(p['origin'])})"
    elif p["kind"] == "quadratic":
        body = f"(t - ({r_num(p['origin'])}))^2"
    elif p["kind"] == "hinge":
        body = f"pmax(t - ({r_num(p['knot'])}), 0)"
    elif p["kind"] == "ns":
        body = (f"as.numeric(splines::ns(t, knots = {vec(p['knots'])}, Boundary.knots = {vec(p['boundary'])})"
                f"[, {p['j']}L])")
    else:
        body = (f"as.numeric(splines::bs(t, degree = {p['degree']}L, knots = {vec(p['knots'])}, "
                f"Boundary.knots = {vec(p['boundary'])})[, {p['j']}L])")
    return f"{fname(tf)} <- function(t) {body}"


def text(tf: str, v: str) -> str:
    p = parse(tf)
    o = lambda x: f"{x:g}"  # noqa: E731
    if p["kind"] == "linear":
        return v if p["origin"] == 0 else f"({v} − {o(p['origin'])})"
    if p["kind"] == "quadratic":
        return f"{v}²" if p["origin"] == 0 else f"({v} − {o(p['origin'])})²"
    if p["kind"] == "hinge":
        return f"({v} − {o(p['knot'])})₊"
    if p["kind"] == "ns":
        return f"ns{p['j']}({v}; knots {', '.join(o(k) for k in p['knots']) or 'none'})"
    return f"bs{p['j']}({v}; degree {p['degree']}, knots {', '.join(o(k) for k in p['knots']) or 'none'})"


_FN_CALL = re.compile(r"sx_B_[0-9a-f]{10}\(([^()]*)\)")


def readable_tables(result: Any, tfs) -> Any:
    """Display labels of growth-basis columns: every `sx_B_<hash>(<var>)` (the R column name of a basis token) in a
    TEXT cell of the result's tables is replaced by `text(tf, var)` (e.g. "ns2(week; knots 4)"). Identifiers
    (column_id / term_id, which hold the token codes) and numbers are unchanged. Returns the result."""
    names = {fname(tf): tf for tf in tfs}

    def sub(m: "re.Match[str]") -> str:
        tf = names.get(m.group(0).split("(", 1)[0])
        return text(tf, m.group(1)) if tf else m.group(0)

    for t in getattr(result, "tables", None) or []:
        for r in t.rows:
            for i, v in enumerate(r):
                if isinstance(v, str) and "sx_B_" in v:
                    r[i] = _FN_CALL.sub(sub, v)
    return result


# ------------------------------------------------------------------------------------------- spline algebra

def spline_design(knots, x, order: int, deriv: int = 0) -> np.ndarray:
    """B-spline basis (as splines::splineDesign): one column per basis function of the given order on the full knot
    sequence; x must lie inside [knots[order-1], knots[-order]]."""
    from scipy.interpolate import BSpline

    t = np.asarray(knots, float)
    x = np.atleast_1d(np.asarray(x, float))
    n = len(t) - order
    out = np.empty((len(x), n))
    for i in range(n):
        c = np.zeros(n)
        c[i] = 1.0
        b = BSpline(t, c, order - 1, extrapolate=True)
        out[:, i] = b(x, nu=deriv)
    return out


def _householder_complement(c: np.ndarray) -> np.ndarray:
    """Q of the Householder QR of c (m x 2), as LINPACK dqrdc2 / LAPACK dgeqrf build it (the reflector that maps a
    column to -sign(x1) ||x|| e1 is unique), returned in full (m x m)."""
    q, _ = np.linalg.qr(c, mode="complete")
    return q


def ns_basis(x, knots, boundary, deriv: int = 0) -> np.ndarray:
    """splines::ns(x, knots, Boundary.knots, intercept = FALSE) (and its derivative), x inside the boundary."""
    b = sorted(boundary)
    ak = np.sort(np.concatenate([np.repeat(b, 4), np.asarray(knots, float)]))
    basis = spline_design(ak, x, 4, deriv)[:, 1:]
    const = spline_design(ak, b, 4, 2)[:, 1:]
    q = _householder_complement(const.T)
    return basis @ q[:, 2:]


def bs_basis(x, knots, boundary, degree: int, deriv: int = 0) -> np.ndarray:
    b = sorted(boundary)
    order = int(degree) + 1
    ak = np.sort(np.concatenate([np.repeat(b, order), np.asarray(knots, float)]))
    return spline_design(ak, x, order, deriv)[:, 1:]


def values(tf: str, x, deriv: int = 0, side: str = "right") -> np.ndarray:
    """Token values at times x (deriv = 1: d/dt). The hinge derivative at its knot is one-sided (`side`)."""
    x = np.asarray(x, float)
    p = parse(tf)
    if p["kind"] == "linear":
        return x - p["origin"] if deriv == 0 else np.ones_like(x)
    if p["kind"] == "quadratic":
        return (x - p["origin"]) ** 2 if deriv == 0 else 2 * (x - p["origin"])
    if p["kind"] == "hinge":
        if deriv == 0:
            return np.maximum(x - p["knot"], 0.0)
        # right derivative at the knot: 1 (the segment after it); left derivative: 0
        after = x >= p["knot"] if side == "right" else x > p["knot"]
        return after.astype(float)
    if p["kind"] == "ns":
        return ns_basis(x, p["knots"], p["boundary"], deriv)[:, p["j"] - 1]
    return bs_basis(x, p["knots"], p["boundary"], p["degree"], deriv)[:, p["j"] - 1]
