"""Saved syntheses of a project: definition, undo history and the link to the current fit. Any change of the definition or
of the data makes a fit out of date; an out-of-date result cannot be exported as current."""
from __future__ import annotations

import math
import re
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from ..sem.binding import data_identity
from .model import ENGINE_PIN, Synthesis
from .refusals import MetaRefused, lookup

SLOT_SCHEMA, STORE_SCHEMA, MAX_UNDO = "sx-meta-slot/1", "sx-project-v180/1", 50


def contract(result: Any) -> dict[str, Any]:
    c = (getattr(result, "values", None) or {}).get("meta")
    if not isinstance(c, dict) or "synthesis" not in c:
        raise MetaRefused("meta.state.mismatch", "not a meta-analysis result")
    return c


def readable(result: Any) -> str:
    """"" when the stored result can be shown, else the reason. Stored files can be damaged or edited: every number is checked
    and every table is built once, so a page never shows half of a result."""
    try:
        c = contract(result)
        Synthesis.from_dict(c["synthesis"])
        if c["state"] not in ("fitted", "single"):
            return "" if c["state"] in ("refused", "withheld") and c["refusal"]["reason"] else "unknown state"
        todo = [c]
        while todo:
            x = todo.pop()
            if isinstance(x, float) and not math.isfinite(x):
                return "a number is missing or not finite"
            todo += x.values() if isinstance(x, dict) else x if isinstance(x, (list, tuple)) else ()
        need = c["main"] if c["state"] == "fitted" else c["single"]
        if not all(isinstance(need[k], (int, float)) for k in ("estimate", "se_used", "low", "high")):
            return "the estimate or its interval is missing"
        from .report import tables, warnings_of

        tables(c), warnings_of(c)
    except MetaRefused as e:
        return e.reason + (f": {e.detail}" if e.detail else "")
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return "parts of the result are missing or damaged"
    return ""


@dataclass(frozen=True)
class Status:
    state: str                                       # unfitted | current | stale
    reasons: tuple[str, ...] = ()

    @property
    def current(self) -> bool:
        return self.state == "current"


_HELD: OrderedDict[tuple[str, str, str], str] = OrderedDict()  # (definition, data view, written decimals) -> held_now


def held_now(syn: Synthesis, ds: Any, view_id: str) -> str:
    """"" when the input check of this version lets the analysis run, else why not. A result of 1.8.0 can rest on input that is
    held now (one group of participants in two rows, assumed decimals of an interval): it stays readable, but is not current.
    The text goes into code views and plots, so it holds no names of studies or groups."""
    from ...core.cell_decimals import records
    from . import check

    written = records(ds)                                                        # not part of the view identity
    key = (syn.model_hash(), view_id, repr([written.get(syn.columns.get(r, "")) for r in ("yi", "ci_low", "ci_high")]))
    if key not in _HELD:
        try:
            ck = check.run(ds, syn)
            why = "; ".join(dict.fromkeys(lookup(i.rid).reason for i in ck.blockers()))
        except MetaRefused as e:
            why = e.reason
        _HELD[key] = why
        while len(_HELD) > 64:
            _HELD.popitem(last=False)
    _HELD.move_to_end(key)
    return _HELD[key]


def _changes(c: dict[str, Any], syn: Synthesis, ds: Any) -> tuple[str, ...]:
    """`c`: a contract or the stored link to a fit."""
    out, now, ident = [], data_identity(ds), c["data_identity"]
    if c["engine_pin"] != ENGINE_PIN:
        out.append(f"it was calculated with {c['engine_pin']}, this version uses {ENGINE_PIN}")
    if c["model_hash"] != syn.model_hash():
        out.append("the definition changed after the analysis")
    if ident.get("content_id") != now["content_id"]:
        out.append("the data changed after the analysis")
    elif ident.get("view_id") != now["view_id"] or ident.get("identity_schema") != now["identity_schema"]:
        out.append("the data view changed after the analysis (variables, derived variables, filters or holdout)")
    if not out and (why := held_now(syn, ds, now["view_id"])):
        out.append("the input check of this version stops this analysis. Its numbers may be affected. Solve the finding in the "
                   f"Check step and run it again. {why}.")
    return tuple(out)


