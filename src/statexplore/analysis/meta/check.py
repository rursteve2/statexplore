"""The Check step: from the project's rows and a Synthesis to included studies, exclusions, findings and eligibility.

Nothing is dropped silently: every imported row gets a state and a reason. Blocking findings stop the run before R
starts. The dataset is never changed.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from ...core import cell_decimals
from . import effects as FX
from .model import (BINARY_ROLES, CONTINUOUS_ROLES, ID_ROLES, LOO_CONFIRM, MAX_FIT, MAX_ROWS, UNCERTAINTY, Synthesis)
from .refusals import MetaRefused, lookup

INCLUDED, EXCLUDED, HELD, NO_CONTRIBUTION = "included", "excluded", "held", "not contributing"
MAX_COUNT = 2.0 ** 53
DIGITS_FROM = {"data": "the data", "stated": "stated by the user", "confirmed": "the data, confirmed by the user",
               "assumed": "assumed; the interval is centered, so they do not matter"}
ARM_ROLES = {"arm_t": "intervention", "arm_c": "comparison"}


@dataclass
class Issue:
    rid: str
    level: str                                    # block | note
    detail: str = ""
    rows: tuple[int, ...] = ()
    key: str = ""                                 # the shared arm id; not stored, because it is an identifier

    def text(self) -> str:
        d = lookup(self.rid)
        return d.reason + (f": {self.detail}" if self.detail else "") + f". {d.alternative[0].upper()}{d.alternative[1:]}."

    def to_dict(self) -> dict[str, Any]:
        d = lookup(self.rid)
        return {"id": self.rid, "level": self.level, "reason": d.reason, "detail": self.detail,
                "alternative": d.alternative, "rows": list(self.rows)}


@dataclass
class Row:
    row: int                                      # 1-based row number of the imported data
    label: str
    ids: dict[str, str] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)     # role -> number as entered (None = missing)
    cells: dict[str, float] = field(default_factory=dict) # arms after direction; empty for published effects
    state: str = INCLUDED
    reason: str = ""
    reason_id: str = ""
    yi: float | None = None                       # analysis scale
    vi: float | None = None
    corrected: bool = False
    off_center: float | None = None               # entered interval: distance of the estimate from its middle
    se_range: tuple[float, float | None] | None = None    # entered interval: SE values that its rounding allows
    digits: dict[str, int] = field(default_factory=dict)  # decimals of the entered interval
    digits_from: str = ""                         # DIGITS_FROM: who says so
    moderator: Any = None                         # subgroup text or number; None = missing

    @property
    def se(self) -> float | None:
        return math.sqrt(self.vi) if self.vi is not None and self.vi >= 0 else None

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in ("row", "label", "ids", "raw", "cells", "state", "reason", "reason_id", "yi",
                                             "vi", "corrected", "off_center", "se_range", "digits", "digits_from", "moderator")}


@dataclass
class ModeratorPlan:
    kind: str = "none"                            # none | subgroup | continuous
    rows: tuple[int, ...] = ()
    left_out: tuple[int, ...] = ()
    groups: tuple[str, ...] = ()                  # reference first
    group_k: dict[str, int] = field(default_factory=dict)
    needed: int = 0
    test: bool = False                            # joint test / regression allowed
    withheld: list[Issue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "rows": list(self.rows), "left_out": list(self.left_out), "groups": list(self.groups),
                "group_k": dict(self.group_k), "needed": self.needed, "test": self.test,
                "withheld": [i.to_dict() for i in self.withheld]}


@dataclass
class Check:
    synthesis: Synthesis
    rows: list[Row]
    issues: list[Issue]
    counts: dict[str, int]
    moderator: ModeratorPlan
    egger_withheld: list[Issue]

    @property
    def included(self) -> list[Row]:
        return [r for r in self.rows if r.state == INCLUDED]

    @property
    def k(self) -> int:
        return len(self.included)

    def blockers(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "block"]

    @property
    def blocked(self) -> bool:
        return bool(self.blockers())

    def input_digest(self) -> str:
        """Digest of exactly what enters the calculation: rows, effects, variances, cells, moderator values."""
        data = [[r.row, r.label, repr(r.yi), repr(r.vi), sorted((k, repr(v)) for k, v in r.cells.items()), r.corrected,
                 repr(r.moderator)] for r in self.included]
        return hashlib.sha256(json.dumps(data, ensure_ascii=False).encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {"rows": [r.to_dict() for r in self.rows], "issues": [i.to_dict() for i in self.issues],
                "counts": dict(self.counts), "moderator": self.moderator.to_dict(),
                "egger_withheld": [i.to_dict() for i in self.egger_withheld], "input_digest": self.input_digest()}


# ---- reading cells ---------------------------------------------------------------------------------------------------

def _text(x: Any) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)) or str(x) in ("NaT", "<NA>", "nan"):
        return ""
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15:
        return str(int(x))
    return re.sub(r"\s+", " ", str(x)).strip()


def _number(x: Any) -> float | None:
    """The entered number; None when empty; NaN for text that is not a number."""
    if _text(x) == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def _norm(s: str) -> str:
    return s.casefold()


def arm_key(text: str) -> str:
    """The comparison form of an arm id: capital letters, spaces, invisible characters, kinds of hyphens and the way an accent is stored
    do not matter."""
    t = "".join(c for c in unicodedata.normalize("NFKC", _text(text)) if unicodedata.category(c) != "Cf")
    return unicodedata.normalize("NFKC", _norm(_text(re.sub("[\u2010-\u2015\u2212]", "-", t))))


def _arm_text(ds: Any, column: str, x: Any) -> str:
    """The label of a coded arm: code 1 can be another group in each column."""
    label = ds.var(column).value_labels.get(x) if _text(x) else None
    return _text(label) or _text(x)


def classify_design(text: str, syn: Synthesis) -> str | None:
    if text in syn.design_classes:
        return syn.design_classes[text]
    t = re.sub(r"[^a-z]+", " ", text.casefold())
    adjusted = bool(re.search(r"\badjusted\b", t)) and not re.search(r"\b(not|never|without|un|non)\b.*\badjust|unadjust", t)
    if re.search(r"\b(paired|crossover|cross over|matched)\b", t):
        return "adjusted" if adjusted else "paired"
    if "cluster" in t:
        return "adjusted" if adjusted else "cluster_unadjusted"
    if re.search(r"\b(parallel|independent|individual|individually|rct)\b", t):
        return "independent"
    return None


def _numeric_roles(syn: Synthesis) -> tuple[str, ...]:
    return tuple(r for r in syn.required_roles() if r != "study")


def _read(ds: Any, syn: Synthesis) -> list[Row]:
    missing = [r for r in syn.required_roles() if not syn.columns.get(r)]
    if syn.moderator_type != "none" and not syn.columns.get("moderator"):
        missing.append("moderator")
    if missing:
        raise MetaRefused("meta.map.missing", ", ".join(missing), roles=missing)
    roles = {r: c for r, c in syn.columns.items() if c and (r in ID_ROLES or r in _numeric_roles(syn))}
    unknown = sorted({c for c in roles.values() if c not in ds.variables})
    if unknown:
        raise MetaRefused("meta.map.unknown", ", ".join(unknown), columns=unknown)
    frame = ds.analysis_frame(list(dict.fromkeys(roles.values())), filtered=False)
    kept = list(ds.row_mask("all")) if ds.filters else [True] * len(frame)
    cols = {r: list(frame[c]) for r, c in roles.items()}
    ci = {k: roles[k] for k in ("yi", "ci_low", "ci_high")} if "ci_low" in cols else {}
    written = {k: cell_decimals.of(ds, c) for k, c in ci.items()}
    as_text = cell_decimals.text_is_as_written(ds)
    place = {ix: p for p, ix in enumerate(ds.raw.index)} if any(written.values()) else {}
    out = []
    for i, idx in enumerate(frame.index):
        ids = {r: _arm_text(ds, roles[r], cols[r][i]) if r in ARM_ROLES else _text(cols[r][i])
               for r in roles if r in ID_ROLES and r != "moderator"}
        out.append(Row(row=int(idx) + 1, label=ids.get("study") or f"Row {int(idx) + 1}", ids=ids,
                       raw={r: _number(cols[r][i]) for r in _numeric_roles(syn)},
                       moderator=cols["moderator"][i] if "moderator" in cols else None))
        if not kept[i]:
            _drop(out[-1], EXCLUDED, "meta.row.filtered")
        if ci:
            _digits(out[-1], syn, {k: cols[k][i] for k in ci}, {k: w[place[idx]] for k, w in written.items() if w}, as_text)
    return out


def _digits(r: Row, syn: Synthesis, cells: dict[str, Any], written: dict[str, int | None], as_text: bool) -> None:
    """Decimals of the three entries and where they are known from: the text of the file (`written`, or the cell itself when it is the
    text of the file). For any other number the last zeros may be missing: the shown decimals are the fewest possible ("assumed").
    A number stated by the user can only add zeros; decimals that are visible stay."""
    n, known = {}, True
    for k, x in cells.items():
        v, w = _number(x), written.get(k)
        if v is None or not math.isfinite(v):
            n[k] = 0
        elif w is not None and w >= 0:
            n[k] = w
        elif isinstance(x, str) and w is None and as_text:
            n[k] = FX.decimals(x)
        else:
            n[k], known = FX.decimals(v), False
    r.digits_from = "data" if known else "assumed"
    if syn.ci_decimals is not None:
        n, r.digits_from = {k: max(d, syn.ci_decimals) for k, d in n.items()}, "stated"
    elif syn.ci_decimals_confirmed:
        r.digits_from = "confirmed"
    r.digits = n


def _interval(r: Row, syn: Synthesis, ratio: bool) -> FX.Converted:
    """Each entry has its own rounding. The interval is refused when even the shown decimals do not explain that it is off center. When
    zeros could be missing (decimals not known, or different within the row) and that decides, the user is asked."""
    roles = ("yi", "ci_low", "ci_high")
    v, d = [r.raw[k] for k in roles], [r.digits[k] for k in roles]
    conv = FX.from_interval(*v, syn.ci_level, ratio, tuple(d))
    if r.digits_from == "assumed" or (r.digits_from == "data" and len(set(d)) > 1):
        try:
            FX.from_interval(*v, syn.ci_level, ratio, (cell_decimals.MAX_DECIMALS if r.digits_from == "assumed" else max(d),) * 3)
        except MetaRefused:
            seen = str(d[0]) if len(set(d)) == 1 else f"{min(d)} to {max(d)}"
            raise MetaRefused("meta.row.ci_precision", f"{seen} {'decimal' if seen == '1' else 'decimals'} "
                              + ("visible in the entered numbers" if r.digits_from == "assumed" else "written in one row"),
                              off_center=conv.off_center) from None
    return conv


# ---- one row ---------------------------------------------------------------------------------------------------------

def _cells(r: Row, syn: Synthesis) -> dict[str, float]:
    v = dict(r.raw)
    if syn.kind == "binary" and syn.totals_are_nonevents:
        v["total_t"], v["total_c"] = v["event_t"] + v["total_t"], v["event_c"] + v["total_c"]
    if syn.swap_arms:
        v = {k: v[k[:-1] + ("c" if k.endswith("t") else "t")] for k in v}
    return v


def _row_effect(r: Row, syn: Synthesis) -> None:
    """Fill cells, yi, vi or raise the row's refusal."""
    gaps = [k for k, v in r.raw.items() if v is None]
    if gaps:
        raise MetaRefused("meta.row.missing", ", ".join(gaps))
    odd = [k for k, v in r.raw.items() if not math.isfinite(v)]
    if odd:
        raise MetaRefused("meta.row.not_finite", ", ".join(odd))
    v = r.raw
    if syn.kind == "binary":
        counts = [v[k] for k in BINARY_ROLES]
        if any(x < 0 or x != math.floor(x) or x > MAX_COUNT for x in counts):
            raise MetaRefused("meta.row.count")
        r.cells = _cells(r, syn)
        c = r.cells
        if min(c["total_t"], c["total_c"]) <= 0:
            raise MetaRefused("meta.row.denominator")
        if c["event_t"] > c["total_t"] or c["event_c"] > c["total_c"]:
            raise MetaRefused("meta.row.count", "more participants with the event than participants")
        r.yi, r.vi = FX.binary(syn.measure, *(c[k] for k in BINARY_ROLES))
    elif syn.kind == "continuous":
        if min(v["sd_t"], v["sd_c"]) < 0:
            raise MetaRefused("meta.row.sd")
        n = (v["n_t"], v["n_c"])
        if any(x != math.floor(x) or x < 0 or x > MAX_COUNT for x in n):
            raise MetaRefused("meta.row.count")
        if min(n) < 2:
            raise MetaRefused("meta.row.arm_size")
        r.cells = _cells(r, syn)
        if max(v["sd_t"], v["sd_c"]) == 0:
            raise MetaRefused("meta.row.sd_zero" if syn.measure == "SMD" else "meta.row.se", "both SDs are zero")
        r.yi, r.vi = FX.continuous(syn.measure, *(r.cells[k] for k in CONTINUOUS_ROLES))
    else:
        ratio = syn.scale == "ratio"
        if ratio and v["yi"] <= 0:
            raise MetaRefused("meta.row.ratio")
        y = math.log(v["yi"]) if ratio else v["yi"]
        if syn.uncertainty == "ci":
            conv = _interval(r, syn, ratio)
            r.off_center, r.se_range, se = conv.off_center, conv.se_range, conv.se
            var = se * se
        else:
            u = v[UNCERTAINTY[syn.uncertainty][0]]
            if u <= 0:
                raise MetaRefused("meta.row.se")
            var = u * u if syn.uncertainty == "se" else u
        r.yi, r.vi = (-y if syn.swap_arms else y), var
        if r.vi <= 0:                                   # squaring underflowed
            raise MetaRefused("meta.row.overflow")
    if any(x is not None and not math.isfinite(x) for x in (r.yi, r.vi)):
        raise MetaRefused("meta.row.overflow")
    if r.vi is not None and r.vi != 0 and not 1e-300 < r.vi < 1e300:
        raise MetaRefused("meta.row.overflow")


