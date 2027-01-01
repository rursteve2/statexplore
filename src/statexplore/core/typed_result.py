"""Typed result records (W1.01, Architecture contract section 4) -- PROVISIONAL (directive SX-REV4-W0W1-01, track 2).

A typed record is DERIVED from an existing AnalysisResult by a versioned adapter; the stored result, its tables, its
identity and every caller stay unchanged (backward compatible: old projects and exports are read exactly as before).
Numbers come from the numeric table cells the R worker returned, never from formatted display strings.

Typed kinds: the four t-tests (C01-C04, W1.01 slice) and, from W1.02, the inherited ANOVA family (C05-C10), linear
and hierarchical regression (C11, C12), correlations (C15-C18 pair, C17 partial) and the logit family (C40-C42); the
W1.03 / W1.05 kinds; from 0.9 robust regression (C13) and the bootstrap intervals (C14). Effects
are typed through the W1.06 effect library (core.effects). Any other analysis, an unknown table layout or a
configuration the registry does not declare is refused (TypedResultError), never approximated.
"""
from __future__ import annotations

import functools
import math
from typing import Any, Callable

from statexplore.core import effects as fx
from statexplore.core import registry as reg
from statexplore.core import typed_math as tm
from statexplore.core.identity import digest
from statexplore.core.schema import AnalysisResult, Status

# 0.10 (alpha.6, EXT-A5-03): every lm prediction interval carries `status` and `review` (the per-point screens of
# its own fit, AUD10-07; None for results computed before those screens existed), and the values a record derives in
# Python (log10 p, log / Fisher-z interval scales, squared GVIF) are computed platform-independently (core.typed_math)
# 0.11 (beta.3, C23): assoc_table records carry descriptives.adjusted_residuals (the adjusted standardized Pearson
# residuals of the stored table, or an explicit "not recorded" for a result computed before they existed)
TYPED_SCHEMA = "sx-typed-result/0.11-provisional"
SCHEMA_010 = "sx-typed-result/0.10-provisional"    # 0.10: lm PI status / review; + C23 / C24 / C27 kinds (beta.2)
SCHEMA_09 = "sx-typed-result/0.9-provisional"      # 0.9: + typed kinds lm_robust, boot_* (C13, C14); others unchanged
SCHEMA_08 = "sx-typed-result/0.8-provisional"      # 0.8: RM records state the Mauchly p method (AUD16-02)
SCHEMA_07 = "sx-typed-result/0.7-provisional"      # 0.7: assessment n / package / source, AUD13 fields
SCHEMA_06 = "sx-typed-result/0.6-provisional"      # 0.6: B-01 assumption assessment; more typed kinds
SCHEMA_05 = "sx-typed-result/0.5-provisional"      # 0.5: W1.06 effect records (library fields), W1.02 kinds
SCHEMA_04 = "sx-typed-result/0.4-provisional"      # 0.4: C01-C04 only; effects without library fields
# Stored records this version can read. 0.1 - 0.3 existed only inside provisional test runs (never in a released
# project); a 0.4 record is verified against the 0.4 projection of a fresh derivation (versioned reader). A record with
# any other schema (older, newer, unknown) is preserved verbatim by the project and refused here, never re-derived over.
# v1.6.0: kinds registered by the extension modules (hook TYPED_KINDS, docs/v1.6.0/EXTENDING.md) are written ONLY as
# 0.12 records; the inherited kinds keep their 0.11 layout and label (no layout change, so a v1.5.1 app still reads
# them). An older application refuses every 0.12 record (its READABLE_SCHEMAS lacks it); this version refuses a 0.12
# record of an inherited kind and an older-schema record of a 0.12 kind.
SCHEMA_012 = "sx-typed-result/0.12"
READABLE_SCHEMAS = (TYPED_SCHEMA, SCHEMA_010, SCHEMA_09, SCHEMA_08, SCHEMA_07, SCHEMA_06, SCHEMA_05, SCHEMA_04,
                    SCHEMA_012)
ORIGINS = ("at_fit", "migrated", "derived")

# execution status (Architecture section 3), distinct from the capability's feature status
# Vocabulary of Architecture contract section 3: ok / warning / invalid / nonestimable / failed / blocked / cancelled /
# partial (W1-AUD-13).
_EXECUTION = {Status.OK: "ok", Status.WARNING: "warning", Status.INVALID: "invalid", Status.FAILED: "failed",
              Status.CANCELLED: "cancelled"}

_TEST_TABLE = {"t_one_sample": "One-sample t-test", "t_independent": "Independent-samples t-test (Student)",
               "t_welch": "Welch t-test", "t_paired": "Paired-samples t-test"}
_ESTIMATE_COLUMN = {"t_one_sample": "mean", "t_independent": "difference", "t_welch": "difference",
                    "t_paired": "mean_difference"}


class TypedResultError(ValueError):
    pass


class TypedRecordDefect(TypedResultError):
    """An adapter or the assessment raised something other than a typed refusal (KeyError, TypeError ...): a program
    defect, never a statement about the result. Raised as a TypedResultError so every caller fails closed (no record),
    and kept distinct so callers report it instead of treating it as an ordinary 'cannot be typed' refusal
    (ATA-X14-F01: a KeyError escaped Project.add_result and killed the Analysis Builder's result slot)."""


class TypedRecordUnverifiedData(TypedResultError):
    """AUD21-02: the result has no CURRENT-schema data identity (a historical result, or one computed before data
    identities existed): an ordinary, expected refusal with its own cause, never a defect."""


def _table(result: AnalysisResult, name: str) -> list[dict[str, Any]]:
    hits = [t for t in result.tables if t.name == name]
    if len(hits) != 1:
        raise TypedResultError(f"{result.kind}: expected exactly one table {name!r}, found {len(hits)}")
    t = hits[0]
    if len(set(t.columns)) != len(t.columns) or any(len(r) != len(t.columns) for r in t.rows):
        raise TypedResultError(f"{result.kind}: malformed table {name!r}")
    return [dict(zip(t.columns, r)) for r in t.rows]


