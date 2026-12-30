"""v1.8.0: which fields of a meta-analysis leave the program.

`redact` turns a result contract into the contract that an export may see. Every exported file, the R code included, is
made from that contract only, so a field that the user left out cannot reach a file by another way. The choice is stored
with the project (`project.settings`).
"""
from __future__ import annotations

import copy
import re
from typing import Any, Iterable

KEY = "meta_export_fields"
# field -> (label in the preview, selected at first). The program's own numbers are not listed: they are the result.
FIELDS: dict[str, tuple[str, bool]] = {
    "study": ("Study names (otherwise: row numbers)", True),
    "cohort": ("Cohort identifiers", False),
    "report": ("Report / publication identifiers", False),
    "arm_t": ("Arm identifiers, intervention", False),
    "arm_c": ("Arm identifiers, comparison", False),
    "outcome": ("Outcome column", False),
    "time": ("Time column", False),
    "design": ("Design column", False),
    "adjustment": ("Adjustment column", False),
    "risk_of_bias": ("Risk of bias column", False),
    "note": ("Study notes", False),
    "moderator": ("Moderator values and the moderator analysis", True),
    "question": ("Research question", True),
    "reasons": ("Your reasons for decisions, names of comparison sets", True),
    "free_notes": ("Free notes of the synthesis", False),
}
ROW_FIELDS = ("cohort", "report", "arm_t", "arm_c", "outcome", "time", "design", "adjustment", "risk_of_bias", "note")
_IDENTIFYING = ("study", "cohort", "report", "arm_t", "arm_c", "risk_of_bias", "note")
REMOVED = "[removed]"
NOT_EXPORTED = "reason not exported"


def default_fields() -> tuple[str, ...]:
    return tuple(k for k, (_l, on) in FIELDS.items() if on)


def checked(fields: Iterable[str]) -> tuple[str, ...]:
    f = set(fields)
    if f - set(FIELDS):
        raise ValueError(f"unknown export field {sorted(f - set(FIELDS))}")
    return tuple(k for k in FIELDS if k in f)


def fields_of(project: Any) -> tuple[str, ...]:
    """The stored choice of the project, or the first choice."""
    v = (getattr(project, "settings", None) or {}).get(KEY)
    return default_fields() if v is None else checked(x for x in v if x in FIELDS)


def set_fields(project: Any, fields: Iterable[str]) -> tuple[str, ...]:
    f = checked(fields)
    project.settings[KEY] = list(f)
    return f


def _hidden(c: dict[str, Any], fields: tuple[str, ...]) -> list[str]:
    """Texts of identifying fields that were left out, longest first; not a text that a selected field also has."""
    out, shown = set(), set()
    for x in c.get("studies") or []:
        vals = {**(x.get("ids") or {}), "study": x["label"]}
        for role, v in vals.items():
            v = str(v or "").strip()
            if role in _IDENTIFYING and len(v) > 1 and not re.fullmatch(r"\d{1,3}", v):
                (shown if role in fields else out).add(v)
    syn = c.get("synthesis") or {}                 # study names noted with a decision; the row may be gone
    noted = {d.get("label") for d in syn.get("decisions") or []}
    noted |= {x for s in syn.get("exclusion_sets") or [] for x in s.get("labels") or []}
    noted |= {x for s in syn.get("local_arms") or [] for x in s.get("studies") or []}
    if "study" not in fields:
        out |= {v for v in noted if v and len(v) > 1 and not re.fullmatch(r"\d{1,3}", v)}
    return sorted(out - shown, key=lambda v: (-len(v), v))


def _scrubber(c: dict[str, Any], fields: tuple[str, ...]):
    pats = [re.compile(r"(?<!\w)" + re.escape(v) + r"(?!\w)", re.I) for v in _hidden(c, fields)]

    def scrub(text: Any) -> str:
        t = str(text or "")
        for p in pats:
            t = p.sub(REMOVED, t)
        return t

    return scrub


