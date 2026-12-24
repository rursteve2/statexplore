"""The v1.7.0 SEM model definition (SemModel): one auditable specification shared by the builder, the diagram, the
syntax view, the fitted result, the R views and the saved project.

A model is an ordered list of parameters (lavaan's parameter-table grain) plus defined parameters (:=), constraints
(==, <, >) and options. Names are USER names: an observed variable is named by its dataset variable `name` (the
immutable column name); a latent factor by the name the user gave it. R never sees these names: binding.NameTable maps
them to safe R identifiers (dataset aliases v001.., sx_f1.., sx_l1.., sx_d1..) with a reversible table.

Identity: `model_hash()` is the SHA-256 of `canonical_json()`, the fit-relevant content only (parameters, defined
parameters, constraints, options). `meta` (the source text the user typed, factor descriptions, title) is preserved but
not hashed: re-typing the same model with other spacing or comments is the same model.

Parameter ORDER is part of the identity: under marker scaling the first indicator of a factor is its marker.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field, fields, replace
from typing import Any, Iterable

from .refusals import SemRefused

MODEL_SCHEMA = "sx-sem-model/1"
OPS = ("=~", "~", "~~", "~1")
CONSTRAINT_OPS = ("==", "<", ">")
MISSING = ("listwise", "fiml")
SCALING = ("marker", "unit_variance")          # unit_variance <=> lavaan std.lv = TRUE
GROUP_EQUAL = ("loadings", "intercepts", "means", "thresholds", "residuals", "residual.covariances", "lv.variances",
               "lv.covariances", "regressions")
_EXPR_TOKEN = re.compile(r"\s*(?:(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)|(?P<name>[A-Za-z][A-Za-z0-9_.]*)"
                         r"|(?P<op>[-+*/^()]))")
_BAD_NAME = re.compile(r"[`\x00-\x1f\x7f]")


def _num(x: Any) -> float | None:
    """A fixed value (float) or None (NA = free). Booleans, NaN and infinities are refused."""
    if x is None:
        return None
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(float(x)):
        raise SemRefused("sem.syntax.modifier_not_allowed", f"{x!r} is not a finite number")
    return float(x)


def check_name(name: Any, what: str = "name") -> str:
    if not isinstance(name, str) or not name.strip() or _BAD_NAME.search(name):
        raise SemRefused("sem.syntax.bad_name", f"{what} {name!r}")
    return name


@dataclass(frozen=True)
class Param:
    """One model parameter. op: '=~' (lhs factor measured by rhs), '~' (lhs regressed on rhs), '~~' (covariance /
    variance; rhs == lhs for a variance), '~1' (intercept / mean of lhs; rhs is '').
    value: fixed values per group (one entry = all groups); an entry None is NA (explicitly free); value None means
    lavaan's default for this parameter (free, or fixed by the scaling rule). label: per group. start: per group."""
    op: str
    lhs: str
    rhs: str = ""
    value: tuple[float | None, ...] | None = None
    label: tuple[str, ...] | None = None
    start: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if self.op not in OPS:
            raise SemRefused("sem.syntax.operator_not_allowed", repr(self.op))
        check_name(self.lhs)
        if self.op == "~1":
            if self.rhs:
                raise SemRefused("sem.syntax.parse_error", "an intercept has no right-hand side")
        else:
            check_name(self.rhs)
        for name, vals in (("value", self.value), ("label", self.label), ("start", self.start)):
            if vals is not None and (not isinstance(vals, tuple) or not vals):
                raise SemRefused("sem.syntax.modifier_not_allowed", f"{name} must be a non-empty tuple")
        if self.value is not None:
            object.__setattr__(self, "value", tuple(_num(v) for v in self.value))
        if self.start is not None:
            if any(v is None for v in self.start):
                raise SemRefused("sem.syntax.modifier_not_allowed", "start values must be numbers")
            object.__setattr__(self, "start", tuple(_num(v) for v in self.start))
        if self.label is not None:
            for lab in self.label:
                if not isinstance(lab, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", lab):
                    raise SemRefused("sem.syntax.bad_name", f"label {lab!r} (labels start with a letter and use "
                                                            f"letters, digits, '_' and '.')")

    def key(self) -> tuple[str, str, str]:
        """Identity of the parameter (a covariance is symmetric)."""
        if self.op == "~~":
            a, b = sorted((self.lhs, self.rhs))
            return ("~~", a, b)
        return (self.op, self.lhs, self.rhs)

    def text(self) -> str:
        return f"{self.lhs} ~ 1" if self.op == "~1" else f"{self.lhs} {self.op} {self.rhs}"

    def to_dict(self) -> dict[str, Any]:
        return {"op": self.op, "lhs": self.lhs, "rhs": self.rhs,
                "value": list(self.value) if self.value is not None else None,
                "label": list(self.label) if self.label is not None else None,
                "start": list(self.start) if self.start is not None else None}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Param":
        _only(d, {"op", "lhs", "rhs", "value", "label", "start"}, "parameter")
        t = lambda k: tuple(d[k]) if d.get(k) is not None else None  # noqa: E731
        return cls(d["op"], d["lhs"], d.get("rhs", ""), t("value"), t("label"), t("start"))


def parse_expr(text: str) -> tuple[str, list[str]]:
    """Canonical text and identifier list of an arithmetic expression over labels / defined names and numbers
    (+ - * / ^ and parentheses only). Anything else is refused."""
    pos, toks, names, depth = 0, [], [], 0
    text = text.strip()
    while pos < len(text):
        m = _EXPR_TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise SemRefused("sem.syntax.free_form", f"{text[pos:pos + 20]!r} in expression {text!r}")
        pos = m.end()
        if m.group("num"):
            toks.append(repr(float(m.group("num"))) if "." in m.group("num") or "e" in m.group("num").lower()
                        else m.group("num"))
        elif m.group("name"):
            if pos < len(text) and text[pos:].lstrip().startswith("("):
                raise SemRefused("sem.syntax.free_form", f"function call {m.group('name')}(...) in expression "
                                                         f"{text!r}")
            toks.append(m.group("name"))
            names.append(m.group("name"))
        else:
            op = m.group("op")
            depth += {"(": 1, ")": -1}.get(op, 0)
            if depth < 0:
                raise SemRefused("sem.syntax.parse_error", f"unbalanced ')' in {text!r}")
            toks.append(op)
        if pos < len(text) and not text[pos:].strip():
            pos = len(text)
    if depth != 0 or not toks:
        raise SemRefused("sem.syntax.parse_error", f"incomplete expression {text!r}")
    # operand / operator alternation check (unary minus allowed)
    expect_operand = True
    for t in toks:
        operand = t not in ("+", "-", "*", "/", "^", "(", ")")
        if expect_operand:
            if operand:
                expect_operand = False
            elif t not in ("(", "-"):
                raise SemRefused("sem.syntax.parse_error", f"unexpected {t!r} in expression {text!r}")
        else:
            if operand or t == "(":
                raise SemRefused("sem.syntax.parse_error", f"missing operator before {t!r} in {text!r}")
            if t != ")":
                expect_operand = True
    if expect_operand:
        raise SemRefused("sem.syntax.parse_error", f"expression {text!r} ends with an operator")
    out = ""
    for i, t in enumerate(toks):
        if t in ("+", "-", "*", "/", "^") and not (t == "-" and (i == 0 or toks[i - 1] in ("(", "+", "-", "*", "/", "^"))):
            out += f" {t} "
        else:
            out += t
    return out, names


@dataclass(frozen=True)
class Defined:
    """A defined parameter `name := expr` (e.g. an indirect effect a*b)."""
    name: str
    expr: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", self.name or ""):
            raise SemRefused("sem.syntax.bad_name", f"defined parameter {self.name!r}")
        object.__setattr__(self, "expr", parse_expr(self.expr)[0])

    def names(self) -> list[str]:
        return parse_expr(self.expr)[1]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "expr": self.expr}


