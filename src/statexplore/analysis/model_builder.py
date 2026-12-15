"""v1.6.0 L01: structured mixed-model specification, guided builder and tokenized formula editor (workstream E).

Binding: docs/v1.6.0/binding/CONTRACTS.md section 5 (L01-L05, L09-L12), ROUTE_ROSTER.csv workstream E.

Pinned conventions (decided before implementation; WS_MIXED_NOTES.md repeats them per requirement id):
  - A model is a `StructuredModel`: outcome, fixed terms (tuples of tokens), random-effect blocks, family / link,
    approximation, estimation method, inference method, exposure offset, events/trials and explicit crossing
    declarations. It is built from registered variables only. The formula editor tokenizes text against the dataset's
    variable names and a closed operator list (~ + * : | || / ( ) I(x^2) log(x) offset(log(e)) cbind(e, n - e)); any
    other token is refused (l01.editor.free_form). No text is ever evaluated as R: the R formula is generated from the
    structure with internal aliases.
  - Nesting is explicit. `(1|site/person)` becomes two blocks, grouping `site` and the interaction `site:person`
    (generated as `(1|site) + (1|site:person)`, never `/`). Two separate single-variable blocks over factors whose IDs
    co-occur in more than one level of each other are ambiguous (reused local IDs or a genuine crossing) and are refused
    (l01.nesting.ambiguous) unless the crossing is declared (`crossed`).
  - Fixed part: intercept always present (thresholds replace it for ordinal models); every interaction needs its
    lower-order terms (hierarchy); categorical predictors use treatment coding with the variable's reference level (or
    the first category of the analysed rows). Rank: sequential QR rule on the analysed design (as R), tolerance 1e-7 relative to
    its own norm after projection on the earlier columns (R's sequential rule); nonestimable columns keep their stable term ids and are reported, never silently renamed.
  - Estimation and inference must be explicit (l01.method.unstated). Gaussian: REML or ML, with Satterthwaite (default
    pre-filled), Kenward-Roger (REML only) or asymptotic z. GLMMs: ML with a named approximation (Laplace or adaptive
    Gauss-Hermite with Q = 15 by default) and Wald z inference only.
  - Stable ids: fixed terms `fx:<tok>*<tok>` (tokens sorted), random blocks `re:<g1>/<g2>:<1+slopes>[||]`, columns
    `col:<term id>[<category codes>]`.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, replace
from itertools import product
from typing import Any

from ..core.refusals import Flag, Refused

FAMILY_LINKS: dict[str, tuple[str, ...]] = {
    "gaussian": ("identity",), "binomial": ("logit", "probit", "cloglog"), "poisson": ("log",), "nb2": ("log",),
    "gamma": ("log",), "ordinal": ("logit", "probit"),
}
FAMILY_TEXT = {"gaussian": "Gaussian", "binomial": "Binomial", "poisson": "Poisson", "nb2": "Negative binomial (NB2)",
               "gamma": "Gamma", "ordinal": "Ordinal (cumulative link)"}
APPROXIMATIONS = {"laplace": "Laplace approximation", "aghq": "Adaptive Gauss-Hermite quadrature (integrated ML)"}
METHODS = ("REML", "ML")
INFERENCE = {"satterthwaite": "t tests with Satterthwaite df (lmerTest)",
             "kenward_roger": "t tests with Kenward-Roger df and adjusted covariance (pbkrtest; REML only)",
             "z": "asymptotic Wald z"}
TRANSFORMS = {"": "{v}", "sq": "{v}^2", "log": "log({v})"}
ENGINES = ("lmer", "glmer", "glmer.nb", "GLMMadaptive", "clmm")
DEFAULT_AGHQ = 15
RANK_TOL = 1e-7


_LONG_FIELDS = ("growth", "residual", "wb", "level2", "nonlinear")


# ------------------------------------------------------------------------------------------------- structure

@dataclass(frozen=True, order=True)
class Tok:
    """One model token: a registered variable, optionally transformed (squared, log, or a v1.6.0 L07/L08 growth basis
    column whose code carries its constants, see analysis.long_basis)."""
    var: str
    tf: str = ""

    def tid(self) -> str:
        return self.var if not self.tf else f"{self.tf}({self.var})"

    def text(self, name: Any = None) -> str:
        n = name(self.var) if name else self.var
        if self.tf not in TRANSFORMS:
            from .long_basis import text
            return text(self.tf, n)
        return TRANSFORMS[self.tf].format(v=n)


Term = tuple  # tuple[Tok, ...] in canonical (sorted) order


def term(*toks: Tok) -> Term:
    return tuple(sorted(set(toks)))


def term_id(t: Term) -> str:
    return "fx:" + "*".join(k.tid() for k in t)


def term_text(t: Term, name: Any = None) -> str:
    return " × ".join(k.text(name) for k in t)


@dataclass(frozen=True)
class RandomBlock:
    """A random-effect block: grouping factor (one variable, or a nesting path whose interaction is the grouping
    factor), random intercept, random slopes, correlated (|) or independent (||)."""
    group: tuple[str, ...]
    intercept: bool = True
    slopes: tuple[Tok, ...] = ()
    correlated: bool = True

    def bid(self) -> str:
        parts = (["1"] if self.intercept else ["0"]) + [s.tid() for s in self.slopes]
        return f"re:{'/'.join(self.group)}:{'+'.join(parts)}{'' if self.correlated else '||'}"

    def n_effects(self) -> int:
        return int(self.intercept) + len(self.slopes)

    def n_cov_params(self) -> int:
        k = self.n_effects()
        return k * (k + 1) // 2 if self.correlated else k

    def group_text(self, name: Any = None) -> str:
        n = name or (lambda v: v)
        return ":".join(n(g) for g in self.group)


@dataclass(frozen=True)
class StructuredModel:
    outcome: str
    fixed: tuple = ()                       # tuple[Term, ...]
    random: tuple = ()                      # tuple[RandomBlock, ...]
    family: str = "gaussian"
    link: str | None = None                 # None = the family's first (canonical here) link
    method: str | None = None               # REML | ML (None: not stated -> refused)
    inference: str | None = None            # satterthwaite | kenward_roger | z (None: not stated -> refused)
    approximation: str | None = None        # GLMM: laplace | aghq (None: not stated -> refused)
    nagq: int = DEFAULT_AGHQ                # AGHQ nodes per random-effect dimension
    offset: str | None = None               # exposure variable: offset(log(exposure)), coefficient fixed at 1
    trials: str | None = None               # binomial events/trials: the number of trials
    event: Any = None                       # binary outcome: event category code (None = second category)
    crossed: tuple = ()                     # declared crossings: ((a, b), ...) -- same ID = same unit
    engine: str | None = None               # None = rule-based engine choice (recorded); a forced engine is checked
    formula_offset: bool = False            # the offset came from offset(log(e)) in the editor text
    # ---- v1.6.0 workstream F (L06-L08; analysis.long_struct): omitted from to_dict() at their defaults ----
    growth: Any = None                      # {"time", "units", "origin", "form", "knots", "boundary", "degree", ...}
    residual: Any = None                    # {"structure", "subject", "time"}: Gaussian residual covariance
    wb: tuple = ()                          # within-between declarations ({"x", "within", "between", "group", ...})
    level2: tuple = ()                      # declared level-2 predictors ((variable, group), ...)
    nonlinear: Any = None                   # {"model": SSasymp | SSlogis, "time", "units", "subject", "random"}

    # ---- serialisation (MixedSpec.structured) ----
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["fixed"] = [[asdict(k) for k in t] for t in self.fixed]
        d["random"] = [{"group": list(b.group), "intercept": b.intercept, "slopes": [asdict(s) for s in b.slopes],
                        "correlated": b.correlated} for b in self.random]
        d["crossed"] = [list(p) for p in self.crossed]
        d["wb"] = [dict(x) for x in self.wb]
        d["level2"] = [list(p) for p in self.level2]
        for k in _LONG_FIELDS:              # stored layouts of models without these fields are unchanged
            if not d[k]:
                d.pop(k)
        d["schema"] = "sx-structured-model/1"
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "StructuredModel":
        d = dict(d)
        if d.pop("schema", "sx-structured-model/1") != "sx-structured-model/1":
            raise ValueError("unsupported structured-model schema")
        fixed = tuple(term(*(Tok(**k) for k in t)) for t in d.pop("fixed", []))
        rnd = tuple(RandomBlock(tuple(b["group"]), bool(b.get("intercept", True)),
                                tuple(Tok(**s) for s in b.get("slopes", [])), bool(b.get("correlated", True)))
                    for b in d.pop("random", []))
        crossed = tuple(tuple(p) for p in d.pop("crossed", []))
        wb = tuple(dict(x) for x in d.pop("wb", []) or [])
        level2 = tuple(tuple(p) for p in d.pop("level2", []) or [])
        known = set(cls.__dataclass_fields__)
        return cls(fixed=fixed, random=rnd, crossed=crossed, wb=wb, level2=level2,
                   **{k: v for k, v in d.items() if k in known})

    # ---- derived ----
    @property
    def link_(self) -> str:
        return self.link or FAMILY_LINKS.get(self.family, ("identity",))[0]

    @property
    def is_glmm(self) -> bool:
        return self.family != "gaussian"

    def variables(self) -> list[str]:
        out = [self.outcome] + ([self.trials] if self.trials else []) + ([self.offset] if self.offset else [])
        out += [k.var for t in self.fixed for k in t]
        for b in self.random:
            out += list(b.group) + [s.var for s in b.slopes]
        for g in (self.growth, self.residual, self.nonlinear):     # L07 / L08: declared time and subject
            if g:
                out += [g[k] for k in ("time", "subject") if g.get(k)]
        out += [p[1] for p in self.level2]
        return list(dict.fromkeys(out))

    def fixed_ordered(self) -> list[Term]:
        """Fixed terms in R's order (by degree, then as entered), duplicates removed."""
        seen: list[Term] = []
        for t in self.fixed:
            if t not in seen:
                seen.append(t)
        return sorted(seen, key=len)

    def r_terms(self) -> list[tuple[Tok, ...]]:
        """Fixed terms in R's order with their tokens in R's variable order (order of first appearance in the generated
        formula: main effects first). R names interaction columns in this order (x:arm, not arm:x)."""
        order: list[Tok] = []
        for t in self.fixed_ordered():
            for k in t:
                if k not in order:
                    order.append(k)
        return [tuple(sorted(t, key=order.index)) for t in self.fixed_ordered()]

    def grouping_factors(self) -> list[tuple[str, ...]]:
        return list(dict.fromkeys(b.group for b in self.random))

    def selected_engine(self) -> str:
        return self.engine or engine_for(self)

    def approximation_label(self) -> str:
        if not self.is_glmm:
            return f"exact likelihood ({self.method})"
        if self.approximation == "aghq":
            return f"integrated ML, adaptive Gauss-Hermite quadrature ({self.nagq} nodes per dimension)"
        return "ML, Laplace approximation"