def redact(contract: dict[str, Any], fields: Iterable[str]) -> dict[str, Any]:
    """A new contract that holds only the selected fields. The numbers are unchanged.

    - Without study names every study is "Row n" (n = row of the imported table), the same in all files.
    - Without the moderator the whole moderator analysis is left out (`moderator_left_out` says so).
    - A left-out identifier is also removed from the user's own texts (reasons, question, notes)."""
    f = checked(fields)
    c = copy.deepcopy(contract)
    scrub = _scrubber(c, f)
    c["export_fields"] = list(f)
    c["moderator_left_out"] = False
    syn = c["synthesis"]
    names = {}
    for x in c.get("studies") or []:
        if "study" not in f:
            x["label"] = f"Row {x['row']}"
        names[x["row"]] = x["label"]
        x["ids"] = {k: v for k, v in (x.get("ids") or {}).items() if k in f and k != "study"}
        if "moderator" not in f:
            x["moderator"] = None
        if x.get("reason_id") == "user":
            x["reason"] = scrub(x["reason"]) if "reasons" in f else NOT_EXPORTED
    if not {"study", *ROW_FIELDS, "moderator"} <= set(f):             # findings quote labels and identifiers
        for i in c.get("issues") or []:
            i["detail"] = ("rows " + ", ".join(str(r) for r in i["rows"][:20])) if i.get("rows") else ""
        ref = c.get("refusal")
        if ref and ref.get("detail"):
            rows = (ref.get("facts") or {}).get("rows")
            ref["detail"] = "rows " + ", ".join(str(r) for r in rows[:20]) if rows else \
                "" if ref["id"] == "meta.decision.unknown" else scrub(ref["detail"])
    # ---- the definition
    keep_mod = "moderator" in f
    syn["columns"] = {r: (n if r == "moderator" else r) for r, n in syn["columns"].items()
                      if r not in FIELDS or r in f or r == "study"}
    syn["question"] = {k: scrub(v) for k, v in syn["question"].items()} if "question" in f else {}
    syn["notes"] = scrub(syn["notes"]) if "free_notes" in f else ""
    if "design" not in f:
        syn["design_classes"] = {}
    for i, x in enumerate(syn.get("local_arms") or [], 1):                   # named after an arm and studies
        x["name"] = x["name"] if "arm_t" in f and "arm_c" in f else f"group {i}"
        x["reason"] = scrub(x["reason"]) if "reasons" in f else NOT_EXPORTED
        x["studies"] = list(x["studies"]) if "study" in f else ["not exported"]
    for k in ("reports_independent", "time_reason", "adjustment_reason"):
        if syn.get(k):
            syn[k] = scrub(syn[k]) if "reasons" in f else NOT_EXPORTED
    for d in syn["decisions"]:
        d["reason"] = scrub(d["reason"]) if "reasons" in f else NOT_EXPORTED
        d["label"] = d.get("label", "") if "study" in f else ""
    sets, was = {}, {}
    for i, s in enumerate(syn["exclusion_sets"], 1):
        s["name"] = scrub(s["name"]) if "reasons" in f else f"Comparison set {i}"
        was[f"set{i}"] = s["reason"]
        s["reason"] = scrub(s["reason"]) if "reasons" in f else NOT_EXPORTED
        s["labels"] = list(s.get("labels") or []) if "study" in f else []
        sets[f"set{i}"] = s
    if len({s["name"] for s in sets.values()}) < len(sets):           # equal after removal of an identifier
        for i, s in enumerate(sets.values(), 1):
            s["name"] = f"{s['name']} ({i})"
    if not keep_mod:
        c["moderator_left_out"] = syn["moderator_type"] != "none"
        syn.update(moderator_type="none", moderator_reference="", moderator_center=0.0)
        c["moderator"] = {"kind": "none", "rows": [], "left_out": [], "groups": [], "group_k": {}, "needed": 0,
                          "test": False, "withheld": []}
        c.update(groups=[], regression=None)
        c["issues"] = [i for i in c.get("issues") or [] if not i["id"].startswith("meta.mod.")]
    # ---- results that repeat names
    for x in c.get("compare") or []:
        if x["id"] in sets:
            s = sets[x["id"]]
            x["name"], x["reason"] = s["name"], s["reason"] + x["reason"][len(was[x["id"]]):]     # + the program's own remarks
    for x in (c.get("leave_one_out") or {}).get("fits") or []:
        x["label"] = names[x["row"]]
    return c


def hidden_columns(contract: dict[str, Any], fields: Iterable[str]) -> set[str]:
    """Dataset column names of the fields that were left out."""
    f = set(fields)
    return {n for r, n in contract["synthesis"]["columns"].items() if r in FIELDS and r not in f and n}