def _num(v: Any, what: str) -> float | None:
    """A numeric cell: a JSON number (finite), or None when R returned NA. Strings and booleans are refused."""
    if v is None:
        return None
    if type(v) not in (int, float):
        raise TypedResultError(f"{what}: not a number ({type(v).__name__})")
    if not math.isfinite(v):
        raise TypedResultError(f"{what}: not finite")
    return float(v)


def _log10_p(p: float | None) -> dict[str, Any]:
    if p is None:
        return {"value": None, "status": "unavailable", "reason": "p not returned"}
    if p == 0.0:   # the t path returns R's p value; a zero here is an underflow whose log tail was not computed
        return {"value": None, "status": "unavailable", "reason": "p underflowed to 0; log tail not computed for this test yet"}
    return {"value": tm.log10(p), "status": "ok", "reason": ""}


def _interval(r: dict[str, Any], alt: str, conf: float) -> dict[str, Any]:
    """t interval. R's infinite bound of a one-sided interval arrives as JSON null (jsonlite na = "null"): it is typed
    as the unbounded side, never as a missing value; a missing bound anywhere else is refused."""
    low, high = _num(r.get("ci_low"), "ci_low"), _num(r.get("ci_high"), "ci_high")
    open_side = {"greater": "high", "less": "low"}.get(alt)
    for side, v in (("low", low), ("high", high)):
        if v is None and side != open_side:
            raise TypedResultError(f"confidence bound {side} missing")
        if v is not None and side == open_side:
            raise TypedResultError(f"one-sided ({alt}) interval has a finite {side} bound")
    return {"low": low, "high": high, "level": conf, "sides": alt, "unbounded": open_side}


def _verified_provenance(result: AnalysisResult) -> dict[str, Any]:
    """The recorded data identity of a result, only when it is a CURRENT-schema identity. Older identity schemas
    (v1.3.6 memo-based schema 3 and earlier) are UNVERIFIED by core.identity's contract: they never receive a test ID."""
    from statexplore.core.identity import IDENTITY_SCHEMA

    prov = result.values.get("analysis_provenance") or {}
    if not prov.get("view_id") or not prov.get("content_id"):
        raise TypedRecordUnverifiedData("result has no verified data identity (provenance): no test ID")
    if prov.get("identity_schema") != IDENTITY_SCHEMA:
        raise TypedRecordUnverifiedData(f"result data identity uses identity schema {prov.get('identity_schema')!r}, not "
                               f"{IDENTITY_SCHEMA}: unverified, no test ID")
    return prov


def _current_identity(prov: dict[str, Any]) -> bool:
    from statexplore.core.identity import IDENTITY_SCHEMA

    return bool(prov.get("view_id") and prov.get("content_id")) and prov.get("identity_schema") == IDENTITY_SCHEMA


def _configuration(result: AnalysisResult, cap: reg.Capability) -> reg.Capability:
    """Versioned reader: the configuration a result was actually COMPUTED under. C01-C03 results from before W0-D14 have
    no ci_method column in their effect table: their d / g intervals came from effectsize's approximate inversion, so
    they are read as configuration 1 with that interval method typed unsupported (effects.historical_def; never
    relabelled as exact)."""
    from dataclasses import replace

    if cap.capability_id not in ("C01", "C02", "C03") or result.status not in (Status.OK, Status.WARNING):
        return cap
    effect = [t for t in result.tables if t.name == "Effect size"]
    if effect and "ci_method" in effect[0].columns:
        return cap
    legacy = tuple(fx.historical_def(e.effect_id, cap.production_key, 1) for e in cap.effects)
    return replace(cap, config_version=1, effects=legacy)


def test_identity(result: AnalysisResult, cap: reg.Capability | str) -> str:
    """Identity of the TEST (not a model fit): capability configuration, data view and the exact request.
    Same rows and settings -> same ID; a different view with the same n, other options or roles -> another ID.
    `cap` may be a stored record's config_id (verification of a persisted record under its own configuration)."""
    prov = _verified_provenance(result)
    config_id = cap if isinstance(cap, str) else cap.config_id
    request = {"variables": {k: [v["name"] for v in vs] for k, vs in (result.inputs.get("variables") or {}).items()},
               "options": result.inputs.get("options") or {}, "filters": result.inputs.get("filters") or [],
               "treatments": result.inputs.get("treatments") or []}
    tk = ext_kinds().get(result.kind) if result.kind not in _TEST_TABLE else None
    if tk is not None and tk.request_keys:        # v1.6.0 workspace kinds: their stored spec is the request
        request["workspace"] = {k: result.inputs.get(k) for k in tk.request_keys}
    return digest({"kind": "test", "config_id": config_id, "content_id": prov["content_id"],
                   "view_id": prov["view_id"], "request": request})


# W1.02: why an analysis produced no estimate. Matched only against the builders' OWN guard texts and R's exact
# messages (the worker runs R with LANGUAGE=en, rbridge.worker); anything else stays failed. No p value or effect is
# ever produced for these.
_INVALID = ("Fewer than 3 complete cases", "groups in the analysed data", "needs at least", "groups with data",
            "must have exactly two values", "needs at least three observed categories", "at least three observed",
            "reference category is not observed", "Hierarchical regression needs")
_NONESTIMABLE = {
    "data are essentially constant": "zero variance: the t statistic and the standardized effects are not estimable",
    "the t statistic is not finite": "zero variance: the t statistic and the standardized effects are not estimable",
    "Not estimable:": None,                           # the builders' own W1.02 guards: their text is the reason
    "Not estimable (": None,                          # the W1.03 guards: "Not estimable (code): ..." (AUD13-08)
    "residual sum of squares is 0": "zero residual variance: no F test is estimable",
    "have no observations": "an empty factor cell: the full factorial model is not estimable",
    "not identifiable (aliased": "aliased (rank-deficient) design: some coefficients are not estimable",
    "information matrix is singular": "singular information matrix: some coefficients are not estimable",
}