def engine_for(m: StructuredModel) -> str:
    """The engine that implements the requested estimator (never a substitute): see CONTRACTS.md section 5 L04/L05."""
    if m.residual or m.nonlinear:            # L08 (workstream F): nlme / mmrm engines
        from .long_struct import engine_for as long_engine
        eng = long_engine(m)
        if eng:
            return eng
    if m.family == "gaussian":
        return "lmer"
    if m.family == "ordinal":
        return "clmm"
    single_scalar_ri = len(m.random) == 1 and m.random[0].intercept and not m.random[0].slopes
    if m.approximation == "aghq":
        if m.family in ("binomial", "poisson") and single_scalar_ri:
            return "glmer"
        return "GLMMadaptive"
    return "glmer.nb" if m.family == "nb2" else "glmer"


# ------------------------------------------------------------------------------------------- formula editor

_TOKEN = re.compile(r"\s*(?:(`[^`]+`)|(\|\||[~+*:|/(),^\-])|([A-Za-z.][A-Za-z0-9._]*)|(\d+(?:\.\d+)?)|(\S))")
_FUNCS = {"I", "log", "offset", "cbind"}


class _P:
    def __init__(self, text: str, names: set[str]):
        self.names = names
        self.toks: list[tuple[str, str]] = []
        for m in _TOKEN.finditer(text):
            q, op, ident, num, bad = m.groups()
            if bad is not None:
                raise Refused("l01.editor.free_form", f"character {bad!r} is not part of the model grammar")
            if q is not None:
                self.toks.append(("name", q[1:-1]))
            elif op is not None:
                self.toks.append(("op", op))
            elif ident is not None:
                self.toks.append(("ident", ident))
            elif num is not None:
                self.toks.append(("num", num))
        if text.strip() and not self.toks:
            raise Refused("l01.editor.free_form", "empty formula")
        self.i = 0

    def peek(self, k: int = 0) -> tuple[str, str] | None:
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def take(self, kind: str | None = None, val: str | None = None) -> tuple[str, str]:
        t = self.peek()
        if t is None or (kind and t[0] != kind) or (val is not None and t[1] != val):
            want = val or kind or "more input"
            got = "end of formula" if t is None else repr(t[1])
            raise Refused("l01.editor.free_form", f"expected {want!r}, found {got}")
        self.i += 1
        return t

    def at(self, val: str) -> bool:
        t = self.peek()
        return t is not None and t[0] == "op" and t[1] == val

    def var(self) -> str:
        t = self.peek()
        if t is None or t[0] not in ("ident", "name"):
            raise Refused("l01.editor.free_form", f"expected a variable name, found {'end' if t is None else t[1]!r}")
        self.i += 1
        if t[1] not in self.names:
            raise Refused("l01.editor.free_form", f"{t[1]!r} is not a registered variable of this dataset "
                                                  "(names are matched exactly; quote names with `backticks`)")
        return t[1]

    def is_func(self, f: str) -> bool:
        t, n = self.peek(), self.peek(1)
        return t is not None and t[0] == "ident" and t[1] == f and n == ("op", "(")   # name( = always a call

    def tok(self) -> Tok:
        if self.is_func("I"):
            self.take(); self.take("op", "(")
            v = self.var(); self.take("op", "^"); self.take("num", "2"); self.take("op", ")")
            return Tok(v, "sq")
        if self.is_func("log"):
            self.take(); self.take("op", "(")
            v = self.var(); self.take("op", ")")
            return Tok(v, "log")
        t = self.peek()
        if t is not None and t[0] == "ident" and self.peek(1) == ("op", "("):
            raise Refused("l01.editor.free_form", f"function {t[1]}() is not offered (allowed: I(x^2), log(x), "
                                                  "offset(log(exposure)), cbind(events, trials - events))")
        return Tok(self.var())


