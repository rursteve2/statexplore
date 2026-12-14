"""Teaching Example Finder (v1.1 §17.5): point to completed analyses that illustrate a teaching
point. Uses only results and searches already in the project — nothing is fitted or invented here."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ..core.project import Project

# EXT-A7-02: a teaching example needs a POSITIVE problem. Structured assessment statuses (core.assessment) are used where
# the result has them; free-text messages and screening flags are classified clause by clause, and a negated ("no
# convergence problems"), neutral ("Levene's test p = .43"), missing ("not tested") or unknown message is never a problem.
FLAGGED = ("review_recommended", "serious_concern")
STATUS_TEXT = {"review_recommended": "review recommended", "serious_concern": "serious concern"}
# structured diagnostic items that describe unstable estimation (the rest of the diagnostics are other teaching points)
STABILITY_CHECKS = ("Convergence", "Singular fit", "Separation", "Information matrix", "Random-effect variance at the "
                    "boundary", "Random-effect correlation at the boundary", "Events per parameter")

_UNSTABLE_POS = (r"did not converge", r"failed to converge", r"not converged", r"non-?convergence",
                 r"convergence (?:problem|failure|warning|code)", r"singular(?: fit|ity)?\b", r"separation",
                 r"large standard errors", r"ill-conditioned", r"(?:large|high|huge) condition number",
                 r"iteration limit reached", r"not (?:uniquely )?identifiable")
_ASSUMPTION_POS = (r"violat\w*", r"heteroscedastic\w*", r"heteroskedastic\w*", r"non-?normal\w*",
                   r"not normally distributed", r"unequal variances?", r"assumption is doubtful", r"departs? from",
                   r"doubtful")
_TESTS = (r"levene\w*", r"shapiro(?:-wilk)?", r"breusch(?:-pagan)?", r"mauchly\w*", r"sphericity",
          r"proportional[- ]odds", r"nominal_test", r"bartlett\w*")
_NEGATORS = re.compile(r"\b(?:no|not|none|never|without|nor|absence of|free of|neither|cannot be|could not be)\b")
_MISSING = re.compile(r"\b(?:not tested|not computed|could not be computed|cannot be computed|unavailable|not available|"
                      r"not assessable|not stored|approximate only|skipped)\b")
_P = re.compile(r"\bp\s*(<|=|≤|<=|>|>=)\s*(\d*\.\d+|\d+(?:\.\d*)?)(?:e(-?\d+))?")
_CLAUSES = re.compile(r";|\.(?=\s|$)|,?\s+but\s+|\s+however\b|\n")
_P_ABOVE_IS_NEUTRAL = 0.05


def _clauses(text: str) -> list[str]:
    return [c.strip() for c in _CLAUSES.split(text.lower()) if c and c.strip()]


_POST_NEG = re.compile(r"^\W*(?:(?:was|were|is|are|has been|have been)\s+)?(?:(?:not|never)\s+(?:detected|found|present|"
                       r"observed|seen|indicated|an issue|a problem)\b|absent\b|:\s*(?:none|no|false)\b|=\s*false\b)")


def _negated(clause: str, start: int, end: int) -> bool:
    """A negator in the few words before the match ("no convergence problems") or a negated predicate right after it
    ("separation was not detected"), within its clause."""
    before = clause[:start].split()[-4:]
    return bool(_NEGATORS.search(" ".join(before))) or bool(_POST_NEG.match(clause[end:]))


def _p_values(clause: str) -> list[tuple[str, float]]:
    out = []
    for op, num, exp in _P.findall(clause):
        try:
            out.append((op, float(num) * (10 ** int(exp) if exp else 1)))
        except ValueError:
            continue
    return out


def classify(text: str, topic: str) -> str:
    """"positive" (a stated problem), "neutral" (negated / no problem / p above the threshold), "missing" (a check that
    was not done) or "unknown" for one message about ``topic`` ("unstable" or "assumption"). Only "positive" is a
    teaching example; a named test without a stated result is "unknown", never a violation and never proof."""
    pos = _UNSTABLE_POS if topic == "unstable" else _ASSUMPTION_POS
    verdicts = []
    for c in _clauses(text):
        hit = neg = False
        for pat in pos:
            for m in re.finditer(pat, c):
                if _negated(c, m.start(), m.end()):
                    neg = True
                else:
                    hit = True
        if topic == "assumption" and not hit:
            if any(re.search(t, c) for t in _TESTS):
                ps = _p_values(c)
                if _MISSING.search(c):
                    verdicts.append("missing")
                    continue
                if any(op in ("<", "≤", "<=") and v <= _P_ABOVE_IS_NEUTRAL or op == "=" and v < _P_ABOVE_IS_NEUTRAL
                       for op, v in ps):
                    hit = True
                elif ps:
                    neg = True
        if hit and _MISSING.search(c) and not re.search(r"did not converge|failed to converge|not converged", c):
            verdicts.append("missing")
        elif hit:
            verdicts.append("positive")
        elif neg:
            verdicts.append("neutral")
        elif _MISSING.search(c) and (topic == "assumption" or any(re.search(p, c) for p in pos)):
            verdicts.append("missing")
    for v in ("positive", "neutral", "missing"):
        if v in verdicts:
            return v
    return "unknown"


def positive_clause(text: str, topic: str) -> str | None:
    """The first clause of ``text`` that states a problem, or None."""
    for c in _clauses(text):
        if classify(c, topic) == "positive":
            return c
    return None


@dataclass
class Example:
    category: str
    title: str
    detail: str
    source: str          # "result <id>" or "search <id> #<idx>"


def find(project: Project, alpha: float = 0.05, limit: int = 200) -> list[Example]:
    out: list[Example] = []
    out += _from_searches(project, alpha)
    out += _from_results(project)
    return out[:limit]


def _pt(p: float, lp: float | None = None, refs=()) -> str:
    """A p-value of an example (A11: the shared p convention; the log10 magnitude when p is below the double range;
    never a literal 0, never across `refs` such as alpha). `lp` is the natural-log p."""
    import math

    from ..core import numfmt

    log10 = lp / math.log(10) if lp is not None and lp == lp and math.isfinite(lp) else None
    if numfmt.show_exact():
        return numfmt.raw(p)
    if lp is not None and lp == lp and not math.isfinite(lp) and lp < 0:
        return "< 1e-300"
    return numfmt.fmt_p(p, log10_p=log10, refs=refs)


def _pp(p: float, lp: float | None = None, refs=(), name: str = "p") -> str:
    """'p = 0.0123' or 'p < 1e-300 (...)': a bound is never written after '=' (SX150-AUD-018)."""
    t = _pt(p, lp, refs)
    return f"{name} {t}" if t.startswith(("<", ">")) else f"{name} = {t}"


def _nv(v: float) -> str:
    from ..core import numfmt

    return numfmt.raw(v) if numfmt.show_exact() else numfmt.fmt_num(v)


def _from_searches(project: Project, alpha: float) -> list[Example]:
    from ..discovery.engine import results_frame

    out: list[Example] = []
    for run in project.searches:
        df = results_frame(run)
        if df.empty:
            continue
        fam = run.settings
        key = ["log_p", "idx"] if "log_p" in df else ["p", "idx"]      # AUD134-02: log tails order underflowed p
        for _, r in df[df["sig_adj"]].sort_values(key, kind="stable").head(5).iterrows():
            out.append(Example("Significant interaction (after adjustment)", r["formula"],
                               f"{_pp(r['p'], r.get('log_p'), (alpha,))}, {_pp(r['p_adj'], r.get('log_p_adj'), (alpha,), 'adjusted p')}; "
                               f"{r['interaction']}",
                               f"search {run.id} #{int(r['idx'])}"))
        lost = df[df["sig_raw"] & ~df["sig_adj"]].sort_values(key, kind="stable").head(5)
        for _, r in lost.iterrows():
            out.append(Example("Significant before but not after multiple-testing adjustment", r["formula"],
                               f"{_pp(r['p'], r.get('log_p'), (alpha,))} but {_pp(r['p_adj'], r.get('log_p_adj'), (alpha,), 'adjusted p')} "
                               f"({fam.correction}); "
                               f"{len(df[df['in_family']])} tests in the family",
                               f"search {run.id} #{int(r['idx'])}"))
        flagged = df[(df["status"] == "warning")
                     & df["flags"].fillna("").astype(str).map(lambda f: classify(f, "unstable") == "positive")]
        for _, r in flagged.head(3).iterrows():
            out.append(Example("Unstable estimates (screening flags)", r["formula"], r["flags"],
                               f"search {run.id} #{int(r['idx'])}"))
    return out


def _assessment_items(project: Project, r) -> list[dict[str, Any]] | None:
    """The result's structured assessment (B-01), or None when it has none (or it cannot be derived)."""
    try:
        a = project.assessment(r)
    except Exception:       # an unreadable / untypeable record has no structured status: fall back to the messages
        return None
    items = (a or {}).get("items") if isinstance(a, dict) else None
    return items if isinstance(items, list) and items else None


