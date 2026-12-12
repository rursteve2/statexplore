"""Read the immutable recorded analysis specification of a stored result (contract 05 §2).

Everything here comes from the stored record: `result.inputs` (roles, options, filters, treatments), the recorded
snapshot of the analysed data view (`values.analysis_provenance.snapshot`: names, storage, measurement levels,
reference levels, derived variables, filters, holdout) and the exact recorded script (whose SHA-256 is part of the
provenance): its data-preparation section fixes the factor levels / labels / reference level that R actually used.
Current GUI controls, the current project metadata and free text are never read.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any


class RecordError(ValueError):
    """The record cannot be read faithfully (old / malformed / tampered); the caller answers NOT_AVAILABLE."""


# ---- R literal vectors as written by rbridge.codegen.r_str / r_num / r_vec ---------------------------------------

def _r_string(text: str, i: int) -> tuple[str, int]:
    assert text[i] == '"'
    out, i = [], i + 1
    while i < len(text):
        c = text[i]
        if c == '"':
            return "".join(out), i + 1
        if c == "\\":
            n = text[i + 1]
            if n in '\\"':
                out.append(n)
                i += 2
            elif n in "nrt":
                out.append({"n": "\n", "r": "\r", "t": "\t"}[n])
                i += 2
            elif n == "u":
                out.append(chr(int(text[i + 2:i + 6], 16)))
                i += 6
            elif n == "U" and text[i + 2] == "{":
                j = text.index("}", i)
                out.append(chr(int(text[i + 3:j], 16)))
                i = j + 1
            else:
                raise RecordError(f"unsupported escape \\{n} in recorded script")
        else:
            out.append(c)
            i += 1
    raise RecordError("unterminated string in recorded script")


def parse_r_vector(text: str) -> list[Any]:
    """Values of `c(...)` written by codegen (strings, numbers, NA_real_, Inf, TRUE/FALSE)."""
    text = text.strip()
    if not (text.startswith("c(") and text.endswith(")")):
        raise RecordError(f"not an R vector: {text[:40]!r}")
    body, i, out = text[2:-1], 0, []
    while i < len(body):
        c = body[i]
        if c in " ,":
            i += 1
        elif c == '"':
            s, i = _r_string(body, i)
            out.append(s)
        else:
            m = re.match(r"-?(?:Inf|NA_real_|TRUE|FALSE|\d+(?:\.\d*)?(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)", body[i:])
            if not m:
                raise RecordError(f"unexpected token in recorded vector: {body[i:i + 20]!r}")
            tok = m.group(0)
            out.append({"TRUE": True, "FALSE": False, "NA_real_": None, "Inf": float("inf"),
                        "-Inf": float("-inf")}.get(tok) if tok in ("TRUE", "FALSE", "NA_real_", "Inf", "-Inf")
                       else float(tok))
            i += len(tok)
    return out


_FACTOR = re.compile(r"^dat\$(v\d{3,}) <- factor\(dat\$\1, levels = (c\(.*\)), labels = (c\(.*\))\)$")
_RELEVEL = re.compile(r"^dat\$(v\d{3,}) <- stats::relevel\(dat\$\1, ref = (\".*\")\)$")
_NAMEL = re.compile(r"^\s+(v\d{3,}) = (\".*\"),?$")
_COLCL = re.compile(r"^\s+(v\d{3,}) = \"(numeric|character|integer)\",?$")
_DERIVED = re.compile(r"^dat\$(v\d{3,}) <- .*  # (\".*\")$")


@dataclass
class Var:
    name: str                       # original column name (immutable identity)
    alias: str                      # v001 ...
    display: str = ""
    storage: str = ""               # numeric | string | datetime
    measure: str = ""               # continuous | nominal | ordinal | binary ...
    codes: list[Any] = field(default_factory=list)      # factor codes in the recorded order (before relevel)
    labels: list[str] = field(default_factory=list)     # factor labels R used, same order
    reference: str | None = None    # label moved first by relevel()
    derived: str = ""               # description of a derived variable
    label: str = ""

    @property
    def categorical(self) -> bool:
        return bool(self.labels)

    @property
    def levels(self) -> list[str]:
        """Final R level order (relevel applied)."""
        if self.reference is not None and self.reference in self.labels:
            return [self.reference] + [x for x in self.labels if x != self.reference]
        return list(self.labels)


@dataclass
class RecordView:
    result: Any
    kind: str
    key: str                                  # production key (builder key, survey kind, mixed engine, ...)
    inputs: dict[str, Any]
    options: dict[str, Any]
    roles: dict[str, list[str]]               # slot -> original names (builder results)
    vars: dict[str, Var]                      # original name -> Var (every variable of the recorded view)
    by_alias: dict[str, Var]
    filters: list[str]
    derived: list[str]
    holdout: Any
    treatments: list[dict[str, Any]]
    n_used: int | None
    source_file: str
    script_verified: bool

    def var(self, name: str) -> Var:
        if name not in self.vars:
            raise RecordError(f"variable {name!r} is not in the recorded data view")
        return self.vars[name]

    def one(self, slot: str) -> str:
        v = self.roles.get(slot) or []
        if not v:
            raise RecordError(f"no variable recorded for {slot!r}")
        return v[0]

    def names(self, *slots: str) -> list[str]:
        out: list[str] = []
        for s in slots:
            for n in self.roles.get(s) or []:
                if n not in out:
                    out.append(n)
        return out

    def opt(self, key: str, default: Any = None) -> Any:
        return self.options.get(key, default)

    def name_of_alias(self, a: str) -> str:
        if a not in self.by_alias:
            raise RecordError(f"internal column {a} is not in the recorded data view")
        return self.by_alias[a].name


def _prepare_section(script: str) -> list[str]:
    i = script.find("# ---- StatExplore: data preparation ----")
    j = script.find("sx_result <- list(n_rows = nrow(dat), n_cols = ncol(dat))")
    if i < 0 or j < 0:
        raise RecordError("the recorded script has no StatExplore data-preparation section")
    return script[i:j].splitlines()


def read(result: Any) -> RecordView:
    """The RecordView of a stored result; RecordError when the record cannot be read faithfully."""
    script = getattr(result, "script", "") or ""
    values = getattr(result, "values", None) or {}
    inputs = dict(getattr(result, "inputs", None) or {})
    prov = values.get("analysis_provenance") or {}
    verified = bool(prov.get("script_sha256")) and hashlib.sha256(script.encode("utf-8")).hexdigest() == \
        prov.get("script_sha256")
    if prov.get("script_sha256") and not verified:
        raise RecordError("the recorded script differs from its recorded fingerprint (SHA-256): the record was changed")
    lines = _prepare_section(script)
    names: dict[str, str] = {}
    storage: dict[str, str] = {}
    vars_by_alias: dict[str, Var] = {}
    in_names = in_cc = False
    for ln in lines:
        if ln.startswith("sx_names <- c("):
            in_names = True
            continue
        if ln.startswith("  colClasses = c("):
            in_cc = True
            continue
        if in_names or in_cc:
            if ln.strip() == ")" or ln.strip() == "),":
                in_names = in_cc = False
                continue
        if in_names and (m := _NAMEL.match(ln)):
            names[m.group(1)] = parse_r_vector(f"c({m.group(2)})")[0]
        elif in_cc and (m := _COLCL.match(ln)):
            storage[m.group(1)] = m.group(2)
    snap = prov.get("snapshot") or {}
    snap_vars = {m["alias"]: m for m in snap.get("variables") or [] if isinstance(m, dict) and m.get("alias")}
    for a, disp in names.items():
        sv = snap_vars.get(a) or {}
        nm = sv.get("name")
        if nm is None:                       # no snapshot: the role inputs carry (name, alias)
            nm = _name_from_inputs(inputs, a) or disp
        vars_by_alias[a] = Var(name=nm, alias=a, display=disp, storage=sv.get("storage") or
                               {"numeric": "numeric", "character": "string", "integer": "numeric"}.get(storage.get(a, ""), ""),
                               measure=sv.get("measure", ""), label=sv.get("label", ""))
    derived = []
    for ln in lines:
        if m := _FACTOR.match(ln):
            v = vars_by_alias.get(m.group(1))
            if v is None:
                raise RecordError(f"factor line for unknown column {m.group(1)}")
            v.codes = parse_r_vector(m.group(2))
            v.labels = [str(x) for x in parse_r_vector(m.group(3))]
        elif m := _RELEVEL.match(ln):
            vars_by_alias[m.group(1)].reference = parse_r_vector(f"c({m.group(2)})")[0]
        elif m := _DERIVED.match(ln):
            if m.group(1) in vars_by_alias:
                d = parse_r_vector(f"c({m.group(2)})")[0]
                vars_by_alias[m.group(1)].derived = d
                derived.append(f"{vars_by_alias[m.group(1)].name} = {d}")
    by_name = {v.name: v for v in vars_by_alias.values()}
    roles: dict[str, list[str]] = {}
    for slot, items in (inputs.get("variables") or {}).items() if isinstance(inputs.get("variables"), dict) else ():
        roles[slot] = [it["name"] for it in items if isinstance(it, dict) and "name" in it]
    key = inputs.get("analysis") or getattr(result, "kind", "")
    src = ""
    m = re.search(r'^# Source file: (".*")$', "\n".join(lines), re.M)
    if m:
        src = parse_r_vector(f"c({m.group(1)})")[0]
    return RecordView(result=result, kind=getattr(result, "kind", ""), key=str(key), inputs=inputs,
                      options=dict(inputs.get("options") or {}), roles=roles, vars=by_name, by_alias=vars_by_alias,
                      filters=[str(f) for f in inputs.get("filters") or []], derived=derived,
                      holdout=snap.get("holdout"), treatments=list(inputs.get("treatments") or []),
                      n_used=getattr(result, "n_used", None), source_file=src or snap.get("source_file", ""),
                      script_verified=verified)


def _name_from_inputs(inputs: dict[str, Any], a: str) -> str | None:
    for items in (inputs.get("variables") or {}).values() if isinstance(inputs.get("variables"), dict) else ():
        for it in items:
            if isinstance(it, dict) and it.get("alias") == a:
                return it.get("name")
    return None