def parse_formula(text: str, names: set[str] | list[str], **options: Any) -> StructuredModel:
    """Tokenize and parse editor text into a StructuredModel. Options (family, link, method, inference,
    approximation, nagq, crossed, event, offset) are the structured fields the text does not carry."""
    if not isinstance(text, str) or len(text) > 4000:
        raise Refused("l01.editor.free_form", "the formula must be text of at most 4000 characters")
    p = _P(text, set(names))
    # ---- left-hand side ----
    trials = None
    if p.is_func("cbind"):
        p.take(); p.take("op", "(")
        y = p.var(); p.take("op", ","); n = p.var(); p.take("op", "-"); y2 = p.var(); p.take("op", ")")
        if y2 != y:
            raise Refused("l01.editor.free_form", "events/trials must be written cbind(events, trials - events)")
        trials = n
    else:
        y = p.var()
    p.take("op", "~")
    fixed: list[Term] = []
    rnd: list[RandomBlock] = []
    offset = None
    intercept_seen = False
    first = True
    while True:
        if not first:
            if p.peek() is None:
                break
            if p.at("-"):
                raise Refused("l01.editor.free_form", "term removal with '-' is not offered; list the terms you want")
            p.take("op", "+")
        first = False
        t = p.peek()
        if t is None:
            raise Refused("l01.editor.free_form", "the formula ends after '+'")
        if t == ("num", "1"):
            p.take(); intercept_seen = True
            continue
        if t[0] == "num":
            raise Refused("l01.editor.free_form", "the fixed part always has an intercept (thresholds in ordinal "
                                                  "models); '0' / '-1' are not offered")
        if p.at("("):
            p.take()
            rnd += _random(p)
            p.take("op", ")")
            continue
        if p.is_func("offset"):
            p.take(); p.take("op", "(")
            if not p.is_func("log"):
                raise Refused("l01.editor.free_form", "only offset(log(exposure)) is offered")
            p.take(); p.take("op", "(")
            e = p.var(); p.take("op", ")"); p.take("op", ")")
            if offset is not None:
                raise Refused("l04.exposure.twice", "offset(log(...)) is written twice")
            offset = e
            continue
        fixed += _fixed_expr(p)
    if options.get("offset") and offset:
        raise Refused("l04.exposure.twice", f"exposure {options['offset']!r} is declared and the formula also has "
                                            f"offset(log({offset}))")
    opts = dict(options)
    if offset:
        opts["offset"] = offset
        opts["formula_offset"] = True
    crossed = tuple(tuple(c) for c in opts.pop("crossed", ()))
    del intercept_seen
    return StructuredModel(outcome=y, trials=trials, fixed=tuple(dict.fromkeys(fixed)), random=tuple(rnd),
                           crossed=crossed, **opts)


