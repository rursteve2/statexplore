"""Exact fit / sample / result binding verifier (EXT-A4-07), shared by the Visualization Studio, model transfer and
export.

A consumer that takes a stored result (to draw it, transfer its model or export it) must first prove that it is
looking at exactly the fit it claims, on exactly the sample it claims, with exactly the data identity it was computed
from. `verify_result` performs that proof and returns a `BindingVerdict`:

  verified      every check below passed;
  mismatch      a recorded identity contradicts another one (a stale, edited or swapped binding): REJECT;
  unverifiable  something required is not recorded (a historical result, an older identity schema): the consumer must
                not present it as verified (Studio / transfer refuse; a results-only export labels it).

Checks (each one listed in `checked` when it was actually performed):
  1. result integrity: result id present; the recorded analysis provenance (data content / view identity, identity
     schema, script SHA-256) exists, uses the CURRENT identity schema and matches the result's own script;
  2. sample: the analysed-row fingerprint of the result (sample-flow row SHA-256, else the fit's row fingerprint)
     exists, and the stored plot data (if any) is bound to this result id and to these rows;
  3. fit identity (`origin_identity`): the fingerprints the consumer expects (e.g. an AMD candidate row: rows,
     response, design, groups, n) equal the fit's own fingerprints (`values["identity"]`);
  4. consumer binding (`binding`, made earlier by `result_binding`): every field equals the binding derived from the
     result now - a binding saved for another result, an older revision or other rows is a mismatch;
  5. data (`dataset`): the dataset's content and view identity equal the identities recorded at fit time.

API (stable for other workstreams):
  result_binding(result) -> dict                  the binding a consumer stores with what it derived from `result`
  verify_result(result, *, binding=None, dataset=None, origin_identity=None) -> BindingVerdict
  BindingVerdict.ok / .status / .problems / .checked / .text()
  require_verified(result, **kw) -> BindingVerdict   raises BindingError unless verified
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

BINDING_SCHEMA = 1
_FIT_PARTS = ("rows", "response", "design", "groups")
_BINDING_FIELDS = ("binding_schema", "result_id", "result_kind", "rows", "fit_identity", "content_id", "view_id",
                   "identity_schema", "script_sha256", "n_used")


class BindingError(ValueError):
    """The result's binding is not verified (mismatch or unverifiable); the message states why."""


@dataclass
class BindingVerdict:
    status: str                                     # verified | mismatch | unverifiable
    problems: list[str] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "verified"

    def text(self) -> str:
        if self.ok:
            return "Verified binding: " + "; ".join(self.checked) + "."
        head = "Binding MISMATCH" if self.status == "mismatch" else "Binding unverifiable"
        return f"{head}: " + "; ".join(self.problems) + "."


def _values(result: Any) -> dict[str, Any]:
    v = getattr(result, "values", None)
    return v if isinstance(v, dict) else {}


def analysed_rows(result: Any) -> str | None:
    """The analysed-row fingerprint of a result: the sample-flow row SHA-256, else the fit's row fingerprint (the same
    rule the stored plot data is bound with, analysis.plots.bind)."""
    v = _values(result)
    flow = v.get("sample_flow") if isinstance(v.get("sample_flow"), dict) else {}
    ident = v.get("identity") if isinstance(v.get("identity"), dict) else {}
    return flow.get("row_positions_sha256") or ident.get("rows") or None


def _fit_identity(result: Any) -> dict[str, Any] | None:
    ident = _values(result).get("identity")
    if not isinstance(ident, dict) or not ident.get("rows"):
        return None
    out = {k: ident.get(k) for k in _FIT_PARTS}
    out["n"] = ident.get("n")
    return out


def _script_sha(result: Any) -> str:
    return hashlib.sha256((getattr(result, "script", "") or "").encode("utf-8")).hexdigest()


def result_binding(result: Any) -> dict[str, Any]:
    """The binding a consumer records with anything it derives from `result` (Studio payload, transferred model,
    export manifest). Compare it later with `verify_result(result, binding=...)`."""
    prov = _values(result).get("analysis_provenance") or {}
    return {"binding_schema": BINDING_SCHEMA, "result_id": getattr(result, "id", None),
            "result_kind": getattr(result, "kind", None), "rows": analysed_rows(result),
            "fit_identity": _fit_identity(result), "content_id": prov.get("content_id"),
            "view_id": prov.get("view_id"), "identity_schema": prov.get("identity_schema"),
            "script_sha256": prov.get("script_sha256"), "n_used": getattr(result, "n_used", None)}


def _canon(x: Any) -> Any:
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: _canon(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_canon(v) for v in x]
    return x