def _failure_class(result: AnalysisResult) -> tuple[str, str]:
    status = _EXECUTION[result.status]
    if result.status is not Status.FAILED:
        return status, f"execution status {status}"
    text = " | ".join(m for m in result.messages if m.startswith("R error:"))
    first = text.removeprefix("R error: ").split(" | ")[0]
    for key, why in _NONESTIMABLE.items():
        if key in text:
            return "nonestimable", why or first
    if any(k in text for k in _INVALID):
        return "invalid", first
    return status, f"execution status {status}"


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-12 * max(1.0, abs(a), abs(b))


def _contrast(result: AnalysisResult, r: dict[str, Any], est: float | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The explicit orientation of the estimate (which level / variable is first) and the descriptives it comes from.
    The estimate must equal first minus second (or mean minus test value) from those descriptives (fail closed)."""
    kind = result.kind
    names = {k: [v["name"] for v in vs] for k, vs in (result.inputs.get("variables") or {}).items()}
    if kind == "t_one_sample":
        n, mean, sd = _num(r.get("n"), "n"), _num(r.get("mean"), "mean"), _num(r.get("sd"), "sd")
        mu = _num(r.get("test_value"), "test_value")
        if n != result.n_used:
            raise TypedResultError("t_one_sample: n differs from n_used")
        return ({"type": "mean vs test value", "variable": names["dependent"][0], "test_value": mu},
                {"n": n, "mean": mean, "sd": sd})
    if kind == "t_paired":
        return ({"type": "paired difference", "first": names["first"][0], "second": names["second"][0],
                 "difference": "first minus second"},
                {"n_pairs": _num(r.get("n_pairs"), "n_pairs"), "mean_difference": est,
                 "sd_difference": _num(r.get("sd_difference"), "sd_difference")})
    groups = _table(result, "Group descriptives")
    if len(groups) != 2:
        raise TypedResultError(f"{kind}: expected two groups in 'Group descriptives', found {len(groups)}")
    desc = [{"level": g.get("group"), "n": _num(g.get("n"), "n"), "mean": _num(g.get("mean"), "mean"),
             "sd": _num(g.get("sd"), "sd")} for g in groups]
    if any(not isinstance(d["level"], str) for d in desc) or desc[0]["level"] == desc[1]["level"]:
        raise TypedResultError(f"{kind}: group levels are not two distinct labels")
    if desc[0]["n"] + desc[1]["n"] != result.n_used:
        raise TypedResultError(f"{kind}: group sizes do not add up to n_used")
    if est is None or not _close(est, desc[0]["mean"] - desc[1]["mean"]):
        raise TypedResultError(f"{kind}: difference is not first level minus second level")
    return ({"type": "two independent groups", "variable": names["dependent"][0], "group": names["group"][0],
             "first": desc[0]["level"], "second": desc[1]["level"], "difference": "first level minus second level"},
            {"groups": desc})


_DIAG = {   # table -> (check column / fixed name, algorithm)
    "Assumption check": "stats::shapiro.test (reported for 3 <= n <= 5000)",
    "Levene's test (median-centred)": "car::leveneTest(center = median) (Brown-Forsythe)",
}
_DIAG_NOTE = ("descriptive screening only: a non-significant result does not prove the assumption, and it never "
              "changes the test that was run")


def _diagnostics(result: AnalysisResult) -> list[dict[str, Any]]:
    out = []
    for t in result.tables:
        if t.name not in _DIAG:
            continue
        for row in _table(result, t.name):
            stat_name = "W" if "W" in row else "F"
            out.append({"check": row.get("check", t.name), "algorithm": _DIAG[t.name],
                        "statistic": {"name": stat_name, "value": _num(row.get(stat_name), stat_name)},
                        "df": [_num(row[k], k) for k in ("df1", "df2") if k in row] or None,
                        "p": _num(row.get("p"), "p"), "interpretation": _DIAG_NOTE})
    return out


def _group_screening(result: AnalysisResult) -> list[dict[str, Any]]:
    """C02 / C03: the per-group Shapiro-Wilk W and p reported in 'Group descriptives' (W1-AUD-14)."""
    if result.kind not in ("t_independent", "t_welch"):
        return []
    out = []
    for g in _table(result, "Group descriptives"):
        if "shapiro_W" not in g:
            continue
        out.append({"check": f"Shapiro-Wilk normality, group {g.get('group')}", "algorithm": _DIAG["Assumption check"],
                    "statistic": {"name": "W", "value": _num(g.get("shapiro_W"), "shapiro_W")}, "df": None,
                    "p": _num(g.get("shapiro_p"), "shapiro_p"), "interpretation": _DIAG_NOTE})
    return out


_effect = fx.typed_effect


def _adapters() -> dict[str, Any]:
    from statexplore.core.typed_adapters import ADAPTERS   # W1.02 kinds (imported lazily: it imports this module)

    return ADAPTERS


def typeable(kind: str) -> bool:
    return kind in _TEST_TABLE or kind in _adapters() or kind in ext_kinds()


class TypedKind:
    """A v1.6.0 typed kind (schema 0.12). `adapter(result, cap, opts) -> dict` returns the record body (any keys
    except the header keys); `metadata` lists, per dotted path, the description keys that are registry wording and
    not facts (not compared when a stored record is verified; like _METADATA for the inherited kinds)."""

    def __init__(self, adapter: Callable[[AnalysisResult, Any, dict[str, Any]], dict[str, Any]],
                 metadata: dict[str, tuple[str, ...]] | None = None, capability: Any = None,
                 request_keys: tuple[str, ...] = (), presentation_options: tuple[str, ...] = ()):
        self.adapter, self.metadata = adapter, dict(metadata or {})
        # integration round 3 (kit W16): stored option keys that are presentation / post-fit settings of a workspace
        # page (they do not change the statistical configuration); left out of the registry configuration check only
        # (they stay in the request identity). Any other undeclared key is still refused.
        self.presentation_options = frozenset(presentation_options)
        # v1.6.0 integration round 3: a WORKSPACE kind (no Analysis Builder spec, hence no core.registry row and no
        # `options`) carries its own Capability and names the stored `inputs` keys that define its request (e.g. the
        # search / validation spec); both enter the record and its test ID exactly like registry options do.
        self.capability, self.request_keys = capability, tuple(request_keys)
        if bool(capability is None) != (not self.request_keys):
            raise TypedResultError("a workspace typed kind needs both its capability and its request keys")


_EXT_KINDS: dict[str, TypedKind] | None = None


def ext_kinds() -> dict[str, TypedKind]:
    global _EXT_KINDS
    if _EXT_KINDS is None:
        from statexplore import extensions as ext

        kinds = ext.extend_dict("TYPED_KINDS", {})
        clash = [k for k in kinds if k in _TEST_TABLE or k in _adapters()]
        bad = [k for k, v in kinds.items() if not isinstance(v, TypedKind)]
        if clash or bad:
            raise TypedResultError(f"extension typed kinds that repeat an inherited kind {clash} or are not TypedKind "
                                   f"{bad}")
        _EXT_KINDS = kinds
    return _EXT_KINDS


def _declared(kind: str) -> set[str]:
    from statexplore.analysis.builders import BY_KEY

    return {o.key for o in BY_KEY[kind].options} if kind in BY_KEY else set()


_HEADER_012 = ("schema", "origin", "registry_version", "capability_id", "config_id", "production_key", "feature_status",
               "status", "limitations", "result_id", "created_at", "source", "engine", "warnings", "test_id")


def _typed_record_012(result: AnalysisResult, origin: str) -> dict[str, Any]:
    opts = result.inputs.get("options") or {}
    tk = ext_kinds()[result.kind]
    try:
        cfg = {k: v for k, v in opts.items() if k not in tk.presentation_options or k in _declared(result.kind)}
        cap = tk.capability if tk.capability is not None else reg.configured(result.kind, cfg)
    except reg.RegistryError as e:
        raise TypedResultError(str(e)) from None
    prov = result.values.get("analysis_provenance") or {}
    rec: dict[str, Any] = {
        "schema": SCHEMA_012, "origin": origin, "registry_version": reg.REGISTRY_VERSION,
        "capability_id": cap.capability_id, "config_id": cap.config_id, "production_key": cap.production_key,
        "feature_status": cap.feature_status.value, "status": _EXECUTION[result.status],
        "limitations": list(cap.limitations), "result_id": result.id, "created_at": result.created_at,
        "source": {"content_id": prov.get("content_id"), "view_id": prov.get("view_id"),
                   "input_sha256": prov.get("input_sha256"), "verified": _current_identity(prov)},
        "engine": {"engine": result.engine.engine, "version": result.engine.version, "native_call": cap.engine,
                   "packages": dict(result.engine.packages)},
        "warnings": list(result.messages),
    }
    if result.status not in (Status.OK, Status.WARNING):
        status, reason = _failure_class(result)
        rec.update(status=status, test_id=None, sample=None, estimand=None, contrast=None, descriptives=None,
                   hypotheses=[], effects=[], diagnostics=[], unavailable_reason=reason, assessment=[])
        return rec
    rec["test_id"] = test_identity(result, cap)
    body = ext_kinds()[result.kind].adapter(result, cap, opts)
    if not isinstance(body, dict) or set(body) & set(_HEADER_012):
        raise TypedResultError(f"{result.kind}: the 0.12 adapter returned a non-dict or overwrote header keys "
                               f"{sorted(set(body or {}) & set(_HEADER_012))}")
    rec.update(body)
    for k, empty in (("sample", None), ("estimand", None), ("contrast", None), ("descriptives", None),
                     ("hypotheses", []), ("effects", []), ("diagnostics", []), ("assessment", [])):
        rec.setdefault(k, empty)          # the inherited record keys every display / export reads
    return rec


def _defects_fail_closed(what: str, outcome: str = "no typed record was made") -> Callable:
    """The WHOLE derivation / verification (registry configuration, the configuration reader, the test identity, the
    record, the adapter, the assessment, the prediction-interval statuses: AUD21-01) is covered: any exception other than
    a typed refusal is a program defect, raised as TypedRecordDefect (a TypedResultError, so every caller fails closed)
    with the original chained. Only this function boundary is wrapped -- never a caller's slot."""
    def deco(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def inner(*a: Any, **k: Any) -> Any:
            try:
                return fn(*a, **k)
            except TypedResultError:
                raise
            except Exception as e:   # noqa: BLE001 - converted, never swallowed: the caller reports a defect
                kind = next((x.kind for x in (*a, *k.values()) if isinstance(x, AnalysisResult)), "?")
                raise TypedRecordDefect(f"{kind}: internal error while {what} ({type(e).__name__}: {e}); {outcome} "
                                        "(program defect)") from e
        return inner
    return deco


@_defects_fail_closed("building the typed record")
def typed_record(result: AnalysisResult, origin: str = "derived") -> dict[str, Any]:
    """The typed record of a result of a typed kind (C01-C12, C15-C18, C40-C42). Raises TypedResultError for anything
    it cannot type exactly. `origin`: at_fit (created when the result was added), migrated (derived later for a stored
    result that has no record, e.g. an older project), derived (an unpersisted view)."""
    if origin not in ORIGINS:
        raise TypedResultError(f"unknown record origin {origin!r}")
    if not typeable(result.kind):
        raise TypedResultError(f"{result.kind}: no typed adapter yet")
    if result.kind in ext_kinds():            # v1.6.0 kinds: schema 0.12 only
        return _typed_record_012(result, origin)
    opts = result.inputs.get("options") or {}
    try:
        cap = reg.configured(result.kind, opts)
    except reg.RegistryError as e:
        raise TypedResultError(str(e)) from None
    cap = _configuration(result, cap)
    prov = result.values.get("analysis_provenance") or {}
    rec: dict[str, Any] = {
        "schema": TYPED_SCHEMA, "origin": origin, "registry_version": reg.REGISTRY_VERSION,
        "capability_id": cap.capability_id, "config_id": cap.config_id, "production_key": cap.production_key,
        "feature_status": cap.feature_status.value, "status": _EXECUTION[result.status],
        "limitations": list(cap.limitations), "result_id": result.id, "created_at": result.created_at,
        "source": {"content_id": prov.get("content_id"), "view_id": prov.get("view_id"),
                   "input_sha256": prov.get("input_sha256"), "verified": _current_identity(prov)},
        "engine": {"engine": result.engine.engine, "version": result.engine.version, "native_call": cap.engine,
                   "packages": dict(result.engine.packages)},
        "warnings": list(result.messages),
    }
    if result.status not in (Status.OK, Status.WARNING):
        status, reason = _failure_class(result)
        rec.update(status=status, test_id=None, sample=None, estimand=None, contrast=None, descriptives=None,
                   hypotheses=[], effects=[], diagnostics=[], unavailable_reason=reason, assessment=[])
        return rec
    rec["test_id"] = test_identity(result, cap)
    from statexplore.core.assessment import AssessmentError, assess

    try:
        if result.kind in _TEST_TABLE:
            _ttest(result, cap, rec, opts)
        else:
            _adapters()[result.kind](result, cap, rec, opts)
    except fx.EffectError as e:
        raise TypedResultError(f"{result.kind}: {e}") from None
    try:   # B-01: assumption assessment of this exact fit
        rec["assessment"] = assess(result, rec)
    except AssessmentError as e:
        raise TypedResultError(f"{result.kind}: assessment: {e}") from None
    pr = rec.get("predictions")
    if result.kind == "lm" and pr:   # AUD10-07: the PI carries the status of the assumptions it relies on
        pr["pi_assumptions"] = {x["check"]: x["status"] for x in rec["assessment"]
                                if x["check"] in ("Residual normality", "Constant residual variance",
                                                  "Independence of the observations")}
    return rec


def _ttest(result: AnalysisResult, cap: reg.Capability, rec: dict[str, Any], opts: dict[str, Any]) -> None:
    alt, conf = opts.get("alternative", "two.sided"), opts.get("conf", 0.95)
    row = _table(result, _TEST_TABLE[result.kind])
    if len(row) != 1:
        raise TypedResultError(f"{result.kind}: test table must have one row")
    r = row[0]
    n_excl = result.values.get("n_excluded", 0)
    rec["sample"] = {"n_used": result.n_used, "n_excluded": n_excl, "policy": cap.sample_policy,
                     "unit": "pairs" if result.kind == "t_paired" else "rows"}
    if result.kind == "t_paired" and _num(r.get("n_pairs"), "n_pairs") != result.n_used:
        raise TypedResultError("t_paired: n_pairs differs from n_used")
    null = cap.null_value if cap.null_value is not None else _num(r.get("test_value"), "test_value")
    rec["estimand"] = {"quantity": cap.estimand, "orientation": cap.orientation, "null": null,
                       "alternative": alt, "confidence_level": conf,
                       "interval": ("two-sided" if alt == "two.sided" else f"one-sided ({alt})") + " " + cap.interval}
    est = _num(r.get(_ESTIMATE_COLUMN[result.kind]), "estimate")
    p = _num(r.get("p"), "p")
    rec["hypotheses"] = [{
        "label": cap.estimand, "estimate": est, "statistic": {"name": "t", "value": _num(r.get("t"), "t")},
        "distribution": {"name": "t", "df": _num(r.get("df"), "df"), "rule": cap.inference},
        "p_raw": p, "log10_p": _log10_p(p), "p_adjusted": None, "family": None,
        "ci": _interval(r, alt, conf)}]
    if result.kind == "t_one_sample":   # the raw mean and the mean - mu interval, kept separate (W1-AUD-02)
        ci = rec["hypotheses"][0]["ci"]
        rec["hypotheses"][0]["difference_from_null"] = {
            "quantity": "mean - test value mu", "estimate": None if est is None else est - null,
            "ci": {**ci, "low": None if ci["low"] is None else ci["low"] - null,
                   "high": None if ci["high"] is None else ci["high"] - null}}
    effects = []
    defs = {e.measure: e for e in cap.effects}
    df_t = _num(r.get("df"), "df")
    for e in _table(result, "Effect size"):
        d = defs.get(e.get("measure"))
        if d is None:
            raise TypedResultError(f"{result.kind}: effect {e.get('measure')!r} is not declared by {cap.capability_id}")
        if d.measure == "Hedges' g" and df_t is not None and df_t <= 1:
            # AUD10-03: Hedges' J is undefined at df <= 1. Results before W0-D14 stored effectsize's approximate J
            # (1 - 3 / (4 df - 1) = 0 at df = 1), i.e. g = 0: that number is never typed as an estimate
            e = {**e, "estimate": None, "ci_low": None, "ci_high": None}
        effects.append(_effect(d, e.get("estimate"), e.get("ci_low"), e.get("ci_high"), level=conf,
                               method_label=e.get("ci_method"),
                               reason="not estimable: Hedges' J is undefined at df <= 1" if d.measure == "Hedges' g"
                               else "not estimable for this result",
                               ci_reason=str(e.get("ci_method") or "no interval returned")))
    if sorted(x["measure"] for x in effects) != sorted(defs):
        raise TypedResultError(f"{result.kind}: effect table does not match the declared effects")
    rec["effects"] = effects
    rec["contrast"], rec["descriptives"] = _contrast(result, r, est)
    rec["diagnostics"] = _diagnostics(result) + _group_screening(result)




def _canonical_json(rec: Any) -> str:
    import json

    return json.dumps(rec, sort_keys=True, allow_nan=False, separators=(",", ":"))


@_defects_fail_closed("verifying the stored typed record", "the stored record is not used")
def verify_stored(record: Any, result: AnalysisResult) -> dict[str, Any]:
    """A persisted record, verified against the result it is stored with; TypedResultError if it cannot be trusted.

    Refused: an unreadable / newer schema; a record of another result; a record whose configuration or test ID does not
    match the result's own recorded request and data identity (stale, copied or edited records). The numbers are checked
    against a fresh derivation from the stored result under the record's own adapter version (identical schema only).
    `origin` is a claim recorded by the program, not tamper-proof evidence (W1-AUD-09): verification proves that the
    record matches its result, not when it was created."""
    if not isinstance(record, dict):
        raise TypedResultError("stored typed record is not an object")
    schema = record.get("schema")
    if schema not in READABLE_SCHEMAS:
        raise TypedResultError(f"stored typed record schema {schema!r} is not readable by this version")
    if record.get("result_id") != result.id or record.get("production_key") != result.kind:
        raise TypedResultError("stored typed record belongs to another result")
    if (schema == SCHEMA_012) != (result.kind in ext_kinds()):
        raise TypedResultError(f"a {schema} record cannot belong to {result.kind}: 0.12 records exist only for the "
                               "v1.6.0 kinds, and those kinds have no older record layout")
    if schema == SCHEMA_012:
        return _verify_012(record, result)
    if result.kind in _KINDS_09 and schema in (SCHEMA_04, SCHEMA_05, SCHEMA_06, SCHEMA_07, SCHEMA_08):
        raise TypedResultError(f"a {schema} record cannot belong to {result.kind}: that version had no adapter for it")
    if result.kind in _KINDS_010 and schema not in (TYPED_SCHEMA, SCHEMA_010):
        raise TypedResultError(f"a {schema} record cannot belong to {result.kind}: that version had no adapter for it")
    if schema != TYPED_SCHEMA and _has_adjusted_residuals(result):
        raise TypedResultError(f"a {schema} record cannot belong to a result with adjusted standardized residuals: that "
                               "version had no reader for them (C23)")
    if record.get("origin") not in ("at_fit", "migrated"):
        raise TypedResultError(f"stored typed record has origin {record.get('origin')!r}")
    if record.get("test_id") is not None and record["test_id"] != test_identity(result, str(record.get("config_id"))):
        raise TypedResultError("stored typed record does not match its result's request and data identity (stale)")
    if schema in (TYPED_SCHEMA, SCHEMA_010):
        fresh = typed_record(result, origin=record["origin"])
    else:   # records of 0.9 and older derived their log10 p / interval scales with the C library (core.typed_math)
        with tm.libm():
            fresh = typed_record(result, origin=record["origin"])
    if schema not in (TYPED_SCHEMA, SCHEMA_010, SCHEMA_09) and _pi_screens(fresh, True) != _pi_screens(fresh, False):
        raise TypedResultError(f"a {schema} record cannot belong to a result with prediction-interval screens: that "
                               "version had no reader for them (EXT-A5-03)")
    if record.get("config_id") != fresh.get("config_id"):
        raise TypedResultError("stored typed record was made under another statistical configuration "
                               f"({record.get('config_id')!r}, the result reads as {fresh.get('config_id')!r})")
    # one projection per known layout of the stored schema label (0.6 had two layouts: 41491ee and 577908e, AUD15-03);
    # from 0.7 on, every change of the record layout gets its own schema version
    projections = schema_projections(schema)
    facts = _canonical_json(_facts(record))
    if not any(facts == _canonical_json(_facts(p(fresh))) for p in projections):
        raise TypedResultError("stored typed record differs from its result (edited or stale record)")
    # The facts are the stored ones (identical); the descriptions are the registry's CURRENT ones. Returning the stored
    # copy verbatim would let an edited status / method / limitation claim (not compared above) reach displays and
    # exports (AUD-A3-03).
    # v1.5 (A07, F140-OD-01): a stored coefficient description that the result's own term structure contradicts is
    # disclosed next to the current one (read-time notice; the stored record is unchanged).
    stored_fx = {(e.get("effect_id"), e.get("hypothesis")): e for e in record.get("effects") or [] if isinstance(e, dict)}
    for new in fresh.get("effects") or []:
        old = stored_fx.get((new.get("effect_id"), new.get("hypothesis")))
        if old is not None and new.get("effect_id") in fx.TERM_EFFECTS:
            note = fx.term_note(new, str(old.get("estimand") or ""), str(schema))
            if note:
                new["notes"] = list(new.get("notes") or []) + [note]
    return fresh


def inference_metadata(conf: Any) -> dict[str, Any]:
    """v1.9.0 (D7): what kind of inference a record holds. Later versions can store Bayesian results in the same fields
    (framework "bayesian", interval "credible", prior, engine, draws). This version has no Bayesian engine: it never turns
    confidence limits into posterior statements, and a record with another framework is kept unchanged and not used."""
    return {"framework": "frequentist", "interval": "confidence" if conf is not None else None, "level": conf, "prior": None, "engine": None}


def _verify_012(record: dict[str, Any], result: AnalysisResult) -> dict[str, Any]:
    kind = (record.get("inference") or {}) if isinstance(record.get("inference"), dict) else {}
    if kind.get("framework") not in (None, "frequentist"):
        raise TypedResultError(f"the record holds {kind['framework']} inference (interval: {kind.get('interval')}, prior: {kind.get('prior')}, engine: "
                               f"{kind.get('engine')}), which this version cannot read. It is kept unchanged in the project and is not used")
    if record.get("origin") not in ("at_fit", "migrated"):
        raise TypedResultError(f"stored typed record has origin {record.get('origin')!r}")
    if record.get("test_id") is not None and record["test_id"] != test_identity(result, str(record.get("config_id"))):
        raise TypedResultError("stored typed record does not match its result's request and data identity (stale)")
    fresh = typed_record(result, origin=record["origin"])
    if record.get("config_id") != fresh.get("config_id"):
        raise TypedResultError("stored typed record was made under another statistical configuration "
                               f"({record.get('config_id')!r}, the result reads as {fresh.get('config_id')!r})")
    meta = {"": ("registry_version", "feature_status", "limitations"), "engine": ("native_call",),
            **ext_kinds()[result.kind].metadata}
    if _canonical_json(_facts(record, meta)) != _canonical_json(_facts(fresh, meta)):
        raise TypedResultError("stored typed record differs from its result (edited or stale record)")
    return fresh


_EFFECT_04 = ("measure", "estimand", "denominator", "orientation", "null", "estimate", "ci")
_CI_04 = ("low", "high", "level", "sides", "method", "status", "method_label")


def _as_schema_06(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.6 projection of a fresh record (AUD13-03): 0.6 assessment items had no package, an n only where the
    check carried its own, and the builder's residual-normality / slope rows typed as diagnostics; hypotheses had no
    reported degenerate p, within-contrast count or sphericity flag."""
    import copy

    out = copy.deepcopy(_drop_08(rec))
    out["schema"] = SCHEMA_06
    for x in out.get("assessment") or []:
        x.pop("package", None)
        if x.pop("n_source", None) == "fit":
            x["n"] = None
        if x.pop("source", None) == "builder" and x.get("kind") == "assumption":
            x["kind"] = "diagnostic"
    for h in out.get("hypotheses") or []:
        for k in ("p_reported", "within_df", "sphericity"):
            h.pop(k, None)
    return out


def schema_projections(schema: str) -> tuple[Any, ...]:
    """The readers of a stored schema: identity for the current one; for every OLDER readable schema an explicit
    projection per known layout (AUD18-01: a readable schema without an explicit reader is refused, never read as if it
    were the current layout)."""
    if schema == TYPED_SCHEMA:
        return (lambda r: r,)
    table = {SCHEMA_04: (_as_schema_04,), SCHEMA_05: (_as_schema_05,),
             SCHEMA_06: (_as_schema_06, _as_schema_06_577908e), SCHEMA_07: (_as_schema_07,), SCHEMA_08: (_as_schema_08,),
             SCHEMA_09: (_as_schema_09,), SCHEMA_010: (_as_schema_010,)}
    if schema not in table:
        raise TypedResultError(f"stored typed record schema {schema!r} has no reader in this version")
    return table[schema]


_KINDS_09 = ("lm_robust", "boot_mean", "boot_paired", "boot_two_group")   # first typed in 0.9
_KINDS_010 = ("assoc_table", "assoc_2x2")                                   # first typed in 0.10 (beta.2, B2-INT-01)


def _has_adjusted_residuals(result: AnalysisResult) -> bool:
    from statexplore.core.typed_adapters import ADJ_RESID_TABLE

    return result.kind == "assoc_table" and any(t.name == ADJ_RESID_TABLE for t in result.tables)


def _as_schema_010(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.10 projection (fde7ec8 ... beta.2 8f8621a): 0.11 only added `descriptives.adjusted_residuals` to assoc_table
    records; verify_stored refuses a 0.10 record of a result that has the residual table (0.10 never wrote one), so the
    0.10 record of a historical result is the 0.11 record without that key. Every other kind is unchanged."""
    import copy

    out = copy.deepcopy(rec)
    out["schema"] = SCHEMA_010
    d = out.get("descriptives")
    if out.get("production_key") == "assoc_table" and isinstance(d, dict):
        d.pop("adjusted_residuals", None)
    return out


def _pi_screens(rec: dict[str, Any], keep_recorded: bool) -> dict[str, Any]:
    """A copy of `rec` without the 0.10 prediction-interval `status` / `review` keys; `keep_recorded` keeps them where
    the result recorded the screens (status not None), as 0.9 records of alpha.5 have them."""
    import copy

    out = copy.deepcopy(rec)
    pr = out.get("predictions")
    if isinstance(pr, dict):
        for row in pr.get("rows") or []:
            pi = row.get("prediction_interval") if isinstance(row, dict) else None
            if isinstance(pi, dict) and not (keep_recorded and pi.get("status") is not None):
                pi.pop("status", None)
                pi.pop("review", None)
    return out


def _as_schema_09(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.9 projection. 0.9 was written with two layouts under one label (EXT-A5-03): 3fe9a94 ... alpha.4 had no
    prediction-interval screens (and no result of theirs records them), v1.4.0-alpha.5 added `status` / `review`
    exactly when the result recorded the per-point screens (pi_status column). Both are this one exact rule: the keys
    are present iff the result recorded the screens. A 0.9 record that omits screens its result recorded is refused."""
    return {**_pi_screens(rec, True), "schema": SCHEMA_09}


def _as_schema_08(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.8 projection (af23913 ... 2632260): 0.9 only added kinds (verify_stored refuses an older record of one of
    them); the layout of every kind 0.8 typed is unchanged (no prediction-interval screens)."""
    return {**_pi_screens(rec, False), "schema": SCHEMA_08}


def _drop_08(rec: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in _pi_screens(rec, False).items() if k != "mauchly_method"}
    return out


def _as_schema_07(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.7 projection (b01506e / 686c4a6): no mauchly_method field."""
    out = _drop_08(rec)
    out["schema"] = SCHEMA_07
    return out


def _as_schema_06_577908e(rec: dict[str, Any]) -> dict[str, Any]:
    """The second 0.6 layout (AUD12-05 fields, written by 577908e): items already carried package, fit-level n and
    assumption kinds, hypotheses p_reported; only the b01506e markers and the AUD13 hypothesis fields are absent."""
    import copy

    out = copy.deepcopy(_drop_08(rec))
    out["schema"] = SCHEMA_06
    for x in out.get("assessment") or []:
        x.pop("n_source", None)
        x.pop("source", None)
    for h in out.get("hypotheses") or []:
        h.pop("within_df", None)
        h.pop("sphericity", None)
    return out


def _as_schema_05(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.5 projection of a fresh record (AUD12-02): everything typed after 0.5 is removed and the values 0.5
    recorded differently are restored -- no assessment, no conditional-slope hypotheses / effects (c645ffd), no
    prediction-interval assumption statuses (AUD10-07), and a degenerate test's p as 0.5 stored it (the reported p
    with its log10, AUD10-04)."""
    import copy

    out = copy.deepcopy({k: v for k, v in _pi_screens(rec, False).items() if k not in ("assessment", "mauchly_method")})
    out["schema"] = SCHEMA_05
    out["hypotheses"] = [h for h in out.get("hypotheses") or [] if not str(h.get("key", "")).startswith("slope:")]
    for h in out["hypotheses"]:
        h.pop("within_df", None)
        h.pop("sphericity", None)
    out["effects"] = [e for e in out.get("effects") or [] if e.get("effect_id") != "coef.conditional_slope"]
    if isinstance(out.get("predictions"), dict):
        out["predictions"].pop("pi_assumptions", None)
    for h in out["hypotheses"]:
        if h.get("status") == "degenerate" and "p_reported" in h:
            p = h.pop("p_reported")
            h.pop("p_raw_status", None)
            h["p_raw"] = p
            h["log10_p"] = ({"value": None, "status": "unavailable", "reason": "", "source": ""} if not p else
                            {"value": tm.log10(p), "status": "ok", "reason": "", "source": "log10(p)"})
    return out


def _as_schema_04(rec: dict[str, Any]) -> dict[str, Any]:
    """The 0.4 projection of a fresh record (versioned reader): 0.4 existed for C01-C04 only and typed each effect
    without the W1.06 library fields."""
    import copy

    if rec.get("capability_id") not in ("C01", "C02", "C03", "C04"):
        raise TypedResultError(f"a {SCHEMA_04} record can only belong to C01-C04")
    out = copy.deepcopy({k: v for k, v in _pi_screens(rec, False).items() if k not in ("assessment", "mauchly_method")})
    out["schema"] = SCHEMA_04
    out["effects"] = [{**{k: e[k] for k in _EFFECT_04 if k != "ci"}, "ci": {k: e["ci"].get(k) for k in _CI_04}}
                      for e in out.get("effects") or []]
    return out


# Registry-sourced DESCRIPTIONS copied into a record (wording, feature / interval status, method text). They are
# metadata of the registry version, not facts of the result: a wording edit or a status promotion must never make a
# genuine stored record "edited or stale" (W1-AUD-03). Everything else -- numbers, counts, labels from the result,
# identities, configuration, status -- is compared exactly.
_METADATA = {"": ("registry_version", "feature_status", "limitations"), "engine": ("native_call",),
             "sample": ("policy",),
             "estimand": ("quantity", "orientation", "interval", "ss_type", "covariates", "correction", "model"),
             "contrast": ("type", "orientation", "coding"),
             "hypotheses": ("label", "correction", "reason", "p_raw_status"), "hypotheses.distribution": ("rule",), "hypotheses.difference_from_null": ("quantity",),
             "effects": ("estimand", "denominator", "orientation", "hypothesis", "scale", "correction", "notes",
                         "library_version", "definition_version", "reason"),
             "effects.ci": ("method", "status", "scale", "reason", "adjustment"),
             "diagnostics": ("algorithm", "interpretation"), "hypotheses.ci": ("method",),
             "hypotheses.family": ("scope",), "families": ("scope",), "hypotheses.corrections.huynh_feldt": ("note",),
             "hypotheses.log10_p": ("reason", "source"),
             "assessment": ("check", "algorithm", "rule", "reason", "limitations"),
             "predictions.rows.mean_ci": ("type",), "predictions.rows.prediction_interval": ("type",),
             # C23 (0.11): the texts describe the quantity; status, values, orientation and undefined cells are facts
             "descriptives.adjusted_residuals": ("quantity", "formula", "native_call", "distinct_from",
                                                 "continuity_correction", "reason"),
             "descriptives.adjusted_residuals.unavailable": ("reason",)}


def _facts(rec: Any, metadata: dict[str, tuple[str, ...]] | None = None) -> Any:
    import copy

    out = copy.deepcopy(rec)
    meta = _METADATA if metadata is None else metadata

    def strip(obj: Any, path: str) -> None:
        if isinstance(obj, list):
            for x in obj:
                strip(x, path)
            return
        if not isinstance(obj, dict):
            return
        for k in meta.get(path, ()):
            obj.pop(k, None)
        for k, v in obj.items():
            strip(v, f"{path}.{k}" if path else k)

    strip(out, "")
    return out


def resolve(result: AnalysisResult, stored: Any = None) -> tuple[dict[str, Any] | None, str]:
    """(record, how) for display / export. `how` is "stored", "migrated" (derived now for a result that has no stored
    record; labelled, never presented as created at fit time) or the reason no record is available."""
    if stored is not None:
        try:
            return verify_stored(stored, result), "stored"
        except TypedResultError as e:
            return None, f"stored typed record refused: {e}"
    if not typeable(result.kind):
        return None, f"{result.kind}: no typed adapter yet"
    try:
        return typed_record(result, origin="migrated"), "migrated"
    except TypedResultError as e:
        return None, str(e)