def _fixed_expr(p: _P) -> list[Term]:
    """factor (('*' | ':') factor)*: a*b expands to a + b + a:b (full factorial); a:b is the product only."""
    groups: list[list[Tok]] = [[p.tok()]]
    ops: list[str] = []
    while p.at("*") or p.at(":"):
        ops.append(p.take()[1])
        groups.append([p.tok()])
    # ':' binds tighter: merge ':'-chains into single product factors, then expand '*'
    chains: list[list[Tok]] = [groups[0]]
    for op, g in zip(ops, groups[1:]):
        if op == ":":
            chains[-1] = chains[-1] + g
        else:
            chains.append(g)
    out: list[Term] = []
    from itertools import combinations
    for k in range(1, len(chains) + 1):
        for combo in combinations(chains, k):
            toks = [t for c in combo for t in c]
            if len(set(toks)) != len(toks):
                raise Refused("l01.editor.free_form", "a term repeats the same token")
            out.append(term(*toks))
    return out


def _random(p: _P) -> list[RandomBlock]:
    intercept = True
    slopes: list[Tok] = []
    first = True
    explicit_int = None
    while True:
        t = p.peek()
        if t in (("num", "1"), ("num", "0")):
            if explicit_int is not None or not first:
                raise Refused("l01.editor.free_form", "write the random intercept first: (1 + x | g) or (0 + x | g)")
            p.take(); explicit_int = t[1] == "1"
        else:
            s = p.tok()
            if s in slopes:
                raise Refused("l01.editor.free_form", "a random slope is listed twice")
            slopes.append(s)
        first = False
        if p.at("*") or p.at(":"):
            raise Refused("l01.editor.free_form", "interaction terms as random slopes are not offered")
        if p.at("+"):
            p.take()
            continue
        break
    if explicit_int is not None:
        intercept = explicit_int
    if p.at("||"):
        p.take(); corr = False
    else:
        p.take("op", "|"); corr = True
    path = [p.var()]
    sep = None
    while p.at("/") or p.at(":"):
        s = p.take()[1]
        if sep is not None and s != sep:
            raise Refused("l01.editor.free_form", "mixing '/' and ':' in one grouping term is not offered")
        sep = s
        path.append(p.var())
    if len(set(path)) != len(path):
        raise Refused("l01.editor.free_form", "a grouping variable is repeated")
    if not intercept and not slopes:
        raise Refused("l01.editor.free_form", "a random-effect block needs an intercept or a slope")
    if sep == "/":     # explicit nesting: a/b/c = (a) + (a:b) + (a:b:c)
        return [RandomBlock(tuple(path[:k]), intercept, tuple(slopes), corr) for k in range(1, len(path) + 1)]
    return [RandomBlock(tuple(path), intercept, tuple(slopes), corr)]


# ---------------------------------------------------------------------------------------------- guided builder

def guided(outcome: str, *, predictors: list[str] = (), interactions: list[tuple[str, ...]] = (),
           squared: list[str] = (), logged: list[str] = (), groups: list[dict[str, Any]] = (), **options: Any
           ) -> StructuredModel:
    """The guided builder's structure: main effects, chosen interactions (with their lower-order terms added
    explicitly, shown in the preview), squared / log transforms, and random blocks
    `{"group": [..], "nested": bool, "intercept": bool, "slopes": [..], "correlated": bool}`."""
    toks = {v: Tok(v) for v in predictors}
    fixed: list[Term] = [term(toks[v]) for v in predictors]
    fixed += [term(Tok(v, "sq")) for v in squared]
    fixed += [term(Tok(v, "log")) for v in logged]
    from itertools import combinations
    for it in interactions:
        for k in range(1, len(it) + 1):
            for c in combinations(it, k):
                t = term(*(Tok(v) for v in c))
                if t not in fixed:
                    fixed.append(t)
    rnd: list[RandomBlock] = []
    for g in groups:
        path = tuple(g["group"])
        slopes = tuple(Tok(s) if isinstance(s, str) else s for s in g.get("slopes", ()))
        kw = dict(intercept=bool(g.get("intercept", True)), slopes=slopes, correlated=bool(g.get("correlated", True)))
        if g.get("nested") and len(path) > 1:
            rnd += [RandomBlock(path[:k], **kw) for k in range(1, len(path) + 1)]
        else:
            rnd.append(RandomBlock(path, **kw))
    return StructuredModel(outcome=outcome, fixed=tuple(fixed), random=tuple(rnd), **options)


# ------------------------------------------------------------------------------------------------ rendering

def formula_text(m: StructuredModel, name: Any = None) -> str:
    """Syntax preview with variable names (or display names); nesting written out exactly as fitted."""
    n = name or (lambda v: v if re.fullmatch(r"[A-Za-z.][A-Za-z0-9._]*", v) else f"`{v}`")
    lhs = f"cbind({n(m.outcome)}, {n(m.trials)} - {n(m.outcome)})" if m.trials else n(m.outcome)
    parts = ["1"] + [":".join(k.text(n) for k in t) for t in m.r_terms()]
    for b in m.random:
        inner = " + ".join((["1"] if b.intercept else ["0"]) + [s.text(n) for s in b.slopes])
        parts.append(f"({inner} {'|' if b.correlated else '||'} {b.group_text(n)})")
    if m.offset:
        parts.append(f"offset(log({n(m.offset)}))")
    return f"{lhs} ~ {' + '.join(parts)}"