@dataclass(frozen=True)
class Constraint:
    lhs: str
    op: str
    rhs: str

    def __post_init__(self) -> None:
        if self.op not in CONSTRAINT_OPS:
            raise SemRefused("sem.syntax.operator_not_allowed", repr(self.op))
        object.__setattr__(self, "lhs", parse_expr(self.lhs)[0])
        object.__setattr__(self, "rhs", parse_expr(self.rhs)[0])

    def names(self) -> list[str]:
        return parse_expr(self.lhs)[1] + parse_expr(self.rhs)[1]

    def to_dict(self) -> dict[str, Any]:
        return {"lhs": self.lhs, "op": self.op, "rhs": self.rhs}


@dataclass(frozen=True)
class SemOptions:
    """Estimation options. Design settings (cluster, weights, imputation) exist only so that a request for them is
    refused explicitly (never discarded). New options: add a field WITH a default that reproduces the previous
    behaviour, so older saved models keep their hash: a field that is not in BASE_OPTION_FIELDS (the v1.7.0 infra
    set) is left out of the canonical JSON while it equals its default (see SEM_API.md)."""
    estimator: str = "ML"
    missing: str = "listwise"
    scaling: str = "marker"
    group: str | None = None
    group_levels: tuple[Any, ...] | None = None     # explicit group order (codes); None = dataset level order
    group_equal: tuple[str, ...] = ()
    group_partial: tuple[str, ...] = ()            # parameter texts, e.g. "A =~ a2", "a1 ~ 1"
    ordered: tuple[str, ...] = ()                  # observed variables analysed as ordered (WLSMV)
    treat_continuous: tuple[str, ...] = ()         # ordinal / binary variables explicitly analysed as continuous
    conf: float = 0.95
    seed: int | None = None
    cluster: str | None = None
    weights: str | None = None
    imputation: str | None = None
    # ---- v170/path (C07): bootstrap of a validated continuous ML route (validated in sem/bootstrap.py) ----
    bootstrap: int = 0                             # number of resamples; 0 = delta-method uncertainty only (default)
    boot_ci: str = "percentile"                    # bootstrap interval type (only "percentile" is offered)
    # ---- end v170/path ----
    # v170/cfa: WLSMV parameterization of ordered indicators ("delta" | "theta"); validated in cfa.py
    parameterization: str = "delta"
    # v170/cfa: optimizer iteration limit (lavaan control iter.max); None = lavaan default
    iter_max: int | None = None
    # v1.7.0 review G-3 (non-base field: omitted from the canonical JSON while empty, so earlier hashes are unchanged):
    # numeric columns the user confirmed are measurements although their values look like a sequential ID
    not_identifiers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for f in ("group_equal", "group_partial", "ordered", "treat_continuous", "not_identifiers"):
            v = getattr(self, f)
            if isinstance(v, (str, bytes)) or not isinstance(v, (tuple, list)):
                raise SemRefused("sem.options.unsupported", f"{f} must be a list")
            object.__setattr__(self, f, tuple(v))
        if self.group_levels is not None:
            object.__setattr__(self, "group_levels", tuple(self.group_levels))

    @property
    def std_lv(self) -> bool:
        return self.scaling == "unit_variance"

    def to_dict(self) -> dict[str, Any]:
        d = {}
        for f in fields(self):
            v = getattr(self, f.name)
            if f.name not in BASE_OPTION_FIELDS and v == f.default:
                continue
            d[f.name] = list(v) if isinstance(v, tuple) else v
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SemOptions":
        _only(d, {f.name for f in fields(cls)}, "options")
        return cls(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items()})