def verify_result(result: Any, *, binding: dict[str, Any] | None = None, dataset: Any = None,
                  origin_identity: dict[str, Any] | None = None) -> BindingVerdict:
    """Prove that `result` is exactly the fit / sample / data it claims to be (see the module text)."""
    from .identity import IDENTITY_SCHEMA, IdentityError, content_id, view_id

    bad: list[str] = []        # contradictions
    missing: list[str] = []    # not recorded
    done: list[str] = []
    rid = getattr(result, "id", None)
    if not rid:
        missing.append("the result has no id")
    v = _values(result)
    # 1. integrity of the recorded data identity
    prov = v.get("analysis_provenance") if isinstance(v.get("analysis_provenance"), dict) else {}
    if not prov.get("content_id") or not prov.get("view_id"):
        missing.append("no data identity was recorded at fit time (a historical result or a summary without a fit)")
    elif prov.get("identity_schema") != IDENTITY_SCHEMA:
        missing.append(f"the data identity uses identity schema {prov.get('identity_schema')!r}, not {IDENTITY_SCHEMA} "
                       "(historical: it cannot prove which rows were analysed)")
    else:
        if prov.get("script_sha256") and prov["script_sha256"] != _script_sha(result):
            bad.append("the result's script differs from the script recorded with its data identity")
        else:
            done.append(f"data identity recorded at fit time (schema {IDENTITY_SCHEMA})")
    # 2. sample + plot binding
    rows = analysed_rows(result)
    if not rows:
        missing.append("no analysed-row fingerprint is recorded")
    else:
        done.append("analysed-row fingerprint recorded")
    pd_ = v.get("plot_data") if isinstance(v.get("plot_data"), dict) else None
    if pd_ is not None and pd_.get("status") == "ok":
        b = pd_.get("binding")
        if not isinstance(b, dict):
            missing.append("the stored plot data carries no binding")
        elif b.get("result_id") != rid:
            bad.append(f"the stored plot data is bound to result {b.get('result_id')!r}, not {rid!r}")
        elif rows and b.get("rows") != rows:
            bad.append("the stored plot data is bound to other analysed rows")
        else:
            done.append("stored plot data bound to this result and its rows")
    # 3. the fit the consumer expects
    if origin_identity is not None:
        fit = _fit_identity(result)
        if not isinstance(origin_identity, dict) or not origin_identity.get("rows"):
            missing.append("the expected fit records no identity fingerprints")
        elif fit is None:
            missing.append("the result records no fit identity fingerprints")
        else:
            diffs = [k for k in _FIT_PARTS if origin_identity.get(k) and fit.get(k) != origin_identity.get(k)]
            diffs += [k for k in _FIT_PARTS if origin_identity.get(k) and not fit.get(k)]
            if origin_identity.get("n") is not None and fit.get("n") is not None and \
                    int(float(origin_identity["n"])) != int(float(fit["n"])):
                diffs.append("n")
            if diffs:
                bad.append("the fit differs from the expected fit in " + ", ".join(dict.fromkeys(diffs)))
            else:
                done.append("fit identity equals the expected fit (rows, outcome, design, grouping, n)")
    # 4. a binding stored earlier by the consumer
    if binding is not None:
        if not isinstance(binding, dict) or binding.get("binding_schema") != BINDING_SCHEMA \
                or set(binding) != set(_BINDING_FIELDS):
            missing.append("the stored binding is not a complete binding record of schema "
                           f"{BINDING_SCHEMA} (historical or malformed)")
        else:
            now = result_binding(result)
            diff = [k for k in _BINDING_FIELDS if _canon(binding.get(k)) != _canon(now.get(k))]
            if diff:
                bad.append("the stored binding does not match this result (" + ", ".join(diff) + ")")
            elif not binding.get("rows") or not binding.get("content_id"):
                missing.append("the stored binding records no rows or data identity")
            else:
                done.append("stored binding equals this result's binding")
    # 5. the data the consumer would use with it
    if dataset is not None and prov.get("content_id"):
        try:
            cid, vid = content_id(dataset), view_id(dataset)
        except IdentityError as e:
            missing.append(f"the current data have no verifiable identity ({e})")
        else:
            if cid != prov.get("content_id"):
                bad.append("the current data are not the data this result analysed (content identity differs)")
            elif vid != prov.get("view_id"):
                bad.append("the current data view (filters, holdout, derived variables, coding) is not the view this "
                           "result analysed")
            else:
                done.append("current data content and view equal those analysed")
    status = "mismatch" if bad else "unverifiable" if missing else "verified"
    return BindingVerdict(status, bad + missing, done)


def require_verified(result: Any, **kw: Any) -> BindingVerdict:
    verdict = verify_result(result, **kw)
    if not verdict.ok:
        raise BindingError(verdict.text())
    return verdict