def r_formula(m: StructuredModel, a: Any, group_cols: dict[tuple[str, ...], str]) -> tuple[str, str]:
    """(fixed formula, random part) in R with internal aliases; grouping factors are prepared columns (sx_g1 ...).
    `a(name)` returns the variable's alias."""
    lhs = f"cbind({a(m.outcome)}, {a(m.trials)} - {a(m.outcome)})" if m.trials else a(m.outcome)
    terms = [":".join(_r_tok(k, a) for k in t) for t in m.r_terms()]
    rhs = " + ".join(terms) if terms else "1"
    if m.offset:
        rhs += f" + offset(log({a(m.offset)}))"
    rparts = []
    for b in m.random:
        inner = " + ".join((["1"] if b.intercept else ["0"]) + [_r_tok(s, a) for s in b.slopes])
        rparts.append(f"({inner} {'|' if b.correlated else '||'} {group_cols[b.group]})")
    return f"{lhs} ~ {rhs}", " + ".join(rparts)


def _r_tok(k: Tok, a: Any) -> str:
    if k.tf not in TRANSFORMS:               # L07 / L08 growth basis: a script-defined function (long_basis)
        from .long_basis import fname
        return f"{fname(k.tf)}({a(k.var)})"
    return {"": "{v}", "sq": "I({v}^2)", "log": "log({v})"}[k.tf].format(v=a(k.var))


def tf_values(tf: str, xs: Any) -> Any:
    """Numeric values of a transformed token (numpy array in, numpy array out)."""
    import numpy as np
    if tf == "sq":
        return xs ** 2
    if tf == "log":
        return np.log(xs)
    if tf:
        from .long_basis import values
        return values(tf, xs)
    return xs


# ------------------------------------------------------------------------------------------- data checks

def _frame(ds, m: StructuredModel):
    cols = m.variables()
    return ds.analysis_frame(cols).dropna()


def _cat(ds, v: str) -> bool:
    return ds.var(v).is_categorical


