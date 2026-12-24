"""Allowlist parser and emitter of the SEM model syntax (a documented subset of lavaan model syntax).

Accepted statements (one per line or separated by ';'; a line ending in an operator continues on the next line;
'#' and '!' start comments):

    F =~ x1 + x2 + x3            factor F measured by indicators (second-order: indicators may be factors)
    y ~ x + F                    regression;  y ~ 1  intercept / mean
    x1 ~~ x2                     (residual) covariance;  x1 ~~ x1  (residual) variance
    ind := a*b                   defined parameter (arithmetic over labels: + - * / ^ and parentheses)
    a == b   a < b   a > b       constraints between labels / defined parameters

Modifiers before a term, joined with '*':  a number (fixed value), NA (free), a label, start(value), or c(...) of
numbers / NA / labels (one per group).  Names: letters, digits, '.', '_' (lavaan names), or `back-quoted` for
dataset variables with unusual names.  Everything else is refused with a typed reason (refusals.py): thresholds '|',
formative '<~', other operators, label()/equal()/any other function, quoted strings, R code, product terms ':' and
XWITH (latent interactions are deferred: the source text is preserved and nothing is fitted).

Round trip: parse(emit(m)) == m for every model m, and emit(parse(t)) is the canonical text of t.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from .model import Constraint, Defined, Param, SemModel, SemOptions, parse_expr
from .refusals import SemRefused

_PLAIN = re.compile(r"[A-Za-z.][A-Za-z0-9._]*")
_RESERVED = {"NA", "c", "start", "XWITH", "TRUE", "FALSE", "NULL", "Inf", "NaN", "label", "equal", "if", "else",
             "for", "function", "in", "while", "repeat", "next", "break"}
_TOKEN = re.compile(r"""
    (?P<ws>[ \t\r]+)
  | (?P<bq>`[^`\n]*`)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z.][A-Za-z0-9._]*)
  | (?P<op>=~|~~|~\*~|<~|:=|==|<=|>=|<-|->|~|<|>|\||%|\+|-|\*|/|\^|\(|\)|,|:|=)
  | (?P<str>["'])
""", re.X)
MAIN_OPS = ("=~", "~~", "~", ":=", "==", "<", ">")
REFUSED_OPS = ("~*~", "<~", "|", "%", "<=", ">=")
FREE_FORM_OPS = ("<-", "->", "=")
_CONTINUE_END = ("+", "*", "=~", "~", "~~", ":=", "==", "<", ">", "(", ",", "-", "/", "^")
_CONTINUE_START = ("+", "*", ",", ")")


@dataclass(frozen=True)
class Tok:
    kind: str      # name | num | op
    text: str
    pos: int       # offset in the statement


@dataclass(frozen=True)
class Statement:
    line: int
    text: str


def _strip_comments(text: str) -> str:
    out, in_bq = [], False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "`":
            in_bq = not in_bq
        elif ch in "#!" and not in_bq:
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif ch == "\n":
            in_bq = False
        out.append(ch)
        i += 1
    return "".join(out)


def statements(text: str) -> list[Statement]:
    """Split model text into statements (comments removed, continuation lines joined)."""
    if not isinstance(text, str):
        raise SemRefused("sem.syntax.parse_error", "model text is not text")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text):
        raise SemRefused("sem.syntax.free_form", "control characters in the model text")
    pieces: list[Statement] = []
    for n, line in enumerate(_strip_comments(text).split("\n"), 1):
        parts, buf, in_bq = [], "", False
        for ch in line:
            if ch == "`":
                in_bq = not in_bq
            if ch == ";" and not in_bq:
                parts.append(buf)
                buf = ""
            else:
                buf += ch
        parts.append(buf)
        pieces += [Statement(n, p.strip()) for p in parts if p.strip()]
    out: list[Statement] = []
    for st in pieces:
        if out and (out[-1].text.endswith(_CONTINUE_END) or st.text.startswith(_CONTINUE_START)):
            out[-1] = Statement(out[-1].line, out[-1].text + " " + st.text)
        else:
            out.append(st)
    return out


