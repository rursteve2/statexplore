"""Model-term structure for interpretation text (v1.4.0 final, B3-MAN-02).

Interpretation text must know two facts about a fitted model: whether it has an INTERACTION term and whether a
predictor entered through a TRANSFORMED column or basis (natural spline, polynomial, I(), log() ...). Neither may be
guessed from a ':' anywhere in a coefficient label: R's namespace operators ('splines::ns'), function arguments,
factor level labels ('09:00') and display names can all contain ':'.

The facts come from the fit's own `terms()` object whenever the result stored it (written by R in the same run as the
fit): the prediction basis (`pred_basis`) or the plot-data design (`plot_data["design"]`) record R's term labels with
the variables of each term (the rows of `attr(terms, "factors")`). A term with two or more variables is an
interaction; a variable that is a call (`splines::ns(v002, df = 2)`, `poly(v002, 2, raw = TRUE)`) is a transformed
column. A caller may pass R term labels it holds itself (alias space, e.g. the mixed model's fitted term labels).
Only when neither is available are the displayed coefficient labels parsed, with the same R-aware splitter.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

# A call at the start of a component: name( / pkg::name( / pkg:::name( (names possibly backquoted).
_NAME = r"(?:`[^`]+`|[A-Za-z.][A-Za-z0-9._]*)"
_CALL = re.compile(rf"^{_NAME}(?::::?{_NAME})?\(")


def split_interaction(label: str) -> list[str]:
    """The components of one R term label or design-column name joined by the interaction operator ':'.

    A ':' separates components only at the top level: never inside (), [], {}, quotes or backquotes, and never as part
    of the namespace operators '::' / ':::'. 'splines::ns(x, df = 2)1' is ONE component; 'g:x' is two."""
    parts: list[str] = []
    depth, quote, start, i, n = 0, None, 0, 0, len(label)
    while i < n:
        c = label[i]
        if quote:
            if c == "\\" and quote != "`":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth = max(depth - 1, 0)
        elif c == ":" and depth == 0:
            j = i
            while j < n and label[j] == ":":
                j += 1
            if j - i == 1:                       # a single ':' is the interaction operator
                parts.append(label[start:i])
                start = j
            i = j                                # '::' / ':::' belong to a namespace-qualified name
            continue
        i += 1
    parts.append(label[start:])
    return parts


def is_call(component: str) -> bool:
    """True for a component that is a function call (a transformed column or basis), e.g. 'splines::ns(x, df = 2)1',
    'poly(x, 2, raw = TRUE)2', 'log(x)', 'I(x^2)'. A factor column 'g=b' or a variable 'x' is not."""
    return bool(_CALL.match(component.strip()))


def call_text(component: str) -> str:
    """The call itself, without the column suffix R appends: 'splines::ns(x, df = 2)1' -> 'splines::ns(x, df = 2)'."""
    s = component.strip()
    depth, quote = 0, None
    for i, c in enumerate(s):
        if quote:
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return s[:i + 1]
    return s


LABEL_SOURCE = "displayed coefficient labels (no stored term structure)"


@dataclass(frozen=True)
class Terms:
    """The variables of each model term (intercept excluded) and where that structure came from."""
    terms: tuple[tuple[str, ...], ...]
    source: str

    @property
    def has_interaction(self) -> bool:
        return any(len(t) > 1 for t in self.terms)

    @property
    def has_transformed(self) -> bool:
        return any(is_call(v) for t in self.terms for v in t)

    @property
    def verified(self) -> bool:
        """v1.5 (A07): the structure came from R (stored terms() or the fitted term labels), not from parsing the
        displayed coefficient labels (the last-resort fallback is never an authority for a claim)."""
        return self.source != LABEL_SOURCE


def _items(v: Any) -> list:
    if v is None or v == {}:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def stored(result) -> Terms | None:
    """R's own term structure stored with the result (prediction basis first, then the plot-data design); None when the
    result holds neither (older results, kinds without them, or a structure recorded as unavailable)."""
    v = result.values if isinstance(getattr(result, "values", None), dict) else {}
    pd_ = v.get("plot_data") if isinstance(v.get("plot_data"), dict) else {}
    for source, rec in (("R terms() of the fit (prediction basis)", v.get("pred_basis")),
                        ("R terms() of the fit (plot-data design)", pd_.get("design"))):
        if not isinstance(rec, dict) or rec.get("status") != "ok":
            continue
        labels, tvars = _items(rec.get("term_labels")), _items(rec.get("term_vars"))
        if len(labels) != len(tvars):
            continue
        return Terms(tuple(tuple(str(x) for x in _items(t)) for t in tvars), source)
    return None


def from_labels(labels: Iterable[str], source: str) -> Terms:
    """Terms from R term labels (alias space: 'v001', 'v001:v002', 'splines::ns(v002, df = 2)')."""
    return Terms(tuple(tuple(p.strip() for p in split_interaction(str(lab))) for lab in labels
                       if str(lab) and "|" not in str(lab)), source)


def of_result(result, labels: Iterable[str] | None = None, coef_labels: Iterable[str] = ()) -> Terms:
    """The term structure used by the interpretation text: R term labels given by the caller, else the structure stored
    with the result, else (last resort) the displayed coefficient labels parsed with the R-aware splitter."""
    if labels is not None:
        return from_labels(labels, "R term labels of the fitted object")
    return stored(result) or from_labels(coef_labels, LABEL_SOURCE)


def transformed_labels(coef_labels: Iterable[str]) -> list[str]:
    """The displayed transformed columns / bases among coefficient labels, in order, once each ('splines::ns(x, df =
    2)' for the rows '...1' and '...2')."""
    out: list[str] = []
    for lab in coef_labels:
        for part in split_interaction(str(lab)):
            if is_call(part) and call_text(part) not in out:
                out.append(call_text(part))
    return out


