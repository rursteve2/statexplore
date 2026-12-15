"""v1.6.0 workstream V (V01, V04): automated model discovery over structured mixed / longitudinal candidates, the
search record, and the transfer of a selected candidate to the structured builders.

Pinned contract (docs/v1.6.0/WS_AMD_NOTES.md; binding CONTRACTS.md section 9; 06 section V):
- Candidates are StructuredModels (analysis.model_builder) fitted by the structured mixed-model route
  (analysis.mixed_struct.run - the single fit authority; long_struct for the nlme / mmrm engines). Nothing is refitted
  by another engine, simplified or replaced.
- Two rosters. "growth" (Gaussian, long_struct.build): growth forms x random parts x residual covariance structures.
  "guided" (model_builder.guided): outcome families x random-effect structures over one subject factor, with the
  covariates (and time) as fixed main effects. Candidate order is the declared order of the axes (family, form, random,
  residual), deterministic; the search uses no random numbers (seed recorded as none).
- Every candidate uses the same variables, so the listwise complete-case sample is the same; the analysed row ids of
  every fitted candidate are compared (SHA-256 of the sorted ids) before any ranking.
- Ranking only within one likelihood: one engine group (lme4 Gaussian; lme4 Laplace for Poisson / NB2 / binomial;
  ordinal clmm; mmrm; nlme), one approximation, one method, the same rows (and the same BIC n for BIC). ML is the
  default and is required whenever fixed parts differ (v01.amd.reml_fixed); REML only for Gaussian candidates with an
  identical fixed part. Rule: smallest AIC or BIC from the fitted objects; exact ties: lower candidate index.
- Refused candidates (a typed pre-fit refusal of the structured route) and failed fits are counted and listed, never
  dropped or replaced; there is no automatic simplification or term deletion (v01.amd.auto_alter).
- Post-selection limitations are part of every record; causal / confirmatory claims are refused (v04.causal_claim).
- Transfer (V04): the exact selected StructuredModel (canonical identity), the search / roster / data identities and
  the limitations; loaded into the builder only after the user's confirmation, verified to reproduce the identical
  model (else v04.hidden_fallback); a search whose data view changed is stale (v04.stale_fit). The search record and
  its result stay unchanged.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Callable

from ..core.refusals import Refused

SEARCH_SCHEMA = "sx-amd-structured-search/1"
TRANSFER_SCHEMA = "sx-amd-transfer/1"
KIND_SEARCH = "amd_structured_search"
ROSTERS = {"growth": "Longitudinal growth roster (Gaussian): growth forms x random parts x residual covariance",
           "guided": "Structured mixed-model roster: outcome families x random-effect structures"}
GROWTH_RANDOM = {"none": "no random effects (residual covariance only)", "intercept": "random intercept",
                 "linear": "random intercept + linear time slope", "all": "random intercept + every time column"}
GUIDED_RANDOM = {"intercept": "random intercept (1 | subject)",
                 "slopes": "random intercept + slopes, correlated (1 + slopes | subject)",
                 "slopes_uncorr": "random intercept + slopes, uncorrelated (1 + slopes || subject)"}
GUIDED_FAMILIES = ("gaussian", "binomial", "poisson", "nb2", "ordinal")
COUNT_SET = frozenset({"poisson", "nb2"})
RULES = {"AIC": "smallest AIC (-2 logLik + 2 k, from the fitted object)",
         "BIC": "smallest BIC (-2 logLik + log(n) k, from the fitted object; the same n for every candidate)"}
# engine -> engine group: candidates are ranked only within one group (CONTRACTS section 9)
ENGINE_GROUP = {"lmer": "lme4 (Gaussian, exact likelihood)", "glmer": "lme4 (Laplace)", "glmer.nb": "lme4 (Laplace)",
                "clmm": "ordinal::clmm", "GLMMadaptive": "GLMMadaptive (AGHQ)", "mmrm": "mmrm", "gls": "nlme",
                "lme": "nlme", "nlme": "nlme (nonlinear)"}
LIMITATIONS = (
    "Data-driven selection: the selected model was chosen from the roster on these data, so its p values, confidence "
    "intervals and effect sizes are optimistic (post-selection inference); they are not confirmatory.",
    "No causal interpretation: neither the selection nor the fitted associations identify causal effects.",
    "Information criteria compare candidates only within one likelihood (engine, approximation, ML / REML) on the same "
    "rows; a smaller AIC / BIC is not a significance test, and differences below about 2 are not meaningful.",
    "Assess the selected model on independent data or with grouped / time-aware validation that repeats the whole "
    "search inside every training part (Validation: whole selection pipeline).",
    "No term was deleted or simplified automatically; refused and failed candidates are listed with their reasons.",
)
_ALTER_ACTIONS = ("drop_term", "simplify", "remove_nonsignificant", "drop_random", "violate_hierarchy",
                  "auto_refit")
_CLAIMS = ("causal", "confirmatory")


class SearchInputError(ValueError):
    """An incomplete or malformed search specification (shown to the user; not a typed refusal)."""


# ------------------------------------------------------------------------------------------------ specification

@dataclass(frozen=True)
class SearchSpec:
    roster: str
    outcome: str
    subject: str
    time: str | None = None
    units: str = ""
    covariates: tuple = ()
    by: tuple = ()                  # growth: time-varying effects (variable x every time column)
    families: tuple = ("gaussian",)
    forms: tuple = ("linear",)      # growth forms (long_struct.FORMS: linear | quadratic | piecewise)
    knots: tuple = ()               # piecewise knots
    origin: float | None = None     # time origin (None: long_struct's rule)
    random: tuple = ("intercept",)
    correlated: bool = True         # growth: correlated random intercept and slopes
    residuals: tuple = (None,)      # growth: None = independent residuals, else long_struct.STRUCTURES key
    slopes: tuple = ()              # guided: random-slope variables of the "slopes" structures
    method: str = "ML"
    rule: str = "AIC"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("covariates", "by", "families", "forms", "knots", "random", "residuals", "slopes"):
            d[k] = list(d[k])
        d["schema"] = SEARCH_SCHEMA
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SearchSpec":
        known = set(cls.__dataclass_fields__)
        kw = {k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items() if k in known}
        return cls(**kw)


def _canon(x: Any) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str)


def digest(x: Any) -> str:
    return hashlib.sha256(_canon(x).encode("utf-8")).hexdigest()


def model_identity(m: Any) -> dict[str, Any]:
    """Canonical identity of a StructuredModel: terms and random blocks as sets (order-free), every other field as
    stored. Two models with the same identity are the same statistical model and the same fit request."""
    d = m.to_dict()
    from ..analysis import model_builder as MB

    d["fixed"] = sorted(MB.term_id(t) for t in m.fixed)
    d["random"] = sorted(b.bid() for b in m.random)
    d["crossed"] = sorted(sorted(p) for p in m.crossed)
    d["link"] = m.link_
    return d


def model_digest(m: Any) -> str:
    return digest(model_identity(m))


def check_spec(ds: Any, s: SearchSpec) -> None:
    """Input checks of a search specification (SearchInputError) and its typed refusals (before any roster)."""
    if s.roster not in ROSTERS:
        raise SearchInputError(f"roster must be one of {', '.join(ROSTERS)}")
    for v in [s.outcome, s.subject] + ([s.time] if s.time else []) + list(s.covariates) + list(s.by) + list(s.slopes):
        if v not in ds.variables:
            raise SearchInputError(f"unknown variable {v!r}")
    if s.rule not in RULES:
        raise SearchInputError(f"rule must be one of {', '.join(RULES)}")
    if s.method not in ("ML", "REML"):
        raise SearchInputError("method must be ML or REML")
    if not s.families or not s.random:
        raise SearchInputError("declare at least one family and one random-effect structure")
    if len(set(s.families)) != len(s.families) or len(set(s.random)) != len(s.random) or \
            len(set(s.forms)) != len(s.forms) or len(set(s.residuals)) != len(s.residuals):
        raise SearchInputError("a roster axis lists the same value twice")
    fams = set(s.families)
    if len(fams) > 1 and fams != COUNT_SET:
        raise Refused("v01.amd.incompatible_likelihood",
                      f"families {', '.join(s.families)}: only Poisson and NB2 counts share one search (same "
                      "response, Laplace approximation, lme4)")
    if s.method == "REML" and fams != {"gaussian"}:
        raise Refused("v01.amd.reml_fixed", "REML is defined for Gaussian models only; GLMM candidates are ML")
    if s.roster == "growth":
        if not s.time:
            raise SearchInputError("the growth roster needs a declared numeric time variable")
        if fams != {"gaussian"}:
            raise SearchInputError("the growth roster is Gaussian (residual covariance structures); use the guided "
                                   "roster for GLMM families")
        bad = [r for r in s.random if r not in GROWTH_RANDOM]
        if bad:
            raise SearchInputError(f"unknown growth random part {bad}")
        from ..analysis import long_struct as LS

        bad = [f for f in s.forms if f not in ("linear", "quadratic", "piecewise")]
        if bad or not s.forms:
            raise SearchInputError("growth forms: linear, quadratic, piecewise")
        if "piecewise" in s.forms and not s.knots:
            raise SearchInputError("a piecewise growth form needs at least one knot")
        bad = [r for r in s.residuals if r is not None and r not in LS.STRUCTURES]
        if bad:
            raise SearchInputError(f"unknown residual structure {bad}")
    else:
        bad = [f for f in s.families if f not in GUIDED_FAMILIES]
        if bad:
            raise SearchInputError(f"guided roster families: {', '.join(GUIDED_FAMILIES)}")
        bad = [r for r in s.random if r not in GUIDED_RANDOM]
        if bad:
            raise SearchInputError(f"unknown random structure {bad}")
        if any(r != "intercept" for r in s.random) and not s.slopes:
            raise SearchInputError("random-slope structures need declared slope variables")
        fixed = set(s.covariates) | ({s.time} if s.time else set())
        if set(s.slopes) - fixed:
            raise SearchInputError("random slopes must be fixed predictors of the roster (covariates or time)")
        if s.residuals not in ((None,), ()):
            raise SearchInputError("residual covariance structures belong to the growth roster")


# ------------------------------------------------------------------------------------------------ roster

@dataclass
class Candidate:
    idx: int
    axes: dict[str, Any]
    model: Any = None                                 # StructuredModel (None when refused before fitting)
    refusal: dict[str, Any] | None = None             # typed pre-fit refusal of the structured route

    @property
    def label(self) -> str:
        a = self.axes
        bits = [a["family"]]
        if a.get("form"):
            bits.append(f"{a['form']} growth")
        bits.append((GROWTH_RANDOM if "form" in a else GUIDED_RANDOM).get(a["random"], a["random"]))
        if "form" in a:
            bits.append(f"residual {a['residual'] or 'independent'}")
        return "; ".join(bits)


def _growth_model(ds: Any, s: SearchSpec, form: str, rnd: str, res: str | None) -> Any:
    from ..analysis import long_struct as LS

    eng_resid = bool(res)
    inference = "z" if (eng_resid and rnd != "none") or res == "hetero" else "satterthwaite"
    return LS.build(ds, s.outcome, time=s.time, units=s.units, subject=s.subject, form=form, origin=s.origin,
                    knots=list(s.knots) if form == "piecewise" else (), covariates=list(s.covariates),
                    by=list(s.by), random=rnd, correlated=s.correlated, residual=res, method=s.method,
                    inference=inference)


def _guided_model(s: SearchSpec, fam: str, rnd: str) -> Any:
    from ..analysis import model_builder as MB

    preds = list(s.covariates) + ([s.time] if s.time and s.time not in s.covariates else [])
    grp: dict[str, Any] = {"group": [s.subject]}
    if rnd != "intercept":
        grp.update(slopes=list(s.slopes), correlated=(rnd == "slopes"))
    glmm = fam != "gaussian"
    return MB.guided(s.outcome, predictors=preds, groups=[grp], family=fam, link=MB.FAMILY_LINKS[fam][0],
                     method="ML" if glmm else s.method, inference="z" if glmm else "satterthwaite",
                     approximation="laplace" if glmm else None)


def roster(ds: Any, s: SearchSpec) -> list[Candidate]:
    """The deterministic candidate roster (order = declared axes; index from 1). A candidate the structured route
    refuses before fitting (model_builder.check / long_struct.check) is kept with its typed refusal."""
    from ..analysis import model_builder as MB

    check_spec(ds, s)
    out: list[Candidate] = []
    if s.roster == "growth":
        axes = [{"family": "gaussian", "form": f, "random": r, "residual": e}
                for f in s.forms for r in s.random for e in s.residuals]
    else:
        axes = [{"family": f, "random": r} for f in s.families for r in s.random]
    for i, a in enumerate(axes, 1):
        c = Candidate(i, a)
        try:
            m = _growth_model(ds, s, a["form"], a["random"], a["residual"]) if s.roster == "growth" else \
                _guided_model(s, a["family"], a["random"])
            MB.check(ds, m)
            c.model = m
        except Refused as e:
            c.refusal = e.as_dict()
        except Exception as e:  # noqa: BLE001 - a builder input error is a refusal of THIS candidate, listed
            c.refusal = {"id": "", "reason": str(e), "detail": "", "alternative": ""}
        out.append(c)
    return out


def roster_digest(cands: list[Candidate]) -> str:
    return digest([{"idx": c.idx, "axes": c.axes, "model": model_identity(c.model) if c.model else None,
                    "refusal": (c.refusal or {}).get("id")} for c in cands])


def check_roster(cands: list[Candidate], s: SearchSpec) -> None:
    """Typed refusals of the whole comparison (before anything is fitted)."""
    built = [c for c in cands if c.model is not None]
    groups: dict[str, list[int]] = {}
    for c in built:
        groups.setdefault(ENGINE_GROUP.get(c.model.selected_engine(), c.model.selected_engine()), []).append(c.idx)
    if len(groups) > 1:
        raise Refused("v01.amd.incompatible_likelihood", "; ".join(
            f"{g}: candidates {', '.join(map(str, ix))}" for g, ix in groups.items()))
    approx = {c.model.approximation_label() for c in built}
    if len(approx) > 1:
        raise Refused("v01.amd.incompatible_likelihood", "approximations " + ", ".join(sorted(approx)))
    if s.method == "REML":
        from ..analysis import model_builder as MB

        fixed = {frozenset(MB.term_id(t) for t in c.model.fixed) for c in built}
        if len(fixed) > 1:
            raise Refused("v01.amd.reml_fixed", f"{len(fixed)} different fixed parts in the roster")


def request_alteration(action: str, detail: str = "") -> None:
    """V01: the search never alters a model by itself (no term deletion, no hierarchy-violating simplification, no
    automatic refit of a failing candidate). Every such request is refused."""
    if action in _ALTER_ACTIONS:
        raise Refused("v01.amd.auto_alter", detail or f"requested action {action!r}")
    raise ValueError(f"unknown action {action!r}")


def claim(kind: str, detail: str = "") -> None:
    """V04: a causal or confirmatory claim about a data-selected model is refused."""
    if kind in _CLAIMS:
        raise Refused("v04.causal_claim", detail or f"{kind} interpretation requested for a data-selected model")
    raise ValueError(f"unknown claim {kind!r}")


# ------------------------------------------------------------------------------------------------ fitting / ranking

def _rows_digest(rows: Any) -> str | None:
    if rows is None:
        return None
    ids = rows if isinstance(rows, list) else [rows]
    return digest(sorted(int(r) for r in ids))


def _fit_row(res: Any) -> dict[str, Any]:
    t = next((t for t in res.tables if t.name == "Model fit"), None)
    out: dict[str, Any] = {}
    if t is not None and t.rows:
        r = dict(zip(t.columns, t.rows[0]))
        for k in ("logLik", "parameters", "AIC", "BIC", "BIC_n", "observations", "converged", "singular", "engine",
                  "estimation"):
            if k in r:
                out[k] = r[k]
    return out


def fit_candidate(session: Any, ds: Any, c: Candidate) -> dict[str, Any]:
    """Fit one candidate with the structured route; a record of exactly what happened (never a substitute)."""
    from ..analysis import mixed_struct as MS
    from ..core.schema import Status

    rec: dict[str, Any] = {"idx": c.idx, "label": c.label, "axes": dict(c.axes),
                           "model": model_identity(c.model) if c.model else None,
                           "model_digest": model_digest(c.model) if c.model else None,
                           "engine": c.model.selected_engine() if c.model else None,
                           "approximation": c.model.approximation_label() if c.model else None}
    if c.model is None:
        rec.update(status="refused", refusal=c.refusal)
        return rec
    opts = MS.StructOptions(diagnostics=False, plots=False, long={"traces": 0})
    try:
        res, _ = MS.run(session, ds, c.model, opts)
    except Refused as e:
        rec.update(status="refused", refusal=e.as_dict())
        return rec
    except Exception as e:  # noqa: BLE001 - recorded as a failed fit with its message
        rec.update(status="failed", error=str(e))
        return rec
    rec["script"] = res.script
    if res.values.get("refusal"):
        rec.update(status="refused", refusal=res.values["refusal"])
        return rec
    if res.status not in (Status.OK, Status.WARNING):
        rec.update(status="failed", error="; ".join(res.messages)[:2000])
        return rec
    fit = res.values.get("fit") or {}
    rec.update(_fit_row(res))
    rec.update(status="warning" if res.status is Status.WARNING else "fitted", warnings=list(res.messages),
               logLik=fit.get("logLik", rec.get("logLik")), k=fit.get("k", rec.get("parameters")),
               n=res.n_used, rows_digest=_rows_digest(fit.get("rows")),
               flags=[f.get("id") for f in res.values.get("flags") or []],
               result=res)
    return rec


def rank(records: list[dict[str, Any]], rule: str) -> dict[str, Any]:
    """Ranking of the fitted candidates by the rule (exact ties: lower index), or the typed refusal of the ranking."""
    fitted = [r for r in records if r.get("status") in ("fitted", "warning")]
    crit = rule
    ok = [r for r in fitted if isinstance(r.get(crit), (int, float)) and math.isfinite(float(r[crit]))]
    out: dict[str, Any] = {"rule": rule, "rule_text": RULES[rule], "eligible": [r["idx"] for r in ok], "order": [],
                           "selected": None, "refusal": None}
    if not ok:
        out["note"] = "No candidate produced a finite criterion: nothing is ranked and no model is selected."
        return out
    rows = {r.get("rows_digest") for r in ok}
    if len(rows) > 1 or None in rows:
        out["refusal"] = Refused("v01.amd.incompatible_likelihood",
                                 "the fitted candidates were not fitted to identical rows").as_dict()
        return out
    if rule == "BIC" and len({r.get("BIC_n") for r in ok}) > 1:
        out["refusal"] = Refused("v01.amd.incompatible_likelihood",
                                 "the candidates report different BIC sample sizes").as_dict()
        return out
    srt = sorted(ok, key=lambda r: (float(r[crit]), int(r["idx"])))
    best = float(srt[0][crit])
    out["order"] = [{"rank": i, "idx": r["idx"], "criterion": float(r[crit]), "delta": float(r[crit]) - best}
                    for i, r in enumerate(srt, 1)]
    out["selected"] = srt[0]["idx"]
    if len(srt) == 1:
        out["note"] = "Only one candidate was fitted: there is no comparison."
    return out


def search_record(ds: Any, s: SearchSpec, cands: list[Candidate], records: list[dict[str, Any]],
                  ranking: dict[str, Any], data_signature: str) -> dict[str, Any]:
    """The V01 search record: roster, random / fixed effects, objective, rule, warnings, failure / refusal counts,
    data sample and limitations. Plain JSON (no result objects)."""
    from ..analysis import model_builder as MB

    status = [r.get("status") for r in records]
    first = next((r for r in records if r.get("status") in ("fitted", "warning")), None)
    roster_rows = []
    for c, r in zip(cands, records):
        m = c.model
        roster_rows.append({
            "idx": c.idx, "label": c.label, "axes": c.axes,
            "fixed": [MB.term_id(t) for t in m.fixed] if m else [],
            "random": [b.bid() for b in m.random] if m else [],
            "residual": (m.residual or {}).get("structure") if m else None,
            "engine": r.get("engine"), "approximation": r.get("approximation"), "model_digest": r.get("model_digest"),
            "status": r.get("status"), "refusal_id": (r.get("refusal") or {}).get("id"),
            "refusal_reason": (r.get("refusal") or {}).get("reason"), "error": r.get("error"),
            "logLik": r.get("logLik"), "k": r.get("k"), "AIC": r.get("AIC"), "BIC": r.get("BIC"),
            "BIC_n": r.get("BIC_n"), "n": r.get("n"), "rows_digest": r.get("rows_digest"),
            "converged": r.get("converged"), "singular": r.get("singular"), "flags": r.get("flags") or [],
            "warnings": r.get("warnings") or []})
    method = "ML (Laplace)" if set(s.families) != {"gaussian"} else s.method
    return {
        "schema": SEARCH_SCHEMA, "spec": s.to_dict(), "roster_kind": ROSTERS[s.roster],
        "roster": roster_rows, "roster_digest": roster_digest(cands),
        "order_rule": ("declared axis order: " + (" x ".join(["form", "random", "residual"]) if s.roster == "growth"
                                                  else "family x random") + "; index from 1"),
        "seed": None, "rng": "none (the search draws no random numbers)",
        "objective": {"method": method, "engine_group": ENGINE_GROUP.get(first["engine"]) if first else None,
                      "approximation": first.get("approximation") if first else None},
        "selection_rule": RULES[s.rule], "ranking": ranking,
        "counts": {"planned": len(records), "fitted": status.count("fitted"), "warning": status.count("warning"),
                   "failed": status.count("failed"), "refused": status.count("refused")},
        "data": {"signature": data_signature, "n": first.get("n") if first else None,
                 "rows_digest": first.get("rows_digest") if first else None,
                 "sample_rule": "listwise complete cases on every roster variable (identical for every candidate)"},
        "limitations": list(LIMITATIONS),
    }


def run_search(session: Any, ds: Any, s: SearchSpec, *, progress: Callable[[int, int], None] | None = None,
               cancelled: Callable[[], bool] | None = None) -> tuple[Any, dict[str, bytes]]:
    """Fit the roster in order and return (AnalysisResult kind amd_structured_search, {}). Typed refusals of the
    whole comparison are raised before anything is fitted."""
    from ..core.schema import AnalysisResult, EngineInfo, Status, Table
    from .engine import data_signature

    cands = roster(ds, s)
    check_roster(cands, s)
    records = []
    for c in cands:
        if cancelled is not None and cancelled():
            records.append({"idx": c.idx, "label": c.label, "axes": dict(c.axes), "status": "not_run",
                            "model": model_identity(c.model) if c.model else None})
            continue
        records.append(fit_candidate(session, ds, c))
        if progress is not None:
            progress(c.idx, len(cands))
    ranking = rank([r for r in records if r.get("status") != "not_run"], s.rule)
    rec = search_record(ds, s, cands, records, ranking, data_signature(ds))
    engine = next((r["result"].engine for r in records if r.get("result") is not None), EngineInfo("R", ""))
    script = "\n".join(f"# ---- candidate {r['idx']}: {r['label']} ----\n{r.get('script', '# not fitted')}"
                       for r in records)
    res = AnalysisResult(kind=KIND_SEARCH, title=f"Structured model discovery: {ROSTERS[s.roster]}", engine=engine,
                         script=script, inputs={"analysis": KIND_SEARCH, "spec": s.to_dict()})
    res.values["search"] = rec
    prov = search_provenance(records, script)
    if prov is not None:
        res.values["analysis_provenance"] = prov
    res.values["candidates"] = {str(r["idx"]): r["result"].values.get("model_spec") for r in records
                                if r.get("result") is not None}
    res.tables = tables(rec)
    res.n_used = rec["data"]["n"]
    res.missing_data = rec["data"]["sample_rule"] + "."
    res.messages = [f"Limitation: {x}" for x in LIMITATIONS]
    if ranking.get("refusal"):
        rf = ranking["refusal"]
        res.messages.insert(0, f"Ranking withheld [{rf['id']}]: {rf['reason']}: {rf['detail']}. Supported "
                               f"alternative: {rf['alternative']}")
        res.status = Status.WARNING
    if rec["counts"]["failed"] or rec["counts"]["refused"] or rec["counts"]["warning"]:
        res.status = Status.WARNING
    return res, {}


_SAME_DATA = ("schema", "identity_schema", "content_id", "view_id", "input_sha256", "input_rows", "load_script_sha256")


def search_provenance(records: list[dict[str, Any]], script: str) -> dict[str, Any] | None:
    """v1.6.0 integration round 3: the analysis-data provenance of the search result - the candidates' own provenance
    (session.provenance at each fit) when EVERY fitted candidate analysed the identical synchronized data (same content,
    view, worker-input SHA-256 and load script); its script fingerprint is the search result's recorded script (the
    candidates' scripts in roster order) and the candidates' fingerprints are listed. None when no candidate was fitted
    or the candidates disagree: the result then has no verified data identity (no test ID, no typed record)."""
    provs = [r["result"].values.get("analysis_provenance") for r in records if r.get("result") is not None]
    if not provs or not all(isinstance(p, dict) and p.get("view_id") for p in provs):
        return None
    if len({tuple(str(p.get(k)) for k in _SAME_DATA) for p in provs}) != 1:
        return None
    out = dict(provs[0])
    out["script_sha256"] = hashlib.sha256((script or "").encode("utf-8")).hexdigest()
    out["candidate_script_sha256"] = [p.get("script_sha256") for p in provs]
    return out


def tables(rec: dict[str, Any]) -> list[Any]:
    from ..core.schema import Table

    cols = ["idx", "candidate", "engine", "status", "refusal_id", "logLik", "k", "AIC", "BIC", "n", "singular",
            "converged"]
    rows = [[r["idx"], r["label"], r["engine"], r["status"], r["refusal_id"] or "", r["logLik"], r["k"], r["AIC"],
             r["BIC"], r["n"], r["singular"], r["converged"]] for r in rec["roster"]]
    out = [Table("Search roster", cols, rows, notes=(
        f"{rec['order_rule']}. Objective: {rec['objective']['method']}"
        f" ({rec['objective']['approximation'] or 'exact likelihood'}). Refused and failed candidates are listed, "
        "never replaced."))]
    rk = rec["ranking"]
    if rk.get("order"):
        lab = {r["idx"]: r["label"] for r in rec["roster"]}
        out.append(Table("Ranking", ["rank", "idx", "candidate", rk["rule"], f"delta_{rk['rule']}"],
                         [[o["rank"], o["idx"], lab[o["idx"]], o["criterion"], o["delta"]] for o in rk["order"]],
                         notes=f"Rule: {rk['rule_text']}; exact ties: lower index. Same rows for every candidate."))
    c = rec["counts"]
    out.append(Table("Search record", ["field", "value"], [
        ["roster digest (SHA-256)", rec["roster_digest"]], ["planned", c["planned"]], ["fitted", c["fitted"]],
        ["fitted with warnings", c["warning"]], ["failed", c["failed"]], ["refused", c["refused"]],
        ["selected", rk.get("selected")], ["seed", "none (deterministic roster)"],
        ["data view", rec["data"]["signature"]], ["analysed rows digest", rec["data"]["rows_digest"]]]))
    out.append(Table("Limitations", ["limitation"], [[x] for x in rec["limitations"]]))
    return out


# ------------------------------------------------------------------------------------------------ V04 transfer

def transfer_record(result: Any, idx: int | None = None) -> dict[str, Any]:
    """The transfer record of candidate `idx` (default: the selected one) of a search result: the exact model, its
    provenance and limitations. Refused when the candidate was not fitted (v04.hidden_fallback: no other model is
    offered in its place)."""
    rec = result.values["search"]
    idx = rec["ranking"].get("selected") if idx is None else int(idx)
    row = next((r for r in rec["roster"] if r["idx"] == idx), None) if idx is not None else None
    spec = (result.values.get("candidates") or {}).get(str(idx)) if idx is not None else None
    if row is None or spec is None or row["status"] not in ("fitted", "warning"):
        raise Refused("v04.hidden_fallback", f"candidate {idx} has no fitted model to transfer"
                      if idx is not None else "the search selected no model")
    rank_row = next((o for o in rec["ranking"].get("order") or [] if o["idx"] == idx), None)
    return {"schema": TRANSFER_SCHEMA, "search_result_id": result.id, "candidate": idx, "label": row["label"],
            "model": spec, "model_digest": row["model_digest"], "roster_digest": rec["roster_digest"],
            "data_signature": rec["data"]["signature"], "rows_digest": row["rows_digest"],
            "rank": rank_row["rank"] if rank_row else None, "rule": rec["ranking"]["rule"],
            "objective": rec["objective"], "seed": rec["seed"], "limitations": list(rec["limitations"]),
            "selected_by_search": idx == rec["ranking"].get("selected"), "confirmed": False}


def check_transfer(tr: dict[str, Any], ds: Any) -> Any:
    """The StructuredModel of a transfer record, after the stale and identity checks."""
    from ..analysis import model_builder as MB
    from .engine import data_signature

    if data_signature(ds) != tr["data_signature"]:
        raise Refused("v04.stale_fit", "the data view (values, metadata, filters or derived variables) changed after "
                                       "the search")
    m = MB.StructuredModel.from_dict(tr["model"])
    if model_digest(m) != tr["model_digest"]:
        raise Refused("v04.stale_fit", "the stored candidate does not match its recorded identity")
    return m


def confirm(tr: dict[str, Any], confirmed: bool) -> dict[str, Any]:
    """Manual confirmation (V04): nothing is transferred without it."""
    if not confirmed:
        raise ValueError("The transfer needs the user's confirmation.")
    return dict(tr, confirmed=True)


def builder_target(m: Any) -> str:
    """The workspace that holds this model exactly: the longitudinal builder for growth / residual models, else the
    structured builder."""
    return "Longitudinal Growth & Covariance" if (m.growth or m.residual) else "Structured Mixed Models"


def provenance_text(tr: dict[str, Any]) -> str:
    return (f"Transferred from structured model discovery (search {tr['search_result_id']}, candidate {tr['candidate']}"
            f"{', selected by ' + tr['rule'] if tr['selected_by_search'] else ''}; roster {tr['roster_digest'][:12]}, "
            f"model {tr['model_digest'][:12]}). The model is unchanged; fit it to see its own results. "
            + " ".join(tr["limitations"][:2]))


def load_into_builder(page: Any, tr: dict[str, Any], ds: Any) -> Any:
    """Populate the target builder page with the transferred model and verify that the page now builds exactly the
    same model; otherwise nothing is kept and v04.hidden_fallback is raised. Returns the page's model."""
    if not tr.get("confirmed"):
        raise ValueError("The transfer needs the user's confirmation.")
    m = check_transfer(tr, ds)
    want = model_identity(m)
    if builder_target(m) == "Longitudinal Growth & Covariance":
        got = _load_long(page, m)
    else:
        got = _load_mixed(page, m, ds)
    if model_identity(got) != want:
        raise Refused("v04.hidden_fallback", "the builder would fit a different model than the transferred candidate")
    return got