def tokenize(st: Statement) -> list[Tok]:
    toks, pos, s = [], 0, st.text
    while pos < len(s):
        m = _TOKEN.match(s, pos)
        if not m:
            raise SemRefused("sem.syntax.free_form", f"line {st.line}: {s[pos:pos + 20]!r}", line=st.line, column=pos + 1)
        kind = m.lastgroup
        if kind == "str":
            raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: quoted text (label(\"..\") and "
                                                                f"strings are not supported; write the label bare)",
                             line=st.line, column=pos + 1)
        if kind == "bq":
            name = m.group()[1:-1]
            if not name.strip():
                raise SemRefused("sem.syntax.bad_name", f"line {st.line}: empty `` name", line=st.line)
            toks.append(Tok("name", name, pos))
        elif kind != "ws":
            text = m.group()
            if kind == "op" and text in FREE_FORM_OPS:
                raise SemRefused("sem.syntax.free_form", f"line {st.line}: {text!r} (R assignment / argument syntax)",
                                 line=st.line, column=pos + 1)
            toks.append(Tok(kind, text, pos))
        pos = m.end()
    return toks


def _main_op(st: Statement, toks: list[Tok]) -> int:
    for i, t in enumerate(toks):
        if t.kind == "op" and t.text in REFUSED_OPS:
            hint = {"|": " (thresholds are estimated automatically for ordered indicators)",
                    "<~": " (formative composites are not offered)"}.get(t.text, "")
            raise SemRefused("sem.syntax.operator_not_allowed", f"line {st.line}: {t.text!r}{hint}",
                             line=st.line, column=t.pos + 1)
    for i, t in enumerate(toks):
        if t.kind == "op" and t.text in MAIN_OPS:
            return i
    raise SemRefused("sem.syntax.parse_error", f"line {st.line}: no operator in {st.text!r}", line=st.line)


def _split_top(toks: list[Tok], sep: str) -> list[list[Tok]]:
    out, cur, depth = [], [], 0
    for t in toks:
        if t.kind == "op" and t.text == "(":
            depth += 1
        elif t.kind == "op" and t.text == ")":
            depth -= 1
        if depth == 0 and t.kind == "op" and t.text == sep:
            out.append(cur)
            cur = []
        else:
            cur.append(t)
    out.append(cur)
    return out


def _number(toks: list[Tok], st: Statement) -> float | None:
    """A number, -number or NA (None)."""
    if len(toks) == 1 and toks[0].kind == "name" and toks[0].text == "NA":
        return None
    sign = 1.0
    if len(toks) == 2 and toks[0].text == "-":
        sign, toks = -1.0, toks[1:]
    if len(toks) == 1 and toks[0].kind == "num":
        return sign * float(toks[0].text)
    raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: {' '.join(t.text for t in toks)!r}",
                     line=st.line)


def _paren_args(toks: list[Tok], st: Statement) -> list[list[Tok]]:
    """toks = NAME ( ... ): the comma-separated argument token lists."""
    if len(toks) < 3 or toks[1].text != "(" or toks[-1].text != ")":
        raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: {' '.join(t.text for t in toks)!r}",
                         line=st.line)
    inner = toks[2:-1]
    return [a for a in _split_top(inner, ",")] if inner else []


def _modifier(toks: list[Tok], st: Statement, mods: dict[str, Any], latents: set[str], observed: set[str]) -> None:
    def put(kind: str, val: tuple) -> None:
        if kind in mods:
            raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: two {kind} modifiers on one term",
                             line=st.line)
        mods[kind] = val

    head = toks[0]
    if head.kind == "name" and len(toks) > 1 and toks[1].text == "(":
        if head.text == "start":
            args = _paren_args(toks, st)
            if len(args) == 1 and args[0] and args[0][0].text == "c" and len(args[0]) > 1:
                vals = tuple(_number(a, st) for a in _paren_args(args[0], st))
            elif len(args) == 1:
                vals = (_number(args[0], st),)
            else:
                raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: start() takes one value",
                                 line=st.line)
            if not vals or any(v is None for v in vals):
                raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: start values must be numbers",
                                 line=st.line)
            put("start", vals)
            return
        if head.text == "c":
            args = _paren_args(toks, st)
            if not args or any(not a for a in args):
                raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: empty c()", line=st.line)
            if all(len(a) == 1 and a[0].kind == "name" and a[0].text != "NA" for a in args):
                for a in args:
                    _label_ok(a[0], st, latents, observed)
                put("label", tuple(a[0].text for a in args))
            else:
                put("value", tuple(_number(a, st) for a in args))
            return
        raise SemRefused("sem.syntax.modifier_not_allowed", f"line {st.line}: {head.text}(...)", line=st.line,
                         column=head.pos + 1)
    if len(toks) == 1 and toks[0].kind == "name" and toks[0].text != "NA":
        _label_ok(toks[0], st, latents, observed)
        put("label", (toks[0].text,))
        return
    put("value", (_number(toks, st),))


