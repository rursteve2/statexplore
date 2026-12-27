"""Saved syntheses of a project: definition, undo history and the link to the current fit. Any change of the definition or
of the data makes a fit out of date; an out-of-date result cannot be exported as current."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from ..sem.binding import data_identity
from .model import ENGINE_PIN, Synthesis
from .refusals import MetaRefused

SLOT_SCHEMA, STORE_SCHEMA, MAX_UNDO = "sx-meta-slot/1", "sx-project-v180/1", 50


def contract(result: Any) -> dict[str, Any]:
    c = (getattr(result, "values", None) or {}).get("meta")
    if not isinstance(c, dict) or "synthesis" not in c:
        raise MetaRefused("meta.state.mismatch", "not a meta-analysis result")
    return c


@dataclass(frozen=True)
class Status:
    state: str                                       # unfitted | current | stale
    reasons: tuple[str, ...] = ()

    @property
    def current(self) -> bool:
        return self.state == "current"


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
            return cls(Synthesis.from_dict(d["synthesis"]), name, str(d["id"]), f,
                       [Synthesis.from_dict(x) for x in d.get("undo") or []])
        except (KeyError, TypeError, ValueError) as e:
            if isinstance(e, MetaRefused):
                raise
            raise MetaRefused("meta.model.layout", str(e)) from None


@dataclass
class MetaStore:
    slots: list[MetaSlot] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.slots)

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
        return {"schema": STORE_SCHEMA, "syntheses": [s.to_dict() for s in self.slots]}

    @classmethod
    def from_payload(cls, payload: Any) -> "MetaStore":
        if payload is None:
            return cls()
        if not isinstance(payload, dict) or payload.get("schema") != STORE_SCHEMA:
            raise MetaRefused("meta.model.layout", "syntheses of a newer version")
        store = cls()
        for d in payload.get("syntheses") or []:
            store.add(MetaSlot.from_dict(d))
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