def check(ds, m: StructuredModel) -> list[Flag]:
    """Every structural rule of L01-L05 that can be decided before fitting. Raises Refused (typed id); returns the
    flags (warnings) that accompany a fit."""
    from ..core.variables import Measure, Storage

    names = set(ds.variables)
    for v in m.variables():
        if v not in names:
            raise Refused("l01.editor.free_form", f"{v!r} is not a registered variable")
    if m.method is None or m.inference is None or (m.is_glmm and m.approximation is None):
        miss = [k for k, v in (("estimation method (ML/REML)", m.method), ("inference method", m.inference),
                               ("likelihood approximation (Laplace / AGHQ)", m.approximation if m.is_glmm else "x"))
                if v is None]
        raise Refused("l01.method.unstated", ", ".join(miss) + " not stated")
    fam = m.family
    if fam not in FAMILY_LINKS:
        raise Refused("l01.family.unsupported", f"family {fam!r}")
    if m.link_ not in FAMILY_LINKS[fam]:
        rid = {"gamma": "l05.gamma.link"}.get(fam, "l04.link.unsupported")
        raise Refused(rid, f"{FAMILY_TEXT[fam]} with link {m.link!r}; supported: {', '.join(FAMILY_LINKS[fam])}")
    if m.method not in METHODS or m.inference not in INFERENCE:
        raise Refused("l01.method.unstated", f"method {m.method!r} / inference {m.inference!r} is not one of the "
                                             "offered choices")
    if m.is_glmm:
        if m.method != "ML":
            raise Refused("l01.method.unstated", "REML is defined for Gaussian models only; GLMMs are fitted by ML "
                                                 "with a named approximation")
        if m.inference != "z":
            raise Refused("l11.df.glmm", f"{INFERENCE[m.inference]} requested for a {FAMILY_TEXT[fam]} model")
        if m.approximation not in APPROXIMATIONS:
            raise Refused("l01.method.unstated", f"approximation {m.approximation!r}")
        if m.approximation == "aghq" and not (5 <= int(m.nagq) <= 50):
            raise Refused("l01.method.unstated", "AGHQ needs 5 to 50 nodes per dimension")
    else:
        if m.approximation not in (None, "exact"):
            raise Refused("l04.compare.unlike_approximation", "a Gaussian LMM has an exact likelihood; no "
                                                              "approximation applies")
        if m.inference == "kenward_roger" and m.method != "REML":
            raise Refused("l11.kr.ml", "Kenward-Roger requested with ML estimation")
    if not m.random and not m.residual:      # L08: a marginal model with a residual covariance structure
        raise Refused("l01.editor.free_form", "a mixed model needs at least one random-effect block")
    if m.engine is not None and m.engine not in ENGINES + ("mmrm", "gls", "lme", "nlme"):
        raise Refused("l04.family_substitution", f"engine {m.engine!r}")
    # ---- outcome ----
    f = _frame(ds, m)
    y = f[m.outcome]
    yv = ds.var(m.outcome)
    if fam == "gaussian" and not (yv.measure is Measure.CONTINUOUS and yv.storage is Storage.NUMERIC):
        raise Refused("l01.family.unsupported", f"a Gaussian model needs a continuous numeric outcome; "
                                                f"{yv.display_name} is {yv.measure.value}")
    if fam in ("poisson", "nb2"):
        if yv.is_categorical or yv.storage is not Storage.NUMERIC:
            raise Refused("l04.count.noninteger", f"{yv.display_name} is not a numeric count")
        if (y < 0).any():
            raise Refused("l04.count.negative", f"{int((y < 0).sum())} negative value(s) of {yv.display_name}")
        if (y != y.round()).any():
            raise Refused("l04.count.noninteger", f"{int((y != y.round()).sum())} non-integer value(s) of "
                                                  f"{yv.display_name}")
    if fam == "gamma":
        if yv.is_categorical or yv.storage is not Storage.NUMERIC:
            raise Refused("l05.gamma.nonpositive", f"{yv.display_name} is not numeric")
        if (y <= 0).any():
            raise Refused("l05.gamma.nonpositive", f"{int((y <= 0).sum())} value(s) of {yv.display_name} <= 0")
    if fam == "binomial":
        if m.trials:
            n = f[m.trials]
            bad = (y < 0) | (y != y.round()) | (n != n.round()) | (n <= 0) | (y > n)
            if bad.any():
                raise Refused("l04.count.noninteger", f"{int(bad.sum())} row(s) where events/trials are not integers "
                                                      "with 0 <= events <= trials and trials >= 1")
        elif y.nunique() != 2:
            raise Refused("l01.family.unsupported", f"a binary model needs exactly two outcome values; "
                                                    f"{yv.display_name} has {y.nunique()}")
    if fam == "ordinal":
        if yv.measure is not Measure.ORDINAL or y.nunique() < 3:
            raise Refused("l01.family.unsupported", f"an ordinal model needs an ordinal outcome with 3+ observed "
                                                    f"categories ({yv.display_name})")
        if m.offset:
            raise Refused("l04.link.unsupported", "exposure offsets apply to log-link count / Gamma models")
    if m.trials and fam != "binomial":
        raise Refused("l01.family.unsupported", "events/trials applies to the binomial family")
    if m.offset:
        if m.link_ != "log":
            raise Refused("l04.link.unsupported", f"offset(log(exposure)) needs a log link ({FAMILY_TEXT[fam]}, "
                                                  f"{m.link_})")
        e = f[m.offset]
        ev = ds.var(m.offset)
        if ev.is_categorical or ev.storage is not Storage.NUMERIC:
            raise Refused("l04.exposure.nonpositive", f"{ev.display_name} is not numeric")
        import numpy as np
        bad = ~np.isfinite(e.to_numpy(float)) | (e.to_numpy(float) <= 0)
        if bad.any():
            raise Refused("l04.exposure.nonpositive", f"{int(bad.sum())} row(s) with {ev.display_name} <= 0 or not "
                                                      "finite")
        if m.offset in [k.var for t in m.fixed for k in t]:
            raise Refused("l04.exposure.twice", f"{ev.display_name} is both the exposure and a fixed term")
    # ---- fixed part ----
    have = set(m.fixed)
    for t in m.fixed:
        for k in t:
            kv = ds.var(k.var)
            if k.var in (m.outcome, m.trials):
                raise Refused("l01.editor.free_form", f"the outcome {kv.display_name} cannot be a predictor")
            if k.tf and (kv.is_categorical or kv.storage is not Storage.NUMERIC):
                raise Refused("l01.transform.domain", f"{TRANSFORMS[k.tf].format(v=kv.display_name)} needs a "
                                                      "numeric variable")
            if k.tf == "log" and (f[k.var] <= 0).any():
                raise Refused("l01.transform.domain", f"log({kv.display_name}) with values <= 0")
            if not kv.is_categorical and kv.storage is not Storage.NUMERIC:
                raise Refused("l01.editor.free_form", f"{kv.display_name} is neither numeric nor categorical")
        if len(t) > 1:
            for k in t:
                sub = tuple(x for x in t if x != k)
                if sub not in have:
                    raise Refused("l01.terms.hierarchy", f"{term_text(t)} needs {term_text(sub)}")
        if any(k.tf == "sq" for k in t) and term(*(Tok(k.var) if k.tf == "sq" else k for k in t)) not in have:
            raise Refused("l01.terms.hierarchy", f"{term_text(t)} needs the linear term")
    # ---- random part ----
    seen = set()
    for b in m.random:
        if b.bid() in seen:
            raise Refused("l01.editor.free_form", f"random block {b.bid()} is listed twice")
        seen.add(b.bid())
        g = f[list(b.group)].astype(str).agg("\x1f".join, axis=1) if len(b.group) > 1 else f[b.group[0]].astype(str)
        k = g.nunique()
        if k < 2:
            raise Refused("l02.grouping.one_level", f"{b.group_text()} has {k} level on the analysed rows")
        if k >= len(f):
            raise Refused("l01.re.levels_ge_obs", f"{b.group_text()} has {k} levels for {len(f)} observations")
        for s in b.slopes:
            sv = ds.var(s.var)
            if sv.is_categorical and not b.correlated:
                raise Refused("l03.slope.factor_double_bar", f"categorical slope {sv.display_name} with '||'")
            col = f[s.var]
            if sv.is_categorical:
                varies = (col.groupby(g).nunique() > 1).any()
            else:
                xs = col.astype(float)
                if s.tf == "sq":
                    xs = xs ** 2
                elif s.tf == "log":
                    xs = xs.map(lambda z: __import__("math").log(z))
                elif s.tf:
                    xs = xs.copy()
                    xs[:] = tf_values(s.tf, xs.to_numpy(float))
                varies = ((xs.groupby(g).max() - xs.groupby(g).min()) > 0).any()
            if not varies:
                raise Refused("l03.slope.non_varying", f"{s.text(lambda v: ds.var(v).display_name)} is constant "
                                                       f"within every level of {b.group_text()}")
    flags: list[Flag] = []
    # nesting vs crossing (single-variable blocks over two different factors)
    singles = sorted({b.group[0] for b in m.random if len(b.group) == 1})
    nested_pairs = {(b.group[0], b.group[-1]) for b in m.random if len(b.group) > 1}
    declared = {tuple(sorted(c)) for c in m.crossed}
    for i, a in enumerate(singles):
        for bvar in singles[i + 1:]:
            if (a, bvar) in nested_pairs or (bvar, a) in nested_pairs:
                continue
            ab = f.groupby(f[bvar].astype(str))[a].nunique()
            ba = f.groupby(f[a].astype(str))[bvar].nunique()
            if (ab > 1).any() and (ba > 1).any():
                if tuple(sorted((a, bvar))) not in declared:
                    raise Refused("l01.nesting.ambiguous", f"{int((ab > 1).sum())} {bvar} ID(s) occur in more than "
                                                           f"one {a} and {int((ba > 1).sum())} {a} ID(s) in more than "
                                                           f"one {bvar}")
                comps = _components(f, a, bvar)
                if comps > 1:
                    flags.append(Flag("l02.crossed.disconnected", f"{a} x {bvar}: {comps} disconnected components"))
    # engine and approximation rules (L04/L05)
    eng = m.selected_engine()
    vector = any(b.n_effects() > 1 for b in m.random)
    if m.is_glmm and m.approximation == "aghq":
        if len(m.grouping_factors()) > 1:
            raise Refused("l04.aghq.crossed", f"{len(m.grouping_factors())} grouping factors; AGHQ integrates one")
        if m.engine == "glmer" and vector:
            raise Refused("l04.aghq.vector_re_glmer", "lme4::glmer offers nAGQ > 1 only for one scalar random "
                                                      "intercept")
        if fam == "binomial" and vector:
            raise Refused("l05.covariance.unsupported", "binary AGHQ with random slopes is not a verified route")
        if fam == "ordinal" and vector:
            raise Refused("l05.covariance.unsupported", "ordinal AGQ (clmm) integrates one scalar random intercept")
    if fam == "gamma" and m.approximation == "laplace":
        # OWN-160-09 conditional VERIFY failed (PF114 gamma_ri): lme4::glmer's Gamma logLik is not the Laplace
        # likelihood (-490.56 vs independent Laplace -492.72 / glmmTMB -492.67) -> typed refusal with the evidence
        raise Refused("l05.gamma.laplace_unverified", "PF114 gamma_ri: lme4 logLik -490.562 vs independent Laplace "
                                                      "-492.723 (numpy) and -492.668 (glmmTMB)")
    if m.engine is not None and m.engine != engine_for(m):
        raise Refused("l04.family_substitution", f"engine {m.engine} requested; the {FAMILY_TEXT[fam]} "
                                                 f"{APPROXIMATIONS.get(m.approximation or '', 'LMM')} route uses "
                                                 f"{engine_for(m)}")
    if eng == "GLMMadaptive" and any(not b.intercept for b in m.random):
        raise Refused("l05.covariance.unsupported", "random slopes without a random intercept under AGHQ")
    if fam == "ordinal" and any(not b.correlated and b.slopes for b in m.random):
        raise Refused("l05.covariance.unsupported", "independent (||) random slopes in clmm")
    if m.is_glmm and m.approximation == "laplace" and fam in ("nb2", "gamma") and \
            sum(b.n_effects() for b in m.random) > 2:
        raise Refused("l05.covariance.unsupported", "more than two random-effect dimensions for NB2 / Gamma")
    if m.growth or m.residual or m.wb or m.level2 or m.nonlinear:    # L06-L08 (workstream F)
        from .long_struct import check as long_check
        flags += long_check(ds, m)
    return flags