# frozen at v1.7.0 infra (literal on purpose): a field added later is hashed only when it differs from its default
BASE_OPTION_FIELDS = frozenset({"estimator", "missing", "scaling", "group", "group_levels", "group_equal",
                                "group_partial", "ordered", "treat_continuous", "conf", "seed", "cluster", "weights",
                                "imputation"})


def _only(d: Any, allowed: set[str], what: str) -> None:
    if not isinstance(d, dict):
        raise SemRefused("sem.syntax.parse_error", f"{what} is not an object")
    extra = set(d) - allowed
    if extra:   # fail closed: a field this version does not know (newer layout) is never dropped silently
        raise SemRefused("sem.syntax.parse_error", f"{what} has unknown fields {sorted(extra)} (saved by a newer "
                                                   f"version?)")


@dataclass(frozen=True)
class SemModel:
    params: tuple[Param, ...] = ()
    defined: tuple[Defined, ...] = ()
    constraints: tuple[Constraint, ...] = ()
    options: SemOptions = field(default_factory=SemOptions)
    meta: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    # ---- names ------------------------------------------------------
    def latents(self) -> list[str]:
        return _unique(p.lhs for p in self.params if p.op == "=~")

    def observed(self) -> list[str]:
        lat = set(self.latents())
        return [n for n in _unique(x for p in self.params for x in (p.lhs, p.rhs) if x) if n not in lat]

    def labels(self) -> list[str]:
        return _unique(lab for p in self.params if p.label for lab in p.label)

    def endogenous(self) -> list[str]:
        """Variables (observed or latent) with an incoming path (indicators and regression outcomes)."""
        return _unique([p.rhs for p in self.params if p.op == "=~"] + [p.lhs for p in self.params if p.op == "~"])

    def exogenous_observed(self) -> list[str]:
        endo = set(self.endogenous())
        return [n for n in self.observed() if n not in endo]

    def has_groups(self) -> bool:
        return self.options.group is not None

    # ---- identity ---------------------------------------------------
    def fit_dict(self) -> dict[str, Any]:
        return {"schema": MODEL_SCHEMA, "params": [p.to_dict() for p in self.params],
                "defined": [d.to_dict() for d in self.defined],
                "constraints": [c.to_dict() for c in self.constraints], "options": self.options.to_dict()}

    def canonical_json(self) -> str:
        return json.dumps(self.fit_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

    def model_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {**self.fit_dict(), "meta": dict(self.meta), "model_hash": self.model_hash()}

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, verify_hash: bool = True) -> "SemModel":
        """Read a stored model. A different schema, an unknown field or (with verify_hash) a stored hash that does not
        match the content is refused: a saved model is never half-read or silently altered."""
        _only(d, {"schema", "params", "defined", "constraints", "options", "meta", "model_hash"}, "model")
        if d.get("schema") != MODEL_SCHEMA:
            raise SemRefused("sem.syntax.parse_error", f"model schema {d.get('schema')!r} is not {MODEL_SCHEMA}")
        m = cls(tuple(Param.from_dict(p) for p in d.get("params", [])),
                tuple(Defined(x["name"], x["expr"]) for x in d.get("defined", [])),
                tuple(Constraint(x["lhs"], x["op"], x["rhs"]) for x in d.get("constraints", [])),
                SemOptions.from_dict(d.get("options", {})), dict(d.get("meta") or {}))
        if verify_hash and d.get("model_hash") is not None and d["model_hash"] != m.model_hash():
            raise SemRefused("sem.state.binding_mismatch", "stored model hash does not match the stored model")
        return m

    def with_options(self, **changes: Any) -> "SemModel":
        return replace(self, options=replace(self.options, **changes))

    def with_meta(self, **changes: Any) -> "SemModel":
        return replace(self, meta={**self.meta, **changes})

    # ---- structural validation (no data) -----------------------------
    def validate(self) -> "SemModel":
        """Structure checks that need no dataset; returns self or raises SemRefused. Dataset checks: binding.bind."""
        for check in STRUCTURE_CHECKS:
            check(self)
        return self