def _label_ok(t: Tok, st: Statement, latents: set[str], observed: set[str]) -> None:
    if t.text in latents:
        raise SemRefused("sem.model.latent_interaction", f"line {st.line}: product with factor {t.text!r}",
                         line=st.line)
    if t.text in observed:
        raise SemRefused("sem.model.observed_interaction", f"line {st.line}: {t.text!r} is a variable, not a label",
                         line=st.line)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", t.text) or t.text in _RESERVED:
        raise SemRefused("sem.syntax.bad_name", f"line {st.line}: label {t.text!r}", line=st.line)


def _names_side(toks: list[Tok], st: Statement) -> list[str]:
    out = []
    for part in _split_top(toks, "+"):
        if len(part) != 1 or part[0].kind != "name":
            raise SemRefused("sem.syntax.parse_error", f"line {st.line}: left-hand side must be names joined by +",
                             line=st.line)
        out.append(part[0].text)
    return out


def _interaction_check(toks: list[Tok], st: Statement, latents: set[str]) -> None:
    """Products / powers of variables in a model statement: `:`, XWITH (any case), `^` and `I(...)` (v170/integ,
    review C P4-1). With a factor involved -> the latent-interaction deferral; otherwise an observed product."""
    def refuse(near: set[str], what: str) -> None:
        rid = "sem.model.latent_interaction" if near & latents else "sem.model.observed_interaction"
        raise SemRefused(rid, f"line {st.line}: {what!r}", line=st.line)

    names = {x.text for x in toks if x.kind == "name"}
    for i, t in enumerate(toks):
        if t.kind == "name" and t.text.upper() == "XWITH":
            raise SemRefused("sem.model.latent_interaction", f"line {st.line}: {t.text}", line=st.line)
        if t.kind == "op" and t.text in (":", "^"):
            near = {x.text for x in toks[max(0, i - 1):i + 2] if x.kind == "name"}
            refuse(near, " ".join(x.text for x in toks[max(0, i - 1):i + 2]))
        if t.kind == "name" and t.text == "I" and i + 1 < len(toks) and toks[i + 1].text == "(":
            refuse(names, st.text.strip())


def _defined_interaction_check(rhs: list[Tok], st: Statement, latents: set[str]) -> None:
    """`int := A*B` with factors A, B: a defined parameter is a function of labels, never a product of factors."""
    if {t.text for t in rhs if t.kind == "name"} & latents and any(t.text in ("*", ":", "^") for t in rhs):
        raise SemRefused("sem.model.latent_interaction", f"line {st.line}: {st.text.strip()!r} multiplies factors "
                                                         "(a ':=' definition is a function of parameter labels)",
                         line=st.line)


def parse(text: str, options: SemOptions | None = None, meta: dict[str, Any] | None = None) -> SemModel:
    """Parse model text into a validated SemModel (structure checks included; dataset checks are binding.bind).
    The source text is preserved in meta['source_syntax']."""
    sts = statements(text)
    tokd = [(st, tokenize(st)) for st in sts]
    latents: set[str] = set()
    for st, toks in tokd:
        i = _main_op(st, toks)
        if toks[i].text == "=~":
            latents.update(_names_side(toks[:i], st))
    observed: set[str] = set()
    for st, toks in tokd:
        i = _main_op(st, toks)
        if toks[i].text in ("=~", "~", "~~"):
            for part in _split_top(toks[i + 1:], "+"):
                last = [p for p in _split_top(part, "*")][-1]
                if len(last) == 1 and last[0].kind == "name":
                    observed.add(last[0].text)
            observed.update(n for n in _names_side(toks[:i], st) if toks[i].text != "=~")
    observed -= latents
    params: list[Param] = []
    defined: list[Defined] = []
    cons: list[Constraint] = []
    for st, toks in tokd:
        i = _main_op(st, toks)
        op = toks[i].text
        lhs_t, rhs_t = toks[:i], toks[i + 1:]
        if not lhs_t or not rhs_t:
            raise SemRefused("sem.syntax.parse_error", f"line {st.line}: {op!r} needs both sides", line=st.line)
        if op in (":=", "==", "<", ">"):
            lhs_s = st.text[:toks[i].pos]
            rhs_s = st.text[toks[i].pos + len(op):]
            if "`" in st.text:
                raise SemRefused("sem.syntax.free_form", f"line {st.line}: back-quoted names in an expression")
            if op == ":=":
                _defined_interaction_check(rhs_t, st, latents)
                if len(lhs_t) != 1 or lhs_t[0].kind != "name":
                    raise SemRefused("sem.syntax.parse_error", f"line {st.line}: ':=' needs one name on the left",
                                     line=st.line)
                defined.append(Defined(lhs_t[0].text, rhs_s))
            else:
                cons.append(Constraint(lhs_s, op, rhs_s))
            continue
        _interaction_check(toks, st, latents)
        for lhs in _names_side(lhs_t, st):
            for part in _split_top(rhs_t, "+"):
                if not part:
                    raise SemRefused("sem.syntax.parse_error", f"line {st.line}: empty term", line=st.line)
                chunks = _split_top(part, "*")
                if any(not c for c in chunks):
                    raise SemRefused("sem.syntax.parse_error", f"line {st.line}: empty modifier", line=st.line)
                mods: dict[str, Any] = {}
                for c in chunks[:-1]:
                    _modifier(c, st, mods, latents, observed)
                last = chunks[-1]
                if op == "~" and len(last) == 1 and last[0].kind == "num" and float(last[0].text) == 1.0:
                    params.append(Param("~1", lhs, "", mods.get("value"), mods.get("label"), mods.get("start")))
                    continue
                if len(last) != 1 or last[0].kind != "name" or (last[0].text in _RESERVED and last[0].text != "c"):
                    bad = " ".join(t.text for t in last)
                    rid = "sem.syntax.modifier_not_allowed" if last and last[0].kind == "name" and len(last) > 1 \
                        else "sem.syntax.parse_error"
                    raise SemRefused(rid, f"line {st.line}: {bad!r} is not a variable or factor name", line=st.line)
                params.append(Param(op, lhs, last[0].text, mods.get("value"), mods.get("label"), mods.get("start")))
    model = SemModel(tuple(params), tuple(defined), tuple(cons), options or SemOptions(),
                     {**(meta or {}), "source_syntax": text})
    return model.validate()