def _drop(r: Row, state: str, rid: str, reason: str = "") -> None:
    r.state, r.reason_id, r.reason = state, rid, reason or lookup(rid).reason


def _sparse(r: Row, syn: Synthesis) -> str | None:
    """Zero-cell rules of one binary row; returns the id of a finding that still needs the user's choice."""
    a, n1, c, n2 = (r.cells[k] for k in BINARY_ROLES)
    none, every = a == 0 and c == 0, a == n1 and c == n2
    relative = syn.measure in ("RR", "OR")
    if relative and none:
        _drop(r, NO_CONTRIBUTION, "meta.sparse.double_zero")
        return None
    if every and (syn.measure == "OR" or syn.model == "mh"):
        _drop(r, NO_CONTRIBUTION, "meta.sparse.double_all")
        return None
    if syn.model == "mh":
        return None
    if r.yi is not None and r.vi:
        return None
    if not none and not every and syn.sparse == "add_half":
        r.yi, r.vi = FX.binary(syn.measure, a, n1, c, n2, add=0.5)
        r.corrected = True
        return None
    if r.vi == 0:
        if syn.zero_variance_excluded:
            _drop(r, NO_CONTRIBUTION, "meta.sparse.zero_variance")
            return None
        return "meta.sparse.zero_variance"
    return "meta.sparse.pause"