def _components(f, a: str, b: str) -> int:
    parent: dict[Any, Any] = {}

    def find(x: Any) -> Any:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for x, y in zip(f[a].astype(str), f[b].astype(str)):
        rx, ry = find(("a", x)), find(("b", y))
        if rx != ry:
            parent[rx] = ry
    return len({find(n) for n in list(parent)})


# ------------------------------------------------------------------------------------- design matrix / rank

@dataclass
class Design:
    columns: list[str]          # stable column ids
    r_names: list[str]          # the column names R's model.matrix gives (aliases), same order
    labels: list[str]           # display labels
    term_ids: list[str]         # term id of each column ("(Intercept)" for the intercept)
    X: Any                      # numpy array n x p
    row_index: list[Any]        # analysed row identity (dataset index)
    rank: int
    nonestimable: list[str]     # column ids aliased with earlier columns (sequential rule)
    notes: list[str] = field(default_factory=list)

    def preview(self, rows: int = 8) -> dict[str, Any]:
        return {"columns": self.labels, "column_ids": self.columns, "rows": self.X[:rows].tolist(),
                "n": len(self.row_index), "p": len(self.columns), "rank": self.rank,
                "nonestimable": self.nonestimable}


def _levels_present(ds, v: str, col) -> list[Any]:
    present = set(col.unique().tolist())
    levels = [c for c in ds.levels(v) if c in present]
    ref = ds.var(v).reference_level
    if ref is not None and ref in levels:
        levels = [ref] + [c for c in levels if c != ref]
    return levels


