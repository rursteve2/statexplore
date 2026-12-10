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
    return stored(result) or from_labels(coef_labels, "displayed coefficient labels (no stored term structure)")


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