def _unique(xs: Iterable[str]) -> list[str]:
    out: list[str] = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


# ---- structural checks (extension point: append a callable(model) that raises SemRefused) ----------------------------

def _check_nonempty(m: SemModel) -> None:
    if not m.params:
        raise SemRefused("sem.model.empty")


def _check_duplicates(m: SemModel) -> None:
    seen: dict[tuple, Param] = {}
    for p in m.params:
        if p.key() in seen:
            raise SemRefused("sem.syntax.duplicate", p.text())
        seen[p.key()] = p


def _check_names(m: SemModel) -> None:
    lat, obs = set(m.latents()), set(m.observed())
    labels = m.labels()
    for lab in labels:
        if lab in lat or lab in obs:
            raise SemRefused("sem.model.ambiguous_name", f"label {lab!r} is also a factor / variable name")
    known = set(labels)
    for d in m.defined:
        if d.name in known or d.name in lat or d.name in obs:
            raise SemRefused("sem.model.ambiguous_name", f"defined parameter {d.name!r} repeats a name")
        for n in d.names():
            if n not in known:
                raise SemRefused("sem.model.undefined_label", f"{n!r} in {d.name} := {d.expr}")
        known.add(d.name)
    for c in m.constraints:
        for n in c.names():
            if n not in known:
                raise SemRefused("sem.model.undefined_label", f"{n!r} in {c.lhs} {c.op} {c.rhs}")
    # one label shared by parameters of different kinds would be an equality across kinds: allowed by lavaan only
    # for the same op; refuse mixing ops so that equality constraints stay auditable
    owner: dict[str, str] = {}
    for p in m.params:
        for lab in p.label or ():
            if owner.setdefault(lab, p.op) != p.op:
                raise SemRefused("sem.model.bad_constraint", f"label {lab!r} is used for parameters of different "
                                                             f"kinds ({owner[lab]} and {p.op})")
    for p in m.params:
        if p.op == "=~" and p.lhs == p.rhs:
            raise SemRefused("sem.model.nonrecursive", f"{p.text()} (a factor cannot measure itself)")


def _check_recursive(m: SemModel) -> None:
    """Directed paths: factor -> indicator (=~) and predictor -> outcome (~). Any cycle (incl. y ~ y) is refused."""
    edges: dict[str, list[str]] = {}
    for p in m.params:
        if p.op == "=~":
            edges.setdefault(p.lhs, []).append(p.rhs)
        elif p.op == "~":
            edges.setdefault(p.rhs, []).append(p.lhs)
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(n: str) -> None:
        state[n] = 1
        stack.append(n)
        for nxt in edges.get(n, []):
            if state.get(nxt) == 1:
                cyc = stack[stack.index(nxt):] + [nxt]
                raise SemRefused("sem.model.nonrecursive", " -> ".join(cyc), cycle=" -> ".join(cyc))
            if state.get(nxt) is None:
                visit(nxt)
        stack.pop()
        state[n] = 2

    for n in list(edges):
        if state.get(n) is None:
            visit(n)