# ---- the whole table -------------------------------------------------------------------------------------------------

def _groups(rows: list[Row], key: Any) -> dict[str, list[Row]]:
    g: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        k = _norm(key(r))
        if k:
            g[k].append(r)
    return g


def _hold(rows: list[Row], rid: str, issues: list[Issue], detail: str = "", key: str = "") -> None:
    for r in rows:
        if r.state == INCLUDED:
            _drop(r, HELD, rid)
    issues.append(Issue(rid, "block", detail, tuple(r.row for r in rows), key))


def _arms(rows: list[Row], syn: Synthesis, issues: list[Issue]) -> None:
    """One group of participants may enter once. One index of all arm ids over both arm columns finds it in two rows, on either
    side, and on both sides of one row. An id declared as a local label (`local_arms`) is compared inside its row only, for the studies
    named in the statement."""
    side = dict(zip(ARM_ROLES, reversed(ARM_ROLES.values()))) if syn.swap_arms else ARM_ROLES
    used: dict[str, list[tuple[Row, str]]] = defaultdict(list)
    for r in rows:
        for role in ARM_ROLES:
            if k := arm_key(r.ids.get(role, "")):
                used[k].append((r, role))
    local = {x.name: {arm_key(s) for s in x.studies} for x in syn.local_arms}
    for key, places in used.items():
        def detail(ps: list[tuple[Row, str]]) -> str:
            return f"{ps[0][0].ids[ps[0][1]]} in " + ", ".join(
                f"{r.label} (row {r.row}, {side[role]})" for r, role in ps[:6]) + (" and more" if len(ps) > 6 else "")

        by_row: dict[int, list[tuple[Row, str]]] = defaultdict(list)
        for p in places:
            by_row[p[0].row].append(p)
        for ps in by_row.values():
            if len(ps) > 1:
                _hold([ps[0][0]], "meta.dep.same_arm", issues, detail(ps), key)
        if len(by_row) > 1 and not (key in local and {arm_key(r.label) for r, _role in places} <= local[key]):
            one_side = len({role for _r, role in places}) == 1
            _hold([ps[0][0] for ps in by_row.values()], "meta.dep.control" if one_side else "meta.dep.arm", issues,
                  detail(places), key)
    plain: dict[str, list[str]] = defaultdict(list)          # "01", "1" and "1.0" can be one group or three
    for key in used:
        if m := re.fullmatch(r"0*(\d+?)(?:\.0*)?", key):
            plain[m[1]].append(key)
    for keys in plain.values():
        if len(keys) > 1:
            issues.append(Issue("meta.dep.arm_similar", "note", ", ".join(used[k][0][0].ids[used[k][0][1]] for k in keys),
                                tuple(sorted({r.row for k in keys for r, _role in used[k]}))))
    if used and sum(bool(syn.columns.get(role)) for role in ARM_ROLES) == 1:
        issues.append(Issue("meta.dep.arm_one_side", "note"))


