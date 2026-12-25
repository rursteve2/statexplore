"""v171/pre (AUD170-001): item coverage of a full-information (FIML) model and what it means for identification.

A complete-row count says nothing about an item: a model can be estimated without one complete row (every pair of
items observed somewhere), and it can lose a parameter although hundreds of rows are complete elsewhere. Per group g
the FIML likelihood depends on the model only through the means of the items observed in g and the covariances of the
item pairs observed TOGETHER in g. A free parameter is therefore informed by the data exactly when it is determined by
those moments (of all groups, through the equality constraints): the null space of their Jacobian is the null space of
the expected information. `identification` takes that rank at a generic point (deterministic pseudo-random values, the
model's own fixed values), once with every moment and once with the observed ones, and names the parameters that lose
their identification through the absence. A model that is not identified even with complete data is not judged here
(the engine's admissibility check reports it).

`parameter_table` states lavaan::sem()'s defaults (scaling, automatic variances / covariances, fixed.x, latent means,
group.equal / group.partial) for the supported syntax; tests/test_v171_pre_fits.py compares it with lavaan's own table.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

import numpy as np

from .model import SemModel, partial_param

RANK_TOL = 1e-9             # singular values relative to the largest, columns scaled to unit length
_CATEGORY = {"=~": "loadings", "~": "regressions"}


@dataclass
class Row:
    op: str
    lhs: str
    rhs: str
    group: int               # 0-based
    free: bool
    value: float = 0.0       # fixed value
    label: str = ""          # equal labels = one parameter

    def text(self) -> str:
        return f"{self.lhs} ~ 1" if self.op == "~1" else f"{self.lhs} {self.op} {self.rhs}"


def _key(op: str, a: str, b: str) -> tuple[str, str, str]:
    return (op, *sorted((a, b))) if op == "~~" else (op, a, b)


def parameter_table(m: SemModel, n_groups: int) -> list[Row]:
    o = m.options
    lat, obs, exo = m.latents(), m.observed(), set(m.exogenous_observed())
    ind = {p.rhs for p in m.params if p.op == "=~"}
    outcomes = {p.lhs for p in m.params if p.op == "~"}
    predictors = {p.rhs for p in m.params if p.op == "~"}
    items: dict[str, list[str]] = {}
    for p in m.params:
        if p.op == "=~":
            items.setdefault(p.lhs, []).append(p.rhs)
    user = {p.key(): p for p in m.params}
    keys = [p.key() for p in m.params]

    def auto(*k: str) -> None:
        if _key(*k) not in keys:
            keys.append(_key(*k))

    for v in obs + lat:
        auto("~~", v, v)
        auto("~1", v, "")
    for a, b in combinations([f for f in lat if f not in ind and f not in outcomes], 2):
        auto("~~", a, b)
    for a, b in combinations([v for v in lat + obs if v in outcomes and v not in ind and v not in predictors], 2):
        auto("~~", a, b)
    for a, b in combinations([v for v in obs if v in exo], 2):
        auto("~~", a, b)
    equal = set(o.group_equal)
    partial = {partial_param(t, m).key() for t in o.group_partial}
    out: list[Row] = []
    for g in range(n_groups):
        pick = lambda t: None if t is None else t[g] if len(t) > 1 else t[0]  # noqa: E731,B023
        for op, a, b in keys:
            p = user.get((op, a, b))
            is_lat = a in lat and (not b or b in lat)
            value: float | None = None                     # None = free
            if op == "=~":
                if b == items[a][0] and not o.std_lv:
                    value = 1.0
            elif op == "~~" and a == b and a in lat:
                if o.std_lv and not (g > 0 and "loadings" in equal and "lv.variances" not in equal):
                    value = 1.0
            elif op == "~~" and a == b and a in ind and any(its == [a] for its in items.values()):
                value = 0.0                                # single indicator: no residual variance
            elif op == "~1" and a in lat:
                if not (g > 0 and "intercepts" in equal and "means" not in equal):
                    value = 0.0
            if op in ("~~", "~1") and a in exo and (not b or b in exo):
                value = {"~1": 0.3, "~~": 1.0 if a == b else 0.2}[op]      # fixed.x: a sample constant
            label = ""
            if p is not None:
                if p.value is not None:
                    value = pick(p.value)
                label = pick(p.label) or ""
            if value is None and not label and g > 0:
                cat = _CATEGORY.get(op) or (("means" if is_lat else "intercepts") if op == "~1" else
                                            (("lv." if is_lat else "residual.") + "variances" if a == b else
                                             ("lv." if is_lat else "residual.") + "covariances"))
                cat = "residuals" if cat == "residual.variances" else cat
                if cat in equal and (op, a, b) not in partial:
                    first = out[keys.index((op, a, b))]
                    if first.free:
                        first.label = first.label or f".{keys.index((op, a, b))}"
                        label = first.label
            out.append(Row(op, a, b, g, value is None, value or 0.0, label))
    return out


@dataclass
class _System:
    """Jacobian of all moments (means, covariances per group) at one generic point, with the constraint rows."""
    rows: list[Row]
    index: list[int | None]            # parameter column of each table row
    k: int
    blocks: list[tuple[np.ndarray, np.ndarray]] = field(default_factory=list)      # dmu (p, k), dsigma (p, p, k)
    cons: np.ndarray | None = None


def _system(m: SemModel, table: list[Row], n_groups: int, seed: int) -> _System:
    from .mediation import evaluate

    rng = np.random.default_rng(seed)
    col: dict[str, int] = {}
    index: list[int | None] = []
    for i, r in enumerate(table):
        index.append(col.setdefault(r.label or f"#{i}", len(col)) if r.free else None)
    k = len(col)
    theta = np.zeros(k)
    for r, j in zip(table, index):
        if j is not None and theta[j] == 0.0:
            theta[j] = (rng.uniform(0.6, 1.4) if (r.op == "~~" and r.lhs == r.rhs) or r.op == "=~" else
                        rng.uniform(0.15, 0.45))
    names = m.observed() + m.latents()
    pos = {n: i for i, n in enumerate(names)}
    nv, p = len(names), len(m.observed())
    s = _System(table, index, k)
    for g in range(n_groups):
        A, S, mu0 = np.zeros((nv, nv)), np.zeros((nv, nv)), np.zeros(nv)
        cells = []
        for r, j in zip(table, index):
            if r.group != g:
                continue
            v = theta[j] if j is not None else r.value
            a, b = pos[r.lhs], pos[r.rhs] if r.rhs else None
            if r.op == "~1":
                mu0[a] = v
            elif r.op == "~~":
                S[a, b] = S[b, a] = v
            else:
                a, b = (b, a) if r.op == "=~" else (a, b)          # A[outcome, predictor]
                A[a, b] = v
            if j is not None:
                cells.append((r.op, a, b, j))
        B = np.linalg.inv(np.eye(nv) - A)
        sigma, mean = B @ S @ B.T, B @ mu0
        dmu, dsig = np.zeros((p, k)), np.zeros((p, p, k))
        for op, a, b, j in cells:
            if op == "~1":
                dmu[:, j] += B[:p, a]
            elif op == "~~":
                e = np.outer(B[:p, a], B[:p, b])
                dsig[:, :, j] += e if a == b else e + e.T
            else:
                e = np.outer(B[:p, a], sigma[b, :p])
                dsig[:, :, j] += e + e.T
                dmu[:, j] += B[:p, a] * mean[b]
        s.blocks.append((dmu, dsig))
    if any(c.op == "==" for c in m.constraints):
        labels = {lab: j for lab, j in col.items() if not lab.startswith(("#", "."))}

        def gap(t: np.ndarray, c: Any) -> float:
            vals = {lab: float(t[j]) for lab, j in labels.items()}
            for d in m.defined:
                vals[d.name] = evaluate(d.expr, vals)
            return evaluate(c.lhs, vals) - evaluate(c.rhs, vals)

        eq = [c for c in m.constraints if c.op == "=="]
        J = np.zeros((len(eq), k))
        for i, c in enumerate(eq):
            for j in range(k):
                h = np.zeros(k)
                h[j] = 1e-6
                J[i, j] = (gap(theta + h, c) - gap(theta - h, c)) / 2e-6
        s.cons = J
    return s


def _null(s: _System, item_ok: np.ndarray, pair_ok: np.ndarray) -> tuple[int, set[int]]:
    """(nullity, parameter columns that are not determined) for the moments marked observed.
    item_ok: groups x items; pair_ok: groups x items x items (its diagonal = the item)."""
    p = item_ok.shape[1]
    iu = np.triu_indices(p)
    parts = [s.cons] if s.cons is not None else []
    for g, (dmu, dsig) in enumerate(s.blocks):
        parts += [dmu[item_ok[g]], dsig[iu][pair_ok[g][iu]]]
    J = np.vstack(parts)
    if not s.k:
        return 0, set()
    size = np.sqrt((J ** 2).sum(axis=0))
    J = J / np.where(size > 1e-12, size, 1.0)
    J[:, size <= 1e-12] = 0.0
    _u, sv, vt = np.linalg.svd(np.linalg.qr(J, mode="r"), full_matrices=True)       # k x k: large models stay fast
    rank = int((sv > RANK_TOL * max(float(sv[0]) if len(sv) else 0.0, 1e-300)).sum())
    basis = vt[rank:]
    return s.k - rank, {j for j in range(s.k) if len(basis) and np.sqrt((basis[:, j] ** 2).sum()) > 1e-7}


def identification(m: SemModel, group_labels: list[str], item_ok: np.ndarray, pair_ok: np.ndarray) -> dict[str, Any]:
    """`items`: per absent item (group, variable) the parameters that lose identification through that absence;
    `other`: parameters lost only through several absences together; `pairs`: parameters lost only because pairs are
    never observed together (every item of them observed); `npar` free parameters, `moments` observed moments,
    `df` = moments - npar."""
    G, obs = len(group_labels), m.observed()
    table = parameter_table(m, G)
    p = len(obs)

    def lost(s: _System, base: tuple[int, set[int]], it: np.ndarray, pr: np.ndarray) -> set[int]:
        n, u = _null(s, it, pr)
        return set() if n <= base[0] else (u - base[1]) or u

    full_i, full_p = np.ones((G, p), bool), np.ones((G, p, p), bool)
    absent = [(g, i) for g in range(G) for i in range(p) if not item_ok[g, i]]

    def without(cells: list[tuple[int, int]]) -> tuple[np.ndarray, np.ndarray]:
        it, pr = full_i.copy(), full_p.copy()
        for g, i in cells:
            it[g, i] = False
            pr[g, i, :] = pr[g, :, i] = False
        return it, pr

    # two generic points; a parameter counts as lost only when both agree (no accident of the numbers)
    res = []
    for seed in (1710, 1711):
        s = _system(m, table, G, seed)
        base = _null(s, full_i, full_p)
        single = [lost(s, base, *without([c])) for c in absent]
        all_items = lost(s, base, *without(absent)) if absent else set()
        everything = lost(s, base, item_ok, pair_ok & item_ok[:, :, None] & item_ok[:, None, :])
        res.append((s, base, single, all_items, everything))
    s, base = res[0][0], res[0][1]
    both = lambda f: f(res[0]) & f(res[1])  # noqa: E731
    text: dict[int, list[Row]] = {}
    for r, j in zip(table, s.index):
        if j is not None:
            text.setdefault(j, []).append(r)

    def names(js: set[int], g: int | None = None) -> list[str]:
        out = []
        for j in sorted(js):
            rs = text[j]
            r = next((x for x in rs if x.group == g), rs[0])
            where = (f" ({group_labels[r.group]})" if len(rs) == 1 else " (equal across groups)") if G > 1 else ""
            out.append(r.text() + where)
        return out

    all_items = both(lambda r: r[3])
    items, seen = [], set()
    for n, (g, i) in enumerate(absent):
        js = both(lambda r: r[2][n])  # noqa: B023
        js |= {j for j in all_items if any(x.group == g and obs[i] in (x.lhs, x.rhs) for x in text[j])}
        seen |= js
        items.append({"group": group_labels[g], "variable": obs[i], "parameters": names(js, g)})
    exo = set(m.exogenous_observed())
    moments = 0
    for g in range(G):
        for i in range(p):
            moments += bool(item_ok[g, i]) and obs[i] not in exo
            moments += sum(bool(pair_ok[g, i, j]) and not (obs[i] in exo and obs[j] in exo) for j in range(i, p))
    ncon = int(np.linalg.matrix_rank(s.cons)) if s.cons is not None else 0
    npar = s.k - ncon
    return {"items": items, "other": names(all_items - seen), "pairs": names(both(lambda r: r[4]) - all_items),
            "identified_with_complete_data": base[0] == 0, "npar": npar, "moments": int(moments),
            "df": int(moments) - npar}
