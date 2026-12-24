"""Fitted-state binding and stale-result invalidation of SEM models, and their project persistence payload.

A SemSlot holds ONE current, valid model (plus undo history) and the binding of its last successful fit:
(result id, model hash, data identity). The slot's fit is CURRENT only while the model hash and the data identity
(binding.data_identity: content + view) both still match; any model edit or data change makes it STALE until a
successful refit. A failed edit (SemRefused) leaves the previous valid model untouched. A stale result can never be
exported as current (export_guard; exporters.export refuses it).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from .binding import data_identity
from .model import SemModel
from .refusals import SemRefused
from .syntax import edit as syntax_edit

SLOT_SCHEMA = "sx-sem-slot/1"
STORE_SCHEMA = "sx-project-v170/1"
MAX_UNDO = 50


@dataclass(frozen=True)
class FitBinding:
    result_id: str
    model_hash: str
    data_identity: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {"result_id": self.result_id, "model_hash": self.model_hash, "data_identity": dict(self.data_identity)}


@dataclass(frozen=True)
class SlotStatus:
    state: str                 # unfitted | current | stale
    reasons: tuple[str, ...] = ()

    @property
    def current(self) -> bool:
        return self.state == "current"


def _result_contract(result: Any) -> dict[str, Any]:
    c = (getattr(result, "values", None) or {}).get("sem")
    if not isinstance(c, dict):
        raise SemRefused("sem.state.binding_mismatch", "not a SEM result")
    return c


def compare_identity(model_hash: str, ident: dict[str, str], model: SemModel, ds: Any) -> tuple[str, ...]:
    reasons = []
    if model_hash != model.model_hash():
        reasons.append(f"the model changed after the fit (model {model_hash[:12]} -> {model.model_hash()[:12]})")
    now = data_identity(ds)
    if ident.get("content_id") != now["content_id"]:
        reasons.append("the data values changed after the fit")
    elif ident.get("view_id") != now["view_id"]:
        reasons.append("the data view changed after the fit (variable metadata, derived variables, filters or holdout)")
    return tuple(reasons)


@dataclass
class SemSlot:
    model: SemModel
    name: str = "Model"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    fitted: FitBinding | None = None
    undo_stack: list[SemModel] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.model.validate()

    # ---- edits ------------------------------------------------------
    def set_model(self, model: SemModel) -> SemModel:
        """Replace the model with a validated one. On refusal the previous model stays (and is returned unchanged)."""
        model.validate()                        # raises SemRefused before anything changes
        if model.model_hash() != self.model.model_hash() or model.meta != self.model.meta:
            self.undo_stack.append(self.model)
            del self.undo_stack[:-MAX_UNDO]
            self.model = model
        return self.model

    def edit_syntax(self, text: str) -> SemModel:
        return self.set_model(syntax_edit(self.model, text))

    def undo(self) -> SemModel | None:
        if not self.undo_stack:
            return None
        self.model = self.undo_stack.pop()
        return self.model

    def copy(self, name: str | None = None) -> "SemSlot":
        """An independent copy (for comparing variants); it has no fit of its own."""
        return SemSlot(self.model, name or f"{self.name} (copy)")

    # ---- fit state --------------------------------------------------
    def status(self, ds: Any) -> SlotStatus:
        if self.fitted is None:
            return SlotStatus("unfitted")
        reasons = compare_identity(self.fitted.model_hash, self.fitted.data_identity, self.model, ds)
        return SlotStatus("stale", reasons) if reasons else SlotStatus("current")

    def record_fit(self, result: Any, ds: Any) -> bool:
        """Bind a fit result to the slot. Only a successful fit (OK / WARNING, contract state 'fitted') of exactly the
        current model on exactly the current data becomes the current fit; a failed fit changes nothing (the slot
        stays stale / unfitted) and returns False. A result of another model is refused (binding_mismatch)."""
        c = _result_contract(result)
        if c.get("model_hash") != self.model.model_hash():
            raise SemRefused("sem.state.binding_mismatch", "the result was fitted for another model")
        status = getattr(getattr(result, "status", None), "value", "")
        if c.get("state") != "fitted" or status not in ("ok", "warning"):
            return False
        if compare_identity(c["model_hash"], c.get("data_identity") or {}, self.model, ds):
            raise SemRefused("sem.state.binding_mismatch", "the result was fitted on other data")
        self.fitted = FitBinding(result.id, c["model_hash"], dict(c["data_identity"]))
        return True

    def result_status(self, result: Any, ds: Any) -> SlotStatus:
        """Is this (possibly historical) result the slot's current fit?"""
        c = _result_contract(result)
        if self.fitted is None or self.fitted.result_id != result.id:
            return SlotStatus("stale", ("a previous result: not the model's current fit",))
        reasons = compare_identity(c.get("model_hash", ""), c.get("data_identity") or {}, self.model, ds)
        return SlotStatus("stale", reasons) if reasons else SlotStatus("current")

    # ---- persistence ------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {"schema": SLOT_SCHEMA, "id": self.id, "name": self.name, "model": self.model.to_dict(),
                "fitted": self.fitted.to_dict() if self.fitted else None,
                "undo": [m.to_dict() for m in self.undo_stack]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SemSlot":
        if not isinstance(d, dict) or d.get("schema") != SLOT_SCHEMA:
            raise SemRefused("sem.syntax.parse_error", f"SEM model slot of an unknown layout {d.get('schema')!r}"
                             if isinstance(d, dict) else "SEM model slot is not an object")
        f = d.get("fitted")
        import re

        name = re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]+", " ", str(d.get("name", "Model"))).strip() or "Model"
        s = cls(SemModel.from_dict(d["model"]), name, str(d["id"]),                # re-review: one-line names
                FitBinding(f["result_id"], f["model_hash"], dict(f["data_identity"])) if f else None,
                [SemModel.from_dict(m) for m in d.get("undo") or []])
        return s