@dataclass
class MetaSlot:
    synthesis: Synthesis
    name: str = "Synthesis"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    fitted: dict[str, Any] | None = None             # result_id, model_hash, engine_pin, data_identity
    undo_stack: list[Synthesis] = field(default_factory=list)

    def set(self, syn: Synthesis) -> Synthesis:
        """Replace the definition. An invalid one raises and changes nothing."""
        syn.validate()
        if syn.to_dict() != self.synthesis.to_dict():
            self.undo_stack.append(self.synthesis)
            del self.undo_stack[:-MAX_UNDO]
            self.synthesis = syn
        return self.synthesis

    def undo(self) -> Synthesis | None:
        if not self.undo_stack:
            return None
        self.synthesis = self.undo_stack.pop()
        return self.synthesis

    def copy(self, name: str | None = None) -> "MetaSlot":
        return MetaSlot(self.synthesis, name or f"{self.name} (copy)")

    def status(self, ds: Any) -> Status:
        if self.fitted is None:
            return Status("unfitted")
        why = _changes(self.fitted, self.synthesis, ds)
        return Status("stale", why) if why else Status("current")

    def record_fit(self, result: Any, ds: Any) -> bool:
        """Make a successful result the current one. A failed or refused run changes nothing and returns False."""
        c = contract(result)
        if c["model_hash"] != self.synthesis.model_hash():
            raise MetaRefused("meta.state.mismatch", "another definition")
        if c["state"] not in ("fitted", "single") or result.status.value not in ("ok", "warning"):
            return False
        if _changes(c, self.synthesis, ds):
            raise MetaRefused("meta.state.mismatch", "other data")
        self.fitted = {"result_id": result.id, "model_hash": c["model_hash"], "engine_pin": c["engine_pin"],
                       "data_identity": dict(c["data_identity"])}
        return True

    def to_dict(self) -> dict[str, Any]:
        return {"schema": SLOT_SCHEMA, "id": self.id, "name": self.name, "synthesis": self.synthesis.to_dict(),
                "fitted": dict(self.fitted) if self.fitted else None, "undo": [s.to_dict() for s in self.undo_stack]}

    @classmethod
    def from_dict(cls, d: Any) -> "MetaSlot":
        if not isinstance(d, dict) or d.get("schema") != SLOT_SCHEMA:
            raise MetaRefused("meta.model.layout", "saved synthesis")
        try:
            f = d.get("fitted")
            f = {"result_id": str(f["result_id"]), "model_hash": str(f["model_hash"]),
                 "engine_pin": str(f["engine_pin"]),
                 "data_identity": dict(f["data_identity"])} if f else None
            name = re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]+", " ", str(d.get("name", ""))).strip() or "Synthesis"
            slot = cls(Synthesis.from_dict(d["synthesis"]), name, str(d["id"]), f,
                       [Synthesis.from_dict(x) for x in d.get("undo") or []])
            for s in (slot.synthesis, *slot.undo_stack):
                s.model_hash()                           # fails for values that have no canonical text
            return slot
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            if isinstance(e, MetaRefused):
                raise
            raise MetaRefused("meta.model.layout", str(e)) from None


@dataclass(frozen=True)
class Unreadable:
    """A saved synthesis this version cannot read. It is shown with its reason and written back unchanged."""
    raw: Any
    reason: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def name(self) -> str:
        n = self.raw.get("name") if isinstance(self.raw, dict) else None
        return re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]+", " ", n).strip()[:80] if isinstance(n, str) and n.strip() \
            else "Unnamed synthesis"


@dataclass
class MetaStore:
    slots: list[MetaSlot] = field(default_factory=list)
    unreadable: list[Unreadable] = field(default_factory=list)

    def __len__(self) -> int:
        """Everything that must be saved, so that a project never loses an unreadable synthesis."""
        return len(self.slots) + len(self.unreadable)

    def remove_unreadable(self, uid: str) -> None:
        self.unreadable = [u for u in self.unreadable if u.id != uid]

    def add(self, slot: MetaSlot) -> MetaSlot:
        if any(s.id == slot.id for s in self.slots):
            raise ValueError(f"duplicate synthesis id {slot.id}")
        self.slots.append(slot)
        return slot

    def get(self, sid: str) -> MetaSlot:
        return next(s for s in self.slots if s.id == sid)

    def remove(self, sid: str) -> None:
        self.slots.remove(self.get(sid))

    def to_payload(self) -> dict[str, Any]:
        return {"schema": STORE_SCHEMA, "syntheses": [s.to_dict() for s in self.slots] + [u.raw for u in self.unreadable]}

    @classmethod
    def from_payload(cls, payload: Any) -> "MetaStore":
        if payload is None:
            return cls()
        if not isinstance(payload, dict) or payload.get("schema") != STORE_SCHEMA:
            raise MetaRefused("meta.model.layout", "syntheses of a newer version")
        store = cls()
        entries = payload.get("syntheses") or []
        if not isinstance(entries, list):
            raise MetaRefused("meta.model.layout", "the list of syntheses is damaged")
        for d in entries:
            try:
                store.add(MetaSlot.from_dict(d))
            except MetaRefused as e:
                store.unreadable.append(Unreadable(d, e.reason + (f": {e.detail}" if e.detail else "")))
            except ValueError as e:                      # two entries with one id
                store.unreadable.append(Unreadable(d, str(e)))
        return store


def result_status(result: Any, store: MetaStore, ds: Any) -> Status:
    """Is this result the current one of a synthesis in the project?"""
    c = contract(result)
    slot = next((s for s in store.slots if s.fitted and s.fitted["result_id"] == result.id), None)
    if slot is None:
        return Status("stale", ("an earlier result: no synthesis has it as its current result",))
    why = _changes(c, slot.synthesis, ds)
    return Status("stale", why) if why else Status("current")


def export_guard(project: Any, results: list[Any]) -> None:
    bad = []
    for r in results:
        c = (getattr(r, "values", None) or {}).get("meta")
        if not isinstance(c, dict) or c.get("state") not in ("fitted", "single"):
            continue
        st = result_status(r, getattr(project, "meta", None) or MetaStore(), project.dataset)
        if not st.current:
            bad.append(f"{r.title}: {'; '.join(st.reasons)}")
    if bad:
        raise MetaRefused("meta.state.stale", " | ".join(bad))