def _check_options(m: SemModel) -> None:
    from .estimators import ESTIMATORS

    o = m.options
    for f in ("cluster", "weights", "imputation"):
        if getattr(o, f) not in (None, ""):
            raise SemRefused("sem.options.design_not_supported", f"{f} = {getattr(o, f)!r}")
    est = ESTIMATORS.get(o.estimator)
    if est is None:
        raise SemRefused("sem.options.unsupported", f"estimator {o.estimator!r} (offered: {', '.join(ESTIMATORS)})")
    if o.missing not in MISSING:
        raise SemRefused("sem.options.unsupported", f"missing-data handling {o.missing!r}")
    if o.scaling not in SCALING:
        raise SemRefused("sem.options.unsupported", f"scaling {o.scaling!r}")
    if not (isinstance(o.conf, float) and 0.5 <= o.conf <= 0.999):
        raise SemRefused("sem.options.unsupported", f"confidence level {o.conf!r}")
    if o.seed is not None and (isinstance(o.seed, bool) or not isinstance(o.seed, int)):
        raise SemRefused("sem.options.unsupported", f"seed {o.seed!r}")
    if o.seed is not None and abs(o.seed) > 2147483647:    # v170/integ (review C P3-1): R's set.seed takes an integer
        raise SemRefused("sem.options.unsupported", f"seed {o.seed} is outside R's integer range "
                         "(-2147483647 to 2147483647); choose a smaller whole number")
    if o.ordered and o.missing == "fiml":
        raise SemRefused("sem.options.ordinal_fiml", ", ".join(o.ordered))
    if set(o.ordered) & set(o.treat_continuous):
        raise SemRefused("sem.options.unsupported", "a variable is both ordered and treated as continuous: "
                         + ", ".join(sorted(set(o.ordered) & set(o.treat_continuous))))
    obs = set(m.observed())
    for n in o.not_identifiers:
        if n not in obs:
            raise SemRefused("sem.options.unsupported", f"{n!r} is confirmed as 'not an identifier' but is not an "
                                                        f"observed variable of the model")
    for n in o.ordered + o.treat_continuous:
        if n not in obs:
            raise SemRefused("sem.options.unsupported", f"{n!r} is declared ordered / continuous but is not an "
                                                        f"observed variable of the model")
    exo = set(m.exogenous_observed())
    for n in o.ordered:
        if n in exo:
            raise SemRefused("sem.options.unsupported", f"{n!r} is only a predictor; ordered treatment applies to "
                                                        f"indicators and outcomes")
    est.check(m)
    if o.group is None:
        if o.group_equal or o.group_partial or o.group_levels:
            raise SemRefused("sem.options.unsupported", "group constraints without a grouping variable")
        for p in m.params:
            for k in ("value", "label", "start"):
                v = getattr(p, k)
                if v is not None and len(v) != 1:
                    raise SemRefused("sem.syntax.modifier_not_allowed", f"c(...) with {len(v)} values in "
                                                                        f"{p.text()} needs a multigroup model")
    else:
        if o.group in m.latents() or o.group in obs:
            raise SemRefused("sem.model.group_in_model", o.group)
        bad = [g for g in o.group_equal if g not in GROUP_EQUAL]
        if bad or len(set(o.group_equal)) != len(o.group_equal):
            raise SemRefused("sem.options.unsupported", f"group equality {bad or list(o.group_equal)}")
        for rel in o.group_partial:
            partial_param(rel, m)


def partial_param(text: str, m: SemModel) -> Param:
    """A group.partial release 'lhs op rhs' (op =~ ~ ~~, or 'x ~ 1'): it must name model variables / factors."""
    t = re.fullmatch(r"\s*(\S+)\s*(=~|~~|~)\s*(\S+)\s*", text or "")
    if not t:
        raise SemRefused("sem.model.bad_constraint", f"release {text!r}")
    lhs, op, rhs = t.groups()
    names = set(m.latents()) | set(m.observed())
    if op == "~" and rhs == "1":
        op, rhs = "~1", ""
    if lhs not in names or (rhs and rhs not in names):
        raise SemRefused("sem.model.bad_constraint", f"release {text!r} names something that is not in the model")
    return Param(op, lhs, rhs)


STRUCTURE_CHECKS: list = [_check_nonempty, _check_duplicates, _check_names, _check_recursive, _check_options]