@dataclass
class SemStore:
    slots: list[SemSlot] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.slots)

    def add(self, slot: SemSlot) -> SemSlot:
        if any(s.id == slot.id for s in self.slots):
            raise ValueError(f"duplicate SEM slot id {slot.id}")
        self.slots.append(slot)
        return slot

    def get(self, sid: str) -> SemSlot:
        return next(s for s in self.slots if s.id == sid)

    def slot_of_result(self, result_id: str) -> SemSlot | None:
        return next((s for s in self.slots if s.fitted and s.fitted.result_id == result_id), None)

    def to_payload(self) -> dict[str, Any]:
        return {"schema": STORE_SCHEMA, "models": [s.to_dict() for s in self.slots]}

    @classmethod
    def from_payload(cls, payload: Any) -> "SemStore":
        if payload is None:
            return cls()
        if not isinstance(payload, dict) or payload.get("schema") != STORE_SCHEMA:
            raise SemRefused("sem.syntax.parse_error", "SEM models of a newer layout this version cannot read")
        return cls([SemSlot.from_dict(d) for d in payload.get("models") or []])


def result_current(result: Any, store: SemStore, ds: Any) -> SlotStatus:
    """Current-ness of a SEM result in a project: current only when it is the current fit of a slot whose model and
    data are unchanged."""
    _result_contract(result)
    slot = store.slot_of_result(result.id)
    if slot is None:
        return SlotStatus("stale", ("a previous result: no model slot holds it as its current fit",))
    return slot.result_status(result, ds)


def derived_stale_reasons(result: Any, store: Any, ds: Any) -> list[str] | None:
    """v170/fix2 (review F-9): stale reasons of an invariance / nested result ([] = current); None for other kinds."""
    v = getattr(result, "values", None) or {}
    if isinstance(v.get("sem_invariance"), dict):
        from .invariance import stale_reasons

        return stale_reasons(result, store or SemStore(), ds)
    if isinstance(v.get("sem_nested"), dict):
        from .nested import stale_reasons as nested_stale

        return nested_stale(result, store or SemStore(), ds)
    return None


def export_guard(project: Any, results: list[Any]) -> None:
    """Refuse to export stale SEM results as current (sem.state.stale). Non-SEM results are not affected."""
    store = getattr(project, "sem", None) or SemStore()
    bad = []
    for r in results:
        # ---- workstream meas (group D): invariance / structural-equality results (kind sem_invariance) ----
        if isinstance((r.values or {}).get("sem_invariance"), dict):
            from .invariance import stale_reasons

            why = stale_reasons(r, store, project.dataset)
            if why:
                bad.append(f"{r.id} ({r.title}): {'; '.join(why)}")
            continue
        if isinstance((r.values or {}).get("sem_nested"), dict):     # v170/fix2 (review F-9)
            from .nested import stale_reasons as nested_stale

            why = nested_stale(r, store, project.dataset)
            if why:
                bad.append(f"{r.id} ({r.title}): {'; '.join(why)}")
            continue
        if not isinstance((r.values or {}).get("sem"), dict):
            continue
        if (r.values["sem"].get("state") != "fitted"):
            continue                  # refused / failed records export as what they are (no estimates)
        st = result_current(r, store, project.dataset)
        if not st.current:
            bad.append(f"{r.id} ({r.title}): {'; '.join(st.reasons)}")
    if bad:
        raise SemRefused("sem.state.stale", " | ".join(bad))