def is_transformed_row(label: str) -> bool:
    """A coefficient (design column) that involves a transformed column or basis."""
    return any(is_call(p) for p in split_interaction(str(label)))


def effect_parts(effect: str, names: Iterable[str]) -> list[str]:
    """The factors of an ANOVA effect label 'A:B' whose factor names may themselves contain ':' (display names): the
    decomposition into known names (longest first) when one exists, else the plain ':' split."""
    known = sorted({str(n) for n in names if n}, key=len, reverse=True)
    s = str(effect)

    def walk(pos: int) -> list[str] | None:
        if pos == len(s):
            return []
        for nm in known:
            end = pos + len(nm)
            if s.startswith(nm, pos) and (end == len(s) or s[end] == ":"):
                rest = walk(end + 1 if end < len(s) else end)
                if rest is not None:
                    return [nm] + rest
        return None

    got = walk(0) if known and s else None
    return got if got else s.split(":")


# ---- v1.5 (A07, F140-OD-01): the VERIFIED role of every design column ---------------------------------------------------
# A coefficient is described from the fit's own design metadata, never from its label: R's terms() (term labels, the
# variables of each term and their coding: rows of attr(terms, "factors")), the variable types and factor levels, the
# contrasts and the design-column names of model.matrix(), all recorded by R in the same run as the fit (prediction
# basis, else plot-data design). The column -> term assignment (R's attr(X, "assign")) is rebuilt from that structure
# by R's own naming rule (columns grouped by term in term order; within a term the cartesian product of the
# components' columns, the first component varying fastest; a treatment-coded factor contributes its non-reference
# levels, a fully coded one every level; a numeric variable one column; an expression (ns(), poly(), log(), I() ...)
# the columns R named after it) and is accepted ONLY when it reproduces R's design-column names exactly. Otherwise the
# map is unavailable with its reason, and no per-unit / contrast / basis claim is made.
ROLE_INTERCEPT = "intercept"
ROLE_LINEAR = "linear"                 # a numeric variable entered as is: a per-unit coefficient
ROLE_CONTRAST = "factor_contrast"      # treatment coding: a level minus the reference level
ROLE_INDICATOR = "factor_indicator"    # full indicator coding (no reference level in this term)
ROLE_TRANSFORMED = "transformed"       # a one-column expression (log(w), I(x^2)): per unit of that column
ROLE_BASIS = "basis"                   # one column of a multi-column (or coded) expression: ns(), bs(), poly() ...
ROLE_INTERACTION = "interaction"       # a column of a term with two or more variables
ROLES = (ROLE_INTERCEPT, ROLE_LINEAR, ROLE_CONTRAST, ROLE_INDICATOR, ROLE_TRANSFORMED, ROLE_BASIS, ROLE_INTERACTION)
_SUFFIX = re.compile(r"[A-Za-z0-9._]*")


@dataclass(frozen=True)
class Part:
    """One component of a design column (alias space). kind: numeric | factor | expression."""
    expr: str
    kind: str
    level: str | None = None           # factor level of this column
    reference: str | None = None       # treatment reference level (None: full indicator coding)
    suffix: str = ""                   # the column suffix R appended to an expression ('1', '2' ...)
    column: int = 1                    # 1-based position among the expression's columns
    columns: int = 1                   # number of design columns of the expression

    @property
    def role(self) -> str:
        if self.kind == "numeric":
            return ROLE_LINEAR
        if self.kind == "factor":
            return ROLE_CONTRAST if self.reference is not None else ROLE_INDICATOR
        return ROLE_TRANSFORMED if self.columns == 1 and not self.suffix else ROLE_BASIS