def design_matrix(ds, m: StructuredModel) -> Design:
    """The fixed-effect design of the analysed rows, built in Python from the structure (independent of R), with
    R's column names for the round-trip check and the sequential rank check."""
    import numpy as np
    from ..rbridge.codegen import alias, factor_label

    f = _frame(ds, m)
    a = lambda v: alias(ds.var(v).alias)  # noqa: E731
    cols: list[tuple[str, str, str, str, Any]] = []
    if m.family != "ordinal":
        cols.append(("col:(Intercept)", "(Intercept)", "(Intercept)", "(Intercept)", np.ones(len(f))))
    for t in m.r_terms():
        pieces: list[list[tuple[str, str, str, Any]]] = []     # per token: (id part, r part, label part, values)
        for k in t:
            v = ds.var(k.var)
            x = f[k.var]
            if v.is_categorical:
                lev = _levels_present(ds, k.var, x)
                pieces.append([(f"{k.var}[{c}]", a(k.var) + factor_label(ds, k.var, c),
                                f"{v.display_name} = {ds.level_label(k.var, c)}", (x == c).to_numpy(float))
                               for c in lev[1:]])
            else:
                xs = tf_values(k.tf, x.to_numpy(float))
                pieces.append([(k.tid(), _r_tok(k, a), k.text(lambda n: ds.var(n).display_name), xs)])
        # R: first factor varies fastest
        for combo in product(*reversed(pieces)):
            combo = tuple(reversed(combo))
            vals = np.prod(np.column_stack([c[3] for c in combo]), axis=1)
            canon = [c[0] for _, c in sorted(zip(t, combo), key=lambda z: z[0])]   # stable id: canonical order
            cols.append(("col:" + "*".join(canon), ":".join(c[1] for c in combo),
                         " × ".join(c[2] for c in combo), term_id(term(*t)), vals))
    X = np.column_stack([c[4] for c in cols]) if cols else np.zeros((len(f), 0))
    # sequential rule (as R's limited-pivoting QR used by lm / lme4): a column is aliased when its residual after
    # projection on the earlier estimable columns has norm <= RANK_TOL x its own norm; aliased columns move to the end
    keep: list[int] = []
    non = []
    for j in range(X.shape[1]):
        xj = X[:, j]
        nj = float(np.linalg.norm(xj))
        if keep:
            Q, _ = np.linalg.qr(X[:, keep])
            res = xj - Q @ (Q.T @ xj)
        else:
            res = xj
        if nj == 0 or float(np.linalg.norm(res)) <= RANK_TOL * nj:
            non.append(cols[j][0])
        else:
            keep.append(j)
    rank = len(keep)
    notes = []
    if non:
        notes.append(f"{len(non)} column(s) are not estimable (aliased): " + ", ".join(non))
    return Design([c[0] for c in cols], [c[1] for c in cols], [c[2] for c in cols], [c[3] for c in cols], X,
                  f.index.tolist(), rank, non, notes)


# ----------------------------------------------------------------------------------------------- equation

def equation(m: StructuredModel, fit: dict[str, Any] | None = None, name: Any = None) -> str:
    """The model equation from the structured specification; with `fit` (fixed: {column id: estimate}, random:
    {block id: {...}}) the estimated coefficients are filled in. Conditional (subject-specific) model on the link
    scale."""
    n = name or (lambda v: v)
    link = m.link_
    lhs = {"identity": "E[{y} | u]", "logit": "logit P({y} = event | u)", "probit": "probit P({y} = event | u)",
           "cloglog": "cloglog P({y} = event | u)", "log": "log E[{y} | u]"}[link].format(y=n(m.outcome))
    if m.family == "ordinal":
        lhs = f"{link}(P({n(m.outcome)} <= j | u))"
    est = (fit or {}).get("fixed", {})
    coef = lambda cid, sym: (f"{est[cid]:.4g}" if isinstance(est.get(cid), (int, float)) else sym)  # noqa: E731
    parts = ["θ_j" if m.family == "ordinal" else coef("col:(Intercept)", "β0")]
    for i, t in enumerate(m.fixed_ordered(), 1):
        parts.append(f"{coef(term_id(t), f'β{i}')}·{term_text(t, n)}")
    for j, b in enumerate(m.random, 1):
        g = b.group_text(n)
        effs = ([f"u{j}0[{g}]"] if b.intercept else []) + [f"u{j}{k}[{g}]·{s.text(n)}"
                                                            for k, s in enumerate(b.slopes, 1)]
        parts += effs
    if m.offset:
        parts.append(f"log({n(m.offset)})")
    sign = " - " if m.family == "ordinal" else " + "
    eq = f"{lhs} = " + (parts[0] + sign + "(" + " + ".join(parts[1:]) + ")" if m.family == "ordinal"
                        else " + ".join(parts))
    lines = [eq]
    for j, b in enumerate(m.random, 1):
        dims = b.n_effects()
        cov = "G (unstructured)" if b.correlated and dims > 1 else "diag" if dims > 1 else "σ²"
        lines.append(f"u{j}[{b.group_text(n)}] ~ N(0, {cov}{'' if dims == 1 else f', {dims}x{dims}'}), "
                     "independent across levels and blocks")
    resid = {"gaussian": f"{n(m.outcome)} | u ~ Normal(mean, σ²_e)",
             "binomial": f"{n(m.outcome)} | u ~ Bernoulli" + (f"/Binomial({n(m.trials)})" if m.trials else ""),
             "poisson": f"{n(m.outcome)} | u ~ Poisson(μ)", "nb2": f"{n(m.outcome)} | u ~ NB2(μ, θ), Var = μ + μ²/θ",
             "gamma": f"{n(m.outcome)} | u ~ Gamma(μ, shape ν), Var = μ²/ν",
             "ordinal": f"{n(m.outcome)} | u ~ cumulative {link} with thresholds θ_j"}[m.family]
    lines.append(resid + (f"; offset log({n(m.offset)}) with coefficient fixed at 1" if m.offset else ""))
    return "\n".join(lines)


def with_options(m: StructuredModel, **kw: Any) -> StructuredModel:
    return replace(m, **kw)