def _item_detail(x: dict[str, Any]) -> str:
    st = x.get("statistic") or {}
    parts = [f"{x.get('check')}: {STATUS_TEXT[x['status']]}"]
    if st.get("name") and st.get("value") is not None:
        parts.append(f"{st['name']} = {_nv(st['value'])}")
    if x.get("p") is not None:
        parts.append(f"{_pp(x['p'])}")
    if x.get("value") is not None and not x.get("p"):
        parts.append(f"value = {_nv(x['value'])}")
    rule = f" (rule: {x['rule']})" if x.get("rule") else ""
    return ", ".join(parts) + rule + "."


def _structured(items: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """(unstable detail, assumption detail) from flagged structured items (native warnings are classified as text)."""
    unstable = assumption = None
    for x in items:
        if x.get("status") not in FLAGGED or x.get("kind") == "native_warning":
            continue
        check = str(x.get("check") or "")
        if x.get("kind") == "assumption" and assumption is None:
            assumption = _item_detail(x)
        elif x.get("kind") == "diagnostic" and unstable is None and check.startswith(STABILITY_CHECKS):
            unstable = _item_detail(x)
    return unstable, assumption


def _from_results(project: Project) -> list[Example]:
    out: list[Example] = []
    glmm: dict[str, Any] = {}
    gee: dict[str, Any] = {}
    for r in project.results:
        items = _assessment_items(project, r)
        unstable, assumption = _structured(items) if items else (None, None)
        for m in r.messages:
            if unstable is None and classify(m, "unstable") == "positive":
                unstable = m
            if assumption is None and classify(m, "assumption") == "positive":
                assumption = m
        if unstable:
            out.append(Example("Unstable estimates", r.title, unstable, f"result {r.id}"))
        if assumption:
            out.append(Example("Assumption problem flagged", r.title, assumption, f"result {r.id}"))
        if r.kind == "likert_sensitivity" and any("DISAGREE" in str(n) for n in r.values.get("notes") or []):
            out.append(Example("Gaussian and ordinal approaches disagree", r.title,
                               "Direction or significance of a term depends on treating the outcome as numeric vs "
                               "ordinal.", f"result {r.id}"))
        if r.kind == "mixed_model":
            spec = r.inputs.get("spec") or {}
            key = (spec.get("outcome"), tuple(spec.get("predictors") or []))
            if spec.get("estimator") == "gee" and spec.get("family") == "binomial":
                gee[key] = r
            elif spec.get("family") == "binomial":
                glmm[key] = r
    from .reporting import fmt_number

    for key in glmm.keys() & gee.keys():
        a, b = _first_or(glmm[key]), _first_or(gee[key])
        if a and b and a[0] == b[0]:
            out.append(Example("GLMM vs GEE interpretation", f"{glmm[key].title} vs {gee[key].title}",
                               f"{a[0]}: conditional OR {fmt_number(a[1])} (subject-specific) vs population-average "
                               f"OR {fmt_number(b[1])}. Different estimands: the GLMM odds ratio is usually further "
                               "from 1.",
                               f"results {glmm[key].id}, {gee[key].id}"))
    return out


def _first_or(result) -> tuple[str, float] | None:
    for t in result.tables:
        if "odds_ratio" in t.columns and "term" in t.columns:
            ti, oi = t.columns.index("term"), t.columns.index("odds_ratio")
            for row in t.rows:
                if row[ti] != "(Intercept)" and row[oi] is not None:
                    return str(row[ti]), float(row[oi])
    return None
