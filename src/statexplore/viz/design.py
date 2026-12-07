"""Design rows of a stored fit, rebuilt without the fitted object (EXT-A3-03 / EXT-A5-02 / REQ-10).

The analysis stores the design STRUCTURE of an ordinary regression fit with its plot data (`plot_data["design"]`,
Alpha.6): the predictor variables and their types, factor levels, term labels with the variables of each term and
their coding (R's `attr(terms, "factors")`: 1 = contrasts, 2 = all indicator columns), the contrast functions, and
the exact design-column names of `model.matrix(fit)`.

`DesignSpec.row(values)` builds one design row exactly as R's `model.matrix` does for the ELIGIBLE term types, and
`DesignSpec.from_plot_data` refuses everything else with a stable capability identifier, before anything is computed:

  numeric variable entered linearly           column  <alias>
  factor with treatment contrasts             columns <alias><level> for the levels after the first (coding 1), or
                                              every level (coding 2: a factor in an interaction without its main
                                              effect)
  raw polynomial poly(<alias>, k, raw = TRUE) columns poly(<alias>, k, raw = TRUE)1 .. k = x, x^2, .., x^k
  interactions of the above                   products, the first variable's columns varying fastest, names joined
                                              by ':' (R's order)

The rebuilt column names must equal the fit's stored names EXACTLY, otherwise the design is not reconstructible
(PRED-TERM-UNSUPPORTED): e.g. natural splines (their knots are not stored), I() / log() terms, other contrasts
(PRED-CONTRASTS), character or logical predictors (PRED-VARIABLE-TYPE).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

_POLY = re.compile(r"poly\((v\d{3,4}), (\d+), raw = TRUE\)")


class DesignError(ValueError):
    """The stored design cannot be rebuilt; `capability` is a stable identifier of the reason."""

    def __init__(self, capability: str, message: str):
        super().__init__(message)
        self.capability = capability


@dataclass
class DesignSpec:
    variables: list[str]
    types: dict[str, str]                 # alias -> numeric | factor
    levels: dict[str, list[str]]
    terms: list[tuple[str, list[tuple[str, int]]]]      # (label, [(variable or poly label, coding)])
    intercept: bool
    x_names: list[str]
    offset_variables: list[str] = field(default_factory=list)
    _cols: list[tuple[str, list[tuple[str, Any]]]] = field(default_factory=list, repr=False)

    @classmethod
    def from_plot_data(cls, pd_: dict[str, Any]) -> "DesignSpec":
        d = pd_.get("design") if isinstance(pd_, dict) else None
        if not isinstance(d, dict):
            raise DesignError("PRED-NO-DESIGN", "the fit's design structure is not stored with its plot data (fitted "
                              "before Alpha.6): run the analysis again")
        if d.get("status") != "ok":
            raise DesignError("PRED-NO-DESIGN", f"the fit's design structure is unavailable: {d.get('reason')}")
        vs = _list(d.get("variables"))
        types = _list(d.get("types"))
        levels = d.get("levels")
        levels = [] if levels in (None, {}) else levels
        if len(types) != len(vs) or not isinstance(levels, list) or len(levels) != len(vs):
            raise DesignError("PRED-NO-DESIGN", "the stored design structure is malformed")
        ty = dict(zip(vs, types))
        bad = [v for v, t in ty.items() if t not in ("numeric", "factor")]
        if bad:
            raise DesignError("PRED-VARIABLE-TYPE", f"predictor {bad[0]} is neither numeric nor a factor")
        lv = {v: [str(x) for x in _list(l_)] for v, l_ in zip(vs, levels)}
        for v in vs:
            if ty[v] == "factor" and len(lv[v]) < 2:
                raise DesignError("PRED-NO-DESIGN", f"factor {v} has fewer than two stored levels")
        contr = d.get("contrasts")
        contr = {} if contr in (None, [], {}) else contr
        if not isinstance(contr, dict) or any(_scalar(c) != "contr.treatment" for c in contr.values()):
            raise DesignError("PRED-CONTRASTS", "a factor is coded with other than treatment contrasts (e.g. ordered "
                              "polynomial or sum-to-zero contrasts); its design rows are not rebuilt here")
        labels = _list(d.get("term_labels"))
        tvars, tcode = d.get("term_vars"), d.get("term_coding")
        tvars = [] if tvars in (None, {}) else tvars
        tcode = [] if tcode in (None, {}) else tcode
        if not (isinstance(tvars, list) and isinstance(tcode, list) and len(tvars) == len(labels) == len(tcode)):
            raise DesignError("PRED-NO-DESIGN", "the stored term structure is malformed")
        terms = []
        for lab, tv, tc in zip(labels, tvars, tcode):
            tv, tc = [str(x) for x in _list(tv)], [int(float(x)) for x in _list(tc)]
            if len(tv) != len(tc) or not tv:
                raise DesignError("PRED-NO-DESIGN", f"the stored term {lab} is malformed")
            for v in tv:
                m = _POLY.fullmatch(v)
                base = m.group(1) if m else v
                if base not in ty or (m and ty[base] != "numeric"):
                    raise DesignError("PRED-TERM-UNSUPPORTED", f"the term {lab} is not a plain variable, factor or raw "
                                      "polynomial (e.g. a spline or transformed term): its design rows cannot be "
                                      "rebuilt without the fitted object")
            terms.append((str(lab), list(zip(tv, tc))))
        spec = cls(variables=vs, types=ty, levels=lv, terms=terms, intercept=bool(_scalar(d.get("intercept"))),
                   x_names=[str(x) for x in _list(d.get("X_names"))],
                   offset_variables=[str(x) for x in _list(d.get("offset_variables"))])
        spec._cols = spec._columns()
        names = [n for n, _ in spec._cols]
        if names != spec.x_names:
            raise DesignError("PRED-TERM-UNSUPPORTED", "the fit's design columns cannot be rebuilt exactly from its "
                              f"terms (rebuilt {names[:6]}, stored {spec.x_names[:6]})")
        return spec

    def _var_columns(self, v: str, coding: int) -> list[tuple[str, Any]]:
        m = _POLY.fullmatch(v)
        if m:
            base, k = m.group(1), int(m.group(2))
            return [(f"{v}{j}", ("pow", base, j)) for j in range(1, k + 1)]
        if self.types[v] == "numeric":
            return [(v, ("num", v))]
        lv = self.levels[v]
        use = lv[1:] if coding == 1 else lv
        return [(f"{v}{level}", ("ind", v, level)) for level in use]

    def _columns(self) -> list[tuple[str, list[tuple[str, Any]]]]:
        cols: list[tuple[str, list[tuple[str, Any]]]] = [("(Intercept)", [])] if self.intercept else []
        for _, parts in self.terms:
            combos: list[tuple[str, list]] = [("", [])]
            for v, coding in parts:          # R: the first variable's columns vary fastest
                combos = _fastest_first(combos, self._var_columns(v, coding))
            cols += combos
        return cols

    def row(self, values: dict[str, Any]) -> list[float]:
        """One design row for {alias: value} (numeric value or factor level label)."""
        out = []
        for _, fs in self._cols:
            x = 1.0
            for f in fs:
                if f[0] == "num":
                    x *= _float(values[f[1]], f[1])
                elif f[0] == "pow":
                    x *= _float(values[f[1]], f[1]) ** f[2]
                else:
                    val = str(values[f[1]])
                    if val not in self.levels[f[1]]:
                        raise DesignError("PRED-LEVEL", f"{val!r} is not a level of {f[1]} in the fit")
                    x *= 1.0 if val == f[2] else 0.0
            out.append(x)
        return out

    def uses(self, alias: str) -> list[int]:
        """Indices of the design columns that involve variable `alias` (its main effect, polynomial, interactions)."""
        return [j for j, (_, fs) in enumerate(self._cols) if any(f[1] == alias for f in fs)]


def _fastest_first(combos: list[tuple[str, list]], new_cols: list[tuple[str, Any]]) -> list[tuple[str, list]]:
    """Cartesian product with the EARLIER variables varying fastest (R's model.matrix column order for a:b)."""
    out = []
    for name, f in new_cols:
        for prev_name, prev_f in combos:
            out.append(((prev_name + ":" if prev_name else "") + name, prev_f + [f]))
    return out


def _list(v: Any) -> list:
    if v is None or v == {}:
        return []
    return v if isinstance(v, list) else [v]


def _scalar(v: Any) -> Any:
    return v[0] if isinstance(v, list) and len(v) == 1 else v


def _float(v: Any, name: str) -> float:
    if isinstance(v, bool) or v is None:
        raise DesignError("PRED-VALUE", f"{name} needs a finite number")
    f = float(v)
    if not math.isfinite(f):
        raise DesignError("PRED-VALUE", f"{name} needs a finite number")
    return f