# ---- emitter ----------------------------------------------------------------------------------------------------------

def fmt_number(v: float | None) -> str:
    if v is None:
        return "NA"
    return str(int(v)) if float(v).is_integer() and abs(v) < 1e15 else repr(float(v))


def quote_name(name: str) -> str:
    return name if _PLAIN.fullmatch(name) and name not in _RESERVED else f"`{name}`"


def _vec(vals: tuple, f: Callable[[Any], str]) -> str:
    return f(vals[0]) if len(vals) == 1 else "c(" + ", ".join(f(v) for v in vals) + ")"


def term_text(p: Param, name: Callable[[str], str], label: Callable[[str], str]) -> str:
    mods = []
    if p.value is not None:
        mods.append(_vec(p.value, fmt_number))
    if p.start is not None:
        mods.append("start(" + _vec(p.start, fmt_number) + ")")
    if p.label is not None:
        mods.append(_vec(p.label, label))
    rhs = "1" if p.op == "~1" else name(p.rhs)
    return "*".join(mods + [rhs])


def rename_expr(expr: str, fn: Callable[[str], str]) -> str:
    out, pos = [], 0
    from .model import _EXPR_TOKEN

    while pos < len(expr):
        m = _EXPR_TOKEN.match(expr, pos)
        if m is None:
            raise SemRefused("sem.syntax.free_form", expr)
        lead = m.group()[:len(m.group()) - len(m.group().lstrip())]
        out.append(lead + (fn(m.group("name")) if m.group("name") else m.group().lstrip()))
        pos = m.end()
    return "".join(out) + expr[pos:]


def emit(model: SemModel, name: Callable[[str], str] | None = None, label: Callable[[str], str] | None = None) -> str:
    """Canonical model text. `name` maps factor / variable names (default: user names, back-quoted when unusual) and
    `label` maps labels and defined-parameter names (default: unchanged); binding.NameTable passes safe R ids."""
    name = name or quote_name
    label = label or (lambda s: s)
    lines: list[str] = []
    run: tuple[str, str] | None = None
    terms: list[str] = []

    def flush() -> None:
        if run is not None:
            op = "~" if run[0] == "~1" else run[0]
            lines.append(f"{name(run[1])} {op} " + " + ".join(terms))

    for p in model.params:
        key = (p.op, p.lhs)
        if key != run or p.op == "~1":
            flush()
            run, terms = key, []
        terms.append(term_text(p, name, label))
    flush()
    for d in model.defined:
        lines.append(f"{label(d.name)} := {rename_expr(d.expr, label)}")
    for c in model.constraints:
        lines.append(f"{rename_expr(c.lhs, label)} {c.op} {rename_expr(c.rhs, label)}")
    return "\n".join(lines) + "\n"


def edit(model: SemModel, text: str) -> SemModel:
    """A syntax edit of an existing model: same options and meta, new statements. Raises SemRefused and leaves
    `model` untouched (frozen) on any failure."""
    meta = {k: v for k, v in model.meta.items() if k != "source_syntax"}
    return parse(text, model.options, meta)