def _participant_level(rows: list[Row], syn: Synthesis) -> bool:
    if len(rows) < 20 or syn.kind == "generic":
        return False
    keys = ("total_t", "total_c") if syn.kind == "binary" else ("n_t", "n_c")
    vals = [r.raw[k] for r in rows for k in keys if r.raw[k] is not None]
    return bool(vals) and sum(v <= 1 for v in vals) > len(vals) / 2


def _dependence(rows: list[Row], syn: Synthesis, issues: list[Issue]) -> None:
    def labels(rs: list[Row]) -> str:
        return ", ".join(r.label for r in rs[:5]) + (" and more" if len(rs) > 5 else "")

    for rs in _groups(rows, lambda r: r.ids.get("cohort") or r.label).values():
        if len(rs) > 1:
            _hold(rs, "meta.dep.cohort", issues, labels(rs))
    _arms(rows, syn, issues)
    if not syn.reports_independent.strip():
        for rs in _groups(rows, lambda r: r.ids.get("report", "")).values():
            if len(rs) > 1 and all(r.ids.get("cohort") for r in rs):      # different cohorts are recorded: linked, not held
                issues.append(Issue("meta.dep.report_linked", "note", labels(rs), tuple(r.row for r in rs)))
            elif len(rs) > 1:
                _hold(rs, "meta.dep.report", issues, labels(rs))
    for text, rs in _groups(rows, lambda r: r.ids.get("design", "")).items():
        cls = classify_design(rs[0].ids["design"], syn)
        if cls is None:
            _hold(rs, "meta.dep.design", issues, rs[0].ids["design"])
        elif cls == "paired":
            _hold(rs, "meta.dep.paired", issues, labels(rs))
        elif cls == "cluster_unadjusted" or (cls == "adjusted" and syn.kind != "generic"):
            _hold(rs, "meta.dep.cluster", issues, labels(rs))
        elif cls == "adjusted":
            issues.append(Issue("meta.dep.adjusted", "note", labels(rs), tuple(r.row for r in rs)))
    for role, rid, ok in (("outcome", "meta.cmp.outcome", ""), ("time", "meta.cmp.time", syn.time_reason),
                          ("adjustment", "meta.cmp.adjustment", syn.adjustment_reason)):
        if role not in syn.columns or ok.strip():
            continue
        g: dict[str, list[Row]] = defaultdict(list)
        for r in rows:
            g[_norm(r.ids.get(role, ""))].append(r)
        if len(g) > 1:
            shown = ", ".join(sorted({r.ids.get(role) or "(empty)" for r in rows})[:5])
            _hold(rows, rid, issues, shown)


