"""Exact fit / sample / result binding verifier (EXT-A4-07), shared by the Visualization Studio, model transfer,
AMD Visualize Model, export and the survey / validation table routes.

A consumer that takes a stored result (to draw it, transfer its model or export a runnable reproduction of it) must
first prove that it is looking at exactly the fit it claims, on exactly the sample it claims, with exactly the data
identity it was computed from. `verify_result` performs that proof and returns a `BindingVerdict`:

  verified      every check below passed AND every identity it needs was present;
  mismatch      a recorded identity contradicts another one (a stale, edited or swapped binding): REJECT;
  unverifiable  something required is not recorded (a historical result, an older identity schema, a result without a
                script fingerprint, an incomplete binding): the consumer must not present it as verified and must not
                grant verified-only operations (Studio drawing / transfer / Visualize Model refuse or offer a new fit; a
                results-only export labels it and writes no runnable reproduction). The result itself still loads and
                displays unchanged.

Contract (alpha.6, EXT-A4-07 reopened). `verified` is returned only when ALL of the following are present and exact;
absence is never treated as agreement:
  1. result integrity: result id; the analysis provenance recorded at fit time has data content AND view identity in
     the CURRENT identity schema, and a PRESENT script SHA-256 equal to the SHA-256 of the result's own script
     (missing script fingerprint -> unverifiable; a different one -> mismatch);
  2. sample: the analysed-row fingerprint (sample-flow row SHA-256, else the fit's row fingerprint) and the analysed
     n (`n_used`, else the fit identity's n) are recorded; stored plot data with status "ok" carries a binding whose
     result id and rows equal this result's (both required) and whose n equals `n_used` (required);
  3. fit identity (`origin_identity`): the expected fingerprints (e.g. an AMD candidate row: rows, response, design,
     groups, n) all exist in the fit's own fingerprints (`values["identity"]`) and are equal; an expected part the fit
     does not record (including n) is unverifiable;
  4. consumer binding (`binding`, made earlier by `result_binding`): a complete record of schema BINDING_SCHEMA whose
     every field equals the binding derived from the result now, with non-empty rows, data identity, identity schema
     and script fingerprint;
  5. data (`dataset`): the dataset's content and view identity equal the identities recorded at fit time;
  6. sample metadata (`sample`, made earlier by `sample_metadata`): the complete expected sample record (n, rows, fit
     identity, data content / view identity, identity schema, partition identity) equals the result's; missing n /
     rows / data identity in the expected record is unverifiable. `partition` is `values["partition_identity"]` when
     a result records its row -> partition / fold assignment fingerprint (None otherwise; equality is still exact).
Checks 3-6 run only when the consumer passes the corresponding argument; each performed check adds exactly one entry
to `checked` (the count for a given call shape is stable: 3 without optional arguments when plot data exist).

API (stable for other workstreams; keyword arguments are only ever added):
  result_binding(result) -> dict                  the binding a consumer stores with what it derived from `result`
  sample_metadata(result) -> dict                 the sample record a table / payload consumer stores (check 6)
  verify_result(result, *, binding=None, dataset=None, origin_identity=None, sample=None) -> BindingVerdict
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
SAMPLE_SCHEMA = 1
_SAMPLE_FIELDS = ("sample_schema", "n", "rows", "fit_identity", "content_id", "view_id", "identity_schema", "partition")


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


def partition_identity(result: Any) -> Any:
    """The row -> partition / fold assignment fingerprint a result records (`values["partition_identity"]`), or None."""
    return _values(result).get("partition_identity")


def analysed_n(result: Any) -> Any:
    """The analysed n of a result: `n_used`, else the fit identity's n (None when neither is recorded)."""
    n = getattr(result, "n_used", None)
    if n is None:
        ident = _values(result).get("identity")
        n = ident.get("n") if isinstance(ident, dict) else None
    return n


def sample_metadata(result: Any) -> dict[str, Any]:
    """The complete sample record a consumer stores with a table / payload it derives from `result` (check 6)."""
    prov = _values(result).get("analysis_provenance")
    prov = prov if isinstance(prov, dict) else {}
    return {"sample_schema": SAMPLE_SCHEMA, "n": analysed_n(result), "rows": analysed_rows(result),
            "fit_identity": _fit_identity(result), "content_id": prov.get("content_id"), "view_id": prov.get("view_id"),
            "identity_schema": prov.get("identity_schema"), "partition": partition_identity(result)}


def _canon(x: Any) -> Any:
    if isinstance(x, bool):
        return x
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: _canon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_canon(v) for v in x]
    return x


def _same_n(a: Any, b: Any) -> bool:
    """Exact equality of two recorded counts (3 == 3.0; 3 != 3.5; non-numeric only if identical)."""
    return _canon(a) == _canon(b)