@dataclass(frozen=True)
class Column:
    name: str                          # R design-column name (alias space)
    term: str | None                   # R term label (None: the intercept)
    parts: tuple[Part, ...]
    conditional_on: tuple[str, ...]    # variables of higher-order terms that contain this term (interaction partners)

    @property
    def role(self) -> str:
        if self.term is None:
            return ROLE_INTERCEPT
        return ROLE_INTERACTION if len(self.parts) > 1 else self.parts[0].role


@dataclass(frozen=True)
class DesignMap:
    columns: tuple[Column, ...]
    source: str


def _design_record(result) -> tuple[dict | None, str]:
    v = result.values if isinstance(getattr(result, "values", None), dict) else {}
    pd_ = v.get("plot_data") if isinstance(v.get("plot_data"), dict) else {}
    seen = []
    for source, rec in (("R terms() and model.matrix() of the fit (prediction basis)", v.get("pred_basis")),
                        ("R terms() and model.matrix() of the fit (plot-data design)", pd_.get("design"))):
        if isinstance(rec, dict):
            if rec.get("status") == "ok" and rec.get("X_names") is not None:
                return rec, source
            seen.append(f"{source}: {rec.get('reason') or rec.get('status')}")
    return None, ("the result has no stored design structure" if not seen else "; ".join(seen))


def design_map(result) -> tuple[DesignMap | None, str]:
    """(map, source) or (None, reason): the verified role of every design column of the fit (see above)."""
    rec, source = _design_record(result)
    if rec is None:
        return None, source
    try:
        return _build_map(rec, source), source
    except (ValueError, TypeError, AttributeError) as e:   # a malformed stored record: no map, never a crash
        return None, f"{source}: {e}"


def _build_map(rec: dict, source: str) -> DesignMap:
    xn = [str(x) for x in _items(rec.get("X_names"))]
    labels = [str(x) for x in _items(rec.get("term_labels"))]
    tvars = [[str(y) for y in _items(t)] for t in _items(rec.get("term_vars"))]
    tcode = [[int(y) for y in _items(t)] for t in _items(rec.get("term_coding"))]
    variables = [str(x) for x in _items(rec.get("variables"))]
    types = [str(x) for x in _items(rec.get("types"))]
    levels = [[str(y) for y in _items(t)] for t in _items(rec.get("levels"))]
    ctr = rec.get("contrasts") if isinstance(rec.get("contrasts"), dict) else {}
    if not (len(labels) == len(tvars) == len(tcode)) or any(len(a) != len(b) for a, b in zip(tvars, tcode)):
        raise ValueError("the stored term structure is malformed")
    if not (len(variables) == len(types) == len(levels)):
        raise ValueError("the stored variable types / levels are malformed")
    vinfo = dict(zip(variables, zip(types, levels)))
    # the columns R named after each expression (in order of first appearance), from the design-column names
    comps = [split_interaction(x) for x in xn]

    def expr_suffixes(e: str) -> list[str]:
        out: list[str] = []
        for cs in comps:
            for c in cs:
                if c.startswith(e) and _SUFFIX.fullmatch(c[len(e):]) and c[len(e):] not in out:
                    out.append(c[len(e):])
        return out

    def parts_of(v: str, coding: int) -> list[Part]:
        if v in vinfo:
            typ, lev = vinfo[v]
            if typ == "numeric":
                return [Part(v, "numeric")]
            if typ != "factor" or not lev:
                raise ValueError(f"variable {v!r} has type {typ!r}: no verified coding")
            c = ctr.get(v)
            c = c[0] if isinstance(c, list) and len(c) == 1 else c
            if c not in (None, "contr.treatment"):
                raise ValueError(f"factor {v!r} is coded with {c!r}, not treatment contrasts")
            if coding == 1:
                return [Part(v, "factor", level=x, reference=lev[0]) for x in lev[1:]]
            if coding == 2:
                return [Part(v, "factor", level=x) for x in lev]
            raise ValueError(f"unknown coding {coding} of {v!r}")
        sfx = expr_suffixes(v)
        if not sfx:
            raise ValueError(f"no design column of {v!r}")
        return [Part(v, "expression", suffix=s, column=i + 1, columns=len(sfx)) for i, s in enumerate(sfx)]

    def name(p: Part) -> str:
        return p.expr + (p.level if p.kind == "factor" else p.suffix if p.kind == "expression" else "")

    sets = [frozenset(t) for t in tvars]
    cols: list[Column] = []
    if int(rec.get("intercept") or 0) == 1:
        cols.append(Column("(Intercept)", None, (), ()))
    for lab, vs, cd, s in zip(labels, tvars, tcode, sets):
        per = [parts_of(v, c) for v, c in zip(vs, cd)]
        higher = sorted({w for o in sets if s < o for w in o - s})
        combos: list[tuple[Part, ...]] = [()]
        for plist in per:                          # the first component varies fastest (R's model.matrix order)
            combos = [c + (p,) for p in plist for c in combos]
        for c in combos:
            cols.append(Column(":".join(name(p) for p in c), lab, c, tuple(higher)))
    got = [c.name for c in cols]
    if got != xn:
        raise ValueError("the design-column names are not reproduced from the stored term structure "
                         f"(expected {len(got)} columns {got[:6]}..., R recorded {len(xn)} {xn[:6]}...)")
    if len(set(got)) != len(got):
        raise ValueError("duplicate design-column names")
    return DesignMap(tuple(cols), source)