def _moderator(rows: list[Row], syn: Synthesis) -> ModeratorPlan:
    if syn.moderator_type == "none":
        return ModeratorPlan()
    cont = syn.moderator_type == "continuous"
    for r in rows:
        x = _number(r.moderator) if cont else _text(r.moderator)
        r.moderator = None if x in (None, "") or (cont and not math.isfinite(x)) else x
    use = [r for r in rows if r.moderator is not None]
    p = ModeratorPlan(syn.moderator_type, tuple(r.row for r in use), tuple(r.row for r in rows if r.moderator is None))
    if cont:
        coefs = 1
        if len({r.moderator for r in use}) < 2:
            p.withheld.append(Issue("meta.mod.one_level", "block"))
    else:
        for r in use:
            p.group_k[r.moderator] = p.group_k.get(r.moderator, 0) + 1
        names = sorted(p.group_k, key=lambda s: (_norm(s), s))
        ref = syn.moderator_reference if syn.moderator_reference in p.group_k else (names[0] if names else "")
        p.groups = tuple([ref] + [n for n in names if n != ref]) if names else ()
        coefs = len(p.groups) - 1
        if coefs < 1:
            p.withheld.append(Issue("meta.mod.one_level", "block"))
        small = [g for g in p.groups if p.group_k[g] < 2]
        if small:
            p.withheld.append(Issue("meta.mod.subgroup", "block", ", ".join(small)))
    p.needed = 10 * max(coefs, 1)
    if len(use) < p.needed:
        p.withheld.append(Issue("meta.mod.few", "block", f"{len(use)} of {p.needed} needed studies"))
    if syn.model == "mh":
        p.withheld.append(Issue("meta.mod.mh", "block"))
    elif syn.model == "common":
        p.withheld.append(Issue("meta.mod.common", "block"))
    p.test = not p.withheld
    return p