def _set_combo(combo: Any, data: Any) -> None:
    i = combo.findData(data)
    if i < 0:
        raise Refused("v04.hidden_fallback", f"the builder offers no choice {data!r}")
    combo.setCurrentIndex(i)


def _load_mixed(page: Any, m: Any, ds: Any) -> Any:
    from ..analysis import model_builder as MB

    _set_combo(page.family, m.family)
    _set_combo(page.link, m.link_)
    _set_combo(page.method, m.method)
    _set_combo(page.inference, m.inference)
    if m.family != "gaussian":
        _set_combo(page.approx, m.approximation)
        page.nagq.setValue(int(m.nagq))
    page.crossed.setText("; ".join(f"{a} x {b}" for a, b in m.crossed))
    page.formula.setPlainText(MB.formula_text(m))
    return page.model()


def _load_long(page: Any, m: Any) -> Any:
    g, r = m.growth or {}, m.residual or {}
    _set_combo(page.mode, "growth")
    _set_combo(page.outcome, m.outcome)
    _set_combo(page.subject, g.get("subject") or r.get("subject"))
    _set_combo(page.time, g.get("time"))
    page.units.setText(str(g.get("units", "")))
    page.origin.setText(repr(float(g.get("origin", 0.0))))
    _set_combo(page.form, g.get("form"))
    page.knots.setText("; ".join(repr(float(k)) for k in g.get("knots") or []))
    covs, by = [], []
    for t in m.fixed:
        vs = [k.var for k in t]
        if g.get("time") in vs:
            by += [v for v in vs if v != g.get("time") and v not in by]
        elif len(vs) == 1 and vs[0] not in covs:
            covs.append(vs[0])
    page.covariates.set_selected([c for c in covs if c not in by])
    page.by.set_selected(by)
    rnd = "none"
    if m.random:
        sl = m.random[0].slopes
        rnd = "intercept" if not sl else ("linear" if len(sl) == 1 else "all")
    _set_combo(page.random, rnd)
    _set_combo(page.residual, r.get("structure"))
    _set_combo(page.method, m.method)
    _set_combo(page.inference, m.inference)
    return page.model()[0]