def coefficient_columns(result, labels: list[str]) -> tuple[list[Column] | None, str]:
    """The verified design column of every coefficient row of ONE coefficient block (displayed labels in table order;
    an intercept row may be absent, e.g. a proportional-odds model): (columns, source) or (None, reason). The rows
    follow R's coefficient order = design-column order; the alignment is accepted only when the counts agree, the
    intercept rows coincide and every row has as many top-level components as its design column."""
    dm, src = design_map(result)
    if dm is None:
        return None, src
    cols = list(dm.columns)
    if labels and labels[0] != "(Intercept)" and cols and cols[0].term is None:
        cols = cols[1:]
    if len(cols) != len(labels):
        return None, f"{src}: {len(labels)} coefficient rows for {len(cols)} design columns"
    for lab, c in zip(labels, cols):
        if (lab == "(Intercept)") != (c.term is None):
            return None, f"{src}: the intercept rows do not coincide"
        if c.term is not None and len(split_interaction(lab)) != len(split_interaction(c.name)):
            return None, f"{src}: row {lab!r} does not match design column {c.name!r}"
    return cols, src


_ALIAS = re.compile(r"(?<![A-Za-z0-9_.])v\d{3,4}")


def alias_display(label: str, col: Column, aliases: Iterable[str]) -> dict[str, str] | None:
    """The display name of every variable alias in a design column, read from the row's displayed label: the label is
    the column name with each alias replaced by its display name (and '=' before a factor level; framework._rename),
    so the column name with its aliases as wildcards must match the label exactly. None when it does not."""
    known = sorted({str(a) for a in aliases}, key=len, reverse=True)
    if not known:
        return None
    pat, pos, groups = [], 0, {}
    for m in _ALIAS.finditer(col.name):
        tok = next((a for a in known if col.name.startswith(a, m.start())), None)
        if tok is None:
            continue
        end = m.start() + len(tok)
        pat.append(re.escape(col.name[pos:m.start()]))
        g = "a" + tok[1:]
        pat.append(f"(?P={g})" if g in groups else f"(?P<{g}>.+?)")
        groups[g] = tok
        if end < len(col.name) and col.name[end] not in ":*() ,|-~+^=.[]":
            pat.append("=")
        pos = end
    pat.append(re.escape(col.name[pos:]))
    m = re.fullmatch("".join(pat), label, re.S)
    if m is None:
        return None
    return {tok: m.group(g) for g, tok in groups.items()}


def display_parts(label: str, col: Column, aliases: Iterable[str] = ()) -> list[str]:
    """The displayed name of each component of a coefficient row (variable / expression without the level or column
    suffix): the component's alias-space expression with each alias replaced by the display name read from the row's
    own label (alias_display); the whole label when that is not possible."""
    names = alias_display(label, col, aliases)
    if names is None:
        return [label] * len(col.parts)
    known = sorted(names, key=len, reverse=True)

    def rename(e: str) -> str:
        return _ALIAS.sub(lambda m: next((names[a] + m.group(0)[len(a):] for a in known if m.group(0).startswith(a)),
                                         m.group(0)), e)
    return [rename(p.expr) for p in col.parts]


def result_aliases(result) -> list[str]:
    """The variable aliases recorded in a result's inputs (any role; a dict of role lists or a plain list)."""
    v = (getattr(result, "inputs", None) or {}).get("variables") if isinstance(getattr(result, "inputs", None), dict) \
        else None
    items = [x for vs in v.values() for x in (vs if isinstance(vs, list) else [vs])] if isinstance(v, dict) else \
        list(v) if isinstance(v, list) else []
    return [str(x["alias"]) for x in items if isinstance(x, dict) and x.get("alias")]