def egger_rules(rows: list[Row], syn: Synthesis) -> list[Issue]:
    out = []
    if not (syn.measure == "MD" or (syn.kind == "generic" and syn.scale == "difference" and syn.generic_mean_difference)):
        out.append(Issue("meta.egger.measure", "block"))
    if len(rows) < 10:
        out.append(Issue("meta.egger.few", "block", f"{len(rows)} studies"))
    v = [r.vi for r in rows if r.vi]
    if v and max(v) / min(v) - 1 < 1e-8:
        out.append(Issue("meta.egger.precision", "block"))
    return out


def run(ds: Any, syn: Synthesis) -> Check:
    """Check the table. Raises MetaRefused only for an invalid definition or mapping; findings in the data are issues."""
    syn.validate()
    rows = _read(ds, syn)
    issues: list[Issue] = []
    n_rows = len(getattr(ds, "raw", rows))
    filtered = tuple(r.row for r in rows if r.state == EXCLUDED)
    if len(rows) - len(filtered) > MAX_ROWS:
        raise MetaRefused("meta.fit.import_limit", f"{len(rows) - len(filtered)} rows")
    if getattr(ds, "holdout", None):
        issues.append(Issue("meta.map.holdout", "block"))
    if filtered:
        issues.append(Issue("meta.row.filtered", "note", f"{len(filtered)} rows", filtered))
    if not syn.direction_confirmed:
        issues.append(Issue("meta.map.direction", "block"))
    if not syn.rows_are_studies and _participant_level(rows, syn):
        issues.append(Issue("meta.map.participants", "block"))
    if syn.kind == "generic" and syn.scale == "ratio":
        x = next((r for r in rows if r.state == INCLUDED and (r.raw["yi"] or 0) > 0 and math.isfinite(r.raw["yi"])), None)
        if x is not None:
            issues.append(Issue("meta.map.log_once", "note", f"{x.label}: {x.raw['yi']:.4g} becomes "
                                f"{math.log(x.raw['yi']):.4g}", (x.row,)))
    decided = {d.row: d for d in syn.decisions}
    label = {r.row: r.label for r in rows}
    for row, said in [(d.row, d.label) for d in syn.decisions] + [
            x for s in syn.exclusion_sets for x in zip(s.rows, s.labels or ("",) * len(s.rows))]:
        if row not in label or (said and _norm(said) != _norm(label[row])):
            issues.append(Issue("meta.decision.unknown", "block", f"row {row}" + (f" ({said})" if said else "") + (
                f" is now {label[row]}" if row in label else " does not exist"), (row,) if row in label else ()))
    if syn.model == "mh" and syn.sensitivities:
        issues.append(Issue("meta.mh.no_comparison", "note", ", ".join(syn.sensitivities)))
    for r in rows:
        if r.row in decided and r.state == INCLUDED:
            d = decided[r.row]
            r.state, r.reason_id, r.reason = EXCLUDED, "user", d.reason + (" (decided after seeing results)" if d.post_hoc
                                                                         else "")
    if syn.kind == "generic" and syn.uncertainty == "ci" and not syn.ci_normal_confirmed:
        issues.append(Issue("meta.row.ci_unconfirmed", "block"))
    found: dict[tuple[str, str], list[Row]] = {}
    for r in rows:
        try:
            _row_effect(r, syn)
        except MetaRefused as e:
            r.yi = r.vi = None
            if r.state == INCLUDED:
                _drop(r, HELD, e.rid, e.text().split(" [")[0])
                found.setdefault((e.rid, e.detail), []).append(r)
        except (OverflowError, ZeroDivisionError):
            r.yi = r.vi = None
            if r.state == INCLUDED:
                _drop(r, HELD, "meta.row.overflow")
                found.setdefault(("meta.row.overflow", ""), []).append(r)
    issues += [Issue(rid, "block", detail, tuple(x.row for x in rs)) for (rid, detail), rs in found.items()]
    active = [r for r in rows if r.state in (INCLUDED, HELD)]
    _dependence(active, syn, issues)
    if syn.kind == "binary":
        pend: dict[str, list[Row]] = {}
        for r in rows:
            if r.state == INCLUDED:
                rid = _sparse(r, syn)
                if rid:
                    pend.setdefault(rid, []).append(r)
                elif r.state == NO_CONTRIBUTION:
                    issues.append(Issue(r.reason_id, "note", r.label, (r.row,)))
        for rid, rs in pend.items():
            _hold(rs, rid, issues, ", ".join(x.label for x in rs[:5]))
    inc = [r for r in rows if r.state == INCLUDED]
    if not inc and not any(i.level == "block" for i in issues):
        issues.append(Issue("meta.fit.no_study", "block"))
    if len(inc) == 1 and not any(i.level == "block" for i in issues):
        issues.append(Issue("meta.fit.one_study", "note"))
    if len(inc) > MAX_FIT:
        issues.append(Issue("meta.fit.too_many", "block", f"{len(inc)} studies"))
    elif syn.leave_one_out and len(inc) > LOO_CONFIRM and not syn.leave_one_out_confirmed:
        issues.append(Issue("meta.fit.loo_confirm", "block", f"{len(inc)} studies"))
    if syn.model == "mh" and len(inc) > 1 and not FX.mh_estimable(
            syn.measure, [tuple(r.cells[k] for k in BINARY_ROLES) for r in inc]):
        issues.append(Issue("meta.mh.not_estimable", "block"))
    plan = _moderator(inc, syn)
    if len({_norm(g) for g in plan.groups}) < len(plan.groups):
        issues.append(Issue("meta.mod.similar", "note", ", ".join(plan.groups[:6])))
    if plan.left_out:
        issues.append(Issue("meta.mod.missing", "note", f"{len(plan.left_out)} studies", plan.left_out))
    reports = {_norm(r.ids["report"]) for r in rows if r.ids.get("report")}
    counts = {"imported_rows": n_rows, "rows_after_filters": len(rows) - len(filtered), "reports": len(reports) or len(rows),
              "cohorts": len(_groups(rows, lambda r: r.ids.get("cohort") or r.label)),
              EXCLUDED: sum(r.state == EXCLUDED for r in rows), HELD: sum(r.state == HELD for r in rows),
              NO_CONTRIBUTION: sum(r.state == NO_CONTRIBUTION for r in rows), "k": len(inc)}
    return Check(syn, rows, issues, counts, plan, egger_rules(inc, syn))