def verify_result(result: Any, *, binding: dict[str, Any] | None = None, dataset: Any = None,
                  origin_identity: dict[str, Any] | None = None,
                  sample: dict[str, Any] | None = None) -> BindingVerdict:
    """Prove that `result` is exactly the fit / sample / data it claims to be (see the module text). Absence of any
    required identity gives `unverifiable`, never `verified`."""
    from .identity import IDENTITY_SCHEMA, IdentityError, content_id, view_id

    bad: list[str] = []        # contradictions
    missing: list[str] = []    # not recorded
    done: list[str] = []
    rid = getattr(result, "id", None)
    if not rid:
        missing.append("the result has no id")
    v = _values(result)
    # 1. integrity of the recorded data identity and the exact script fingerprint
    prov = v.get("analysis_provenance") if isinstance(v.get("analysis_provenance"), dict) else {}
    if not prov.get("content_id") or not prov.get("view_id"):
        missing.append("no data identity was recorded at fit time (a historical result or a summary without a fit)")
    elif prov.get("identity_schema") != IDENTITY_SCHEMA:
        missing.append(f"the data identity uses identity schema {prov.get('identity_schema')!r}, not {IDENTITY_SCHEMA} "
                       "(historical: it cannot prove which rows were analysed)")
    elif not isinstance(prov.get("script_sha256"), str) or not prov.get("script_sha256"):
        missing.append("no script fingerprint (SHA-256) was recorded with the data identity: the code that produced "
                       "this result cannot be proven")
    elif prov["script_sha256"] != _script_sha(result):
        bad.append("the result's script differs from the script recorded with its data identity")
    else:
        done.append(f"data identity and exact script fingerprint recorded at fit time (schema {IDENTITY_SCHEMA})")
    # 2. sample + plot binding
    rows = analysed_rows(result)
    n_used = getattr(result, "n_used", None)
    if not rows:
        missing.append("no analysed-row fingerprint is recorded")
    elif analysed_n(result) is None:
        missing.append("no analysed n is recorded")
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
        elif not b.get("rows"):
            missing.append("the stored plot data binding records no analysed rows")
        elif pd_.get("n") is None or n_used is None:
            missing.append("the stored plot data or the result records no n")
        elif not _same_n(pd_.get("n"), n_used):
            bad.append(f"the stored plot data has n {pd_.get('n')!r}, the result used {n_used!r}")
        else:
            done.append("stored plot data bound to this result, its rows and n")
    # 3. the fit the consumer expects
    if origin_identity is not None:
        fit = _fit_identity(result)
        if not isinstance(origin_identity, dict) or not origin_identity.get("rows"):
            missing.append("the expected fit records no identity fingerprints")
        elif fit is None:
            missing.append("the result records no fit identity fingerprints")
        else:
            diffs = [k for k in _FIT_PARTS if origin_identity.get(k) and fit.get(k)
                     and fit.get(k) != origin_identity.get(k)]
            if origin_identity.get("n") is not None and fit.get("n") is not None and \
                    not _same_n(origin_identity["n"], fit["n"]):
                diffs.append("n")
            absent = [k for k in _FIT_PARTS if origin_identity.get(k) and not fit.get(k)]
            if origin_identity.get("n") is not None and fit.get("n") is None:
                absent.append("n")
            if diffs:
                bad.append("the fit differs from the expected fit in " + ", ".join(dict.fromkeys(diffs)))
            elif absent:
                missing.append("the result's fit identity does not record " + ", ".join(absent)
                               + " (expected by the consumer)")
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
            elif not all(binding.get(k) for k in ("result_id", "rows", "content_id", "view_id", "identity_schema",
                                                  "script_sha256")) or binding.get("n_used") is None:
                missing.append("the stored binding records no rows, n, data identity or script fingerprint")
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
    elif dataset is not None:
        missing.append("the current data cannot be compared: no data identity was recorded at fit time")
    # 6. the complete sample metadata a table / payload consumer recorded earlier
    if sample is not None:
        if not isinstance(sample, dict) or sample.get("sample_schema") != SAMPLE_SCHEMA \
                or set(sample) != set(_SAMPLE_FIELDS):
            missing.append(f"the expected sample metadata is not a complete sample record of schema {SAMPLE_SCHEMA}")
        else:
            now = sample_metadata(result)
            diff = [k for k in _SAMPLE_FIELDS if _canon(sample.get(k)) != _canon(now.get(k))]
            if diff:
                bad.append("the sample differs from the expected sample metadata (" + ", ".join(diff) + ")")
            elif sample.get("n") is None or not all(sample.get(k) for k in ("rows", "content_id", "view_id")):
                missing.append("the expected sample metadata records no n, analysed rows or data identity")
            else:
                done.append("sample metadata (n, rows, fit / data / partition identity) equal the expected sample")
    status = "mismatch" if bad else "unverifiable" if missing else "verified"
    return BindingVerdict(status, bad + missing, done)


def require_verified(result: Any, **kw: Any) -> BindingVerdict:
    verdict = verify_result(result, **kw)
    if not verdict.ok:
        raise BindingError(verdict.text())
    return verdict
